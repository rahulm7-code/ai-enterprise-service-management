# ServiceFlow AI

AI-Powered Enterprise Service Management & Intelligent Automation

**Professional portfolio — Project 5 | Manual ITSM backend verified locally; AI integration planned**

ServiceFlow AI is a local-first enterprise IT service management application being developed to explore how AI-assisted incident handling can coexist with business rules, human oversight, and accountable application workflows.

## Business problem

Service desks receive unstructured incident descriptions, spend time classifying tickets and finding relevant troubleshooting knowledge, and must meet service commitments while protecting access and auditability. An unrestricted language model cannot be trusted to make official policy decisions or execute sensitive actions.

The implemented backend handles incident intake, triage, assignment, investigation, resolution, reopening and closure using role-based authorization, SQL-backed rules and transactional audit records. The next increments add operational SLA views, evidence-backed AI recommendations and a user interface.

## Development status

|Milestone|Status|
|-|-|
|Phase 0 — Environment and feasibility checks|Verified on the developer's Windows environment|
|Phase 1 — Repository and application foundation|Implemented, locally verified and published (`0aec01b`)|
|Phase 2 — Business requirements and solution design|Published design baseline (`f117425`)|
|Phase 3 — Application core and data model|Implemented and locally verified: SQL persistence, authentication, manual workflow and audit|
|Phase 4 — Business rules and workflow automation|Implemented and locally verified: SLA monitoring, concurrency and policy isolation|
|Phase 5 — LLM integration and intelligent triage|Planned|
|Phase 6 — Knowledge management and RAG|Planned|
|Phase 7 — AI evaluation and governance|Planned|
|Phase 8 — Enterprise frontend|Planned|
|Phase 9 — Integration and UAT|Planned|
|Phase 10 — Containers and CI/CD|Planned|
|Phase 11 — Publication and professional showcase|Planned|

Successful feasibility experiments are documented in [environment validation](docs/environment-validation.md). They are not claims of completed application features or production deployment.

## Architecture and technology stack

* **Planned:** React, TypeScript and Vite — employee, analyst and manager interfaces
* **Implemented:** FastAPI, Pydantic — validated REST APIs, authentication and business workflows
* **Implemented:** SQL Server, SQLAlchemy, Alembic — authoritative business data and reversible test migrations
* **Feasibility verified:** Ollama with Qwen3 4B — provisional local LLM
* **Feasibility verified:** Nomic Embed Text v1.5 and Qdrant — embeddings and retrieval
* **Implemented:** deterministic priority/routing rules and manual role-gated operations with audit; AI review and knowledge approval are planned
* **Planned:** Docker Compose and GitHub Actions — containerization and automation

The backend is a modular monolith with explicit request schemas, services and SQL transactions. AI adapters and human review will be added without granting a model authority over priority, assignments or state changes.

## Requirements and solution design

- [Business requirements and V1 acceptance baseline](docs/business/business-requirements.md) — incident lifecycle, permissions, priority/routing policy and release boundaries.
- [Domain model and data dictionary](docs/architecture/domain-model.md) — SQL entities, policy versioning, concurrency, knowledge approval and AI audit records.
- [Application architecture and API contracts](docs/architecture/application-design.md) — modular backend, authorization, workflow endpoints and local AI integration boundaries.
- [Requirements traceability and acceptance test plan](docs/testing/requirements-traceability.md) — 13 functional and 6 non-functional requirements mapped to 37 baseline scenarios with a Phase 3.2 evidence update.

The Phase 2 documents establish the design baseline. The traceability evidence update and testing records distinguish locally verified functionality from AI, frontend and deployment work that remains planned.

## Initial backend setup (Windows CMD)

From the repository root:

```cmd
cd backend
py -3.14 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --only-binary=:all: -r requirements-lock-windows.txt
python -m pip check
python -m pytest -q
python -m ruff check .
```

After database setup below, start the API from the active backend virtual environment:

