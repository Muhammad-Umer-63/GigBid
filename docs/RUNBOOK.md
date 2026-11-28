# Runbook

## Local Windows demo

Run from the repository root. Ollama must be serving the `nomic-embed-text` model.
Set `GROQ_API_KEY` in the ignored root `.env` for the hosted Writer and Claim Verifier.
FastAPI starts and lists marketplace jobs without a Groq request. Keep the two services bound
to loopback. The current demo is single-user and has no application authentication.

**Terminal 1 — FastAPI**

```powershell
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
ollama list
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — Vite**

```powershell
$env:Path = 'C:\Program Files\nodejs;' + $env:Path
$env:npm_config_cache = (Resolve-Path .\.venv).Path + '\npm-cache'
npm.cmd --prefix apps/web ci
npm.cmd --prefix apps/web run dev
```

- Web workspace — [127.0.0.1:5173](http://127.0.0.1:5173/)
- FastAPI schema and routes — [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health — [127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### Check without changing data

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:5173/api/jobs
Invoke-RestMethod http://127.0.0.1:5173/api/evaluations/rag
```

Vite proxies relative `/api` paths to FastAPI on port 8000. When the adapter is unavailable,
the workspace shows an API error and job retry. A healthy listing plus a failing bid points
to the model, Portfolio MCP or embedding path. Check Ollama and the API terminal, then
start a new analysis if a failed run has no pending interrupt. A 409 on approval indicates
an outdated or invalid action. Refresh the same URL to reload the current review.

The URL contains both the job and thread ID. Reloading that URL restores the latest
checkpoint. The current defaults use `data/processed/graph_checkpoints.sqlite3` for
checkpoints and `data/processed/mcp_mock.sqlite3` for drafts. Preserve both to resume
pending approvals and preserve saved receipts. Stop both terminals with Ctrl+C.

### Build and verify

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
npm.cmd --prefix apps/web run gen:api
npm.cmd --prefix apps/web run build
npm.cmd --prefix apps/web run test:e2e -- --reporter=list
```

The generator needs FastAPI running and refreshes the tracked TypeScript schema. The
browser tests need both servers, installed Chrome, Ollama and the backend Groq credential.
They exercise actual local workflows and leave only synthetic data. `npm.cmd --prefix
apps/web run preview` serves the production build on port 4173 with the same API proxy.
Public deployment and production process management remain Phase E work.
