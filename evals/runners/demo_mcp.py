"""Demonstrate three real stdio MCP connections and one model-backed local draft preview."""

import argparse
import asyncio
import json
from datetime import date
from typing import Any

from groq import APIError
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field

from agent.mcp_client import build_mcp_client, get_agent_tools, invoke_tool
from agent.settings import build_chat_model, load_prompt
from rag.verify import sanitize_draft, verify_sections


class DemoDraft(BaseModel):
    cover_letter: str = Field(description="Brief cover letter with inline evidence IDs.")
    screening_answer: str = Field(description="Answer to the question.")
    evidence_ids: list[str] = Field(description="Portfolio evidence IDs used in the draft.")


async def run_demo(*, local: bool = False) -> dict[str, Any]:
    client = build_mcp_client(marketplace_mode="local_mock")
    scout = {tool.name: tool for tool in await get_agent_tools(client, "scout")}
    writer = {tool.name: tool for tool in await get_agent_tools(client, "writer")}
    liaison = {tool.name: tool for tool in await get_agent_tools(client, "client_liaison")}
    steps = []

    async def call(role, server, tool, arguments):
        call_id = f"demo-{len(steps) + 1}"
        result = await invoke_tool(tool, arguments, call_id=call_id)
        steps.append({
            "transport": "stdio", "server": server, "role": role, "tool": tool.name,
            "call_id": call_id, "arguments": arguments, "structured_result": result,
        })
        return result

    job_result = await call("scout", "marketplace", scout["get_job"], {"job_id": "sample-job-001"})
    job = job_result["job"]
    evidence_result = await call("writer", "portfolio", writer["search_evidence"], {
        "requirement": job["title"], "k": 3, "filters": {"freelancer_id": "sample-ai-engineer"},
    })
    evidence = evidence_result["evidence"]
    await call("client_liaison", "workspace", liaison["list_free_slots"], {"day": date.today().isoformat()})

    prompt = await client.get_prompt(
        "portfolio", "answer_screening_question", arguments={"question": job["screening_questions"][0]},
    )
    chat = build_chat_model("writer", local=local)
    hosted = isinstance(chat, ChatGroq)
    structured = (
        chat.with_structured_output(DemoDraft, method="json_schema", strict=True, include_raw=True)
        if hosted else chat.with_structured_output(DemoDraft, include_raw=True)
    )
    try:
        response = await structured.ainvoke([
            SystemMessage(content=load_prompt("mcp_draft_v1.md")),
            *prompt,
            HumanMessage(content=json.dumps({"job": job, "evidence": evidence})),
        ])
    except APIError as exc:
        raise RuntimeError(
            f"Groq inference failed ({type(exc).__name__}, HTTP {getattr(exc, 'status_code', 'n/a')})."
        ) from None
    draft = response["parsed"]
    if draft is None:
        raise ValueError("The model did not return a valid proposal draft.")
    known_ids = {item["evidence_id"] for item in evidence}
    if not draft.evidence_ids or not set(draft.evidence_ids) <= known_ids:
        raise ValueError("The model draft must cite only retrieved evidence IDs.")
    if not all(f"[{id}]" in draft.cover_letter for id in draft.evidence_ids):
        raise ValueError("The cover letter must contain its cited evidence IDs.")

    verification = await verify_sections(
        {"cover_letter": draft.cover_letter, "screening_answer": draft.screening_answer},
        evidence, chat=build_chat_model("claim_verifier", local=local),
    )
    cover_letter, cover_ids = sanitize_draft(verification["cover_letter"])
    screening_answer, screening_ids = sanitize_draft(verification["screening_answer"])
    if not cover_letter:
        raise ValueError("No cover-letter text passed claim verification.")

    operator = {tool.name: tool for tool in await client.get_tools(server_name="marketplace")}
    await call("demo_operator", "marketplace", operator["create_proposal_draft"], {
        "payload": {
            "job_id": job["job_id"],
            "cover_letter": cover_letter,
            "screening_answers": [screening_answer] if screening_answer else [],
            "evidence_ids": list(dict.fromkeys([*cover_ids, *screening_ids])),
        },
        "idempotency_key": "demo-proposal-preview",
        "dry_run": True,
    })
    return {
        "mode": "local_mock",
        "discovered_and_allowed": {
            "scout": list(scout), "writer": list(writer), "client_liaison": list(liaison),
        },
        "portfolio_prompt": "answer_screening_question",
        "model": {
            "provider": "groq" if hosted else "ollama",
            "name": chat.model_name if hosted else chat.model,
            "tokens": response["raw"].usage_metadata,
            "draft": draft.model_dump(),
        },
        "tool_calls": steps,
        "claim_verification": {
            name: [verdict.model_dump() for verdict in verdicts]
            for name, verdicts in verification.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="Run with the configured Ollama model.")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run_demo(local=args.local)), indent=2))


if __name__ == "__main__":
    main()
