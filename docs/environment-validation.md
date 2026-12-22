# Phase 0 — Environment validation

**Recorded:** 2026-12-17

The following experiments were executed on the developer's Windows machine before repository initialization. This document records evidence without representing feasibility checks as application features or publishing personal local machine identifiers.

## Baseline

| Component | Verified result |
| --- | --- |
| Windows | Windows 11 Home x64 |
| CPU | Intel Core i7-13620H, 10 cores / 16 logical processors |
| RAM | 15.71 GiB reported |
| GPU | RTX 4050 Laptop, approximately 6 GiB dedicated VRAM |
| NVIDIA driver | 610.78 |
| Python / pip | 3.14.10 / 26.2.2 |
| Git | 2.56.1.windows.1 |
| SQL Server | 2025 Express RTM, 17.0.1000.7 |
| ODBC | Driver 18 available; pyodbc 5.5.0 |
| Ollama | 0.40.23 |
| Node.js / npm / npx | 24.24.0 / 11.21.3 / 11.21.3 |
| Vite candidate | 8.4.4 registry engine metadata: Node ^20.19.0 or >=22.12.0 |
| WSL | 3.0.5.0, default version 2; no installed distribution during checks |

Task Manager reported virtualization enabled. A prior PowerShell firmware check disagreed; a functional WSL 2 Linux distribution and Docker engine have not yet been tested.

## Verified integration experiments

| Experiment | Observed result |
| --- | --- |
| SQLCMD and Python ODBC | Local Windows-authenticated connection succeeded using explicit local certificate-trust settings. |
| SQLAlchemy / ODBC | Read-only query returned the local SQL Server named instance and master database. |
| Ollama API | Local version endpoint returned 0.40.23. |
| Qwen3 model | qwen3:4b, model ID 359d7dd4bcda; 100% GPU reported, 37/37 layers offloaded in server log. |
| Model storage | Ollama server log confirmed model loading from the E: partition after a verified copy and configuration restart. |
| Structured chat API | 39 output tokens, 4.66 s total request, 44.89 generation tokens/s reported by API. |
| Nomic embedding model | nomic-embed-text:v1.5, model ID 0a109f422b47; 768-dimensional vectors generated. |
| Similarity experiment | VPN knowledge 0.6007; unrelated printer knowledge 0.3768. |
| Qdrant local mode | Retrieval order IDs 1, 2; a duplicate-vector draft article with ID 3 was excluded by approved-status filter. |
| Python package compatibility | Binary-wheel installation, pip check (no broken requirements), and core imports passed in an isolated temporary environment. |

## What these results do not establish

- One chat request is not an accuracy, throughput, or latency benchmark. The initial unstructured answer included unsupported statistics and an overconfident root-cause statement. A later structured request returned NETWORK rather than the initial IAM classification. Category definitions, evaluation labels and grounding controls are required.
- A valid JSON response is not necessarily a valid business decision.
- Cosine similarity is not a probability or accuracy percentage.
- The Qdrant test used an in-memory collection, not a standalone Qdrant server. Filtering unpublished documents is one control, not proof of complete access-control enforcement.
- No application authentication, workflow automation, frontend build, production database deployment, or containerized service has been verified yet.
- Local model selection is provisional; the selected models can be reevaluated with a held-out dataset.

## Development configuration decisions

Model storage is on the E: partition, while source repositories and application tools remain on C:. All partitions share the same physical SSD, so E: is not an independent hardware backup.

The local SQL Server certificate trust workaround kept encryption requested but skipped server identity validation. It is restricted to the isolated development environment. Production must use a properly trusted server certificate and preserve identity validation.

Keep Ollama bound to loopback for local development. No real employee tickets, production credentials, or sensitive documents will be used in the portfolio.
