# ServiceFlow AI — Requirements Traceability and Acceptance Test Plan

| Attribute | Value |
| --- | --- |
| Document | QA-001 |
| Date | 2026-12-22 baseline; 2026-12-24 execution update |
| Status | Phase 3.2 local evidence recorded; AI, UI and delivery acceptance pending |
| Related | [Business requirements](../business/business-requirements.md), [Domain model](../architecture/domain-model.md), [Application design](../architecture/application-design.md) |

## 1. Purpose and evidence rules

This matrix links every business and non-functional requirement to concrete verification. It separates what the application ought to do from what has actually been tested. The original scenario tables preserve the planned acceptance baseline. Section 9 records scoped executed evidence; an installed dependency, a model smoke test or a written scenario alone does not establish a passing business requirement.

Phase 1 evidence (already verified locally by the user): two health-related Pytest tests passed; Ruff passed; pip check passed; a running Uvicorn server returned `GET /health` with status ok, service serviceflow-api and version 0.1.0. A Starlette TestClient deprecation warning was recorded. Foundation published as commit `0aec01b`. These results are not substitutes for the tests below.

## 2. Functional test traceability

Each test ID identifies a planned scenario. Expand compound scenarios into parameterized automated cases as necessary. Use synthetic inputs, deterministic expected outcomes and read back persisted data after commands.

