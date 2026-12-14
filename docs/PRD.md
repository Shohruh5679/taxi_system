# Khiva Taxi Platform — Product Requirements

Planning baseline drafted 2026-11-21. The founder approved starting the first booking flow. Its local implementation and verification are recorded in the [repository README](../README.md). The remaining release requirements below still describe planned work.

## Repository inspection and authority

The inspected workspace, `C:\Users\yovbo\Desktop\drivers`, was empty, including hidden files. It had no Git metadata, application code, dependencies, migrations, tests, or existing documentation. No applicable `AGENTS.md` was found in the workspace or ancestor directories. An IDE tab named `docs/API_SPECIFICATION.md` did not correspond to an existing file on disk at inspection time.

This package follows the newly attached **MASTER PROJECT PROMPT — KHIVA TAXI PLATFORM**, which explicitly requires Django. It supersedes the older IDE selection mentioning FastAPI. Creating these planning documents does not authorize implementation, deployment, or commercial operation.

## Product outcome

Help a passenger in a defined Khiva service area obtain a verified driver, understand the fare before booking, track pickup, complete a cash ride, and resolve problems. Give drivers predictable offers and earnings records. Give an accountable operator the tools to verify drivers, handle incidents, and reconcile commissions.

Primary users: local residents making everyday journeys; verified independent drivers; a small operations team. Visitors and hotel guests are secondary discovery segments. Uzbek and Russian are launch languages. English strings are structurally supported but require translation before release. Currency is UZS; persisted timestamps are UTC and operational reports use Asia/Tashkent.

## Proposed pilot boundary

One Flutter application with explicit passenger/driver mode; Android controlled pilot first, then iOS after device and background-location validation. One standard ride category; immediate point-to-point rides; cash; configurable, upfront fixed quotes; no surge. Both endpoints must lie within the same enabled service area. No cross-city service until a separately reviewed Urgench expansion. Brand text and assets are configuration, not identifiers in business logic.

Passenger mode never starts driver tracking. Driver capabilities require server-approved verification. A user cannot drive and request a passenger ride simultaneously. The pilot operates only in published staffed hours with a small admitted driver cohort. Capacity and hours below are proposals, not measured market facts.

## Scope and acceptance

| ID | Business purpose / requirement | Observable acceptance |
|---|---|---|
| F01 | Phone OTP and recoverable sessions | Single-use OTP, throttling, rotation, logout and device revocation work; no client-controlled roles |
| F02 | Verify drivers and vehicles | Missing, rejected, quarantined or expired required evidence prevents new offers; every review is audited |
| F03 | Find pickup and destination | Manual pin works without passenger GPS; server rejects unsupported routes/areas; honest map-provider failure |
| F04 | Transparent fare | Server quote identifies rule version, amount, route measurements and expiry; accepted booking freezes fare |
| F05 | Book and dispatch | One active ride per passenger, one assigned ride per driver, one winning acceptance; retries do not duplicate |
| F06 | Complete safe ride workflow | Strict state transitions, pickup PIN, live/stale indication, cancellation reasons, incident escalation |
| F07 | Cash and commission | Ride completion and cash collection are separate facts; balanced journal, earnings and cash disputes reconcile |
| F08 | History and receipts | Participants see only their authorized records; receipt distinguishes reported cash collection from pending/disputed |
| F09 | Rating and support | One passenger rating per completed ride, owned support tickets, accountable resolution and audit trail |
| F10 | Operations dashboard | Scoped staff manage verification, rides, users, pricing, areas, support and finance through Django APIs |
| F11 | Notifications | Durable events, deduplicated delivery attempts, reconnect refresh; push is never required for correctness |
| F12 | Privacy and preferences | Purpose-limited tracking, restricted documents, session/device controls, deletion request and retention workflow |

