import json
from functools import lru_cache
from http.client import HTTPSConnection, HTTPException
from secrets import token_hex
from threading import Lock
from time import monotonic


class SmsDeliveryError(Exception):
    pass


def _eskiz_post(path, fields, token=None):
    boundary = token_hex(16)
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
        for name, value in fields.items()
    ]
    body = ("".join(parts) + f"--{boundary}--\r\n").encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    connection = HTTPSConnection("notify.eskiz.uz", timeout=3)
    try:
        connection.request("POST", path, body, headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            return response.status, {}
        payload = json.loads(response.read(65536))
        if not isinstance(payload, dict):
            raise SmsDeliveryError("Invalid reply from Eskiz.")
        return response.status, payload
    except (OSError, HTTPException, ValueError):
        raise SmsDeliveryError("Eskiz could not process the request.") from None
    finally:
        connection.close()


class _EskizSession:
    def __init__(self, email, password):
        self.email = email
        self.password = password
        self.token = None
        self.expires_at = 0
        self.lock = Lock()

    def bearer(self, rejected=None):
        with self.lock:
            if self.token and self.token != rejected and monotonic() < self.expires_at:
                return self.token
            _, reply = _eskiz_post("/api/auth/login", {"email": self.email, "password": self.password})
            data = reply.get("data")
            token = data.get("token") if isinstance(data, dict) else None
            if not isinstance(token, str) or not token or not token.isascii() or any(c.isspace() for c in token):
                raise SmsDeliveryError("Eskiz rejected the API credentials.")
            self.token = token
            self.expires_at = monotonic() + 25 * 86_400
            return token


@lru_cache(maxsize=2)
def _eskiz_session(email, password):
    return _EskizSession(email, password)


def send_eskiz_message(*, email, password, sender, phone, message):
    session = _eskiz_session(email, password)
    fields = {"mobile_phone": phone.removeprefix("+"), "message": message, "from": sender}
    token = session.bearer()
    path = "/api/message/sms/send"
    status, reply = _eskiz_post(path, fields, token)
    if status == 401:
        status, reply = _eskiz_post(path, fields, session.bearer(rejected=token))
    request_id = reply.get("id")
    if not 200 <= status < 300 or reply.get("status") != "waiting" or not request_id:
        raise SmsDeliveryError("Eskiz did not accept the SMS.")
    return request_id