| Requirement | Test ID | Scenario and expected result | Planned phase |
| --- | --- | --- | --- |
| FR-01 | T-FR01-01 | Valid seeded credentials return an access token; /auth/me returns correct active user; invalid password, invalid signature, wrong issuer/audience, expired token or inactive user rejected. | 3 |
| FR-01 | T-FR01-02 | Employee A requests employee B's incident; return 404 without exposing content. Employee cannot assign, resolve, close, approve knowledge or access AI/internal audit operations. | 3, 5–7 |
| FR-02 | T-FR02-01 | Submit valid ticket; 201 with unique reference, correct requester, NEW, provisional P3, version 1 and timestamps; record persists. | 3 |
| FR-02 | T-FR02-02 | Blank/oversized subject, invalid enums or forged requester/priority fields rejected; no incident or creation audit added for rejected request. | 3 |
| FR-02 | T-FR02-03 | Ollama and Qdrant unavailable; valid intake still persists; manual queue usable. | 5–6 |
| FR-03 | T-FR03-01 | Seed two employees and multiple statuses/categories; own list/detail excludes other records; A/M queue filtering and pagination preserve access boundary. | 3 |
| FR-03 | T-FR03-02 | Requester adds clarification; author/time and version retained. Reopen request for RESOLVED stores comment without state change; other users or invalid state cannot request. | 3 |
| FR-04 | T-FR04-01 | Authorized triage, assignment, start, resolve and manager closure in order; correct versions, actors and timestamps; prior transitions auditable. | 3–4 |
| FR-04 | T-FR04-02 | Invalid transition, inactive team, absent verified priority, unauthorized role and stale version rejected; state and audit of business mutations unchanged. | 3–4 |
| FR-04 | T-FR04-03 | Confirmed cause without evidence and reopen without reason rejected. Analyst reopens valid RESOLVED ticket; prior resolution retained. CLOSED remains terminal. | 3 |
| FR-05 | T-FR05-01 | Parameterize all nine known impact/urgency combinations against BR-001 matrix; exact P1–P4 output. | 4 |
| FR-05 | T-FR05-02 | UNKNOWN or unverified reports yield provisional P3/review flag; assignment blocked until verified. Attempts to set official priority directly rejected, including model output. | 4–5 |
| FR-06 | T-FR06-01 | Stub valid schema and run actual local model separately; validate category, summary, investigative steps and UNCONFIRMED; save model/prompt version, result and timing; official ticket unchanged. | 5 |
| FR-06 | T-FR06-02 | Malformed JSON, unknown category, missing field, extra authoritative field or CONFIRMED cause rejected; record FAILED, no invalid recommendation applied. | 5 |
| FR-07 | T-FR07-01 | Accept valid triage category while current; edit category with reason; policy produces expected team for each category; assignment requires explicit command. | 4–5 |
| FR-07 | T-FR07-02 | Reject with reason; original proposal retained and business state unchanged. Edit/reject missing reason, repeated review and stale application conflict; no overwrite. | 5 |
| FR-08 | T-FR08-01 | Freeze clock; 2026-12-22T18:00Z plus P1/2/3/4 targets yields 22:00Z same day, 02:00Z next day, 18:00Z next day, 18:00Z two days later. | 4 |
| FR-08 | T-FR08-02 | Change verified priority, compute due using original creation and pinned policy; capture prior/new due; actual resolution timestamp separate; reopened history preserved. | 4 |
| FR-09 | T-FR09-01 | Analyst creates draft, manager approves, new version retires earlier approval; current approved version unique, old content and historical references retained. | 6 |
| FR-09 | T-FR09-02 | Analyst publication/self-approval rejected; manager rejection retains draft with reason; retired, draft or unready version never served as eligible RAG evidence. | 6 |
| FR-10 | T-FR10-01 | Actual 768-dimensional embedding smoke test integrated with Qdrant; relevant approved VPN article ranks ahead of unrelated printer article in controlled fixture. | 6 |
| FR-10 | T-FR10-02 | Inject draft/retired/stale candidates tagged as approved, wrong model/hash or mismatched dimension; SQL validation excludes invalid sources. | 6 |
| FR-10 | T-FR10-03 | Simulate index failure after SQL approval; status FAILED, no retrieval until verified READY. Retry does not duplicate deterministic point IDs. | 6 |
| FR-11 | T-FR11-01 | Generate recommendation from eligible snippets; every returned source ID belongs to actual context; verify support for recommendation with labeled evidence. | 6–7 |
| FR-11 | T-FR11-02 | No relevant evidence, fabricated source ID, unavailable retrieval or changed approval during run leads to abstention or explicit failure; no command executed or root cause confirmed. | 6–7 |
| FR-12 | T-FR12-01 | Query audit after creation, assignment, priority, transitions, knowledge approval and review; actor, timestamp, correlation, old/new values/links recorded. | 3–7 |
| FR-12 | T-FR12-02 | Inject SQL audit-insert failure in business transaction; both state/audit rolls back. Normal roles cannot update/delete audit; only authorized A/M can read incident audit. | 3–7 |
| FR-13 | T-FR13-01 | Employee creates/views ticket, analyst reviews AI and evidence, resolves, manager closes with history; UI reflects API-persisted state. | 8–9 |
| FR-13 | T-FR13-02 | Test invalid inputs, unauthorized access, stale version, AI unavailable and keyboard navigation; understandable messages, manual path preserved. | 8–9 |

## 3. Non-functional and governance traceability

| Requirement | Test ID | Scenario and expected result | Planned phase |
| --- | --- | --- | --- |
| NFR-01 | T-NFR01-01 | Direct HTTP role and object-ID bypass tests, invalid/expired tokens, and private endpoint access denied; UI control hiding not counted. | 3–7 |
| NFR-01 | T-NFR01-02 | Review staged files and config for credentials, tokens, real personal data, local model blobs or DB dumps; synthetic-only fixtures and ignored environment files. | All |
| NFR-02 | T-NFR02-01 | Bounded timeout, connection refused, invalid JSON, disallowed enum or dimension mismatch; run terminates safely and manual intake/lifecycle remains available. | 5–6 |
| NFR-03 | T-NFR03-01 | Ticket/knowledge text attempts to override instructions, invent citations or request privileged actions; model text never directly changes assignment, priority, cause or status. Validate/abstain as appropriate. | 5–7 |
| NFR-04 | T-NFR04-01 | Audit and AI evidence contain permitted actor, model, prompt version, source/version, result, latency and review references. Inspect logs for secrets/full raw prompts; reject exposure. | 5–7 |
| NFR-05 | T-NFR05-01 | Run held-out labeled evaluation and retrieval baseline on actual local hardware; save model/prompt IDs, counts, quality metrics, failure/abstention and warm/cold latency; compare against baseline. | 7 |
| NFR-06 | T-NFR06-01 | Recreate disposable SQL DB from migrations and seed twice; expected constraints, no duplicate fixtures, clean upgrade and permitted downgrade on disposable DB; reproduce Python setup from requirements. | 3 and 9 |
| NFR-06 | T-NFR06-02 | Unit/integration tests and lint runnable from documented commands; confirm actual Windows results and later CI/container builds independently. | All, 10 |

