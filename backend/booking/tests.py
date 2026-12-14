from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from uuid import uuid4

from django.core.management import call_command
from django.db import connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .dispatch import advance_ride
from .demo_routes import AREA_ID, CATEGORY_ID, POINTS
from .models import (
    CommissionAccrual, DriverEarning, DriverLocation, FareBreakdown, FareQuote, Payment, PaymentEvent,
    Ride, RideOffer, RideStatusHistory,
)
from .tracking import prune_positions


def demo_credentials(username, *, driver=None):
    output = StringIO()
    call_command("seed_booking_demo", passenger=username, driver=driver, stdout=output)
    return f"Bearer {output.getvalue().strip()}"


def demo_client(username, *, driver=None):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=demo_credentials(username, driver=driver))
    return client


def post(client, route, payload, key=None):
    return client.post(
        f"/api/v1/{route}/", payload, format="json",
        HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
    )


def route_payload():
    return {
        "pickup": {"lat": POINTS[0][2], "lng": POINTS[0][3]},
        "destination": {"lat": POINTS[1][2], "lng": POINTS[1][3]},
        "category_id": str(CATEGORY_ID),
    }


def online(client):
    status = client.get("/api/v1/driver/availability/").json()
    response = client.put(
        "/api/v1/driver/availability/",
        {"state": "online", "version": status["version"]}, format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 200, response.data


def gps_fix(lat, lng, *, age=0, accuracy=8):
    return {
        "point": {"lat": lat, "lng": lng},
        "accuracy_m": accuracy,
        "recorded_at": (timezone.now() - timedelta(seconds=age)).isoformat(),
    }


def availability(client, state, **fields):
    status = client.get("/api/v1/driver/availability/").json()
    return client.put(
        "/api/v1/driver/availability/",
        {"state": state, "version": status["version"], **fields}, format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )


def location(client, epoch, sequence, fix):
    return client.post(
        "/api/v1/driver/location/",
        {"tracking_epoch": epoch, "seq": sequence, **fix}, format="json",
    )


@override_settings(ROUTING_PROVIDER="fixture")
class DriverGpsTests(TestCase):
    def setUp(self):
        self.rider = demo_client("demo-gps-rider")
        self.first = demo_client("demo-gps-rider", driver="demo-driver-1")
        self.second = demo_client("demo-gps-rider", driver="demo-driver-2")
        self.pickup = (POINTS[0][2], POINTS[0][3])

    def go_online(self, client, *coordinates):
        response = availability(client, "online", initial_location=gps_fix(*coordinates))
        self.assertEqual(response.status_code, 200, response.data)
        return response.json()["tracking_epoch"]

    def age_position(self, seconds):
        past = timezone.now() - timedelta(seconds=seconds)
        DriverLocation.objects.update(received_at=past, recorded_at=past)

    def test_dispatch_uses_real_sample_and_tracking_is_participant_only(self):
        self.go_online(self.first, 41.395, 60.385)
        self.go_online(self.second, *self.pickup)
        ride_id = create_dispatch_ride(self.rider)
        advance_ride(ride_id)
        self.assertEqual(current_offer(self.first), [])
        offer, = current_offer(self.second)
        self.assertLessEqual(offer["distance_m"], 1)
        self.assertNotIn("tracking", offer)
        url = f"/api/v1/rides/{ride_id}/"
        self.assertEqual(self.first.get(url).status_code, 404)
        self.assertIsNone(self.rider.get(url).json()["tracking"])
        accepted = post(
            self.second, f"driver/offers/{offer['id']}/accept",
            {"expected_version": offer["ride_version"]},
        ).json()
        self.assertIsNone(accepted["tracking"])
        tracking = self.rider.get(url).json()["tracking"]
        self.assertEqual(tracking["point"], {"lat": self.pickup[0], "lng": self.pickup[1]})
        self.assertFalse(tracking["stale"])
        departing = ride_action(self.second, accepted, "arriving").json()
        self.assertIsNone(departing["tracking"])
        self.age_position(32)
        self.assertTrue(self.rider.get(url).json()["tracking"]["stale"])
        blocked = ride_action(self.second, departing, "arrived")
        self.assertEqual(blocked.json()["error"]["code"], "gps_location_stale")

    def test_stale_gps_cannot_receive_new_assignments_and_fresh_fix_recovers(self):
        epoch = self.go_online(self.first, *self.pickup)
        self.age_position(31)
        ride_id = create_dispatch_ride(self.rider)
        advance_ride(ride_id)
        self.assertEqual(current_offer(self.first), [])
        self.assertEqual(location(self.first, epoch, 1, gps_fix(*self.pickup)).status_code, 200)
        advance_ride(ride_id)
        self.assertEqual(len(current_offer(self.first)), 1)

    def test_location_session_validates_samples_replays_and_offline_cleanup(self):
        for fix, status in (
            (gps_fix(*self.pickup, age=45), 422),
            (gps_fix(*self.pickup, accuracy=150), 400),
            (gps_fix(40, 60), 422),
        ):
            self.assertEqual(availability(self.first, "online", initial_location=fix).status_code, status)
        epoch = self.go_online(self.first, *self.pickup)
        self.age_position(2)
        fix = gps_fix(41.379, 60.360)
        result = location(self.first, epoch, 1, fix)
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(location(self.first, epoch, 1, fix).json(), result.json())
        self.assertEqual(location(self.first, epoch, 1, gps_fix(*self.pickup)).status_code, 409)
        self.assertEqual(location(self.second, epoch, 2, fix).status_code, 409)
        self.assertEqual(location(self.rider, epoch, 2, fix).status_code, 403)
        self.age_position(301)
        prune_positions()
        latest = DriverLocation.objects.get()
        self.assertIsNone(latest.point)
        self.assertEqual(latest.sequence, 1)
        self.assertEqual(location(self.first, epoch, 2, gps_fix(*self.pickup)).status_code, 200)
        self.assertEqual(availability(self.first, "offline").status_code, 200)
        self.assertFalse(DriverLocation.objects.exists())
        self.assertEqual(location(self.first, epoch, 3, gps_fix(*self.pickup)).status_code, 409)


def create_dispatch_ride(client):
    quote = post(client, "fare-quotes", route_payload())
    assert quote.status_code == 201, quote.data
    ride = post(client, "rides", {"quote_id": quote.json()["quote_id"]})
    assert ride.status_code == 201, ride.data
    return ride.json()["id"]


def current_offer(client):
    return client.get("/api/v1/driver/offers/").json()["results"]


def create_assigned_ride(rider, driver):
    online(driver)
    ride_id = create_dispatch_ride(rider)
    advance_ride(ride_id)
    offer, = current_offer(driver)
    response = post(
        driver, f"driver/offers/{offer['id']}/accept",
        {"expected_version": offer["ride_version"]},
    )
    assert response.status_code == 200, response.data
    return response.json()


def ride_action(client, ride, action, key=None, **fields):
    return post(client, f"rides/{ride['id']}/{action}", {
        "expected_version": ride["version"], **fields,
    }, key)


def complete_demo_trip(rider, driver):
    ride = create_assigned_ride(rider, driver)
    departing = ride_action(driver, ride, "arriving")
    assert departing.status_code == 200, departing.data
    arrived = ride_action(driver, departing.json(), "arrived")
    assert arrived.status_code == 200, arrived.data
    pin = rider.get(f"/api/v1/rides/{ride['id']}/").json()["pickup_pin"]
    started = ride_action(driver, arrived.json(), "start", pickup_pin=pin)
    assert started.status_code == 200, started.data
    completed = ride_action(driver, started.json(), "complete")
    assert completed.status_code == 200, completed.data
    return completed.json()


@override_settings(ROUTING_PROVIDER="fixture")
class CashBillingTests(TestCase):
    def setUp(self):
        self.rider = demo_client("demo-cash-passenger")
        self.driver = demo_client("demo-cash-passenger", driver="demo-driver-1")
        self.other = demo_client("demo-cash-passenger", driver="demo-driver-2")
        self.trip = complete_demo_trip(self.rider, self.driver)
        self.payment = self.trip["payment_summary"]
        self.route = f"payments/{self.payment['id']}/cash-report"

    def test_final_price_accrual_and_cash_report_are_separate(self):
        self.assertEqual(self.payment["status"], "pending")
        self.assertEqual(self.payment["amount"]["amount_minor"], 660_000)
        entry = DriverEarning.objects.get(ride_id=self.trip["id"])
        journal = CommissionAccrual.objects.get(ride_id=self.trip["id"])
        self.assertEqual((entry.gross_minor, entry.commission_minor, entry.net_minor), (
            660_000, 66_000, 594_000,
        ))
        self.assertEqual(journal.rate_bps, 1_000)
        self.assertEqual(journal.debit_receivable_minor, journal.credit_revenue_minor)
        self.assertEqual(journal.credit_revenue_minor, 66_000)
        totals = self.driver.get("/api/v1/driver/earnings/").json()
        self.assertEqual(totals["reported_cash"]["amount_minor"], 0)
        self.assertEqual(totals["pending_cash"]["amount_minor"], 660_000)
        key = uuid4()
        report = post(self.driver, self.route, {"collected": True}, key)
        self.assertEqual(report.status_code, 200, report.data)
        self.assertEqual(report.json()["status"], "collected_reported")
        self.assertEqual(report.json(), post(self.driver, self.route, {"collected": True}, key).json())
        self.assertEqual(report.json(), post(self.driver, self.route, {"collected": True}).json())
        self.assertEqual(PaymentEvent.objects.filter(payment_id=self.payment["id"]).count(), 2)
        self.assertEqual(CommissionAccrual.objects.filter(ride_id=self.trip["id"]).count(), 1)
        totals = self.driver.get("/api/v1/driver/earnings/").json()
        self.assertEqual(totals["net"]["amount_minor"], 594_000)
        self.assertEqual(totals["pending_cash"]["amount_minor"], 0)
        self.assertEqual(totals["reported_cash"]["amount_minor"], 660_000)
        receipt = self.rider.get(f"/api/v1/rides/{self.trip['id']}/receipt/").json()
        self.assertEqual(receipt["receipt_type"], "trip_summary")
        self.assertEqual(receipt["payment"]["status"], "collected_reported")
        self.assertNotIn("commission", receipt)
        self.assertEqual(self.rider.get(f"/api/v1/payments/{self.payment['id']}/").json(), report.json())

    def test_payment_and_earnings_are_scoped_and_amount_is_server_owned(self):
        for actor in (self.rider, self.other):
            self.assertEqual(post(actor, self.route, {"collected": True}).status_code, 404)
        self.assertEqual(self.other.get(f"/api/v1/payments/{self.payment['id']}/").status_code, 404)
        self.assertEqual(self.other.get(f"/api/v1/rides/{self.trip['id']}/receipt/").status_code, 404)
        self.assertEqual(self.rider.get("/api/v1/driver/earnings/").status_code, 403)
        self.assertEqual(self.other.get("/api/v1/driver/earnings/").json()["trip_count"], 0)
        self.assertEqual(self.driver.get("/api/v1/driver/earnings/?from=1900-01-01").status_code, 400)
        self.assertEqual(post(self.driver, self.route, {"collected": True, "amount_minor": 0}).status_code, 400)
        self.assertEqual(Payment.objects.get(id=self.payment["id"]).status, "pending")

    def test_cash_not_received_is_audited_without_rewriting_fare(self):
        self.assertEqual(post(self.driver, self.route, {"collected": False}).status_code, 400)
        response = post(self.driver, self.route, {"collected": False, "reason": "cash_not_received"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.json()["status"], "disputed")
        self.assertEqual(post(self.driver, self.route, {"collected": True}).status_code, 409)
        totals = self.driver.get("/api/v1/driver/earnings/").json()
        self.assertEqual(totals["reported_cash"]["amount_minor"], 0)
        self.assertEqual(totals["disputed_cash"]["amount_minor"], 660_000)
        self.assertEqual(totals["net"]["amount_minor"], 594_000)
        self.assertEqual(PaymentEvent.objects.get(payment_id=self.payment["id"], version=2).reason, "cash_not_received")
        self.assertEqual(Ride.objects.get(id=self.trip["id"]).status, Ride.Status.COMPLETED)


@override_settings(ROUTING_PROVIDER="fixture")
class DispatchApiTests(TestCase):
    def setUp(self):
        self.rider = demo_client("demo-rider")
        self.first = demo_client("demo-rider", driver="demo-driver-1")
        self.second = demo_client("demo-rider", driver="demo-driver-2")

    def test_sequential_offer_privacy_rejection_and_acceptance(self):
        online(self.first)
        online(self.second)
        ride_id = create_dispatch_ride(self.rider)
        advance_ride(ride_id)
        offer, = current_offer(self.first)
        self.assertEqual(current_offer(self.second), [])
        self.assertNotIn("pickup", offer)
        self.assertNotIn("destination", offer)
        self.assertEqual(self.first.get(f"/api/v1/rides/{ride_id}/").status_code, 404)
        payload = {"expected_version": offer["ride_version"]}
        self.assertEqual(post(self.second, f"driver/offers/{offer['id']}/accept", payload).status_code, 404)
        self.assertEqual(post(self.first, f"driver/offers/{offer['id']}/reject", payload).status_code, 200)
        advance_ride(ride_id)
        self.assertEqual(current_offer(self.first), [])
        next_offer, = current_offer(self.second)
        accept_path = f"driver/offers/{next_offer['id']}/accept"
        accept_payload = {"expected_version": next_offer["ride_version"]}
        key = uuid4()
        accepted = post(self.second, accept_path, accept_payload, key)
        self.assertEqual(accepted.status_code, 200, accepted.data)
        self.assertEqual(accepted.json()["pickup"]["label"], POINTS[0][1])
        self.assertEqual(accepted.json()["allowed_actions"], ["arriving"])
        self.assertEqual(accepted.json(), post(self.second, accept_path, accept_payload, key).json())
        rider_view = self.rider.get(f"/api/v1/rides/{ride_id}/").json()
        self.assertEqual(rider_view["driver"]["display_name"], "Dilshod")
        self.assertEqual(rider_view["status"], "accepted")
        self.assertEqual(self.second.get("/api/v1/driver/availability/").json()["state"], "busy")
        cancelled = post(self.rider, f"rides/{ride_id}/cancel", {
            "expected_version": rider_view["version"], "reason": "changed_plans",
        })
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(self.second.get("/api/v1/driver/availability/").json()["state"], "online")

    def test_expired_offer_is_never_accepted_and_reaches_next_driver(self):
        online(self.first)
        online(self.second)
        ride_id = create_dispatch_ride(self.rider)
        advance_ride(ride_id)
        offer, = current_offer(self.first)
        RideOffer.objects.filter(id=offer["id"]).update(expires_at=timezone.now() - timedelta(seconds=1))
        response = post(
            self.first, f"driver/offers/{offer['id']}/accept",
            {"expected_version": offer["ride_version"]},
        )
        self.assertEqual(response.json()["error"]["code"], "offer_unavailable")
        advance_ride(ride_id)
        self.assertEqual(RideOffer.objects.get(id=offer["id"]).status, "expired")
        self.assertEqual(len(current_offer(self.second)), 1)

    def test_search_deadline_ends_ride_and_releases_offer(self):
        online(self.first)
        ride_id = create_dispatch_ride(self.rider)
        advance_ride(ride_id)
        Ride.objects.filter(id=ride_id).update(search_deadline=timezone.now() - timedelta(seconds=1))
        advance_ride(ride_id)
        self.assertEqual(current_offer(self.first), [])
        self.assertEqual(self.rider.get(f"/api/v1/rides/{ride_id}/").json()["status"], "no_driver_found")
        self.assertEqual(self.rider.get("/api/v1/rides/active/").json(), {"ride": None})

    def test_other_role_cannot_act_on_dispatch_or_book(self):
        self.assertEqual(self.rider.get("/api/v1/driver/offers/").status_code, 403)
        self.assertEqual(post(self.first, "fare-quotes", route_payload()).status_code, 403)


@override_settings(ROUTING_PROVIDER="fixture")
class BookingApiTests(TestCase):
    def setUp(self):
        self.passenger = demo_client("demo-passenger")

    def quote(self):
        response = post(self.passenger, "fare-quotes", route_payload())
        self.assertEqual(response.status_code, 201, response.data)
        return response.json()

    def test_quote_booking_restore_and_cancellation(self):
        areas = self.passenger.get("/api/v1/service-areas/").json()["results"]
        self.assertEqual(len(areas[0]["pickup_points"]), 3)
        categories = self.passenger.get(f"/api/v1/ride-categories/?area_id={AREA_ID}")
        self.assertEqual(categories.json()["results"][0]["id"], str(CATEGORY_ID))

        quote = self.quote()
        self.assertEqual(quote["fare"], {"amount_minor": 660_000, "currency": "UZS"})
        book = post(self.passenger, "rides", {"quote_id": quote["quote_id"]})
        self.assertEqual(book.status_code, 201)
        self.assertEqual(book.json()["booked_fare"], quote["fare"])
        self.assertEqual(self.passenger.get("/api/v1/rides/active/").json(), book.json())
        cancel = post(self.passenger, f"rides/{book.json()['id']}/cancel", {
            "expected_version": 2, "reason": "changed_plans",
        })
        self.assertEqual(cancel.status_code, 200)
        self.assertEqual(cancel.json()["status"], "cancelled")
        self.assertEqual(self.passenger.get("/api/v1/rides/active/").json(), {"ride": None})
        self.assertEqual(
            list(RideStatusHistory.objects.order_by("version").values_list("status", flat=True)),
            ["draft", "searching", "cancelled"],
        )

    def test_replay_different_payload_and_consumed_quote(self):
        quote = self.quote()
        payload = {"quote_id": quote["quote_id"]}
        key = uuid4()
        first = post(self.passenger, "rides", payload, key)
        replay = post(self.passenger, "rides", payload, key)
        self.assertEqual(replay.status_code, 201)
        self.assertEqual(first.json(), replay.json())
        conflict = post(self.passenger, "rides", {"quote_id": str(uuid4())}, key)
        self.assertEqual(conflict.json()["error"]["code"], "idempotency_conflict")
        duplicate = post(self.passenger, "rides", payload)
        self.assertEqual(duplicate.json()["error"]["code"], "quote_already_booked")
        self.assertEqual(Ride.objects.count(), 1)

    def test_expired_quote_and_cross_passenger_access(self):
        quote = self.quote()
        other = demo_client("demo-other")
        response = post(other, "rides", {"quote_id": quote["quote_id"]})
        self.assertEqual(response.status_code, 404)
        FareQuote.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        response = post(self.passenger, "rides", {"quote_id": quote["quote_id"]})
        self.assertEqual(response.json()["error"]["code"], "quote_expired")
        self.assertFalse(Ride.objects.exists())


    def test_geofence_tampered_fare_and_unauthenticated_request(self):
        body = route_payload()
        self.assertEqual(post(APIClient(), "fare-quotes", body).status_code, 401)
        body["pickup"] = {"lat": 40, "lng": 60}
        result = post(self.passenger, "fare-quotes", body)
        self.assertEqual(result.status_code, 422)
        self.assertEqual(result.json()["error"]["code"], "outside_service_area")
        quote = self.quote()
        result = post(self.passenger, "rides", {
            "quote_id": quote["quote_id"], "fare": {"amount_minor": 1, "currency": "UZS"},
        })
        self.assertEqual(result.status_code, 400)
        self.assertFalse(Ride.objects.exists())


@override_settings(ROUTING_PROVIDER="fixture")
class RideLifecycleTests(TestCase):
    def setUp(self):
        self.rider = demo_client("demo-trip-passenger")
        self.driver = demo_client("demo-trip-passenger", driver="demo-driver-1")
        self.other = demo_client("demo-trip-passenger", driver="demo-driver-2")
        self.ride = create_assigned_ride(self.rider, self.driver)
        self.url = f"/api/v1/rides/{self.ride['id']}/"

    def arrive(self):
        departing = ride_action(self.driver, self.ride, "arriving")
        self.assertEqual(departing.status_code, 200, departing.data)
        self.assertEqual(departing.json()["status"], "driver_arriving")
        self.assertNotIn("pickup_pin", self.rider.get(self.url).json())
        arrived = ride_action(self.driver, departing.json(), "arrived")
        self.assertEqual(arrived.status_code, 200, arrived.data)
        self.assertEqual(arrived.json()["status"], "driver_arrived")
        return arrived.json()

    def test_complete_trip_with_owner_only_pin_and_history(self):
        premature = ride_action(self.driver, self.ride, "complete")
        self.assertEqual(premature.status_code, 409)
        self.assertEqual(ride_action(self.other, self.ride, "arriving").status_code, 404)
        arrived = self.arrive()
        self.assertNotIn("pickup_pin", arrived)
        self.assertNotIn("pickup_pin", self.driver.get(self.url).json())
        self.assertNotIn("pickup_pin", self.rider.get("/api/v1/rides/active/").json())
        passenger_view = self.rider.get(self.url)
        self.assertIn("no-store", passenger_view["Cache-Control"])
        pin = passenger_view.json()["pickup_pin"]

        started = ride_action(self.driver, arrived, "start", pickup_pin=pin)
        self.assertEqual(started.status_code, 200, started.data)
        self.assertEqual(started.json()["status"], "in_progress")
        self.assertNotIn("pickup_pin", self.rider.get(self.url).json())
        self.assertEqual(self.driver.get("/api/v1/driver/availability/").json()["state"], "busy")
        self.assertEqual(
            ride_action(self.rider, started.json(), "cancel", reason="changed_plans").status_code, 409
        )
        key = uuid4()
        completed = ride_action(self.driver, started.json(), "complete", key)
        self.assertEqual(completed.status_code, 200, completed.data)
        self.assertEqual(completed.json()["status"], "completed")
        self.assertEqual(completed.json()["booked_fare"], self.ride["booked_fare"])
        self.assertEqual(ride_action(self.driver, started.json(), "complete", key).json(), completed.json())
        self.assertEqual(ride_action(self.driver, started.json(), "complete").status_code, 409)
        self.assertEqual(FareBreakdown.objects.get(ride_id=self.ride["id"]).amount_minor, 660_000)
        self.assertEqual(self.driver.get("/api/v1/driver/availability/").json()["state"], "online")

        for participant in (self.rider, self.driver):
            self.assertEqual(participant.get("/api/v1/rides/active/").json(), {"ride": None})
            history, = participant.get("/api/v1/rides/?status=completed").json()["results"]
            self.assertEqual(history["id"], self.ride["id"])
            self.assertIn("completed_at", history["timestamps"])
            self.assertNotIn("pickup_pin", history)
        self.assertEqual(self.other.get("/api/v1/rides/").json()["results"], [])

    def test_pin_attempts_commit_and_replay_without_counting_twice(self):
        arrived = self.arrive()
        pin = self.rider.get(self.url).json()["pickup_pin"]
        wrong = pin[:-1] + str((int(pin[-1]) + 1) % 10)
        key = uuid4()
        response = ride_action(self.driver, arrived, "start", key, pickup_pin=wrong)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["remaining_attempts"], 4)
        again = ride_action(self.driver, arrived, "start", key, pickup_pin=wrong)
        self.assertEqual(again.json()["error"]["remaining_attempts"], 4)
        for remaining in (3, 2, 1, 0):
            response = ride_action(self.driver, arrived, "start", pickup_pin=wrong)
            self.assertEqual(response.json()["error"]["remaining_attempts"], remaining)
        response = ride_action(self.driver, arrived, "start", pickup_pin=pin)
        self.assertEqual(response.json()["error"]["code"], "pickup_pin_locked")
        self.assertNotIn("pickup_pin", self.rider.get(self.url).json())
        saved = Ride.objects.get(id=self.ride["id"])
        self.assertEqual(saved.status, "driver_arrived")
        self.assertEqual(saved.pickup_pin_attempts, 5)

@override_settings(ROUTING_PROVIDER="fixture")
class ConcurrentBookingTests(TransactionTestCase):
    def test_parallel_completion_only_writes_one_final_fare(self):
        rider = demo_client("demo-completion-race")
        auth = demo_credentials("demo-completion-race", driver="demo-driver-1")
        driver = APIClient()
        driver.credentials(HTTP_AUTHORIZATION=auth)
        ride = create_assigned_ride(rider, driver)
        departing = ride_action(driver, ride, "arriving").json()
        arrived = ride_action(driver, departing, "arrived").json()
        pin = rider.get(f"/api/v1/rides/{ride['id']}/").json()["pickup_pin"]
        started = ride_action(driver, arrived, "start", pickup_pin=pin).json()
        ready = Barrier(2, timeout=10)

        def complete():
            try:
                client = APIClient()
                client.credentials(HTTP_AUTHORIZATION=auth)
                ready.wait()
                return ride_action(client, started, "complete").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            completions = [pool.submit(complete) for _ in range(2)]
            self.assertEqual(sorted(job.result() for job in completions), [200, 409])
        self.assertEqual(FareBreakdown.objects.filter(ride_id=ride["id"]).count(), 1)
        self.assertEqual(Payment.objects.filter(ride_id=ride["id"]).count(), 1)
        self.assertEqual(DriverEarning.objects.filter(ride_id=ride["id"]).count(), 1)
        self.assertEqual(CommissionAccrual.objects.filter(ride_id=ride["id"]).count(), 1)
        self.assertEqual(RideStatusHistory.objects.filter(
            ride_id=ride["id"], status="completed",
        ).count(), 1)

    def test_driver_accept_and_passenger_cancel_serialize(self):
        passenger_auth = demo_credentials("demo-race")
        driver_auth = demo_credentials("demo-race", driver="demo-driver-1")
        other_auth = demo_credentials("demo-race", driver="demo-driver-2")

        def authenticated(auth):
            client = APIClient()
            client.credentials(HTTP_AUTHORIZATION=auth)
            return client

        passenger = authenticated(passenger_auth)
        driver = authenticated(driver_auth)
        online(driver)
        online(authenticated(other_auth))
        ride_id = create_dispatch_ride(passenger)
        advance_ride(ride_id)
        offer, = current_offer(driver)
        version = offer["ride_version"]
        ready = Barrier(3, timeout=10)

        def race(auth, route, body):
            try:
                ready.wait()
                return post(authenticated(auth), route, body).status_code
            finally:
                connections.close_all()

        offer_path = f"driver/offers/{offer['id']}/accept"
        with ThreadPoolExecutor(max_workers=3) as pool:
            accepted = pool.submit(race, driver_auth, offer_path, {"expected_version": version})
            foreign = pool.submit(race, other_auth, offer_path, {"expected_version": version})
            cancelled = pool.submit(race, passenger_auth, f"rides/{ride_id}/cancel", {
                "expected_version": version, "reason": "changed_plans",
            })
            self.assertEqual(sorted([accepted.result(), cancelled.result()]), [200, 409])
            self.assertEqual(foreign.result(), 404)
        ride = Ride.objects.get(id=ride_id)
        self.assertEqual(ride.status, "accepted" if accepted.result() == 200 else "cancelled")
        self.assertEqual(RideOffer.objects.filter(status="accepted").count(), int(ride.status == "accepted"))

    def test_parallel_bookings_commit_only_one_active_ride(self):
        auth = demo_credentials("demo-concurrent")
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=auth)
        quote_ids = [
            post(client, "fare-quotes", route_payload()).json()["quote_id"]
            for _ in range(2)
        ]
        ready = Barrier(2, timeout=10)

        def book(quote_id):
            try:
                concurrent_client = APIClient()
                concurrent_client.credentials(HTTP_AUTHORIZATION=auth)
                ready.wait()
                return post(concurrent_client, "rides", {"quote_id": quote_id}).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(pool.map(book, quote_ids))
        self.assertEqual(statuses, [201, 409])
        self.assertEqual(Ride.objects.count(), 1)
