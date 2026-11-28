"""Generate one structured proposal using the verified input boundary."""

from agent.handoffs import DraftContent, ProposalDraft
from agent.state import GigBidState, event


async def write_proposal(state: GigBidState, services) -> dict:
    response, tokens = await services.generate("writer", DraftContent, "bid_writer_v1.md", {
        "job": state["job_spec"], "price": state["price_quote"], "evidence": state["evidence"],
        "revision_feedback": state.get("revision_feedback", []),
    })
    draft = ProposalDraft(job_id=state["job_id"], cover_letter=response.cover_letter,
                          screening_answers=response.screening_answers)
    return {"proposal_draft": draft.model_dump(), "llm_tokens": tokens,
            "trace": event("writer", revision=state.get("revisions", 0), tokens=tokens)}
