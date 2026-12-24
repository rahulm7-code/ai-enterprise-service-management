# Phase 3.2.4 — Lifecycle and policy verification

Status: **verified on the developer's SQL Server on 2026-12-24**. Phase 3.2.3
validation is linked in PROJECT_CHECKPOINT.md.

## API and guard decisions

| Command | Authorized role | Allowed state |
| --- | --- | --- |
| POST /triage | ANALYST | NEW, ASSIGNED, IN_PROGRESS |
| POST /assignment | ANALYST/MANAGER | NEW, ASSIGNED, IN_PROGRESS after triage |
| POST /start | ANALYST | ASSIGNED |
| POST /resolve | ANALYST | IN_PROGRESS |
| POST /reopen | ANALYST | RESOLVED |
| POST /close | MANAGER | RESOLVED |
| GET /audit | ANALYST/MANAGER | All |
| GET /resolutions | ANALYST/MANAGER | All |

All routes begin /api/v1/incidents/{id}. Every mutation requires expected_version. Role and
state guards, optimistic conditional update, optional resolution and audit are server-side.
No user can supply official priority or due date. Reassignment and override require a bounded
reason code; a reopen command requires a bounded reason code. Cause/evidence are staff-only,
and the shared resolution summary must not include internal investigation detail.

## Local validation commands

```cmd
python -m ruff check .
python -m pytest -q
python -m app.api.check_lifecycle
python -m app.api.check_incidents
```

The lifecycle script targets only ServiceFlowAI_Test, requires all incident tables empty, and
uses ephemeral tokens for synthetic seeded identities. It checks all nine SQL priority cells,
all four routing categories, the SLA deadline calculated from original intake, and the full
state transition/reopen cycle using actual endpoints (not direct status fixture updates).
A temporary inactive-team fixture and all synthetic rows are rolled back.
A second isolated fixture deliberately inserts invalid audit JSON after a successful conditional
workflow UPDATE, asserts the named SQL CHECK failure is mapped to 503 and rolls back the outer
test transaction. This test does not claim to test durability of an independently committed
production ticket through an outage. Identity counters may advance. Do not concurrently run
other test workloads against this database.

| Requirements | Verification coverage observed |
| --- | --- |
| FR-01, FR-04 | Role checks, every lifecycle state, invalid transitions and stale expected version |
| FR-05 | All nine priority matrix values, unknown verified input rejected, same historical policy ID |
| FR-07 (policy portion) | Four category routes, no auto-assignment, override/reassignment reason, inactive team rejected |
| FR-08 (initial targets) | UTC due date from original creation, no clock reset on reopen/closure |
| FR-12, NFR-04 | Ordered, scoped audit and staff evidence, rejected-operation counts, failure rollback |
| NFR-06 | Offline command validation, SQL query contracts, guard and mocked rollback, complete regression suite |

Remaining: actual two-session racing-write test; scheduled escalation/business calendars;
complete AI triage review/retrieval, evaluation, UI and operational hardening. Active-team
state is validated during assignment; concurrent administrative team/policy edits are not
implemented. Scope is a local synthetic V1 demonstrator, not production ITSM certification.

## Observed results — December 24, 2026

| Command | Result |
| --- | --- |
| python -m ruff check . | All checks passed |
| python -m pytest -q | 98 passed, 1 warning in 1.74s |
| python -m app.api.check_lifecycle | PASS |
| python -m app.api.check_incidents | PASS (regression) |

The live lifecycle suite verified all nine priority combinations and all four route
categories. Valid commands returned 200 after intake returned 201; forbidden calls returned
403, invalid/stale/terminal commands 409 and invalid evidence/reason 422 as expected.
All lifecycle actions, including reopen and second resolution, occurred through actual
HTTP endpoints. The original deadline and prior resolution were preserved; the terminal
CLOSED state rejected reopening, re-triage and assignment.

The successful rollback-only fixture contained one incident, two resolutions and 18
audit events (version numbers 1–18, distinct correlation IDs). Protected staff resolution
evidence and paginated audit were available to authorized users; employees were denied.
The checker verified rejected commands did not add records. Separate real invalid JSON
audit injection after a workflow UPDATE triggered the SQL constraint and rolled back
the enclosing test transaction; test fixtures did not remain. This proves the isolated
test behavior, not persistence under a production outage.

Final output: `Live SQL-backed lifecycle, policy, history and rollback - PASS`.
The existing Starlette/HTTPX warning remains a non-blocking maintenance item.
