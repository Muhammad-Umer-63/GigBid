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
