import uuid

from django.conf import settings
from django.contrib.gis.db import models
from django.db.models import Q


class UuidModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class ServiceArea(UuidModel):
    name = models.CharField(max_length=80)
    version = models.PositiveIntegerField(default=1)
    enabled = models.BooleanField(default=True)
    boundary = models.PolygonField(srid=4326)


class PickupPoint(UuidModel):
    area = models.ForeignKey(ServiceArea, on_delete=models.PROTECT)
    label = models.CharField(max_length=100)
    point = models.PointField(srid=4326)
    active = models.BooleanField(default=True)


class RideCategory(UuidModel):
    label = models.CharField(max_length=80)
    active = models.BooleanField(default=True)


class PricingRule(UuidModel):
    area = models.ForeignKey(ServiceArea, on_delete=models.PROTECT)
    category = models.ForeignKey(RideCategory, on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    active = models.BooleanField(default=True)
    base_minor = models.PositiveBigIntegerField()
    minimum_minor = models.PositiveBigIntegerField()
    per_km_minor = models.PositiveBigIntegerField()
    per_minute_minor = models.PositiveBigIntegerField(default=0)
    multiplier_bps = models.PositiveIntegerField(default=10_000)
    increment_minor = models.PositiveIntegerField(default=10_000)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["area", "category", "version"], name="pricing_rule_version"
            ),
            models.UniqueConstraint(
                fields=["area", "category"],
                condition=Q(active=True),
                name="one_active_pricing_rule",
            ),
            models.CheckConstraint(
                condition=Q(increment_minor__gt=0, multiplier_bps__gt=0),
                name="positive_price_scalars",
            ),
        ]


class FareQuote(UuidModel):
    passenger = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    rule = models.ForeignKey(PricingRule, on_delete=models.PROTECT)
    pickup = models.PointField(srid=4326)
    destination = models.PointField(srid=4326)
    pickup_label = models.CharField(max_length=100)
    destination_label = models.CharField(max_length=100)
    provider = models.CharField(max_length=40)
    distance_m = models.PositiveIntegerField()
    duration_s = models.PositiveIntegerField()
    amount_minor = models.PositiveBigIntegerField()
    commission_bps = models.PositiveSmallIntegerField(default=0)
    calculation = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(commission_bps__lte=10_000), name="quote_commission_cap")
        ]


class DemoDriver(UuidModel):
    class LocationMode(models.TextChoices):
        DEMO = "demo"
        GPS = "gps"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    area = models.ForeignKey(ServiceArea, on_delete=models.PROTECT)
    category = models.ForeignKey(RideCategory, on_delete=models.PROTECT)
    location = models.PointField(srid=4326, geography=True)
    display_name = models.CharField(max_length=80)
    vehicle = models.CharField(max_length=80)
    plate = models.CharField(max_length=20)
    online = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)
    location_mode = models.CharField(max_length=4, choices=LocationMode.choices, default=LocationMode.DEMO)
    tracking_epoch = models.UUIDField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(location_mode="demo", tracking_epoch__isnull=True)
                | Q(location_mode="gps", online=True, tracking_epoch__isnull=False)
                | Q(location_mode="gps", online=False, tracking_epoch__isnull=True),
                name="driver_tracking_epoch_matches_state",
            )
        ]


class DriverLocation(UuidModel):
    driver = models.OneToOneField(DemoDriver, on_delete=models.CASCADE, related_name="live_position")
    point = models.PointField(srid=4326, geography=True, null=True)
    sequence = models.PositiveBigIntegerField(default=0)
    accuracy_m = models.FloatField()
    recorded_at = models.DateTimeField()
    received_at = models.DateTimeField(db_index=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(accuracy_m__gte=0, accuracy_m__lte=100), name="live_position_accuracy"
            )
        ]


