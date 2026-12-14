from django.http import JsonResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from .middleware import StagingProxyHeaders


@override_settings(
    TRUSTED_PROXY_IP="172.30.94.2",
    SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
)
class ProxyHeaderTests(SimpleTestCase):
    def test_only_the_configured_proxy_can_set_the_ip_and_scheme(self):
        middleware = StagingProxyHeaders(lambda request: JsonResponse({
            "address": request.META["REMOTE_ADDR"], "secure": request.is_secure(),
        }))
        for remote, expected in (
            ("172.30.94.2", {"address": "198.51.100.12", "secure": True}),
            ("172.30.94.3", {"address": "172.30.94.3", "secure": False}),
        ):
            request = RequestFactory().get(
                "/health/live/", REMOTE_ADDR=remote,
                HTTP_X_REAL_IP="198.51.100.12", HTTP_X_FORWARDED_PROTO="https",
            )
            self.assertJSONEqual(middleware(request).content, expected)
