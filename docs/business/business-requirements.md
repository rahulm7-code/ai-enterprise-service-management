# ServiceFlow AI — Business Requirements and V1 Acceptance Baseline

| Item | Value |
| --- | --- |
| Project | AI-Powered Enterprise Service Management & Intelligent Automation |
| Document | BR-001 |
| Version | 0.1 — proposed implementation baseline |
| Date | 2026-12-22 |
| Foundation evidence | Phase 1 published at commit `0aec01b` |

This is a fictional enterprise scenario for a portfolio application. Requirements and service targets are proposed design decisions, not statements about an actual employer or measured production outcomes.

## 1. Business problem and objectives

A centralized IT service desk supports employees using enterprise applications, identity services, and network infrastructure. Staff receive inconsistent incident descriptions, manually classify and route tickets, look up troubleshooting procedures, and track resolution commitments. Poor assignments, unsupported recommendations, and incomplete audit trails increase rework and reduce trust.

ServiceFlow AI will reduce repetitive triage work and help analysts locate relevant approved knowledge. It must not allow a probabilistic model to determine official business policy, confirm a root cause without evidence, grant permissions, or perform an unauthorized action.

| Objective | Intended business benefit | Evidence to collect |
| --- | --- | --- |
| BO-01 | Consistent ticket intake and triage | Validated ticket fields; category and routing evaluation |
| BO-02 | Faster discovery of approved troubleshooting knowledge | Retrieval Recall@5, grounding checks, simulated task time |
| BO-03 | Accountable prioritization and resolution | Rule tests, state transition history, SLA target consistency |
| BO-04 | Governed AI use and continuity during failure | Override history, negative authorization tests, outage scenarios |
| BO-05 | Reproducible enterprise application delivery | Automated tests, deployment instructions, documented limitations |

No efficiency improvement is claimed until an appropriate controlled experiment is conducted.

## 2. Release scope

### V1 — Functional enterprise application

- Incident intake, listing, assignment, permitted lifecycle transitions and resolution recording.
- Employee, service desk analyst and service manager roles.
- Deterministic priority and initial elapsed-time resolution targets.
- Structured LLM triage recommendations with validation and analyst review.
- Versioned, approved knowledge articles and permission-aware retrieval.
- RAG-based recommendations with evidence identifiers and abstention.
- Audit records for incidents, policy decisions, AI executions and human overrides.
- Functional React interface, REST API and initial automated evaluation.

### V2 — Enterprise automation and resilience

- Business-hour calendars, holidays, SLA pause/resume, scheduled monitoring and breach escalation.
- Controlled tool calling, simulated sensitive actions, explicit approval gates, idempotent execution and mock integration webhooks.
- Expanded knowledge and evaluation datasets, security tests, Docker Compose and CI/CD.
- Additional roles or finer-grained entitlements only if justified by requirements.

### Outside V1/V2

Production integrations, actual employee information, real infrastructure changes, enterprise SSO, multi-agent autonomy, full ITIL suite (change/problem management and CMDB), distributed queues, Kubernetes and cloud deployment. Further extensions will be evaluated after the core releases.

## 3. Stakeholders and permissions

| Role | Primary responsibilities | V1 permission boundary |
| --- | --- | --- |
| Employee (requester) | Report problems and track their own tickets | Create and view own incidents; add clarifications; request reopening while resolved; cannot assign, confirm a cause, publish knowledge or approve AI decisions |
| Service desk analyst | Triage, review recommendations and investigate | View authorized incident queue; assign within permitted teams; record investigation evidence; resolve or reopen; draft knowledge articles; cannot publish own draft or bypass rules |
| Service manager | Operational oversight and knowledge approval | View service queue; oversee reassignment, close resolved incidents, approve/reject or retire knowledge versions, review audit history; cannot silently alter policy history |
| System (application service) | Apply configured rules and record events | Has only application-authorized operations; LLM output is treated as input, never as authority |

For the first V1 demonstration, analysts may access the shared synthetic support queue; employees are restricted to their own tickets. Team-level restrictions, broader entitlement models and distinct specialist roles can be added after the baseline. All object-level authorization is enforced server-side; hiding controls in the UI alone is insufficient.

## 4. Incident process

### Current-state scenario

Employee submits a free-text incident → analyst reads and categorizes it manually → analyst searches knowledge → support investigates → analyst records resolution → manager closes.

### Target process

1. Employee submits a valid incident description and selects reported impact/urgency or marks the information unknown.
2. The system stores the incident even if AI is unavailable.
3. The AI recommends a category, concise summary and investigative context; the application validates allowed values.
4. The analyst confirms or overrides the recommendation; a deterministic routing policy provides a suggested team and permitted assignment is recorded.
5. The system calculates official priority from verified impact and urgency, and calculates the initial elapsed-time resolution target from policy. A provisional default applies if required facts are unknown; the analyst must review it.
6. The analyst requests approved knowledge retrieval. RAG returns suggestions tied to supporting article versions or abstains.
7. The analyst records evidence, investigation and resolution; the system records all material changes.
8. The manager closes a resolved ticket. Any reopen request made before closure is reviewed by the analyst.

