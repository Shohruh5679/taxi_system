import json
from http.client import HTTPSConnection, HTTPException
from urllib.parse import urlsplit

from django.conf import settings
from django.utils.module_loading import import_string

from booking.contracts import BookingError

from .eskiz import SmsDeliveryError, send_eskiz_message


def sender():
    if not settings.OTP_DELIVERY_BACKEND:
        raise BookingError(503, "sms_unavailable", "SMS delivery is unavailable.")
    try:
        return import_string(settings.OTP_DELIVERY_BACKEND)()
    except ImportError:
        raise BookingError(503, "sms_unavailable", "SMS delivery is unavailable.") from None


class HttpSmsBackend:
    """Adapter for an operator-controlled HTTPS SMS gateway."""

    def send_code(self, phone, code):
        if not settings.OTP_SMS_ENDPOINT or not settings.OTP_SMS_BEARER:
            raise SmsDeliveryError("SMS gateway is unconfigured.")
        try:
            endpoint = urlsplit(settings.OTP_SMS_ENDPOINT)
            port = endpoint.port
        except ValueError:
            raise SmsDeliveryError("Invalid HTTPS SMS gateway configuration.") from None
        if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.username
                or endpoint.password or endpoint.query or endpoint.fragment):
            raise SmsDeliveryError("Invalid HTTPS SMS gateway configuration.")
        connection = HTTPSConnection(endpoint.hostname, port, timeout=5)
        try:
            connection.request(
                "POST", endpoint.path or "/", json.dumps({
                    "to": phone, "message": f"Xiva Taxi tasdiqlash kodi: {code}",
                }), headers={
                    "Authorization": f"Bearer {settings.OTP_SMS_BEARER}",
                    "Content-Type": "application/json",
                },
            )
            if not 200 <= connection.getresponse().status < 300:
                raise SmsDeliveryError("SMS gateway refused delivery.")
        except (OSError, HTTPException) as exc:
            raise SmsDeliveryError("SMS gateway could not be reached.") from exc
        finally:
            connection.close()


class EskizSmsBackend:
    def send_code(self, phone, code):
        options = settings.ESKIZ_SMS
        if not all(options.values()) or options["template"].count("{code}") != 1:
            raise SmsDeliveryError("Eskiz credentials, sender and approved OTP template are required.")
        send_eskiz_message(
            email=options["email"], password=options["password"], sender=options["sender"],
            phone=phone, message=options["template"].replace("{code}", code),
        )
