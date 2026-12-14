# Dispatch Algorithm and Ride State Machine

Status: proposed canonical lifecycle, 2026-11-21. No acceptance-rate score or surge affects MVP dispatch.

The local demo implements sequential offers, a 20-second offer deadline, a 120-second search window and transactional acceptance/cancellation. A Compose worker checks the database every two seconds and uses seeded drivers and one 6 km PostGIS search. The assigned driver can report departure and arrival, start the ride with the passenger's PIN, and complete it at the booked fare. GPS checks for arrival and completion, verification, multi-radius routing, WebSocket delivery and payment settlement remain planned. [Local demo instructions](../README.md)

## States and allowed transitions

Only the edges below are legal; terminal states have no outgoing edges. All changes use Django services, increment `Ride.version`, append `RideStatusHistory` (actor, reason, from/to, server time, request ID), and create an outbox event in the same transaction.

| From | To | Actor / guard |
|---|---|---|
| draft | searching | Booking service after valid quote and participant/area checks; MVP POST creates both atomically |
| draft | cancelled | Owner/system abandons a persisted draft if future draft UX is introduced |
| draft | expired | System when a persisted draft quote expires; defensive path, no persistent drafts in MVP |
| searching | offered | Dispatch service creates one pending offer for eligible driver |
| searching | cancelled | Owner or scoped operations, reason required |
| searching | no_driver_found | Healthy search exhausted its eligible pool/rounds or reached search deadline |
| searching | expired | Search deadline passed without a functioning dispatch attempt (system/dependency outage) |
| offered | accepted | Offered driver wins transaction before offer/search deadline and remains eligible |
| offered | searching | Offer rejected/expired/revoked with no winner; continue search |
| offered | cancelled | Owner or scoped operations, revoke offer atomically |
| offered | no_driver_found | Healthy search deadline/exhaustion; revoke offer atomically |
| offered | expired | Overall dispatch deadline after system failure; revoke pending offer |
| accepted | driver_arriving | Assigned driver explicitly starts pickup navigation; server accepts action |
| accepted | cancelled | Owner/assigned driver/operations before pickup; reason required |
| driver_arriving | driver_arrived | Assigned driver, recent accurate location within proposed 150 m pickup radius; scoped incident operator may override proximity with ticket/reason |
| driver_arriving | cancelled | Owner/assigned driver/operations; reason required |
| driver_arrived | in_progress | Assigned driver submits valid passenger PIN; rate limits apply; scoped incident operator may override after documented passenger verification |
| driver_arrived | cancelled | Owner/driver/operations; reason required, no-show is a cancellation reason |
| in_progress | completed | Assigned driver with ≤30-second location age, accuracy≤100 m and ≤300 m from destination, or scoped incident operator with recorded exception review |
| in_progress | cancelled | Incident operator only for documented aborted trip with no charge; no ordinary client cancellation |

`completed`, `cancelled`, `expired`, `no_driver_found` are terminal. Search deadline starts on entering searching and never resets on offered→searching. Proposed 120 seconds total; quote expires after 120 seconds only for booking creation, not once a valid booking has started. A timed-out API call is never treated as a terminal ride: retry idempotently or fetch active ride.

MVP has no automatic reassignment after acceptance. If driver cancels, terminally cancel and let the passenger explicitly request a new quote/ride. This avoids hiding changed driver details or restarting wait without consent. Mid-trip termination is an incident, not an automatic timeout. No automatic partial fare is supported; an aborted trip has zero charge, and any discretionary compensation requires a reviewed adjustment outside ride fare.

## Driver selection

1. Select enabled area/category; require approved driver, approved owned vehicle, unexpired required documents, active user, no debt restriction, online availability and no active ride in either role.
2. DriverLocation must be within area, accuracy ≤100 m and server `received_at` within 30 seconds. Use SRID 4326 geography, GiST index and `ST_DWithin` with meters. Exclude all drivers already offered this ride.
3. Search 2 km, then 4 km, then 6 km within the overall 120-second budget, capped to area boundaries. Configuration is snapshotted in DispatchAttempt. Candidate limit 20 per round.
4. Rank shortlist by provider ETA where available and legally permitted (up to five calculations), otherwise straight-line distance explicitly labeled approximate; stable tie-break by oldest last-offer time then UUID. Do not penalize new drivers with an acceptance-history score. Record enough metrics to investigate unfair distribution.
5. Send one offer at a time for up to 20 seconds, always capped by search deadline. One pending offer per driver globally and one per ride. A driver with another pending offer is skipped. Maximum six distinct offers per ride. No candidates: wait a bounded 10 seconds then re-query until deadline; don't spin a task loop.
6. Persist RideOffer and ride `offered` state/history/outbox together. Offer includes coarse pickup area, pickup distance/ETA, destination area, category and locked fare; no passenger phone or exact pickup until acceptance. Expired/rejected offers lose authorization to offer details.

Provider ranking happens outside locks. Acceptance rechecks every authoritative guard; ranking never reserves a ride on its own. An expired required document blocks new offers, but does not automatically stop an already-started passenger trip; alert operations for a safe resolution.

## Race-safe acceptance

Read IDs, acquire participant User locks in sorted order (passenger and candidate driver), lock Ride, DriverAvailability and RideOffer in the common order. Re-read all guards including UserSession, verification, document validity, vehicle, current area/location freshness, cross-role active rides, pending offer ownership/status, server deadline and expected ride version. An idempotency replay is evaluated before stale-version rejection.

Inside `transaction.atomic`, assign driver/vehicle, change offer to accepted, ride to accepted, availability to busy and all other ride offers to revoked; generate/retain pickup PIN hash and passenger-only protected display value; append history and outbox. Partial unique indexes prevent two accepted offers per ride and two active assigned rides per driver even if a code path is faulty. Database time determines expiry. On losing a race return 409 with a stable error code and authorized current snapshot. Never send assignment notification before commit.

Passenger cancel takes the same participant/ride lock order. If cancellation wins, acceptance fails. If acceptance wins, passenger cancellation may still cancel the accepted ride using its current version; a stale request receives 409 and must refresh/reconfirm. Driver completion and incident cancellation also serialize. No client can overwrite state with generic PATCH.

## Recovery and availability

Celery tasks are retryable by ride/offer ID; task arrival is not proof that an offer is valid. Beat recovery scans every five seconds for overdue offers, searching rides without work and unpublished outbox rows. A scan after restart catches missed jobs. A driver stale for 30 seconds is unavailable for new work; active ride remains assigned with stale warning. At two minutes stale during an active trip, create a deduplicated operational alert. Reconnect refreshes authoritative state before action buttons become available.

Offline is allowed only without an assigned active ride. A busy driver can set `go_offline_after_ride`; terminal transition then makes them offline. Otherwise terminal transition makes availability online only with current tracking lease/freshness and valid eligibility; stale drivers become offline. Rejection does not change online status; suspension/expired evidence does.

## Assumptions, dependencies, unresolved decisions

Thresholds/radii are proposed and must be tested in Khiva (D06/D09). Pickup-radius exceptions require `rides.override_safety` permission, incident reason and audit; PIN override is not available to ordinary drivers. Concurrency, expiry boundaries and stale-session tests are mandatory in TESTING_STRATEGY. Schema constraints are in DATABASE_DESIGN; commands are in API_SPECIFICATION.
