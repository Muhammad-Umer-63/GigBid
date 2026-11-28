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
existing MCP tool. The current implementation uses keyword overlap with metadata filters.
Phase B can replace the backing search while keeping the MCP arguments and result model.

The demo obtains one job and its portfolio evidence, retrieves the MCP screening prompt,
and passes those inputs to the configured chat model. A Pydantic response schema defines
the draft fields. The demo checks that the listed IDs exist in returned evidence and appear
in the cover letter. It displays a Marketplace `dry_run` preview. Claim verification and
multi-agent decision logic are future phases.

## Planned graph and application boundaries

The bid graph will join parallel job, risk and fit analyses before pricing and proposal
drafting. The conversation graph will handle client replies and interview suggestions. Each
will pause at a human approval interrupt before a marketplace write. The approval state
will be checkpointed in Postgres, distinct from audit traces and promoted memory. FastAPI
currently serves the health route. Graph streaming, worker orchestration and the web UI
remain open.