### Incident lifecycle

| From | To | Guard |
| --- | --- | --- |
| NEW | ASSIGNED | Authorized analyst/manager chooses a valid support team; classification and priority review recorded |
| ASSIGNED | IN_PROGRESS | Authorized analyst starts investigation |
| IN_PROGRESS | RESOLVED | Authorized analyst records a resolution summary; confirmed root cause requires evidence |
| RESOLVED | IN_PROGRESS | Authorized analyst records reopen reason |
| RESOLVED | CLOSED | Manager closes after reviewing resolution |
| CLOSED | — | Terminal in V1; a new ticket can reference a closed incident if the problem recurs |

Assignment changes within an active status are separately recorded; they are not fabricated status changes. Invalid transitions return an application error, make no business-state change, and are testable. A requester reopening request is a comment or explicit request flag, not a direct state transition.

## 5. Functional requirements and acceptance criteria

Every requirement ID remains stable across design, implementation, tests and UAT. Requirement status is initially PLANNED.

| ID | Requirement | Minimum acceptance criteria |
| --- | --- | --- |
| FR-01 | Authenticate seeded demonstration users and enforce role/object permissions. | An employee cannot retrieve another employee's incident or call analyst/manager operations; invalid credentials or tokens are rejected. |
| FR-02 | Validate and create incidents with a reference, requester, timestamp, subject and description. | A valid request creates one persistent NEW incident; malformed input produces a validation error; an unavailable model does not block creation. |
| FR-03 | Provide incident lists/details and requester clarification comments. | Employees see only their records; authorized support staff can filter the shared support queue by status and category; comments keep author/time. |
| FR-04 | Enforce the lifecycle/state guards and assignment permissions. | Allowed transitions succeed; invalid transitions and roles fail without updating state; resolution and reopen reasons are required when applicable. |
| FR-05 | Calculate official priority using a deterministic impact–urgency matrix and record policy changes. | All nine known input combinations produce the documented priority; unknown values are explicitly flagged for review; AI cannot directly set official priority. |
| FR-06 | Produce a structured, validated AI triage recommendation. | A recommendation contains a permitted category and summary; malformed or out-of-taxonomy output is rejected or flagged; suspected causes are not recorded as verified facts. |
| FR-07 | Allow an analyst to accept, edit or reject AI triage recommendations, with deterministic routing. | Official assignment/category changes require an authorized decision; an override records the reason and original recommendation; a rejected recommendation does not update business state. |
| FR-08 | Track initial V1 elapsed-time resolution targets separately from actual resolution timestamps. | Given a timestamp and priority policy, due time is reproducible in UTC; resolution records when it occurred; priority changes recalculate from original creation time and preserve policy history. No scheduled escalation or pause is implied. |
| FR-09 | Maintain versioned knowledge content with draft, approved and retired states. | Analyst draft cannot be retrieved as approved; manager approval publishes a version; old or retired versions are excluded from new retrieval while prior audit references remain intelligible. |
| FR-10 | Generate document/query embeddings and retrieve relevant approved content. | Existing 768-dimensional model configuration is validated; only current approved articles in the authorized scope are returned; wrong dimension or retrieval failure is handled safely. |
| FR-11 | Return RAG-based recommendations with supporting knowledge version identifiers. | Provided evidence identifiers refer to actual retrieved authorized sources; insufficient evidence or unavailable retrieval produces explicit abstention/manual investigation, not invented citations or unsupported execution. |
| FR-12 | Preserve material business and AI decision history. | Incident creation, assignment, transition, priority/routing change, knowledge approval, AI result and human decision are attributable to actor/service and timestamp; ordinary users cannot erase audit history through the API. |
| FR-13 | Present end-to-end V1 workflows in an accessible web interface backed by REST APIs. | Employee submits/tracks incident; analyst reviews triage and knowledge, records resolution; manager closes and reviews knowledge/audit; validation and outage messages are visible. |

## 6. Initial policy model

These tables are proposed fictional rules. Their purpose is to implement and test policy separately from model inference.

### Categories and routing

| Category | Definition | Suggested support team |
| --- | --- | --- |
| IDENTITY_ACCESS | Authentication, authorization, credentials and account access | Identity & Access Support |
| NETWORK | Connectivity, VPN infrastructure, DNS and network availability | Network Support |
| APPLICATION | Enterprise business application or integration errors | Enterprise Applications |
| OTHER | End-user issues, ambiguous reports or insufficient evidence for the other categories | Service Desk |

A VPN ticket after a password change is not automatically a confirmed identity or network failure. If a password or sign-in issue is explicitly described, identity investigation is a reasonable triage recommendation; if only connection failure is reported, network or manual review may be appropriate. The analyst confirms classification and routing. All taxonomy definitions will be incorporated in the later evaluation labeling guide.

