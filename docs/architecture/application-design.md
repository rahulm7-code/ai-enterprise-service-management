# ServiceFlow AI — Application Architecture and API Contracts

| Attribute | Value |
| --- | --- |
| Document | TD-002 |
| Date | 2026-12-22 |
| Status | Proposed V1 design baseline |
| Related | [Business requirements](../business/business-requirements.md), [Domain model](domain-model.md), [Test traceability](../testing/requirements-traceability.md) |

Only the Phase 1 backend foundation and Phase 0 compatibility experiments have been verified. All business endpoints, schemas, security controls and integrations below are design targets, not implemented capabilities.

## 1. Architecture and responsibilities

Use a modular monolith with a React/TypeScript frontend and FastAPI backend. SQL Server Express holds authoritative records. Ollama supplies local generation and embeddings. Qdrant is a derived knowledge index, not a system of record.

```mermaid
flowchart LR
    U["Employee / Analyst / Manager"] --> UI["React + TypeScript"]
    UI -->|"REST + bearer token"| API["FastAPI: validation + authorization"]
    API --> S["Application services: lifecycle, policy, review"]
    S -->|"Transactions + audit"| SQL[("SQL Server Express")]
    S --> A["AI orchestration + output validation"]
    A -->|"Local HTTP"| O["Ollama: generation + embeddings"]
    A -->|"Retrieve candidates"| Q[("Qdrant: knowledge vectors")]
    A -->|"Recheck approval + retrieve source text"| SQL
```

| Component | Responsibility | Boundary |
| --- | --- | --- |
| React + TypeScript + Vite | Ticket forms, queue, review and manager screens | No direct database, vector or model access; UI visibility is not authorization |
| FastAPI + Pydantic | Typed API contracts, authentication dependency, request validation, error mapping | Reject invalid input; never accept client-supplied identity, priority or timestamps as authoritative |
| Application services | Ownership checks, state machine, policy calculations, approvals, audit | Only authorized services can change business state |
| SQLAlchemy + pyodbc + Alembic | Persistence, conditional updates and versioned migrations | Transactional SQL business records and audit; do not reuse databases from projects 1–4 |
| Ollama + httpx | Bounded HTTP model calls; schema-constrained proposals and embeddings | No database credentials, unrestricted tools or privileged side effects |
| Qdrant client | Embedded local persistent vector index initially | Only current, approved, authorized SQL knowledge passes retrieval checks |

The modular monolith is intentional: one backend deployment is sufficient for a single laptop and V1 workload. API adapters allow later separation if demonstrated needs justify it. Do not introduce a broker, distributed task system or microservices simply for portfolio breadth.

## 2. Incremental code organization

Preserve the existing `backend/app/main.py`, `backend/tests/test_health.py` and environment configuration. Add modules when their phase needs them; avoid empty scaffolding.

```text
backend/
  app/
    main.py                  # app composition and existing /health
    core/                    # settings, security, errors
    db/                      # SQLAlchemy engine and request-scoped sessions
    models/                  # relational model mappings
    schemas/                 # validated request/response models
    api/v1/                  # routers and authorization dependencies
    services/                # incidents, policies, knowledge, AI reviews
    integrations/            # Ollama and Qdrant adapters
  alembic/                   # incremental database revisions
  tests/                     # unit and integration tests
frontend/                    # introduced in UI phase
docs/                        # business, architecture, testing
```

Routes delegate to services. Services enforce workflow and object permissions; SQLAlchemy handles persistence and integrity. Synchronous database access and synchronous routes are the initial implementation choice; do not block an asynchronous event loop with pyodbc. Keep write transactions short and roll back on errors. Model generation and vector operations occur outside SQL write transactions. Inject settings, sessions, clocks and model adapters where tests need to control them.

## 3. API-wide conventions

- Keep the verified `GET /health` endpoint unchanged. Design a separate `GET /ready` for SQL readiness; model/vector degradation must not make manual ticket intake unavailable.
- Business endpoints start with `/api/v1`. Use JSON, UTC timestamps with explicit offset, numeric IDs and stable incident references.
- Use strict request schemas with bounded text and enums. Requester identity comes from the authenticated user. Server timestamps, role, status, policy-derived priority and assignment are controlled fields, not arbitrary update properties.
- Lists use `offset` (default 0), `limit` (default 25, max 100), a deterministic date/ID sort and permitted filters. Return items and paging metadata. Decide exact response shapes alongside schemas.
- Incident commands carry `expected_version`; service checks ownership and applies a conditional update. Increment version on each meaningful incident change. A stale update is a conflict, not last-write-wins.
- Each mutation writes its associated audit event in the same SQL transaction. Use a server-generated correlation ID for multi-event operations.
- POST creates return 201. Successful reads and commands return 200; validation/error results follow the conventions below. Commands expose explicit intentions rather than a generic unrestricted incident PATCH.
- API integration contracts evolve through generated OpenAPI as schemas are implemented. These tables are the initial design, not a claim that routes exist yet.

