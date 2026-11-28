# GigBid project walkthrough

## System architecture

```mermaid
flowchart LR
    Browser["React inbox, studio and timeline"] -->|REST and SSE via Vite| API["FastAPI"]
    API --> Service["WorkflowService"]
    API --> Report["Measured RAG JSON"]
    Service --> Graph["Bid and conversation StateGraphs"]
    Graph --> SQLite["SQLite checkpoints and pending interrupts"]
    Graph --> Agent["AgentServices"]
    Agent -->|allowlisted stdio MCP| Market["Marketplace local fixtures"]
    Agent -->|allowlisted stdio MCP| Portfolio["Portfolio MCP"]
    Agent -->|allowlisted stdio MCP| Workspace["Workspace mock calendar"]
    Portfolio --> Retriever["V2 BM25 and dense RRF by default"]
    Retriever --> Ollama["Ollama nomic-embed-text"]
    Agent --> Groq["Groq Writer and Claim Verifier"]
    Market -->|approved local drafts| Drafts["SQLite draft receipts"]
```

`apps/web/src/lib/api/client.ts` uses a TypeScript declaration generated from FastAPI
OpenAPI. `apps/api/main.py:create_app()` hosts the typed routes, local event hub and workflow
service. `agent/workflows.py:WorkflowService` is shared by the HTTP and CLI entry points.
`mcp_servers/local_support.py:LocalDraftStore.save()` uses a unique tool/key pair for
idempotent local writes. The checkpoints, draft receipts, and embedding cache are local
files under `data/processed/`. Model credentials stay on the backend.

## Trace one real job from inbox to receipt

The final Chrome regression exercised `sample-job-001` from the React inbox. The
captured browser thread retrieved `evidence-001`, used 2,846 provider-reported LLM
tokens, and saved a local draft after approval with zero Connects spent. Its metadata
links the actual API start and approval requests to the graph and tool events. The
separate graph trace captures the parallel checkpoint and USD 350 quote.
[Captured browser trace](../evals/results/local_browser_trace.json) · [Checkpoint trace](../evals/results/local_workflow_demo.json)

| Step | Data passed and code to open |
|---|---|
| Select the job | `apps/web/src/app/App.tsx:App()` loads list and detail through `apps/web/src/lib/api/client.ts:api.jobs()` and `api.job()`. `apps/api/routers/workspace.py:list_jobs()` and `get_job()` use the Scout MCP allowlist. |
| Start the run | `App()` creates a UUID and keeps it in the URL. `start_bid()` validates the request and calls `agent/workflows.py:WorkflowService.start_bid()`. `_invoke()` executes the compiled graph and publishes LangGraph updates. |
| Read and analyze | `agent/nodes/scout.py:scout()` calls Marketplace `get_job`. `agent/graphs/bid_graph.py:split_analysis()` schedules `analyze_job()`, `assess_risk()` and `match_fit()` in one superstep. Their Pydantic hand-offs are stored in separate state fields and trace updates use the reducer in `agent/state.py`. |
| Retrieve evidence | `agent/nodes/fit_matcher.py:match_fit()` invokes `mcp_servers/portfolio/server.py:search_evidence()`. `rag/retriever.py:PortfolioRetriever.search()` prefilters eligible evidence and ranks it. This fixture retrieved `evidence-001`. |
| Route and draft | `decide_bid()` applies risk and fit cutoffs. `agent/nodes/pricing.py:quote_price()` reads mock Connects and computes the USD quote. `agent/nodes/writer.py:write_proposal()` asks Groq for structured `DraftContent`. |
| Verify and review | `agent/nodes/claim_verifier.py:verify_proposal()` calls `rag/verify.py:verify_sections()` and `sanitize_draft()`. `critique_proposal()` allows up to two revisions. `check_proposal()` applies local compliance rules. `preview_proposal()` sends a dry run. `agent/nodes/approval.py:review()` then interrupts and SQLite preserves the pending task. |
| Refresh and approve | `apps/web/src/app/useRun.ts:useRun()` restores a snapshot by UUID. `apps/web/src/components/RunPanel.tsx:Studio()` posts the same thread and exact interrupt ID to `review_run()`. `WorkflowService.resume()` sends `Command(resume=...)`. An edit is rechecked and issues a new interrupt. `save_proposal()` saves the exact approved preview with a stable idempotency key. |
| Follow the live trace | `apps/api/streaming.py:RunEvents.stream()` delivers node notifications. `apps/api/operations.py:trace_request()` returns an `X-Request-ID`. `agent/observability.py:log_event()` writes allowlisted metadata that lets you correlate the HTTP request with graph, MCP, and model events. |

For conversations, `agent/nodes/client_liaison.py:liaise()` classifies the supplied message
and obtains mock PKT interview slots from Workspace MCP. The conversation review uses the
same checkpoint interface. An approval saves a local reply draft.

## What the evaluation measured

The dataset uses 25 evidence items and 27 chunks, 16 judged retrieval queries and three
unrelated queries. These are development measurements on synthetic data.
[Full ranked outputs and settings](../evals/results/synthetic_rag.json)

