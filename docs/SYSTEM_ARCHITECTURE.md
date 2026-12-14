# System Architecture

Status: proposed architecture for review, 2026-11-21. No services are deployed.

## Context and components

```mermaid
flowchart LR
  M[Flutter passenger / driver modes] -->|HTTPS / WSS| N[Nginx TLS]
  A[Next.js staff dashboard] -->|same-origin HTTPS| N
  N --> D[Django DRF + Channels / Daphne]
  N --> X[Next.js web process]
  D --> P[(PostgreSQL + PostGIS)]
  D --> R[(Redis realtime / cache)]
  D --> O[Private document storage]
  W[Celery worker] --> P
  W --> B[(Redis broker)]
  T[Single Celery Beat] --> B
  W --> R
  W --> E[SMS / FCM / map providers]
  D --> E
```

Django owns authentication, permissions, business logic, persistence, pricing, dispatch, finance and administrative writes. Next.js is a presentation client; it cannot bypass Django to query PostgreSQL or calculate authoritative fares. Flutter treats the backend snapshot as authoritative. No FastAPI service, microservices, Kubernetes, Kafka or separate dispatch database are proposed.

PostgreSQL owns rides, offers, sessions, eligibility and money. Redis carries disposable location cache, Channels messages, ticket/rate-limit state and job delivery; losing Redis must not lose a booking or journal entry. Prefer two Redis processes on the pilot host: one cache/channel process with bounded eviction and one broker with persistence/no eviction. They remain one operational technology. PostgreSQL outbox and deadline scans recover dropped work.

## Application packaging decision

Recommend one Flutter codebase and one app with explicit mode switching for the controlled pilot. Share auth, networking, localization, maps and design components. Feature-first folders contain domain/data/presentation; Riverpod manages state, GoRouter guards navigation, Dio handles authenticated requests, secure storage holds refresh credentials. Use Material 3.

One app lowers release and maintenance effort and supports a user with both roles. Costs: larger binary, more complex navigation, driver location disclosures in a passenger-facing listing, and more permission testing. Two apps allow independent permissions, driver updates and store positioning but double release administration. Keep role features separate so two entry points/flavors can be introduced after review if permission testing or store policy requires it (D11). Switching mode is UI selection, never an authorization grant. Reject switching into a conflicting active role until the ride is terminal.

Android first is a staged rollout recommendation, not removal of iOS scope. Windows 11 supports backend/admin and Android work; iOS signing/build/device validation requires macOS access and an authorized developer account. Background driver tracking must be proven on both operating systems before their releases.

## Architectural decisions

| ADR | Decision / reason | Cost or trigger to revisit |
|---|---|---|
| A01 | Django modular monolith, synchronous transaction services behind DRF/Channels | Extract modules only after measured bottleneck and independent ownership justify it |
| A02 | PostgreSQL locks and constraints decide assignments | Some contention; keep transactions short and never call vendors under locks |
| A03 | Immutable upfront fare for fixed endpoints | Simpler cash trust; requires legal approval and good routing; changed destinations excluded |
| A04 | Sequential short driver offers | Predictable privacy and simple races; slower matching than fan-out; measure pilot latency |
| A05 | Durable outbox plus retryable workers | Additional small tables; prevents transaction-committed/event-lost gap |
| A06 | REST commands, WebSockets for notifications/location | Shared API contracts and straightforward retry semantics; polling fallback needed |
| A07 | Dedicated session records alongside SimpleJWT | Enables immediate revocation; extra DB check on authenticated operations |
| A08 | Next.js staff uses Django session cookies + MFA | Separate staff login flow; CSRF protection mandatory |
| A09 | One Compose host for small pilot plus independent backups | Single point of failure; split DB/worker only after restore/load evidence and budget |
| A10 | Private document storage, approved data locations | Cost and legal review; no sensitive public media directory |

## Transaction and event boundaries

Booking creates ride/history/outbox/idempotency result in one transaction. Accept locks relevant users in UUID order, then ride, availability and offer; it revalidates eligibility and records assignment atomically. Completion locks participants and ride, creates immutable fare/earning/commission/payment/journal, then outbox. Notification or routing provider calls never sit inside the transaction. Services accept an actor and scope, not arbitrary owner IDs.

Outbox publisher claims due rows, sends at least once, and records attempt/delivery state. Consumers use stable event IDs and uniqueness to avoid repeating effects. Exactly-once business effects are enforced at the database; delivery is at least once. Clients may miss realtime messages and recover through REST snapshots. Celery Beat runs one scheduler with periodic recovery scans; deadline checks use database time even if a task runs late.

## Capacity and failure behavior

Use GiST nearby-driver queries, limited candidate sets, indexed cursor pagination, `select_related`/`prefetch_related`, short transactions and bounded worker concurrency. For ASGI, size database connections explicitly rather than assuming each socket needs a persistent DB connection; close old connections in long-lived consumers. Review pooling only after measurement.

Map outage: deny new quotes with retry guidance; preserve existing ride details. SMS outage: existing sessions continue, new OTP fails safely. Redis outage: stop new dispatch until recovered, keep REST ride commands available if DB is healthy, poll snapshots. DB outage: reject mutations, never display success or allow local-only acceptance/start/completion. Active offline trips remain visible locally with an unconfirmed banner; driver/support reconcile on reconnect. No silent automatic terminal status for an active ride.

Monitor request latency/errors, DB locks/connections, outbox age, queue age, expired offers, stale drivers, assignment conflicts, cash disputes, backup age and spend. Separate metrics from identifying logs.

## Assumptions, dependencies, unresolved decisions

The 100-driver test envelope in PRD is a validation target. D03/D07 approve hosting and data geography; D06 selects maps; D11 approves packaging; D14 signs security and recovery gates. Proposed Python 3.12 + Django 5.2 LTS (latest supported patch at implementation) reduces novelty; confirm compatibility for DRF, Channels, SimpleJWT, GeoDjango and PostGIS in phase 3. Django lists 5.2 LTS support through April 2028; plan upgrades before expiry. [Official support table](https://www.djangoproject.com/download/). Other package patches and container digests must be pinned after compatibility checks, not guessed here.
