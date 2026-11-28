import numpy as np
import pytest

from evals.runners.rag_eval import retrieval_metrics
from mcp_servers.portfolio.tools import EvidenceFilters, EvidenceItem
from rag.index.bm25 import bm25_rank
from rag.index.embeddings import cached_documents
from rag.index.vector import Hit, cosine_similarity, mmr_select, unit_vectors
from rag.ingest.portfolio import PortfolioDocument, chunk_document, load_documents
from rag.retriever import PortfolioRetriever
from rag.variants.v1_requirements import decompose_requirements
from rag.variants.v2_hybrid import reciprocal_rank_fusion


def document(identifier: str, title: str, text: str, freelancer: str = "persona"):
    return PortfolioDocument(EvidenceItem(
        evidence_id=identifier, freelancer_id=freelancer, type="case_study", title=title,
        summary=text, skills=["Python"], source="synthetic fixture",
    ), text, "Research", "Logistics")


def test_chunk_offsets_overlap_and_metadata():
    doc = document("a", "Project", "one two three four five six seven eight")
    chunks = chunk_document(doc, size=4, overlap=1)
    assert [(chunk.start_word, chunk.end_word) for chunk in chunks] == [(0, 4), (3, 7), (6, 8)]
    assert chunks[1].text.endswith("four five six seven")
    assert chunks[1].chunk_id == "a:3"
    assert chunks[1].metadata["source"] == "synthetic fixture"
    assert chunks[1].metadata["project"] == "Research"
    assert chunks[1].metadata["client_industry"] == "Logistics"
    with pytest.raises(ValueError):
        chunk_document(doc, size=4, overlap=4)


def test_corpus_contains_original_and_loads_documents_by_path():
    docs = {doc.item.evidence_id: doc for doc in load_documents()}
    assert "evidence-001" in docs
    assert "supplier references" in docs["syn-fastapi"].body
    assert "import Celery" in docs["syn-celery"].body
    assert "Synthetic profile" in docs["syn-cv"].body


def test_cosine_and_mmr():
    vectors = unit_vectors(np.array([[1.0, 0], [1.0, 0.01], [0, 1.0]]))
    scores = cosine_similarity(np.array([3.0, 0]), vectors)
    assert scores[0] == pytest.approx(1)
    assert scores[-1] == pytest.approx(0)
    ranked = [Hit(0, 1.0), Hit(1, 0.95), Hit(2, 0.8)]
    assert [hit.row for hit in mmr_select(ranked, vectors, 2, 0.3)] == [0, 2]


def test_bm25_and_rrf_prioritize_exact_terms_and_shared_ranks():
    docs = [
        document("a", "Queue", "Redis reminder tasks run nightly"),
        document("b", "Celery dispatcher", "Celery Celery retry job"),
        document("c", "Dashboard", "React dialog"),
    ]
    chunks = [chunk_document(doc)[0] for doc in docs]
    assert bm25_rank("Celery", chunks, [0, 1, 2], 3)[0].row == 1
    lists = [[Hit(0, 10), Hit(1, 9)], [Hit(2, 0.4), Hit(1, 0.2)]]
    fused = reciprocal_rank_fusion(lists, chunks, 3)
    assert fused[0].row == 1
    assert fused[0].score == pytest.approx(2 / 62)
    assert decompose_requirements("Build FastAPI routes and add React dialogs") == [
        "Build FastAPI routes", "add React dialogs",
    ]


def test_embedding_cache_uses_only_missing_input_and_model_digest(tmp_path):
    encoded = []

    def encode(texts):
        encoded.append(texts)
        return [[float(len(text)), 2.0] for text in texts]

    path = tmp_path / "embeddings.sqlite3"
    baseline = cached_documents(path, "model-digest", ["one", "second"], encode)
    updated = cached_documents(path, "model-digest", ["one", "changed"], encode)
    refreshed = cached_documents(path, "new-digest", ["one"], encode)
    assert encoded == [["one", "second"], ["changed"], ["one"]]
    assert updated[0].tolist() == baseline[0].tolist() == refreshed[0].tolist()


class ControlledEmbedder:
    def embed_documents(self, texts):
        return np.array([[1.0, 0.0] if "celery" in text.casefold() else [0.0, 1.0] for text in texts])

    def embed_queries(self, texts):
        return self.embed_documents(texts)


class ControlledReranker:
    def score(self, pairs):
        return [3 if "celery" in query.casefold() and "celery" in chunk.casefold() else -3
                for query, chunk in pairs]


def test_variants_filter_and_return_unique_document_ids():
    docs = [
        document("a", "Celery queue", "Celery workers use Redis. " * 40),
        document("b", "React UI", "Dashboard modal", "other-persona"),
    ]
    index = PortfolioRetriever(docs, ControlledEmbedder(), reranker=ControlledReranker())
    for variant in ("v0", "v1", "v2", "v3", "v8"):
        result = index.search("Celery worker", k=5, variant=variant,
                              filters=EvidenceFilters(freelancer_id="persona"))
        assert [hit.item.evidence_id for hit in result.evidence] == ["a"]
    assert len(index.chunks) > 2
    empty = index.search("Celery worker", filters=EvidenceFilters(freelancer_id="missing"))
    assert empty.evidence == []


def test_v8_corrective_retry_abstains_when_evidence_is_weak():
    doc = document("a", "Celery queue", "Celery on Redis")
    index = PortfolioRetriever([doc], ControlledEmbedder(), reranker=ControlledReranker())
    result = index.search("CAD drawings", variant="v8")
    assert result.corrected
    assert result.missing_requirements == ("CAD drawings",)
    assert result.evidence == []


def test_retrieval_metrics_with_graded_and_missing_hits():
    values = retrieval_metrics(["wrong", "weak", "wrong2", "strong"], {"strong": 2, "weak": 1})
    assert values["recall@5"] == pytest.approx(1)
    assert values["mrr@10"] == pytest.approx(0.5)
    assert 0 < values["ndcg@10"] < 1
    assert retrieval_metrics([], {"strong": 2}) == {"recall@5": 0.0, "mrr@10": 0.0, "ndcg@10": 0.0}
