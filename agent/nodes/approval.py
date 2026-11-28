"""Pause workflows for review and keep local saves explicitly separate."""

from hashlib import sha256

from langgraph.types import interrupt

from agent.handoffs import ApprovalInput


def review(payload: dict) -> ApprovalInput:
    return ApprovalInput.model_validate(interrupt(payload))


def draft_key(kind: str, thread_id: str) -> str:
    return f"{kind}:{sha256(thread_id.encode()).hexdigest()}"
