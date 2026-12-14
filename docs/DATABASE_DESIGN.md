# Database Design

Status: proposed logical/physical schema, 2026-11-21; no migrations exist yet. PostgreSQL with PostGIS/GeoDjango is mandatory.

## Shared conventions

Unless stated otherwise, every entity has a UUID primary key, UTC `created_at` and `updated_at`, explicit foreign keys, and a constrained status enum where applicable. Mutable API resources also have a positive integer `version` for optimistic concurrency. Immutable events instead have `created_at` only. Use `timestamptz`, bigint minor-unit money (UZS exponent 2), integer meters/seconds/basis points, and bounded text. No floating money. UUIDs reduce accidental enumeration but never substitute for authorization. `User.phone_e164` is unique when present, normalized, encrypted at rest at the storage level, and excluded from routine logs; lawful anonymization clears it and revokes access.

Ownership/history/finance FKs use PROTECT (or RESTRICT) so account deletion cannot cascade into financial history. Erasure pseudonymizes identity according to legal retention. CASCADE only applies to disposable children such as delivery attempts after authorized retention purge; SET_NULL applies to optional deleted nonessential actor references with a preserved actor pseudonym. Soft deletion is not a universal privacy solution. Versioned configuration is immutable once referenced.

`PointField(srid=4326, geography=True)` for driver/ride/quote locations supports distances in meters; longitude is x and latitude y. Service-area `MultiPolygonField(srid=4326)` uses geometry with GiST and validated non-self-intersecting polygons. Use explicit geography casts/indexes when querying distance across geometry. Bounding-box/spatial filters precede distance sort. API coordinates are named `lat`/`lng` to prevent reversal.

## Identity and onboarding

| Entity | Fields / relationships | Integrity and indexes |
|---|---|---|
| User | phone_e164 nullable only after anonymization, display_name, locale(uz/ru/en), schema-validated notification_preferences, status(active/suspended/deletion_pending/anonymized), auth_version, Django password/is_staff flags | unique non-null phone; active identity requires phone; index status; no client-writable is_staff or groups |
| PassengerProfile | user 1:1, onboarding_completed_at, preferred_language | unique user |
| DriverProfile | user 1:1, service_region, verification_status(draft/pending/approved/rejected/suspended), submitted_at, reviewed_by, reason, approved_at, approved_profile_photo nullable | unique user; index region/verification_status/submitted_at; reviewer is staff; optional photo references reviewed DriverDocument |
| UserSession | user, device_installation nullable, refresh_family_id, last_refresh_jti_hash, expires_at, revoked_at, auth_version, last_seen_at | indexes user/revoked_at and expires_at; retain consumed refresh-token lineage for replay detection |
| OTPChallenge | phone lookup hash, encrypted destination, code HMAC, purpose, expires_at, attempt_count, consumed_at, send_count | phone/purpose/created index; attempts ≥0; keyed hash resists offline brute force of six-digit codes |
| ConsentRecord | user, policy_document, action(accept/withdraw), locale, occurred_at, source, request_id | append-only, unique request_id; latest event determines consent; withdrawal does not violate acceptance uniqueness |
| PrivacyRequest | user, type(access/correction/deletion), status, submitted_at, verified_at, resolved_at, reason, assigned_staff | user/time and status indexes; no automatic deletion of legally retained records |
| Vehicle | driver, plate_normalized, make/model/color/year, category, review_status, active, version | unique active plate (partial); driver/active index; application validates year/category |
| DriverDocument | driver, kind, encrypted identifier if necessary, object_key, sha256, mime/size, scan_status, review_status, issued_at/expires_at, reviewer, rejection_reason, supersedes_id | index driver/kind/review_status and expires_at; required expiry ordering; no public URL |
| VehicleDocument | vehicle plus same evidence/review fields as DriverDocument | index vehicle/kind/review_status and expires_at |
| DriverAvailability | driver 1:1, state(offline/online/busy), selected_vehicle, service_area, go_offline_after_ride, tracking_epoch, tracking_session, last_offer_at | unique driver; index area/state; service validates owned approved vehicle and busy state |

Staff roles use Django Group/Permission and an explicit `StaffAreaGrant(user,service_region)` join (unique pair); grants attach to stable regions so publishing a new boundary version cannot lose or expand scope accidentally. A driver's onboarding region determines review scope; passengers are visible only through rides/tickets in granted regions, with unrelated history hidden. Global privacy/security access requires a separate explicit permission. MFA uses a reviewed Django-compatible package with encrypted secret/recovery-code hashes; staff sessions use Django Session plus `StaffSessionSecurity(session_key,user,mfa_verified_at,revoked_at)` for step-up and revocation. Package-owned SimpleJWT outstanding/blacklisted token tables support rotation; UserSession adds device/family revocation. A separate `RefreshTokenUse(session,jti_hash,consumed_at)` immutable unique-jti record supports family replay detection without storing raw tokens.