```cmd
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use a second terminal to check:

```cmd
curl http://127.0.0.1:8000/health
```

Open http://127.0.0.1:8000/docs for the interactive API documentation.

The health endpoint is a **process liveness check** only. It intentionally does not imply that SQL Server, Ollama or Qdrant are ready. Dependency readiness checks will be introduced when those services are wired into the application.

The Windows dependency lock records the resolved dependencies verified under Python 3.14.10. Direct application and development dependencies are maintained separately in `requirements.txt` and `requirements-dev.txt`.

## Phase 1 — Implementation verification

| Validation | Result |
| --- | --- |
| Python environment | Python 3.14.10 |
| Dependency consistency | No broken requirements |
| Automated API tests | 2 passed |
| Ruff code quality | All checks passed |
| Live health endpoint | Successfully verified |
| OpenAPI / Swagger UI | Successfully verified |
| GitHub publication | Commit `0aec01b` on `main` |

Known maintenance item: Starlette TestClient reported an HTTPX deprecation warning. The initial application foundation has been implemented and validated locally; At that milestone, business workflows, database persistence, AI integration and frontend functionality remained planned.

## Phase 3.1 — Database foundation and repeatable policy setup

Implemented and verified locally: separate development/test databases, validated configuration, SQLAlchemy ORM models, first Alembic revision and transactional synthetic identity/policy seeding. The application uses Windows integrated authentication for the local database connection. Application-user authentication (JWT and Argon2) is separate from the Windows-integrated SQL connection.

From the repository root, after completing the Python setup above:

```cmd
sqlcmd -S .\SQLEXPRESS -d master -E -C -b -i database\01_create_databases.sql
if not exist .env copy .env.example .env
git check-ignore .env
cd backend
python -m app.db.check
python -m alembic -x target=test upgrade head
python -m alembic -x target=development upgrade head
python -m alembic -x target=test check
python -m alembic -x target=development check
python -m app.db.seed --target test
python -m app.db.seed --target development
python -m app.core.init_auth_secret
python -m app.db.check_integrity
python -m pytest -q
python -m ruff check .
```

The development seed prompts for unique local demonstration passwords for new accounts. Do not commit or publish them. The test seed uses generated secrets. Repeat a seed to verify zero additional records; existing identities and published policies are not silently overwritten. The negative integrity checker is restricted to the initially seeded isolated test database.

The local certificate-trust setting is a development exception, not a recommended production TLS configuration. No production deployment has been validated.

| Phase 3.1 validation | Result |
| --- | --- |
| Both database connections | Verified |
| Schema revision | 0001_identity_policy, installed in both databases |
| Test schema rollback and re-upgrade | Passed against empty test schema |
| Seed records | 26 per database; repeated seed created 0 new records |
| Negative SQL integrity checks | 5 passed; persistent row counts unchanged |
| Automated regression | 16 passed; one recorded deprecation warning |
| Ruff code quality | All checks passed |

Full observed results: [Phase 3.1 verification](docs/testing/phase-3-1-validation.md). The second migration and authenticated incident workflow are described below.

## Phase 3.2 — Verified incident-management backend

### Implemented business workflow

```mermaid
stateDiagram-v2
    [*] --> NEW: Employee submits
    NEW --> ASSIGNED: Analyst or manager assigns after triage
    ASSIGNED --> IN_PROGRESS: Analyst starts
    IN_PROGRESS --> RESOLVED: Analyst resolves
    RESOLVED --> IN_PROGRESS: Analyst reopens with reason
    RESOLVED --> CLOSED: Manager closes
    CLOSED --> [*]
