# GigBid Viva Guide

## Phase 0 — Foundation

### Installation and configuration

`pyproject.toml` uses setuptools with explicit package discovery. GigBid has several intentional
Python package trees at the repository root. Listing them resolves the flat-layout discovery
error while preserving the assignment paths. The API subtree is packaged separately from web
assets. `agent/__init__.py` makes `agent` a regular package so `importlib.resources.files("agent")`
can locate `config.yaml` consistently with Python 3.11 and the editable install. A built wheel
also contains `agent/config.yaml`.

`agent/config.yaml` maps each node to a chat target in the `open` profile. Groq GPT-OSS 20B is
the initial target for frequent nodes. Writer, Critic and Client Liaison use GPT-OSS 120B. Both
appear in the public [Groq model catalog](https://console.groq.com/docs/models). Account access
requires an authenticated check. `qwen2.5:3b` is the configured local chat fallback and
`nomic-embed-text` is the Ollama embedding model. Embeddings have their own provider settings.
The reranker is a configuration placeholder. Runtime configuration loading, provider routing,
and automatic fallback still need to be wired into agent code.

To demonstrate model configuration, find `models.profiles.open.nodes.writer`, follow its value
to the target in `models.profiles.open.targets`, and identify the provider and model. Change
the writer mapping to `local_chat` to explain how local-only inference would be selected once
routing is implemented. `.env.example` declares `GROQ_API_KEY` with an empty value. Git ignores
the populated `.env`, `.venv/`, and generated setuptools `*.egg-info/` metadata.

### API and typed hand-offs

- `apps/api/main.py`, `health()`. Uvicorn accepts an HTTP request, FastAPI matches `GET /health`,
  and `health()` returns a dictionary serialized to JSON. This is a process liveness check.
  Change the service string, restart the server, and repeat the request to see the result.
  FastAPI is the Python framework. REST is an architectural style for designing APIs around
  resources and standard HTTP semantics. FastAPI can implement REST endpoints and also serve
  other interfaces, such as WebSocket endpoints.
- `agent/handoffs.py`, `JobSpec`, `RiskReport`, `FitReport`, and `ProposalDraft`. These Pydantic
  models define structured payloads intended for passing job details, risk, fit and proposal
  data between nodes. Pydantic validates types and bounds when a payload is constructed, and
  `model_dump()` serializes it for state or an API response. In a Python shell, construct
  `RiskReport(score=1.2, explanation="demo")` to show a `ValidationError`. The two starter tests
  cover valid scores only. Field validation cannot establish whether a factual claim is true.
- `agent/state.py`, `GigBidState`, declares fields for graph data. `agent/marketplace_port.py`,
  `MarketplacePort`, describes an async interface that future adapters implement. The graph
  builders, agent nodes, MCP servers, RAG retrieval, verification, UI, worker and evaluation
  runner are still scaffolds. These definitions have no application data flow yet.

### Reproduce the checks in PowerShell

From the repository root, use the virtual environment's executable directly. The shell's bare
`python` resolves to Python 3.10.11. `.venv` uses Python 3.11.9. Node v26.13.1 and npm 11.20.0
were verified using `C:\Program Files\nodejs\node.exe` and `C:\Program Files\nodejs\npm.cmd`.
Those executables were outside the active shell's PATH during the check. Ollama 0.40.16 listed
both required local models. Type `npm.cmd` from a shell with the Node directory on PATH, or use
its full path.

```powershell
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, run `Invoke-RestMethod http://127.0.0.1:8000/health`. The Phase 0 smoke
check used a live Uvicorn listener on an ephemeral loopback port. It returned HTTP 200 with
`{"status":"ok","service":"gigbid-api"}`. Both existing tests passed, Ruff passed and `pip check`
found no broken requirements. ChatOllama returned `Ready` and OllamaEmbeddings returned a vector
with 768 components. These checks exercise setup and connectivity. Model and retrieval quality
require separate evaluations.

### Data and smallest end-to-end milestone

The workspace and original starter ZIP contain synthetic examples in `data/sample/` and an
illustrative `data/policy_pack/marketplace_policy.md`. The two jobs and one evidence item are
enough for a local demonstration. The official GigSim service bundle and API contract, persona
corpora, official policy pack and update, historical job stream, and labeled dev evaluation set
were absent. Nothing was listening on the configured local GigSim port `8081`. The hidden set is
reserved for grading.

Start with one sample job and one persona. Expose job and portfolio data through real MCP tools
whose backend reads the supplied fixtures in an explicit local mock mode. Use a Windows-friendly
stdio client for this first local demo and retain the marketplace port as the adapter boundary.
Add a genuine dense retriever behind Portfolio MCP, then have a configured LLM draft from the
evidence and validate the structured output. The first LangGraph bid slice should fan out to
analysis, risk and fit, join those results for a decision, and pause on a pending draft with
its evidence and risk visible. Uvicorn and FastAPI can expose the run and approval to a minimal
React TypeScript screen. The first slice ends at human review. Later phases add the required
Postgres checkpointer, production transports, additional retrieval variants, conversation graph,
UI screens and deployment.

Phase A's first target is narrower. Implement the read-only Portfolio MCP tools and Marketplace
read path with explicit synthetic fixtures, typed schemas and a real client round trip. Add
contract tests and demonstrate one evidence-citing draft with a real model. The official GigSim
adapter and grading runs depend on the official assets. The remaining Part A scope includes HTTP
auth and limiting, Workspace MCP, approved write paths with idempotency and previews, third-party
adapters and the tool granularity experiment.

### Concepts to explain as later phases land

- **MCP.** The server publishes capabilities. The client discovers and invokes tools. A transport
  carries protocol messages, such as stdio locally or Streamable HTTP remotely. A tool is a
  callable capability with a schema, a resource is addressable data, and a prompt is a reusable
  interaction template. Explain why each agent gets only the tools its role needs.
- **Chunking and embeddings.** Split documents into retrievable passages with source metadata.
  An embedding is a numerical representation of a passage or query. Cosine similarity compares
  vector direction. Discuss how chunk size and overlap affect both context and repeated hits.
- **Hybrid retrieval and MMR.** Hybrid retrieval combines lexical matching such as BM25 with
  semantic ranking. Reciprocal rank fusion combines ranks across lists. Maximal marginal relevance
  balances relevance to the query against similarity to already selected results. A cross-encoder
  scores the query and candidate jointly for reranking.
- **Retrieval evaluation.** Recall@K is the fraction of known relevant items found in the first K
  results. MRR averages the reciprocal rank of the first relevant hit, with zero for a miss.
  nDCG@K rewards relevant items near the top, supports graded relevance, and normalizes the
  discounted gain against the ideal ranking. The assignment calls for V0, V1, V2, V3 and one of
  V8 or V9 at minimum. Explain why a stronger retrieval score alone cannot establish reply lift.
- **LangGraph and approvals.** State stores run data, nodes compute updates, and edges decide
  which node executes next. A reducer merges concurrent updates to a shared field. `interrupt()`
  pauses a thread so a human can review it. A checkpointer persists thread state and a resume
  command continues that same thread. An idempotency key protects an external write when a worker
  retries. Explain the distinct purposes of a checkpoint, an audit trace and promoted memory.

## Phase A — MCP tool layer

### Demonstrate the local round trip

Run these commands in PowerShell from the project root. Groq uses the existing
`GROQ_API_KEY` from the shell or local `.env`. The demo explicitly selects
`local_mock`, even if a copied starter `.env` still has `MARKETPLACE_MODE=gigsim`.

```powershell
.\.venv\Scripts\python.exe -m evals.runners.demo_mcp
.\.venv\Scripts\python.exe -m evals.runners.demo_mcp --local
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

In the hosted run, `demo-1` retrieved `sample-job-001`. `demo-2` searched the writer's
Portfolio tools for “Build a customer churn prediction baseline”, passed `k=3` and
`freelancer_id=sample-ai-engineer`, and returned one matching item, `evidence-001`.
`demo-3` returned two Workspace slots. The CLI loaded the portfolio prompt by MCP and
sent the job and evidence to GPT-OSS 120B with a structured response schema. `demo-4`
sent that draft and its evidence ID to `create_proposal_draft` with `dry_run=true`.
The result had `status=preview`, `draft_id=null`, `connects_if_submitted=8`, and
`connects_spent=0`. The saved transcript is `data/processed/phase_a_demo.json`.
This is a local demonstration. It used 733 input and 1,025 output tokens as reported by
Groq. Ollama Qwen 3B also completed the same path in explicit local mode.

The Phase A suite passed 14 tests. It covers fixture behavior and model initialization,
all 13 MCP tool contracts, resources and prompts, persisted draft conflicts and replay,
and real stdio discovery and invocation. Ruff and `pip check` passed.

The first hosted draft attributed a confusion matrix to the coursework. That claim was
absent from the source. After a prompt adjustment, the selected run describes the confusion
matrix as future work and correctly cites prior precision/recall reporting. It still includes
a past-work sentence in the screening answer despite the prospective-only instruction.
The Ollama demo also loosely links its proposed methods to the coursework. These examples
illustrate why schema and citation ID validation are only the first two checks. Part B will
verify the content of each claim.

### Walk through the source live

| Component | Exact entry points | Data flow and live change |
|---|---|---|
| Typed marketplace port | `agent/marketplace_port.py`, `MarketplacePort`, `ProposalDraftInput`, `MessageDraftInput`, `DraftReceipt` | Typed arguments and return models form the adapter contract and supply MCP schemas. Try blank proposal text in the contract test and watch validation reject it. |
| Local mock adapter | `mcp_servers/marketplace/adapters/local_mock.py`, `LocalMockMarketplace.search_jobs()`, `get_job()`, `get_client_history()`, `get_connects_balance()`, `list_messages()`, `create_proposal_draft()`, `create_message_draft()` | Reads original JSON records. A preview uses the job cost and returns the exact normalized payload without saving. An explicit local save delegates to SQLite. Try a different search query or a missing job ID. |
| Marketplace MCP | `mcp_servers/marketplace/server.py`, `build_server()` and its seven same-named tools listed in `docs/TOOLS.md` | FastMCP validates requests, invokes the adapter through the port, and returns a structured response with `mode=local_mock`. Compare the preview and the save/replay tests. |
| Portfolio MCP | `mcp_servers/portfolio/server.py`, `build_server()`, `search_evidence()`, `get_case_study()`, `list_skills()`, `case_resource()`, `proposal_resource()`, `answer_screening_question()` | Search delegates to `mcp_servers/portfolio/tools.py:keyword_search()`. Change the fixture query or filters, then explain how supplying another function to `build_server(search=...)` preserves the MCP contract. Edit `agent/prompts/screening_question_v1.md` to see the prompt change. |
| Workspace MCP | `mcp_servers/workspace/server.py`, `build_server()`, `day_slots()`, `list_free_slots()`, `create_interview_hold()`, `create_email_draft()` | Two synthetic PKT slots are generated per date. Holding a slot removes it from subsequent availability. In the contract test, change the idempotency key for the same slot and observe the conflict. |
| Local draft store | `mcp_servers/local_support.py`, `read_sample()`, `LocalDraftStore.save()`, `reserved_ids()`, `_transaction()` | Transaction inserts once per tool/key and compares normalized JSON on replay. The slot uniqueness constraint keeps competing holds consistent. Point a demo client at a fresh SQLite path to see isolated state. |
| Client and allowlists | `agent/mcp_client.py`, `build_mcp_client()`, `get_agent_tools()`, `invoke_tool()` | The client starts Python subprocesses, discovers tools, filters them and invokes a LangChain tool by name. Follow the structured MCP result into `ToolMessage.artifact`. Compare the Scout and Writer allowlists in the demo. |
| Model configuration | `agent/settings.py`, `load_config()`, `load_prompt()`, `setting()`, `build_chat_model()` | The named role resolves to a YAML target. The hosted target reads the local key. The `--local` flag selects the configured Ollama target. Runtime failover remains for graph integration. |
| Demonstration and contracts | `evals/runners/demo_mcp.py`, `run_demo()`, `main()`, and `tests/contract/test_mcp_contract.py:tool_contract_digest()` | The demo produces a trace and checks cited IDs. The contract test snapshots canonical input/output schema and annotation hashes retrieved through MCP. Changing a bound such as maximum `k` changes its tool's digest. |

### Questions an examiner can ask

- What does the MCP client learn during discovery? Tool names, argument schemas, output
  schemas and annotations. A prompt is a reusable interaction and a resource is data with
  a URI. A tool invokes behavior.
- How would stdio differ from Streamable HTTP? Stdio carries protocol messages across a
  spawned process's streams. Streamable HTTP carries them over a network endpoint and
  needs an endpoint security design. The role allowlist limits agent affordances and does
  not replace server-side authorization.
- Why use SQLite for a local draft? The LangChain adapter can start different processes for
  discovery and invocation. A Python dictionary disappears with each process. SQLite
  carries the same key and receipt across process boundaries and arbitrates conflicting writes.
- How does a dry run differ from idempotency? Dry run previews a payload without performing
  the draft operation. Idempotency makes a retried save return the same result. A preview is
  not an approval and the Phase A demo has no graph approval.
- What shows that this is a mock? See the response's `mode`, fixture IDs, fixed balance,
  empty message history, no submit/send tools, and the explicit unsupported-mode branch.

## Phase B — Advanced retrieval and claim verification

### Where the data flows

| Component | Exact entry points | What to explain or change live |
|---|---|---|
| Ingestion and chunking | `rag/ingest/portfolio.py` — `load_source()`, `load_documents()`, `chunk_document()` | Manifest rows and local files become evidence items and fixed-word passages. A chunk carries its evidence ID, source, metadata and start/end word offsets. Change `rag.chunk_words` or `overlap_words` in `agent/config.yaml` and rerun evaluation. |
| Embeddings | `rag/index/embeddings.py` — `NomicEmbedder.embed_documents()`, `embed_queries()`, `cached_documents()` | Text becomes a 768-dimensional vector through Ollama. Nomic receives `search_document:` on chunks and `search_query:` on queries. The source-model digest and prefixed text identify each cached vector. Editing the text changes the key. |
| V0 and cosine | `rag/variants/v0_naive.py:retrieve()`, `rag/index/vector.py:unit_vectors()`, `dense_rank()`, `cosine_similarity()` | Normalizing vectors makes the dot product equal cosine similarity. The index searches eligible chunks and keeps the highest-ranked chunk per evidence ID. |
| V1 decomposition | `rag/variants/v1_requirements.py:decompose_requirements()`, `retrieve()` | Delimiters split a compound request into up to five subqueries. Dense rankings from the original and subqueries are fused. Try the known compound-data example and inspect which fragments lose context. |
| V2 BM25 and RRF | `rag/index/bm25.py:tokenize()`, `bm25_rank()`, `rag/variants/v2_hybrid.py:reciprocal_rank_fusion()` | BM25 rewards exact terms, discounts terms shared by many documents, and adjusts for passage length. RRF sums `1/(60+rank)` across the dense and lexical lists. Try “Celery” or “dbt”. |
| Optional MMR | `rag/index/vector.py:mmr_select()` | Select each next result by relevance minus the largest positive cosine similarity to a result already picked. Change `mmr_relevance_weight` to see the trade-off. |
| V3 cross-encoder | `rag/variants/v3_rerank.py:MiniLMCrossEncoder.score()`, `retrieve()` | The quantized ONNX MiniLM model reads the query and candidate passage together, returns a relevance logit, and reorders the candidates from V2. The candidate pool limits what it can recover. |
| V8 corrective search | `rag/variants/v8_corrective.py:retrieve()` with `initial`, `grade`, `refine`, `route` | The retrieval-only LangGraph loop grades initial candidates per requirement with the cross-encoder. When a requirement lacks support it requeries once and grades again. Low-scoring candidates are excluded and empty evidence is a valid result. |
| MCP boundary | `mcp_servers/portfolio/server.py:build_server()`, `search_evidence()`, and `rag/retriever.py:PortfolioRetriever.search()` | Persona, evidence type and skills filter candidates first. The configured ranking produces evidence items under the existing MCP schema. The API returns evidence IDs and item summaries. Chunk-level metadata stays inside RAG. |
| Evaluation | `evals/runners/rag_eval.py:retrieval_metrics()`, `evaluate()` | Recall@5 is found relevant items divided by all relevant items. MRR@10 averages the reciprocal position of the first relevant hit, with zero for misses. nDCG@10 gives graded relevance a logarithmic position discount and normalizes against the best ranking. Metrics are macro-averaged over 16 positive queries. The three negative cases are reported through abstention. |
| Verification | `rag/verify.py:split_claims()`, `verify_sections()`, `verify_claims()`, `validate_assessment()`, `sanitize_draft()` | Split clear clause boundaries and ask the configured model to judge against retrieved summaries. Supported claims need a valid evidence ID and a verbatim quote. Numeric guards reject unproven quantities. Drop a whole sentence when one clause fails. The preview runner uses the filtered draft. |

### Reproduce the measured runs

```powershell
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
.\.venv\Scripts\python.exe -m rag.variants.v3_rerank
.\.venv\Scripts\python.exe -m evals.runners.rag_eval
.\.venv\Scripts\python.exe -m evals.runners.demo_rag --variant v2
.\.venv\Scripts\python.exe -m evals.runners.demo_mcp
.\.venv\Scripts\python.exe -m pytest -q
```

Start Ollama with `nomic-embed-text` installed. The reranker preparation downloads an
approximately 23 MB INT8 ONNX model and its tokenizer from a pinned revision. Only V3/V8
use that model at query time. Set `GIGBID_RAG_VARIANT` to switch a shared client to another
variant. The standalone demo accepts `--variant` and `--local`. Groq is the default verifier.

| Variant | Recall@5 | MRR@10 | nDCG@10 | Compound Recall@5 | Negative abstentions |
|---|---:|---:|---:|---:|---:|
| V0 dense | 0.943 | 1.000 | 0.981 | 0.806 | 0/3 |
| V1 decomposition | 0.833 | 0.922 | 0.924 | 0.389 | 0/3 |
| V2 hybrid | 0.948 | 1.000 | 0.983 | 1.000 | 0/3 |
| V3 cross-encoder | 1.000 | 1.000 | 0.972 | 1.000 | 0/3 |
| V8 corrective | 0.609 | 0.875 | 0.774 | 0.806 | 3/3 |
| V2 + MMR | 0.932 | 1.000 | 0.982 | 0.917 | 0/3 |

The report at `evals/results/synthetic_rag.json` records model digest, corpus and label
hashes, settings, and every ranked evidence ID. V2 is the local default because it had
the highest nDCG and needs no cross-encoder at query time. V3 had the best recall. V8
retried 12 queries and abstained on all three negatives. Its fixed threshold also
discarded relevant items, illustrating the need for threshold calibration. A single
already-focused requirement can produce the same candidate list on the retry. V1's
separator-based decomposition did not improve compound recall. The original and
subqueries can produce overlapping ranks that crowd out a distinct requirement.

The captured probe in `evals/results/synthetic_claim_probe.json` used the live Portfolio
MCP client. `syn-celery` ranked first for the Celery/Redis query. In the verification probe,
the model kept the supported Python coursework and the proposed future confusion matrix.
It removed the invented deployment to 12 banks and the partly supported sentence that
attributed a confusion matrix to the coursework. Two of three past-work statements failed
verification before filtering. The one retained past-work statement passed. This is a single
synthetic probe, with no claim-verifier accuracy estimate.

The 25-test suite, Ruff and `pip check` passed. The retrieval evaluation was run twice
with identical report hashes.

The hosted end-to-end command reached the local dry-run proposal preview. On the explicit
Ollama end-to-end run, Qwen 3B's verification left an empty cover letter. The command
stopped before the preview. Local embeddings and retrieval remained available.

## Phase C — LangGraph orchestration

### Follow the bid data

| Node | Exact implementation | What to show live |
|---|---|---|
| Scout | `agent/nodes/scout.py:scout()` | Fetch the chosen job by ID through Marketplace MCP. Look at the `get_job` trace event and typed payload. |
| Parallel analysis | `agent/graphs/bid_graph.py:split_analysis()`, `agent/nodes/analyst.py:analyze_job()`, `agent/nodes/risk_assessor.py:assess_risk()`, `agent/nodes/fit_matcher.py:match_fit()` | Three `Send` packets carry the same job. The nodes populate different state keys with validated summaries. Fit calls Portfolio MCP. A barrier waits for all three before `decide_bid()`. Print checkpoint history to show the shared superstep. |
| Decision and price | `agent/graphs/bid_graph.py:decide_bid()`, `skip_price()`, `agent/nodes/pricing.py:quote_price()` | Risk/fit cutoffs route bid or skip. Pricing checks the mock Connects balance and uses the higher of the configured floor and client budget midpoint, constrained by the budget maximum. The suitable fixture produced USD 350 and a quote of eight hypothetical Connects. |
| Writer and claim verifier | `agent/nodes/writer.py:write_proposal()`, `agent/nodes/claim_verifier.py:verify_proposal()`, `agent/agent_services.py:AgentServices.generate()`, `verify()` | Writer uses the configured 120B model and the prompt in `agent/prompts/bid_writer_v1.md`. The verifier uses the 20B role and strips unsupported sentences. Trace events record tokens and removals. |
| Critic and Compliance | `agent/nodes/critic.py:critique_proposal()`, `agent/graphs/bid_graph.py:route_critique()`, `revise()`, `block()`, `agent/nodes/compliance.py:check_proposal()`, `check_text()` | Critic checks the sanitized cover and screening answers. It allows at most two revisions after the first attempt. Compliance checks configured rules from the illustrative policy. Add a Telegram address to an otherwise valid edit to test the guard. |
| Review and save | `agent/graphs/bid_graph.py:preview_proposal()`, `approve_proposal()`, `save_proposal()`, `agent/nodes/approval.py:review()`, `draft_key()` | Only the dry run executes before `interrupt()`. The payload contains the exact local draft, evidence and claim verdicts, risk, fit and price. After an edit it is rechecked and a new interrupt appears. Approval saves that exact preview with a stable thread-derived key. |
| Conversation | `agent/nodes/client_liaison.py:classify_message()`, `liaise()`, `format_slots()`, `agent/graphs/conversation_graph.py:build_conversation_graph()`, `verify_message_edit()`, `check_reply()`, `preview_reply()`, `approve_reply()`, `save_reply()` | The supplied client message is classified using rules. Interview suggestions come from Workspace MCP. The human reviews a local reply draft. A saved draft leaves the incoming messages unchanged. |
| Reusable runtime | `agent/workflows.py:WorkflowService.start_bid()`, `start_conversation()`, `resume()`, `get_run()`, `history()` | Each API operation uses the original SQLite checkpoint thread. `WorkflowRun.pending` exposes the review payload and interrupt ID. The same service is ready to be called by FastAPI in Phase D. |

### Run the workflow from PowerShell

Run from the project root with Ollama and the configured Groq key available. This example
uses a fresh thread ID and reuses the same two database paths across separate CLI processes.

```powershell
$python = '.\.venv\Scripts\python.exe'
$thread = 'viva-bid-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$arguments = @('-m','evals.runners.demo_graph',
  '--checkpoint-db','data/processed/viva-checkpoints.sqlite3',
  '--mock-db','data/processed/viva-drafts.sqlite3')
