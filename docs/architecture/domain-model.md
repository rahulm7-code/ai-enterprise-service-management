# ServiceFlow AI — V1 Domain Model and Data Dictionary

| Item | Value |
| --- | --- |
| Document | SD-001 |
| Version | 0.1 — proposed logical design |
| Baseline | [Business requirements](../business/business-requirements.md) (BR-001 v0.1) |
| Date | 2026-12-22 |

This document translates the proposed V1 requirements into a relational model and retrieval index. It is a design artifact, not a claim that the database or business workflows have already been implemented.

## 1. Design principles

1. SQL Server is the transactional system of record for identities, incidents, policies, knowledge approval, recommendations and audit evidence.
2. Qdrant is a derived semantic search index. It never determines official knowledge approval or access authorization.
3. AI output is stored as a recommendation, separate from official incident state and human decisions.
4. Business policy versions and resolution history remain reproducible. Changes to official fields and their audit event commit in the same SQL transaction.
5. Deliver the database incrementally using Alembic migrations. Do not create every future V2 table before it is required.

## 2. Logical entity relationship diagram

The diagram shows principal relationships; the field dictionary below is authoritative for attributes and constraints. Mermaid is intentionally embedded so the diagram remains editable in GitHub.

```mermaid
erDiagram
    USERS ||--o{ INCIDENTS : requests
    SUPPORT_TEAMS o|--o{ INCIDENTS : assigned_to
    POLICY_VERSIONS ||--o{ INCIDENTS : governs
    POLICY_VERSIONS ||--|{ PRIORITY_RULES : defines
    POLICY_VERSIONS ||--|{ ROUTING_RULES : defines
    POLICY_VERSIONS ||--|{ SLA_TARGETS : defines
    SUPPORT_TEAMS ||--o{ ROUTING_RULES : suggests
    INCIDENTS ||--o{ INCIDENT_COMMENTS : contains
    USERS ||--o{ INCIDENT_COMMENTS : authors
    INCIDENTS ||--o{ INCIDENT_RESOLUTIONS : records
    USERS ||--o{ INCIDENT_RESOLUTIONS : resolves
    KNOWLEDGE_ARTICLES ||--|{ KNOWLEDGE_ARTICLE_VERSIONS : versions
    USERS ||--o{ KNOWLEDGE_ARTICLE_VERSIONS : authors
    USERS o|--o{ KNOWLEDGE_ARTICLE_VERSIONS : approves
    INCIDENTS ||--o{ AI_RUNS : triggers
    USERS ||--o{ AI_RUNS : requests
    AI_RUNS ||--o| AI_RECOMMENDATIONS : produces
    AI_RUNS ||--o{ AI_RUN_SOURCES : retrieves
    KNOWLEDGE_ARTICLE_VERSIONS ||--o{ AI_RUN_SOURCES : supports
    AI_RECOMMENDATIONS ||--o| AI_REVIEWS : receives
    USERS ||--o{ AI_REVIEWS : decides
    INCIDENTS o|--o{ AUDIT_EVENTS : contextualizes
    USERS o|--o{ AUDIT_EVENTS : acts
```

### Data boundary

| Store | Data | Ownership and lifecycle |
| --- | --- | --- |
| SQL Server | All business entities below | Authoritative, transactional, constrained, migrated |
| Qdrant | Vectors and minimal metadata linking to approved knowledge versions | Rebuildable; may lag SQL; never grants permission |
| Ollama | Local generation and embedding inference | No authority to update business records |

## 3. Data conventions

