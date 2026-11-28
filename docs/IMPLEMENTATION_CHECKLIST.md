# Assignment Requirement Tracker

Updated after Phase A. **Implemented** means a working implementation was exercised.
**Partial** means some behavior was exercised and the listed work remains.
**Pending** identifies work without a working implementation yet.

The assignment PDF and starter ZIP were reviewed in Phase 0. The official GigSim service
and API contract, persona corpora, policy pack and policy update, historical job stream,
and labeled dev set are absent. Current fixture results are local demonstrations.

## Part A — MCP tool layer

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| R1. One port and switchable adapters | Partial | `agent/marketplace_port.py`, `agent/mcp_client.py`, `mcp_servers/marketplace/adapters/local_mock.py` | Unit adapter tests, stdio tool calls, unsupported-mode test | Official GigSim and Upwork adapters and switchable live modes |
| A1. Portfolio tools, resource templates, and reusable prompt | Partial | `mcp_servers/portfolio/server.py`, `mcp_servers/portfolio/tools.py`, `agent/prompts/screening_question_v1.md` | Three tools discovered, case resource read, two templates listed, prompt rendered, search and filters tested | Historical proposal resource has no fixture to serve. Measured retrieval comes in Part B. |
| A2. Marketplace reads | Partial | `mcp_servers/marketplace/server.py`, `mcp_servers/marketplace/adapters/local_mock.py` | Five read contracts, job search and history tests, job read over stdio | Synthetic fixtures use a fixed balance and empty messages. Official service reads remain open. |
| A2. Write schemas, dry-run, idempotency, auth, limiter and audit | Partial | `agent/marketplace_port.py`, `mcp_servers/marketplace/server.py`, `mcp_servers/local_support.py` | Typed proposal and message drafts, preview and collision tests, repeated save over separate stdio sessions | `submit_proposal` and `send_message` on official simulator, HTTP bearer auth, per-user limiter, append-only redacted audit |
| A3. Workspace availability, tentative hold and email draft | Implemented | `mcp_servers/workspace/server.py`, `mcp_servers/local_support.py` | In-memory MCP tests cover hold and email previews and replay, conflicting holds and availability. Availability also exercised over stdio. | Uses the assignment's permitted local mock, with fixed slot times and SQLite storage. |
| A4. Official Upwork OAuth with Streamable HTTP | Pending | Planned `mcp_servers/marketplace/adapters/upwork_live.py` | None | Discovery, tool mapping, encrypted per-user tokens and platform-confirmed draft flow |
| A5. Additional third-party MCP and trust rationales | Partial | `docs/TOOLS.md` | Trust rationales recorded | Connect and exercise the official Upwork and a third-party server such as GitHub. |
| A6. Client allowlists, timeouts, retries and degraded mode | Partial | `agent/mcp_client.py` | Role subsets and real stdio discovery/invocation tested. A 10-second MCP response timeout is configured. | Backoff, retry and outage recovery tests, queue and UI behavior |
| A7. In-memory tests, schema snapshot, Inspector | Partial | `tests/contract/test_mcp_contract.py`, `tests/contract/mcp_tool_schema_sha256.json`, `tests/integration/test_mcp_stdio.py` | Input and output schemas and annotations hashed for 13 tools. All 14 tests pass across the local suite, including SDK in-memory and subprocess stdio tests. | Inspector screenshots and integration against official GigSim |
| Part A demonstration | Partial | `evals/runners/demo_mcp.py`, `agent/settings.py`, `agent/prompts/mcp_draft_v1.md` | One synthetic job flowed through real MCP tools and a hosted Groq draft preview. Ollama also produced a preview. | Official GigSim job run and claim-level verification |
| R&D A. Fine-grained, coarse and redesigned tools on 40 labeled tasks | Pending | Planned `evals/runners/` | None | Task set and three real runs measuring tool selection, argument accuracy and tokens |

## Part B — Advanced RAG

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| B1. Portfolio ingestion and incremental indexing | Pending | Planned `rag/ingest/`, `rag/index/` | Phase A validates one JSON fixture | PDF CVs, Markdown, GitHub MCP code/READMEs, reviews, labeled proposals, metadata and incremental indexing |
| B2. V0, V1, V2, V3 and V8 or V9 | Pending | `rag/variants/v0_naive.py` is a stub. Phase A search is in `mcp_servers/portfolio/tools.py`. | Keyword search tested on the local fixture | Dense baseline, requirement decomposition, BM25/dense RRF, reranking and agentic retrieval |
| B3. Claim splitting, verification and correction | Pending | `rag/verify.py` is a stub | CLI checks evidence IDs and their presence in the cover letter | Claim-level supported, partly supported and unsupported labels. Remove or rewrite unsupported claims before Critic. Measure before and after. |
| B4–B5. Evaluation, ablation and measured deployment choice | Pending | Planned `evals/datasets/`, `evals/runners/`, `evals/results/` | None | Recall@5, MRR, nDCG@10, decisions and pricing, unsupported claims, judge calibration with 30 labels and kappa, blind human panel, fixed GigSim outcomes, latency/cost and per-persona ablations |