| Variant | Recall@5 | MRR@10 | nDCG@10 | Unrelated queries abstained |
|---|---:|---:|---:|---:|
| V0 dense | 0.943 | 1.000 | 0.981 | 0/3 |
| V1 decomposition | 0.833 | 0.922 | 0.924 | 0/3 |
| V2 hybrid RRF | 0.948 | 1.000 | 0.983 | 0/3 |
| V3 cross-encoder | 1.000 | 1.000 | 0.972 | 0/3 |
| V8 corrective | 0.609 | 0.875 | 0.774 | 3/3 |
| V2 + MMR | 0.932 | 1.000 | 0.982 | 0/3 |

V2 is the default because it narrowly led in nDCG without a cross-encoder request.
`rag/ingest/portfolio.py:chunk_document()` creates overlapping word windows and provenance.
`rag/index/embeddings.py:NomicEmbedder` makes local embeddings with query/document prefixes.
`rag/index/vector.py` contains `dense_rank()`, `cosine_similarity()`, and `mmr_select()`.
`rag/index/bm25.py:bm25_rank()` handles term matching.
`rag/variants/v2_hybrid.py:reciprocal_rank_fusion()` combines ranking positions.
`rag/variants/v3_rerank.py:MiniLMCrossEncoder.score()` jointly scores a query and passage.
`rag/variants/v8_corrective.py:retrieve()` makes a bounded requery when grading finds weak coverage.
`evals/runners/rag_eval.py:retrieval_metrics()` computes the three ranking metrics.

The [claim probe](../evals/results/synthetic_claim_probe.json) retained the supported coursework
and prospective method. It removed the invented bank deployment and unsupported attribution
of confusion-matrix use to past coursework. The smoke timings are measured by
`evals/runners/ops_smoke.py:measure()`, using sequential wall-clock HTTP requests and
provider-reported token totals. Small samples are suitable for a demonstration and failure
investigation.

| Fixture | Runs | Median start | Maximum start | Median LLM tokens |
|---|---:|---:|---:|---:|
| Suitable and pending review | 2 | 7.76 s | 7.81 s | 2,701 |
| Risky and skipped | 2 | 3.02 s | 3.03 s | 0 |

The first pre-adjustment timing attempt reached `needs_attention` after two revisions.
Uvicorn measured 15.46 seconds and the graph recorded 8,563 provider tokens. The Writer
had imported a detail from the evidence title that the verifier could not confirm from
the summary. The revised prompt constrains that source. Both final suitable smoke runs
reached review on the first attempt. The four final runs are too few for representative p95
or a pricing estimate. [Raw timing samples](../evals/results/local_ops_smoke.json)

## Assignment coverage

| Part | Verified local functionality | Remaining grading work |
|---|---|---|
| A · MCP | Three real stdio servers, schemas, role allowlists, local draft idempotency | Official GigSim and approved live adapters, external MCP auth/audit, Inspector and tool-design study |
| B · RAG | Six measured configurations, evidence grounding and actual MCP retrieval | Official per-persona benchmark, GitHub ingestion, broad judge calibration and outcome experiments |
| C · Graphs | Parallel bid graph, bounded revisions, durable approve/edit/reject, liaison | Postgres, promoted memory, scheduling and official comparative study |
| D · Web | Typed API, job detail, evidence, timeline, studio, conversations, RAG and refresh-safe approval | Onboarding/auth, pipeline, full settings and outcome analytics, accessibility and coverage expansion |
| E · Operations | Correlated logs, timings, retry and guarded recovery, regression tests and CI definition | Remote CI run, Redis worker, production tracing and deployment, representative p95 and cost targets |

[Full requirement-by-requirement tracker](IMPLEMENTATION_CHECKLIST.md)

## Common viva questions and live demonstrations

- **What does MCP do here?** Explain discovery, schema validation and stdio transport. Trace
  the Fit Matcher's tool call to the Portfolio server with the role allowlist open.
- **Why choose V2?** Compare V0, V2, V3 and V8. Explain cosine normalization, exact BM25 terms,
  fusion by rank, and the recall trade-off of a corrective threshold.
- **How are parallel updates safe?** Open the analysis superstep in checkpoint history.
  Point to the three separate report fields and the shared additive trace reducer.
- **How does a refresh preserve approval?** Refresh a pending studio. Compare the UUID in
  the URL and the interrupt ID on the review POST. Edit a draft to force a new interrupt.
- **What prevents repeat writes?** Replay an approval on the CLI. Compare the saved receipt
  and explain why checkpoint storage and the draft store have separate consistency roles.
- **What happens to injection text or provider failure?** Use
  `tests/integration/test_operations.py:test_injected_job_skips_before_writer()` and
  `test_service_outage_keeps_safe_http_logs()`. Show the blocked path, sanitized 503 and
  correlated logs. Regex-based defense and model verification have limited coverage.
- **How is REST different from FastAPI and SSE?** FastAPI implements the resources and
  methods. REST is the HTTP design. SSE carries progress notifications while SQLite remains
  the source of durable run state.

[Startup and recovery](RUNBOOK.md) · [Detailed viva guide](VIVA_GUIDE.md)

## Final verification

The local check passed 38 Python tests, six Chrome Playwright tests, Ruff, `pip check`,
TypeScript checking and the Vite production build. Regenerating the client schema
from the final API produced an identical file. The browser tests used the running
loopback API and existing Groq and Ollama integrations. The GitHub Actions workflow
is configured for credential-free checks and remains unrun remotely.
