"""Remove unsupported draft sentences before Critic sees the proposal."""

from agent.handoffs import ProposalDraft
from agent.state import GigBidState, event
from rag.verify import sanitize_draft


async def verify_proposal(state: GigBidState, services) -> dict:
    draft = ProposalDraft.model_validate(state["proposal_draft"])
    sections = {"cover_letter": draft.cover_letter}
    sections.update({f"answer_{n}": answer for n, answer in enumerate(draft.screening_answers)})
    results, tokens = await services.verify(sections, state["evidence"])
    clean_cover, evidence_ids = sanitize_draft(results["cover_letter"])
    cleaned_answers = []
    for key in sections:
        if key == "cover_letter":
            continue
        answer, used_ids = sanitize_draft(results[key])
        cleaned_answers.append(answer or "This answer needs review.")
        evidence_ids.extend(used_ids)
    removed = sum(
        len({item.sentence_id for item in section if item.status in {"partly_supported", "unsupported"}})
        for section in results.values()
    )
    verified = draft.model_copy(update={"cover_letter": clean_cover, "screening_answers": cleaned_answers,
                                        "evidence_ids": list(dict.fromkeys(evidence_ids))})
    return {
        "verified_draft": verified.model_dump(), "llm_tokens": tokens,
        "claim_verification": {key: [item.model_dump() for item in section] for key, section in results.items()},
        "trace": event("claim_verification", removed_sentences=removed, evidence_ids=verified.evidence_ids,
                       tokens=tokens, edited=state.get("editing", False)),
    }