Deferred: Click/Payme, stored-value wallets, withdrawals, promotions, referrals with monetary rewards, scheduled trips, pooled rides, multi-stop, destination changes, negotiated pricing, embedded turn-by-turn navigation, automated fraud bans, automatic driver reassignment, corporate accounts. Database designs identify deferred extensions explicitly; they are not working features.

## Reliability and pilot measures

Planning test envelope: 100 online drivers, 200 simultaneous rides, 500 authenticated sockets, 20 ordinary REST requests/second, and about 20 driver location messages/second at a five-second interval. These are load-test inputs, not demonstrated capacity. Test a twofold burst. On the agreed staging host target ordinary API p95 under 500 ms excluding external providers, quote p95 under 3 seconds, committed status delivery p95 under 2 seconds on healthy connections. Use polling if realtime fails.

Pilot service target: 99.5% availability during published operating hours, measured separately from provider outages; record all customer-facing outages as well. Proposed recovery targets: database RPO 15 minutes and RTO 4 hours, contingent on a successful restore drill. A single server is a known availability limitation.

Measure requested-to-assigned ratio, pickup wait p50/p90, offer acceptance, completion ratio, actor/reason cancellation, fare dispute rate, repeat use at 7/30 days, driver net income per online hour, collected commission and support response time. Never classify gross ride value as platform revenue. Initial business thresholds require field evidence (D04/D05); engineering safety invariants are mandatory regardless of volume.

## Documentation map and contract ownership

| Topic | Canonical document |
|---|---|
| Business rules and legal gates | [BUSINESS_REQUIREMENTS.md](BUSINESS_REQUIREMENTS.md) |
| Evidence and provider comparison | [MARKET_RESEARCH.md](MARKET_RESEARCH.md) |
| Unit economics and cash accounting | [BUSINESS_MODEL.md](BUSINESS_MODEL.md) |
| System / module boundaries | [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md), [DJANGO_BACKEND_ARCHITECTURE.md](DJANGO_BACKEND_ARCHITECTURE.md) |
| Entities / integrity | [DATABASE_DESIGN.md](DATABASE_DESIGN.md) |
| HTTP / realtime contracts | [API_SPECIFICATION.md](API_SPECIFICATION.md), [WEBSOCKET_SPECIFICATION.md](WEBSOCKET_SPECIFICATION.md) |
| State machine / dispatch | [DISPATCH_ALGORITHM.md](DISPATCH_ALGORITHM.md) |
| Fare formula | [PRICING_ENGINE.md](PRICING_ENGINE.md) |
| Journeys / screen inventory / visual tokens | [USER_FLOWS.md](USER_FLOWS.md), [UI_UX_GUIDELINES.md](UI_UX_GUIDELINES.md), [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md) |
| Authorization / retention | [SECURITY_PLAN.md](SECURITY_PLAN.md), [PRIVACY_POLICY_REQUIREMENTS.md](PRIVACY_POLICY_REQUIREMENTS.md) |
| Verification / operations | [TESTING_STRATEGY.md](TESTING_STRATEGY.md), [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) |
| Sequencing / review decisions | [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md), [OPEN_DECISIONS.md](OPEN_DECISIONS.md) |

Change a canonical rule first, then update dependents and the traceability table in TESTING_STRATEGY. All numeric settings are proposed unless marked statutory or sourced. Do not silently override this baseline during implementation.

Local setup follow-up: the user authorized Flutter/Dart installation and environment configuration. See [LOCAL_TOOLCHAIN.md](LOCAL_TOOLCHAIN.md) for installed versions, paths, SDK verification and machine-specific limitations. This environment work does not itself implement the product features above.

## Assumptions, dependencies, unresolved decisions

Assume one student developer and access to an adult operations/legal representative, not a fully staffed engineering team. The required professional roles are review perspectives. No interviews, field routing tests, vendor contracts or legal clearance have happened. Dependencies: registered operating structure, verified drivers, map/SMS services, hosting, operational coverage and development hardware. D01–D16 in OPEN_DECISIONS record owners and review gates. This package is a coherent specification for review, not evidence of launch readiness.
