# PROJECT_CHECKPOINT — Project 5: ServiceFlow AI

**Last recorded:** 2026-12-22
**Current milestone:** Phase 1 — locally verified; GitHub publication pending
**Repository:** https://github.com/rahulm7-code/ai-enterprise-service-management
**Branch:** main

## Portfolio continuity

Projects 1–4 established SQL business analysis, BI reporting, supplier procurement integration, and enterprise analytics architecture. Project 4 builds on Project 1 using the Olist dataset; its local Phases 1–5 were published (reported commit fabd35a), and Microsoft Fabric implementation was deferred pending university access.

Project 5 is independent of the Fabric dependency. It is intended as a governed enterprise application, not a standalone chatbot.

## Agreed scope

- V1: incident lifecycle, API, SQL Server transactional data, React frontend, LLM triage, Qdrant/RAG, basic RBAC and human review, auditability, initial AI evaluation and tests.
- V2: controlled tool calling, complete SLA policies and business calendars, escalation workers, approval-gated simulated actions, integration webhooks, expanded evaluation and security testing, Docker Compose, GitHub Actions.
- V3: optional advanced architecture (message queues, event-driven integration, enterprise identity, observability and cloud deployment). Do not block V1/V2 or the job search on V3.

## Verified milestones

- [x] Phase 0: hardware and storage assessment.
- [x] Python 3.14.10 package compatibility in isolated temporary environment.
- [x] SQL Server / pyodbc and SQLAlchemy connectivity.
- [x] Ollama installation, E: model storage, GPU-accelerated inference and structured output.
- [x] Nomic embedding generation (768 dimensions) and similarity test.
- [x] Qdrant in-memory retrieval and approved-status metadata filtering.
- [x] Node.js 24 LTS / npm / npx and Vite engine compatibility.
- [x] Local Git repository initialized on main; origin fetch/push URLs configured as reported by the user.
- [x ] Phase 1: scaffold placed in local repository.
- [ ] Create project-local Python virtual environment, install pinned candidate dependencies and verify them.
- [ ] Run automated API tests and lint.
- [ ] Run API server and verify HTTP liveness endpoint manually.
- [ ] Record actual results and resolved dependency lock.
- [ ] Create first commit, push, and verify GitHub publication.
- [ ] Phase 2: business requirements and solution design.

Git origin configuration does not prove remote connectivity or publication. No commit or push has yet been reported for Project 5. The files in the foundation bundle are proposed source files, not verified application implementation until the developer runs them.

## Technical decisions and evidence

Retain the original stack with incremental implementation: FastAPI + Pydantic, SQL Server + SQLAlchemy + Alembic, Ollama, Qdrant, React + TypeScript + Vite, Docker Compose and GitHub Actions. Defer complex infrastructure, not core engineering quality.

Provisional local models: qwen3:4b (359d7dd4bcda), nomic-embed-text:v1.5 (0a109f422b47). Document model IDs, actual evaluation outcomes and limitations. Detailed Phase 0 evidence is in [docs/environment-validation.md](docs/environment-validation.md).

The first endpoint `GET /health` is deliberately a liveness check, not a full dependency readiness assessment.

## Competency record

| Competency | Evidence so far | Learning action |
| --- | --- | --- |
| Local service configuration and troubleshooting | Environment variable migration; occupied port; supervised process restart; model path verified in logs | Explain the cause and the safe migration approach independently |
| LLM integration | Local structured REST API response verified | Explain why schema validity is separate from semantic correctness |
| Semantic retrieval | Real embedding vectors ranked by cosine similarity | Explain embeddings, vector size, and the meaning of similarity scores |
| Knowledge governance | Qdrant excluded a draft document in a smoke test | Extend to user authorization and versioning during RAG implementation |
| Persistence and APIs | Read-only database connection verified; application endpoint tests pending | Explain liveness versus readiness and validate the API contract |

The evidence shows completed technical checks. Independent understanding or mastery has not yet been assessed.

## Next exact steps

1. Extract the starter files into the current repository root (do not overwrite the Git directory).
2. From the repository root: `cd backend`; `py -3.14 -m venv .venv`; `.venv\Scripts\activate.bat`.
3. Run `python -m pip install --only-binary=:all: -r requirements-dev.txt`; `python -m pip check`; `python -m pytest -q`; `python -m ruff check .`.
4. Run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. In another terminal, run `curl http://127.0.0.1:8000/health`.
5. Share actual results before marking the milestone complete. Lock the resolved dependencies and update this checkpoint before the first commit.

### Phase 1 validation — December 22, 2026

- Starter repository files successfully extracted.
- Project-specific Python virtual environment established.
- Automated API tests: 2 passed in 0.69 seconds.
- Ruff validation: All checks passed.
- FastAPI server successfully launched through Uvicorn.
- GET /health returned the expected service name, version and status.
- Swagger UI and OpenAPI documentation verified in the browser.
- Known maintenance item: Starlette TestClient deprecation warning concerning HTTPX.
- GitHub publication pending.

The health endpoint verifies application liveness only, not database or AI-service readiness.
