import hashlib
import json
from secrets import compare_digest
from datetime import timedelta
from fractions import Fraction
from math import ceil

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from . import billing, realtime, tracking
from .contracts import BookingError, money
from .models import DemoDriver, FareBreakdown, FareQuote, IdempotencyRecord, PickupPoint, PricingRule, Ride
from .models import RideCategory, RideOffer, RideStatusHistory, ServiceArea
from .routing import estimate_route


TERMS = {"payment_method": "cash", "fixed_price": True, "demo": True}
CANCELLABLE_STATES = [
    Ride.Status.SEARCHING, Ride.Status.OFFERED, Ride.Status.ACCEPTED,
    Ride.Status.DRIVER_ARRIVING, Ride.Status.DRIVER_ARRIVED,
]
ASSIGNED_STATES = [
    Ride.Status.ACCEPTED, Ride.Status.DRIVER_ARRIVING, Ride.Status.DRIVER_ARRIVED,
    Ride.Status.IN_PROGRESS,
]
ACTIVE_STATES = [Ride.Status.DRAFT, *CANCELLABLE_STATES, Ride.Status.IN_PROGRESS]
SEARCH_DURATION = timedelta(seconds=120)
PIN_LIMIT = 5

# Every driver action has exactly one allowed starting status.
DRIVER_ACTIONS = {
    "arriving": (Ride.Status.ACCEPTED, Ride.Status.DRIVER_ARRIVING),
    "arrived": (Ride.Status.DRIVER_ARRIVING, Ride.Status.DRIVER_ARRIVED),
    "start": (Ride.Status.DRIVER_ARRIVED, Ride.Status.IN_PROGRESS),
    "complete": (Ride.Status.IN_PROGRESS, Ride.Status.COMPLETED),
}


def point_view(point, label):
    return {"lat": point.y, "lng": point.x, "label": label}


def ride_view(ride, *, can_cancel=True, driver_actions=False, include_tracking=False):
    actions = []
    if can_cancel and ride.status in CANCELLABLE_STATES:
        actions.append("cancel")
    if driver_actions:
        actions.extend(
            action for action, (source, _) in DRIVER_ACTIONS.items() if source == ride.status
        )
        if ride.pickup_pin_attempts >= PIN_LIMIT and "start" in actions:
            actions.remove("start")
    timestamps = {"created_at": ride.created_at.isoformat()}
    for name in ("arrived_at", "started_at", "completed_at"):
        value = getattr(ride, name)
        if value is not None:
            timestamps[name] = value.isoformat()
    payment = getattr(ride, "payment", None) if ride.status == Ride.Status.COMPLETED else None
    return {
        "id": str(ride.id),
        "version": ride.version,
        "status": ride.status,
        "category": str(ride.quote.rule.category_id),
        "service_area_id": str(ride.quote.rule.area_id),
        "pickup": point_view(ride.quote.pickup, ride.quote.pickup_label),
        "destination": point_view(ride.quote.destination, ride.quote.destination_label),
        "booked_fare": money(ride.booked_fare_minor),
        "payment_summary": billing.payment_view(payment) if payment else None,
        "timestamps": timestamps,
        "terminal_reason": ride.terminal_reason or None,
        "allowed_actions": actions,
        "pickup_pin_locked": ride.status == Ride.Status.DRIVER_ARRIVED
        and ride.pickup_pin_attempts >= PIN_LIMIT,
        "tracking": tracking.ride_tracking(ride.driver, timezone.now())
        if include_tracking and ride.driver_id and ride.status in ASSIGNED_STATES else None,
        "driver": {
            "display_name": ride.driver.display_name,
            "vehicle": ride.driver.vehicle,
            "plate": ride.driver.plate,
        } if ride.driver_id else None,
    }


def transition_ride(ride, status, actor=None, reason=""):
    ride.status = status
    ride.version += 1
    if status in [Ride.Status.CANCELLED, Ride.Status.NO_DRIVER_FOUND]:
        ride.terminal_reason = reason
    fields = ["status", "version", "terminal_reason", "driver"]
    milestone = {
        Ride.Status.DRIVER_ARRIVED: "arrived_at",
        Ride.Status.IN_PROGRESS: "started_at",
        Ride.Status.COMPLETED: "completed_at",
    }.get(status)
    if milestone:
        setattr(ride, milestone, timezone.now())
        fields.append(milestone)
    ride.save(update_fields=fields)
    RideStatusHistory.objects.create(
        ride=ride, actor=actor, status=status, version=ride.version, reason=reason
    )
    realtime.publish_ride_change(ride.pk)


