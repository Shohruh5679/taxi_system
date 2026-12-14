# Deployment Guide and Operations Architecture

The HTTPS staging commands below are runnable. The production topology and operational requirements later in this document describe the launch target.

## HTTPS staging for the Android MVP

Use a separate `.env.staging` based on `.env.staging.example`. Set the HTTPS hostname and absolute paths to its full certificate chain and matching private key. Generate independent Django, JWT and database secrets. Configure the selected SMS provider and a comma-separated allowlist of approved `+998` pilot phone numbers. Keep the environment file and TLS key readable only by the operator. [SMS setup](MVP_SIGN_IN.md#staging-configuration)

The proxy binds to `127.0.0.1` by default. To give pilot devices access from an approved host, set `KHIVA_BIND_ADDRESS` to the intended interface, use its DNS name and a device-trusted certificate, and permit only that HTTPS port at the firewall. If the staging Docker subnet overlaps the host network, set `KHIVA_PROXY_SUBNET`, `KHIVA_PROXY_POOL` and `KHIVA_PROXY_IP` together. Put the proxy IP in the subnet, outside the dynamic pool. PostgreSQL, Redis, Django and OSRM use Docker networking.

Run these commands from the release directory. Use `python3` on Linux or `py` on Windows to prepare the OSRM graph.

```text
python3 scripts/prepare_routing.py
docker compose --env-file .env.staging -f compose.staging.yaml config --quiet
docker compose --env-file .env.staging -f compose.staging.yaml up -d --build --wait
docker compose --env-file .env.staging -f compose.staging.yaml exec backend python manage.py check --deploy
```

Compose runs migrations once before starting Django and the dispatch worker. `GET /health/live/` checks the HTTP process. `GET /health/ready/` checks PostgreSQL, Redis and OSRM. Readiness covers infrastructure. Ride intake also requires operator-approved service areas, pickup stops, fares and verified driver records. The staging startup creates an empty business database. [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) · [Nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)

Build the Android pilot with `flutter build apk --dart-define=KHIVA_API_URL=https://<staging-host>` from `mobile/`. The binary must use the intended staging URL and release signing for distribution. When TLS files are renewed, recreate the proxy to mount the new certificate files. Review staging health and logins before opening the next pilot session.

## Pilot topology

One maintained Linux VPS with Docker Compose: `proxy` Nginx; `backend` Daphne/Django; `dashboard` Next.js; `worker` Celery; one `beat`; `db` PostgreSQL/PostGIS; `redis` cache/Channels; `broker` separate Redis process. Proposed starting budget sizing: 4 vCPU, 8 GiB RAM, 80+ GiB SSD, adjusted after load test. This is not a proven capacity or provider quote. Off-host encrypted backups and private document storage must be in approved locations; object storage may be managed or a secured private volume plus tested backup for pilot. A second copy on the same VPS is not a disaster backup.

Expose only HTTPS/HTTP redirect and restricted administrative access. PostgreSQL/Redis/broker have no public host ports in production. Use TLS, firewall, non-root containers where supported, resource/memory limits, restart policies and healthchecks. Single host is a known outage domain; require human recovery coverage and backup evidence. No automatic multi-region failover or Kubernetes is justified for this initial scope.

Choose maintained mutually compatible versions and pin image digests. Candidate database baseline is PostgreSQL 17 plus a compatible maintained PostGIS 3.x release; validate against Django/GeoDjango native dependencies. Do not float `latest`. D03 must approve data geography and vendor access before provisioning personal-data systems.

## Windows 11 development target

Use Docker Desktop with WSL2/Linux containers; run PostGIS/GDAL in containers. Keep editor/Flutter on Windows as needed. iOS build/signing needs approved macOS hardware/CI access; do not promise Windows iOS builds. Verify prerequisites when implementation is approved:

```powershell
Set-Location -LiteralPath 'C:\Users\yovbo\Desktop\drivers'
docker --version
docker compose version
git --version
flutter doctor -v
```

Future root paths: `compose.yaml`, `compose.production.yaml`, `.env.example`, `.env`, `backend/`, `mobile/`, `admin-dashboard/`, `infra/nginx/`, `docs/`. `.env`, credentials, uploads and database volumes are excluded from Git. Do not echo secrets or publish real example values. Use synthetic fixtures and allowlisted development phone numbers only.

After those reviewed files exist, intended local bootstrap is:

```powershell
Copy-Item -LiteralPath '.env.example' -Destination '.env'
docker compose --env-file .env config --quiet
docker compose --env-file .env up -d db redis broker
docker compose --env-file .env build backend worker beat dashboard proxy
docker compose --env-file .env run --rm backend python manage.py migrate
docker compose --env-file .env up -d backend worker beat dashboard proxy
docker compose exec backend python manage.py check
docker compose exec backend pytest
docker compose exec backend ruff check .
```

For first setup, start DB/cache first and gate application readiness on completed migrations; production never lets every replica independently migrate on startup. `Copy-Item` above is first-run only: do not overwrite an existing configured `.env`. Default development mocks must fail startup under production settings. No staff password or approved driver is seeded into production; create a named bootstrap administrator through a controlled terminal, enroll MFA and disable bootstrap access afterward.

## Environment contract

Required settings include `DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `DATABASE_URL`, `CHANNEL_REDIS_URL`, `CELERY_BROKER_URL`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, exact CORS origins, private-storage endpoint/bucket/credentials, OTP provider credentials, routing provider credentials, FCM credentials if approved, field-encryption key reference, audit/backup destinations and monitoring endpoints. Separate dev/staging/prod credentials and data. Mobile public map keys have package/bundle/API restrictions and quotas; server keys never ship in app bundles.

Health endpoints outside the business API: `/health/live/` only process liveness; `/health/ready/` checks DB and core dependencies without sensitive details. Track worker/Beat/outbox separately; a healthy HTTP process does not prove dispatch works. `DEBUG=False`, secure cookies, TLS proxy headers and media access are checked by Django deploy checks and staging security tests.

## Production release target

CI builds immutable images from a reviewed commit, runs checks, scans dependencies and produces a release manifest. Stage with matching infrastructure and synthetic data, apply migrations once, run smoke and field tests. Before commercial pilot, satisfy roadmap gates and approve the concrete release. Future operator commands, executed from the release directory on the host:

```text
docker compose -f compose.yaml -f compose.production.yaml config --quiet
docker compose -f compose.yaml -f compose.production.yaml run --rm backend python manage.py check --deploy
docker compose -f compose.yaml -f compose.production.yaml run --rm backend python manage.py migrate --plan
docker compose -f compose.yaml -f compose.production.yaml run --rm backend python manage.py migrate
docker compose -f compose.yaml -f compose.production.yaml run --rm backend python manage.py collectstatic --noinput
docker compose -f compose.yaml -f compose.production.yaml up -d
```

Before migrations: pause new bookings, drain active trips where possible, verify current backup and review migration reversibility. Prefer additive expand/contract migrations; do not roll back a DB with new paid/completed records by restoring yesterday's snapshot. Application rollback uses prior image only if schema-compatible; otherwise roll forward a repair. Restore is a disaster procedure with explicit recovery-point reconciliation, not routine deployment rollback.

## Backup, monitoring and incidents

Target encrypted daily base backups plus continuous WAL archiving to independent storage; alert if archiving lags beyond 15 minutes. Nightly document backup, rolling 35-day retention and separately secured keys. Monthly restoration drill and pre-pilot full drill validate database, file references, ledger totals, secrets access and privacy tombstone replay. Target RPO≤15 minutes, RTO≤4 hours; if evidence cannot meet them, improve setup or revise service commitment before launch.

Dashboards/alerts: 5xx and latency, DB storage/connections/locks, queue/outbox oldest age, stale active rides, no-driver rate, document expiry, SMS/map cost, journal imbalance, failed settlement reconciliation and backup age. Suggested alert thresholds: outbox age>30 seconds, stale active driver>2 minutes, disk>80%, OTP daily spend at 80%. Alert channels must have an accountable staffed recipient. Log structured IDs and codes with PII redaction, 30-day security-log retention and protected audit copy.

Incident steps: confirm customer impact; close new booking intake if unreliable; retain active-ride support; contain compromised account/service; recover from durable DB/outbox; reconcile in-flight rides/cash; verify health and staff coverage; reopen booking; record incident and follow-up. Support can use approved phone procedures during outage, but must not promise that an uncommitted app command succeeded.

## Assumptions, dependencies, unresolved decisions

D05/D07 approve cost, provider and recovery coverage; D03 approves locations/transfers; D13 pins versions; D14 approves release evidence. Production deployment is not authorized by this documentation task. This runbook becomes executable only after actual infrastructure files and backup tooling have been implemented and tested.
