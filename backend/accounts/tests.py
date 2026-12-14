import json
from email.parser import BytesParser
from email.policy import default
from unittest.mock import Mock, patch
from uuid import uuid4

from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from booking.tests import create_dispatch_ride, demo_credentials
from config.asgi import application

from .eskiz import _eskiz_session
from .models import PhoneChallenge, User
from .sms import EskizSmsBackend, HttpSmsBackend, SmsDeliveryError


def sign_in(client):
    phone = f"+998{uuid4().int % 10**9:09d}"
    delivery = Mock()
    with patch("accounts.phone_login.sender", return_value=delivery):
        requested = client.post("/api/v1/auth/otp/request/", {"phone": phone}, format="json")
    assert requested.status_code == 200, requested.status_code
    challenge = requested.json()["challenge_id"]
    code = delivery.send_code.call_args.args[1]
    return phone, challenge, code, requested


def verify(client, challenge, code):
    return client.post("/api/v1/auth/otp/verify/", {
        "challenge_id": challenge, "code": code,
    }, format="json")


@override_settings(ESKIZ_SMS={
    "email": "sms@example.test", "password": "test-only", "sender": "TaxiTest",
    "template": "Xiva Taxi: {code}",
})
class EskizAdapterTests(SimpleTestCase):
    def setUp(self):
        _eskiz_session.cache_clear()
        self.addCleanup(_eskiz_session.cache_clear)

    @patch("accounts.eskiz.HTTPSConnection")
    def test_documented_form_fields_and_retry_after_rejected_token(self, connect):
        connection = connect.return_value
        connection.getresponse.side_effect = [
            self.reply(200, {"data": {"token": "old"}}), self.reply(401, {}),
            self.reply(200, {"data": {"token": "new"}}),
            self.reply(200, {"id": "accepted-1", "status": "waiting"}),
            self.reply(200, {"id": "accepted-2", "status": "waiting"}),
        ]
        EskizSmsBackend().send_code("+998901234567", "042317")
        EskizSmsBackend().send_code("+998901234567", "536128")
        calls = [call.args for call in connection.request.call_args_list]
        self.assertEqual([call[1] for call in calls], [
            "/api/auth/login", "/api/message/sms/send", "/api/auth/login",
            "/api/message/sms/send", "/api/message/sms/send",
        ])
        self.assertEqual(self.fields(calls[0]), {"email": "sms@example.test", "password": "test-only"})
        self.assertEqual(self.fields(calls[3]), {
            "mobile_phone": "998901234567", "message": "Xiva Taxi: 042317", "from": "TaxiTest",
        })
        self.assertEqual(calls[4][3]["Authorization"], "Bearer new")
        connect.assert_called_with("notify.eskiz.uz", timeout=3)

    @patch("accounts.eskiz.HTTPSConnection")
    def test_rejected_sms_is_an_error_even_with_http_success(self, connect):
        connection = connect.return_value
        connection.getresponse.side_effect = [
            self.reply(200, {"data": {"token": "valid"}}),
            self.reply(200, {"status": "error", "message": "Template rejected"}),
        ]
        with self.assertRaises(SmsDeliveryError):
            EskizSmsBackend().send_code("+998901234567", "123456")
        self.assertEqual(connection.request.call_count, 2)

    def reply(self, status, payload):
        return Mock(status=status, read=Mock(return_value=json.dumps(payload).encode()))

    def fields(self, call):
        _, _, body, headers = call
        prefix = f"Content-Type: {headers['Content-Type']}\r\n\r\n".encode()
        message = BytesParser(policy=default).parsebytes(prefix + body)
        return {part.get_param("name", header="content-disposition"): part.get_content() for part in message.iter_parts()}


class PhoneLoginTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.defaults["REMOTE_ADDR"] = f"198.18.{uuid4().int % 256}.{uuid4().int % 256}"

    def test_code_is_private_single_use_and_session_rotates_and_revokes(self):
        phone, challenge, code, requested = sign_in(self.client)
        self.assertNotIn("code", requested.json())
        self.assertNotEqual(code, PhoneChallenge.objects.get(pk=phone).digest)
        self.assertFalse(User.objects.filter(phone_e164=phone).exists())
        response = verify(self.client, challenge, code)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(response.data["role"], "passenger")
        self.assertEqual(verify(self.client, challenge, code).status_code, 422)
        refresh = response.data["refresh"]
        headers = {"HTTP_AUTHORIZATION": "Bearer " + response.data["access"]}
        self.assertEqual(self.client.get("/api/v1/service-areas/", **headers).status_code, 200)
        url = "/api/v1/auth/refresh/"
        rotated = self.client.post(url, {"refresh": refresh}, format="json")
        self.assertEqual(rotated.status_code, 200)
        replacement = rotated.data["refresh"]
        self.assertNotEqual(replacement, refresh)
        self.assertEqual(self.client.post(url, {"refresh": refresh}, format="json").status_code, 401)
        logout = self.client.post("/api/v1/auth/logout/", {"refresh": replacement}, format="json")
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/service-areas/", **headers).status_code, 401)
        self.assertEqual(self.client.post(url, {"refresh": replacement}, format="json").status_code, 401)

    def test_wrong_codes_expiry_and_resend_limits(self):
        phone, challenge, code, _ = sign_in(self.client)
        with patch("accounts.phone_login.sender", return_value=Mock()):
            early = self.client.post("/api/v1/auth/otp/request/", {"phone": phone}, format="json")
        self.assertEqual(early.status_code, 429)
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(verify(self.client, challenge, wrong).status_code, 422)
        self.assertEqual(verify(self.client, challenge, code).status_code, 422)
        _, newer, fresh_code, _ = sign_in(self.client)
        PhoneChallenge.objects.filter(challenge_id=newer).update(expires_at=timezone.now())
        self.assertEqual(verify(self.client, newer, fresh_code).status_code, 422)

    def test_sms_failure_does_not_create_a_usable_challenge(self):
        phone = f"+998{uuid4().int % 10**9:09d}"
        delivery = Mock()
        delivery.send_code.side_effect = SmsDeliveryError
        with patch("accounts.phone_login.sender", return_value=delivery):
            response = self.client.post("/api/v1/auth/otp/request/", {"phone": phone}, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(PhoneChallenge.objects.get(pk=phone).digest, "")
        self.assertFalse(User.objects.filter(phone_e164=phone).exists())

    @override_settings(ALLOW_DEMO_TOKENS=False)
    def test_pilot_setting_rejects_seed_tokens(self):
        user = User.objects.create_user(username="only-for-test")
        token = Token.objects.create(user=user)
        response = self.client.get("/api/v1/service-areas/", HTTP_AUTHORIZATION=f"Bearer {token.key}")
        self.assertEqual(response.status_code, 401)

    @override_settings(OTP_SMS_ENDPOINT="https://sms.example.test/messages", OTP_SMS_BEARER="fixture")
    @patch("accounts.sms.HTTPSConnection")
    def test_configured_gateway_receives_sms_over_https(self, connect):
        connection = connect.return_value
        connection.getresponse.return_value.status = 202
        HttpSmsBackend().send_code("+998901234567", "042317")
        connect.assert_called_once_with("sms.example.test", None, timeout=5)
        method, path, payload = connection.request.call_args.args
        self.assertEqual((method, path), ("POST", "/messages"))
        self.assertEqual(json.loads(payload)["to"], "+998901234567")
        self.assertIn("042317", json.loads(payload)["message"])
        connection.close.assert_called_once()


@override_settings(ROUTING_PROVIDER="fixture")
class PhoneRealtimeTests(TransactionTestCase):
    def test_logout_closes_an_authenticated_ride_socket(self):
        demo_credentials("demo-setup-for-phone")
        client = APIClient()
        _, challenge, code, _ = sign_in(client)
        signed_in = verify(client, challenge, code)
        self.assertEqual(signed_in.status_code, 200)
        client.credentials(HTTP_AUTHORIZATION="Bearer " + signed_in.data["access"])
        ride_id = create_dispatch_ride(client)
        ticket = client.post("/api/v1/realtime/tickets/", {"ride_id": ride_id}, format="json")
        self.assertEqual(ticket.status_code, 200)

        async def exercise():
            socket = WebsocketCommunicator(application, f"/ws/rides/{ride_id}/?ticket={ticket.data['ticket']}")
            self.assertTrue((await socket.connect())[0])
            try:
                self.assertEqual(await socket.receive_json_from(), {"type": "ride.changed"})
                signed_out = await database_sync_to_async(client.post)(
                    "/api/v1/auth/logout/", {"refresh": signed_in.data["refresh"]}, format="json",
                )
                self.assertEqual(signed_out.status_code, 200)
                await socket.send_json_to({"type": "ping"})
                self.assertEqual((await socket.receive_output())["code"], 4403)
            finally:
                await socket.disconnect()

        async_to_sync(exercise)()