### Priority matrix

| Impact / Urgency | High | Medium | Low |
| --- | --- | --- | --- |
| High | P1 | P2 | P3 |
| Medium | P2 | P3 | P4 |
| Low | P3 | P4 | P4 |

Impact describes scope and business disruption; urgency describes time sensitivity. When either value is unknown, the provisional display value is P3 with REVIEW_REQUIRED, not an authoritative impact assessment. The analyst must explicitly confirm or change the input values before official assignment so the system records a defensible priority.

### V1 resolution targets (elapsed clock hours)

| Priority | Target |
| --- | --- |
| P1 | 4 hours |
| P2 | 8 hours |
| P3 | 24 hours |
| P4 | 48 hours |

V1 targets run in elapsed time from incident creation UTC. They are illustrative planning targets, not universal ITSM standards. V2 introduces response SLAs, business calendars, holidays, pause/resume and automated escalation. V1 must not claim comprehensive SLA compliance.

## 7. Non-functional and AI governance requirements

| ID | Requirement | Verification approach |
| --- | --- | --- |
| NFR-01 | Restrict access in server-side authorization and use synthetic data only. | Negative API tests for ownership, roles and token failures; no credentials or real PII in the repository or logs. |
| NFR-02 | Validate all model content and preserve manual operation during AI outages. | Timeout, malformed JSON, disallowed categories and unavailable model/retrieval scenarios; incident intake and manual processing still work. |
| NFR-03 | Treat ticket and retrieved text as untrusted data; prevent unintended privileged actions. | Prompt-injection and fabricated citation tests; no unrestricted tool execution or externally connected write actions in V1. |
| NFR-04 | Maintain interpretable, redacted audit evidence. | Verify actor, model identifier, policy/prompt version, selected source references, timing, decision and outcome; avoid retaining secrets and unnecessary sensitive text. |
| NFR-05 | Measure quality and responsiveness on the stated local hardware. | Record warm/cold times, failures, classification and retrieval metrics, grounded response rate and human overrides. No production throughput claim. |
| NFR-06 | Deliver a reproducible, maintainable application. | Dependency pins, migrations, unit/integration tests, lint, setup instructions and end-to-end UAT. Container runtime validation follows in V2. |

## 8. Initial evaluation and UAT strategy

- Develop with 100–200 synthetic incidents and 20–30 authored synthetic knowledge articles; keep 30–50 separately labeled evaluation incidents and 10–15 adversarial/negative scenarios.
- Compare rule-based classification and keyword search with LLM classification and semantic retrieval. Keep the evaluation set outside the historical-incident index and prompt examples.
- Record macro F1, routing accuracy, Recall@5, citation validity/grounding, abstention, schema failures, latency and override rate. The previously proposed thresholds (such as macro F1 0.80 and Recall@5 0.85) remain candidate targets pending baseline evidence and sample-size review.
- Security and state transition tests must not confuse accepted recommendations with authorizations. A passed scenario suite demonstrates only the scenarios actually tested.
- Use synthetic, manually reviewed ground truth; label hypothetical operational benefits separately from measured laptop experiments.

## 9. Traceability and implementation order

| Increment | Requirements covered | Deliverable and exit evidence |
| --- | --- | --- |
| Phase 2 design | FR-01–FR-13, NFR-01–NFR-06 | Confirm this baseline; create domain model, data dictionary, API contracts and acceptance scenarios |
| Phase 3 application core | FR-01–FR-04, FR-12 | Migrations, authenticated incident API, role/ownership and lifecycle tests |
| Phase 4 rules | FR-05, FR-07–FR-08 | Rule tables, policy timestamps and deterministic tests |
| Phase 5 AI triage | FR-06–FR-07, NFR-02 | Structured Ollama integration and failure fallback tests |
| Phase 6 knowledge/RAG | FR-09–FR-11 | Versioned content, Qdrant retrieval, source-grounded suggestions and negative tests |
| Phase 7 governance | FR-12, NFR-01–NFR-05 | Evaluation harness, audit checks and adversarial tests |
| Phases 8–9 UI/UAT | FR-13, NFR-06 | Demonstrable end-to-end workflows and verified UAT |
| Phase 10 deployment | NFR-06 and V2 scope | Reproducible containers and CI; actual verification reported separately |

## 10. Assumptions and open decisions

- The application represents one fictional organization with three user roles and four initial support teams.
- Initial identity uses seeded local users; exact authentication/token strategy is part of technical design.
- The lifecycle, priority policies, classification taxonomy and elapsed targets in this document are initial proposed business decisions. Confirm or refine them before encoding them as rules.
- SQL Server remains authoritative; Qdrant is a derived retrieval index rather than the source of business records or authorization.
- Qwen3 4B and Nomic Embed Text v1.5 are provisional candidates, not established best models.
- Phase 0 feasibility and Phase 1 application foundation are verified. All V1 business capabilities in this document remain proposed until implementation and testing demonstrate them.
