# GigBid — Evidence-grounded freelancer workspace

GigBid analyzes synthetic marketplace jobs, finds portfolio evidence, and drafts proposals
for human review. The React workspace shows the evidence, risk, pricing and agent timeline.
Approval resumes the same LangGraph thread and saves a local draft. The demo runs in
`local_mock` mode and spends zero Connects.

## Run locally on Windows

From the project root in PowerShell, make sure Ollama is running with `nomic-embed-text`.
Create `.venv` with Python 3.11 if needed. Copy `.env.example` to `.env` on first setup
and configure your Groq key there.

**Terminal 1 — API**

```powershell
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

**Terminal 2 — workspace**

```powershell
$env:Path = 'C:\Program Files\nodejs;' + $env:Path
$env:npm_config_cache = (Resolve-Path .\.venv).Path + '\npm-cache'
npm.cmd --prefix apps/web ci
npm.cmd --prefix apps/web run dev
```

Open [GigBid](http://127.0.0.1:5173/) or the [typed API documentation](http://127.0.0.1:8000/docs).
Keep the unauthenticated workspace and API bound to loopback.

## Demo in three steps

1. Analyze **Build a customer churn prediction baseline**. Open the evidence and
   checkpoint history once the draft reaches review.
2. Refresh the page, then approve the local draft. The receipt stays visible after reload.
3. Analyze the unpaid production dashboard. The graph identifies the risk flags and skips.
   The Conversations and RAG evaluation tabs show mock interview replies and measured retrieval.

## Evidence and coverage

- [System walkthrough and viva demonstrations](docs/PROJECT_WALKTHROUGH.md)
- [Measured retrieval rankings](evals/results/synthetic_rag.json), [claim-verification probe](evals/results/synthetic_claim_probe.json),
  and [bid and conversation trace](evals/results/local_workflow_demo.json)
- [Correlated browser-to-approval trace](evals/results/local_browser_trace.json)
- [Local timing smoke](evals/results/local_ops_smoke.json). Across two suitable runs,
  median time to review was 7.76 seconds with 2,701 median reported LLM tokens.
  Two risky runs skipped in a median 3.02 seconds with zero LLM tokens.
- [Operating instructions and recovery](docs/RUNBOOK.md) and [assignment requirement tracker](docs/IMPLEMENTATION_CHECKLIST.md)

The workspace uses original starter fixtures and an explicitly synthetic retrieval benchmark.
The official GigSim assets, full persona evaluation, production authentication and public
deployment remain open. See the tracker for verified local features and assignment gaps.
