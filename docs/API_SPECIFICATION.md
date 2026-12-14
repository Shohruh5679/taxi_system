# HTTP API Specification

Status: proposed v1 contract, 2026-11-21. This is a design specification; endpoints are not implemented. drf-spectacular will generate and validate the machine-readable OpenAPI artifact during implementation.

## Protocol and shared schemas

Base `/api/v1/`; HTTPS only in production; trailing slash required. UUIDs are strings; times RFC3339 UTC; all money `{amount_minor: integer, currency: "UZS"}` with exponent 2; locations `{lat: number, lng: number}` with lat [-90,90], lng [-180,180]. Reject unknown write fields, nonfinite numbers, excess lengths and unsupported locales. Never accept user_id/role/price/status as authoritative owner or state.

Mobile auth: `Authorization: Bearer <access>`. Staff dashboard: same-origin Secure HttpOnly Django session and `X-CSRFToken` on unsafe methods, with MFA. `/admin/` has the same staff access policy. Lists use `{results: [], next_cursor: string|null}`, default 20/max 100, stable `(created_at,id)` cursor ordering. Allowlisted filters only; date filters are explicit UTC ranges. GET collection filters may include status/area only if the actor is permitted that scope.

Error schema: `{error:{code,message,fields?,request_id,retryable,current_version?}}`. Codes and field keys are stable; user text is localized. 400 malformed input; 401 absent/expired/revoked authentication; 403 authenticated but lacking action capability; 404 missing or hidden object; 409 version/state/idempotency conflict; 413 file size; 415 file type; 422 valid-shaped business input outside supported area/category; 429 throttled with `Retry-After`; 503 dependency unavailable. All errors omit private data. Log request IDs, never token/OTP/PIN payloads.

For ride creation and all authenticated state-changing POST/PATCH/DELETE commands below, require `Idempotency-Key` (UUID), with these explicit exceptions: auth/credential operations use their own consumption rules; session/device revocation is naturally idempotent; transient contact/download/realtime grants are freshly authorized and rate-limited without cached secret responses; location ingestion deduplicates by tracking epoch/sequence. Key scope is actor + method + canonical route. Same key/body replays original status and safe representation/reference for ≥24h; changed body returns 409 `idempotency_conflict`; concurrent in-progress request returns 409 `request_in_progress` with retry hint. Persist mutation and idempotency result atomically. Reauthorize replays; redact sensitive values and obtain them from protected GET. Unique business source keys prevent duplicate effects after expiry.

Ride commands require `expected_version`; resource configuration/review writes require `version`. A replay is resolved before optimistic-version rejection. No generic PATCH of ride/payment status exists. All successful ride commands return a current `RideView` with 200; creation returns 201. Version increments with every ride lifecycle transition. Other creates return 201, updates 200, delete/logout/revoke 204 unless specified.

`RideView`: id, version, status, category, service_area_id, pickup/destination (participant-specific), booked_fare, payment_summary nullable, timestamps, terminal_reason, allowed_actions, driver public profile/vehicle after assignment, tracking `{point?,recorded_at?,received_at?,stale}`. Passenger-only pickup PIN is delivered via the owned ride detail response after assignment with `Cache-Control: no-store`, never in list/push/logs. Driver sees no PIN. Staff sees redacted fields unless incident scope requires access; no PIN display for staff.

`PublicDriver`: display_name, approved profile photo if opted/authorized, vehicle make/model/color/plate, category, moderated average rating/count. Exclude documents, home address and personal phone. `OfferView`: id, ride_id, ride_version, expires_at, coarse pickup/destination area labels, pickup distance/ETA, category, locked fare. Offer details available only to its driver while pending; exact pickup and contact become accessible only after acceptance.

## Authentication, profile and privacy