Document review states: uploaded → scanning → pending_review → approved/rejected; scanning may fail/quarantine. Superseding an approved document requires reviewing replacement; expiry is a time guard even if its review label remains approved. Driver verification requires a complete approved set. Vehicle changes increment version and re-review relevant evidence.

## Geography and pricing

| Entity | Fields / relationships | Integrity and indexes |
|---|---|---|
| ServiceRegion | stable key, localized name | unique key; stable identity across boundary versions |
| ServiceArea | region, version, name/localized labels, boundary, timezone, hours JSON schema, enabled, effective range | unique region/version; GiST boundary; no overlapping active versions; disabling prevents new quotes/bookings |
| PickupPoint | area version, label translations, point, active, access_note | GiST point; curated lawful meeting points |
| RideCategory | stable code, localized name, max_passengers, active | unique code; capacity >0 |
| PricingRule | area version, category, version, effective range, publication_status, formula inputs from PRICING_ENGINE, approver | unique scope/version; nonnegative inputs; exclusion constraint on published scope/time range using btree_gist |
| CommissionRule | area version, category, version, rate_bps, effective range, published, approver | bps 0..10000; same nonoverlap protection |
| FareQuote | passenger, area version, category, pricing_rule, commission_rule, pickup/destination point and labels, route_m/duration_s, provider/reference/time, amount_minor, calculation snapshot, expires_at | index passenger/created_at and expires_at; amount ≥0; immutable; route ≥0; consumed once via Ride.quote unique |
| FareBreakdown | ride 1:1, quote, calculation inputs/components, rounding delta, total_minor, currency | unique ride; immutable; total equals booked quote in MVP; reconcile inputs as pricing document specifies |

Configuration snapshots are constrained structured JSON for immutable calculation inputs, not a substitute for relational owners/statuses. Do not retain third-party geometry/search results beyond licensed rights. Admin-provided boundaries must be valid, bounded in size, reviewed and nonoverlapping for simultaneously enabled areas in MVP; publication locks the configuration scope.

## Rides, dispatch and tracking

| Entity | Fields / relationships | Integrity and indexes |
|---|---|---|
| Ride | passenger, driver nullable, vehicle nullable, quote unique, area version, category, status, version, pickup/destination snapshot, booked_fare_minor, commission_bps, search_deadline, accepted/arrived/started/completed/cancelled timestamps, terminal_reason, pickup_pin_hash and encrypted display value | indexes passenger/created_at, driver/created_at, status/search_deadline, area/status; checks assignment fields and timestamps for assigned/started/completed states |
| RideOffer | ride, driver, state(pending/accepted/rejected/expired/revoked), expires_at, responded_at, sequence, ride_version_at_offer | unique ride/driver (no repeat in MVP); pending indexes expiry; partial unique pending per ride and pending per driver; partial unique accepted per ride |
| DispatchAttempt | ride, round number, started_at, completed_at, outcome, radius_m, config snapshot, provider_failure, candidate_count | unique ride/round; no passenger PII in diagnostic data |
| RideStatusHistory | ride, version, from_status nullable for creation, to_status, actor_user nullable, actor_type, reason, request_id, occurred_at | unique ride/version; index ride/occurred_at; append-only |
| DriverLocation | driver 1:1, point, accuracy_m, heading/speed optional, recorded_at, received_at, tracking_epoch, sequence | GiST point; index received_at; unique driver; sequence ≥0; accuracy ≥0 |
| TrackingPoint | driver, ride nullable, point, accuracy, recorded_at, received_at, tracking_epoch, sequence | unique driver/epoch/sequence; ride/received_at index; BRIN received_at at scale; no offline collection |

Partial unique Ride.passenger for statuses `draft,searching,offered,accepted,driver_arriving,driver_arrived,in_progress`; partial unique Ride.driver for `accepted,driver_arriving,driver_arrived,in_progress` when driver non-null. Cross-role exclusivity (driver in one ride cannot be passenger in another) requires User row locks and service checks; a single ordinary index cannot express both columns. All creation/assignment paths must follow that protocol. Consider a dedicated participant reservation table if future write paths multiply; not required for pilot.