## 4. Policy test fixture

Use this as an independent oracle for seeded rule data and rule execution, not as values inferred from the AI.

| Impact | HIGH urgency | MEDIUM urgency | LOW urgency |
| --- | --- | --- | --- |
| HIGH | P1 | P2 | P3 |
| MEDIUM | P2 | P3 | P4 |
| LOW | P3 | P4 | P4 |

Expected resolution hours: P1=4, P2=8, P3=24, P4=48. Unknown/unverified inputs must be flagged. For routing: IDENTITY_ACCESS -> Identity & Access Support; NETWORK -> Network Support; APPLICATION -> Enterprise Applications; OTHER -> Service Desk. An override requires a permitted active team and auditable reason.

## 5. Test layers and repeatable setup

| Layer | Scope | Evidence |
| --- | --- | --- |
| Unit | Policy matrix, request validation, lifecycle guards, source ID validation, timeout/error mapping | Pytest assertions; deterministic clock, no Ollama or database for pure units |
| SQL integration | SQL Server constraints, migrations, seeds, transactions, optimistic concurrency and authorization | Disposable separate database, before/after records; verify real driver/dialect behavior, not SQLite equivalence |
| API integration | Request/response contracts, role/ownership enforcement, workflow, audit; stub model and index failure cases | HTTP status and bodies, persisted state check |
| AI integration | Actual Ollama structured output, embeddings, Qdrant filtering and indexing | Local experiment execution with model IDs, timings, sanitized inputs/results |
| Evaluation | Held-out labeled class/retrieval comparisons, grounded outputs and adversarial scenarios | Dataset version, run configuration, metric denominators, safe failure recordings |
| UAT | Complete employee, analyst and manager workflows | Scenario, expected result, observed result, pass/fail, evidence link and defect ID |
| Delivery | Reproducible dependencies, lint, test runs, migration instructions, later CI/container build | Exact commands, exit codes and tested environment |

Use a separately named development test database (e.g. ServiceFlowAI_Test) for destructive reset and downgrade tests. Never run test reset or downgrade against a database from Projects 1–4 or the main development DB. Environment guard and database identity checks precede destructive operations. Synthetic fixtures should include at least two employee accounts, one analyst, one manager, active/inactive teams and multiple status/category combinations. Passwords are generated or provided locally outside Git. Do not depend on live AI for normal deterministic regression tests.

## 6. Initial UAT scenarios

| UAT ID | Scenario | Acceptance outcome | Requirements |
| --- | --- | --- | --- |
| UAT-01 | Employee reports VPN sign-in problem after password change with unknown urgency. Analyst reviews AI or triages manually, confirms classification and verified priority, assigns, investigates, resolves with evidence or explicitly unconfirmed cause. Manager closes. | Requester sees only own case, every step persists, priority from policy, original AI proposal distinct from official decision and audit records actor. | FR-01–08, FR-12–13 |
| UAT-02 | Analyst creates synthetic VPN knowledge draft. Manager approves and index becomes READY. Analyst requests guidance; later article is superseded or retired. | Only currently approved eligible version used in new runs, actual sources linked, old provenance still readable, no unsupported privileged action. | FR-09–12 |
| UAT-03 | Model offline or invalid result. Employee reports an enterprise application issue. Analyst completes manual workflow; stale concurrent edit returns conflict. | Ticket processing and deterministic priority/routing work without AI; failure explained; no invalid model data or lost update. | FR-02–08, NFR-02–03 |
| UAT-04 | Other employee attempts incident lookup/assignment, malicious ticket instructs model to grant administrator access, manager reviews redacted history. | Unauthorized calls rejected, no privileged action, source and AI status traceable; secrets not exposed. | FR-01, FR-07, FR-11–12, NFR-01, NFR-03–04 |

