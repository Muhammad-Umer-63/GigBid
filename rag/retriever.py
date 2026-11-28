"""Choose a retrieval variant and rank eligible portfolio items."""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property

import numpy as np

from agent.settings import load_config
from mcp_servers.local_support import DATA_ROOT
from mcp_servers.portfolio.tools import EvidenceFilters, EvidenceItem
from rag.index.embeddings import NomicEmbedder
from rag.index.vector import Hit, dense_rank, mmr_select, unit_vectors
from rag.ingest.portfolio import PortfolioDocument, chunk_document, load_documents
from rag.variants import v0_naive, v1_requirements, v2_hybrid, v3_rerank, v8_corrective

VARIANTS = {
    "v0": v0_naive.retrieve,
    "v1": v1_requirements.retrieve,
    "v2": v2_hybrid.retrieve,
    "v3": v3_rerank.retrieve,
    "v8": v8_corrective.retrieve,
}


@dataclass(frozen=True)
class RankedEvidence:
    item: EvidenceItem
    chunk_id: str
    score: float


@dataclass(frozen=True)
class SearchResult:
    evidence: list[RankedEvidence]
    corrected: bool = False
    missing_requirements: tuple[str, ...] = ()


@dataclass(frozen=True)
class EligibleIndex:
    retriever: "PortfolioRetriever"
    rows: list[int]

    @property
    def chunks(self):
        return self.retriever.chunks

    @property
    def reranker(self):
        return self.retriever.reranker

    @property
    def rerank_pool(self):
        return self.retriever.settings["reranker"]["candidates"]

    @property
    def correction_threshold(self):
        return self.retriever.settings["correction_threshold"]

    def dense(self, queries: Sequence[str], k: int) -> list[list[Hit]]:
        vectors = self.retriever.query_vectors(queries)
        return [dense_rank(self.retriever.vectors, vector, self.rows, self.chunks, k) for vector in vectors]


class PortfolioRetriever:
    def __init__(self, documents: Sequence[PortfolioDocument], embedder=None, *, reranker=None):
        config = load_config()
        self.settings = config["rag"]
        self.items = {doc.item.evidence_id: doc.item for doc in documents}
        self.chunks = [
            chunk for doc in documents
            for chunk in chunk_document(doc, self.settings["chunk_words"], self.settings["overlap_words"])
        ]
        if not self.chunks:
            raise ValueError("The portfolio has no indexable chunks.")
        if embedder is None:
            embedding = config["models"]["embeddings"]
            embedder = NomicEmbedder(
                embedding["model"], embedding["base_url"], DATA_ROOT / "processed" / "rag_embeddings.sqlite3",
            )
        self.embedder = embedder
        self.vectors = unit_vectors(embedder.embed_documents([chunk.text for chunk in self.chunks]))
        self._reranker = reranker
        self._query_cache: dict[str, np.ndarray] = {}

    @cached_property
    def reranker(self):
        return self._reranker if self._reranker is not None else v3_rerank.MiniLMCrossEncoder()

    def query_vectors(self, queries: Sequence[str]) -> list[np.ndarray]:
        missing = list(dict.fromkeys(query for query in queries if query not in self._query_cache))
        if missing:
            vectors = unit_vectors(self.embedder.embed_queries(missing))
            self._query_cache.update(zip(missing, vectors, strict=True))
        return [self._query_cache[query] for query in queries]

    def search(
        self, query: str, k: int = 5, *, variant: str | None = None,
        filters: EvidenceFilters | None = None, mmr: bool | None = None,
    ) -> SearchResult:
        if not query.strip() or k < 1:
            raise ValueError("Search needs a query and at least one result.")
        variant = variant or self.settings["variant"]
        search = VARIANTS[variant]
        filters = filters or EvidenceFilters()
        wanted = {value.casefold() for value in filters.skills}
        allowed = {
            item.evidence_id for item in self.items.values()
            if (not filters.freelancer_id or item.freelancer_id == filters.freelancer_id)
            and (not filters.type or item.type == filters.type)
            and wanted.issubset(skill.casefold() for skill in item.skills)
        }
        rows = [row for row, chunk in enumerate(self.chunks) if chunk.evidence_id in allowed]
        if not rows:
            return SearchResult([])
        index = EligibleIndex(self, rows)
        use_mmr = self.settings["mmr"] if mmr is None else mmr
        output = search(query, index, max(k, 15) if use_mmr else k)
        corrected, missing = False, ()
        if variant == "v8":
            hits = output["accepted"]
            corrected, missing = output["corrected"], tuple(output["missing"])
        else:
            hits = output
        if use_mmr:
            hits = mmr_select(hits, self.vectors, k, self.settings["mmr_relevance_weight"])
        return SearchResult([
            RankedEvidence(self.items[self.chunks[hit.row].evidence_id], self.chunks[hit.row].chunk_id, hit.score)
            for hit in hits
        ], corrected, missing)


def build_retriever() -> PortfolioRetriever:
    return PortfolioRetriever(load_documents())