| Method / path | Input → output | Authorization / main checks |
|---|---|---|
| GET `/config/` | → locales, published hours, app minimum versions, support channels, feature flags, policy versions | Public, cacheable; no secrets or private provider keys |
| POST `/auth/otp/request/` | phone_e164,purpose(login),locale → 202 challenge_id,expires_at,retry_after_s | Public; generic account response, SMS budget and phone/IP/device limits |
| POST `/auth/otp/verify/` | challenge_id,code,installation_id → access,refresh,session_id,user_summary | Public; atomic single-use verification, ≤5 attempts, five-minute challenge; no idempotency secret replay |
| POST `/auth/token/refresh/` | refresh → rotated access/refresh | Token family check; reuse revokes family; clients serialize refresh |
| POST `/auth/logout/` | refresh/session binding → 204 | Current session; blacklist family and revoke UserSession; repeat safe |
| GET `/me/` | → profile, server capabilities, verification, active_ride_id | Current authenticated user |
| PATCH `/me/` | display_name,locale,version → profile | Self only; name 1..80; no role/phone edits |
| GET `/me/sessions/` | → owned device/session summaries | Self; never token values |
| DELETE `/me/sessions/{id}/` | → 204 | Self; revoke family/socket access; repeat safe |
| POST `/me/consents/` | policy_type,version,accepted → consent event | Self; policy version exists; required terms for booking |
| POST `/me/privacy-requests/` | type,details → request | Self; reauthentication for export/deletion; support tracks verification |
| GET `/me/privacy-requests/` | → owned requests | Self |
| GET/PATCH `/me/notification-preferences/` | marketing,push,locale,version → preferences | Self; mandatory safety/transactional status remains in app |
| POST `/devices/` | installation_id,platform,push_token → device_id | Self; authenticated rebinding revokes prior owner's binding |
| DELETE `/devices/{id}/` | → 204 | Owned installation, naturally idempotent |
| GET `/notifications/` | → owned notification list | Self |
| POST `/notifications/{id}/read/` | → read_at | Owner only |

OTP is login/registration for a local +998 number in the pilot; international numbers need provider and abuse review. Phone changes/recycled-number recovery are manual support with documented identity review, never raw profile PATCH. Notification preferences reside on User/DeviceInstallation as schema-versioned preference data. Auth errors do not reveal whether a phone is registered. Mock OTP is test/local-only, no production response/log disclosure.

## Driver onboarding and availability

| Method / path | Input → output | Authorization / checks |
|---|---|---|
| POST `/driver/application/` | region_id,declaration/consent → DriverProfile(draft) | Self, enabled onboarding region; does not grant driving permission |
| GET `/driver/profile/` | → verification, required_documents, rejection reasons | Own profile |
| PATCH `/driver/profile/` | region_id,version → profile | Own draft/rejected profile, enabled onboarding region; name/locale use me; approval fields forbidden |
| GET/POST `/driver/vehicles/` | vehicle fields → owned vehicles/vehicle | Own driver; plate normalization, category/year; review required |
| GET/PATCH `/driver/vehicles/{id}/` | plate,make,model,color,year,category_id,active,version → vehicle | Owned; no change to active ride vehicle; material changes require re-review |
| POST `/documents/` | multipart file,kind,subject_type(driver/vehicle),subject_id,expires_at → 202 document_id,scan_status | Owned subject; ≤10 MiB JPEG/PNG only; server sniff/decode/quarantine |
| GET `/documents/{id}/` | → metadata/review state | Owner or scoped verifier; no storage key exposure |
| POST `/documents/{id}/download/` | reason for staff → short-lived signed URL | Owner/scoped verifier; audited, no-store, private access |
| POST `/driver/application/submit/` | version → pending profile | Own complete scanned evidence set; rejected resubmission permitted |
| PUT `/driver/availability/` | state(online/offline),vehicle_id?,area_id?,go_offline_after_ride?,version → availability,tracking_epoch | Verified driver; online requires current valid location via initial sample in this request, approved owned vehicle and no conflict |
| GET `/driver/availability/` | → availability/tracking_epoch | Own driver |
| GET `/driver/offers/` | → pending unexpired offers | Eligible owner only; poll fallback |
| POST `/driver/offers/{id}/accept/` | expected_version → RideView | Pending offered driver; lock/revalidate as dispatch spec |
| POST `/driver/offers/{id}/reject/` | expected_version,reason(optional enum) → offer state | Owner; pending and unexpired; no ride assignment |
| POST `/driver/location/` | tracking_epoch,seq,recorded_at,point,accuracy_m,heading?,speed? → accepted_seq,received_at | Owning tracking session, online/busy; same validation as WSS fallback |
| GET `/driver/earnings/` | from,to → gross,commission,net,reported_cash,disputed_cash,outstanding_commission,adjustments | Own driver only; bounded range ≤93 days; labeled accrual vs collection |
| GET `/driver/statement/` | cursor,from,to → immutable entries and settlement status | Own driver, no another driver's journal lines |
| GET `/driver/ratings/` | → moderated aggregate/count | Own driver; no unnecessary passenger identity |
| POST `/driver/settlements/` | amount_minor,method,reference,evidence → submitted settlement | Own driver; positive amount, no self-approval |

