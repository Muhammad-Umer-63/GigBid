"""Run or resume a local LangGraph thread from PowerShell."""

import argparse
import asyncio
import json
from datetime import date
from pathlib import Path

from agent.handoffs import ApprovalInput
from agent.workflows import DEFAULT_DB, WorkflowService


async def execute(args) -> dict | list[dict]:
    service = WorkflowService(args.checkpoint_db, mock_db=args.mock_db, local=args.local)
    if args.command == "bid":
        result = await service.start_bid(args.thread_id, args.job_id, freelancer_id=args.freelancer_id)
    elif args.command == "conversation":
        result = await service.start_conversation(args.thread_id, args.job_id, args.message, day=args.day)
    elif args.command == "resume":
        result = await service.resume(args.kind, args.thread_id, ApprovalInput(
            action=args.action, text=args.text, reason=args.reason, interrupt_id=args.interrupt_id,
        ))
    elif args.command == "history":
        return await service.history(args.kind, args.thread_id)
    else:
        result = await service.get_run(args.kind, args.thread_id)
    return result.model_dump(mode="json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint-db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--mock-db", type=Path)
    parser.add_argument("--local", action="store_true", help="Use the configured Ollama chat model.")
    parser.add_argument("--output", type=Path, help="Write the captured run as JSON.")
    commands = parser.add_subparsers(dest="command", required=True)
    bid = commands.add_parser("bid")
    bid.add_argument("thread_id")
    bid.add_argument("job_id")
    bid.add_argument("--freelancer-id", default="sample-ai-engineer")
    conversation = commands.add_parser("conversation")
    conversation.add_argument("thread_id")
    conversation.add_argument("job_id")
    conversation.add_argument("message")
    conversation.add_argument("--day", type=date.fromisoformat)
    for name in ("status", "history", "resume"):
        command = commands.add_parser(name)
        command.add_argument("kind", choices=("bid", "conversation"))
        command.add_argument("thread_id")
        if name == "resume":
            command.add_argument("action", choices=("approve", "reject", "edit"))
            command.add_argument("--text")
            command.add_argument("--reason")
            command.add_argument("--interrupt-id")
    args = parser.parse_args()
    output = json.dumps(asyncio.run(execute(args)), indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