## Part C — LangGraph orchestration

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| Model profiles, role routing and fallback | Partial | `agent/config.yaml`, `agent/settings.py` | Groq 20B and 120B active for local account. Groq 120B and local Qwen 3B exercised in the demo. | Graph integration and automatic runtime fallback. Compare at least two open configurations on the dev set. |
| C1. Parallel bid graph and conversation graph | Pending | `agent/graphs/bid_graph.py`, `agent/graphs/conversation_graph.py` are stubs | None | Hand-written state graphs, `Send` fan-out, decision routing, price, draft, critique, compliance and client intents |
| C2–C3. Typed state, reducers, hand-offs, trace and memory separation | Partial | `agent/state.py`, `agent/handoffs.py`, `agent/memory/promotion_rules.py` | Existing valid-score hand-off tests | Graph wiring and reducer behavior, remaining hand-off types, audit traces, style/outcome stores and explicit promotion |
| C4. Bounded critic loop, compliance and budgets | Pending | Planned `agent/nodes/` and `agent/graphs/` | None | Two-revision maximum, compliance block rationale, step/token enforcement and needs-attention state |
| C5. Interrupt approvals for proposals, messages and Connects | Pending | Planned graphs, API approval routes and web panel | Local preview spends zero. Agent allowlists exclude draft writes. | Durable interrupt/resume, approval payload, edit history and compliance recheck, rejection reasons, per-user autonomy |
| C6–C7. Postgres durability, replay, failure handling and recovery | Pending | Planned `agent/graphs/`, `apps/api/`, `worker/` | SQLite draft idempotency demonstrated independently of graphs | Postgres checkpointer, crash/resume, history replay, node retry/timeouts, dead-letter and GigSim failure handling |
| R&D C. Single ReAct vs supervisor vs hand-built graph on 50 jobs | Pending | Planned `evals/runners/` | None | Metrics, outcome comparison, rendered graphs and trace links for required scenarios |

## Part D — Web interface

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| FastAPI and TypeScript UI foundation | Partial | `apps/api/main.py`, `apps/web/README.md` | Live health request returned HTTP 200 in Phase 0 | Real API routes, web application, OpenAPI-generated TypeScript client |
| Sign-in/onboarding | Pending | Planned `apps/api/auth/`, `apps/web/src/app/` | None | Multi-user auth, personas, connections, portfolio upload, rates, filters and budgets |
| Inbox, job detail and proposal studio | Pending | Planned `apps/web/src/app/` and `apps/web/src/components/` | MCP JSON preview exists | Fit-ranked inbox, risk and price, evidence matrix and hover, edit/regenerate, approve/reject and dry-run display |
| Pipeline, messages, run viewer, analytics and settings | Pending | Planned `apps/web/src/app/`, `apps/api/routers/` | None | Marketplace events, approved replies and slots, trace links, analytics, autonomy and memory management |
| Event streaming, refresh-safe approvals, responsive and accessible UI | Pending | Planned `apps/api/streaming.py`, `apps/web/` | None | SSE or WebSockets, durable UI integration, mobile/keyboard support, loading/empty/error/degraded states |
| Playwright tests and end-to-end screen recording | Pending | Planned `apps/web/tests/e2e/` | None | Five required UI scenarios and demo from inbox to reply |

## Part E — Production engineering

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| E1. Redis worker, schedules and idempotent processing | Pending | `worker/README.md` is a scaffold | SQLite local-draft retries tested independently | Worker, saved search schedules, durable work and run deduplication |
| E2. CI, smoke evaluation and gates | Partial | `.github/workflows/ci.yml`, `Makefile`, `tests/` | Unit, contract, local integration and Ruff pass locally | GitHub run, Playwright, reproducible measured results, 30-job smoke evaluation and thresholds |
| E3. Trace propagation and node cost | Pending | Planned API, graph, MCP and trace configuration | CLI emits a demo JSON trace, including actual model token usage | Real tracing backend, shared trace IDs, audit correlation and measured costs |
| E4. Injection, PII, encrypted OAuth and tenant isolation | Pending | Prompt groundwork in `agent/prompts/` | Hosted output manually reviewed | Measured injection resistance, redaction, encrypted tokens and per-tenant queries |
| E5. Declare and measure p95 latency and cost budgets | Pending | Planned `evals/runners/`, `docs/RUNBOOK.md` | One model call yielded token counts | Budget declarations, measured workload results and optimization |
| E6. Compose, public deployment and reviewer account | Pending | `infra/docker-compose.yml` is a stub | Python install and local service smoke checks | Service packaging, Compose stack, public URL and reviewer access |

## Submission and viva

| Requirement | Status | Source | Verification | Remaining limitations |
|---|---|---|---|---|
| AI disclosure, viva preparation and documentation | Partial | `docs/AI_USAGE.md`, `docs/VIVA_GUIDE.md`, `docs/TOOLS.md`, `docs/DATA_CARD.md`, `docs/ARCHITECTURE.md` | Phase 0 and Phase A source, checks and limitations recorded | Extend after each phase and record the student's own checks and corrections. |
| Report, policy update, signature extension and portfolio artifacts | Pending | `README.md`, `docs/EXTENSION.md`, `docs/RUNBOOK.md` | None | R&D PDF, failure analysis, extension and evaluation, demo GIF/video, published Portfolio MCP, trace links, technical write-up, résumé bullet and reviewed submission |
