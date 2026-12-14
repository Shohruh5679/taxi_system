# Privacy Policy Requirements and Data Lifecycle

Status: requirements for a locally reviewed policy, 2026-11-21; not a published privacy notice or legal approval.

## Current-law review

The consolidated personal-data law inspected includes 2026 changes to Article 27¹. It distinguishes categories requiring domestic storage from other data that may be processed abroad subject to conditions; its database-registration provision also needs review. Do not apply an outdated blanket localization summary. The Russian text labels the relevant translation unofficial. Counsel must check the current official Uzbek text, implementing rules, dataset classification and each vendor transfer before production. [Official consolidated law](https://lex.uz/docs/4396428).

Proposed engineering default is domestic primary database/document storage/backups where feasible, with no assumption that geography alone satisfies the law. FCM device tokens, SMS destinations, maps coordinates, crash telemetry, support tools and remote operator access also create data flows. D03 must approve each one. No biometric face matching or genetic data is in scope; a document/photo workflow still needs legal classification and protection.

## Policy content to prepare

Identify the legal operator and adult-authorized contact, passenger/driver roles, purposes, lawful grounds/consent where applicable, required versus optional fields, recipients, transfers, retention, correction/access/deletion routes, complaint handling and automated matching explanation. Explain background driver location in plain Uzbek/Russian before permission requests. Describe cash reports and dispute records accurately. Keep terms and privacy versions in ConsentRecord, with withdrawal handling rather than silently changing historical consent.

Explain that SMS verifies phone control, driver documents are manually reviewed, precise tracking is limited to operational need, and direct telephone contact (if approved) reveals numbers. No call recording or marketing profiling in MVP. Marketing opt-in is separate from necessary ride communication. Publish accurate app-store privacy/data-safety disclosures per platform before submission.

## Data map and minimization

| Data | Purpose / recipients | Access / minimization |
|---|---|---|
| Phone/profile/session | Login, communication, recovery; SMS provider sees destination | Owner, narrowly scoped support; no public directory; redact logs |
| Driver identity/license/vehicle evidence | Verify transport eligibility | Owner and verifier; private storage; no public document links |
| Pickup/destination | Quote/dispatch/ride evidence; selected map provider receives route coordinates | Passenger/assigned driver; scoped incident staff; precise info withheld from losing offer recipients |
| Driver current location | Matching and active-ride tracking | Online dispatch service, assigned passenger, scoped operations; coarse public availability only |
| Driver trip trail | Short-lived incident investigation | Incident permission and reason, not ordinary history UI |
| Fare/payment/journal | Receipts, accounting, disputes | Participant subset/finance; never card details |
| Push token | Device notifications via FCM if approved | Notification service only; no coordinates/PIN/phone in payload |
| Ticket/rating | Complaint resolution and quality | Owner/scoped staff; internal notes hidden; moderate PII in comments |
| Audit/security logs | Accountability and abuse investigation | Audit/security permission; masked fields and finite retention |

## Proposed retention schedule — requires legal approval

These are engineering defaults for review, not statutory durations. D02/D03 must replace provisional financial/evidence periods with justified values before real-user operation. Each job supports a scoped legal hold with reason, owner, review date and expiry; hold does not grant broad access.

| Record | Proposed duration / deletion action |
|---|---|
| OTP secret | Expire after five minutes; delete secret on consumption/expiry; sanitized abuse metadata 30 days |
| Pickup PIN secret | Delete after start or terminal transition; never included in backups longer than normal encrypted cycle |
| Current DriverLocation / Redis position | No new samples offline; delete current coordinates within five minutes after going offline; active trip remains operationally tracked |
| TrackingPoint precise trail | Seven days after trip, then delete unless incident hold |
| Precise ride/quote endpoints | 90 days after terminal trip; then remove precision/labels, retain area and nonidentifying fare metrics; hold for an actual dispute |
| Unused FareQuote / failed dispatch detail | 24 hours for unused quote; seven days minimal failed search diagnostics |
| Approved driver documents | While required for active verification plus proposed 90 days after replacement/closure; then purge object and sensitive fields |
| Rejected/quarantined evidence | 30 days after decision, then purge unless appeal/incident hold |
| Payment/earning/journal/settlement | Provisional five years; exact fiscal retention and identifiers determined by accountant/counsel; pseudonymize unnecessary fields |
| Support/rating content | One year after closure/ride, then delete free text and minimize aggregates; open cases reviewed monthly |
| Notifications/delivery attempts | In-app notifications 90 days; delivery logs 30 days; invalid/revoked push tokens deleted promptly |
| Security logs / audit | Security logs 30 days; administrative audit one year; finance-linked audit follows approved financial retention |
| Sessions/refresh uses | Until expiry plus 30 days for security investigation, then remove identifiers; token secrets never stored raw |
| Idempotency/outbox | Idempotency ≥24h; delivered outbox seven days; pending failures retained until handled with alert |
| Backups | Encrypted rolling 35 days, governed holds separately; purge tombstones reapplied on restore |
| Privacy/consent evidence | While account/relationship requires it plus approved limitation period; D03 must set final duration |

Financial history does not require permanent precise coordinates. Preserve stable pseudonymous references and calculation inputs while deleting endpoint precision. Immutable financial/status history means business facts cannot be rewritten; lawful retention purge/redaction uses a separately authorized, audited maintenance role, not customer CRUD or normal application DB privileges.

## Requests and deletion

In-app privacy request creates PrivacyRequest and support workflow. Verify identity with minimal additional evidence, assess active rides/debt/legal holds, explain what can be removed and what must remain, execute resumable purge/pseudonymization, audit outcome and revoke sessions/device tokens. Proposed acknowledgment within three working days and resolution within 30 days is an internal service target pending legal confirmation, not a statement of legal deadlines. Financial obligations do not justify retaining unrelated GPS trails forever.

Exports use private short-lived download links, no ordinary email attachments or public bucket; log access and expiry. Keep tombstones for deletions so restoring a backup cannot resurrect an account/location/document into service. Backup keys and deletion authority have separate accountable owners. Test expiry, tombstones and provider deletion procedures with synthetic data before launch.

## Assumptions, dependencies, unresolved decisions

D03 owns storage locations, processor contracts, transfer grounds and final retention. D10 owns contact disclosure; D15 owns translated notice comprehension; D01 establishes the actual operator identity. No real personal data may be used in development fixtures or copied to unapproved tools. Depend on SECURITY_PLAN for access and DEPLOYMENT_GUIDE for backup implementation.
