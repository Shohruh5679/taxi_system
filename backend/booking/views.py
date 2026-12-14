from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from rest_framework.response import Response
from rest_framework.pagination import CursorPagination
from rest_framework.views import APIView, exception_handler

from . import billing, dispatch, realtime, services, tracking
from .models import Payment, PickupPoint, Ride, RideCategory, ServiceArea
from .serializers import (
    AvailabilityInput, CancelInput, CashReportInput, DriverLocationInput, EarningsPeriodInput,
    OfferInput, QuoteInput, RealtimeTicketInput, RideInput, StartRideInput,
)


def api_exception_handler(exc, context):
    if isinstance(exc, services.BookingError):
        return Response(
            {"error": {"code": exc.code, "message": str(exc), "request_id": str(uuid4())}},
            status=exc.status,
        )
    response = exception_handler(exc, context)
    if response is not None:
        codes = {400: "invalid_input", 401: "authentication_required", 403: "forbidden"}
        detail = response.data
        response.data = {
            "error": {
                "code": codes.get(response.status_code, "request_failed"),
                "message": str(detail.get("detail", "Request rejected.")),
                "request_id": str(uuid4()),
                "fields": detail if response.status_code == 400 else {},
            }
        }
    return response


def key_for(request):
    try:
        return UUID(request.headers.get("Idempotency-Key", ""))
    except ValueError as exc:
        raise services.BookingError(
            400, "invalid_idempotency_key", "Provide a UUID Idempotency-Key."
        ) from exc


class ServiceAreas(APIView):
    def get(self, request):
        areas = ServiceArea.objects.filter(enabled=True).order_by("name", "id")
        points_by_area = {}
        for point in PickupPoint.objects.filter(area__in=areas, active=True).order_by("label", "id"):
            points_by_area.setdefault(point.area_id, []).append(
                {"id": str(point.id), **services.point_view(point.point, point.label)}
            )
        return Response({
            "results": [
                {
                    "id": str(area.id),
                    "name": area.name,
                    "version": area.version,
                    "pickup_points": points_by_area.get(area.id, []),
                }
                for area in areas
            ]
        })


class RideCategories(APIView):
    def get(self, request):
        try:
            area = UUID(request.query_params.get("area_id", ""))
        except ValueError as exc:
            raise services.BookingError(400, "invalid_input", "Provide a valid area_id.") from exc
        categories = RideCategory.objects.filter(
            active=True, pricingrule__area_id=area,
            pricingrule__area__enabled=True, pricingrule__active=True,
        ).order_by("label", "id")
        return Response({
            "results": [{"id": str(category.id), "label": category.label} for category in categories]
        })


class FareQuotes(APIView):
    def post(self, request):
        serializer = QuoteInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        result = services.execute_command(
            request.user, "fare-quotes", key_for(request), payload,
            lambda: services.create_quote(request.user, payload),
        )
        return Response(result, status=201)


class BookRide(APIView):
    def post(self, request):
        serializer = RideInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        result = services.execute_command(
            request.user, "rides", key_for(request), payload,
            lambda: services.create_ride(request.user, payload["quote_id"]),
        )
        return Response(result, status=201)


class ActiveRide(APIView):
    def get(self, request):
        ride = (
            Ride.objects.select_related("quote__rule", "driver")
            .filter(Q(passenger=request.user) | Q(driver__user=request.user))
            .filter(status__in=services.ACTIVE_STATES)
            .first()
        )
        response = Response(
            services.ride_view(
                ride,
                can_cancel=ride.passenger_id == request.user.pk,
                driver_actions=ride.passenger_id != request.user.pk,
                include_tracking=True,
            )
            if ride else {"ride": None}
        )
        response["Cache-Control"] = "private, no-store"
        return response


class RealtimeTicket(APIView):
    def post(self, request):
        from redis.exceptions import RedisError

        serializer = RealtimeTicketInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        ride_id = serializer.validated_data["ride_id"]
        origin = request.headers.get("Origin", "")
        if origin and origin not in settings.LOCAL_WEB_ORIGINS:
            raise services.BookingError(403, "origin_forbidden", "Origin is not allowed.")
        status = realtime.ride_status(request.user.pk, ride_id)
        if status is None or status in realtime.TERMINAL_STATES:
            raise services.BookingError(404, "ride_not_found", "Active ride not found.")
        try:
            ticket = realtime.issue_ticket(request.user.pk, request.auth, ride_id, origin)
        except RedisError as exc:
            raise services.BookingError(503, "realtime_unavailable", "Realtime is unavailable.") from exc
        if ticket is None:
            raise services.BookingError(429, "realtime_rate_limited", "Wait before reconnecting.")
        return Response(
            {"ticket": ticket, "expires_in": realtime.TICKET_LIFETIME_S},
            headers={"Cache-Control": "private, no-store"},
        )


class RideDetail(APIView):
    def get(self, request, ride_id):
        ride = (
            Ride.objects.select_related("quote__rule", "driver")
            .filter(Q(passenger=request.user) | Q(driver__user=request.user))
            .filter(id=ride_id)
            .first()
        )
        if ride is None:
            raise services.BookingError(404, "ride_not_found", "Ride not found.")
        passenger = ride.passenger_id == request.user.pk
        data = services.ride_view(
            ride, can_cancel=passenger, driver_actions=not passenger, include_tracking=True,
        )
        if passenger and ride.status == Ride.Status.DRIVER_ARRIVED and not data["pickup_pin_locked"]:
            data["pickup_pin"] = services.pickup_pin(ride.id)
        response = Response(data)
        response["Cache-Control"] = "private, no-store"
        return response


