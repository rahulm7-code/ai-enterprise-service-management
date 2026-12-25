# PROJECT_CHECKPOINT — Project 5: ServiceFlow AI

**Last recorded:** 2026-12-25
**Current milestone:** Phase 4 — locally verified; publication pending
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
- [x] Publish Phase 3.1 and verify the clean remote-tracking state (2cdb1d9).
- [x] Phase 3.2.1: local authentication and role enforcement verified.
- [x] Phase 3.2.2: incident schema, reversible test migration and development deployment verified.
- [x] Phase 3.2.3: authenticated intake, list, detail, comments and transactional audit verified.
- [x] Phase 3.2.4: guarded lifecycle commands, deterministic policy decisions and staff history verified.
- [x] Phase 3.2: authenticated incident API, lifecycle and audit verified locally.
- [x] Publish Phase 3.2 and confirm commit plus clean synchronized working tree (256a0ce).
- [x] Phase 4: operational SLA monitoring, concurrency and policy isolation verified.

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
| Business requirements and solution design | Four Phase 2 design artifacts and Phase 3.2 evidence mapping | Explain how a requirement maps to a service guard and observed test result |
| Enterprise API security and workflow | 98 tests; live role/ownership guards, full incident lifecycle, version conflicts and transactional audit verified | Reproduce a rejected request; explain why an audit failure must roll back a business change |
| Deterministic policy and SLA targets | All nine priority cells and four routes verified in SQL; original UTC creation and policy pinned | Trace an impact/urgency change through the policy lookup and deadline calculation |

The evidence shows completed technical checks. Independent understanding or mastery has not yet been assessed.

## Phase 2 design baseline — December 22, 2026

- [Business requirements](docs/business/business-requirements.md): 13 functional and 6 non-functional requirements, V1/V2 scope and draft operational policy.
- [Domain model](docs/architecture/domain-model.md): authoritative SQL Server business records, versioned policy and knowledge, AI runs/reviews, Qdrant as a derived index and audit history.
- [Application design](docs/architecture/application-design.md): modular monolith, proposed local JWT authentication/role and object-level authorization, explicit REST workflow commands, validated AI output and manual fallback.
- [Requirements traceability](docs/testing/requirements-traceability.md): 37 unique planned test scenarios mapped to all 19 requirements. Coverage is a design check, not execution evidence.

Design guardrails: SQL determines priority, routing and official state; analysts confirm AI recommendations; approved current knowledge must be rechecked in SQL; RAG may abstain; V1 does not implement real external remediation, full SLA calendars or scheduled escalation. Use synthetic data. Design choices will be reviewed and tested during implementation. Identity, policy and incident schemas are installed; intake and comments are verified. Lifecycle and deterministic policy services are now verified locally. AI business APIs are not implemented.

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

## Phase 3.2.1 authentication evidence — December 24, 2026

- Local JWT signing secret initialized in the ignored local environment file; not displayed.
- Ruff clean; 39 Pytest tests passed in 1.80s; existing Starlette warning remains.
- Live SQL-backed check: missing credentials and wrong password returned 401.
- Employee, analyst and manager login and identity endpoints returned 200.
- Support-team access returned 403 for employee and 200 for analyst and manager.
- Authentication/role checks verified; object-level incident ownership and lifecycle access are not yet implemented.
- Latest user-confirmed published revision is 2cdb1d9; authentication is not yet confirmed published.

## Phase 3.2.2 closeout — December 24, 2026

- Revision 0002_incident_foundation adds incidents, incident_comments, incident_resolutions and
  audit_events; both test and development now report head, 11 tables and no new upgrade operations.
- Four-table insert and provisional defaults validated; six named FK/CHECK failures rejected.
  Rollback preserved zero rows across the four incident tables in test.
- Test-only downgrade to 0001 preserved 26 identity/policy records (4/4/1/9/4/4); re-upgrade and
  repeat constraint checks passed. Development was upgraded only, not downgraded.