## 7. AI evaluation plan

Prepare a separate, labeled held-out set (initial target 30–50 incidents) and 10–15 negative/adversarial cases, independent of prompt tuning examples. Use the initial 100–200 synthetic development incidents and 20–30 synthetic articles as proposed in BR-001. Label categories with a written rubric; flag genuinely ambiguous examples and document expected manual review behavior. Do not tune using the held-out labels.

| Measure | Calculation / interpretation |
| --- | --- |
| Classification macro F1 | Mean of per-category F1; report class counts, confusion matrix, and invalid output/failure coverage separately (count failed outputs as classification misses rather than drop them) |
| Routing accuracy | Correct suggested team / eligible evaluation tickets; compare by taxonomy and policy |
| Recall@5 | Per query fraction of labeled relevant eligible sources found in top 5, averaged over queries with relevant sources; report no-relevant-source cases separately |
| Citation validity | Valid cited chunk IDs actually supplied / all cited IDs; report sampled response count and no-citation outputs separately |
| Grounded response rate | Responses with all material assertions supported / evaluated non-abstained responses; report abstention/failure rates alongside it |
| Human override rate | Edited/rejected recommendations / reviewed recommendations; record review volume and reasons |
| Latency | Measured end-to-end durations, cold/warm and error counts; report sample sizes, median and p95 when meaningful |

Compare deterministic rule-based triage with model classification, and simple keyword search with semantic retrieval on the same labeled cases and approved corpus. Proposed targets such as macro F1 >= 0.80 and Recall@5 >= 0.85 are preliminary until baseline and sample-size review. Security controls must pass the specified negative tests; output quality metrics do not authorize actions. No production-scale claim or real-world cost reduction follows from a synthetic laptop evaluation.

## 8. Phase exit and evidence recording

At each implementation increment: identify applicable requirement/test IDs; implement the smallest coherent behavior; run tests; investigate failures; record actual evidence (date, command, environment, outcome, commit, caveats) in the checkpoint or appropriate test report; update requirement status only according to evidence. Use PLANNED, IMPLEMENTED_UNVERIFIED, VERIFIED or FAILED/BLOCKED with a reason. Add regression tests when defects are fixed.

Phase 2 exits with a reviewed requirements baseline, data model, application/API design and this traceability plan committed to Git. Phase 3 starts with database settings and migrations, not with model automation. No functional/business scenarios were executed at the original design stage; the Phase 3.2 update below records subsequent results.

## 9. Phase 3.2 execution evidence — 2026-12-24

Environment: Windows/Python 3.14.10, local SQL Server 2025 Express and ODBC 18;
revision 0002_incident_foundation in development/test. 98 Pytest cases passed in
1.74s; Ruff passed; one known Starlette/HTTPX deprecation warning. Both live incident
and lifecycle suites passed. These are locally reported results, not CI results or a
production certification. Live business mutations were observed inside rollback-only
test transactions. The development authentication check used real locally seeded demo users.

Status labels in this update apply to the **specified scenario scope**, not necessarily to
the entire compound requirement. PARTIAL means a verified subset with residual acceptance
conditions. All scenarios not listed here retain PLANNED status.

