# Testing Strategy and Requirements Traceability

Status: planned verification, 2026-11-21. No application tests have run because no application exists. Documentation checks are reported separately in OPEN_DECISIONS.

## Test environments and tools

Backend: pytest/pytest-django, real PostgreSQL+PostGIS, isolated Redis/channel layer and a real Celery worker in integration tests. Use transactional tests with separate connections/processes and synchronization barriers for races; SQLite and ordinary transaction-wrapped unit tests cannot establish dispatch locking correctness. Unit tests use deterministic clock and synthetic provider fixtures. Contract tests exercise the actual selected SMS/maps/storage providers in sandboxes before launch.

Flutter: domain/state unit tests, widget tests for all L/E/X screens, integration tests on physical low-cost Android devices and supported iPhones. Dashboard: component tests, browser integration tests and Django-auth/CSRF contracts. OpenAPI validation and generated Dart/TypeScript client compilation prevent contract drift. Ruff formatting/linting, dependency/security scanning and migration checks run in CI. No real customer documents or phone numbers in fixtures.

## Traceability matrix

| Feature / journey | API capability | Persistence | Authorization | Test group |
|---|---|---|---|---|
| F01 OTP/login/devices | auth/*, me/sessions, devices | User, OTPChallenge, UserSession, RefreshTokenUse | Public throttled auth then owner | T01 auth/abuse/session races |
| F02 onboarding | driver/application, vehicles, documents, ops reviews | DriverProfile, Vehicle, evidence, AuditLog | Owner upload; scoped reviewer approve | T02 evidence/state/expiry |
| F03 location selection | service-areas, locations/*, nearby | ServiceArea, PickupPoint, DriverLocation | Authenticated aggregate, no raw unassigned driver | T03 geometry/provider/privacy |
| F04 quote/config | fare-quotes, ops pricing/commission | PricingRule, CommissionRule, FareQuote | Passenger quote; scoped manager publish | T04 arithmetic/version/terms |
| F05 booking/dispatch | rides, offers accept/reject | Ride, RideOffer, DispatchAttempt, IdempotencyRecord | Owner/eligible offered driver | T05 concurrency/expiry |
| F06 lifecycle/tracking | arriving/arrived/start/complete/cancel, incident, WSS | RideStatusHistory, location, outbox | Assigned actor, PIN/proximity, incident permission | T06 state graph/reconnect |
| F07 cash/commission | cash-report/disputes/settlements/adjustments | Payment/Event, earning, commission, journal, refund | Participant report, independent finance approval | T07 money/reconciliation |
| F08 history/receipts | rides lists/detail/receipt | FareBreakdown, history, Payment | Own participant/scoped staff | T08 projection/pagination |
| F09 rating/support | ratings, support tickets/messages | Rating, SupportTicket/Message | Completed ride owner/scoped support | T09 moderation/visibility |
| F10 dashboard/admin | ops/*, Django Admin service actions | Config, audits and underlying modules | MFA, permissions, areas, step-up | T10 staff/CSRF/audit |
| F11 notifications | notifications/read, devices, WSS | Notification/Delivery, OutboxEvent | Recipient/device owner | T11 retry/dedup/deep-link |
| F12 privacy/settings | me/notification-preferences, me/consents, me/privacy-requests, ops/privacy-requests | ConsentRecord, PrivacyRequest, LegalHold, DeletionTombstone | Owner, verified privacy officer | T12 erasure/retention/export |

## Critical acceptance cases

| Case | Execution | Required result |
|---|---|---|
| Two drivers accept one ride | Create competing/late offers in controlled fixture; race independent DB sessions | Exactly one accepted assignment/offer/history and event; other 409; no dual earnings |
| One driver accepts two rides | Race two eligible offer accepts | At most one active assignment; both DB uniqueness and user lock protocol hold |
| Passenger vs driver mode race | Same user books while accepting other passenger's offer | Only one active role succeeds |
| Cancel during assignment | Barrier-align cancel/accept | Serializable valid winner; no accepted offer on cancelled ride; no notification claims unsupported state |
| Duplicate booking / lost response | Same key/body concurrent and after commit; changed body; same quote/new key | One ride; replay/conflict semantics exactly match API |
| All ride state pairs | Parameterize 11×11 states, every actor class, including terminal edges | Only documented edge+actor+guard accepted; no partial side effects on rejection |
| Offer at expiry | Advance DB clock boundary and run delayed tasks | No acceptance at/after deadline; late push cannot revive offer |
| Stale/offline driver | Stop heartbeat in search and in_progress | Excluded from new dispatch; active ride retained and warning/alert generated |
| Wrong ride access | Guess IDs via REST/WSS/receipt/contact | No data leakage including timing/error fields; appropriate 404/403 |
| Revoked session while connected | Suspend/revoke, then read/write existing socket | No further private projection, close; existing access JWT rejected |
| Invalid/expired evidence | Bad MIME, oversized decoded image, quarantine, expiry during acceptance | No approval/dispatch; no public file access; clear resubmission path |
| Fare tampering | Send price, distance, commission, role fields | Reject unknown writes; final price equals owned accepted quote |
| Complete twice/crash after commit | Retry keys and different keys; worker redelivery | One payment/earning/commission/balanced journal; correct original result or state conflict |
| Cash claim conflict | Driver report, passenger dispute, reviewer resolution | Immutable PaymentEvents, no deleted history, only independent approved resolution |
| Invalid journal/refund | Unbalanced lines, mixed currency, repeat reversal, excess total refund/settlement, reversal after paid commission, concurrent credit returns | Invalid commit refused; valid credit shown separately; no duplicate credit return or partial statement updates |
| Worker/Redis crash | Kill between DB commit and event publication, lose broker jobs | Outbox/scan recovers, duplicate transport harmless, no phantom rides |
| Map/SMS/push outage | Timeouts, invalid upstream responses, exhausted quota | Honest failures; existing ride state preserved; no false success or fare |
| Future duplicate callbacks | Sandbox replay/out-of-order/signature/amount/currency mismatch | No duplicate financial effect; invalid callback cannot confirm payment; release gate for electronic phase |

Test deadlock retry limits and stable lock order with stress repetition. Success requires zero invariant violations, not a particular winning driver. Include exact boundary values (zero/maximum money, quote expiry, 30-second freshness, five failed PIN attempts). Use property-based tests for fare nonnegativity, rounding reproducibility and commission+net=gross. Reconcile ledger by independent summation rather than comparing a function to itself.

## Mobile, dashboard and operations acceptance

Test fresh install, denied/revoked permissions, poor accuracy, OS process death, battery saver, app background/foreground, cellular changes, offline navigation and device takeover. Confirm no tracking samples are emitted after offline/log out. Test TalkBack/VoiceOver, font scaling, Uzbek/Russian truncation, keyboard focus and contrast. Dashboard must not leak internal notes or allow self-approved finance changes. Django Admin must invoke services and reject raw ride/journal state edits.

Provider field benchmark and interviews are separate from automated QA: use the sample in MARKET_RESEARCH, with legal pickup verification. Never describe map quality as proven by mocked API tests. Cash and incident scripts require supervised operator/driver walkthroughs.

Load test PRD envelope for 60 minutes plus a twofold 10-minute burst, on a documented staging host. Measure p95 latency/event lag, resource saturation, queue delay, query plans and assignment errors. Include spatial queries with realistic synthetic density and stale-driver ratios. Verify GiST use using EXPLAIN ANALYZE. Restore encrypted backup into isolated infrastructure and check constraints, journals, outbox recovery and deletion tombstones. Demonstrate RPO≤15m/RTO≤4h before relying on those targets.

## CI and release evidence

Per change: lint, focused unit/permission/service tests, migration drift and schema/client contract checks. Before merge for ride/money work: real DB concurrency and integration tests. Before candidate release: E2E, accessibility, dependency review and staging smoke. Before pilot: load/restore exercises, external security review proportionate to risk, operator rehearsal and all legal/business gates.

Maintain a release evidence record with commit, environment, test commands/results, device/OS, provider contract versions, failures/waivers, reviewer and date. Critical auth/assignment/financial/PII failures cannot be waived to meet a date. Coverage targets are secondary; require explicit tests for all critical invariants and permissions, not blanket superficial line coverage.

## Assumptions, dependencies, unresolved decisions

D13 supplies build versions/device matrix; D14 supplies independent reviewer, target host and operational coverage. No performance or safety claim is proven by this planning document. Framework/service tests become executable after approved implementation; the current deliverable is the test specification and cross-document review.