Status edges cannot be enforced by a static CHECK alone. Revoke direct table writes from ordinary interfaces, use transition services, append history and test all edges. All `version` increments and financial effects are transactional. `DriverAvailability.busy` is a projection checked against active ride; repair worker may reconcile it but cannot fabricate or remove an assignment.

DriverLocation holds latest valid position at ingestion rate (~5 seconds active / 15 seconds idle). Redis optionally mirrors it. Persist active-ride TrackingPoint at most every 15 seconds plus lifecycle boundaries; idle drivers need only latest location, not a permanent trail. Retention and purge remove last position after offline timeout. Freshness uses server receive time and validated device timestamp; never authorize from stale Redis alone.

## Payments, earnings and accounting

| Entity | Fields / relationships | Integrity and indexes |
|---|---|---|
| Payment | ride 1:1, method(cash; future provider), status, amount_minor, currency, provider_reference nullable | unique ride; provider/reference unique when present; amount ≥0; MVP amount equals FareBreakdown |
| PaymentEvent | payment, event_id, from/to status, actor, reason/evidence reference, occurred_at | unique event_id; append-only; payment/time index |
| DriverEarning | ride 1:1, driver, gross_minor, commission_minor, net_minor, currency | unique ride; gross=commission+net; nonnegative; immutable |
| PlatformCommission | ride 1:1, driver, rule, rate_bps snapshot, amount_minor, journal_entry | unique ride; immutable, amount ≥0 |
| DriverWallet | driver 1:1, currency, outstanding_commission_minor projection, last_journal_id | unique driver/currency; rebuildable from ledger; no spending/withdrawal function |
| LedgerAccount | owner_driver nullable, code, currency, class(asset/revenue/clearing/adjustment) | unique code/owner/currency including separate uniqueness for null owner; no mixed currencies |
| JournalEntry | source_type, source_id, operation, reversal_of nullable, reason, actor, approved_by, posted_at | unique source_type/source_id/operation; partial unique reversal_of for full reversal; append-only |
| JournalLine | journal_entry, account, debit_minor, credit_minor, currency | exactly one positive side; amounts ≥0; immutable |
| Settlement | driver, amount_minor, currency, method, reference, evidence_key, status(submitted/approved/rejected), submitted_by, reviewed_by, journal_entry nullable | unique normalized method/reference; amount >0; different submitter/reviewer; index driver/status |
| FinancialAdjustment | ride/payment/driver references, type(commission_reversal/commission_credit_return/cash_resolution/cash_refund), amount_minor nullable, resolution nullable, reason, evidence, status(proposed/approved/rejected), proposer/reviewer, journal_entry nullable | money types require amount >0; cash_resolution requires null amount and resolution(collected_reported/uncollected); reviewer != proposer; immutable after decision; unique posted journal |
| Refund | payment, adjustment, amount_minor, payer, status(requested/approved/reported/verified/rejected), evidence, provider_ref nullable | amount >0; aggregate refunds ≤ original collected amount under locked payment; unique provider/ref when present |

Enforce journal balance per entry and one currency with a deferred constraint trigger at commit; row checks alone cannot sum multiple lines. Ledger write role cannot update/delete posted entries or lines. Journal creation, earning/commission and completion commit together. DriverWallet updates under account lock in the same transaction, with reconciliation to the authoritative journal. Financial amounts use bigint checked for overflow, not unchecked input multiplication.

DriverWallet outstanding commission is signed: a negative value represents an accounting credit after reversal of previously settled commission, not a stored-value service. Settlement approval locks the account and cannot exceed positive outstanding debt. Commission-credit return approval requires verified transfer evidence and cannot exceed the current negative balance magnitude; debit driver receivable and credit settlement clearing once. Driver statements display debt and credit distinctly.

Future `ProviderEvent(provider,event_key,payload_digest,verification_status,processed_at,payment)` has a unique provider/event key and retains minimal/redacted payload. `PromoCode(code,validity,limits,status)` and `PromoRedemption(promo,passenger,ride,discount_minor)` are deferred designs; redemption must eventually lock quota counters, enforce unique redemption rules and fund an auditable subsidy. They need no MVP migrations or APIs.

## Communication and infrastructure records

