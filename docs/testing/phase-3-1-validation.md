# Phase 3.1 — Database Foundation Verification

**Evidence date:** December 22–23, 2026 | **Status:** locally verified

This report records the developer's observed Windows execution results. It does not claim that all 37 planned acceptance scenarios, authentication, incident workflows, or AI integrations have been implemented.

## Environment and scope

- Windows 11 x64; Python 3.14.10; SQL Server 2025 Express, compatibility level 170.
- SQLAlchemy, Alembic and ODBC Driver 18 with local Windows integrated authentication.
- Separate databases: ServiceFlowAI and ServiceFlowAI_Test.
- Migration revision: 0001_identity_policy.
- Synthetic identities and fictional BR-001 policy only. No real employee or incident data.

## Provisioning and configuration

| Check | Observed result |
| --- | --- |
| SQLCMD database creation permission | 1 (permitted) |
| Target databases initially present | Neither present |
| `database/01_create_databases.sql` | Both databases created and ONLINE |
| `git check-ignore .env` | .env ignored |
| `python -m app.db.check` | development: ServiceFlowAI - PASS; test: ServiceFlowAI_Test - PASS |
| Initial configuration regression | 7 tests passed, Ruff clean |

## Migration deployment and rollback

| Command or check | Target | Observed result |
| --- | --- | --- |
| `python -m alembic -x target=test upgrade head` | Test | 0001_identity_policy applied |
| `python -m alembic -x target=test current` | Test | 0001_identity_policy (head) |
| `python -m alembic -x target=test check` | Test | No new upgrade operations detected |
| SQLCMD table inventory | Test | Six business tables plus alembic_version |
| Exact counts before downgrade | Test | All six business tables empty |
| `python -m alembic -x target=test downgrade base` | Test | Six tables removed; alembic_version remained |
| Test re-upgrade, current, check | Test | Head restored; no new upgrade operations detected |
| SQLCMD table inventory and revision | Development | Same seven tables; 0001_identity_policy |
| `python -m alembic -x target=development check` | Development | No new upgrade operations detected |

The rollback experiment tested an empty schema, not recovery of deleted business records. No downgrade was performed on development.

## Seed and database integrity evidence

| Table | Rows per database |
| --- | ---: |
| users | 4 |
| support_teams | 4 |
| policy_versions | 1 |
| priority_rules | 9 |
| routing_rules | 4 |
| sla_targets | 4 |
| **Total** | **26** |

- First `python -m app.db.seed --target test`: 26 new records, committed.
- Repeated test seed: 0 new records; existing accounts and policy unchanged.
- First `python -m app.db.seed --target development`: 26 new records, committed.
- Repeated development seed: 0 new records; existing accounts and policy unchanged.
- Test credentials are generated randomly and stored only as password hashes; development credentials are entered locally and hashed. Password values and hashes are deliberately excluded from this report.

Executed `python -m app.db.check_integrity` against the test database:

| Constraint | Negative operation | Result |
| --- | --- | --- |
| ck_users_role | Unsupported role | Rejected |
| uq_users_email | Duplicate email | Rejected |
| ux_policy_versions_one_active | Second active policy | Rejected |
| fk_priority_rules_policy_version | Orphan policy reference | Rejected |
| ck_sla_targets_resolution_hours | Zero-hour resolution target | Rejected |

All five negative tests passed; persistent record counts were unchanged after rollback (4, 4, 1, 9, 4, 4). SQL identity counters are not required to remain gapless. No production backup/restore or concurrent load testing has been performed.

## Regression and code quality

| Command | Actual output |
| --- | --- |
| `python -m pytest -q` | 16 passed, 1 warning in 1.00s |
| `python -m ruff check .` | All checks passed |

The existing Starlette TestClient HTTPX deprecation warning remains a recorded maintenance item. Earlier two Alembic import-order errors were corrected using Ruff and the code was revalidated.

## Requirements linkage and remaining work

This is partial implementation evidence for reference data and policy requirements FR-01, FR-05, FR-07, FR-08 and reproducibility/integrity NFR-06. It verifies the foundation only: the API still needs authentication, object authorization, incident state transitions, policy execution and audit. The full requirements traceability and UAT baseline remains in [requirements-traceability.md](requirements-traceability.md).

Phase 3.2 begins with JWT authentication and authorization, followed by incident schema, REST commands and transactional audit. No service-level, security compliance or production-readiness claim is made.
