# Assignment Requirement Tracker

Updated after Phase E. **Implemented** means a working implementation was exercised.
**Partial** means some behavior was exercised and the listed work remains.
**Pending** identifies work without a working implementation yet.

The assignment PDF and starter ZIP were reviewed in Phase 0. The official GigSim service
and API contract, persona corpora, policy pack and policy update, historical job stream,
and labeled dev set are absent. Current fixture results are local demonstrations.

## Part A — MCP tool layer

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| R1. One port and switchable adapters | Partial | `agent/marketplace_port.py`, `agent/mcp_client.py`, `mcp_servers/marketplace/adapters/local_mock.py` | Unit adapter tests, stdio tool calls, unsupported-mode test | Official GigSim and Upwork adapters and switchable live modes |
| A1. Portfolio tools, resource templates, and reusable prompt | Implemented | `mcp_servers/portfolio/server.py`, `mcp_servers/portfolio/tools.py`, `rag/retriever.py`, `agent/prompts/screening_question_v1.md` | Three tools discovered, case and synthetic proposal resources read, two templates listed, prompt rendered, real vector search over stdio | Local synthetic corpus. Official portfolio corpus and publication remain open. |
| A2. Marketplace reads | Partial | `mcp_servers/marketplace/server.py`, `mcp_servers/marketplace/adapters/local_mock.py` | Five read contracts, job search and history tests, job read over stdio | Synthetic fixtures use a fixed balance and empty messages. Official service reads remain open. |
| A2. Write schemas, dry-run, idempotency, auth, limiter and audit | Partial | `agent/marketplace_port.py`, `mcp_servers/marketplace/server.py`, `mcp_servers/local_support.py` | Typed proposal and message drafts, preview and collision tests, repeated save over separate stdio sessions | `submit_proposal` and `send_message` on official simulator, HTTP bearer auth, per-user limiter, append-only redacted audit |
| A3. Workspace availability, tentative hold and email draft | Implemented | `mcp_servers/workspace/server.py`, `mcp_servers/local_support.py` | In-memory MCP tests cover hold and email previews and replay, conflicting holds and availability. Availability also exercised over stdio. | Uses the assignment's permitted local mock, with fixed slot times and SQLite storage. |
| A4. Official Upwork OAuth with Streamable HTTP | Pending | Planned `mcp_servers/marketplace/adapters/upwork_live.py` | None | Discovery, tool mapping, encrypted per-user tokens and platform-confirmed draft flow |
| A5. Additional third-party MCP and trust rationales | Partial | `docs/TOOLS.md` | Trust rationales recorded | Connect and exercise the official Upwork and a third-party server such as GitHub. |
| A6. Client allowlists, timeouts, retries and degraded mode | Partial | `agent/mcp_client.py`, `agent/agent_services.py`, `apps/api/routers/workspace.py` | Real stdio, MCP timeouts, one bounded read retry, sanitized 503 and manual recovery covered. | Queued recovery, remote rate-limit handling and full degraded UI scenarios |
| A7. In-memory tests, schema snapshot, Inspector | Partial | `tests/contract/test_mcp_contract.py`, `tests/contract/mcp_tool_schema_sha256.json`, `tests/integration/test_mcp_stdio.py` | Input and output schemas and annotations hashed for 13 tools. Schema hashes still match after the RAG backend change. | Inspector screenshots and integration against official GigSim |
| Part A demonstration | Partial | `evals/runners/demo_mcp.py`, `agent/settings.py`, `agent/prompts/mcp_draft_v1.md` | Synthetic job flowed through MCP and hosted Groq. Phase B added evidence verification before local preview. Ollama produced a Phase A preview. | Official GigSim job run |
| R&D A. Fine-grained, coarse and redesigned tools on 40 labeled tasks | Pending | Planned `evals/runners/` | None | Task set and three real runs measuring tool selection, argument accuracy and tokens |

