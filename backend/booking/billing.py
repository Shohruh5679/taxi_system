from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Count, Q, Sum
from django.utils import timezone

from .contracts import BookingError, money
from .models import CommissionAccrual, DriverEarning, Payment, PaymentEvent, Ride


DEMO_COMMISSION_BPS = 1_000
LOCAL_ZONE = ZoneInfo("Asia/Tashkent")


def create_cash_accrual(ride, actor):
    # The caller already holds the ride lock inside the completion transaction.
    gross = ride.booked_fare_minor
    rate = ride.quote.commission_bps
    commission = (gross * rate + 5_000) // 10_000
    payment = Payment.objects.create(ride=ride, amount_minor=gross)
    PaymentEvent.objects.create(
        payment=payment, actor=actor, version=payment.version, status=payment.status
    )
    DriverEarning.objects.create(
        ride=ride, gross_minor=gross, commission_minor=commission, net_minor=gross - commission
    )
    CommissionAccrual.objects.create(
        ride=ride, rate_bps=rate, debit_receivable_minor=commission, credit_revenue_minor=commission,
    )


def payment_view(payment):
    return {
        "id": str(payment.id),
        "ride_id": str(payment.ride_id),
        "method": "cash",
        "status": payment.status,
        "version": payment.version,
        "amount": money(payment.amount_minor),
        "reported_at": payment.reported_at.isoformat() if payment.reported_at else None,
    }


def record_cash(actor, payment_id, collected, reason):
    payment = (
        Payment.objects.select_for_update(of=("self",))
        .filter(id=payment_id, ride__driver__user=actor, ride__status=Ride.Status.COMPLETED)
        .first()
    )
    if payment is None:
        raise BookingError(404, "payment_not_found", "Payment not found.")
    target = Payment.Status.COLLECTED_REPORTED if collected else Payment.Status.DISPUTED
    if payment.status != Payment.Status.PENDING:
        event = PaymentEvent.objects.get(payment=payment, version=payment.version)
        if payment.status == target and event.reason == reason:
            return payment_view(payment)
        raise BookingError(409, "cash_report_already_recorded", "The cash report is already on record.")

    payment.status = target
    payment.version += 1
    payment.reported_at = timezone.now()
    payment.save(update_fields=["status", "version", "reported_at"])
    PaymentEvent.objects.create(
        payment=payment, actor=actor, version=payment.version, status=target, reason=reason,
    )
    return payment_view(payment)


def driver_earnings(actor, first=None, last=None):
    today = timezone.localdate(timezone=LOCAL_ZONE)
    last = last or today
    earliest = date(2000, 1, 1)
    if last < earliest or last > today:
        raise BookingError(400, "invalid_date_range", "Choose up to 93 days through today.")
    first = first or last - timedelta(days=29)
    if first < earliest or first > last or (last - first).days >= 93:
        raise BookingError(400, "invalid_date_range", "Choose up to 93 days through today.")
    start = datetime.combine(first, time.min, LOCAL_ZONE)
    stop = datetime.combine(last + timedelta(days=1), time.min, LOCAL_ZONE)
    entries = DriverEarning.objects.filter(
        ride__driver__user=actor, ride__completed_at__gte=start, ride__completed_at__lt=stop,
    )
    totals = entries.aggregate(
        trip_count=Count("id"),
        gross=Sum("gross_minor", default=0),
        commission=Sum("commission_minor", default=0),
        net=Sum("net_minor", default=0),
        pending_cash=Sum("gross_minor", filter=Q(ride__payment__status=Payment.Status.PENDING), default=0),
        reported_cash=Sum(
            "gross_minor", filter=Q(ride__payment__status=Payment.Status.COLLECTED_REPORTED), default=0,
        ),
        disputed_cash=Sum("gross_minor", filter=Q(ride__payment__status=Payment.Status.DISPUTED), default=0),
    )
    count = totals.pop("trip_count")
    return {
        "from": first.isoformat(),
        "to": last.isoformat(),
        "timezone": "Asia/Tashkent",
        "trip_count": count,
        **{name: money(amount) for name, amount in totals.items()},
    }