$run = & $python @arguments bid $thread sample-job-001 | ConvertFrom-Json
$run.pending[0].value.preview
& $python @arguments history bid $thread
$editedText = $run.state.preview.payload.cover_letter + ' I deployed the model to 12 banks.'
$edited = & $python @arguments resume bid $thread edit --text $editedText --interrupt-id $run.pending[0].id | ConvertFrom-Json
$edited.state.claim_verification.cover_letter
& $python @arguments resume bid $thread approve --interrupt-id $edited.pending[0].id
& $python @arguments resume bid $thread approve --interrupt-id $edited.pending[0].id
```

Use a new thread ID with `bid ... sample-job-002` to demonstrate skip. For rejection,
start a separate suitable bid and resume with `reject --reason "Demo rejection"`.
For conversation, use `conversation <thread> sample-job-001 "Can we book an interview?" --day 2026-12-01`
and resume with `resume conversation <thread> approve`. The CLI also accepts `--output`
before the subcommand to capture a complete JSON result.

### What was actually observed

- Suitable job `sample-job-001` reached review after one Critic revision. In its checkpoint
  history, the three parallel analysis tasks were all scheduled at superstep 1.
- The live verifier removed the injected claim about deployment to 12 banks after a human
  edit. A new interrupt was issued. A new process resumed that interrupt and saved the
  exact revised preview. Repeated approval returned the same receipt and the draft table
  contained one row.
- Risky job `sample-job-002` received a risk score of 0.95 and was skipped before
  pricing or any model call. A separately rejected suitable bid saved zero rows.
- Conversation offered 10:00–10:30 and 15:00–15:30 PKT from Workspace MCP on 1 December
  2026 and saved one synthetic reply draft after approval. Both approved workflow saves
  spent zero Connects.

The captured trace is `evals/results/local_workflow_demo.json`. The offline
`tests/integration/test_workflows.py` suite also simulates an exception just after the
draft store commits. Reopening the graph resumes only the approved save and returns the
original receipt. This is separate from the real MCP and hosted demo.

### Questions for the viva

- Why is a reducer required for `trace`? All three nodes update it in the same
  superstep. Separate hand-off fields have one writer each. The token reducer adds provider
  counts across revision calls.
- How do the threads recover? `AsyncSqliteSaver` persists node boundaries and the pending
  task. `Command(resume=...)` returns the human decision within the original interrupted
  node. Save uses a stable idempotency key so replay can reuse the original receipt.
- Why is edited text reviewed again? Editing changes the payload being approved. It goes
  through verification and Compliance, then produces a fresh interrupt ID and preview.
- Which calls require a model? The bid Writer and claim judge. Analyst, risk rules, fit
  scoring, pricing, Critic, Compliance and initial liaison templates are deterministic.
- What remains for grading? Postgres, persisted style/outcome memory, watch routing,
  scheduled Scout, failed-node recovery, official simulator integration, and the
  comparative single-agent study. The local trace is an execution record rather than
  long-term memory.

## Phase D — Web application and API

Start the FastAPI and Vite terminals using the commands in [RUNBOOK.md](RUNBOOK.md).
Open [the workspace](http://127.0.0.1:5173/) and [FastAPI's OpenAPI UI](http://127.0.0.1:8000/docs).
The banner should say `local_mock`.

| Component | Exact source | What to demonstrate |
|---|---|---|
| FastAPI application | `apps/api/main.py:create_app()` | It owns one `WorkflowService` and one event hub. The routes validate HTTP input and delegate execution. The web app and the CLI call the same workflow layer. |
| Jobs and run routes | `apps/api/routers/workspace.py:list_jobs()`, `get_job()`, `start_bid()`, `start_conversation()`, `get_run()`, `get_history()`, `review_run()` | Jobs come from Marketplace MCP. Inspect the POST and GET for a bid in browser Network. Pydantic models in `apps/api/schemas/workspace.py` shape responses. An old interrupt ID returns 409. |
| Live progress | `agent/workflows.py:WorkflowService._invoke()`, `apps/api/streaming.py:RunEvents.stream()`, `apps/api/routers/workspace.py:stream_run()`, `apps/web/src/app/useRun.ts:useRun()` | The graph emits node names through LangGraph's updates stream. SSE relays notifications. The client fetches the latest durable checkpoint and has a polling fallback. |
| Workspace | `apps/web/src/app/App.tsx:App()`, `Assessments()`, `PortfolioEvidence()`, `Evaluation()` | Show actual fit, risk, retrieved evidence, interview slots, and the measured RAG report. The URL carries the selected job and thread UUID. |
| Timeline and review | `apps/web/src/components/RunPanel.tsx:Timeline()`, `Studio()` | Load checkpoint history to show the parallel steps. Modify a draft, let the graph recheck it, and compare the old and new interrupt IDs. |
| Type generation | `apps/web/src/lib/api/schema.d.ts`, `apps/web/src/lib/api/client.ts` | Run `npm.cmd --prefix apps/web run gen:api` against the local OpenAPI endpoint. The browser has typed endpoints without model credentials. |

### Browser walkthrough

1. From **Job inbox**, select the churn prediction job and choose **Analyze job**.
2. When **Awaiting approval** appears, show the risk, fit, price, and retrieved evidence.
   Refresh this URL and point out the same pending draft. Load checkpoint history.
3. Choose **Approve local draft**. Show the receipt with **No Connects spent**. Refresh
   again and inspect the saved draft.
4. Analyze the unpaid production dashboard. It should show **Skipped** with the
   risk flags and have no proposal studio.
5. Open **Conversations**, enter an interview request, select a date, and analyze.
   Review the suggested reply, edit or reject it, and inspect the resulting status.
6. Open **RAG evaluation**. Compare the values with `evals/results/synthetic_rag.json`.

FastAPI is the framework. REST describes the resource paths and HTTP methods above.
SSE is the one-way notification transport. SQLite is what restores approval after a
refresh, even if a browser missed every notification. The current demo is loopback-only
and has no application login or tenant isolation. The fuller UI pages and deployment
remain open in the requirement tracker.

The final check passed 35 Python tests and five Chrome Playwright tests. Chrome resumed
an interrupted bid after reload, approved the same thread, and recovered the saved
receipt on a second reload. It also observed Scout and Decision SSE events from a real
graph run and verified the RAG view at 390 pixels. TypeScript checking and the Vite
production build passed. The production preview on port 4173 served the built page
with HTTP 200, and its API proxy listed both mock jobs.

## Phase E — Operations and final integration

`apps/api/operations.py:trace_request()` issues `X-Request-ID`. Show the header in the
browser Network panel. Find the same ID in the `gigbid` JSON lines. The graph adds
the run ID in `agent/workflows.py:WorkflowService._invoke()`. In
`agent/agent_services.py`, `read()` records MCP attempts, `generate()` records the Writer
latency and tokens, and `verify()` records the verifier's metrics. Each uses
`agent/observability.py:observe()` and the metadata allowlist in `log_event()`.

Demonstrate the failure tests in `tests/integration/test_operations.py`. The outage case
returns a sanitized 503 and stores no draft. The MCP test proves two attempts on
transport failure. The injected job test inserts Unicode, a zero-width character and a
line break. `agent/nodes/risk_assessor.py:normalized_input()` normalizes the text so
`assess_risk()` detects the directive and skips before Writer. These are regression cases.
The assignment's broader injection suite remains open.

The repeat timing command is in [RUNBOOK.md](RUNBOOK.md). The final synthetic smoke
had two suitable runs at a median of 7.76 seconds and 2,701 provider-reported total tokens.
The two risky runs had a median of 3.02 seconds with zero tokens. Explain that these are
small-sample wall-clock measurements. The operational timing log and provider token
accounting answer different questions. See [PROJECT_WALKTHROUGH.md](PROJECT_WALKTHROUGH.md)
for the complete browser-to-approval path and assignment coverage.

The final regression passed 38 Python tests and six Chrome Playwright tests. Use
`evals/results/local_browser_trace.json` to replay the exact request IDs, Writer and
Verifier token totals, and the successful save from the browser-approved thread.
The Vite build and generated TypeScript schema drift check passed.

### Questions for the viva

- Why can character and word windows break a claim across chunks? Show overlapping spans and
  explain why too much overlap may produce repetitive matches.
- Why did V3 improve recall and reduce graded nDCG here? Retrieve both rankings from the
  JSON and find a case where marginal relevance outranked stronger evidence.
- When would you use V8? Use the failing positive queries and the three abstentions to discuss
  where conservative retrieval makes sense. Explain why threshold choice changes recall.
- Why does a verbatim quote still need a semantic check? A real quote can support only part
  of a compound factual assertion. The verifier has heuristic boundaries and model judgments.
- Where is the boundary between this retrieval graph and the assignment's orchestration?
  The retrieval graph has its own local search state. Bid routing, Critic and approval are
  still in Phase C.
