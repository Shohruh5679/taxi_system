import re
from ipaddress import ip_address
from urllib.parse import urlsplit

from .base import *


def require_secret(name):
    value = os.environ.get(name, "")
    if len(value) < 32:
        raise ImproperlyConfigured(f"Configure an independent secret for {name} (at least 32 characters).")
    return value


SECRET_KEY = require_secret("DJANGO_SECRET_KEY")
jwt_key = require_secret("KHIVA_JWT_SIGNING_KEY")
database_password = require_secret("POSTGRES_PASSWORD")
if len({SECRET_KEY, jwt_key, database_password}) != 3:
    raise ImproperlyConfigured("Staging requires separate Django, JWT and database secrets.")
SIMPLE_JWT = {**SIMPLE_JWT, "SIGNING_KEY": jwt_key, "ISSUER": "khiva-taxi-staging"}

host = os.environ.get("KHIVA_STAGING_HOST", "").lower()
if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?", host):
    raise ImproperlyConfigured("KHIVA_STAGING_HOST must be a single DNS hostname.")
ALLOWED_HOSTS = [host]
try:
    TRUSTED_PROXY_IP = str(ip_address(os.environ["KHIVA_PROXY_IP"]))
except (KeyError, ValueError):
    raise ImproperlyConfigured("KHIVA_PROXY_IP must identify the staging reverse proxy.") from None

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_REFERRER_POLICY = "no-referrer"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
MIDDLEWARE = [
    "config.middleware.StagingProxyHeaders",
    *MIDDLEWARE,
    "django.middleware.csrf.CsrfViewMiddleware",
]

DATABASES["default"]["OPTIONS"] = {"connect_timeout": 3}
if ROUTING_PROVIDER != "osrm":
    raise ImproperlyConfigured("Staging requires OSRM routing.")

sms_provider = os.environ.get("KHIVA_SMS_PROVIDER", "gateway")
if sms_provider == "eskiz":
    OTP_DELIVERY_BACKEND = "accounts.sms.EskizSmsBackend"
    if not all(ESKIZ_SMS.values()) or ESKIZ_SMS["template"].count("{code}") != 1:
        raise ImproperlyConfigured("Configure the Eskiz API credentials, sender and approved OTP template.")
elif sms_provider == "gateway":
    OTP_DELIVERY_BACKEND = "accounts.sms.HttpSmsBackend"
    try:
        sms_url = urlsplit(OTP_SMS_ENDPOINT)
        sms_port = sms_url.port
    except ValueError:
        raise ImproperlyConfigured("Configure a valid HTTPS SMS gateway URL.") from None
    if (sms_url.scheme != "https" or not sms_url.hostname or sms_url.username
            or sms_url.password or sms_url.query or sms_url.fragment or not OTP_SMS_BEARER):
        raise ImproperlyConfigured("Configure the HTTPS SMS gateway and its bearer credential.")
else:
    raise ImproperlyConfigured("KHIVA_SMS_PROVIDER must be eskiz or gateway.")

OTP_ALLOWED_PHONES = frozenset(
    item.strip() for item in os.environ.get("KHIVA_OTP_ALLOWED_PHONES", "").split(",") if item.strip()
)
if not OTP_ALLOWED_PHONES or not all(re.fullmatch(r"\+998[0-9]{9}", phone) for phone in OTP_ALLOWED_PHONES):
    raise ImproperlyConfigured("Configure a pilot phone allowlist in +998 format.")
