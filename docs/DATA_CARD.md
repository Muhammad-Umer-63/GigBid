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

## Phase B synthetic retrieval development set

`data/synthetic_rag/portfolio.json` adds 24 fictional portfolio items across AI/ML,
full-stack and data analyst profiles. The original starter case remains indexed and the
files in `data/sample/` were preserved. The 25 evidence items yield 27 chunks with the
current 80-word window and 15-word overlap. The added manifest includes fictional dates,
project, client industry, skills and outcome labels. The source, ID and word offsets
remain available for tracing retrieved chunks back to a document.

The corpus includes inline structured fields and text loaded from a Markdown README,
a text CV and a Python source excerpt. The Python fixture is read as text. JSON records
illustrate case studies, reviews and past proposals. The PDF loader extracts an existing
text layer. Scanned CVs need a separate OCR step. No official PDF persona corpus, external
GitHub ingestion or portfolio upload interface was available.

`evals/datasets/synthetic_rag_dev.json` has 16 queries with positive judgments and
3 queries outside the synthetic portfolio. Three of the 16 contain compound requirements.
The labels were authored with the corpus by the same assistant before running retrieval.
Grade 2 is direct evidence and grade 1 is partial relevance. Shared authorship and a
small corpus limit generalization. The negative queries have no known relevant items
and their abstention is reported separately from ranking metrics.

The local SQLite vector cache is ignored under `data/processed/`. The stored vectors use
the local Ollama model. The public MiniLM ONNX reranker and tokenizer are cached under the
same ignored directory. The synthetic claim probe sends only its fictional claims and
retrieved sample summaries to the configured verifier when running in hosted mode.
The measured results in `evals/results/synthetic_rag.json` and
`evals/results/synthetic_claim_probe.json` are local development evidence.
