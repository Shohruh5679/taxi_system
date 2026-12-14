import os
from datetime import timedelta

from django.core.exceptions import ImproperlyConfigured

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = False
ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"
LOCAL_WEB_ORIGINS = set()
ALLOW_DEMO_TOKENS = False
ALLOW_DEMO_FIXTURES = False
OTP_ALLOWED_PHONES = None
REALTIME_REDIS_URL = os.environ.get("KHIVA_REDIS_URL", "redis://redis:6379/0")
ROUTING_PROVIDER = os.environ.get("KHIVA_ROUTING_PROVIDER", "fixture")
if ROUTING_PROVIDER not in {"fixture", "osrm"}:
    raise ImproperlyConfigured("KHIVA_ROUTING_PROVIDER must be fixture or osrm.")
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [{"address": REALTIME_REDIS_URL, "socket_connect_timeout": 1, "socket_timeout": 6}],
            "expiry": 10,
            "group_expiry": 1900,
        },
    },
}
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.gis",
    "rest_framework",
    "rest_framework.authtoken",
    "accounts",
    "booking",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": "khiva",
        "USER": "khiva",
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}
AUTH_USER_MODEL = "accounts.User"
OTP_DELIVERY_BACKEND = os.environ.get("KHIVA_OTP_DELIVERY_BACKEND", "")
OTP_SMS_ENDPOINT = os.environ.get("KHIVA_SMS_ENDPOINT", "")
OTP_SMS_BEARER = os.environ.get("KHIVA_SMS_BEARER", "")
ESKIZ_SMS = {
    "email": os.environ.get("KHIVA_ESKIZ_EMAIL", ""),
    "password": os.environ.get("KHIVA_ESKIZ_PASSWORD", ""),
    "sender": os.environ.get("KHIVA_ESKIZ_SENDER", ""),
    "template": os.environ.get("KHIVA_ESKIZ_OTP_TEMPLATE", ""),
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=5),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    "SIGNING_KEY": os.environ.get("KHIVA_JWT_SIGNING_KEY") or SECRET_KEY,
    "ISSUER": "khiva-taxi",
    "AUDIENCE": "khiva-mobile",
}
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["accounts.auth.BookingAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "EXCEPTION_HANDLER": "booking.views.api_exception_handler",
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TIME_ZONE = "Asia/Tashkent"
USE_TZ = True