- Proposed database name: `ServiceFlowAI`. Reuse the local SQL Server Express instance but do not reuse databases from Projects 1–4.
- Surrogate primary keys: `BIGINT IDENTITY`; stable business codes use bounded `VARCHAR`; human-authored text uses `NVARCHAR`.
- UTC time values: `DATETIME2(3)`. The API will serialize UTC timestamps explicitly with a timezone indicator.
- All foreign keys are non-null unless stated. Business records are not cascade-deleted. Deactivate users/teams; retire knowledge; close incidents.
- Use named CHECK, UNIQUE and FK constraints for local invariants. Cross-table rules, access checks and state transitions belong in transaction services and their tests.
- JSON payloads: `NVARCHAR(MAX)` with an ISJSON check when present; validate specific schemas in Pydantic. Do not place critical policy fields solely in JSON.
- `incidents.version_no` is an integer optimistic-concurrency token, incremented on meaningful changes (including requester clarifications). Services reject an outdated update rather than silently overwrite someone else's change.

## 4. Identity and policy entities

| Table | Columns (logical type / meaning) | Integrity rules |
| --- | --- | --- |
| users | user_id BIGINT PK; email NVARCHAR(254); display_name NVARCHAR(120); password_hash NVARCHAR(512); role VARCHAR(20); is_active BIT; created_at UTC | Unique normalized email; role EMPLOYEE, ANALYST or MANAGER; only password hashes are stored |
| support_teams | team_id BIGINT PK; team_code VARCHAR(40); name NVARCHAR(120); is_active BIT | Unique code; seed the four initial teams |
| policy_versions | policy_version_id BIGINT PK; version_no INT; status VARCHAR(12); published_at UTC nullable; description NVARCHAR(500) | Unique version number; status DRAFT, ACTIVE or RETIRED; one active version; published rule sets are immutable |
| priority_rules | priority_rule_id BIGINT PK; policy_version_id FK; impact VARCHAR(10); urgency VARCHAR(10); priority VARCHAR(2) | Unique (policy_version_id, impact, urgency); 3 x 3 known combinations; values HIGH/MEDIUM/LOW and P1–P4 |
| routing_rules | routing_rule_id BIGINT PK; policy_version_id FK; category VARCHAR(30); suggested_team_id FK | Unique (policy_version_id, category); four category values; only active teams can receive new assignments |
| sla_targets | sla_target_id BIGINT PK; policy_version_id FK; priority VARCHAR(2); resolution_hours INT | Unique (policy_version_id, priority); positive elapsed hours; V1 values 4, 8, 24, 48 |

Seed Policy Version 1 from BR-001; no administrative policy editing UI is required for V1. A later policy version may be prepared and activated through an authorized, audited operation. Existing tickets retain their original policy version unless a deliberate migration is implemented. Priority changes under the same policy recalculate the due time using the original creation timestamp.

V1 uses one role per user. Analysts work in the shared synthetic support queue; employees may access only their own tickets. Team membership and an entitlements join table are extensions, not assumed V1 functionality.

## 5. Incident management entities

### incidents

| Field | Type | Purpose / constraints |
| --- | --- | --- |
| incident_id | BIGINT PK | Immutable identifier; public incident reference such as INC-00000001 is formatted from this ID |
| requester_id | BIGINT FK users | Employee who created the ticket |
| subject | NVARCHAR(200) | Required nonblank incident subject |
| description | NVARCHAR(MAX) | Reported symptoms; validate length in application |
| status | VARCHAR(15) | NEW, ASSIGNED, IN_PROGRESS, RESOLVED, CLOSED |
| category | VARCHAR(30), nullable | Official category confirmed by authorized analyst, not AI output |
| assigned_team_id | BIGINT FK support_teams, nullable | Official assignment; no automatic privileged action by model |
| reported_impact, reported_urgency | VARCHAR(10) each | HIGH, MEDIUM, LOW or UNKNOWN; original reported values |
| verified_impact, verified_urgency | VARCHAR(10) each, nullable | Analyst-confirmed inputs; known values only |
| priority | VARCHAR(2) | P1–P4; P3 is provisional until verified inputs and policy calculation |
| priority_review_required | BIT | True until official impact and urgency are confirmed |
| policy_version_id | BIGINT FK policy_versions | Policy governing the recorded priority, routing suggestion and SLA target |
| resolution_due_at | UTC | Creation timestamp + policy elapsed target; provisional while priority review is required |
| resolved_at | UTC, nullable | Time of current resolution; cleared on reopen; prior resolutions retained below |
| closed_at | UTC, nullable | Manager-controlled terminal closure |
| related_incident_id | BIGINT self-FK, nullable | Optional link to a prior closed incident for recurrence; no automatic reopening of CLOSED |
| version_no | INT | Optimistic concurrency, initial value 1 |
| created_at, updated_at | UTC | Server-controlled timestamps |