def require_passenger(actor):
    if DemoDriver.objects.filter(user=actor).exists():
        raise BookingError(403, "passenger_required", "Use a passenger account for this action.")


def calculate_fare(rule, distance_m, duration_s):
    # Rational arithmetic avoids premature rounding, including repeating divisions.
    raw = (
        rule.base_minor
        + Fraction(rule.per_km_minor * distance_m, 1000)
        + Fraction(rule.per_minute_minor * duration_s, 60)
    ) * Fraction(rule.multiplier_bps, 10_000)
    rounded = ceil(Fraction(max(rule.minimum_minor, raw), rule.increment_minor))
    return rounded * rule.increment_minor


def create_quote(actor, payload):
    require_passenger(actor)
    pickup = Point(float(payload["pickup"]["lng"]), float(payload["pickup"]["lat"]), srid=4326)
    destination = Point(
        float(payload["destination"]["lng"]), float(payload["destination"]["lat"]), srid=4326
    )
    area = ServiceArea.objects.filter(
        enabled=True, boundary__covers=pickup
    ).filter(boundary__covers=destination).order_by("id").first()
    if area is None:
        raise BookingError(422, "outside_service_area", "Both points must be in the service area.")
    origin = PickupPoint.objects.filter(area=area, active=True, point=pickup).first()
    end = PickupPoint.objects.filter(area=area, active=True, point=destination).first()
    if origin is None or end is None:
        raise BookingError(422, "route_unavailable", "Choose two distinct demo stops.")
    category = RideCategory.objects.filter(id=payload["category_id"], active=True).first()
    rule = PricingRule.objects.filter(area=area, category=category, active=True).first()
    if rule is None:
        raise BookingError(422, "category_unavailable", "No fare is configured for this category.")
    route = estimate_route(origin, end)
    distance, duration = route.distance_m, route.duration_s
    amount = calculate_fare(rule, distance, duration)
    quote = FareQuote.objects.create(
        passenger=actor,
        rule=rule,
        pickup=origin.point,
        destination=end.point,
        pickup_label=origin.label,
        destination_label=end.label,
        provider=route.provider,
        distance_m=distance,
        duration_s=duration,
        amount_minor=amount,
        commission_bps=billing.DEMO_COMMISSION_BPS,
        calculation={
            "rule_version": rule.version,
            "base_minor": rule.base_minor,
            "minimum_minor": rule.minimum_minor,
            "per_km_minor": rule.per_km_minor,
            "per_minute_minor": rule.per_minute_minor,
            "multiplier_bps": rule.multiplier_bps,
            "increment_minor": rule.increment_minor,
        },
        expires_at=timezone.now() + timedelta(seconds=120),
    )
    return {
        "quote_id": str(quote.id),
        "fare": money(quote.amount_minor),
        "distance_m": distance,
        "duration_s": duration,
        "expires_at": quote.expires_at.isoformat(),
        "rule_version": rule.version,
        "terms": TERMS,
    }


@transaction.atomic
def execute_command(actor, route, key, payload, command, *, sensitive=False):
    """Serialize the actor's mutations and commit the response with the write."""
    locked_actor = get_user_model().objects.select_for_update().get(pk=actor.pk)
    if not locked_actor.is_active:
        raise BookingError(403, "forbidden", "Account is inactive.")
    encoded = json.dumps(payload, default=str, sort_keys=True, separators=(",", ":"))
    request_hash = (
        salted_hmac("khiva.command.pickup", encoded, algorithm="sha256").hexdigest()
        if sensitive else hashlib.sha256(encoded.encode()).hexdigest()
    )
    saved = IdempotencyRecord.objects.filter(actor=actor, route=route, key=key).first()
    if saved is not None:
        if saved.request_hash != request_hash:
            raise BookingError(409, "idempotency_conflict", "The key belongs to a different request.")
        return saved.response
    result = command()
    IdempotencyRecord.objects.create(
        actor=actor, route=route, key=key, request_hash=request_hash, response=result
    )
    return result


