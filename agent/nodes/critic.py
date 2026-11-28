"""Check the sanitized draft and return concrete revision feedback."""

from agent.handoffs import Critique, JobSpec, ProposalDraft
from agent.state import GigBidState, event


def critique_proposal(state: GigBidState) -> dict:
    draft = ProposalDraft.model_validate(state["verified_draft"])
    spec = JobSpec.model_validate(state["job_spec"])
    feedback = []
    if len(draft.cover_letter.split()) < 12:
        feedback.append("Use at least 12 words of relevant proposal text.")
    if len(draft.cover_letter.split()) > 140:
        feedback.append("Shorten the cover letter to 140 words or fewer.")
    if not draft.evidence_ids:
        feedback.append("Include one fully supported past-work statement from the supplied evidence.")
    if len(draft.screening_answers) != len(spec.screening_questions) or any(
        answer == "This answer needs review." for answer in draft.screening_answers
    ):
        feedback.append("Provide a supported or prospective answer to every screening question.")
    if any(len(answer.split()) > 150 or len(answer) > 6000 for answer in draft.screening_answers):
        feedback.append("Keep every screening answer under 150 words and 6,000 characters.")
    critique = Critique(accepted=not feedback, feedback=feedback)
    return {"critique": critique.model_dump(), "trace": event("critic", accepted=critique.accepted,
                                                              feedback=feedback)}