For a newly created incident, category and team may be absent, and the initial displayed priority/due time are provisional. Assignment requires a valid official category, confirmed impact/urgency, official priority and active team. The service enforces the state machine from BR-001; SQL constraints can additionally enforce within-row status and timestamp invariants.

### incident_comments and incident_resolutions

| Table | Columns | Rules |
| --- | --- | --- |
| incident_comments | comment_id BIGINT PK; incident_id FK; author_id FK users; comment_kind VARCHAR(20); body NVARCHAR(MAX); created_at UTC | Append-only clarification or investigation record; kind COMMENT or REOPEN_REQUEST; requesters may request reopening while RESOLVED, not change status |
| incident_resolutions | resolution_id BIGINT PK; incident_id FK; resolved_by FK users; summary NVARCHAR(MAX); root_cause_status VARCHAR(15); root_cause NVARCHAR(MAX) nullable; evidence NVARCHAR(MAX) nullable; resolved_at UTC | Append-only per resolution cycle; root_cause_status UNCONFIRMED or CONFIRMED; CONFIRMED requires a nonblank cause and evidence; analyst resolves; no model-confirmed root cause |

Reopening does not overwrite prior resolution records. The incident returns to IN_PROGRESS; a later resolution produces a new record and official timestamp. A manager closes only a currently resolved incident.

## 6. Knowledge management entities

| Table | Columns | Rules |
| --- | --- | --- |
| knowledge_articles | article_id BIGINT PK; article_code VARCHAR(40); created_at UTC; created_by FK users | Stable article identity; unique article code |
| knowledge_article_versions | article_version_id BIGINT PK; article_id FK; version_no INT; title NVARCHAR(200); body NVARCHAR(MAX); status VARCHAR(10); created_by FK users; created_at UTC; approved_by FK users nullable; approved_at UTC nullable; retired_at UTC nullable; index_status VARCHAR(12); indexed_at UTC nullable; embedding_model_id VARCHAR(128) nullable; chunker_version VARCHAR(40) nullable; chunk_count INT nullable | Unique (article_id, version_no); DRAFT, APPROVED, RETIRED; at most one APPROVED version per article; approval by manager other than author; approved content immutable; rejected draft remains draft with auditable reason |

Index states are NOT_INDEXED, PENDING, READY, FAILED and STALE. A draft is not searchable as approved content. A newly approved version becomes PENDING until its vectors are verified. Retire the previous approved version in the same SQL transaction that approves the new version. A filtered unique index (article_id where status = APPROVED) is a secondary data integrity guard.

V1 knowledge is support-internal: only authorized analysts/managers may request retrieval or read full content. Employees do not directly receive internal troubleshooting knowledge. A later article-level access model can extend this boundary; V1 must nevertheless enforce its role boundary on the backend.

### Qdrant collection contract

| Attribute | Proposed V1 value |
| --- | --- |
| Collection | `serviceflow_knowledge_v1` |
| Vector size and metric | 768, cosine |
| Embedding model | `nomic-embed-text:v1.5` (provisional, verified dimensions); track exact model identity |
| Point ID | Deterministic UUID derived from article_version_id, chunk ordinal, model identity and chunker version |
| Payload | article_id, article_version_id, chunk_ordinal, article_status, visibility, embedding_model_id, chunker_version, chunk_hash |
| Source of evidence text | Immutable SQL knowledge version and deterministic chunk boundaries |

