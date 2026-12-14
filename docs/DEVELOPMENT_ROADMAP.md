# Development Roadmap and Launch Checklist

Status: proposed sequencing, 2026-11-21. Planning review is the next gate; implementation is not authorized yet.

## Estimation basis

One developer-day means six focused engineering hours. Ranges assume familiarity with the stack and include feature tests/documentation, but exclude waiting for legal/vendor review and major learning time. Add 25–40% contingency after reviewing actual experience. Part-time student availability must be translated into calendar duration; no launch date is promised. A commercially operated pilot also needs adult/legal, finance and support capacity, even if engineering is solo.

| Phase | Deliverables | Depends on | Effort days | Acceptance / tests | Main risk |
|---|---|---|---:|---|---|
| 1 Research/documentation | This 20-document baseline, interviews, legal/vendor decision register | Founder context | 3–5 plus external research | Cross-document review and signed scope gate | Unknown legal/economic assumptions |
| 2 UI/UX design | Clickable wireframes, tokens, Uzbek/Russian copy, device flows | 1 approval | 5–8 | Passenger/driver sessions, accessibility review | Map/permission flow misunderstood |
| 3 Django foundation | Repo/CI, settings, Docker/PostGIS, custom User, health, schema docs | 1 approval, D13 | 5–8 | Migrations, config/security checks, real DB CI | Native dependencies/version mismatch |
| 4 Auth and roles | OTP adapter/mock, sessions, JWT rotation, staff MFA/scopes | 3, SMS choice | 5–8 | T01/T10 wrong-role/replay/rate limits | OTP cost and recovery abuse |
| 5 Driver onboarding | Vehicle/docs quarantine/review, expiry, minimal admin | 4, legal checklist | 6–10 | T02 file safety and renewal | False/expired evidence |
| 6 Maps/location | Provider benchmark/adapter, areas, online location epoch | 3–5, D03/D06 | 5–9 | T03 geometry/device/terms tests | Poor local routing/background tracking |
| 7 Pricing | Versioned rules/quotes, immutable arithmetic | 6, D02/D04 | 4–6 | T04 fixtures/rounding/overlap | Economically or legally invalid tariff |
| 8 Booking | Idempotency, active rides, state services/history | 4,7 | 5–8 | T05 duplicate and cross-role booking | Lost-response double booking |
| 9 Dispatch | Eligibility, sequential offers, locks, recovery scans | 5,6,8 | 8–12 | Real DB accept/cancel/expiry races | Hidden concurrency corruption |
| 10 Realtime | Channels tickets, groups, location, reconnect/polling | 9 | 7–11 | T06 socket privacy/revocation/outage | Stale map and leaked access |
| 11 Driver experience | Registration→offer→pickup PIN→trip→completion | 2,4–10 | 8–13 | Physical-device driver E2E | OS power/network constraints |
| 12 Passenger experience | Map→quote→booking→tracking→receipt/support | 2,4–10 | 8–13 | Passenger E2E, localization/accessibility | Confusing permission/error flows |
| 13 Staff dashboard | Next.js operations/verification/config/report/audit screens | 4–10, staged finance APIs | 8–13 | T10 scope/CSRF/step-up and operator rehearsal | Excessive staff power |
| 14 Notifications | Outbox delivery, FCM/templates, preferences/deep links | 8–10, approved FCM | 3–5 | T11 retries/dedup/expired push | Assuming push always arrives |
| 15 Cash/earnings | Completion transaction, statements, disputes/settlements/adjustments | 7–9, accountant review | 7–11 | T07 independent journal reconciliation | Cash interpreted as platform balance |
| 16 Hardening | Full contracts/E2E, threat review, performance, privacy purge | 11–15 | 10–16 | Critical scenarios and no high-risk unresolved findings | Late end-to-end gaps |
| 17 Deployment/monitoring | Pinned production artifacts, alerts/backups/restore | 16, D03/D07 | 5–8 | T12 purge/restore; load and failure drills | Single-host outage and lost backups |
| 18 Controlled pilot | Trained cohort, legal gates, support shifts, supervised rides | All release gates | 5–8 plus observation | Evidence checklist below and explicit go/no-go | Supply shortage/unhandled safety incidents |