### Error conventions

| Status | Example code / behavior |
| --- | --- |
| 401 | AUTH_REQUIRED or INVALID_CREDENTIALS; generic authentication failure |
| 403 | FORBIDDEN; insufficient role |
| 404 | NOT_FOUND; include cases where an employee cannot see a requested incident |
| 409 | INVALID_TRANSITION, STALE_VERSION, REVIEW_ALREADY_RECORDED, KNOWLEDGE_STATE_CONFLICT |
| 422 | Invalid request data, invalid enum, missing required evidence or reason |
| 503 | CORE_UNAVAILABLE; authoritative database unavailable |
| 500 | INTERNAL_ERROR; generic response, redacted server diagnostic |

Proposed application error envelope:

```json
{
  "code": "STALE_VERSION",
  "message": "This incident has changed. Refresh it before submitting again.",
  "correlation_id": "a6e29818-8c01-4b14-a392-431ff865ebcd"
}
```

FastAPI schema validation may initially retain its native 422 form, documented in generated OpenAPI. Normalize deliberately if needed rather than assuming every error already follows this envelope.

## 4. Identity and authorization

V1 uses seeded demonstrator accounts: EMPLOYEE (E), ANALYST (A), MANAGER (M). This is local application authentication, not SSO or enterprise identity federation.

- Hash passwords with Argon2 through the selected password library. Seed using explicit local credentials supplied outside Git; never store plaintext passwords in SQL or example files.
- Login returns a short-lived signed JWT bearer access token (proposed 30 minutes, HS256 with a high-entropy environment secret, issuer, audience, subject and expiration). Explicitly allowlist the signing algorithm; validate signature and required claims, then check the current active user and role in SQL. Do not trust authorization claims from user input.
- Treat inactive/unknown users or invalid/expired tokens as unauthenticated. No refresh token or password reset workflow in V1; reauthenticate after expiry.
- Frontend keeps access tokens in memory; a page refresh may require signing in again. CORS is limited to the explicitly configured dev frontend origin. Bind development services to loopback and use only synthetic records. A real deployment requires HTTPS, stronger identity lifecycle and network/access controls.
- Retain the existing encrypted local SQL connection with a local-development certificate-trust exception only; do not weaken production certificate validation. Do not log connection strings, credentials or tokens.
- Employees can access only their own incidents; A/M share the synthetic queue. Enforce object ownership on each read and command, including comments, linked records and AI routes.

| Method and path (under /api/v1) | Role | Contract |
| --- | --- | --- |
| POST /auth/login | Public | Email/password; token, expiry and user summary. Never return password hash |
| GET /auth/me | E/A/M | Active user ID, display name and role |
| GET /support-teams | A/M | Active teams and stable codes for authorized assignment |

Security checks must have negative tests before enabling protected operations.

## 5. Incident API and business rules

| Method and path | Role | Request or response contract |
| --- | --- | --- |
| POST /incidents | E | Subject, description, reported impact/urgency, optional related closed incident owned by caller; creates NEW independently of AI |
| GET /incidents | E/A/M | Authorized list; status/category/team filters where appropriate; employee ownership enforced before filtering |
| GET /incidents/{id} | E/A/M | Authorized detail, comments, relevant resolution and version; employee-facing view excludes internal AI/audit and knowledge |
| POST /incidents/{id}/comments | E/A/M | Body, comment_kind, expected_version; requester REOPEN_REQUEST allowed only when RESOLVED; no direct lifecycle change |
| POST /incidents/{id}/triage | A | Official category, verified impact and urgency, expected_version; computes priority, due time, suggested team |
| POST /incidents/{id}/assignment | A/M | Active team ID, expected_version, reason for deviation from policy or reassignment; NEW to ASSIGNED or reassignment in active status |
| POST /incidents/{id}/start | A | expected_version; ASSIGNED to IN_PROGRESS |
| POST /incidents/{id}/resolve | A | Summary, root_cause_status, optional cause/evidence, expected_version; IN_PROGRESS to RESOLVED |
| POST /incidents/{id}/reopen | A | Reason and expected_version; RESOLVED to IN_PROGRESS; preserve prior resolution |
| POST /incidents/{id}/close | M | expected_version; RESOLVED to CLOSED |
| GET /incidents/{id}/audit | A/M | Paginated case audit, chronological event history and redacted details |

