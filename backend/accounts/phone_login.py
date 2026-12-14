from datetime import timedelta
from secrets import compare_digest, randbelow
from uuid import UUID, uuid4

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from redis.exceptions import RedisError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from booking.contracts import BookingError
from config.redis_client import redis_client

from .models import PhoneChallenge, PhoneSession, User
from .sms import SmsDeliveryError, sender


OTP_LIFETIME = timedelta(minutes=5)
RESEND_AFTER = timedelta(minutes=1)
ATTEMPT_LIMIT = 5
SESSION_LIFETIME = timedelta(days=14)

# The expiry is assigned in the same Redis operation as the first increment.
RATE_WINDOW = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return count
"""


def _hmac(salt, data):
    return salted_hmac(salt, data, algorithm="sha256").hexdigest()


def throttle(scope, value, limit, seconds):
    key = f"khiva:auth:{scope}:{_hmac('khiva.rate', value)}"
    try:
        count = redis_client(settings.REALTIME_REDIS_URL).eval(RATE_WINDOW, 1, key, seconds)
    except RedisError as exc:
        raise BookingError(503, "auth_unavailable", "Sign-in is temporarily unavailable.") from exc
    if count > limit:
        raise BookingError(429, "auth_rate_limited", "Wait before trying again.")


def _digest(challenge_id, code):
    return _hmac("khiva.otp", f"{challenge_id}:{code}")


@transaction.atomic
def _reserve(phone):
    now = timezone.now()
    challenge, created = PhoneChallenge.objects.select_for_update().get_or_create(
        phone_e164=phone,
        defaults={"requested_at": now, "expires_at": now},
    )
    if not created and challenge.requested_at > now - RESEND_AFTER:
        raise BookingError(429, "otp_cooldown", "Wait before requesting another code.")
    code = f"{randbelow(1_000_000):06d}"
    challenge.challenge_id = uuid4()
    challenge.digest = _digest(challenge.challenge_id, code)
    challenge.requested_at = now
    challenge.expires_at = now + OTP_LIFETIME
    challenge.attempts = 0
    challenge.delivered = False
    challenge.save()
    return challenge.challenge_id, code


def request_code(phone, client_ip):
    throttle("send-ip", client_ip, 20, 600)
    if not _invited(phone):
        raise BookingError(403, "phone_not_invited", "This number is not on the pilot list.")
    delivery = sender()
    throttle("send-phone", phone, 6, 3600)
    challenge_id, code = _reserve(phone)
    challenge = PhoneChallenge.objects.filter(challenge_id=challenge_id)
    try:
        delivery.send_code(phone, code)
    except SmsDeliveryError:
        challenge.update(digest="")
        raise BookingError(503, "sms_unavailable", "SMS delivery is unavailable.") from None
    challenge.update(delivered=True)
    return {
        "challenge_id": str(challenge_id),
        "expires_in": int(OTP_LIFETIME.total_seconds()),
        "resend_in": int(RESEND_AFTER.total_seconds()),
    }


def verify_code(challenge_id, code, client_ip):
    throttle("verify-ip", client_ip, 60, 600)
    tokens = _consume(challenge_id, code)
    if tokens is None:
        raise BookingError(422, "otp_invalid", "The code is invalid or has expired.")
    return tokens


@transaction.atomic
def _consume(challenge_id, code):
    challenge = PhoneChallenge.objects.select_for_update().filter(challenge_id=challenge_id).first()
    now = timezone.now()
    if (not challenge or not challenge.delivered or not challenge.digest
            or challenge.expires_at <= now or not _invited(challenge.phone_e164)):
        return None
    if not compare_digest(challenge.digest, _digest(challenge_id, code)):
        challenge.attempts += 1
        if challenge.attempts >= ATTEMPT_LIMIT:
            challenge.digest = ""
        challenge.save(update_fields=["attempts", "digest"])
        return None
    challenge.digest = ""
    challenge.save(update_fields=["digest"])
    user, _ = User.objects.get_or_create(
        phone_e164=challenge.phone_e164,
        defaults={"username": f"phone-{uuid4().hex}", "password": make_password(None)},
    )
    if not user.is_active or user.is_staff or user.is_superuser:
        return None
    return _pair(PhoneSession(user=user, expires_at=now + SESSION_LIFETIME))


def _pair(session):
    from booking.models import DemoDriver

    refresh = RefreshToken.for_user(session.user)
    refresh["sid"] = str(session.pk)
    refresh.set_exp(from_time=session.expires_at, lifetime=timedelta())
    session.refresh_jti = refresh["jti"]
    session.save()
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "role": "driver" if DemoDriver.objects.filter(user=session.user).exists() else "passenger",
        "access_expires_in": int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
    }


def _invited(phone):
    phones = settings.OTP_ALLOWED_PHONES
    return phones is None or phone in phones


def active_sessions(user_id):
    sessions = PhoneSession.objects.filter(
        user_id=user_id, user__is_active=True, user__is_staff=False, user__is_superuser=False,
        revoked_at__isnull=True, expires_at__gt=timezone.now(),
    )
    phones = settings.OTP_ALLOWED_PHONES
    return sessions if phones is None else sessions.filter(user__phone_e164__in=phones)


def _refresh_token(encoded):
    try:
        token = RefreshToken(encoded)
        return token, UUID(token["sid"]), UUID(token["user_id"])
    except (TokenError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise BookingError(401, "session_invalid", "Sign in again.") from exc


@transaction.atomic
def refresh_session(encoded):
    token, session_id, user_id = _refresh_token(encoded)
    session = active_sessions(user_id).select_related("user").select_for_update().filter(pk=session_id).first()
    if not session or not compare_digest(session.refresh_jti, token["jti"]):
        raise BookingError(401, "session_invalid", "Sign in again.")
    return _pair(session)


def revoke_session(encoded):
    token, session_id, user_id = _refresh_token(encoded)
    # A replaced refresh token cannot revoke the current credential.
    active_sessions(user_id).filter(pk=session_id, refresh_jti=token["jti"]).update(revoked_at=timezone.now())
