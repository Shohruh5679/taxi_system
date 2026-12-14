# Business Requirements

Status: proposed; 2026-11-21. Scope and feature IDs are defined in [PRD.md](PRD.md).

## Operating rules

| ID | Rule | Enforcement / evidence |
|---|---|---|
| B01 | Only active, verified drivers and approved vehicles may receive/accept offers | Django eligibility service; expiry rechecked at acceptance and going online |
| B02 | Both endpoints must be within one enabled area and legal pickup zones | PostGIS boundary checks; area/rule snapshot on quote and ride |
| B03 | Display and honor accepted fixed fare | Immutable quote snapshot; no client fare or post-booking multiplier |
| B04 | One active ride per participant across both modes | User locks, partial uniqueness and cross-role validation |
| B05 | Driver collects cash directly from passenger | Payment report separate from ride completion; support handles disputes |
| B06 | Commission is a driver obligation, not passenger stored value | Immutable commission snapshot; journal and approved settlement evidence |
| B07 | Cancellation is free in the pilot | No cancellation fee journal; reason and actor recorded; abuse reviewed manually |
| B08 | No unilateral destination or price changes | New trip after cancellation before start; incident/support process during active trip |
| B09 | Every privileged write has scope, reason and audit record | Explicit DRF permission and service-level checks; Django Admin uses same services |
| B10 | Service offered only during published coverage | Server booking gate; active rides remain supported after booking closes |
| B11 | A tracking outage cannot silently complete or cancel a ride | Stale UI, reconnect, operational alert; authoritative snapshot on recovery |
| B12 | Emergencies receive a defined response | Accessible safety/support entry, trained operator, verified local contact information; no unstaffed SOS promise |

Proposed pilot passenger policy: adults only, no unaccompanied-minor service. Founder age and passenger eligibility are separate issues. Counsel must approve the age policy, accessibility commitments, terms, insurance and evidence required from drivers before launch.

## Founder under 18 and accountable operation

Uzbekistan's Civil Code establishes full civil capacity generally at 18; ages 14–18 generally need written representative consent for transactions outside specified exceptions, with other capacity provisions requiring individual review. This is not a finding about this founder's legal status. A local lawyer must establish the lawful arrangement before commitments. [Civil Code, Articles 22, 27–28](https://lex.uz/docs/111181).

Until that review, treat company formation, driver and customer contracts, business bank accounts, acquiring/payment agreements, paid SMS/maps/cloud subscriptions, app-store enrollment, insurance, employment/contractor agreements, tax reporting and IP assignment as activities requiring an appropriately authorized adult signatory or business partner. Confirm each provider's separate age and account-owner rules. Do not use another person's identity informally. Record entity ownership, signing authority, founder IP rights, access control, succession and funds handling in signed agreements.

## Legal verification register — commercial launch blockers

| Area | Question for local professional / authority | Required evidence |
|---|---|---|
| Company and aggregator status | Which entity, registrations, reporting and aggregator obligations apply? | Written counsel opinion and completed registrations |
| Driver and vehicle permissions | License card, territory, self-employment/tax status, inspections, insurance, vehicle signs and documents? | Verified checklist; originals/registry checks where lawful; renewal process |
| Fare and transport rules | Is the proposed fixed quote compatible with applicable fare/taximeter rules? Accessibility, tolls, airport access? | Approved passenger/driver terms and compliant pricing flow |
| Tax and cash receipts | Who issues fiscal receipts, reports fares, collects/remits taxes and commissions? | Accountant-approved flow, required fiscal integration and report formats |
| Labor / independent contractor | Is classification accurate in practice? | Contract and operations review |
| Privacy | Data categories, localization, database registration, processor contracts, international transfers? | Data map and signed approval for each vendor/storage location |
| Consumer protection | Refunds, complaint deadlines, language, cancellation, safety and liability? | Approved policies and support runbook |
| Payments | Merchant onboarding, refunds, callbacks, reconciliation and settlement obligations? | Provider agreement and sandbox certification before future electronic release |

Resolution No. 200 of 2 April 2025 contains taxi and aggregator provisions. Its existence makes a generic “software marketplace” assumption insufficient; counsel must review the current consolidated text and related rules. No license fee, tax percentage or permission is assumed here. [Official resolution](https://lex.uz/docs/7459068), [government licensing guidance](https://gov.uz/ru/advice/NaN/document/2555).

## Operations and acquisition

Recruit an initial proposed cohort of 15–30 drivers through verified local referrals and in-person onboarding. Test willingness to use a smartphone, explain fixed fares and commission collection, and train on PIN pickup and incident handling. Never reward unsafe speed or acceptance while moving. Run supervised practice trips before public admission.

Interview local residents and hotels; validate pickup landmarks, cash/change friction, language, network coverage and staffed hours. Start with a limited neighborhood/area campaign only when driver coverage is reliable. Obtain permission for hotel partnerships. Retain users through dependable pickup, clear prices and fast issue resolution before paid discounts. Do not fabricate competitor prices, adoption rates or market share.

Daily operator duties: document-expiry queue, active-ride exceptions, cash disputes, commission reconciliation, incident queue and service-hours changes. Weekly: complaints, driver interviews, unit economics, access review and restoration evidence. Operator and finance permissions may belong to the same small team but high-risk financial corrections require another authorized reviewer.

## Assumptions, dependencies, unresolved decisions

D01/D02/D03 are legal and operating gates; D04/D05 determine unit economics; D09 determines service boundaries and hours; D10 defines contact/privacy consent. Fixed upfront fares remain a recommendation pending transport-rule review. A required fiscal receipt integration may expand MVP scope; an in-app receipt must not be labeled a fiscal receipt without approval. Dependencies include [BUSINESS_MODEL.md](BUSINESS_MODEL.md), [SECURITY_PLAN.md](SECURITY_PLAN.md) and field work in [MARKET_RESEARCH.md](MARKET_RESEARCH.md).
