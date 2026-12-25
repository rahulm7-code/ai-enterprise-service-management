# Phase 4.1 — Operational resolution SLA monitoring

Status: locally verified on December 25, 2026.
Baseline: published commit 256a0ce.

## Policy clarification

The existing deadline is authoritative and is calculated by the versioned policy engine from
original creation UTC. No new deadline calculation, database table, persisted SLA state or
background worker is introduced. The server samples UTC once per request.

| State | Decision rule |
| --- | --- |
| PROVISIONAL | Priority review required; not an official SLA result |
| ON_TRACK | Reviewed, unresolved, more than 60 minutes before due time |
| APPROACHING | Reviewed, unresolved, zero to 60 minutes inclusive before due time |
| BREACHED | Reviewed, unresolved, strictly past due time |
| MET | Latest current resolution exists and is at or before due time |
| MISSED | Latest current resolution exists and is strictly after due time |

The 60-minute warning threshold is a V1 design assumption, not a universal ITSM standard.
A provisional ticket past due is separately flagged as provisional_overdue; it never inflates
official breach totals. Closing later does not change resolution performance. Reopening removes
the current resolution timestamp, so the incident is assessed against the same existing deadline
as an unresolved ticket. The original resolution history remains in the incident audit/data.

The signed deadline_delta_seconds is due minus server time for unresolved tickets and due minus
actual resolution time for resolved tickets (millisecond precision). A negative value means late.
The current resolution met rate is MET / (MET + MISSED) × 100, rounded to two decimals; null if
there are no reviewed completed incidents. Reopened incidents are excluded from that denominator
until resolved again. This is a current operational snapshot, not historical cohort reporting.

## API contract

| Endpoint | Access | Filters |
| --- | --- | --- |
| GET /api/v1/sla/incidents/{incident_id} | Requester or support staff | None |
| GET /api/v1/sla/incidents | Analyst/manager | sla_state, priority, team_id, offset, limit |
| GET /api/v1/sla/summary | Analyst/manager | priority, team_id |

List filters are applied in SQL before pagination, ordered by due time and incident ID. Summary
groups states in one SQL statement. The list total and page use separate reads at normal database
isolation: concurrent changes can make them differ, and later pages need not share the same clock.
No sensitive incident descriptions, internal notes or resolution evidence are returned. Reads
do not create audit events or modify incidents. No scheduled job, automatic escalation, response
SLA, business calendar or SLA pause/resume is implemented here.

## Acceptance evidence to collect

| Check | Planned expected result |
| --- | --- |
| Pure deadline and rate tests | All 22 new cases pass (120 suite tests if baseline unchanged) |
| Live SQL boundary cases | All six states, equality and 1 ms offsets; SQL filter matches response |
| Security | 401 unauthenticated, 403 staff-only queue/summary, 404 foreign detail |
| Operational queue | Filters precede pagination; stable ordering; invalid values rejected |
| Aggregate | Eight fixtures, two provisional (one overdue), one on track, two approaching, one breached, one met, one missed; 50% met rate |
| Empty / filtered summary | Zero completed gives null rate |
| Persistence | No changes to any fixture rows or incident table counts; outer rollback leaves test DB empty |

Requirements: FR-01, FR-03 and FR-08, with NFR-01 and NFR-06 verification. This is additional
scoped evidence; it does not establish automated escalation or historical SLA compliance.

Run from backend with the existing virtual environment active:

```bat
python -m ruff check .
python -m pytest -q
python -m app.api.check_sla
```

The live check explicitly requires the dedicated test database and empty incident tables before
creating temporary synthetic fixtures; no development writes occur. Actual results must be
recorded after execution.

## Observed results — 2026-12-25

- Ruff: all checks passed.
- Pytest: 120 passed in 3.57s.
- All six SLA states and exact boundary checks passed.
- Ownership, RBAC, SQL filtering and aggregation passed.
- Read-only behavior and synthetic fixture rollback verified.
- Existing Starlette/HTTPX deprecation warning remains.
