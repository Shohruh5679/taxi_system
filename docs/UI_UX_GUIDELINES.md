# UI/UX Screen Specification

Status: low-fidelity screen requirements, 2026-11-21. Components/tokens are defined in DESIGN_SYSTEM; journey logic in USER_FLOWS.

## Shared screen contract

All screens retain accessible title/back navigation, Uzbek/Russian content, 48-pixel controls, safe areas and 200% text support. `L` means loading, `E` empty/first-use, `X` error. Data-loading screens use skeletons plus a timeout/retry message; submitted commands keep the same idempotency key on retry. Empty is not an error. On 401 perform one serialized refresh then login; 403 hides forbidden actions; 409 refreshes authoritative state and asks the user to reconsider changed action. Unconfirmed writes never appear successful. Back navigation cannot cancel a ride or upload without explicit action.

All API paths below are relative to `/api/v1`. A screen with no remote dependency explicitly says local. `/config/` supplies support links, policies and app version requirements. Sensitive staff actions require fresh step-up; sensitive values are never cached in browser localStorage or analytics.

## Passenger screens

| # / screen and purpose | Components / actions / API | L / E / X | Validation / navigation |
|---|---|---|---|
| P01 Splash: restore context | Brand, progress; GET config, me, rides/active | L bounded startup; E signed-out; X retry/offline cached view | Route active ride first; never permanently block on animation |
| P02 Onboarding: explain service | 3 concise cards, locale, policies; config | L config; E first visit; X bundled copy/retry | Skip to phone; no automatic location prompt |
| P03 Phone login | +998 field, consent link, send; auth/otp/request | L send disabled; E blank; X generic throttle/provider error | E.164/length; next OTP, edit number returns here |
| P04 OTP | Code boxes/paste, timer, resend; auth/otp/verify | L verify; E waiting; X wrong/expired/limit | Six digits, server retry time; success profile/restore; no code logs |
| P05 Profile setup | Name/locale/policy acceptance; PATCH me, POST me/consents | L save; E first profile; X field errors | Name 1..80, required policy version; next home |
| P06 Home map | Pickup/destination fields, coarse availability, profile; service-areas, availability/nearby | L tiles/data separately; E no available supply; X manual pin/provider banner | GPS optional; active ride resumes; tap pickup/destination |
| P07 Pickup selection | Crosshair, search, landmarks, confirm; locations/search, reverse | L search; E no results/manual pin; X retry | Valid point, lawful area; back home with selected pin |
| P08 Destination selection | Search, results, pin; locations/search, reverse | L query; E no results; X manual pin/retry | Both endpoints same enabled area; next category |
| P09 Category | Capacity/category cards; ride-categories | L cards; E none available; X retry | Enabled category only; selected endpoints preserved; next quote |
| P10 Fare estimate | Route/time, fixed fare, cash, expiry; POST fare-quotes | L calculation; E missing route inputs; X no-route/unsupported/provider failure | Never client fare; expiry refresh; next confirm |
| P11 Booking confirmation | Endpoints, fare, cash and policy, confirm; POST rides | L single submission; E missing/expired quote; X active-ride/conflict | Valid own quote; success search; lost response lookup active |
| P12 Driver search | Honest wait, cancel, support; ride socket/GET ride, cancel | L searching/offered; E no_driver_found; X expired/outage with explicit retry | No fictitious drivers; cancel reason; retry creates new quote |
| P13 Driver assigned | Driver/plate/color, PIN, arrival estimate; ride detail/contact | L detail; E assignment revoked/terminal; X reconnect | Match vehicle; only own PIN; next live tracking automatically |
| P14 Live driver tracking | Map/text, last update, cancel/contact; ride socket and GET | L initial fix; E no fresh fix; X stale warning | Do not fabricate motion; state governs actions; next in-progress |
| P15 Ride in progress | Destination, locked fare, support/contact | L reconnect; E location unavailable; X safety/connection banner | No ordinary cancel; incident support; completed event→P16 |
| P16 Completed | Fare, cash instruction, collection state, receipt/rate; receipt/payment | L final details; E pending cash; X dispute route | Do not claim verified payment; next rate/history/home |
| P17 Rating | 1–5 stars, optional comment; POST ratings | L submit; E no rating; X already rated/moderation | Completed owned ride, comment≤1000; skip returns home |
| P18 Ride history | Paginated list/status/fare; GET rides | L next page; E no trips; X retry page | Cursor stable; select details; no raw location trail |
| P19 Ride details | Timeline/receipt/support; ride and receipt | L detail; E no receipt for noncompleted; X hidden/missing | Ownership; cash-status qualifier; back history |
| P20 Profile | Name/locale, sessions, role entry; me, sessions | L fetch/save; E driver application absent; X validation | No editable roles/phone; switch mode only without conflict |
| P21 Settings | Notifications, language, privacy request/logout; preferences/privacy/sessions | L save; E default preferences; X retry | OS permission separate from app choice; logout revokes session |
| P22 Support | Categories, ride selector, thread; support/tickets/messages | L submit/list; E no tickets; X retry/contact fallback | Owned ride, body≤4000; emergency guidance distinct from support |
| P23 Notifications | List, read state, safe deep links; notifications/read | L page; E none; X retry | Deep link rechecks permissions and current state; no stale offer action |

## Driver screens

