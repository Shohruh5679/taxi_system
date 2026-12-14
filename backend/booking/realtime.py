import hashlib
import json
import secrets
from asyncio import wait_for

from asgiref.sync import async_to_sync
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from rest_framework.authtoken.models import Token

from accounts.phone_login import active_sessions
from config.redis_client import redis_client

from .models import Ride


TICKET_LIFETIME_S = 30
TERMINAL_STATES = {Ride.Status.CANCELLED, Ride.Status.COMPLETED, Ride.Status.NO_DRIVER_FOUND}


def _digest(secret):
    return hashlib.sha256(secret.encode("ascii")).hexdigest()


def ride_status(user_id, ride_id):
    return Ride.objects.filter(id=ride_id).filter(
        Q(passenger_id=user_id) | Q(driver__user_id=user_id),
    ).values_list("status", flat=True).first()


def issue_ticket(user_id, credential, ride_id, origin):
    client = redis_client(settings.REALTIME_REDIS_URL)
    if not client.set(f"khiva:realtime:issue:{user_id}", "1", nx=True, ex=1):
        return None
    ticket = secrets.token_urlsafe(32)
    binding = {"credential": _digest(credential.key)} if isinstance(credential, Token) else {"session": credential["sid"]}
    client.set(
        f"khiva:realtime:ticket:{_digest(ticket)}",
        json.dumps({
            "ride": str(ride_id), "user": str(user_id),
            "origin": origin, **binding,
        }),
        ex=TICKET_LIFETIME_S,
    )
    return ticket


def take_ticket(ticket):
    payload = redis_client(settings.REALTIME_REDIS_URL).getdel(f"khiva:realtime:ticket:{_digest(ticket)}")
    return json.loads(payload) if payload else None


def credential_is_active(ticket):
    if "session" in ticket:
        return active_sessions(ticket["user"]).filter(pk=ticket["session"]).exists()
    if not settings.ALLOW_DEMO_TOKENS:
        return False
    token = Token.objects.filter(
        user_id=ticket["user"], user__is_active=True,
    ).values_list("key", flat=True).first()
    return token is not None and secrets.compare_digest(_digest(token), ticket["credential"])


def ride_group(ride_id):
    return f"ride.{ride_id}"


def publish_ride_change(ride_id):
    async def publish():
        from channels.layers import get_channel_layer

        await wait_for(
            get_channel_layer().group_send(ride_group(ride_id), {"type": "ride.changed"}),
            timeout=1,
        )

    def notify():
        async_to_sync(publish)()

    # The REST mutation stays committed if realtime delivery fails.
    transaction.on_commit(notify, robust=True)
