# Architecture

## Phase A local path

```mermaid
flowchart LR
    Demo["MCP demo runner"] --> Client["MultiServerMCPClient"]
    Client -->|stdio| Portfolio["Portfolio MCP"]
    Client -->|stdio| Marketplace["Marketplace MCP"]
    Client -->|stdio| Workspace["Workspace MCP"]
    Portfolio --> Evidence["Synthetic portfolio evidence"]
    Marketplace --> Port["MarketplacePort"]
    Port --> Mock["LocalMockMarketplace"]
    Mock --> Jobs["Synthetic jobs and clients"]
    Mock --> Storage["Local SQLite drafts"]
    Workspace --> Storage
    Demo --> Model["Configured Groq or Ollama chat"]
```

`agent/mcp_client.py` launches each server with the active Python executable, discovers tools
with the LangChain MCP adapter, and filters the resulting tools by role. A call travels over
stdio to FastMCP, which validates the request and serializes the typed result. The adapter
accesses the MCP structured result through the LangChain tool message. The client supplies no
Groq credentials to the subprocess connections.

Marketplace tools depend on the typed `MarketplacePort`. In this phase, the injected
`LocalMockMarketplace` reads the supplied sample files and uses the local draft store.
`LocalDraftStore.save()` enforces a unique tool/key pair in SQLite. This keeps saved receipts
consistent across separate stdio subprocesses. A second uniqueness constraint protects
against double-booking a synthetic workspace slot. The storage scope is a single local
workspace. There are no marketplace or Google API calls in these servers.

Portfolio's `build_server(search=...)` accepts a replacement search function behind the
existing MCP tool. Its Phase B default filters by metadata, then combines cosine ranking
and BM25 with reciprocal rank fusion. The external tool arguments and result remain the same.
Document vectors are stored by model digest and chunk content in a local SQLite cache.

The demo obtains one job and its portfolio evidence, retrieves the MCP screening prompt,
and passes those inputs to the configured chat model. A Pydantic response schema defines
the draft fields. The demo checks that the listed IDs exist in returned evidence and appear
in the cover letter. Phase B now checks the proposed text against retrieved evidence and
filters unsupported sentences before showing a Marketplace `dry_run` preview.

## Phase C bid graph

```mermaid
flowchart LR
    Scout --> Analyst & Risk & Fit
    Analyst & Risk & Fit --> Decision
    Decision -->|skip| End([End])
    Decision -->|bid| Pricing
    Pricing -->|infeasible| End
    Pricing -->|feasible| Writer
    Writer --> Verify --> Critic
    Critic -->|up to two revisions| Writer
    Critic -->|approved by critic| Compliance
    Critic -->|limit or budget| Block([Needs attention])
    Compliance -->|blocked| Block
    Compliance -->|passed| Preview --> Interrupt
    Interrupt -->|reject| End
    Interrupt -->|edit then recheck| Verify
    Interrupt -->|approve| Save[Save local draft] --> End
```

`build_bid_graph()` uses LangGraph `Send` for the three-way fan-out and one barrier
edge for the join. The parallel nodes write separate Pydantic hand-offs as JSON
dictionaries. The `trace` reducer concatenates updates from all branches. The
`llm_tokens` reducer sums provider usage from Writer and Claim Verifier. Scout reads
Marketplace MCP and Fit reads Portfolio MCP using their own tool allowlists. Analyst,
risk matching, pricing, Critic and Compliance use deterministic rules. Risk also queries
the client history tool when a job supplies a client ID. Writer and claim assessment
use the configured Groq roles. The current pricing method uses the job's quoted USD
range and local Connects balance.

## Phase C conversation graph

`build_conversation_graph()` starts with `liaise()`. It reads the synthetic marketplace
history, classifies the user-supplied incoming message and uses actual Workspace MCP
mock slots to offer interview times. Other intents use short grounded response templates.
Compliance and preview run before the interrupt. An edit returns to claim verification
and Compliance before another review. An approval saves a local message draft.

## Checkpoints and runtime boundary

`agent/workflows.py:WorkflowService` exposes async `start_bid()`,
`start_conversation()`, `get_run()`, `resume()`, and `history()`. This is the Phase D
integration boundary. The service namespaces thread IDs by graph kind. SQLite stores
LangGraph checkpoints synchronously, including which task is waiting. The review node
calls `interrupt()`. `resume()` supplies `Command(resume=...)` on the same thread.
The pending interrupt ID can tie a review action to the exact preview after an edit.

The privileged local save node uses the payload shown in the approved preview and a
stable key derived from the thread ID. This lets the local draft SQLite store return
the same receipt if execution resumes after a write. The checkpoint database and the
draft database serve separate purposes. The checkpoint's node-event list is a local
execution trace. Production tracing and long-term style/outcome memory are pending.

The assignment specifies Postgres for checkpoints. This local implementation uses
`AsyncSqliteSaver` because no Postgres instance was available on the default local
port. Concurrent review requests are serialized within one service process. Multi-worker
coordination, tenant isolation and recovery for failed reads/model calls remain open.
[LangGraph persistence guide](https://docs.langchain.com/oss/python/langgraph/persistence)

## Phase D web and API boundary

`apps/api/main.py:create_app()` owns one `WorkflowService` and one local event hub.
`apps/api/routers/workspace.py` reads jobs through the Scout MCP allowlist. For
workflow mutations it calls the same Phase C start/resume methods used in the CLI.
`apps/api/schemas/workspace.py` validates the public response view. The approval route
requires both the original thread UUID in the path and the exact pending interrupt ID in
the body. An edit reuses the thread and creates a new pending interrupt.

| Method and path | Purpose |
|---|---|
| `GET /api/jobs` and `GET /api/jobs/{job_id}` | Marketplace list and detail through MCP |
| `POST /api/jobs/{job_id}/bids` | Start a bid on the supplied UUID |
| `POST /api/jobs/{job_id}/conversations` | Start the liaison workflow with a supplied message |
| `GET /api/runs/{kind}/{thread_id}` and `GET /api/runs/{kind}/{thread_id}/history` | Restore a checkpoint and inspect supersteps |
| `POST /api/runs/{kind}/{thread_id}/approval` | Approve, edit or reject one interrupted draft |
| `GET /api/runs/{kind}/{thread_id}/events` | Live LangGraph update notifications over SSE |
| `GET /api/evaluations/rag` | Read measured aggregates from the synthetic results artifact |

`apps/web/src/app/App.tsx` stores the selected job and thread IDs in the URL.
`useRun()` loads durable snapshots after refresh. Start and resume pass an event callback
to `WorkflowService._invoke()`, which drives LangGraph's `updates` stream. The SSE
endpoint delivers node names as signals to reload the saved state. The hub can coalesce
closely spaced signals. The full checkpoint trace retains all recorded node results.
Polling covers missed signals or a disconnected event stream. The event hub is process-local.

The React pages call the API through `apps/web/src/lib/api/client.ts`, using the TypeScript
schema generated from FastAPI's OpenAPI endpoint. The browser receives job data, evidence,
run state and the local preview. Model credentials remain in backend configuration.
