"""V1: decompose compound requirements, retrieve each, and merge."""

import re

from rag.variants.v2_hybrid import reciprocal_rank_fusion


def decompose_requirements(query: str) -> list[str]:
    parts = re.split(r"\s*(?:[;\n]|,(?:\s*and\b)?|\band\b)\s*", query, flags=re.IGNORECASE)
    distinct = dict.fromkeys(part.strip(" .-") for part in parts if len(part.split()) >= 2)
    return list(distinct)[:5] or [query]


def retrieve(query, index, k=5):
    parts = list(dict.fromkeys([query, *decompose_requirements(query)]))
    return reciprocal_rank_fusion(index.dense(parts, k), index.chunks, k)