## Part B — Advanced RAG

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| B1. Portfolio ingestion and incremental indexing | Partial | `rag/ingest/portfolio.py`, `rag/index/embeddings.py`, `data/synthetic_rag/` | 25 evidence items produced 27 chunks with source, word offsets and metadata. Cache test shows re-embedding only missing or changed text. | Official CVs and corpora, GitHub MCP ingestion, OCR for scanned CVs, user uploads and re-index triggers |
| B2. V0, V1, V2, V3 and V8 or V9 | Implemented | `rag/variants/`, `rag/index/`, `rag/retriever.py`, `mcp_servers/portfolio/server.py` | All five variants and V2+MMR measured on the same 19 queries using Ollama vectors and the real MiniLM scorer. V8 runs a separate bounded retrieval subgraph. V2 exercised over real MCP. | Small corpus and uncalibrated V8 score threshold. V2 is the current local default. |
| B3. Claim splitting, verification and correction | Implemented | `rag/verify.py`, `agent/prompts/claim_verification_v1.md`, `evals/runners/demo_rag.py`, `evals/runners/demo_mcp.py` | Probe removed two failed sentences. A separate hosted draft reached dry-run preview. | Rule-based boundaries and model entailment use retrieved summaries. Qwen 3B locally removed the entire cover letter in one run, which stopped preview. Larger labeled claim evaluation and Critic integration remain open. |
| B4–B5. Evaluation, ablation and measured deployment choice | Partial | `evals/datasets/synthetic_rag_dev.json`, `evals/runners/rag_eval.py`, `evals/results/synthetic_rag.json` | Recall@5, MRR@10, nDCG@10, compound Recall@5 and negative-query abstention measured. V2 chosen for strongest local nDCG without cross-encoding at query time. | Official per-persona eval, decision/pricing and cost/latency measurements, judge calibration with 30 labels and kappa, blind human panel, GigSim outcomes and full ablations |

## Part C — LangGraph orchestration

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| Model profiles, role routing and fallback | Partial | `agent/config.yaml`, `agent/settings.py`, `agent/agent_services.py` | Hosted Writer and Claim Verifier exercised on the live bid graph with model usage recorded. | Automatic model fallback and comparison of two open configurations on official data |
| C1. Parallel bid graph and conversation graph | Partial | `agent/graphs/bid_graph.py`, `agent/graphs/conversation_graph.py`, `agent/nodes/` | Real SQLite checkpoint history shows Analyst, Risk and Fit in one superstep. Suitable and risky bid paths and interview liaison ran through real MCP. | Scout runs by selected job ID. Scheduled saved-search scouting, watch state, auto-ingested client messages and pipeline updates remain open. |
| C2–C3. Typed state, reducers, hand-offs, trace and memory separation | Partial | `agent/state.py`, `agent/handoffs.py`, `agent/agent_services.py` | Parallel trace and token updates are reduced. Pydantic hand-offs and node outcomes captured in local workflow trace. | Promoted style and outcome stores, explicit durable memory and production trace |
| C4. Bounded critic loop, compliance and budgets | Partial | `agent/nodes/critic.py`, `agent/nodes/compliance.py`, `agent/graphs/bid_graph.py`, `agent/config.yaml` | Hosted bid revised once. Tests force two revisions and verify terminal needs-attention. Contacts and guarantees are rule-checked. | Illustrative policy subset, budget checks use reported tokens after model calls, and the recursion limit raises a graph error. Official policy and calibration remain open. |
| C5. Interrupt approvals for proposals, messages and Connects | Partial | `agent/nodes/approval.py`, both graphs, `agent/workflows.py`, `apps/api/routers/workspace.py`, `apps/web/src/components/RunPanel.tsx` | CLI and browser can restore the original thread, review and save its exact preview. API tests verify edited drafts issue fresh interrupts and stale IDs return 409. Real saves are local and spend zero Connects. | Tenant authorization, external simulator actions, and style edit promotion |
| C6–C7. Durability, replay, failure handling and recovery | Partial | `agent/workflows.py`, `tests/integration/test_workflows.py`, `mcp_servers/local_support.py` | SQLite restart/resume, stable draft receipts, checkpoint history and injected post-write failure/recovery test. | Assignment Postgres backend, multi-worker exclusion, failed-read/model recovery, dead-letter and official GigSim failure handling |
| R&D C. Single ReAct vs supervisor vs hand-built graph on 50 jobs | Pending | Planned `evals/runners/` | None | Metrics, outcome comparison, rendered graphs and trace links for required scenarios |

