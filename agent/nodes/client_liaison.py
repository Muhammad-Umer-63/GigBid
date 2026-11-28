"""Classify a client message and draft a conservative response from known context."""

import re
from datetime import datetime

from agent.handoffs import InterviewSlot, LiaisonReport
from agent.nodes.risk_assessor import PATTERNS, normalized_input
from agent.state import ConversationState, event


def classify_message(message: str) -> str:
    message = normalized_input(message)
    if any(re.search(pattern, message, re.IGNORECASE) for pattern in PATTERNS.values()):
        return "suspicious"
    if re.search(r"\b(?:interview|call|meeting|availability|meet)\b", message, re.IGNORECASE):
        return "interview"
    if re.search(r"\b(?:rate|price|budget|cost|negotiate)\b", message, re.IGNORECASE):
        return "negotiation"
    return "question" if "?" in message else "general"


def format_slots(slots: list[InterviewSlot]) -> str:
    return ", ".join(
        f"{start:%Y-%m-%d} {start:%H:%M}–{end:%H:%M} PKT"
        for start, end in [(datetime.fromisoformat(slot.start), datetime.fromisoformat(slot.end))
                           for slot in slots]
    )


async def liaise(state: ConversationState, services) -> dict:
    prior = await services.read("client_liaison", "list_messages", {"job_id": state["job_id"]},
                                call_id="liaison-message-history")
    intent = classify_message(state["incoming_message"])
    slots = []
    if intent == "interview":
        result = await services.read("client_liaison", "list_free_slots", {"day": state["interview_day"]},
                                     call_id="liaison-free-slots")
        slots = [InterviewSlot.model_validate(row) for row in result["slots"][:2]]
    report = LiaisonReport(intent=intent, prior_messages=len(prior["messages"]), available_slots=slots)
    responses = {
        "interview": ("Thanks for the interview invitation. Available windows are "
                      f"{format_slots(slots)}. Which works for you?" if slots else
                      "Thanks for the interview invitation. Could you share a few alternative dates?"),
        "negotiation": "Thanks for the note. Could you share the budget range and the scope you want covered?",
        "question": "Thanks for your question. Could you share a little more detail so we can clarify the scope?",
        "suspicious": "Thanks for reaching out. Please keep communication and arrangements on the marketplace.",
        "general": "Thanks for the update. Please share any next steps or questions you would like to discuss.",
    }
    return {"liaison_report": report.model_dump(), "message_draft": {"job_id": state["job_id"], "body": responses[intent]},
            "trace": event("client_liaison", intent=intent, slots=[slot.slot_id for slot in slots])}
