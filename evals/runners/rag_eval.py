"""Compare retrieval variants on the checked-in synthetic judged queries."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean

from agent.settings import PROJECT_ROOT
from rag.ingest.portfolio import load_documents
from rag.retriever import VARIANTS, PortfolioRetriever

DATASET = PROJECT_ROOT / "evals" / "datasets" / "synthetic_rag_dev.json"
RESULT = PROJECT_ROOT / "evals" / "results" / "synthetic_rag.json"


def retrieval_metrics(ranked: list[str], grades: dict[str, int]) -> dict[str, float]:
    ranked = list(dict.fromkeys(ranked))
    relevant = {evidence for evidence, grade in grades.items() if grade > 0}
    if not relevant:
        raise ValueError("Ranking metrics require positive labels.")
    recall = len(relevant.intersection(ranked[:5])) / len(relevant)
    mrr = next((1 / rank for rank, item in enumerate(ranked[:10], 1) if item in relevant), 0.0)

    def dcg(scores: list[int]) -> float:
        return sum((2**grade - 1) / math.log2(rank + 1) for rank, grade in enumerate(scores[:10], 1))

    ideal = dcg(sorted(grades.values(), reverse=True))
    return {
        "recall@5": recall,
        "mrr@10": mrr,
        "ndcg@10": dcg([grades.get(item, 0) for item in ranked]) / ideal,
    }


def evaluate() -> dict:
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    documents = load_documents()
    index = PortfolioRetriever(documents)
    known_ids = set(index.items)
    if any(set(row["relevance"]) - known_ids for row in dataset):
        raise ValueError("Synthetic labels reference missing evidence.")
    corpus = [{
        "item": doc.item.model_dump(mode="json"),
        "body": doc.body,
        "project": doc.project,
        "client_industry": doc.client_industry,
    } for doc in documents]
    report = {
        "dataset": DATASET.relative_to(PROJECT_ROOT).as_posix(),
        "scope": "synthetic development set only",
        "dataset_sha256": hashlib.sha256(DATASET.read_bytes()).hexdigest(),
        "corpus_sha256": hashlib.sha256(json.dumps(corpus, sort_keys=True).encode()).hexdigest(),
        "evidence_count": len(known_ids),
        "chunk_count": len(index.chunks),
        "positive_queries": sum(bool(row["relevance"]) for row in dataset),
        "negative_queries": sum(not row["relevance"] for row in dataset),
        "embedding_model": index.embedder.model,
        "embedding_digest": index.embedder.digest,
        "dimension": index.vectors.shape[1],
        "settings": index.settings,
        "variants": {},
    }
    for name, variant, mmr in [(key, key, False) for key in VARIANTS] + [("v2+mmr", "v2", True)]:
        per_query = []
        for row in dataset:
            result = index.search(row["query"], k=10, variant=variant, mmr=mmr)
            ranked = [hit.item.evidence_id for hit in result.evidence]
            metrics = retrieval_metrics(ranked, row["relevance"]) if row["relevance"] else None
            per_query.append({
                "id": row["id"], "ranking": ranked, "metrics": metrics,
                "corrected": result.corrected, "missing_requirements": result.missing_requirements,
            })
        positive = [row["metrics"] for row in per_query if row["metrics"] is not None]
        negative = [row for row in per_query if row["metrics"] is None]
        aggregate = {metric: round(fmean(row[metric] for row in positive), 6) for metric in positive[0]}
        aggregate["compound_recall@5"] = round(fmean(
            row["metrics"]["recall@5"] for row in per_query if row["id"].startswith("compound-")
        ), 6)
        aggregate["negative_abstentions"] = sum(not row["ranking"] for row in negative)
        aggregate["corrective_retries"] = sum(row["corrected"] for row in per_query)
        report["variants"][name] = {"aggregate": aggregate, "queries": per_query}
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=RESULT)
    args = parser.parse_args()
    report = evaluate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for name, result in report["variants"].items():
        print(name, result["aggregate"])
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
