# Data Card

## Phase A local data

| Source | Contents | Use and limitations |
|---|---|---|
| `data/sample/jobs.json` | Two synthetic jobs with descriptions, skills, budgets, timelines, screening questions, warning signals and Connects costs | Marketplace read and draft preview. There is no job-to-client ID in the fixture. |
| `data/sample/client_history.json` | One synthetic client with completed-project count, rating, verification flag and notes | Lookup by explicit sample client ID. The values have no predictive validation. |
| `data/sample/freelancers.json` | One synthetic AI/ML persona with skills, rates and availability | Persona example. Portfolio filtering uses the corresponding freelancer ID. |
| `data/sample/portfolio_items.json` | One synthetic coursework case study with evidence ID, summary, skills, source and outcome | Portfolio tool and case resource. The absent date is returned as `null`. There are no historical proposal items. |
| Local Marketplace adapter | Fixed balance of 100 and an empty incoming-message list | Demonstrates protocol behavior. The preview reports the cost from the job fixture and zero spent. |
| Local Workspace server | Two mock 30-minute slots per requested calendar day at 10:00 and 15:00 PKT | Availability, tentative holds and email drafts. The slot times are demo constants. |
| `data/policy_pack/marketplace_policy.md` | Illustrative starter policy | Instructor policy and policy update are missing. Compliance is pending. |

Saved local test drafts and holds use an ignored SQLite file at
`data/processed/mcp_mock.sqlite3` by default. Tests use isolated temporary databases.
The tool runner can generate a JSON trace under the ignored `data/processed/` directory.
Use synthetic contents during local demos. The hosted demo sends the sample job, evidence
and prompt to Groq with the locally configured account credential. The credential stays out
of the tool data and printed trace.

The supplied ZIP and workspace lack the official GigSim service and seed data, persona
corpora, historical jobs, and labeled developer evaluation set. No simulator outcomes or
evaluation metrics were generated in Phase A. The hidden evaluation set belongs to the
grader.
