# User Flows

Status: proposed, 2026-11-21. HTTP paths refer to [API_SPECIFICATION.md](API_SPECIFICATION.md); lifecycle edges are canonical in DISPATCH_ALGORITHM.

## Passenger journey

```mermaid
flowchart TD
  A[Phone / OTP] --> B[Profile and policy acceptance]
  B --> C[Map or manual pickup pin]
  C --> D[Destination and category]
  D --> E[Server quote with fixed fare]
  E --> F[Confirm cash booking]
  F --> G[Searching / offered]
  G --> H[Assigned driver]
  H --> I[Arriving / arrived]
  I --> J[Show pickup PIN to correct driver]
  J --> K[In progress]
  K --> L[Completed / pay cash]
  L --> M[Cash status / receipt / rating]
  G --> N[No driver or outage expiry]
  N --> E
  H --> O[Pre-trip cancellation]
  K --> P[Incident support]
```

OTP verifies control of the phone, not legal identity. Profile consent is recorded before booking. Location permission is optional for passengers: manual map pin and address search remain usable. Server checks both endpoints, hours and route. Category and fare are reselected after endpoint changes; cached quotes are not edited. Confirmation sends the owned quote ID with a persistent idempotency key. Lost responses trigger active-ride lookup and retry with the same key.

Searching/offered are one passenger waiting screen with honest elapsed time and cancellation. Show no driver/expired as distinct explanations and require explicit retry. After assignment show approved vehicle/driver details and pickup PIN; passenger checks vehicle before boarding. Arrived does not start a ride. Driver enters the passenger's PIN; server starts only from driver_arrived. No payment card collection is required.

Cancellation before in_progress is free with reason. If a 409 signals that the ride started concurrently, refresh and direct to support instead of assuming cancellation. After completion, passenger pays driver cash; receipt distinguishes pending, driver-reported and disputed collection. Passenger can dispute via payment endpoint/support and rate once. No driver phone remains accessible through the app after terminal state, though already revealed contact cannot be recalled.

## Driver journey

Phone login → application draft → owned vehicle → document uploads/quarantine/review → submit → approved or explicit rejection reasons → resubmit. Backend approval creates capabilities; changing mode or cached verification never grants them.

Driver opens online mode, selects approved vehicle/area, sees tracking disclosure and grants necessary OS permissions. Availability request includes a fresh location sample and binds an epoch to one device/session. Server refuses expired evidence, outstanding debt restriction, bad location or active passenger ride. Online driver sees only their unexpired offers with coarse pickup/destination, fare and countdown. Accept uses offer ID and ride version; success switches to authoritative assigned ride; timeout/conflict refreshes offers.

Assigned → “Navigate to pickup” opens a permitted external navigation app and sends arriving command → near pickup sends arrived → enter passenger PIN → in_progress → destination completion → report cash collected or problem → earnings statement. External navigation is advisory and never changes backend state by itself. Completion uses a fresh location guard; inaccurate GPS requires support-reviewed exception, not an editable endpoint or inflated fare. Driver can request offline-after-trip while busy.

Expired documents during a trip create an operational alert and block subsequent offers; staff handles safety without suddenly removing the passenger's active view. Disconnected driver retains cached trip and clear unconfirmed status. Acceptance/start/completion cannot succeed offline. On recovery, refresh before reattempting idempotent commands; operator handles actual trip completion if the original device is unavailable.

## Staff journeys

| Workflow | Steps / backend / records |
|---|---|
| Driver review | MFA login → scoped pending queue → quarantined files unavailable until safe → document decisions → vehicle decision → driver decision; review APIs and AuditLog |
| Live operations | Filter area → active rides → stale/safety alert → owned case → contact through approved procedure → incident action with reason/step-up; RideStatusHistory and AuditLog |
| Price change | Draft rule → validate arithmetic/overlap → preview fixture → step-up publish future version; new quotes only; PricingRule + audit |
| Area expansion | Field research/legal approval → draft valid boundary/hours → review pickup points/provider → publish area version; historical rides retain old version |
| Cash dispute | Ticket → examine payment events and parties' statements → financial proposal → independent review → payment resolution/refund evidence/journal reversal if appropriate |
| Commission collection | Driver submits remittance evidence → finance verifies actual receipt → independent approval → balanced journal → statement/reconciliation report |
| Suspension | Identify account → reason/step-up → revoke sessions and stop new work → active-ride incident alert; do not silently cancel a moving trip |
| Privacy request | Authenticate request → verify identity with minimal data → classify holds → export/correct/pseudonymize → audit result and expiry of private export |

No operator can arbitrarily assign an unwilling driver or skip lifecycle states through Django Admin. Manual dispatch is deferred; central dispatch in MVP means server offer matching supervised by operations. A taxi safety incident must have a human contact path during published operating hours. Verified emergency contacts are configured after local review; the app does not claim automatic police/ambulance dispatch.

## Cross-cutting recovery

App launch/foreground always fetches `/me/` and `/rides/active/` before offering new booking or online actions. Session expiry first attempts one serialized refresh; revoked/failed refresh returns to login with a path to restore active ride. Driver login on another device needs explicit tracking takeover. Disabled area or hours rejects new bookings but does not hide active rides. Map failure preserves textual pickup/destination; no false fare is created. Push-disabled devices still use sockets/polling.

## Assumptions, dependencies, unresolved decisions

Fixed endpoints/free cancellation/one app follow D04/D11 proposals. D10 settles direct phone disclosure; D09 sets staffed hours and support response targets. Every journey is mapped to API/record/tests in TESTING_STRATEGY; every listed screen is specified in UI_UX_GUIDELINES. Research with actual drivers/passengers must validate these flows before visual design is treated as final.
