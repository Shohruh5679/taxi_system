from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.measure import D
from django.db import transaction
from django.db.models import Case, Q, When
from django.db.models.functions import Now

from .models import DemoDriver, DriverLocation, Ride, RideOffer
from .services import ASSIGNED_STATES, BookingError, SEARCH_DURATION, money, ride_view, transition_ride
from .tracking import FRESHNESS, database_now, is_fresh, prune_positions, start_gps

OFFER_DURATION = timedelta(seconds=20)
MAX_OFFERS = 6
MAX_DISTANCE_M = 6000
SEARCH_STATES = [Ride.Status.SEARCHING, Ride.Status.OFFERED]


def deadline(ride):
    # Rides created before the dispatch migration retain their original search window.
    return ride.search_deadline or ride.created_at + SEARCH_DURATION


def locked_ride(ride_id):
    return (
        Ride.objects.select_related("quote__rule__area", "quote__rule__category")
        .select_for_update(of=("self",))
        .filter(pk=ride_id)
        .first()
    )


def driver_for(user, *, lock=False):
    candidates = DemoDriver.objects.select_for_update() if lock else DemoDriver.objects
    driver = candidates.filter(user=user).first()
    if driver is None:
        raise BookingError(403, "driver_required", "A demo driver account is required.")
    return driver


def busy(driver):
    return Ride.objects.filter(driver=driver, status__in=ASSIGNED_STATES).exists()


def availability(driver):
    position = getattr(driver, "live_position", None) if driver.tracking_epoch else None
    return {
        "state": "busy" if busy(driver) else ("online" if driver.online else "offline"),
        "version": driver.version,
        "display_name": driver.display_name,
        "location_mode": driver.location_mode,
        "tracking_epoch": str(driver.tracking_epoch) if driver.tracking_epoch else None,
        "last_seq": position.sequence if position else None,
        "location_stale": driver.online and driver.location_mode == DemoDriver.LocationMode.GPS
        and not is_fresh(position, database_now()),
    }


def set_availability(user, state, expected_version, initial_location=None):
    driver = driver_for(user, lock=True)
    if driver.version != expected_version:
        raise BookingError(409, "availability_changed", "Refresh the driver status.")
    if state == "online" and not initial_location and not settings.ALLOW_DEMO_FIXTURES:
        raise BookingError(422, "gps_location_required", "Send a current location to go online.")
    mode = DemoDriver.LocationMode.GPS if initial_location else DemoDriver.LocationMode.DEMO
    if busy(driver) and (state == "offline" or mode != driver.location_mode):
        raise BookingError(409, "driver_busy", "An assigned ride is still active.")
    online = state == "online"
    changed = driver.online != online or (
        online and (initial_location is not None or mode != driver.location_mode)
    )
    if online and initial_location:
        start_gps(driver, initial_location, database_now())
        driver.tracking_epoch = uuid4()
        driver.location_mode = mode
    elif not online or mode != driver.location_mode:
        DriverLocation.objects.filter(driver=driver).delete()
        driver.tracking_epoch = None
        if online:
            driver.location_mode = mode
    if changed:
        driver.online = online
        driver.version += 1
        driver.save(update_fields=["online", "version", "location_mode", "tracking_epoch"])
    return availability(driver)


def offer_view(offer):
    area = offer.ride.quote.rule.area
    category = offer.ride.quote.rule.category
    return {
        "id": str(offer.id),
        "ride_id": str(offer.ride_id),
        "ride_version": offer.ride_version,
        "pickup_area": area.name,
        "destination_area": area.name,
        "distance_m": offer.distance_m,
        "category": category.label,
        "fare": money(offer.ride.booked_fare_minor),
        "expires_at": offer.expires_at.isoformat(),
        "status": offer.status,
    }


def pending_offers(user):
    driver = driver_for(user)
    if not driver.online:
        return []
    offers = (
        RideOffer.objects.filter(
            driver=driver, status=RideOffer.Status.PENDING, expires_at__gt=Now(),
            ride__status=Ride.Status.OFFERED,
        )
        .select_related("ride__quote__rule__area", "ride__quote__rule__category")
        .order_by("expires_at", "id")
    )
    return [offer_view(offer) for offer in offers]


def respond_to_offer(user, offer_id, expected_version, *, accept):
    driver = driver_for(user)
    ride_id = (
        RideOffer.objects.filter(id=offer_id, driver=driver)
        .values_list("ride_id", flat=True)
        .first()
    )
    if ride_id is None:
        raise BookingError(404, "offer_not_found", "Offer not found.")
    ride = locked_ride(ride_id)
    driver = driver_for(user, lock=True)
    offer = RideOffer.objects.select_for_update().get(id=offer_id)
    now = database_now()
    if (
        offer.status != RideOffer.Status.PENDING
        or ride.status != Ride.Status.OFFERED
        or ride.version != expected_version
        or offer.ride_version != expected_version
        or now >= min(offer.expires_at, deadline(ride))
        or not eligible(driver, ride, now)
    ):
        raise BookingError(409, "offer_unavailable", "The offer is no longer available.")
    offer.status = RideOffer.Status.ACCEPTED if accept else RideOffer.Status.REJECTED
    offer.save(update_fields=["status"])
    if accept:
        ride.driver = driver
        transition_ride(ride, Ride.Status.ACCEPTED, user)
        return ride_view(ride, can_cancel=False, driver_actions=True)
    transition_ride(ride, Ride.Status.SEARCHING, user, "offer_rejected")
    return {"id": str(offer.id), "status": offer.status}