| Entity | Fields / relationships | Integrity and indexes |
|---|---|---|
| Rating | ride, passenger, driver, score, comment nullable, moderation_status | unique ride/passenger; score 1..5; completed ride/ownership checked in service |
| SupportTicket | creator, ride nullable, category, priority, status(open/in_review/resolved/closed), assigned_staff, resolution | creator/time and status/priority indexes; ride ownership verified |
| SupportMessage | ticket, author, body, visibility(public/internal), created_at | ticket/time index; internal notes never exposed to passenger/driver |
| Notification | recipient, event_id, type, template_version, safe payload, read_at | unique recipient/event_id/type; recipient/time index |
| NotificationDelivery | notification, channel, device nullable, attempt, status, provider_ref, next_attempt_at | uniqueness per channel/device/attempt with explicit null handling; due index |
| DeviceInstallation | user, platform, installation_id, encrypted push_token, locale, preferences, last_seen, revoked_at | unique installation_id; push token uniqueness; reassignment only on authenticated registration |
| AuditLog | actor pseudonym/user, action, target type/UUID, area, reason, redacted before/after, request_id, occurred_at | target/time, actor/time, area/time; append-only; audited restricted reads |
| IdempotencyRecord | actor, route_scope, key, request_hash, state, response_status, safe response/resource reference, expires_at | unique actor/route_scope/key; expiry index; no token/PIN response caching |
| OutboxEvent | event_id, aggregate_type/id, version, event_type, safe payload, attempts, next_attempt_at, published_at | unique event_id; due partial index; index aggregate/version |
| EvidenceAsset | owner, purpose(support/settlement/adjustment), target_type/id nullable until attached, object_key, mime/size/hash, scan_status | private JPEG/PNG, same quarantine pipeline as documents; attach only to owned/authorized target; orphan purge after 24h |
| LegalHold | target_type/id, reason, owner_staff, review_at, expires_at, released_at | indexed target and expiry; audited creation/release by privacy/legal permission |
| DeletionTombstone | pseudonymous subject/object reference, purge_scope, executed_at, backup_expiry_at | append-only, no copied PII; retained until all relevant backups expire |
| PolicyDocument | type, version, locale, content/reference, published_at | unique type/version/locale; immutable published text; required policy selection in PlatformConfig |
| PlatformConfig | version, published_at, schema-validated limits/hours defaults/support contacts/app minima/required policy versions | no secrets; immutable approved versions; API exposes only public subset |
| VerificationRequirement | region, document_kind, subject_type, required, expiry_required, effective range | unique scoped rule/version; approved legal checklist drives onboarding and eligibility |

Business commands retain idempotency records for at least 24 hours. Ride/quote/financial unique source keys prevent later retries duplicating effects after cleanup. Auth/token endpoints do not persist secret responses in IdempotencyRecord; use challenge consumption/session-family rules instead. Outbox rows contain references rather than phone, PIN or exact document content.

EvidenceAsset references use validated target allowlists, not arbitrary database model names; ownership/area is checked again on attachment/download. Financial assets follow finance retention, ticket assets follow ticket retention. Initial PlatformConfig, PolicyDocument and VerificationRequirement are managed through audited service-backed Django Admin, not unrestricted SQL. Privacy/legal staff manage LegalHold through the same controlled admin service. Configuration stores no API secrets. Purge jobs may null quote/ride endpoint fields only after terminal status and approved retention, set `precision_removed_at`, and retain area/calculation data; checks require precise endpoints on nonterminal rides. These explicitly authorized privacy redactions do not change financial facts.

## ER overview

```mermaid
erDiagram
  User ||--o| PassengerProfile : has
  User ||--o| DriverProfile : has
  DriverProfile ||--o{ Vehicle : owns
  DriverProfile ||--o{ DriverDocument : proves
  Vehicle ||--o{ VehicleDocument : proves
  User ||--o{ FareQuote : requests
  FareQuote ||--o| Ride : books
  Ride ||--o{ RideOffer : offers
  Ride ||--o{ RideStatusHistory : transitions
  Ride ||--o| FareBreakdown : finalizes
  Ride ||--o| Payment : records
  Ride ||--o| DriverEarning : earns
  Ride ||--o| PlatformCommission : accrues
  JournalEntry ||--|{ JournalLine : balances
  LedgerAccount ||--o{ JournalLine : records
  User ||--o{ SupportTicket : submits
```

## Assumptions, dependencies, unresolved decisions

Schema reflects fixed fare, one vehicle per active driver session and sequential offers. D02/D03/D12 approve tax, retention and finance rules. [PRIVACY_POLICY_REQUIREMENTS.md](PRIVACY_POLICY_REQUIREMENTS.md) owns exact proposed retention; implement indexed, resumable purge jobs with legal holds. Verify spatial query plans and constraints on the pinned PostgreSQL/PostGIS versions. Partition only after measured history growth. Migrations, restore rehearsal and real concurrency tests are required; this is a design, not a validated database.