The table totals 107–172 developer-days, or 642–1,032 focused hours before contingency and external waiting. Applying the stated contingency gives roughly 800–1,450 hours. At ten focused hours per week, that is approximately 80–145 weeks; at twenty, approximately 40–73 weeks. These are planning arithmetic, not delivery promises, and demonstrate why weekly availability and scope discipline matter for a student founder.

Some features are vertical slices across phases: implement the financial completion service before allowing real ride completion in phase 11/12; early UI may use synthetic fixtures only and cannot be called production-ready. Phase 13 finance panels finish after phase 15. Minimal verification/admin support starts in phase 5, not only phase 13. Outbox infrastructure starts with the first durable domain event; phase 14 adds delivery providers and preferences. Security/tests accompany every phase rather than waiting until phase 16.

## Milestone gates

G0: review this specification, confirm D01–D16 owners, approve architectural proposals and scoped implementation. G1: synthetic auth/onboarding demonstrated with no real driver data on unapproved infrastructure. G2: booking/dispatch invariants proven under concurrent real-DB tests. G3: complete supervised sandbox ride with cash/ledger/incident recovery. G4: deployment, legal, privacy, security and support evidence approved. G5: controlled commercial pilot with published hours and limited cohort. Android and iOS each require their own device/store gate; iOS may follow Android without being declared delivered early.

After pilot, evaluate two to four weeks of actual supply/latency/completion/cash/support evidence against agreed business targets. Expand to Urgench only after legal/driver coverage, provider routes, staffing and finances pass an expansion review. Electronic payments, promotions and multi-city routes each require separate contracts and tested specifications.

## MVP launch checklist

- [ ] G0 planning approved; no unresolved scope contradiction; final project name/package IDs approved.
- [ ] Authorized legal operator/adult representative, contracts, applicable registrations/licensing/insurance and fiscal obligations verified.
- [ ] Local privacy review, final retention, approved storage/transfers and accurate Uzbek/Russian notices.
- [ ] Real tariff/commission, cash settlement evidence and expense budget approved; no demonstration tariff in production.
- [ ] Exact service boundary, lawful pickup points, staffed hours, verified support/emergency contact procedures published.
- [ ] Approved drivers/vehicles/documents and training; expiring evidence and suspension drills work.
- [ ] Map field benchmark and routing failure behavior pass; quotas and cost alerts enabled.
- [ ] Auth/MFA, object/area permissions, session/socket revocation and upload controls pass.
- [ ] Duplicate booking, acceptance/cancellation races, all state edges and immutable finance invariants pass.
- [ ] Cash dispute/refund/commission remittance reconciliation demonstrated with independent review.
- [ ] Real-device foreground/background/reconnect tests, translations and accessibility pass for each released OS.
- [ ] Notification loss/duplication handled; no reliance on FCM for correctness.
- [ ] Scoped Next.js dashboard and hardened Django Admin ready; staff can handle incidents without direct database editing.
- [ ] Backup/WAL/document restoration and deletion tombstones tested to agreed RPO/RTO; alarms have owners.
- [ ] Load envelope verified, rollout/rollback rehearsed, dependency review complete and no unresolved critical/high security findings.
- [ ] Store accounts/signing/privacy declarations complete; authorized signatory accepts provider terms.
- [ ] Pilot cohort, success metrics, stop conditions and a staffed go/no-go meeting documented.

Stop conditions: assignment/financial invariant violation, exposed sensitive data, unsupported safety incident, failed recovery capability or absent required legal approval. Pause new bookings, support active rides, investigate and document approval before reopening. Low supply or poor economics triggers scope/operating-hours review, not hidden fare changes.

## Assumptions, dependencies, unresolved decisions

No elapsed timeline is committed until weekly engineering hours (D16), budget (D05), hardware (D11) and external review access are known. Current planning work does not complete field research or legal review. Phase estimates must be recalibrated after the first tested vertical slice.
