# Security Plan

Status: proposed controls and verification gates, 2026-11-21. No security audit or penetration test has been performed.

## Trust boundaries and least privilege

Untrusted: mobile/dashboard inputs, uploaded documents, GPS, provider callbacks, push tokens and network retries. Trusted only after validation: authenticated identity, current session, database constraints and approved configuration. Database is authoritative; JWT claims are identity hints whose current account/session/capabilities must be checked. An approved driver is not staff. Next.js route hiding, Flutter mode and UUID secrecy provide no authorization.

| Actor | Read scope | Write scope | Explicitly prohibited |
|---|---|---|---|
| Passenger | Own profile/rides/receipts/tickets; assigned driver public fields | Own quote/booking, allowed cancellation, rating, dispute and preferences | Other rides, raw driver positions, driver approval, fare/status edits |
| Applicant driver | Own onboarding/evidence | Own application/vehicle/document submission | Online/offers before verification |
| Approved driver | Own offers/assigned rides/earnings | Online/location, accept/reject, lifecycle, cash reports | Other drivers' data, self-review, financial approval |
| Support staff | Area-scoped tickets and minimal ride context | Assign/resolve tickets, public/internal messages | Documents, journals, prices unless separately granted |
| Verifier | Area-scoped driver/vehicle evidence | Document/vehicle/driver decisions with step-up | Finance and arbitrary staff grants |
| Dispatcher | Area-scoped live rides and incidents | Reviewed incident actions with rides.override_safety | Price/finance mutation, arbitrary state skipping |
| Pricing/area manager | Scoped versioned config | Draft/publish with step-up and audit | Historical fare changes |
| Finance staff | Scoped payments/journal/settlements | Propose or independently approve adjustments | Own proposal approval, deletion of posted journals |
| Auditor/privacy officer | Redacted audit or verified privacy requests | Privacy resolution only if separately granted | Editing audit trail; unrestricted PII export |
| Superuser | Break-glass only | Controlled maintenance with reason and audit | Routine shared-account usage |

Every queryset filters ownership/area before object retrieval; field projections reduce data. Services repeat critical authorization so tasks/Django Admin cannot bypass it. Staff group/area changes require a privileged reviewed process and audit; ordinary dashboard endpoints cannot grant permissions. Separate production database runtime, migration and backup roles. Runtime cannot drop schema or alter append-only history protections.

## Threat analysis

| Threat / misuse | Controls | Required verification |
|---|---|---|
| OTP guessing/bombing | Five attempts/challenge, five-minute expiry, resend≥60s, phone 5/hour and IP 20/hour starting limits, daily spend cap, keyed OTP hash | Boundary/race tests, budget alarm and uniform response |
| SIM swap/recycled number | Session notifications, device list, staff/driver recovery review, no phone self-edit | Recovery misuse exercise; no claim SMS proves legal identity |
| Token theft/replay | 5-minute access, rotated refresh up to 30-day family, refresh replay family revocation, secure storage | Parallel refresh, logout/access reuse, device revoke tests |
| Role escalation / ride hijack | Current DB permission/scope, allowlisted fields, ownership checks, row locks | Mass assignment, wrong owner/role/area and simultaneous accept |
| Fake/expired driver evidence | Quarantine, decode/size limits, manual original/registry checks, expiry guards | Corrupt/huge/malicious uploads and expired-on-accept case |
| GPS spoofing | Timestamp/epoch/sequence, accuracy and jump checks, proximity/PIN, manual review | Replays, future clocks, impossible jumps, no auto-ban false positives |
| Unauthorized websocket | Bound one-use ticket, exact Origin validation, per-message/session checks | Cross-site request, ticket replay, guessed ride, revocation midstream |
| Fraudulent bookings | One active ride, phone/device/IP rate limits, repeated cancel investigation | Duplicate booking and rate-limit bypass |
| Price/payment manipulation | Server quote, immutable snapshots, unique source journal, independent finance approval | Client amount injection, duplicate complete/callback, refund overrun |
| Admin compromise | Named accounts, password+MFA, step-up, area scopes, audit, session revoke | CSRF/XSS/session fixation and privilege matrix |
| Data/document exposure | Private storage, short URLs, minimal projections, encrypted disks/backups, no cache | URL expiry, object ID swap, raw storage deny, log scan |
| API resource exhaustion | Body/page/query limits, upstream throttles, bounded searches and provider budgets | Large geometry/search payloads, queue growth, request flood |
| SSRF/file injection | No arbitrary URL fetch in APIs, restricted egress, MIME sniff/Pillow decode, no user paths | External URL injection, decompression bomb, path traversal |
| Supply-chain compromise | Pinned hashes/digests, dependency scanning, least privilege CI secrets | Vulnerability triage and reproducible build |
| Insider finance/audit tampering | Immutable journals/history, scoped DB grants, independent reviewer, off-host audit copy | Tamper denial and reconciliation checks |
| Operational outage | Outbox, idempotency, monitoring, tested backups and incident playbook | Worker crash after commit, Redis loss and database restore |