- Ruff clean; 43 regression tests passed in 1.41s, with the existing Starlette warning.
- After development deployment, missing/wrong credentials returned 401; all three role logins
  and identity checks returned 200; team endpoint returned 403 for employee and 200 for support roles.
  Live SQL-backed authentication and role enforcement passed.
- Latest confirmed published commit remains 2cdb1d9. Phase 3.2 local work is not yet confirmed published.

## Phase 3.2.3 closeout — December 24, 2026

- Patch applied successfully. Ruff clean; 68 Pytest tests passed in 1.55s, one existing warning.
- Live check authenticated actual seeded SQL users through test-audience JWTs. Employee intake,
  ownership-scoped list/detail, staff queue and pagination, related CLOSED ticket, and clarifications
  all passed. Forged requester/priority 422; unauthenticated 401; staff intake 403;
  foreign ticket detail/related/comment 404; stale version and invalid state 409.
- Requester RESOLVED reopen request stored without changing state; CLOSED comment rejected;
  category/team filtering, internal evidence exclusion and server-controlled provisional P3 passed.
- Six audit events matched three creation and three comment mutations; no extra rejected-operation
  records. All rollback-only fixtures removed. A real named SQL audit CHECK failure rolled back
  an incident insert in a separate actual session. Final live API check reported PASS.
- Latest confirmed GitHub commit remains 2cdb1d9. Phase 3.2 local changes not yet confirmed published.

## Phase 3.2.4 closeout — December 24, 2026

- Ruff clean; 98 Pytest tests passed in 1.74s with the existing Starlette/HTTPX deprecation warning.
- Live SQL-backed lifecycle check passed: 9/9 priority combinations, 4/4 category routing,
  policy-pinned deadlines from intake, triage distinct from assignment and active-ticket re-triage.
- Verified role/state guards (403/409), stale version 409, missing evidence/reopen reason 422,
  reviewed priority and active team requirements, reasoned assignment override and reassignment.
- Full NEW → ASSIGNED → IN_PROGRESS → RESOLVED → IN_PROGRESS → RESOLVED → CLOSED cycle
  through actual APIs; earlier resolution retained, CLOSED terminal, original deadline preserved
  on reopen/close, protected staff evidence and paginated redacted audit.
- Lifecycle success fixture: one incident, two resolutions and 18 material audit events with
  versions 1–18, no rejected-operation additions. Test fixtures rolled back. Separate real SQL
  audit JSON CHECK failure after workflow UPDATE mapped to 503 and rolled back that test
  transaction. This is isolated test evidence, not production outage or simultaneous-write testing.
- Re-ran live incident API check: all prior ownership, intake, comments, forged fields, stale
  version, related-ticket, rollback and audit cases passed.
- Test and development remain on 0002_incident_foundation; no new migration or dependency needed.
- [Incident API verification](docs/testing/phase-3-2-3-incident-api-validation.md) and
  [lifecycle verification](docs/testing/phase-3-2-4-lifecycle-validation.md) record observed evidence.
  [Traceability](docs/testing/requirements-traceability.md) distinguishes scoped passes from future
  compound AI, UI, concurrency, release and operational acceptance criteria.
- Phase 3.2 implementation locally verified and published: 256a0ce (main and origin/main),
  clean synchronized working tree confirmed by developer on December 24, 2026.

## Next exact steps

1. Publish Phase 4 and verify GitHub synchronization.
2. Begin Phase 5: Ollama integration and intelligent incident triage.
3. Continue with Phase 6: knowledge management and RAG.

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

## Phase 4 closeout — 2026-12-25

- 120 automated tests passed in 3.57s; Ruff passed.
- All six SLA states and live SQL monitoring verified.
- Independent SQL sessions 81 and 91 produced one successful
  update and one STALE_VERSION conflict.
- Winning state, policy, SLA deadline and audit integrity preserved.
- Historical policy isolation, draft exclusion and revised routing verified.
- Original test policy records restored; synthetic fixtures removed.
- No new database migration or dependency required.
- Existing Starlette/HTTPX deprecation warning remains.
- Phase 4 locally verified; publication pending.

Next milestone: Phase 5 — Ollama integration, structured AI triage
recommendations, human review and manual fallback.
