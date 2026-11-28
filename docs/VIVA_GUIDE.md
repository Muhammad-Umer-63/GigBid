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
