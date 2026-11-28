"""V2: combine independent dense and lexical rankings with RRF."""

from collections import defaultdict
from collections.abc import Sequence

from rag.index.bm25 import bm25_rank
from rag.index.vector import Hit
from rag.ingest.portfolio import Chunk


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[Hit]], chunks: Sequence[Chunk], k: int, constant: int = 60,
) -> list[Hit]:
    totals: dict[str, float] = defaultdict(float)
    best: dict[str, tuple[int, int]] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, 1):
            evidence_id = chunks[hit.row].evidence_id
            totals[evidence_id] += 1.0 / (constant + rank)
            if evidence_id not in best or rank < best[evidence_id][0]:
                best[evidence_id] = (rank, hit.row)
    ordered = sorted(totals, key=lambda evidence_id: (-totals[evidence_id], best[evidence_id][0], evidence_id))
    return [Hit(best[evidence_id][1], totals[evidence_id]) for evidence_id in ordered[:k]]


def retrieve(query, index, k=5):
    dense = index.dense([query], k)[0]
    lexical = bm25_rank(query, index.chunks, index.rows, k)
    return reciprocal_rank_fusion([dense, lexical], index.chunks, k)
