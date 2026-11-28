"""Okapi BM25 for the small local corpus."""

import math
import re
from collections import Counter
from collections.abc import Sequence

from rag.index.vector import Hit, unique_evidence
from rag.ingest.portfolio import Chunk


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+[+#]*", text.casefold())


def bm25_rank(query: str, chunks: Sequence[Chunk], rows: Sequence[int], k: int) -> list[Hit]:
    if not rows:
        return []
    values = [tokenize(chunks[row].text) for row in rows]
    frequencies = [Counter(words) for words in values]
    average_length = max(1.0, sum(map(len, values)) / len(values))
    terms = sorted(set(tokenize(query)))
    df = {term: sum(term in doc for doc in frequencies) for term in terms}
    idf = {term: math.log1p((len(rows) - count + 0.5) / (count + 0.5)) for term, count in df.items()}
    hits = []
    for row, words, counts in zip(rows, values, frequencies, strict=True):
        length_norm = 1.2 * (0.25 + 0.75 * len(words) / average_length)
        score = sum(idf[term] * (counts[term] * 2.2) / (counts[term] + length_norm) for term in terms)
        if score:
            hits.append(Hit(row, score))
    hits.sort(key=lambda hit: (-hit.score, chunks[hit.row].chunk_id))
    return unique_evidence(hits, chunks, k)
