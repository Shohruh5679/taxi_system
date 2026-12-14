import json
from unittest.mock import patch

from django.test import TestCase, override_settings

from .models import FareQuote
from .tests import demo_client, post, route_payload


@override_settings(ROUTING_PROVIDER="osrm")
class RoadRoutingTests(TestCase):
    def setUp(self):
        self.rider = demo_client("demo-road-routing")

    @patch("booking.routing.HTTPConnection")
    def test_road_measurements_price_the_quote_and_are_frozen_for_booking(self, connect):
        router = connect.return_value
        router.getresponse.return_value.status = 200
        router.getresponse.return_value.read.return_value = json.dumps({
            "code": "Ok", "routes": [{"distance": 3000.25, "duration": 247.7}],
        }).encode()

        result = post(self.rider, "fare-quotes", route_payload())
        self.assertEqual(result.status_code, 201, result.data)
        quote = FareQuote.objects.get(pk=result.data["quote_id"])
        self.assertEqual((quote.distance_m, quote.duration_s, quote.provider), (3001, 248, "osrm_osm_261120"))
        self.assertEqual(quote.amount_minor, 760000)
        connect.assert_called_once_with("router", 5000, timeout=2.5)
        self.assertIn("radiuses=180;180", router.request.call_args.args[1])
        router.close.assert_called_once()

        with override_settings(ROUTING_PROVIDER="fixture"):
            booked = post(self.rider, "rides", {"quote_id": str(quote.pk)})
        self.assertEqual(booked.status_code, 201, booked.data)
        self.assertEqual(booked.data["booked_fare"]["amount_minor"], 760000)
        connect.assert_called_once()

    @patch("booking.routing.HTTPConnection")
    def test_no_route_and_provider_failure_do_not_create_quotes(self, connect):
        router = connect.return_value
        response = router.getresponse.return_value
        response.status = 400
        response.read.return_value = b'{"code":"NoSegment"}'
        missing_route = post(self.rider, "fare-quotes", route_payload())
        self.assertEqual(missing_route.status_code, 422)
        self.assertEqual(missing_route.data["error"]["code"], "route_unavailable")

        router.request.side_effect = TimeoutError
        unavailable = post(self.rider, "fare-quotes", route_payload())
        self.assertEqual(unavailable.status_code, 503)
        self.assertEqual(unavailable.data["error"]["code"], "routing_unavailable")
        self.assertFalse(FareQuote.objects.exists())
