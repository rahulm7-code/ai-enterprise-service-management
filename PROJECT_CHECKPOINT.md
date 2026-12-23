# PROJECT_CHECKPOINT — Project 5: ServiceFlow AI

**Last recorded:** 2026-12-23
**Current milestone:** Phase 3.1 — database foundation locally verified; Phase 3.2 authentication next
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
- [x] Phase 1: scaffold placed in local repository.
- [x] Create project-local Python virtual environment, install pinned candidate dependencies and verify them.
- [x] Run automated API tests and lint.
- [x] Run API server and verify HTTP liveness endpoint manually.
- [x] Record actual results and resolved dependency lock.
- [x] Create first commit, push, and verify GitHub publication.
- [x] Phase 2: business requirements, domain model, application/API design and acceptance traceability prepared.
- [x] Confirm Phase 2 staged file list, review Git diff and publish baseline (`f117425`).
- [x] Phase 3.1.1: provision dedicated development and test databases.
- [x] Phase 3.1.2: verify configuration and application connections to both databases.
- [x] Phase 3.1.3: initial identity/policy revision deployed; rollback/re-upgrade verified on test.
- [x] Phase 3.1.4: repeatable identity/policy seeds and SQL integrity tests verified.
- [ ] Publish Phase 3.1 and verify the clean remote-tracking state.
- [ ] Phase 3.2: authenticated incident API, lifecycle and audit.

Phase 1 publication verified by the developer's push and clean synced status: `0aec01b` on `main`. The Phase 2 design documents define proposed V1 behavior; no business implementation or test pass is claimed. Phase 2 publication verified by the developer: `f117425` on `main`, clean working tree and origin/main synchronized.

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
| Persistence and APIs | Dedicated development/test databases, ORM mappings, migration and seed checks verified; API liveness verified | Explain liveness versus readiness and validate the API contract |
| Business requirements and solution design | Four Phase 2 design artifacts; requirements mapped to planned tests | Explain role boundaries, rule-driven decisions, state transitions, concurrency and why AI recommendations are not authority |

The evidence shows completed technical checks. Independent understanding or mastery has not yet been assessed.

## Phase 2 design baseline — December 22, 2026

- [Business requirements](docs/business/business-requirements.md): 13 functional and 6 non-functional requirements, V1/V2 scope and draft operational policy.
- [Domain model](docs/architecture/domain-model.md): authoritative SQL Server business records, versioned policy and knowledge, AI runs/reviews, Qdrant as a derived index and audit history.
- [Application design](docs/architecture/application-design.md): modular monolith, proposed local JWT authentication/role and object-level authorization, explicit REST workflow commands, validated AI output and manual fallback.
- [Requirements traceability](docs/testing/requirements-traceability.md): 37 unique planned test scenarios mapped to all 19 requirements. Coverage is a design check, not execution evidence.

Design guardrails: SQL determines priority, routing and official state; analysts confirm AI recommendations; approved current knowledge must be rechecked in SQL; RAG may abstain; V1 does not implement real external remediation, full SLA calendars or scheduled escalation. Use synthetic data. Design choices will be reviewed and tested during implementation. The initial identity and policy schema is installed; incident and AI business APIs are not implemented.

## Phase 3.1.1 — Database provisioning evidence

- SQL Server instance: MSI\SQLEXPRESS, using Windows authentication.
- Database creation permission confirmed; neither target existed during preflight.
- Executed `database/01_create_databases.sql` with SQLCMD.
- Verified ServiceFlowAI and ServiceFlowAI_Test both ONLINE, compatibility level 170.
- This was the provisioning-only milestone; subsequent Phase 3.1 schema and seed evidence follows.

## Phase 3.1 closeout — December 23, 2026

- Both dedicated databases ONLINE at compatibility level 170; SQLAlchemy connection identity checked.
- Initial Alembic revision 0001_identity_policy applied to both; schema comparison detected no new upgrade operations in either.
- Empty test schema downgraded and re-upgraded successfully; development was not downgraded.
- Both databases contain 26 seeded records: 4 users, 4 support teams, 1 active policy, 9 priority rules, 4 routing rules and 4 SLA targets.
- Second seed in each environment created zero new records and did not update existing users or policy.
- Five negative SQL Server constraint checks rejected invalid data; rollback preserved all six test table row counts.
- 16 Pytest tests passed in 1.00s; Ruff clean; known existing Starlette/HTTPX warning remains.
- See [Phase 3.1 verification](docs/testing/phase-3-1-validation.md) for commands, scope and observed results.

## Next exact steps

1. Stage only Phase 3.1 implementation and documentation files. Run git diff --cached --check, review the staged file list (no .env, passwords, model files or database backups), commit and push.
2. Verify clean synced main and record the observed Phase 3.1 commit hash at the next checkpoint.
3. Phase 3.2.1: implement bounded local JWT authentication, service-side password verification and role/object authorization boundaries, with tests and negative cases. No authentication credentials in Git.
4. Phase 3.2.2–3.2.4: implement incident schema migration, APIs, guarded lifecycle commands and transactional audit. Verify requirements-linked tests before Phase 4.

### Phase 1 validation — December 22, 2026

- Starter repository files successfully extracted.
- Project-specific Python virtual environment established.
- Automated API tests: 2 passed in 0.69 seconds.
- Ruff validation: All checks passed.
- FastAPI server successfully launched through Uvicorn.
- GET /health returned the expected service name, version and status.
- Swagger UI and OpenAPI documentation verified in the browser.
- Known maintenance item: Starlette TestClient deprecation warning concerning HTTPX.
- Python dependency consistency: no broken requirements; Windows dependency versions captured in `backend/requirements-lock-windows.txt`.
- GitHub publication: commit `0aec01b` on `main`, with user-verified clean synced status.

The health endpoint verifies application liveness only, not database or AI-service readiness.
