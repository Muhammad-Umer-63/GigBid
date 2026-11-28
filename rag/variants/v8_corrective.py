"""V8: a bounded LangGraph retrieval subgraph with grading and one requery."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from rag.index.vector import Hit
from rag.variants.v1_requirements import decompose_requirements
from rag.variants.v2_hybrid import reciprocal_rank_fusion
from rag.variants.v2_hybrid import retrieve as hybrid_retrieve


class RetrievalState(TypedDict, total=False):
    candidates: list[Hit]
    accepted: list[Hit]
    missing: list[str]
    corrected: bool


def retrieve(query, index, k=5) -> RetrievalState:
    parts = decompose_requirements(query)
    pool = max(k, index.rerank_pool)

    def initial(state: RetrievalState) -> RetrievalState:
        return {"candidates": hybrid_retrieve(query, index, pool), "corrected": False}

    def grade(state: RetrievalState) -> RetrievalState:
        candidates = state["candidates"]
        pairs = [(part, index.chunks[hit.row].text) for part in parts for hit in candidates]
        logits = iter(index.reranker.score(pairs))
        per_part = [[next(logits) for _ in candidates] for _ in parts]
        threshold = index.correction_threshold
        missing = [
            part for part, scores in zip(parts, per_part, strict=True)
            if not any(score >= threshold for score in scores)
        ]
        accepted = []
        for hit, scores in zip(candidates, zip(*per_part), strict=True):
            score = max(scores)
            if score >= threshold:
                accepted.append(Hit(hit.row, score))
        accepted.sort(key=lambda hit: (-hit.score, index.chunks[hit.row].chunk_id))
        return {"accepted": accepted[:k], "missing": missing}

    def refine(state: RetrievalState) -> RetrievalState:
        rankings = [state["candidates"]]
        rankings.extend(hybrid_retrieve(part, index, pool) for part in state["missing"])
        candidates = reciprocal_rank_fusion(rankings, index.chunks, pool * len(rankings))
        return {"candidates": candidates, "corrected": True}

    def route(state: RetrievalState) -> str:
        return "refine" if state["missing"] and not state["corrected"] else END

    graph = StateGraph(RetrievalState)
    graph.add_node("initial", initial)
    graph.add_node("grade", grade)
    graph.add_node("refine", refine)
    graph.add_edge(START, "initial")
    graph.add_edge("initial", "grade")
    graph.add_conditional_edges("grade", route, {"refine": "refine", END: END})
    graph.add_edge("refine", "grade")
    return graph.compile().invoke({})
