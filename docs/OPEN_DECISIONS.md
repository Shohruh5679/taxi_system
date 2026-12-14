# Open Decisions and Planning Review

Status: awaiting founder review, 2026-11-21. “Proposed” is not approved, purchased, implemented or legally cleared.

## Decisions requiring review

| ID / priority | Question / proposed default | Owner and evidence | Gate / impact |
|---|---|---|---|
| D01 P0 | Who is the authorized operating entity and adult representative for the under-18 founder? | Founder + guardian/authorized partner + local lawyer; documented capacity, ownership, IP and signing authority | Before contracts, paid accounts or commercial operation |
| D02 P0 | Which aggregator/driver/vehicle/tax/receipt/insurance and fare rules apply? | Local transport lawyer/accountant; current official rules and written checklist | Before real passenger pilot; may require fiscal integration or different fare model |
| D03 P0 | Which data categories/locations/transfers/retention are lawful? | Local privacy counsel + operator; current 2026 law and vendor contracts | Before real personal data; affects DB/docs/backups/FCM/maps/SMS |
| D04 P0 | Actual tariff, commission, route caps and driver economics? Proposed fixed quote, no surge/fees | Founder + drivers + accountant; interviews and cost model | Before tariff publication; unapproved numerical examples stay fixtures |
| D05 P0 | Monthly/one-time budget and spending authority? | Founder/adult signatory; SMS/maps/hosting/support/legal/store quotes and contingency | Before provisioning or acquisition campaign |
| D06 P1 | Which managed map/search/routing provider passes Khiva/Urgench tests and storage terms? | Developer + local testers; benchmark and rights checklist | Before provider-specific mobile/backend integration |
| D07 P1 | Hosting/storage/backup provider and restore coverage? Proposed Compose host + independent backup | Developer + operator; approved geography, quote, restore drill | Before staging with real data and release |
| D08 P1 | OTP provider, sender registration, delivery quality and abuse limits? | Adult account owner + developer; sandbox/local carrier tests | Before production login |
| D09 P0 | Exact Khiva polygon, lawful pickup zones, operating hours, staffed support and emergency procedure? | Operator + local drivers/professionals; field study and roster | Before booking enabled; no airport/cross-city assumption |
| D10 P1 | Direct phone disclosure with consent or masking service? Proposed disclosed direct dial during active ride | Operator + privacy counsel + user interviews | Before contact endpoint; no recording; revisit if participants reject disclosure |
| D11 P1 | Approve one app with two modes and Android-first pilot? macOS/iOS device access? | Founder + developer; permission/store feasibility and hardware access | Before package IDs/design finalization; separate iOS release gate |
| D12 P0 | Commission settlement frequency/debt limit, independent finance reviewer, dispute/refund evidence? | Operator + accountant; sample reconciled statements and signed authority | Before money workflows/pilot |
| D13 P1 | Exact package/container/device minimum versions and generated-client tooling? | Developer; compatibility spike and official support/security review | Foundation implementation; pin only verified versions |
| D14 P0 | Who reviews security, receives alerts and covers incidents/recovery? | Operator + independent reviewer; roster, threat review, drills | Before commercial pilot |
| D15 P2 | Brand assets/name, approved Uzbek/Russian copy and accessible prototypes? | Founder + native-language reviewers/users | Before store publication; architecture remains brand-independent |
| D16 P1 | Weekly engineering hours, experience, school constraints and rollout expectations? | Founder; actual available hours and first-slice velocity | Before calendar commitment; no date promised |

## Proposed architecture awaiting G0 review

1. Django/DRF modular monolith; PostgreSQL/PostGIS; Channels/Redis; Celery/Beat; Daphne; Next.js staff dashboard and service-backed Django Admin.
2. One Flutter app, isolated passenger/driver features, shared auth/design and server-owned capabilities; Android controlled pilot before separately validated iOS.
3. Cash only, fixed upfront quote for immutable endpoints, one category/area initially, no surge/cancellation fees/promotions.
4. Sequential bounded offers; PostgreSQL locking/uniqueness; explicit state machine; no automatic reassignment after accepted-driver cancellation.
5. Audited completion and commission journals, separate driver cash reports, independent financial correction approval; no stored-value wallet.
6. One realistically operated Compose deployment plus independent encrypted backups, alerting and restore exercises.

Alternative decisions are valid if reviewed: two apps for permissions/releases; metered fares if legal/economic review demands them; batch offers if measured matching delay justifies extra concurrency. Each changes canonical docs and tests before implementation. FastAPI is excluded by the user's explicit requirement, not an open alternative.

## Risks and responses

| Risk | Consequence | Response / owner |
|---|---|---|
| Founder cannot sign necessary contracts | Platform cannot operate lawfully | D01 legal structure before commitments |
| No sustainable driver/passenger density | Long waits and low retention | Limited area/hours, research, supply-first acquisition; operator |
| Route errors in local streets | Wrong pickup or unsafe route | Field benchmark and curated lawful pickup points; maps lead |
| Student workload and support gaps | Unsafe unattended service / slipping delivery | Honest hours, staged milestones and adult operational coverage |
| Cash commission noncollection | Revenue differs from accrued commission | Separate statements, remittance evidence, capped debt and reconciliation |
| Sensitive evidence/location leak | User harm and legal exposure | Private storage, minimal retention, scoped reads and independent review |
| Realtime/distributed races | Double assignment or incorrect money | DB constraints/locks, idempotent services, outbox and real concurrency tests |
| Single host/provider failure | Booking outage or data loss | Graceful intake shutdown, independent backups, restore drills and costed upgrades |
| Scope expansion before pilot proof | Unfinishable solo project | Keep deferred features explicit; require reviewed acceptance criteria |

## Planning audit and limits

Repository inspection: initially empty, not a Git repository; no files were overwritten. Deliverable is the 20 requested Markdown documents under `docs/`. Canonical ownership and F01–F12 traceability connect product, screens, APIs, authorization, database and tests. Ride states/edges, fare units, cash status and commission meaning have dedicated canonical definitions.

Documentation verification on 2026-11-21 checked all 20 required files, 29 local document links, balanced code fences, parseable JSON examples, all 11 ride-state names and 20 allowed edges with no outgoing terminal edges, 23 passenger and 16 driver screen entries, and F01–F12 test traceability. All 18 roadmap effort rows total 107–172 developer-days. Manual review reconciled money units, fixed fares, cash status, scoped permissions, privacy redactions, transient credential handling and finance evidence flows. These are document checks, not executable proof of business behavior or an application test result.

Outstanding external evidence: interviews, legal opinions, map/device benchmarks, vendor quotes/contracts, production budget, security review and recovery measurements. No backend, app, dashboard, credentials or deployment has been created.

Next action for review: approve or revise G0 proposals and assign owners for D01–D16. The user explicitly requested approval before implementation; work stops at this planning package until that review. Legal/business gates do not prevent authorized synthetic development after G0, but they do prevent use of real data/commercial operation where applicable.