```

- Employee-only intake and ownership-scoped list/detail; analyst and manager shared queues.
- Analyst triage confirms classification and verified impact/urgency. All nine priority combinations,
  all four routing categories and initial targets are SQL-policy-driven and tied to the incident's
  recorded policy version. The due time uses original creation UTC.
- Assignment is explicit and requires an active team; deviations and reassignments require structured
  reasons. An employee cannot initiate privileged transitions.
- Versioned commands reject stale changes; reopening preserves previous resolutions. Confirmed
  causes require evidence, which is staff-only.
- Business writes and audit records are transactional; audit details use an allowlist. Staff-only
  audit and resolution views have pagination. Employee comments and resolution summaries are shared.

### API surface

| Route | Purpose |
| --- | --- |
| POST /api/v1/auth/login | Obtain local application access token |
| GET /api/v1/auth/me | Current authenticated identity |
| GET /api/v1/support-teams | Staff reference data |
| POST /api/v1/incidents | Employee intake |
| GET /api/v1/incidents | Authorized queue with filters and pagination |
| GET /api/v1/incidents/{id} | Authorized detail |
| POST /api/v1/incidents/{id}/comments | Shared clarification or reopen request |
| POST /api/v1/incidents/{id}/triage | Official analyst classification and policy decision |
| POST /api/v1/incidents/{id}/assignment | Explicit assignment or reassignment |
| POST /api/v1/incidents/{id}/start | Start investigation |
| POST /api/v1/incidents/{id}/resolve | Record resolution |
| POST /api/v1/incidents/{id}/reopen | Reopen resolved ticket |
| POST /api/v1/incidents/{id}/close | Manager closure |
| GET /api/v1/incidents/{id}/audit | Staff-only redacted timeline |
| GET /api/v1/incidents/{id}/resolutions | Staff-only investigation evidence |

For local exploration, sign in via Swagger UI using one of the locally seeded synthetic accounts
and authorize with the returned bearer token. Use only fictional ticket data; never publish the
token or locally chosen passwords. An employee starts intake; an analyst triages and resolves;
a manager closes. Obtain the current version from incident detail before any modifying command.

### Reproducible verification commands

Run from backend after creating both dedicated databases, applying migrations, seeding and
initializing the local JWT secret as above:

```cmd
python -m ruff check .
python -m pytest -q
python -m app.db.check_incident_schema
python -m app.api.check_auth
python -m app.api.check_incidents
python -m app.api.check_lifecycle
```

The authentication check prompts for development demo passwords. Incident integrity/API/lifecycle
checks target only `ServiceFlowAI_Test`, require empty incident tables, use synthetic data and
roll back their fixtures. Do not run these checks concurrently against that same test database.

| Local verification (2026-12-24) | Observed result |
| --- | --- |
| SQL schema | Revision 0002_incident_foundation in test and development; 11 tables each; no detected schema drift |
| Test-only migration rollback/re-upgrade | Passed; 26 identity/policy seed records retained |
| Automated regression | 98 passed in 1.74s; one pre-existing Starlette/HTTPX warning |
| Ruff | All checks passed |
| Manual authentication / role checks | Passed against development SQL users |
| Live incident API suite | Passed — ownership, validation, comments, versioning, audit |
| Live lifecycle suite | Passed — complete workflow, 9 priority combinations, 4 category routes, resolution history, protected audit |
| Real SQL audit constraint failure | Business insert and separate workflow-update test transaction rolled back |

See [incident API verification](docs/testing/phase-3-2-3-incident-api-validation.md),
[lifecycle verification](docs/testing/phase-3-2-4-lifecycle-validation.md) and the
[requirements evidence update](docs/testing/requirements-traceability.md) for scope and limitations.

### Deliberate boundaries

This is a local, synthetic-data demonstrator. Initial elapsed-time resolution targets are not
business-calendar SLAs or automated escalation. Phase 4 verifies competing triage updates through independent SQL sessions, not general production concurrency or load. The live integration checks use rollback-only test fixtures, not
production durability or load testing. Local JWT authentication is not enterprise SSO. Ollama,
Qdrant and AI governance feasibility checks are not yet part of the incident API; a model cannot
make official decisions in the verified backend. Frontend, AI evaluation, containers and CI/CD
remain planned.

## Project continuity

See [PROJECT_CHECKPOINT.md](PROJECT_CHECKPOINT.md) for verified progress, planned releases, decisions, and the next development step.

## Phase 4 — Operational SLA monitoring and policy integrity

Implemented and locally verified:

- Six operational SLA states and a 60-minute warning window.
- Ownership-scoped SLA assessments and staff operational queues.
- SQL filtering, pagination and SLA performance aggregation.
- Independent-session optimistic concurrency verification.
- Historical policy isolation and version-specific routing.
- Transactional audit integrity.

### Verification

| Validation | Result |
| --- | --- |
| Automated tests | 120 passed |
| Ruff | Passed |
| Live SLA monitoring | Passed |
| Concurrent updates | One success, one conflict |
| Policy version isolation | Passed |
| Synthetic fixture cleanup | Passed |

Verification commands from the backend directory:

- `python -m app.api.check_sla`
- `python -m app.api.check_concurrency`
- `python -m app.api.check_policy_versioning`

Scheduled escalation, business calendars and AI-powered
recommendations remain planned.
