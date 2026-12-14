import os

from channels.routing import ProtocolTypeRouter, URLRouter
from django.conf import settings
from django.core.asgi import get_asgi_application
from django.urls import path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_application = get_asgi_application()

from booking.consumers import RideConsumer


ride_sockets = URLRouter([
    path("ws/rides/<uuid:ride_id>/", RideConsumer.as_asgi()),
])


async def websocket_application(scope, receive, send):
    proxy = getattr(settings, "TRUSTED_PROXY_IP", None)
    if proxy:
        headers = dict(scope["headers"])
        if (not scope.get("client") or scope["client"][0] != proxy
                or headers.get(b"x-forwarded-proto") != b"https"
                or headers.get(b"host", b"").decode("latin-1") not in settings.ALLOWED_HOSTS):
            await send({"type": "websocket.close", "code": 4403})
            return
    await ride_sockets(scope, receive, send)


application = ProtocolTypeRouter({
    "http": django_application,
    "websocket": websocket_application,
})
