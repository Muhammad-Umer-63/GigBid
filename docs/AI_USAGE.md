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