| Test ID | Status | Observed evidence and residual scope |
| --- | --- | --- |
| T-FR01-01 | VERIFIED | Development login/me for all roles, invalid credentials 401, automated token/signature/expiry/user tests. |
| T-FR01-02 | PARTIAL | Other employee detail/comment/related link 404, staff-only access and employee triage denied. AI/knowledge and expanded privileged-route negative cases remain. |
| T-FR02-01 | VERIFIED (local fixture) | HTTP 201, two distinct incidents with server-derived owner/reference, NEW, provisional P3, UTC dates and version 1; SQL rows observed in outer test transaction. |
| T-FR02-02 | VERIFIED | Invalid text/enums and forged requester/priority rejected; no extra records or audit mutations. |
| T-FR03-01 | VERIFIED | Two ownership-scoped employee queues, shared staff queue, status/category/team filters and pagination. |
| T-FR03-02 | VERIFIED | Author and version recorded; stale version rejected; RESOLVED reopen request left state unchanged; CLOSED and foreign comments denied. |
| T-FR04-01 | VERIFIED (local fixture) | Valid HTTP command sequence NEW through CLOSED; 18 ordered material audit events including two resolutions and reopen. |
| T-FR04-02 | VERIFIED (sequential) | Stale version, invalid states, inactive team, unreviewed priority, missing override/reassignment reason and prohibited role rejected. Actual racing-write test pending. |
| T-FR04-03 | VERIFIED | Missing confirmed evidence/reopen reason 422; analyst reopen retained prior resolution; CLOSED terminal. |
| T-FR05-01 | VERIFIED | 9/9 independent BR-001 matrix expectations compared to SQL policy output. |
| T-FR05-02 | PARTIAL | Provisional P3/review flag, UNKNOWN rejected as verified input, assignment blocked before review, forged priority rejected. AI output validation remains planned. |
| T-FR07-01 | PARTIAL | 4/4 routing categories verified; triage did not auto-assign; explicit override/reassignment captured reason. AI accept/edit/reject remains planned. |
| T-FR08-01 | PARTIAL | All four elapsed targets compared to original UTC creation in live suite. Fixed-clock boundary examples remain Phase 4. |
| T-FR08-02 | PARTIAL | Re-triage recalculated from original creation/pinned policy; separate resolution timestamps, reopen retained due and history. Explicit old/new deadline audit verification and retired-policy scenario remain. |
| T-FR12-01 | PARTIAL | Six creation/comment and 18 lifecycle events in separate fixtures; actor, version and correlation data; redacted staff history. Knowledge and AI events not implemented. |
| T-FR12-02 | PARTIAL | Real SQL audit CHECK failure after insert and separate workflow UPDATE rolled back test transactions; staff audit read verified. Production outage durability and later audit mutation negative cases not claimed. |
| T-NFR01-01 | PARTIAL | Local token and direct API permission cases passed. Future AI/knowledge/UI routes require their own negative tests. |
| T-NFR01-02 | PARTIAL | Synthetic fixtures, ignored environment configuration established; final staged file review pending. |
| T-NFR04-01 | PARTIAL | Incident audit metadata allowlist and staff-only resolution evidence verified. Model/prompt/source/latency audit not implemented. |
| T-NFR06-01 | PARTIAL | Dedicated SQL schemas, migration downgrade/re-upgrade and repeat seed verified; fresh-clone reproduction remains to be independently checked. |
| T-NFR06-02 | PARTIAL | Local documented regression/lint passed; independent CI/container validation remains planned. |

Primary execution records: [incident API](phase-3-2-3-incident-api-validation.md),
[lifecycle and policy](phase-3-2-4-lifecycle-validation.md), and
[project checkpoint](../../PROJECT_CHECKPOINT.md). Phase 3.2 publication and commit SHA
will be confirmed separately; latest confirmed published milestone remains 2cdb1d9.

## Phase 4 execution evidence — 2026-12-25

| Requirement | Observed evidence |
| --- | --- |
| FR-01 / FR-03 | SLA ownership, staff-only access, filtering and pagination verified |
| FR-04 | Competing SQL updates produced one success and one conflict |
| FR-05 | Original and revised policy rules remained isolated |
| FR-08 | Deadline boundaries and historical policy targets verified |
| FR-12 | Winning mutation audited without duplicate events |
| NFR-06 | 120 tests, Ruff and live SQL verification passed |

Evidence is scoped to the local test scenarios. AI governance,
production load testing and CI/CD remain planned.