All paths in this and later endpoint tables are prefixed by `/api/v1`. Employee-facing comments must not contain internal investigation notes in V1; use the dedicated internal AI and audit views for those records. Closed incidents are read-only. Triage applies only to NEW/ASSIGNED/IN_PROGRESS incidents. Assignment requires a verified official priority, category and active team; manager reassignment cannot bypass these guards. Related incident links are validated without exposing another requester's records.

Example valid intake:

```json
{
  "subject": "VPN unavailable after password change",
  "description": "Employee reports a VPN sign-in failure after changing their password.",
  "reported_impact": "LOW",
  "reported_urgency": "UNKNOWN"
}
```

Example newly created incident (illustrative values, not a captured response):

```json
{
  "incident_id": 1,
  "incident_reference": "INC-00000001",
  "status": "NEW",
  "category": null,
  "assigned_team_id": null,
  "priority": "P3",
  "priority_review_required": true,
  "policy_version_id": 1,
  "created_at": "2026-12-22T18:00:00Z",
  "resolution_due_at": "2026-12-23T18:00:00Z",
  "version_no": 1
}
```

Every newly created incident is provisional until an analyst verifies impact and urgency, even when reported fields are known. Phase 4 uses the BR-001 nine-cell matrix, four routing rules and elapsed resolution targets. Recalculate using the original creation timestamp and recorded policy version, not a reset clock. Triage does not assign automatically; routing is a recommendation from the deterministic policy. Record policy and overrides in audit. A confirmed root cause requires investigation evidence, not an LLM assertion. Reopening creates a new resolution cycle without erasing history. No pause/resume, business calendars or scheduled escalations in V1.

## 6. AI triage and review API

| Method and path | Role | Contract |
| --- | --- | --- |
| POST /incidents/{id}/ai/triage | A | Create a TRIAGE run against observed incident version; bounded local inference |
| POST /incidents/{id}/ai/knowledge | A/M | Create a RAG run with authorized current incident context; optional investigation question |
| GET /incidents/{id}/ai/runs | A/M | Run history, validated proposals, source references and reviews |
| POST /ai/recommendations/{id}/review | A | ACCEPT, EDIT or REJECT; expected_version, reason required for edit/reject; allowed edited category for a triage review |

AI calls are explicitly requested, not a requirement for creation. Persist the run as STARTED, commit, call the model with an adapter timeout, then finalize the run and audit in a separate transaction. A completed call returns a run ID, status (SUCCEEDED, FAILED or ABSTAINED), and validated recommendation if present. A 201 for a recorded run is **not** proof the model succeeded. Record safe error codes on failure; manual triage remains accessible. On restart, an orphaned STARTED run may be marked failed after its deadline (no automatic replay in V1).

Proposed TRIAGE schema:

```json
{
  "category": "IDENTITY_ACCESS",
  "summary": "VPN sign-in failure following a password change",
  "root_cause_status": "UNCONFIRMED",
  "investigation_steps": [
    "Check the account status.",
    "Review authentication failure evidence.",
    "Verify whether the VPN client retains stale credentials."
  ]
}
```

Constrain category to the BR-001 taxonomy, require nonblank bounded summary, maximum three short investigative suggestions, and literal UNCONFIRMED for AI triage. Use structured model output and independently validate it. Reject invalid enums, unexpected fields and malformed JSON; do not parse arbitrary prose as an official decision. Initial model settings: qwen3:4b, temperature 0, 4096 context, non-thinking structured requests; validate actual behavior and token budget. Store exact model identity, prompt/schema version, timing and outcome. Do not collect or display hidden reasoning or fabricate calibrated confidence.

An ACCEPT or EDIT for TRIAGE may apply only the reviewed category in an active incident; it does not set verified impact, urgency, priority, team or resolution. A manual triage operation confirms remaining facts. Preserve the original proposal, reviewer, edited value/reason and audit. REJECT records the decision without modifying incident business fields. A stale recommendation cannot be applied: compare original run incident version and submitted expected_version with current SQL state. A new run is required after facts change. One terminal review per recommendation; duplicate review returns conflict.

RAG review is feedback only; ACCEPT/EDIT/REJECT records the human assessment, and EDIT records the reason without modifying the original AI output. It cannot execute an investigation or update any official fields.

## 7. Knowledge administration and retrieval

