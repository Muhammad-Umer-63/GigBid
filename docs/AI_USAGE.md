# AI Usage Disclosure

## Phase 0

Codex inspected the assignment and scaffold, diagnosed setuptools discovery, installed and checked
Python dependencies, tested the health route and local model endpoints, prepared the model YAML and
credential template, and drafted the setup and viva notes. The changes also include an `agent`
package marker and import formatting in three starter modules and their hand-off tests.

Codex first tried to extract the architecture diagram through `pypdf`'s image converter and hit a
missing Pillow dependency. It recovered by reading the PDF's embedded RGB stream directly and
viewing the decoded diagram. The student's own review and any corrections they identify should be
recorded here during later phases.

## Phase A

Codex implemented the local MCP servers and SQLite draft storage in `mcp_servers/`, the
marketplace interface, model settings, client and prompt templates in `agent/`, the CLI
demo in `evals/runners/demo_mcp.py`, the tests and schema snapshot in `tests/`, and the
Phase A setup and documentation updates.

The first Portfolio subprocess failed at import because the `EvidenceItem.date` field
shadowed the imported `date` type when Python 3.11 evaluated the annotation. Codex qualified
the type as `datetime.date`. It also corrected its initial assumption about the LangChain MCP
artifact and accessed `structured_content` as a dictionary key.

The first hosted draft attributed a confusion matrix to the freelancer's past coursework
even though the evidence only documented precision and recall. Codex tightened the prompt
and reran the demonstration. The later output states the confusion matrix as a proposed
method and cites the documented metrics as past work. It still includes a past-work sentence
in the screening answer despite a prospective-only instruction. The demo validates citation
IDs. The local Ollama run also loosely associates proposed methods with the coursework,
which illustrates the same limitation. Automated verification of each claim is planned for
Part B.

## Phase B

Codex implemented document loaders, provenance and fixed-word chunking in `rag/ingest/`,
the Ollama vector cache and ranking helpers in `rag/index/`, V0/V1/V2/V3/V8 and MMR in
`rag/variants/` and `rag/retriever.py`, and the verifier in `rag/verify.py`. It connected
these to the existing Portfolio MCP tool and CLI preview, authored the fictional corpus
and relevance judgments, and added tests and reproduction notes. The reranker is an
existing public MiniLM model. Its ONNX weights are downloaded from a pinned revision.

The initial decomposition discarded the full-query context. Codex identified the failure
and kept the original query as a ranking alongside extracted subqueries. MRR@10 improved
from 0.890625 to 0.921875 on the same small synthetic set. V1 still trailed the dense
baseline, including on the compound subset. This informed the choice to keep V2 as the
default. The labels and corpus share an author, so the student's independent review and
results on instructor data remain important.

The hosted Phase B draft reached preview. The explicit local Qwen run stopped when its
verdicts left an empty cover letter. Codex retained the verification gate and recorded
the local limitation.

## Phase C

Codex implemented the graph builders, node functions, structured hand-offs, checkpoint
service, CLI, integration tests, and trace summary. It exercised the hosted bid with real
Groq and Portfolio MCP and exercised the conversation graph with Marketplace and Workspace
MCP. Integration tests use deterministic model doubles to force failure and approval paths.
Those tests are distinct from the captured real-model demo.

The initial phone-number pattern in Compliance classified the digits in an ISO interview
date and time as a telephone number. The first real conversation run blocked the legitimate
reply. Codex excluded ISO date/time spans from that rule and added a regression test covering
both valid calendar text and contact details. The rerun reached approval and saved one local
message draft.

## Phase D

Codex built the typed FastAPI routes, OpenAPI-generated TypeScript schema, React/Vite
workspace, and browser and API tests. The web layer delegates workflow execution to
`WorkflowService`. It reads the same measured RAG artifact as the evaluation runner.

The first TypeScript build assumed that all FastAPI collections with default factories
would appear as required fields in the generated schema. The generator treated several
collections as optional. Codex fixed the consumers to handle missing lists and verdict
maps and supplied the default persona in the typed bid request. The production build then
passed with the generated types kept intact.

The first mobile browser check found that the evaluation table widened the page to
544 pixels on a 390-pixel viewport. Codex changed the narrow-screen grid to allow the
workspace to shrink. The table keeps horizontal scrolling inside its own container.

## Phase E

Codex added metadata-only operational tracing, bounded MCP read recovery, failure
messages and review retry controls, the browser smoke CI definition, injection
regressions, and the end-to-end walkthrough. It ran the local checks and timing
script. Public deployment and a remote GitHub Actions run remain open.

The first timing run found a suitability failure. The Writer kept adding the job
domain from the evidence title, while claim verification could substantiate only
the supplied summary. The graph exhausted its two revisions and stopped before
review. Codex limited the past-work sentence to the evidence summary and changed
the timing runner to keep unexpected graph outcomes for inspection. The first
alternate Vite launch also served the repository root and returned 404. Codex
restarted it with `apps/web` as the explicit Vite root.
