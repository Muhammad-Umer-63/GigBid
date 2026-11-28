"""Normalized vectors, cosine ranking, evidence deduplication and MMR."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from rag.ingest.portfolio import Chunk


@dataclass(frozen=True)
class Hit:
    row: int
    score: float


def unit_vectors(vectors: np.ndarray) -> np.ndarray:
    lengths = np.linalg.norm(vectors, axis=-1, keepdims=True)
    if not np.isfinite(vectors).all() or np.any(lengths == 0):
        raise ValueError("Embeddings must be finite nonzero vectors.")
    return vectors / lengths


def cosine_similarity(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    return unit_vectors(left) @ unit_vectors(right).T


def unique_evidence(hits: Sequence[Hit], chunks: Sequence[Chunk], k: int) -> list[Hit]:
    by_id = {}
    for hit in hits:
        by_id.setdefault(chunks[hit.row].evidence_id, hit)
    return list(by_id.values())[:k]


def dense_rank(
    vectors: np.ndarray, query_vector: np.ndarray, rows: Sequence[int], chunks: Sequence[Chunk], k: int,
) -> list[Hit]:
    scores = vectors[list(rows)] @ query_vector
    hits = [Hit(row, float(score)) for row, score in zip(rows, scores, strict=True)]
    hits.sort(key=lambda hit: (-hit.score, chunks[hit.row].chunk_id))
    return unique_evidence(hits, chunks, k)


def mmr_select(
    hits: Sequence[Hit], vectors: np.ndarray, k: int, relevance_weight: float = 0.65,
) -> list[Hit]:
    if not 0 <= relevance_weight <= 1:
        raise ValueError("MMR relevance weight must be in [0, 1].")
    if not hits:
        return []
    low, high = min(hit.score for hit in hits), max(hit.score for hit in hits)
    relevance = {hit.row: (hit.score - low) / (high - low) if high != low else 1.0 for hit in hits}
    remaining = list(hits)
    selected = []
    while remaining and len(selected) < k:
        def score(hit: Hit) -> float:
            redundancy = max((float(vectors[hit.row] @ vectors[pick.row]) for pick in selected), default=0)
            return relevance_weight * relevance[hit.row] - (1 - relevance_weight) * max(0, redundancy)

        picked = max(remaining, key=score)
        selected.append(picked)
        remaining.remove(picked)
    return selected