Limits above are initial abuse settings and need tuning against legitimate shared networks. Shared counters live in Redis with edge protection; DRF throttles alone are not a complete distributed security boundary. If abuse counters are unavailable, OTP issuance fails closed and alerts operations. Never lock out a victim indefinitely based solely on attacker-supplied phone attempts.

## Credentials, sessions and application protection

OTP codes and pickup PINs must never appear in API logs, analytics, traces or push. OTP delivery uses a configurable provider; mock mode is permitted only in development/test with synthetic accounts and development inbox. Production startup rejects mock mode. Secrets and document IDs are redacted from all exception reporting. Access and refresh tokens stay in platform secure storage; do not persist access credentials in ordinary preferences.

SimpleJWT rotation/blacklisting is configured, but it does not alone revoke already-issued access tokens. Every authenticated request checks live UserSession/auth_version and account status; sockets do likewise before private output and on heartbeat. Refresh uses a locked session-family record to serialize consumption. Client performs a single refresh at a time; a lost refresh response may require login rather than accepting reused tokens. [SimpleJWT blacklist documentation](https://django-rest-framework-simplejwt.readthedocs.io/en/stable/blacklist_app.html).

Staff session cookies: Secure, HttpOnly, SameSite=Lax, bounded idle/absolute expiry (proposed 30 minutes/8 hours); login rotates session ID. Staff unsafe requests enforce CSRF; customer bearer-only requests do not use cookies as auth. Production CORS has no wildcard credentials; ideally dashboard/API share an origin. Set strict CSP, HSTS after HTTPS verification, content-type protections and anti-framing headers. TLS covers external and approved internal network boundaries. Never ship production DEBUG or public health details.

Pickup PIN: proposed four digits, random, hash with server-side secret, at most five attempts per ride then support verification; encrypted display value visible only to the passenger during assigned pre-start states. Delete hash/display secret after start/terminal. PIN is an additional pickup check, not cryptographic identity proof. Support override requires an incident ticket, fresh MFA, independently verified passenger contact and audit.

Uploads: JPEG/PNG only, ≤10 MiB, maximum decoded dimensions/pixel count, controlled Pillow decode/re-encode, EXIF removal, malware scanning where available; fail closed to review on scan failure. Private object keys are random and not client-selected paths. Documents are never sent to public analysis services. Approved document access expires after 60 seconds and is audited. Encrypt sensitive identifiers and MFA secrets separately from ordinary DB fields with key rotation support.

## Incident and release policy

Named operator handles active-ride safety first; engineer can disable new bookings/quotes independently while retaining active-ride support. Revoke compromised sessions, preserve minimal evidence, rotate affected secrets and repair from verified state. Notify affected people/regulators according to counsel-approved obligations, not an invented deadline. Record start/detection/containment/recovery and follow-up. Conduct a tabletop for account takeover, document leak, stranded passenger and money mismatch.

Commercial release gate: no unresolved critical/high findings affecting auth, assignment, money or sensitive data; least-privilege review; verified purge/backup procedures; restore drill; real-device location test; abuse/cost alarms; named incident coverage. Do not claim regulatory compliance from this document.

## Assumptions, dependencies, unresolved decisions

D01/D02/D03 approve authority/legal/privacy rules; D10 contact exposure; D14 staff recovery, security review and response coverage. Policies depend on schema constraints and shared services; Django Admin raw status/finance editing must be disabled. Retention belongs to PRIVACY_POLICY_REQUIREMENTS. Tests and measurable release evidence are in TESTING_STRATEGY.
