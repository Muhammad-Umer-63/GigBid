"""JSON-compatible checkpoint fields and reducers shared by the workflows."""

import operator
from typing import Annotated, Any, TypedDict

JSON = dict[str, Any]


class RunState(TypedDict, total=False):
    thread_id: str
    job_id: str
    status: str
    approval: JSON
    draft_receipt: JSON
    preview: JSON
    reason: str
    trace: Annotated[list[JSON], operator.add]
    llm_tokens: Annotated[int, operator.add]


class GigBidState(RunState, total=False):
    freelancer_id: str
    job: JSON
    job_spec: JSON
    risk_report: JSON
    fit_report: JSON
    decision: JSON
    evidence: list[JSON]
    price_quote: JSON
    proposal_draft: JSON
    verified_draft: JSON
    claim_verification: JSON
    critique: JSON
    compliance_verdict: JSON
    revisions: int
    revision_feedback: list[str]
    editing: bool


class ConversationState(RunState, total=False):
    incoming_message: str
    interview_day: str
    liaison_report: JSON
    message_draft: JSON
    claim_verification: JSON
    compliance_verdict: JSON
    editing: bool


def event(node: str, **details: Any) -> list[JSON]:
    return [{"node": node, **details}]