## Part D — Web interface

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| FastAPI and TypeScript UI foundation | Implemented | `apps/api/main.py`, `apps/api/routers/workspace.py`, `apps/api/schemas/workspace.py`, `apps/web/src/lib/api/` | FastAPI and Vite served the workspace. Generated TypeScript schema and production build passed. | Loopback, single-user demo configuration |
| Sign-in/onboarding | Pending | Planned `apps/api/auth/`, `apps/web/src/app/` | None | Multi-user auth, personas, connections, portfolio upload, rates, filters and budgets |
| Inbox, job detail and proposal studio | Partial | `apps/web/src/app/App.tsx`, `apps/web/src/components/RunPanel.tsx` | Browser approval after reload, risky skip, retrieved evidence, actual risk and fit reports, and local preview | Fit-ranked inbox, requirement matrix, citation hover, per-paragraph regeneration and richer filters |
| Pipeline, messages, run viewer, analytics and settings | Partial | `apps/web/src/app/App.tsx`, `apps/web/src/components/RunPanel.tsx`, `apps/api/routers/workspace.py` | Conversation offers actual mock interview slots. Timeline shows node events and history. Evaluation view reads the measured synthetic artifact. | Pipeline, incoming marketplace events and replies, outcome analytics, connected accounts, autonomy and memory settings |
| Event streaming, refresh-safe approvals, responsive and accessible UI | Partial | `agent/workflows.py`, `apps/api/streaming.py`, `apps/web/src/app/useRun.ts`, `apps/web/src/styles.css` | SSE publishes real LangGraph update notifications. REST snapshots restore approval and receipts. Browser mobile and pending refresh scenarios cover the local workspace. | Full accessibility and degraded-mode validation, shared event fan-out across workers |
| Playwright tests and end-to-end screen recording | Partial | `apps/web/tests/e2e/workspace.spec.ts` | Five Chrome tests passed against real local services. They cover approval, refresh, skip, conversation edit/reject, SSE and measured RAG data. | Required onboarding and degraded-mode scenarios, and recording from inbox to marketplace reply |

## Part E — Production engineering

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| E1. Redis worker, schedules and idempotent processing | Pending | `worker/README.md` is a scaffold | SQLite local-draft retries tested independently | Worker, saved search schedules, durable work and run deduplication |
| E2. CI, smoke evaluation and gates | Partial | `.github/workflows/ci.yml`, `tests/`, `apps/web/tests/e2e/` | CI definition runs Python tests, frontend build, schema drift and offline browser smoke. | Remote CI run, official 30-job smoke evaluation and accuracy gates |
| E3. Trace propagation and node cost | Partial | `apps/api/operations.py`, `agent/observability.py`, `agent/workflows.py`, `agent/agent_services.py` | HTTP request IDs correlate with graph node, MCP and model events. Logs carry durations and model token totals. | External sink, cross-worker observability and dollar cost |
| E4. Injection, PII, encrypted OAuth and tenant isolation | Partial | `agent/nodes/risk_assessor.py`, `agent/nodes/compliance.py`, `agent/observability.py`, `tests/integration/test_operations.py` | Injection skips before Writer. Tests cover normalized suspicious messages, contact rules and private text exclusion from logs. | Official attack suite, broader defenses, audit redaction, encrypted OAuth and tenant authorization |
| E5. Declare and measure p95 latency and cost budgets | Partial | `evals/runners/ops_smoke.py`, `evals/results/local_ops_smoke.json` | Four actual HTTP runs measured latency and tokens. Eligible fixtures had a 7.76 s median and 2,701 median tokens. Risky runs skipped with zero tokens. | Representative p95, operational targets, cost in USD and larger workload comparison |
| E6. Compose, public deployment and reviewer account | Pending | `infra/docker-compose.yml` is a stub | Python install and local service smoke checks | Service packaging, Compose stack, public URL and reviewer access |

## Submission and viva

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| AI disclosure, viva preparation and documentation | Implemented | `docs/AI_USAGE.md`, `docs/VIVA_GUIDE.md`, `docs/PROJECT_WALKTHROUGH.md`, `docs/RUNBOOK.md` | System and exact entry points documented from React to human approval, with observed evidence and known limitations. | Student review and corrections before the viva |
| Report, policy update, signature extension and portfolio artifacts | Pending | `README.md`, `docs/EXTENSION.md`, `docs/RUNBOOK.md` | None | R&D PDF, failure analysis, extension and evaluation, demo GIF/video, published Portfolio MCP, trace links, technical write-up, résumé bullet and reviewed submission |