def eligible(driver, ride, now):
    rule = ride.quote.rule
    if not (
        driver.online
        and driver.user.is_active
        and driver.area_id == rule.area_id
        and driver.category_id == rule.category_id
        and rule.area.enabled
        and rule.category.active
        and not busy(driver)
    ):
        return False
    if driver.location_mode == DemoDriver.LocationMode.DEMO:
        return settings.ALLOW_DEMO_FIXTURES
    position = DriverLocation.objects.filter(driver=driver).first()
    return is_fresh(position, now) and DriverLocation.objects.filter(
        pk=position.pk, point__dwithin=(ride.quote.pickup, D(m=MAX_DISTANCE_M)),
    ).exists()


@transaction.atomic
def advance_ride(ride_id):
    ride = locked_ride(ride_id)
    if ride is None or ride.status not in SEARCH_STATES:
        return
    now = database_now()
    pending = (
        RideOffer.objects.select_related("driver__user")
        .filter(ride=ride, status=RideOffer.Status.PENDING)
        .first()
    )
    if pending:
        if now < pending.expires_at and now < deadline(ride) and eligible(pending.driver, ride, now):
            return
        pending.status = (
            RideOffer.Status.EXPIRED if now >= pending.expires_at else RideOffer.Status.REVOKED
        )
        pending.save(update_fields=["status"])
    offered_drivers = RideOffer.objects.filter(ride=ride).values("driver_id")
    if now >= deadline(ride) or offered_drivers.count() >= MAX_OFFERS:
        transition_ride(ride, Ride.Status.NO_DRIVER_FOUND, reason="search_exhausted")
        return
    if ride.status == Ride.Status.OFFERED:
        transition_ride(ride, Ride.Status.SEARCHING, reason="offer_inactive")
    rule = ride.quote.rule
    if not rule.area.enabled or not rule.category.active:
        transition_ride(ride, Ride.Status.NO_DRIVER_FOUND, reason="service_unavailable")
        return
    pickup = ride.quote.pickup
    reserved = RideOffer.objects.filter(status=RideOffer.Status.PENDING).values("driver_id")
    assigned = Ride.objects.filter(status__in=ASSIGNED_STATES).values("driver_id")
    radius = (pickup, D(m=MAX_DISTANCE_M))
    cutoff = now - FRESHNESS
    nearby = Q(
        location_mode=DemoDriver.LocationMode.GPS,
        live_position__received_at__gte=cutoff,
        live_position__recorded_at__gte=cutoff,
        live_position__point__dwithin=radius,
    )
    if settings.ALLOW_DEMO_FIXTURES:
        nearby |= Q(location_mode=DemoDriver.LocationMode.DEMO, location__dwithin=radius)
    driver = (
        DemoDriver.objects.select_related("user")
        .filter(
            area=rule.area, category=rule.category, online=True, user__is_active=True,
        )
        .filter(nearby)
        .exclude(id__in=offered_drivers)
        .exclude(id__in=reserved)
        .exclude(id__in=assigned)
        .annotate(pickup_distance=Case(
            When(location_mode=DemoDriver.LocationMode.GPS, then=Distance("live_position__point", pickup)),
            default=Distance("location", pickup),
        ))
        .select_for_update(skip_locked=True, of=("self",))
        .order_by("pickup_distance", "id")
        .first()
    )
    if driver is None or not eligible(driver, ride, now):
        return
    if RideOffer.objects.filter(driver=driver, status=RideOffer.Status.PENDING).exists():
        return
    now = database_now()
    if now >= deadline(ride):
        transition_ride(ride, Ride.Status.NO_DRIVER_FOUND, reason="search_exhausted")
        return
    transition_ride(ride, Ride.Status.OFFERED)
    RideOffer.objects.create(
        ride=ride, driver=driver, status=RideOffer.Status.PENDING,
        ride_version=ride.version, distance_m=round(driver.pickup_distance.m),
        expires_at=min(now + OFFER_DURATION, deadline(ride)),
    )


def dispatch_cycle():
    prune_positions()
    rides = (
        Ride.objects.filter(status__in=SEARCH_STATES)
        .order_by("created_at", "id")
        .values_list("id", flat=True)[:100]
    )
    for ride_id in list(rides):
        advance_ride(ride_id)
