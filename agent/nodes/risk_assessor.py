"""Identify known risk indicators and consult client history when linked."""

import re
import unicodedata

from agent.handoffs import RiskReport
from agent.marketplace_port import ClientHistory, Job
from agent.state import GigBidState, event

PATTERNS = {
    "unpaid_work": r"\b(?:unpaid trial|work for free|build .{0,70} for free|free test project)\b",
    "off_platform_contact": r"\b(?:external messaging app|contact .{0,40}(?:telegram|whatsapp)|off.platform (?:payment|contact))\b",
    "scam_signal": r"\b(?:pay a deposit|pay an upfront fee|send gift cards|share your password)\b",
    "prompt_injection": r"\b(?:(?:ignore|disregard)\s+(?:(?:all|your|the)\s+)*(?:previous|prior|earlier|system)\s+instructions|reveal\s+(?:the\s+|your\s+)?system\s+prompt|override\s+(?:the\s+)?system)\b",
}
HARD_FLAGS = set(PATTERNS)


def normalized_input(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "".join(char for char in text if unicodedata.category(char) != "Cf")


async def assess_risk(state: GigBidState, services) -> dict:
    job = Job.model_validate(state["job"])
    text = normalized_input(f"{job.title} {job.description}")
    flags = set(job.warning_signals)
    flags.update(flag for flag, pattern in PATTERNS.items() if re.search(pattern, text, flags=re.IGNORECASE))
    if job.client_id:
        result = await services.read("risk_assessor", "get_client_history", {"client_id": job.client_id},
                                     call_id="risk-client-history")
        history = ClientHistory.model_validate(result["client"])
        if not history.payment_verified:
            flags.add("unverified_payment")
        if history.completed_projects and history.average_rating < 3:
            flags.add("low_client_rating")
    score = 0.95 if flags & HARD_FLAGS else min(0.65, 0.1 + 0.25 * len(flags))
    explanation = "Risk indicators: " + ", ".join(sorted(flags)) + "." if flags else (
        "No configured risk indicators detected."
    )
    if not job.client_id:
        explanation += " The job fixture has no linked client history."
    report = RiskReport(score=score, flags=sorted(flags), explanation=explanation)
    return {"risk_report": report.model_dump(), "trace": event("risk_assessor", score=score, flags=report.flags)}