Initial online sample fields: `recorded_at,point,accuracy_m`; require ≤30-second age and accuracy ≤100 m. Online creates a new tracking epoch bound to the current UserSession. A different device must explicitly take over (same availability command with `take_over:true` and reauthentication); revoke previous epoch and send disconnect. App UI explains this. Availability PUT uses an idempotency key as a business command.

## Maps, quotes and rides

| Method / path | Input → output | Authorization / checks |
|---|---|---|
| GET `/service-areas/` | → enabled area IDs/versions, bounds, hours, pickup points | Authenticated; configuration only |
| GET `/ride-categories/` | area_id → available categories | Authenticated; enabled area |
| GET `/locations/search/` | q,bias_lat,bias_lng,locale → candidates with point/label/provider reference | Authenticated, length 2..160, throttle and vendor session rules |
| GET `/locations/reverse/` | lat,lng → label/attribution | Authenticated; no promise of exact address |
| GET `/availability/nearby/` | lat,lng,category_id → availability_band(low/medium/high/none), approximate cells | Passenger; no real driver IDs/coordinates; suppress sparse cells |
| POST `/fare-quotes/` | pickup,destination,category_id → quote_id,fare,distance_m,duration_s,expires_at,rule_version,terms | Passenger; route/config server validated; ownership tied to session user |
| POST `/rides/` | quote_id → 201 RideView(searching) | Passenger; valid own unconsumed quote, enabled hours/area, required consent, no active ride in either role |
| GET `/rides/active/` | → RideView or `{ride:null}` | Self participant only |
| GET `/rides/` | cursor,role,status? → owned ride summaries | Self passenger or assigned driver; no offer-only history exposure |
| GET `/rides/{id}/` | → RideView | Passenger/assigned driver/scoped staff |
| POST `/rides/{id}/cancel/` | expected_version,reason enum → RideView | Participant only before start; operations incident route needed after start |
| POST `/rides/{id}/arriving/` | expected_version → RideView | Assigned driver, accepted only |
| POST `/rides/{id}/arrived/` | expected_version → RideView | Assigned driver, driver_arriving; location radius/freshness guard |
| POST `/rides/{id}/start/` | expected_version,pickup_pin → RideView | Assigned driver, driver_arrived; PIN ≤5 attempts, support lockout resolution |
| POST `/rides/{id}/complete/` | expected_version → RideView with Payment pending | Assigned driver, in_progress; fresh destination proximity ≤300 m or staff-reviewed exception |
| POST `/rides/{id}/contact/` | purpose(pickup/ride_issue) → approved dial target,expires_at | Assigned participants in accepted/arriving/arrived/in_progress; consent policy D10; audited/rate-limited |
| GET `/rides/{id}/receipt/` | → fare components,payment_state,commission hidden from passenger,receipt_type | Participant/scoped finance; completed only; not claimed fiscal until legal sign-off |
| POST `/rides/{id}/ratings/` | score(1..5),comment≤1000 → rating | Ride passenger after completion; one per ride; own score cannot be silently overwritten |

Quote request example (points illustrative only, not a validated service boundary):

```json
{"pickup":{"lat":41.378,"lng":60.359,"label":"Selected pickup"},"destination":{"lat":41.387,"lng":60.367,"label":"Selected destination"},"category_id":"<uuid>"}
```

Booking request `{"quote_id":"<uuid>"}` never includes a fare, driver or requested status. Response includes version 2 after atomic draft version 1 → searching version 2; subsequent versions are monotonic. Two different keys with the same consumed quote return 409 `quote_already_booked` and the owned ride ID. Nearby availability is an honest coarse aggregate; do not animate fake drivers or expose sparse exact locations. No database row is needed for the aggregate beyond eligible DriverLocation/Availability.

## Payments, support and websocket tickets

Local cash demo coverage includes the completed ride's `payment_summary`, participant-only payment and trip-summary reads, the assigned driver's idempotent cash report, and driver-only earnings totals. The earnings endpoint defaults to the latest 30 days in Asia/Tashkent, with up to 93 days allowed. It reports gross, commission, net, pending, reported and disputed cash in minor units. Outstanding balances, settlement, and finance resolution below are planned. The trip summary uses `receipt_type: "trip_summary"`.

