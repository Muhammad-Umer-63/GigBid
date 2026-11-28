# MCP Tool Inventory

## Local MCP inventory

The three FastMCP servers use stdio and are started by `agent/mcp_client.py`. The local process
boundary provides access to the caller who starts the server. An HTTP endpoint and HTTP auth
are pending. Portfolio uses starter fixtures. Marketplace and Workspace responses identify
their mode as `local_mock`.

Annotations are shown in the order `readOnlyHint`, `destructiveHint`, `idempotentHint`,
`openWorldHint`. All proposed writes are local drafts or tentative mock holds.

| Tool | Server | Access | Annotations | Auth | Purpose |
|---|---|---|---|---|---|
| `search_evidence` | Portfolio | Read | true / false / true / false | Local stdio | Configured RAG rank, with optional persona, type and skill filters |
| `get_case_study` | Portfolio | Read | true / false / true / false | Local stdio | Read a case study by evidence ID |
| `list_skills` | Portfolio | Read | true / false / true / false | Local stdio | Unique skills represented by evidence |
| `search_jobs` | Marketplace | Read | true / false / true / false | Local stdio | Search synthetic job titles, descriptions and skills |
| `get_job` | Marketplace | Read | true / false / true / false | Local stdio | Find a synthetic job by ID |
| `get_client_history` | Marketplace | Read | true / false / true / false | Local stdio | Find synthetic client history by ID |
| `get_connects_balance` | Marketplace | Read | true / false / true / false | Local stdio | Return the fixed mock balance |
| `list_messages` | Marketplace | Read | true / false / true / false | Local stdio | Validate the job ID and return the empty incoming-message fixture |
| `create_proposal_draft` | Marketplace | Local write | false / false / true / false | Local stdio | Preview or save a draft and report its hypothetical submission cost |
| `create_message_draft` | Marketplace | Local write | false / false / true / false | Local stdio | Preview or save a synthetic message draft |
| `list_free_slots` | Workspace | Read | true / false / true / false | Local stdio | List two daily synthetic PKT slots, excluding held slots |
| `create_interview_hold` | Workspace | Local write | false / false / true / false | Local stdio | Preview or reserve an available local slot |
| `create_email_draft` | Workspace | Local write | false / false / true / false | Local stdio | Preview or save a local email draft |

The `portfolio://case/{id}` and `portfolio://proposal/{id}` resource templates return full
JSON items when a matching record exists. Phase B adds synthetic proposals to the starter
case-study corpus. The `answer_screening_question` prompt gives a host reusable grounding and
citation instructions. The caller supplies evidence from the tools.

Every draft/hold tool defaults to `dry_run=true`. A preview returns the normalized payload
with no saved draft ID. Saving requires `dry_run=false` and an idempotency key. SQLite scopes
the key by tool. Repeating the same payload returns the original receipt and changing the
payload with the same key raises an error. A slot can have only one hold. The local marketplace
has no submit or send operations, and a proposal preview spends zero Connects.

`get_agent_tools()` filters by server and exact tool name. Scout gets job reads. Risk gets
client history. Fit, Writer, Critic and Claim Verifier get their Portfolio reads. Pricing gets
job search and balance. Client Liaison gets incoming messages, client history and calendar
availability. Analyst and Compliance get an empty list. Local writes are outside these
allowlists. The demonstration invokes the draft preview explicitly as the CLI operator.

## Assignment items to finish

The official GigSim service and API contract are missing from the workspace. Implementing
its adapter, `submit_proposal` and `send_message` in the simulator, HTTP bearer auth,
per-user rate limits and a redacted append-only audit log remains open. The local tool client
has a 10-second MCP response timeout for Marketplace and Workspace and 45 seconds for Portfolio
to cover cold embedding initialization. Bounded retries, backoff and queue/recovery UI remain open.

- **Official Upwork MCP, planned.** Use the marketplace operator's sanctioned integration for OAuth and platform-side confirmation.
- **GitHub MCP, planned.** Use GitHub's published integration for scoped access to portfolio repositories.

The in-memory contract tests use the MCP protocol to inspect 13 tool schemas and annotations,
load the case resource, render the prompt and exercise workspace holds. Separate tests cross
the subprocess stdio boundary. Inspector screenshots and the 40-task tool design study are
pending.
