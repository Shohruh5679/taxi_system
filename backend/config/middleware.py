from ipaddress import ip_address

from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import patch_vary_headers


class StagingProxyHeaders:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        meta = request.META
        client = meta.pop("HTTP_X_REAL_IP", "")
        scheme = meta.pop("HTTP_X_FORWARDED_PROTO", "")
        if meta.get("REMOTE_ADDR") == settings.TRUSTED_PROXY_IP and scheme == "https":
            try:
                address = str(ip_address(client))
            except ValueError:
                return HttpResponse(status=400)
            meta["REMOTE_ADDR"] = address
            meta["HTTP_X_FORWARDED_PROTO"] = scheme
        return self.get_response(request)


class LocalWebDemoCors:
    """Allow only the documented loopback Flutter Web demo origin."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        if not request.path.startswith("/api/v1/"):
            return self.get_response(request)

        allowed = origin in settings.LOCAL_WEB_ORIGINS
        response = (
            HttpResponse(status=204)
            if allowed and request.method == "OPTIONS"
            else self.get_response(request)
        )
        patch_vary_headers(response, ["Origin"])
        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Methods"] = "GET, POST, PUT, OPTIONS"
            response["Access-Control-Allow-Headers"] = (
                "Authorization, Content-Type, Idempotency-Key"
            )
        return response