class CompletedRidePagination(CursorPagination):
    page_size = 20
    ordering = ("-completed_at", "-id")


class Rides(BookRide):
    def get(self, request):
        rides = (
            Ride.objects.select_related("quote__rule", "driver", "payment")
            .filter(Q(passenger=request.user) | Q(driver__user=request.user))
            .filter(status=Ride.Status.COMPLETED)
        )
        paginator = CompletedRidePagination()
        page = paginator.paginate_queryset(rides, request, view=self)
        next_link = paginator.get_next_link()
        return Response({
            "results": [services.ride_view(ride, can_cancel=False) for ride in page],
            "next_cursor": parse_qs(urlsplit(next_link).query)["cursor"][0] if next_link else None,
        })


class RideReceipt(APIView):
    def get(self, request, ride_id):
        ride = (
            Ride.objects.select_related("quote", "final_fare", "payment")
            .filter(Q(passenger=request.user) | Q(driver__user=request.user))
            .filter(id=ride_id, status=Ride.Status.COMPLETED)
            .first()
        )
        if ride is None:
            raise services.BookingError(404, "receipt_not_found", "Trip summary not found.")
        final = ride.final_fare
        payment = getattr(ride, "payment", None)
        return Response({
            "ride_id": str(ride.id),
            "receipt_type": "trip_summary",
            "fare": services.money(final.amount_minor),
            "distance_m": ride.quote.distance_m,
            "duration_s": ride.quote.duration_s,
            "completed_at": ride.completed_at.isoformat(),
            "payment": billing.payment_view(payment) if payment else None,
        })


class PaymentDetail(APIView):
    def get(self, request, payment_id):
        payment = (
            Payment.objects.filter(
                Q(ride__passenger=request.user) | Q(ride__driver__user=request.user)
            )
            .filter(id=payment_id)
            .first()
        )
        if payment is None:
            raise services.BookingError(404, "payment_not_found", "Payment not found.")
        return Response(billing.payment_view(payment))


class CashReport(APIView):
    def post(self, request, payment_id):
        serializer = CashReportInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        result = services.execute_command(
            request.user, f"payments/{payment_id}/cash-report", key_for(request), payload,
            lambda: billing.record_cash(
                request.user, payment_id, payload["collected"], payload.get("reason", ""),
            ),
        )
        return Response(result)


class DriverEarnings(APIView):
    def get(self, request):
        dispatch.driver_for(request.user)
        aliases = {"from": "from_date", "to": "to_date"}
        serializer = EarningsPeriodInput(data={
            aliases[key]: value for key, value in request.query_params.items() if key in aliases
        })
        serializer.is_valid(raise_exception=True)
        return Response(billing.driver_earnings(
            request.user, serializer.validated_data.get("from_date"),
            serializer.validated_data.get("to_date"),
        ))

class DriverRideAction(APIView):
    action = ""

    def post(self, request, ride_id):
        is_start = self.action == "start"
        serializer = (StartRideInput if is_start else OfferInput)(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        result = services.execute_command(
            request.user, f"rides/{ride_id}/{self.action}", key_for(request), payload,
            lambda: services.apply_driver_action(
                request.user, ride_id, self.action, payload["expected_version"], payload.get("pickup_pin"),
            ),
            sensitive=is_start,
        )
        if "pin_error" in result:
            locked = result["pin_error"] == "pickup_pin_locked"
            return Response({
                "error": {
                    "code": result["pin_error"],
                    "message": "Pickup PIN is locked." if locked else "Incorrect pickup PIN.",
                    "remaining_attempts": result["remaining_attempts"],
                    "request_id": str(uuid4()),
                }
            }, status=409 if locked else 422)
        return Response(result)


class CancelRide(APIView):
    def post(self, request, ride_id):
        serializer = CancelInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        result = services.execute_command(
            request.user, f"rides/{ride_id}/cancel", key_for(request), payload,
            lambda: services.cancel_ride(
                request.user, ride_id, payload["expected_version"], payload["reason"]
            ),
        )
        return Response(result)


class DriverAvailability(APIView):
    def get(self, request):
        return Response(dispatch.availability(dispatch.driver_for(request.user)))

    def put(self, request):
        serializer = AvailabilityInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        result = services.execute_command(
            request.user, "driver/availability", key_for(request), payload,
            lambda: dispatch.set_availability(
                request.user, payload["state"], payload["version"], payload.get("initial_location"),
            ),
            sensitive="initial_location" in payload,
        )
        return Response(result)


class DriverLocationView(APIView):
    def post(self, request):
        serializer = DriverLocationInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            driver = dispatch.driver_for(request.user, lock=True)
            result = tracking.save_sample(driver, serializer.validated_data)
        return Response(result)


class DriverOffers(APIView):
    def get(self, request):
        return Response({"results": dispatch.pending_offers(request.user)})


class DriverOfferResponse(APIView):
    accept = False

    def post(self, request, offer_id):
        serializer = OfferInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        action = "accept" if self.accept else "reject"
        result = services.execute_command(
            request.user, f"driver/offers/{offer_id}/{action}", key_for(request), payload,
            lambda: dispatch.respond_to_offer(
                request.user, offer_id, payload["expected_version"], accept=self.accept,
            ),
        )
        return Response(result)
