from http.client import HTTPConnection, HTTPException

from django.conf import settings
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from redis.exceptions import RedisError

from .redis_client import redis_client


def _router_ready():
    router = HTTPConnection("router", 5000, timeout=2)
    try:
        router.request("GET", "/nearest/v1/driving/60.356410,41.378631")
        return router.getresponse().status == 200
    finally:
        router.close()


@require_GET
def ready(_request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        services_ready = redis_client(settings.REALTIME_REDIS_URL).ping() and (
            settings.ROUTING_PROVIDER != "osrm" or _router_ready()
        )
    except (DatabaseError, RedisError, OSError, HTTPException):
        services_ready = False
    response = JsonResponse(
        {"status": "ready" if services_ready else "unavailable"},
        status=200 if services_ready else 503,
    )
    response["Cache-Control"] = "no-store"
    return response
