import json
import re
from time import monotonic

from asgiref.sync import async_to_sync
from channels.generic.websocket import WebsocketConsumer
from django.conf import settings
from redis.exceptions import RedisError

from . import realtime


class RideConsumer(WebsocketConsumer):
    ticket = None
    ride_id = None
    group = None
    last_ping = None
    closing = False

    def connect(self):
        origins = [value for key, value in self.scope["headers"] if key == b"origin"]
        if len(origins) > 1:
            self.close(code=4403)
            return
        origin = origins[0].decode("latin-1") if origins else ""
        if origin and origin not in settings.LOCAL_WEB_ORIGINS:
            self.close(code=4403)
            return
        match = re.fullmatch(rb"ticket=([A-Za-z0-9_-]{43})", self.scope["query_string"])
        if match is None:
            self.close(code=4401)
            return
        self.ride_id = self.scope["url_route"]["kwargs"]["ride_id"]
        try:
            self.ticket = realtime.take_ticket(match[1].decode("ascii"))
            if not self.ticket or (self.ticket["ride"], self.ticket["origin"]) != (str(self.ride_id), origin):
                self.close(code=4401)
                return
            if self._status() is None:
                self.close(code=4403)
                return
            group = realtime.ride_group(self.ride_id)
            async_to_sync(self.channel_layer.group_add)(group, self.channel_name)
            self.group = group
        except RedisError:
            self.close(code=1013)
            return
        self.accept()
        self.ride_changed({})

    def _status(self):
        if not realtime.credential_is_active(self.ticket):
            return None
        return realtime.ride_status(self.ticket["user"], self.ride_id)

    def _finish(self, code):
        self.closing = True
        self.close(code=code)

    def receive(self, text_data=None, bytes_data=None):
        if self.closing:
            return
        now = monotonic()
        if not text_data or len(text_data) > 128 or (self.last_ping is not None and now - self.last_ping < 1):
            self._finish(1008)
            return
        try:
            message = json.loads(text_data)
        except ValueError:
            self._finish(1008)
            return
        if message != {"type": "ping"}:
            self._finish(1008)
            return
        self.last_ping = now
        status = self._status()
        if status is None:
            self._finish(4403)
        elif status in realtime.TERMINAL_STATES:
            self._finish_ride()
        else:
            self.send(text_data='{"type":"pong"}')

    def ride_changed(self, _event):
        if self.closing:
            return
        status = self._status()
        if status is None:
            self._finish(4403)
        elif status in realtime.TERMINAL_STATES:
            self._finish_ride()
        else:
            self.send(text_data='{"type":"ride.changed"}')

    def _finish_ride(self):
        self.send(text_data='{"type":"ride.ended"}')
        self._finish(1000)

    def disconnect(self, _code):
        if self.group:
            try:
                async_to_sync(self.channel_layer.group_discard)(self.group, self.channel_name)
            except RedisError:
                pass
