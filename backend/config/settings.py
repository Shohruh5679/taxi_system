from .base import *

if os.environ.get("KHIVA_LOCAL_DEMO") != "1":
    raise ImproperlyConfigured("These settings are for the loopback development stack only.")

ALLOW_DEMO_TOKENS = os.environ.get("KHIVA_ALLOW_DEMO_TOKENS", "1") == "1"
ALLOW_DEMO_FIXTURES = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "10.0.2.2", "testserver"]
LOCAL_WEB_ORIGINS = {"http://localhost:8080", "http://127.0.0.1:8080"}
MIDDLEWARE = [*MIDDLEWARE, "config.middleware.LocalWebDemoCors"]