Do not duplicate business records or store unnecessary secrets in vector payloads. Preserve chunk ordinal and hash for provenance. Do not assume that a Qdrant metadata filter alone proves access control.

### Consistency and failure recovery

1. Approve or retire article versions in an atomic SQL transaction, marking indexing work pending or stale.
2. Perform embedding generation and upsert outside that transaction. Stable point IDs make retries idempotent.
3. Mark READY only after confirming the intended complete set of chunks. Record safe failure status and retry through an explicit reindex operation in V1.
4. At retrieval, filter Qdrant candidates by approved status and internal visibility; re-check their version, approval, current-index status and caller authorization against SQL before constructing the LLM context.
5. If a candidate was retired, its vector is stale, or the SQL check fails, exclude it. If evidence becomes insufficient, abstain. A cleanup/reindex mechanism removes stale vectors without deleting historical SQL records.

This deliberately avoids assuming a distributed transaction between SQL Server and Qdrant. V2 can introduce an outbox and worker after V1 behavior is demonstrated.

## 7. AI execution and governance entities

| Table | Columns | Rules |
| --- | --- | --- |
| ai_runs | ai_run_id BIGINT PK; incident_id FK; requested_by FK users; purpose VARCHAR(12); incident_version_at_request INT; model_name VARCHAR(100); model_id VARCHAR(128); prompt_version VARCHAR(40); status VARCHAR(15); validation_outcome VARCHAR(20) nullable; started_at UTC; completed_at UTC nullable; latency_ms INT nullable; error_code VARCHAR(50) nullable | Purpose TRIAGE or RAG; status STARTED, SUCCEEDED, FAILED or ABSTAINED; preserve sanitized diagnostics and actual model identity |
| ai_recommendations | recommendation_id BIGINT PK; ai_run_id FK unique; schema_version VARCHAR(40); output_json NVARCHAR(MAX); created_at UTC | Only validated structured proposals; not an authoritative incident update; immutable original output |
| ai_run_sources | source_id BIGINT PK; ai_run_id FK; article_version_id FK; chunk_ordinal INT; chunk_hash VARCHAR(128); chunker_version VARCHAR(40); rank INT; similarity_score FLOAT | Record source chunks actually selected for context with score and provenance; unique (ai_run_id, rank); no fabricated citation IDs |
| ai_reviews | review_id BIGINT PK; recommendation_id FK unique; reviewed_by FK users; decision VARCHAR(10); reason NVARCHAR(1000) nullable; applied_fields_json NVARCHAR(MAX) nullable; reviewed_at UTC | ACCEPT, EDIT, REJECT; reason mandatory for edit/reject; one terminal review per recommendation; approval references original run |

Successful TRIAGE recommendations can contain a proposed category and summary; RAG recommendations contain evidence references and an investigation suggestion or abstention. Output shapes are specified in API/AI contracts later. Do not record an invented confidence score as a calibrated probability.

An authorized analyst may confirm or edit a recommended category, then explicitly assign the ticket using deterministic routing policy and permitted actions. Acceptance of RAG guidance does not execute a command, grant rights, set an official root cause or transition the incident. Reject stale triage applications if the recorded incident version no longer matches the current version. If incident facts change, create a new run rather than mutate the original recommendation.

## 8. Audit events

| Field | Type | Purpose |
| --- | --- | --- |
| audit_event_id | BIGINT PK | Sequence of recorded events |
| occurred_at | UTC | Application-generated timestamp |
| actor_type | VARCHAR(10) | USER or SYSTEM |
| actor_user_id | BIGINT FK users, nullable | Required for USER, null for system-generated event |
| incident_id | BIGINT FK incidents, nullable | Links case-specific activity to its timeline |
| entity_type | VARCHAR(40) | Controlled event entity type, e.g. INCIDENT, KNOWLEDGE_VERSION, AI_RUN |
| entity_id | BIGINT | Identifier of affected entity; polymorphic reference checked by service |
| action | VARCHAR(60) | Controlled event name, e.g. INCIDENT_CREATED, PRIORITY_CHANGED, KNOWLEDGE_APPROVED, AI_REVIEWED |
| correlation_id | UNIQUEIDENTIFIER | Associate events from a request or workflow |
| details_json | NVARCHAR(MAX), nullable | Minimal redacted facts, before/after codes, policy/model IDs, reason references |