class Ride(UuidModel):
    class Status(models.TextChoices):
        DRAFT = "draft"
        SEARCHING = "searching"
        OFFERED = "offered"
        ACCEPTED = "accepted"
        DRIVER_ARRIVING = "driver_arriving"
        DRIVER_ARRIVED = "driver_arrived"
        IN_PROGRESS = "in_progress"
        COMPLETED = "completed"
        CANCELLED = "cancelled"
        NO_DRIVER_FOUND = "no_driver_found"

    passenger = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    driver = models.ForeignKey(DemoDriver, null=True, on_delete=models.PROTECT)
    quote = models.OneToOneField(FareQuote, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=Status.choices)
    version = models.PositiveIntegerField()
    booked_fare_minor = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    search_deadline = models.DateTimeField(null=True)
    arrived_at = models.DateTimeField(null=True)
    started_at = models.DateTimeField(null=True)
    completed_at = models.DateTimeField(null=True)
    pickup_pin_attempts = models.PositiveSmallIntegerField(default=0)
    terminal_reason = models.CharField(max_length=40, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["passenger"],
                condition=Q(status__in=[
                    "draft", "searching", "offered", "accepted",
                    "driver_arriving", "driver_arrived", "in_progress",
                ]),
                name="one_active_ride_per_passenger",
            ),
            models.CheckConstraint(
                condition=Q(status__in=[
                    "draft", "searching", "offered", "accepted", "driver_arriving", "driver_arrived",
                    "in_progress", "completed", "cancelled", "no_driver_found",
                ]),
                name="demo_ride_status_valid",
            ),
            models.UniqueConstraint(
                fields=["driver"],
                condition=Q(status__in=["accepted", "driver_arriving", "driver_arrived", "in_progress"]),
                name="one_active_ride_per_driver",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=[
                    "accepted", "driver_arriving", "driver_arrived", "in_progress", "completed",
                ]) | Q(driver__isnull=False),
                name="assigned_ride_has_driver",
            ),
            models.CheckConstraint(
                condition=~Q(status="completed") | Q(
                    arrived_at__isnull=False, started_at__isnull=False, completed_at__isnull=False,
                ),
                name="completed_ride_has_milestones",
            ),
            models.CheckConstraint(
                condition=Q(pickup_pin_attempts__lte=5), name="pickup_pin_attempts_limit",
            ),
        ]
        indexes = [models.Index(fields=["status", "created_at"], name="ride_dispatch_scan")]


class FareBreakdown(UuidModel):
    ride = models.OneToOneField(Ride, on_delete=models.PROTECT, related_name="final_fare")
    quote = models.ForeignKey(FareQuote, on_delete=models.PROTECT)
    amount_minor = models.PositiveBigIntegerField()
    calculation = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)


class Payment(UuidModel):
    class Status(models.TextChoices):
        PENDING = "pending"
        COLLECTED_REPORTED = "collected_reported"
        DISPUTED = "disputed"

    ride = models.OneToOneField(Ride, on_delete=models.PROTECT)
    amount_minor = models.PositiveBigIntegerField()
    status = models.CharField(max_length=22, choices=Status.choices, default=Status.PENDING)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    reported_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(status="pending", reported_at__isnull=True)
                | Q(status__in=["collected_reported", "disputed"], reported_at__isnull=False),
                name="cash_status_reported_at",
            )
        ]


class PaymentEvent(UuidModel):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    status = models.CharField(max_length=22, choices=Payment.Status.choices)
    reason = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["payment", "version"], name="cash_payment_event_version")
        ]


class DriverEarning(UuidModel):
    ride = models.OneToOneField(Ride, on_delete=models.PROTECT)
    gross_minor = models.PositiveBigIntegerField()
    commission_minor = models.PositiveBigIntegerField()
    net_minor = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(gross_minor=models.F("commission_minor") + models.F("net_minor")),
                name="driver_earning_balanced",
            )
        ]


class CommissionAccrual(UuidModel):
    """Fixed journal pair: debit driver receivable, credit platform revenue."""

    ride = models.OneToOneField(Ride, on_delete=models.PROTECT)
    rate_bps = models.PositiveSmallIntegerField()
    debit_receivable_minor = models.PositiveBigIntegerField()
    credit_revenue_minor = models.PositiveBigIntegerField()
    posted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(rate_bps__lte=10_000), name="accrual_rate_cap"),
            models.CheckConstraint(
                condition=Q(debit_receivable_minor=models.F("credit_revenue_minor")),
                name="commission_journal_balanced",
            ),
        ]


class RideOffer(UuidModel):
    class Status(models.TextChoices):
        PENDING = "pending"
        ACCEPTED = "accepted"
        REJECTED = "rejected"
        EXPIRED = "expired"
        REVOKED = "revoked"

    ride = models.ForeignKey(Ride, on_delete=models.PROTECT)
    driver = models.ForeignKey(DemoDriver, on_delete=models.PROTECT)
    status = models.CharField(max_length=12, choices=Status.choices)
    distance_m = models.PositiveIntegerField()
    ride_version = models.PositiveIntegerField()
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ride", "driver"], name="offer_driver_once_per_ride"),
            models.UniqueConstraint(
                fields=["ride"], condition=Q(status="pending"), name="one_pending_offer_per_ride"
            ),
            models.UniqueConstraint(
                fields=["driver"], condition=Q(status="pending"),
                name="one_pending_offer_per_driver",
            ),
            models.UniqueConstraint(
                fields=["ride"], condition=Q(status="accepted"), name="one_accepted_offer_per_ride"
            ),
        ]


class RideStatusHistory(models.Model):
    ride = models.ForeignKey(Ride, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=Ride.Status.choices)
    version = models.PositiveIntegerField()
    occurred_at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=40, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ride", "version"], name="ride_history_version")
        ]


class IdempotencyRecord(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    route = models.CharField(max_length=80)
    key = models.UUIDField()
    request_hash = models.CharField(max_length=64)
    response = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor", "route", "key"], name="command_once")
        ]
