"""Read-only MCP tools, resource templates and a portfolio prompt."""

from collections.abc import Callable, Sequence
from os import getenv
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, StringConstraints

from agent.marketplace_port import Identifier
from agent.settings import load_prompt
from mcp_servers.local_support import READ_ONLY
from mcp_servers.portfolio.tools import (
    EvidenceFilters,
    EvidenceItem,
    EvidenceLimit,
    EvidenceType,
    keyword_search,
)
from rag.ingest.portfolio import load_documents
from rag.retriever import PortfolioRetriever

Requirement = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
PortfolioSearch = Callable[
    [str, int, EvidenceFilters, Sequence[EvidenceItem]], list[EvidenceItem],
]


class EvidenceResults(BaseModel):
    mode: Literal["local_mock"] = "local_mock"
    evidence: list[EvidenceItem]


class SkillResults(BaseModel):
    mode: Literal["local_mock"] = "local_mock"
    skills: list[str]


def build_server(*, search: PortfolioSearch | None = None) -> FastMCP:
    server = FastMCP("GigBid Portfolio (synthetic sample)", log_level="WARNING")
    documents = load_documents()
    items = [document.item for document in documents]
    by_id = {item.evidence_id: item for item in items}
    variant = getenv("GIGBID_RAG_VARIANT") or None
    retriever = None

    def find_evidence(id: str, expected_type: EvidenceType) -> EvidenceItem:
        item = by_id.get(id)
        if item is None or item.type != expected_type:
            raise ValueError(f"Unknown {expected_type} {id!r} in the synthetic portfolio.")
        return item

    @server.tool(annotations=READ_ONLY)
    def search_evidence(
        requirement: Requirement, k: EvidenceLimit = 5, filters: EvidenceFilters | None = None,
    ) -> EvidenceResults:
        """Find synthetic portfolio evidence for a requirement, with optional metadata filters."""
        nonlocal retriever
        if search is not None or variant == "keyword":
            return EvidenceResults(evidence=(search or keyword_search)(
                requirement, k, filters or EvidenceFilters(), items,
            ))
        if retriever is None:
            retriever = PortfolioRetriever(documents)
        result = retriever.search(requirement, k, variant=variant, filters=filters)
        return EvidenceResults(evidence=[hit.item for hit in result.evidence])

    @server.tool(annotations=READ_ONLY)
    def get_case_study(id: Identifier) -> EvidenceItem:
        """Read one synthetic case study by its portfolio evidence ID."""
        return find_evidence(id, "case_study")

    @server.tool(annotations=READ_ONLY)
    def list_skills() -> SkillResults:
        """List unique skills with sample portfolio evidence."""
        return SkillResults(skills=sorted({skill for item in items for skill in item.skills}, key=str.casefold))

    @server.resource("portfolio://case/{id}", mime_type="application/json")
    def case_resource(id: str) -> str:
        """Read the full case-study fixture as JSON."""
        return find_evidence(id, "case_study").model_dump_json()

    @server.resource("portfolio://proposal/{id}", mime_type="application/json")
    def proposal_resource(id: str) -> str:
        """Read the full historical proposal fixture as JSON if available."""
        return find_evidence(id, "proposal").model_dump_json()

    @server.prompt()
    def answer_screening_question(question: str) -> str:
        """Draft a concise screening answer from supplied portfolio evidence."""
        return load_prompt("screening_question_v1.md").format(question=question)

    return server


if __name__ == "__main__":
    build_server().run(transport="stdio")
