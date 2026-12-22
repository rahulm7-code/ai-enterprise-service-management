# ServiceFlow AI

AI-Powered Enterprise Service Management \& Intelligent Automation

**Professional portfolio — Project 5 | Development in progress**

ServiceFlow AI is a local-first enterprise IT service management application being developed to explore how AI-assisted incident handling can coexist with business rules, human oversight, and accountable application workflows.

## Business problem

Service desks receive unstructured incident descriptions, spend time classifying tickets and finding relevant troubleshooting knowledge, and must meet service commitments while protecting access and auditability. An unrestricted language model cannot be trusted to make official policy decisions or execute sensitive actions.

The intended solution combines an incident-management API and interface, deterministic priority and routing rules, evidence-backed AI recommendations, and authorization-controlled workflows.

## Development status

|Milestone|Status|
|-|-|
|Phase 0 — Environment and feasibility checks|Verified on the developer's Windows environment|
|Phase 1 — Repository and application foundation|Locally implemented and verified; publication pending|
|Phase 2 — Business requirements and solution design|Planned|
|Phase 3 — Application core and data model|Planned|
|Phase 4 — Business rules and workflow automation|Planned|
|Phase 5 — LLM integration and intelligent triage|Planned|
|Phase 6 — Knowledge management and RAG|Planned|
|Phase 7 — AI evaluation and governance|Planned|
|Phase 8 — Enterprise frontend|Planned|
|Phase 9 — Integration and UAT|Planned|
|Phase 10 — Containers and CI/CD|Planned|
|Phase 11 — Publication and professional showcase|Planned|

Successful feasibility experiments are documented in [environment validation](docs/environment-validation.md). They are not claims of completed application features or production deployment.

## Proposed target architecture

* React, TypeScript and Vite — employee and analyst interfaces
* FastAPI, Pydantic — validated REST APIs
* SQL Server, SQLAlchemy, Alembic — authoritative business data and migrations
* Ollama with Qwen3 4B — provisional local LLM
* Nomic Embed Text v1.5 and Qdrant — knowledge embeddings and retrieval
* Deterministic business rules, human approvals and audit controls
* Docker Compose and GitHub Actions — planned deployment and automation

The system will begin as a modular monolith. AI recommendations must be validated; authorized application services and human decision-makers retain control over official business outcomes.

## Initial backend setup (Windows CMD)

From the repository root:

```cmd
cd backend
py -3.14 -m venv .venv
.venv\\Scripts\\activate.bat
python -m pip install --only-binary=:all: -r requirements-lock-windows.txt
python -m pip check
python -m pytest -q
python -m ruff check .
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use a second terminal to check:

```cmd
curl http://127.0.0.1:8000/health
```

Open http://127.0.0.1:8000/docs for the interactive API documentation.

The health endpoint is a **process liveness check** only. It intentionally does not imply that SQL Server, Ollama or Qdrant are ready. Dependency readiness checks will be introduced when those services are wired into the application.

The Windows dependency lock records the resolved dependencies

verified under Python 3.14.10. Direct application and development

dependencies are maintained separately in requirements.txt and

requirements-dev.txt.



\## Phase 1 — Implementation verification



| Validation | Result |

| --- | --- |

| Python environment | Python 3.14.10 |

| Dependency consistency | No broken requirements |

| Automated API tests | 2 passed |

| Ruff code quality | All checks passed |

| Live health endpoint | Successfully verified |

| OpenAPI / Swagger UI | Successfully verified |



The initial application foundation has been implemented and validated locally. Business workflows, database persistence, AI integration and frontend functionality will be introduced in subsequent phases.

## Project continuity

See [PROJECT\_CHECKPOINT.md](PROJECT_CHECKPOINT.md) for verified progress, planned releases, decisions, and the next development step.
