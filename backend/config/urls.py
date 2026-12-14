from django.http import JsonResponse
from django.urls import include, path

from .health import ready


def live(_request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health/live/", live),
    path("health/ready/", ready),
    path("api/v1/auth/", include("accounts.urls")),
    path("api/v1/", include("booking.urls")),
]
