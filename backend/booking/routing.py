import json
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from math import ceil

from django.conf import settings

from .contracts import BookingError
from .demo_routes import demo_route


@dataclass(frozen=True)
class RouteEstimate:
    distance_m: int
    duration_s: int
    provider: str


def estimate_route(origin, destination):
    if origin.pk == destination.pk:
        raise BookingError(422, "route_unavailable", "Choose two distinct stops.")
    if settings.ROUTING_PROVIDER == "fixture":
        measurements = demo_route(origin.pk, destination.pk)
        if measurements is None:
            raise BookingError(422, "route_unavailable", "No local fixture for these stops.")
        return RouteEstimate(*measurements, "local_demo_fixture")
    return _osrm_route(origin.point, destination.point)


def _osrm_route(pickup, destination):
    coordinates = f"{pickup.x:.7f},{pickup.y:.7f};{destination.x:.7f},{destination.y:.7f}"
    path = f"/route/v1/driving/{coordinates}?overview=false&radiuses=180;180&generate_hints=false"
    connection = HTTPConnection("router", 5000, timeout=2.5)
    try:
        connection.request("GET", path, headers={"Accept": "application/json"})
        response = connection.getresponse()
        payload = json.loads(response.read(65536))
        if response.status in (200, 400) and payload.get("code") in {"NoRoute", "NoSegment"}:
            raise BookingError(422, "route_unavailable", "No car route between these stops.")
        if response.status != 200 or payload.get("code") != "Ok":
            raise ValueError("Unexpected OSRM response.")
        selected = payload["routes"][0]
        distance, duration = selected["distance"], selected["duration"]
        if type(distance) not in (int, float) or type(duration) not in (int, float):
            raise ValueError("Invalid route measurement units.")
        if not (0 < distance <= 30_000 and 0 < duration <= 7_200):
            raise ValueError("Route measures outside the local service limits.")
    except (OSError, HTTPException, ValueError, AttributeError, KeyError, IndexError, TypeError) as exc:
        raise BookingError(503, "routing_unavailable", "Route estimates are temporarily unavailable.") from exc
    finally:
        connection.close()
    return RouteEstimate(ceil(distance), ceil(duration), "osrm_osm_261120")