Use one audit stream rather than duplicating the same status change in multiple history tables. Resolutions and AI reviews remain dedicated immutable business records; the audit stream references those records and records the event. Incident timelines are queried through the incident_id index.

Write material business changes and their audit events in the same SQL transaction. An unexpected inference failure can be captured in the ai_runs record and a corresponding audit event without blocking manual operation. Do not log passwords, tokens, full raw model prompts, secrets or unnecessary personal data. No public update/delete API for audit events; this is application-enforced append-only behavior, not a claim of tamper-proof production storage.

## 9. Validation, indexes and concurrency

### Suggested indexes

- users: unique normalized email.
- incidents: (requester_id, created_at), (status, priority, created_at), (assigned_team_id, status), and (resolution_due_at, status) for operational filtering.
- incident_comments: (incident_id, created_at).
- incident_resolutions: (incident_id, resolved_at).
- knowledge_article_versions: unique (article_id, version_no) and filtered unique active approval.
- ai_runs: (incident_id, started_at); ai_recommendations and ai_reviews use their unique parent keys.
- audit_events: (incident_id, occurred_at), (entity_type, entity_id, occurred_at), (correlation_id).

Keep database transactions short. LLM and embedding requests occur outside a business transaction; store the observed incident version prior to inference, and check it again before applying a review. Use conditional updates or the equivalent optimistic concurrency mechanism. Return an explicit conflict response when a concurrent change prevents the requested update. Never hold a database transaction open while waiting for an AI model.

All operations enforce permissions on the server, including reads by identifier. The application layer owns policy and cross-table transitions; database constraints prevent invalid codes and orphan records but do not by themselves authorize a user.

## 10. Migration and implementation sequence

| Increment | Tables / change | Verification |
| --- | --- | --- |
| Phase 3.1 | Establish database and Alembic history; users, support_teams, policy_versions, priority_rules, routing_rules, sla_targets | Migration apply/rollback in disposable development DB; seed idempotency and constraints |
| Phase 3.2 | incidents, incident_comments, incident_resolutions, audit_events | FK and CHECK tests; synthetic user ownership; valid and invalid lifecycle transactions |
| Phase 4 | Activate complete deterministic priority/routing and elapsed target services against seeded policy | Matrix, unknown inputs, recalculation, invalid transitions, stale updates |
| Phase 5 | ai_runs, ai_recommendations, ai_reviews | Actual inference, schema validation, timeout/fallback, review and stale recommendation tests |
| Phase 6 | knowledge_articles, knowledge_article_versions, ai_run_sources and Qdrant collection | Approval/versioning, idempotent reindex, metadata and SQL authorization filters, citation/abstention |
| Phase 7+ | Expand security and evaluation evidence; V2 scheduled SLA and action/workflow entities introduced separately | Requirements traceability and regression suite |

Phase 3 may create and seed the policy tables early because incidents need a reproducible initial target. Full rule execution and UI workflow validation follow in Phase 4. No database creation or migration has been executed as part of this design document.

## 11. Decisions to review before implementation

- Single fictional organization with three roles; no multi-tenant or enterprise SSO model in V1.
- One shared analyst queue, four support teams, one current approved knowledge version and one terminal review per AI recommendation.
- Prior resolution records remain immutable; CLOSED is terminal in V1.
- SQL Server retains policy versions. V1 has seeded policies rather than a policy administration interface.
- Existing BR-001 SLA and taxonomy values remain provisional until confirmed; changing a matrix or taxonomy requires a new policy version, not editing historical rules.
- The exact SQL names, migration revision layout, endpoint paths, token settings and bounded request schemas will be established in the next technical design increment.
