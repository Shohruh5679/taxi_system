# WebSocket and Realtime Specification

REST remains the command and recovery contract.

## Local ride stream

Daphne serves HTTP and `/ws/rides/{ride_id}/` on the same loopback port. `POST /api/v1/realtime/tickets/` accepts `{"ride_id":"<uuid>"}` with a demo bearer token. An authorized participant gets a single-use ticket valid for 30 seconds. Redis stores its hash with the ride, credential fingerprint, and exact browser Origin, or an empty Origin for a native client. The server checks the current credential and ride participation at connection time, on client pings, and before sending updates.

The ride stream sends `{"type":"ride.changed"}` at connection and after a committed ride transition or assigned driver position update. The passenger app fetches the owned REST detail on receipt. On `{"type":"ride.ended"}` it fetches a final snapshot and the server closes the socket. The client sends `{"type":"ping"}` every 12 seconds and expects `{"type":"pong"}` before its next ping. Reconnects obtain a fresh ticket. The client polls every 6 seconds while connected and every 2 seconds during an interruption. The driver still submits GPS and checks offers over REST.

## Production design

The following routes, envelopes and session controls describe the production design.

## Authentication and routes

POST `/api/v1/realtime/tickets/` using mobile JWT or staff session+CSRF. Django checks resource permission and returns a random, one-use, 30-second ticket bound to user/session/resource. Store only a ticket hash in Redis with TTL. Client connects WSS with `?ticket=...`; reverse proxy/APM must redact the query string. Never put a long-lived JWT in a URL. Consume ticket atomically and revalidate live session/account/object permissions before joining any group. Failed handshake reveals no ride existence.

| Route | Who / group | Messages |
|---|---|---|
| `/ws/rides/{ride_id}/` | Passenger or assigned driver; scoped operations with rides.monitor; server-derived ride group | ride snapshot/status, assigned-driver location, payment summary |
| `/ws/driver/location/` | Verified online/busy driver and owning tracking UserSession/epoch | driver.location inbound, ack/error outbound |
| `/ws/driver/events/` | Driver's own account group, no arbitrary ID input | offer created/revoked/expired, verification, account, earnings |
| `/ws/operations/` | Staff rides.monitor with area grants; derived area groups | redacted active-ride updates and incident alerts |

Channels group names are constructed on the server from authorized IDs. Raw group names are never accepted from the client. Verify browser Origin against an exact allowlist; mobile absent Origin is accepted only with a valid mobile-bound ticket, not as a bypass. Django Channels documents the risks of cross-site socket connections and origin validators. [Channels security](https://channels.readthedocs.io/en/stable/topics/security.html).

Ticket issuance and sockets are limited per session/user/IP; proposed max five concurrent sockets per mobile session, message size 4 KiB, location rate at most one per second with small burst allowance. Sessions are rechecked on every inbound message, before private outbound projection, and on heartbeat (≤30 seconds). Revocation removes group access and closes connections. This requires custom session-aware consumers; JWT/Channels defaults alone do not provide immediate revocation.

## Envelope and ordering

Durable event: `{schema_version:1,event_id,type,aggregate_id,aggregate_version,occurred_at,data}`. `aggregate_version` is ride version for ride events; payment/notification events use their own aggregate sequence. Location events use tracking epoch/sequence, not ride version. Do not assume global ordering across these streams.

| Type | Minimal data / visibility |
|---|---|
| `ride.snapshot` | Authorized RideView without pickup PIN; emitted after subscribe |
| `ride.status_changed` | ride_id,status,version,allowed_actions; fetch detail if needed |
| `ride.driver_assigned` | approved public driver/vehicle and ride version; no private documents |
| `driver.offer_created` | OfferView, server_time, expires_at; only offered driver |
| `driver.offer_revoked` / `driver.offer_expired` | offer_id,reason; hide acceptance buttons |
| `driver.location_updated` | point,accuracy_m,recorded_at,received_at,tracking_epoch,seq,stale |
| `payment.updated` | payment_id,status,amount; ride participants only |
| `driver.earnings_updated` | ride_id; refresh earnings REST view |
| `driver.verification_updated` / `account.status_changed` | safe status/reason; self only |
| `operations.alert` | ride_id,area_id,kind,created_at; scoped staff |
| `notification.created` | notification_id,type; no private lock-screen body |

Notifications for approaching are derived once from an accepted driver's proximity threshold (proposed 500 m), with unique ride/type recipient key; they do not add a ride status. `driver_arrived`, start, complete and cancel events follow committed lifecycle. A proximity event is not a promise of a precise arrival time.

Client deduplicates event_id and ignores older aggregate versions. On a gap, reconnect, foreground resume or ambiguous command result, GET `/rides/active/` then owned detail/offers/notifications. There is no guaranteed socket replay log in MVP; REST snapshot is the recovery mechanism. Re-subscribe using a fresh ticket and discard stale local action eligibility. Poll active ride every five seconds when sockets fail; apply jitter/backoff and stop at terminal state.

## Location ingestion

Input example schema: `{type:"driver.location",tracking_epoch:"<uuid>",seq:42,recorded_at:"<UTC>",point:{lat:41.38,lng:60.36},accuracy_m:12,heading:90,speed_mps:8}`. Epoch is assigned by server on online/takeover. Reject other-session epochs, nonmonotonic seq, invalid coordinates, negative accuracy, impossible numeric values or device timestamps more than 30 seconds in the future or 60 seconds old. Old queued samples are not replayed as current position. Server `received_at` determines freshness; device clock cannot extend it.

Latest location update and sequence comparison are atomic. Ack `{type:"location.ack",tracking_epoch,accepted_seq,received_at}` confirms ingestion, not ride mutation. Duplicate same seq/payload returns previous ack; changed payload at the same seq is rejected. Accuracy >100 m is not eligible for dispatch/proximity; retain a bad-fix indicator rather than falsely snapping to a road. Implausible jumps/speeds flag review and exclude the sample; never automatically ban on GPS alone.

Proposed cadence: active pickup/trip every five seconds or meaningful movement, with a maximum 15-second interval; idle online every 15 seconds; offline never. OS background behavior may delay updates; show stale after 30 seconds and remove from new dispatch. Persist latest location in PostgreSQL; Redis fans out after commit. Persist trip trail at 15-second sampling plus start/arrive/complete boundaries. Offline purge and TTLs follow the privacy document. Passenger location is a chosen pin, not a continuously uploaded trail.

## Disconnects and pressure

Application ping every 25 seconds; close after 60 seconds without response; Nginx idle timeout exceeds this (proposed 75 seconds). Reconnect exponential backoff 1/2/4/8/16/30 seconds with jitter; respect foreground/background OS rules. Full queues coalesce location updates to the newest sample, while durable business events remain in outbox/REST records. FCM is a hint to open/fetch state, not proof of assignment. An expired offer push must not become actionable.

Use semantic close codes: 4401 unauthenticated/revoked, 4403 forbidden, 4408 heartbeat timeout, 4429 throttled; standard 1000 normal closure, 1013 temporary overload. Stop precision tracking access when ride becomes terminal; deliver final status then close ride tracking channel. Historical trip trails require incident-specific staff permission and audit, not ordinary ride websocket access.

## Assumptions, dependencies, unresolved decisions

D11/D13 require physical Android/iOS background tests; D03 approves FCM and vendor data flows. A network loss does not cancel/complete a ride or lose its DB state. Test authentication, wrong-origin/browser attacks, reassignment to another session, revocation while connected, missed/duplicate/out-of-order events, restart and Redis failure as specified in TESTING_STRATEGY.
