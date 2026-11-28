"""Apply the local subset of the illustrative starter policy."""

import re

from agent.handoffs import ComplianceVerdict, ProposalDraft
from agent.state import GigBidState, event

ISO_DATE_TIME = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b")


def check_text(text: str, patterns: dict[str, str]) -> ComplianceVerdict:
    violations = [
        rule for rule, pattern in patterns.items()
        if re.search(pattern, ISO_DATE_TIME.sub(" ", text) if rule == "contact_phone" else text, re.IGNORECASE)
    ]
    return ComplianceVerdict(allowed=not violations, violations=violations)


def check_proposal(state: GigBidState, patterns: dict[str, str]) -> dict:
    draft = ProposalDraft.model_validate(state["verified_draft"])
    result = check_text("\n".join([draft.cover_letter, *draft.screening_answers]), patterns)
    return {"compliance_verdict": result.model_dump(),
            "trace": event("compliance", allowed=result.allowed, violations=result.violations)}
