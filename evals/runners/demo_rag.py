"""Exercise real Portfolio MCP RAG and an evidence verifier with a synthetic draft."""

import argparse
import asyncio
import json
from collections import Counter
from pathlib import Path

from agent.mcp_client import build_mcp_client, get_agent_tools, invoke_tool
from agent.settings import build_chat_model
from rag.retriever import VARIANTS
from rag.verify import sanitize_draft, verify_claims

PROBE = (
    "I built a reproducible classification experiment in Python using scikit-learn [evidence-001]. "
    "I deployed that model to 12 banks [evidence-001]. "
    "I evaluated that coursework with precision, recall and a confusion matrix [evidence-001]. "
    "For this job I would create a confusion matrix and report minority-class recall."
)


async def run_demo(variant: str, *, local: bool = False) -> dict:
    client = build_mcp_client(marketplace_mode="local_mock", portfolio_variant=variant)
    tools = {tool.name: tool for tool in await get_agent_tools(client, "writer")}
    search = tools["search_evidence"]
    query = {"requirement": "Celery dispatch on Redis with retry and idempotency", "k": 5}
    ranked = await invoke_tool(search, query, call_id="rag-ranking")
    scope = {"requirement": "Python churn classification", "k": 3,
             "filters": {"freelancer_id": "sample-ai-engineer"}}
    evidence = (await invoke_tool(search, scope, call_id="rag-proof"))["evidence"]
    if not any(item["evidence_id"] == "evidence-001" for item in evidence):
        raise ValueError("The expected synthetic evidence fixture was not retrieved.")
    model = build_chat_model("claim_verifier", local=local)
    verdicts = await verify_claims(PROBE, evidence, chat=model)
    sanitized, ids = sanitize_draft(verdicts)
    statuses = Counter(verdict.status for verdict in verdicts)
    return {
        "scope": "synthetic local development only",
        "variant": variant,
        "verifier": model.model if local else model.model_name,
        "mcp": {"transport": "stdio", "tool": search.name, "arguments": query,
                "ranked_ids": [row["evidence_id"] for row in ranked["evidence"]],
                "claim_evidence": [row["evidence_id"] for row in evidence]},
        "original": PROBE,
        "claims": [verdict.model_dump() for verdict in verdicts],
        "verdict_counts": dict(statuses),
        "sentences_removed": len({verdict.sentence_id for verdict in verdicts
                                  if verdict.status in {"partly_supported", "unsupported"}}),
        "sanitized": sanitized,
        "evidence_ids": ids,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=VARIANTS, default="v2")
    parser.add_argument("--local", action="store_true", help="Verify using the configured Ollama chat model.")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = json.dumps(asyncio.run(run_demo(args.variant, local=args.local)), indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
