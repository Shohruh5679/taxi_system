from unittest.mock import AsyncMock, patch

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase, override_settings
from rest_framework.authtoken.models import Token

from config.asgi import application

from .models import Ride
from .tests import create_dispatch_ride, demo_client, post


ORIGIN = "http://127.0.0.1:8080"


@override_settings(ROUTING_PROVIDER="fixture")
class RideSocketTests(TransactionTestCase):
    def setUp(self):
        self.passenger = demo_client("demo-realtime-passenger")
        self.ride = create_dispatch_ride(self.passenger)

    def ticket(self):
        response = self.passenger.post(
            "/api/v1/realtime/tickets/", {"ride_id": self.ride},
            format="json", HTTP_ORIGIN=ORIGIN,
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        return response.json()["ticket"]

    def socket(self, ticket, origin=ORIGIN):
        return WebsocketCommunicator(
            application, f"/ws/rides/{self.ride}/?ticket={ticket}",
            headers=[(b"origin", origin.encode())],
        )

    def test_participant_ticket_origin_single_use_and_terminal_delivery(self):
        outsider = demo_client("demo-realtime-outsider")
        rejected = post(outsider, "realtime/tickets", {"ride_id": self.ride})
        self.assertEqual(rejected.status_code, 404)
        ticket = self.ticket()
        version = Ride.objects.get(pk=self.ride).version

        async def exercise():
            wrong_origin = self.socket(ticket, "https://example.invalid")
            self.assertFalse((await wrong_origin.connect())[0])
            await wrong_origin.disconnect()

            connection = self.socket(ticket)
            self.assertTrue((await connection.connect())[0])
            try:
                self.assertEqual(await connection.receive_json_from(), {"type": "ride.changed"})
                duplicate = self.socket(ticket)
                self.assertFalse((await duplicate.connect())[0])
                await duplicate.disconnect()
                await connection.send_json_to({"type": "ping"})
                self.assertEqual(await connection.receive_json_from(), {"type": "pong"})
                result = await database_sync_to_async(post)(
                    self.passenger, f"rides/{self.ride}/cancel",
                    {"expected_version": version, "reason": "changed_plans"},
                )
                self.assertEqual(result.status_code, 200, result.data)
                self.assertEqual(await connection.receive_json_from(timeout=4), {"type": "ride.ended"})
                self.assertEqual((await connection.receive_output())["code"], 1000)
            finally:
                await connection.disconnect()

        async_to_sync(exercise)()

    def test_revoked_token_closes_an_open_connection(self):
        ticket = self.ticket()

        async def exercise():
            connection = self.socket(ticket)
            self.assertTrue((await connection.connect())[0])
            try:
                await connection.receive_json_from()
                await database_sync_to_async(Token.objects.filter(user__username="demo-realtime-passenger").delete)()
                await connection.send_json_to({"type": "ping"})
                self.assertEqual((await connection.receive_output())["code"], 4403)
            finally:
                await connection.disconnect()

        async_to_sync(exercise)()

    def test_delivery_failure_preserves_the_committed_rest_response(self):
        version = Ride.objects.get(pk=self.ride).version
        with patch("channels.layers.get_channel_layer") as channel_layer:
            channel_layer.return_value.group_send = AsyncMock(side_effect=TimeoutError)
            with self.assertLogs("django.db.backends.base", level="ERROR"):
                result = post(self.passenger, f"rides/{self.ride}/cancel", {
                    "expected_version": version, "reason": "changed_plans",
                })
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(Ride.objects.get(pk=self.ride).status, Ride.Status.CANCELLED)
