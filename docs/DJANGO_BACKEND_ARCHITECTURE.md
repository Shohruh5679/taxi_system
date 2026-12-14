# Django Backend Architecture

Status: proposed, 2026-11-21. Paths below are future implementation paths, not files already created.

## Layout and responsibility

`backend/config/settings/{base,development,production,test}.py` owns environment configuration. `config/{urls,asgi,wsgi,celery}.py` owns entry points. `backend/apps/` contains business modules; `backend/tests/` contains cross-module and concurrency tests. `backend/scripts/`, `backend/requirements/`, `backend/manage.py`, `backend/Dockerfile`, `backend/.env.example`, and `backend/pyproject.toml` are created only after review.

| App | Owned records and responsibility |
|---|---|
| common | IdempotencyRecord, OutboxEvent, versioned PlatformConfig, shared error/clock primitives; no unrelated business logic |
| accounts | Custom User, UserSession, OTPChallenge, staff MFA, PrivacyRequest, ConsentRecord, PolicyDocument, LegalHold, DeletionTombstone; identity/privacy lifecycle |
| passengers | PassengerProfile and passenger read selectors |
| drivers | DriverProfile, DriverAvailability; onboarding and eligibility |
| vehicles | Vehicle and driver-vehicle ownership rules |
| documents | DriverDocument, VehicleDocument, EvidenceAsset, VerificationRequirement; quarantine, validation, review and expiry |
| locations | Narrow provider adapters for search/reverse/route, normalized coordinates; no fare logic |
| service_areas | Stable ServiceRegion, ServiceArea versions, hours and lawful PickupPoint configuration |
| ride_categories | RideCategory eligibility and display |
| pricing | PricingRule, FareQuote, FareBreakdown; immutable calculations |
| rides | Ride, RideStatusHistory; lifecycle commands and participant authorization |
| dispatch | RideOffer, DispatchAttempt; selection, timeout and atomic acceptance coordination |
| tracking | DriverLocation, TrackingPoint; ingestion, freshness and authorized projections |
| payments | Payment, PaymentEvent, Refund, Settlement, FinancialAdjustment; provider boundary and reconciliation |
| wallets | DriverWallet, LedgerAccount, JournalEntry, JournalLine; accounting projections, not stored value |
| commissions | CommissionRule, PlatformCommission, DriverEarning; snapshot and allocation services |
| notifications | DeviceInstallation, Notification, NotificationDelivery; templates, channels and retries |
| ratings | Rating and safe aggregate projection |
| support | SupportTicket, SupportMessage; incident and dispute workflow |
| analytics | Scoped aggregate selectors/reports; no raw event warehouse in MVP |
| audit | AuditLog; append-only security/administrative evidence |
| promotions | Deferred PromoCode / PromoRedemption design only; no MVP endpoints |

Keep modules small; do not generate empty app scaffolding merely to match the list. Create each with its first reviewed feature. Django Admin registrations belong to their owning apps. All Django apps use stable app labels, independent of marketing brand.

## Layering

`models.py` defines relations and local constraints. `serializers.py` checks types, formats, lengths and API representation. `permissions.py` verifies actor capability and object scope. `selectors.py` contains reusable filtered reads. `services.py` or `services/` owns transactions and cross-record invariants. `views.py` orchestrates request, service and response. `tasks.py` calls the same services with explicit system actor and source event. `consumers.py` authenticates, validates and delegates; `routing.py` defines WSS routes. Avoid repositories wrapping every ORM call or signals that hide financial side effects.

Dependency direction: accounts/common → configuration/driver evidence → pricing/tracking → rides/dispatch → finance → notifications/analytics. Rides orchestrates commission/payment services through explicit functions; those modules must not import ride views. Use local imports only where necessary and enforce architectural boundaries in review. Email/SMS/FCM/routes are injected adapters with contract tests. Testing uses deterministic clock/provider fakes; no fake production data.

## Critical service contracts

| Service | Input | Transactional result |
|---|---|---|
| verify_otp | challenge, code, device | Consume challenge once, create identity if needed, create session, return tokens |
| submit_driver_application | actor, owned vehicle/evidence IDs | Lock profile, confirm scanned evidence, transition draft/rejected → pending |
| set_driver_online | actor, vehicle, area, location epoch | Validate documents/debt/area; update availability and tracking ownership |
| create_quote | passenger, endpoints, category | Obtain route outside transaction, validate active config, save immutable quote |
| request_ride | actor, quote_id, idempotency key | Lock user, recheck eligibility/quote/area, create draft→searching history and outbox |
| accept_offer | driver, offer, expected_version, key | Lock participants/ride/availability/offer; set winner, revoke competing offers |
| transition_ride | actor, ride, action, version, reason/PIN | Validate state and scope, increment version, append history/outbox |
| complete_ride | driver, ride, version, key | Terminal state plus fare/payment/earning/commission/journal once |
| resolve_financial_adjustment | different finance reviewer, proposal | Verify evidence/scope; immutable journal/payment event and audit |

Critical services also authenticate account status and session revocation at commit time where suspension races matter. System actors are named permissions, not a blanket bypass. Lock order: participant User rows sorted by UUID → Ride → DriverAvailability → RideOffer → financial/account rows sorted by UUID. A worker first reads candidate IDs, locks in that order, then re-reads to reject stale assumptions. Never lock a ride and then acquire participant locks in reverse order. Unique constraints remain the final safety net. Retry deadlocks a bounded number of times only with idempotency.

## Framework and build choices

Required: DRF, django-filter with allowlisted filters; drf-spectacular OpenAPI generation/validation; Channels and channels-redis; Daphne ASGI; Celery plus one Beat; SimpleJWT with blacklist; Pillow for controlled image decoding; pytest/pytest-django; Ruff. PostgreSQL/PostGIS is required in integration tests, not substituted by SQLite. GeoDjango native GDAL/GEOS/PROJ dependencies live in Docker to avoid Windows DLL drift. Database migrations include extensions, custom indexes and constraint triggers when ORM constraints are insufficient.

Use a custom User before the first migration. Mark phone-only accounts with unusable password; staff password credentials use Django password validation and Argon2 where configured. Secrets come from environment/secret mounts, never image layers. Production checks fail on mock OTP, DEBUG, default keys, missing hosts and insecure cookies.

## Assumptions, dependencies, unresolved decisions

Depends on API, database and security specifications. D13 freezes dependency versions and supported device SDK versions after a compatibility spike. DRF schema generation and Flutter/TypeScript client generation are planned deliverables; no OpenAPI artifact or generated client exists yet. See [TESTING_STRATEGY.md](TESTING_STRATEGY.md) for required service/transaction tests.