def create_ride(actor, quote_id):
    require_passenger(actor)
    quote = (
        FareQuote.objects.select_related("rule__area", "rule__category")
        .filter(id=quote_id, passenger=actor)
        .first()
    )
    if quote is None:
        raise BookingError(404, "quote_not_found", "Quote not found.")
    if Ride.objects.filter(quote=quote).exists():
        raise BookingError(409, "quote_already_booked", "This quote was already used.")
    if quote.expires_at <= timezone.now():
        raise BookingError(409, "quote_expired", "Request a fresh quote.")
    if not quote.rule.area.enabled or not quote.rule.category.active:
        raise BookingError(422, "category_unavailable", "Booking is unavailable for this quote.")
    if Ride.objects.filter(passenger=actor, status__in=ACTIVE_STATES).exists():
        raise BookingError(409, "active_ride_exists", "A ride is already active.")
    ride = Ride.objects.create(
        passenger=actor,
        quote=quote,
        status=Ride.Status.SEARCHING,
        version=2,
        booked_fare_minor=quote.amount_minor,
        search_deadline=timezone.now() + SEARCH_DURATION,
    )
    RideStatusHistory.objects.bulk_create(
        [
            RideStatusHistory(ride=ride, actor=actor, status=Ride.Status.DRAFT, version=1),
            RideStatusHistory(ride=ride, actor=actor, status=ride.status, version=2),
        ]
    )
    return ride_view(ride)


def cancel_ride(actor, ride_id, version, reason):
    ride = (
        Ride.objects.select_related("quote__rule")
        .select_for_update(of=("self",))
        .filter(id=ride_id, passenger=actor)
        .first()
    )
    if ride is None:
        raise BookingError(404, "ride_not_found", "Ride not found.")
    if ride.version != version or ride.status not in CANCELLABLE_STATES:
        raise BookingError(409, "ride_changed", "Refresh the ride before continuing.")
    RideOffer.objects.filter(ride=ride, status=RideOffer.Status.PENDING).update(
        status=RideOffer.Status.REVOKED
    )
    transition_ride(ride, Ride.Status.CANCELLED, actor, reason)
    return ride_view(ride)


def pickup_pin(ride_id):
    digest = salted_hmac("khiva.ride.pickup", str(ride_id), algorithm="sha256").hexdigest()
    return f"{int(digest, 16) % 10_000:04d}"


def apply_driver_action(actor, ride_id, action, version, pin=None):
    # The command locks the actor first, then this ride, just like offer acceptance.
    ride = (
        Ride.objects.select_related("quote__rule", "driver")
        .select_for_update(of=("self",))
        .filter(id=ride_id, driver__user=actor)
        .first()
    )
    if ride is None:
        raise BookingError(404, "ride_not_found", "Ride not found.")
    source, target = DRIVER_ACTIONS[action]
    if ride.status != source or ride.version != version:
        raise BookingError(409, "ride_changed", "Refresh the ride before continuing.")
    if action == "arrived":
        tracking.ensure_near(ride.driver, ride.quote.pickup, 150)
    if action == "complete":
        tracking.ensure_near(ride.driver, ride.quote.destination, 300)
    if action == "start":
        if ride.pickup_pin_attempts >= PIN_LIMIT:
            return {"pin_error": "pickup_pin_locked", "remaining_attempts": 0}
        if not compare_digest(pickup_pin(ride.id), pin):
            ride.pickup_pin_attempts += 1
            ride.save(update_fields=["pickup_pin_attempts"])
            remaining = PIN_LIMIT - ride.pickup_pin_attempts
            # Commit the attempt and its idempotency record before returning an API error.
            return {
                "pin_error": "pickup_pin_incorrect" if remaining else "pickup_pin_locked",
                "remaining_attempts": remaining,
            }
    transition_ride(ride, target, actor)
    if action == "complete":
        FareBreakdown.objects.create(
            ride=ride, quote=ride.quote, amount_minor=ride.booked_fare_minor,
            calculation={
                **ride.quote.calculation,
                "distance_m": ride.quote.distance_m,
                "duration_s": ride.quote.duration_s,
            },
        )
        billing.create_cash_accrual(ride, actor)
    return ride_view(ride, can_cancel=False, driver_actions=True)
