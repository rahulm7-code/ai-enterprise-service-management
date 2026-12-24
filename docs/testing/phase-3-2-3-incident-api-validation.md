# Phase 3.2.3 — Incident API validation

Status: **verified on the developer's SQL Server on 2026-12-24**. Migration evidence is in
PROJECT_CHECKPOINT.md. The later lifecycle release reran this integration suite successfully.

## Contract

All incident routes require an active bearer-authenticated identity. A requester can create and
read their own incidents; staff can read the shared queue. The intake body accepts only subject,
description, reported impact/urgency and optional caller-owned CLOSED related incident. The
server controls requester, state, priority, policy, due time and timestamps. V1 limits text to
200/8000/4000 UTF-16 code units (subject/description/comment respectively). All comments are
shared; do not put internal notes in them. Shared resolution summaries omit cause/evidence.

Both writes store audit metadata, never ticket content or tokens, in the same transaction as
the business change. Comments carry expected_version; the conditional SQL update returns the
new version using SQL Server OUTPUT. Reopen requests are comments, not transitions.

## Verification

From backend with the project virtual environment active:

```cmd
python -m ruff check .
python -m pytest -q
python -m app.api.check_incidents
```

The live command connects only to ServiceFlowAI_Test, requires empty incident tables, uses
synthetic content and ephemeral test-audience JWTs for seeded active identities, without
requesting or printing passwords or tokens. Normal API writes use a connection-bound outer
transaction in the check; the test rolls it back after verifying persisted rows inside the
transaction. The separate real-session audit failure case attempts an invalid JSON audit,
requires the named database constraint to reject it, and checks that the incident insert
also rolled back. The test makes no application-level changes to the development database.
SQL identity counters can advance even after rollback. Do not run concurrent test workloads
against this local test database while the check runs.

| Traceability | Observed execution evidence |
| --- | --- |
| T-FR01-02 | Unauthenticated access 401; other employee detail/comment/link 404; staff intake 403 |
| T-FR02-01 | Real intake 201; unique reference, identity, NEW, P3 provisional, UTC due time |
| T-FR02-02 | Forged requester/priority and invalid schema rejected; no extra records |
| T-FR03-01 | SQL-scoped employee lists; staff queue, pagination, status/category/team filters |
| T-FR03-02 | Author/version retained; stale rejected; RESOLVED reopen request preserves state |
| T-FR05-02 (partial) | Provisional P3 and policy-backed deadline; complete triage subsequently verified in Phase 3.2.4 |
| T-FR12-01 (partial) | Six creation/comment audit events with actors, correlation IDs and no raw text |
| T-FR12-02 (partial) | Real invalid-audit SQL CHECK failure rolls back incident insertion |

Status-specific comment checks use directly prepared RESOLVED/CLOSED fixtures inside the
outer test transaction, not implemented lifecycle commands. A sequential stale-version
test is not evidence of a concurrent load test; a true concurrency test remains pending.
The subsequent Phase 3.2.4 check exercised lifecycle operations through actual APIs. The API check does not validate a real production
deployment or external identity provider.

## Observed results — December 24, 2026

- Ruff: all checks passed.
- Pytest at Phase 3.2.3: 68 passed, 1 pre-existing Starlette deprecation warning in 1.55s.
- Live check: all planned HTTP statuses and data assertions passed, including provisional P3,
  ownership of both employees, shared staff queues, stale version and related-incident guards.
- Six audit events matched three creation and three comment commands. Invalid and unauthorized
  commands added no records; the test-only transaction rolled back.
- A real invalid-audit JSON SQL CHECK failure rolled back the business insert.
- Final output: `Live SQL-backed incident API, ownership, audit and rollback - PASS`.
- Regression after Phase 3.2.4: the complete live check passed again (98-test suite).