| Method and path | Role | Contract |
| --- | --- | --- |
| POST /knowledge/articles | A | Stable article code and first draft title/body |
| POST /knowledge/articles/{id}/versions | A | New draft version; preserve historical content |
| GET /knowledge/articles | A/M | List authorized articles and latest/current status |
| GET /knowledge/versions/{id} | A/M | Version detail, status and index state |
| POST /knowledge/versions/{id}/approve | M | DRAFT to APPROVED; reject self-approval; retire previous approved version atomically |
| POST /knowledge/versions/{id}/reject | M | Required reason; retain draft and review audit |
| POST /knowledge/versions/{id}/retire | M | Only currently approved version; reason and audit |
| POST /knowledge/versions/{id}/reindex | M | Retry current approved version safely; status/error reported |

Create draft versions rather than overwrite published content. Only the latest draft can be newly approved; rollback means creating a new draft from historical content. SQL uniqueness protects one approved version per article even during competing approvals. Indexing uses SQL PENDING then vector upsert then SQL READY or FAILED; an approval may succeed while indexing fails and is shown separately. Avoid holding SQL write locks during model calls.

RAG flow:

1. Verify caller and incident authorization; capture incident version and create run.
2. Generate query embedding using the same model and query/document conventions as the knowledge corpus. Validate the vector dimension (768) and finite values.
3. Query Qdrant with approved and internal visibility filters. Start with a small candidate count (e.g. top 10) and select up to five eligible chunks; tune empirically.
4. Recheck every candidate against SQL current approval, READY status, caller permission, model/chunker configuration and source hash. Retrieve authoritative text; do not trust stale payloads.
5. Construct bounded context using retrieved text as untrusted evidence, with numbered source IDs tied to persisted selected chunks.
6. Validate generated suggestions and source references. Reject references to any source not actually supplied. Recheck source eligibility before returning; on changed or insufficient evidence, abstain. Historical audit can reference sources that were eligible at run time and are later retired.
7. Return only advice and source references to authorized support users. Render text safely, not executable HTML or model-generated commands.

Illustrative RAG proposal:

```json
{
  "recommendation": "Review cached VPN credentials and account lockout evidence.",
  "source_ids": [17, 19],
  "limitations": "Cause has not been established."
}
```

Source IDs denote persisted chunks actually supplied to this run. A valid numeric ID alone does not prove factual grounding; evaluate whether the advice follows the linked source text. If no eligible supporting context survives, return ABSTAINED without presenting unsupported advice. Model or retrieval failures return explicit FAILED/manual investigation. No unrestricted tool calls, external remediation or access grants. Prompt templates will separate instructions from untrusted ticket and article text; this reduces risk but does not by itself eliminate prompt injection.

## 8. UI and deployment boundaries

| Role | Planned workflow views |
| --- | --- |
| Employee | Sign in, create ticket, own ticket list/detail, clarification and reopen request |
| Analyst | Shared queue, triage versus policy results, AI accept/edit/reject, approval status and knowledge evidence, investigation, resolution |
| Manager | Queue oversight, close/reassign, knowledge approval/index status, history and audit |

Use local Vite development server; API is the only application interface. Show loading, validation, stale data and model unavailable states; keep manual actions available. Use a responsive, original service-desk interface rather than copy a proprietary UI.

Initial setup: SQL Server on local SQLEXPRESS with separate ServiceFlowAI database, Python 3.14 virtual environment, local Ollama on loopback, Qdrant persistent embedded mode (one backend process during development), Node 24. Docker and CI are later verified milestones, not assumed; SQL Server access, WSL/container availability and model connectivity need environment-specific testing. The local model is not required for deterministic CI tests; adapters can be stubbed and actual-model integration tests run separately.

## 9. Implementation gates and decisions

- Phase 3.1: define settings and migrate/seed the identity and policy foundation; verify fresh disposable database migration/rollback and reproducible seed. No other portfolio database changes.
- Phase 3.2: implement protected incident CRUD (create/read only), explicit workflow commands and audit; verify valid and invalid transitions, object permissions and SQL transactions.
- Phase 4: implement full priority/routing/elapsed-time rules against versioned policy data.
- Phase 5: structured model adapter and review workflow, measured failure behavior.
- Phase 6: versioned knowledge, index lifecycle and evidence-grounded RAG.
- Phase 7: governance, adversarial and evaluation evidence; phases 8–9 UI and UAT; phase 10 deployment/CI.

The proposed auth duration, route names, pagination, draft versioning approach and local Qdrant mode are design decisions to validate during implementation. They are not commitments to a production security model or distributed architecture. Keep the business requirements and traceability matrix synchronized if these decisions change.
