from datetime import timedelta

from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import connection
from django.db.models.functions import Now

from .contracts import BookingError
from .models import DemoDriver, DriverLocation, Ride
from .realtime import TERMINAL_STATES, publish_ride_change


FRESHNESS = timedelta(seconds=30)
MAX_DEVICE_AGE = timedelta(seconds=60)
FUTURE_TOLERANCE = timedelta(seconds=30)
MIN_INTERVAL = timedelta(seconds=1)
POSITION_RETENTION = timedelta(minutes=5)


def database_now():
    with connection.cursor() as cursor:
        cursor.execute("SELECT statement_timestamp()")
        return cursor.fetchone()[0]


def verified_fields(driver, payload, now, *, initial=False):
    sample = payload["point"]
    point = Point(float(sample["lng"]), float(sample["lat"]), srid=4326)
    timestamp = payload["recorded_at"]
    maximum_age = FRESHNESS if initial else MAX_DEVICE_AGE
    if timestamp < now - maximum_age or timestamp > now + FUTURE_TOLERANCE:
        raise BookingError(422, "gps_sample_time", "Send a fresh location sample.")
    if not driver.area.boundary.covers(point):
        raise BookingError(422, "gps_outside_area", "This location is outside the service area.")
    return {
        "point": point,
        "accuracy_m": float(payload["accuracy_m"]),
        "recorded_at": timestamp,
    }


def is_fresh(position, now):
    return (
        position is not None
        and position.point is not None
        and position.received_at >= now - FRESHNESS
        and position.recorded_at >= now - FRESHNESS
    )


def start_gps(driver, payload, now):
    fields = verified_fields(driver, payload, now, initial=True)
    return DriverLocation.objects.update_or_create(
        driver=driver,
        defaults={**fields, "received_at": now, "sequence": 0},
    )[0]


def save_sample(driver, payload):
    if (
        not driver.online
        or driver.location_mode != DemoDriver.LocationMode.GPS
        or driver.tracking_epoch != payload["tracking_epoch"]
    ):
        raise BookingError(409, "gps_session_changed", "Go online again to share location.")
    latest = DriverLocation.objects.filter(driver=driver).first()
    if latest is None:
        raise BookingError(409, "gps_session_changed", "Go online again to share location.")

    sequence = payload["seq"]
    if sequence == latest.sequence:
        point = payload["point"]
        if (
            latest.point is not None
            and latest.recorded_at == payload["recorded_at"]
            and latest.point.x == float(point["lng"])
            and latest.point.y == float(point["lat"])
            and latest.accuracy_m == float(payload["accuracy_m"])
        ):
            return acknowledgement(latest)
    if sequence <= latest.sequence or payload["recorded_at"] <= latest.recorded_at:
        raise BookingError(409, "gps_sample_old", "Ignore old or out-of-order location data.")
    now = database_now()
    if now - latest.received_at < MIN_INTERVAL:
        raise BookingError(429, "gps_rate_limited", "Wait before sending another location sample.")
    fields = verified_fields(driver, payload, now)
    latest.sequence = sequence
    latest.received_at = now
    for name, value in fields.items():
        setattr(latest, name, value)
    latest.save(update_fields=[*fields, "sequence", "received_at"])
    ride_id = Ride.objects.filter(driver=driver).exclude(
        status__in=TERMINAL_STATES,
    ).values_list("id", flat=True).first()
    if ride_id is not None:
        publish_ride_change(ride_id)
    return acknowledgement(latest)


def acknowledgement(position):
    return {"accepted_seq": position.sequence, "received_at": position.received_at.isoformat()}


def ride_tracking(driver, now):
    if driver.location_mode != DemoDriver.LocationMode.GPS:
        return {"source": "demo", "point": None, "stale": False}
    position = getattr(driver, "live_position", None) if driver.online else None
    return {
        "source": "gps",
        "point": {"lat": position.point.y, "lng": position.point.x}
        if position and position.point and position.received_at >= now - POSITION_RETENTION
        else None,
        "accuracy_m": position.accuracy_m if position else None,
        "recorded_at": position.recorded_at.isoformat() if position else None,
        "received_at": position.received_at.isoformat() if position else None,
        "stale": not is_fresh(position, now),
    }


def prune_positions():
    # Keep the sequence watermark for reconnects, while discarding exact coordinates.
    DriverLocation.objects.filter(
        received_at__lt=Now() - POSITION_RETENTION, point__isnull=False,
    ).update(point=None)


def ensure_near(driver, target, radius_m):
    if driver.location_mode != DemoDriver.LocationMode.GPS:
        return
    # Arrival and completion may race a location update, so use the same driver lock.
    DemoDriver.objects.select_for_update().get(pk=driver.pk)
    now = database_now()
    position = DriverLocation.objects.filter(driver=driver).first()
    if not is_fresh(position, now):
        raise BookingError(409, "gps_location_stale", "Wait for a fresh GPS position.")
    if not DriverLocation.objects.filter(
        pk=position.pk, point__dwithin=(target, D(m=radius_m)),
    ).exists():
        raise BookingError(409, "gps_too_far", "Move closer to the stop before continuing.")