| Method / path | Input → output | Authorization / checks |
|---|---|---|
| GET `/payments/{id}/` | → amount,method,status,event summary | Ride participant or scoped finance |
| POST `/payments/{id}/cash-report/` | collected boolean,reason if false → PaymentView | Assigned driver, completed ride; true pending→collected_reported, false pending→disputed; duplicates safe; changed claim uses support |
| POST `/payments/{id}/disputes/` | reason,details → support ticket,PaymentView(disputed) | Ride passenger/driver; immutable event, no client adjustment of amount |
| GET/POST `/support/tickets/` | ride_id?,category,body≤4000 → owned list/ticket | Self; optional ride must be owned; account recovery uses separate verified operations intake |
| GET `/support/tickets/{id}/` | → ticket and public messages | Creator or scoped support; internal notes filtered |
| POST `/support/tickets/{id}/messages/` | body≤4000 → message | Creator/scoped staff; no HTML execution |
| POST `/evidence-assets/` | multipart file,purpose,target_id? → 202 asset_id,scan_status | Authenticated owner/scoped staff; JPEG/PNG≤10 MiB, same private scan pipeline as documents |
| GET `/evidence-assets/{id}/` | → scan/attachment status | Owner or authorized target reviewer |
| POST `/evidence-assets/{id}/download/` | reason → expiring signed URL | Owner/scoped target reviewer; safe scanned file only; audit/no-store |
| POST `/realtime/tickets/` | resource_type(ride/driver_location/driver_events/operations),resource_id? → ticket,expires_at,url | Authenticated; object permission now and at socket connect; 30-second one-use ticket; no idempotency replay |

## Staff dashboard and Django Admin

All operational routes start `/ops/`. Scope is Django permissions plus assigned service areas, including each target object. Staff authentication requires password + MFA and a server-side session; mobile OTP alone never grants staff session. Fresh step-up ≤10 minutes is required for sensitive writes. Staff input never accepts `is_superuser` or unrestricted groups.

| Method / path | Contract | Required permission / persistence |
|---|---|---|
| GET `/ops/auth/csrf/` | set CSRF cookie → token | Public login bootstrap, no account detail |
| POST `/ops/auth/login/` | username,password → 202 login_challenge | Rate-limited password check; no full session yet |
| POST `/ops/auth/mfa/` | login_challenge,code → staff session summary | MFA consumes short-lived challenge; rotates session ID |
| POST `/ops/auth/step-up/` | password,mfa_code → verified_until | Active staff session, reauth and audit |
| POST `/ops/auth/logout/` | → 204 | Session/CSRF; revoke StaffSessionSecurity |
| GET `/ops/me/` | → permissions,area scopes,step_up_until | Staff |
| GET `/ops/overview/` | area,from,to → defined aggregate metrics | analytics.view; cash collection and commission separated |
| GET `/ops/users/`, GET `/ops/users/{id}/` | filtered users → masked profile | users.view; scope; no full documents |
| POST `/ops/users/{id}/suspension/` | suspended,reason,version → user | users.suspend, step-up; revoke sessions, stop new work, alert on active ride |
| GET `/ops/drivers/`, GET `/ops/drivers/{id}/` | list/detail → verification bundle | drivers.review; scoped |
| POST `/ops/drivers/{id}/review/` | decision(approve/reject/suspend),reason,version → profile | drivers.review, step-up; complete evidence check |
| GET `/ops/vehicles/`, GET `/ops/vehicles/{id}/` | → scoped vehicle records | vehicles.review |
| POST `/ops/vehicles/{id}/review/` | decision,reason,version → vehicle | vehicles.review, step-up; approved category/evidence |
| GET `/ops/documents/` | status/expiry filters → review queue | documents.review |
| POST `/ops/documents/{id}/review/` | decision,reason,version → document | documents.review, step-up; scanned safe file; audit |
| GET `/ops/rides/`, GET `/ops/rides/{id}/` | → scoped ride list/detail | rides.monitor; precise location only for active rides/incident access |
| POST `/ops/rides/{id}/incident-action/` | action(cancel/complete/arrived_override/start_override),reason,ticket_id,expected_version → RideView | rides.override_safety, step-up; documented passenger verification for PIN override; legal state guards remain |
| GET/POST `/ops/pricing-rules/` | rule fields → list/draft | pricing.view/manage respectively; no change to historical version |
| POST `/ops/pricing-rules/{id}/publish/` | version,reason → published rule | pricing.publish, step-up; overlap/amount checks |
| GET/POST `/ops/commission-rules/` | rule fields → list/draft | commissions.view/manage |
| POST `/ops/commission-rules/{id}/publish/` | version,reason → rule | commissions.publish, step-up |
| GET/POST `/ops/service-areas/` | boundary/hours/version metadata → list/draft | areas.view/manage |
| POST `/ops/service-areas/{id}/publish/` | version,enabled,reason → area version | areas.publish, step-up; valid geometry/no overlaps; retains historical version |
| GET/POST `/ops/ride-categories/` | category metadata → list/category | categories.view/manage; no deletion of referenced category |
| GET `/ops/support/tickets/`, GET `/ops/support/tickets/{id}/` | → scoped queue/detail | support.manage |
| PATCH `/ops/support/tickets/{id}/` | assigned_staff,status,resolution,version → ticket | support.manage; closure reason required |
| POST `/ops/support/tickets/{id}/messages/` | body,visibility → message | support.manage; internal notes excluded from customer routes |
| GET `/ops/payments/`, GET `/ops/payments/{id}/` | → payment/events | finance.view; scoped |
| GET `/ops/settlements/` | → submitted/approved settlements | finance.view |
| POST `/ops/settlements/{id}/review/` | decision,reason,version → settlement | finance.approve, step-up; independent reviewer; journal once |
| GET/POST `/ops/financial-adjustments/` | payment/ride,kind,amount?,resolution?,reason,evidence,ticket_id → list/proposal | finance.view/propose; cash-status resolution uses no amount; cannot self-approve |
| POST `/ops/financial-adjustments/{id}/review/` | decision,reason,version → result | finance.approve, step-up; different actor; PaymentEvent/refund/journal as applicable |
| GET `/ops/reports/` | type,area,from,to → paginated JSON aggregates | analytics.view or finance.view by type; range ≤93 days; no raw PII export |
| GET `/ops/audit/` | filters/cursor → redacted audit events | audit.view, logged access |
| GET `/ops/privacy-requests/` | → verified requests queue | privacy.manage |
| POST `/ops/privacy-requests/{id}/resolve/` | action,reason,evidence,version → request | privacy.manage, step-up; apply holds/retention; export via expiring private delivery |