| # / screen and purpose | Components / actions / API | L / E / X | Validation / navigation |
|---|---|---|---|
| D01 Driver login | Shared phone/OTP plus driver mode context | Same P03/P04; E no driver profile | Login never grants driving; go registration/status/active ride |
| D02 Registration | Profile/declaration, required checklist; application/profile | L save; E draft; X validation | No active passenger conflict; proceed vehicle/documents |
| D03 Document upload | Camera/file, expiry, document tiles; documents/status | L uploading/scanning; E missing required; X rejected/quarantined with safe reason | JPEG/PNG≤10 MiB, readable valid evidence; retry creates linked replacement |
| D04 Verification status | Checklist, reviewer reasons, submit; profile/submit | L pending; E incomplete; X rejected/expired | Submit only complete scanned set; approved→home |
| D05 Driver home | Availability, area/vehicle, today earnings, map; availability/earnings | L context; E no rides; X offline/debt/evidence notice | Show actionable eligibility reasons; active ride restored |
| D06 Online/offline | Tracking disclosure, permission guidance, toggle; PUT availability | L server confirmation; E first location; X GPS/permissions/restriction | Online sample fresh; busy offers offline-after-ride; no offline tracking |
| D07 Incoming offer | Fare, approximate pickup/destination, countdown, accept/reject; offers | L accept pending; E offer expired; X already taken/version conflict | Server deadline, one submit; acceptance→pickup, rejection→home |
| D08 Pickup navigation | Assigned exact pickup/plate context, navigate/arrived/contact; arriving,arrived | L route; E GPS stale; X distance guard | External map doesn't auto-progress; allowed_actions controls buttons |
| D09 Pickup confirmation | Correct passenger instruction, PIN keypad; start | L verify; E awaiting passenger; X wrong PIN/lockout | Five attempts then support; no driver PIN reveal; success→trip |
| D10 Trip in progress | Destination, fixed fare, safety, complete; ride/location/complete | L reconnect; E location missing; X offline/proximity | Cannot mark complete locally; support for exception |
| D11 Completion | Final fare, cash collected/problem, receipt; payment cash-report/disputes | L save; E pending cash; X conflict/disputed | No edited amount; retry safe; next earnings or available state |
| D12 Earnings | Gross/net/commission/collected/disputed/owed, settlement submission; earnings/statement/settlements | L range; E no entries; X retry | ≤93-day range, labeled sums; no “withdraw” button |
| D13 History | Driver rides, details; rides?role=driver | L page; E no rides; X retry | Assigned rides only; details→support/receipt |
| D14 Profile | Approved identity, ratings, sessions; profile/ratings/me | L detail; E awaiting verification; X suspension | Sensitive changes trigger review; mode switch has active-ride guard |
| D15 Vehicle management | Vehicle cards/forms/documents; vehicles | L save; E add vehicle; X duplicate plate/review errors | Cannot replace active-trip vehicle; material changes invalidate approval |
| D16 Support | Shared ticket flow plus document/earnings categories | L thread; E no tickets; X configured contact fallback | Own ride only; internal staff notes never visible |

## Staff dashboard screens

| Screen / purpose | Components / API | L / E / X | Validation / navigation |
|---|---|---|---|
| Staff login | Password, MFA, recovery instructions; ops/auth | L challenge; E signed out; X generic auth/lockout | No customer OTP as staff access; next scoped overview |
| Overview | Area/date, counts, accrual/collection cards; ops/overview | L skeleton; E no data; X partial data labeled | Timezone and denominator visible; drill into filtered lists |
| Live rides | Map/table, freshness, incident drawer; ops/rides + operations socket | L snapshot; E no active rides; X stale/poll | Scope enforced server-side; no arbitrary state dropdown |
| Drivers | Queue/profile/checklist, decision; ops/drivers/review | L evidence; E queue clear; X missing/expired | Step-up and reason; links documents/vehicle/audit |
| Passengers | Search/masked detail/suspend; ops/users | L query; E no match; X forbidden | No bulk phone export; suspension with active-ride warning |
| Vehicles | Owned vehicle/evidence/review; ops/vehicles | L preview; E none pending; X invalid docs | Plate/category validated; approval reason |
| Documents | Private preview, scan/review/expiry; ops/documents and download | L secure fetch; E no pending; X quarantine/URL expiry | Never render unsafe uploads inline; every access audited |
| Pricing | Versioned formula form/preview/publish; ops/pricing-rules | L draft; E no approved tariff; X overlap/validation | Cannot edit referenced version; step-up publish |
| Service areas/categories | Boundary/hours/category config; ops/service-areas,ride-categories | L geometry; E unconfigured; X invalid/overlap | Explicit map boundary preview and review; no implied airport access |
| Commissions | Rate/version/effective dates; ops/commission-rules | L rules; E unconfigured; X overlap | bps 0..10000; step-up; historical snapshots unchanged |
| Support | Priority queue, thread, internal note, resolution; ops/support | L thread; E clear; X save conflict | Visibility explicitly labeled; ticket context before incident action |
| Finance | Payments, disputes, settlements, adjustment proposals; ops/payments/settlements/financial-adjustments | L totals; E no entries; X mismatch | Independent approval, reason/evidence, no raw balance edit |
| Reports | Defined metrics/date range; ops/reports | L query; E no activity; X range error | ≤93 days; scope; no invented revenue number |
| Audit | Filter/read-only trail; ops/audit | L page; E no events; X access denied | No edit/delete controls; sensitive reads logged |
| Privacy queue | Request status/identity/holds; ops/privacy-requests | L review; E none; X incomplete verification | Step-up, lawful retention; private export expiry |

## Assumptions, dependencies, unresolved decisions

These tables specify behavior, not usability validation. D15 approves copy and prototypes; D10 decides communication provider; D11 validates packaging/permissions. TESTING_STRATEGY requires navigation, permission-denied, empty, slow, duplicate, large-text and offline scenarios across these screens. No UI may promise an API capability absent from API_SPECIFICATION; a new screen action requires a contract and persistence review.