Report types: ride funnel, cancellations, driver utilization, commission accrual/settlement, cash disputes, reconciliation. Overview formulas use scoped distinct records and clear reporting timezone. Small bounded reports run synchronously; larger asynchronous exports are deferred. Staff permission assignment and MFA recovery are controlled privileged management commands/authorized superuser workflow with audit and independent review, not dashboard self-service.

Evidence inputs above are arrays of safe `EvidenceAsset` IDs or bounded external receipt/reference text, not arbitrary URLs or filesystem paths. Ticket messages optionally attach authorized safe asset IDs. Financial proposal kinds are `commission_reversal`, `commission_credit_return`, `cash_resolution` and `cash_refund`. Cash resolution supplies the proposed collected_reported/uncollected state and evidence without money. Commission reversal is a full reversal in MVP; amount must equal the original commission. Commission-credit return requires driver_id, amount, external transfer reference and verified return evidence; independent approval locks the account, caps the amount to current credit and posts the clearing journal once. Statements/earnings split outstanding debt and commission credit instead of labeling a negative value as cash earnings. Settlement approval cannot exceed current positive outstanding debt.

Cash-refund approval creates a Refund(approved); it does not prove money was returned. POST `/ops/refunds/{id}/report/` (finance.propose, payer/evidence) records reported return, and POST `/ops/refunds/{id}/verify/` (different finance.approve actor, step-up, evidence, version) marks verified. GET `/ops/refunds/` and `/ops/refunds/{id}/` require finance.view; participants see safe refund status within PaymentView. A verified cash refund records who returned cash and creates no false platform cash movement. Proposed/approved/refunded totals are validated under the payment lock; rejected requests release reservations.

Operational aggregate definitions: total users = distinct active or historical participants in scoped rides plus scoped driver applicants, not a global unscoped user count; active drivers = eligible online/busy drivers with fresh location; active rides = nonterminal rides; gross ride value = completed FareBreakdown totals; commission accrual = posted commission minus reversals; collected commission = approved settlements minus corrections. Date attribution is completion time for fares/earnings, posting time for journals and receipt time for settlements. Refunds and disputes are separate rows, never silently subtracted from an unrelated metric.

## Assumptions, dependencies, unresolved decisions

D10 decides direct-contact consent vs a masking provider. Proposed direct dial reveals phone numbers only during active assigned rides with explicit disclosure; no recording/chat. D12 finalizes financial adjustment evidence and enum types. D13 fixes generated client tooling. Tests must verify every route's unauthenticated, wrong-role, wrong-owner, wrong-area, revoked-session and allowed paths. No undocumented write path may bypass the state machine or audit services. Future provider webhook routes are intentionally absent until verified provider contracts are designed.
