"""Hand-written bid graph, including bounded revisions and a durable review gate."""

from functools import partial

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from agent.handoffs import (
    BidDecision,
    ComplianceVerdict,
    Critique,
    FitReport,
    PriceQuote,
    ProposalDraft,
    RiskReport,
)
from agent.marketplace_port import ProposalDraftInput
from agent.nodes.analyst import analyze_job
from agent.nodes.approval import draft_key, review
from agent.nodes.claim_verifier import verify_proposal
from agent.nodes.compliance import check_proposal
from agent.nodes.critic import critique_proposal
from agent.nodes.fit_matcher import match_fit
from agent.nodes.pricing import quote_price
from agent.nodes.risk_assessor import assess_risk
from agent.nodes.scout import scout
from agent.nodes.writer import write_proposal
from agent.settings import load_config
from agent.state import GigBidState, event

PARALLEL_NODES = ("analyst", "risk_assessor", "fit_matcher")


def split_analysis(state: GigBidState) -> list[Send]:
    branch = {"job": state["job"], "freelancer_id": state["freelancer_id"]}
    return [Send(node, branch) for node in PARALLEL_NODES]


def decide_bid(state: GigBidState, thresholds: dict) -> dict:
    risk = RiskReport.model_validate(state["risk_report"])
    fit = FitReport.model_validate(state["fit_report"])
    if risk.score >= thresholds["maximum_risk_score"]:
        decision = BidDecision(action="skip", reason=risk.explanation)
    elif fit.score < thresholds["minimum_fit_score"] or not fit.evidence_ids:
        decision = BidDecision(action="skip", reason="Insufficient matching portfolio evidence.")
    else:
        decision = BidDecision(action="bid", reason="Fit and risk meet the configured cutoffs.")
    return {"decision": decision.model_dump(),
            "status": "skipped" if decision.action == "skip" else "running",
            "reason": decision.reason, "trace": event("decision", **decision.model_dump())}


def skip_price(state: GigBidState) -> dict:
    decision = BidDecision(action="skip", reason="Budget, currency or mock Connects cannot support this bid.")
    return {"decision": decision.model_dump(), "status": "skipped", "reason": decision.reason,
            "trace": event("price_skip", reason=decision.reason)}


def route_critique(state: GigBidState, max_revisions: int, max_tokens: int) -> str:
    if state.get("llm_tokens", 0) >= max_tokens:
        return "block"
    if Critique.model_validate(state["critique"]).accepted:
        return "compliance"
    if not state.get("editing") and state.get("revisions", 0) < max_revisions:
        return "revise"
    return "block"


def revise(state: GigBidState) -> dict:
    count = state.get("revisions", 0) + 1
    return {"revisions": count, "revision_feedback": state["critique"]["feedback"],
            "trace": event("revise", revision=count)}


def block(state: GigBidState, max_tokens: int) -> dict:
    if state.get("llm_tokens", 0) >= max_tokens:
        reason = "The recorded token budget was exhausted."
    elif state.get("compliance_verdict", {}).get("violations"):
        reason = "Compliance blocked the draft: " + ", ".join(state["compliance_verdict"]["violations"])
    else:
        reason = "Draft requires attention: " + " ".join(state.get("critique", {}).get("feedback", []))
    return {"status": "needs_attention", "reason": reason, "trace": event("block", reason=reason)}


async def preview_proposal(state: GigBidState, services) -> dict:
    draft = ProposalDraft.model_validate(state["verified_draft"])
    payload = ProposalDraftInput.model_validate(draft.model_dump(exclude={"status"}))
    result = await services.draft("create_proposal_draft", {
        "payload": payload.model_dump(), "idempotency_key": draft_key("bid", state["thread_id"]),
        "dry_run": True,
    }, call_id="bid-preview")
    return {"preview": result["draft"], "status": "pending_approval", "reason": "Awaiting human review.",
            "trace": event("dry_run", mode=result["mode"], connects=result["draft"]["connects_if_submitted"])}


def approve_proposal(state: GigBidState) -> dict:
    approval = review({
        "kind": "bid", "thread_id": state["thread_id"], "job_id": state["job_id"],
        "preview": state["preview"], "job": state["job_spec"], "risk": state["risk_report"],
        "fit": state["fit_report"], "price": state["price_quote"], "evidence": state["evidence"],
        "claim_verification": state["claim_verification"], "critique": state["critique"],
    })
    update = {"approval": approval.model_dump(), "trace": event("human_approval", action=approval.action)}
    if approval.action == "edit":
        edited = ProposalDraft.model_validate(state["verified_draft"]).model_copy(
            update={"cover_letter": approval.text, "evidence_ids": []},
        )
        return {**update, "proposal_draft": edited.model_dump(), "status": "running", "editing": True}
    if approval.action == "reject":
        return {**update, "status": "rejected", "reason": approval.reason or "Reviewer rejected the draft."}
    return {**update, "status": "approved", "reason": "Reviewer approved the preview."}


async def save_proposal(state: GigBidState, services) -> dict:
    if state["status"] != "approved" or state["approval"]["action"] != "approve":
        raise RuntimeError("A proposal draft requires explicit approval.")
    result = await services.draft("create_proposal_draft", {
        "payload": state["preview"]["payload"], "idempotency_key": draft_key("bid", state["thread_id"]),
        "dry_run": False,
    }, call_id="bid-save")
    receipt = result["draft"]
    return {"draft_receipt": receipt, "status": "saved", "reason": "Approved synthetic draft saved.",
            "trace": event("save_local_draft", draft_id=receipt["draft_id"], connects_spent=receipt["connects_spent"])}


def build_bid_graph(services, checkpointer=None):
    settings = load_config()
    budgets = settings["budgets"]
    graph = StateGraph(GigBidState)
    graph.add_node("scout", partial(scout, services=services))
    graph.add_node("analyst", analyze_job)
    graph.add_node("risk_assessor", partial(assess_risk, services=services))
    graph.add_node("fit_matcher", partial(match_fit, services=services))
    graph.add_node("decide", partial(decide_bid, thresholds=settings["thresholds"]))
    graph.add_node("pricing", partial(quote_price, services=services, floor_usd=settings["thresholds"]["minimum_bid_usd"]))
    graph.add_node("price_skip", skip_price)
    graph.add_node("writer", partial(write_proposal, services=services))
    graph.add_node("claim_verification", partial(verify_proposal, services=services))
    graph.add_node("critic", critique_proposal)
    graph.add_node("revise", revise)
    graph.add_node("block", partial(block, max_tokens=budgets["max_tokens_per_job"]))
    graph.add_node("compliance", partial(check_proposal, patterns=settings["compliance"]))
    graph.add_node("dry_run", partial(preview_proposal, services=services))
    graph.add_node("human_approval", approve_proposal)
    graph.add_node("save_local_draft", partial(save_proposal, services=services))
    graph.add_edge(START, "scout")
    graph.add_conditional_edges("scout", split_analysis, list(PARALLEL_NODES))
    graph.add_edge(list(PARALLEL_NODES), "decide")
    graph.add_conditional_edges("decide", lambda state: state["decision"]["action"], {"bid": "pricing", "skip": END})
    graph.add_conditional_edges("pricing", lambda state: PriceQuote.model_validate(state["price_quote"]).feasible,
                                {True: "writer", False: "price_skip"})
    graph.add_edge("price_skip", END)
    graph.add_edge("writer", "claim_verification")
    graph.add_edge("claim_verification", "critic")
    graph.add_conditional_edges("critic", partial(
        route_critique, max_revisions=min(2, budgets["max_revisions"]), max_tokens=budgets["max_tokens_per_job"],
    ), {"revise": "revise", "compliance": "compliance", "block": "block"})
    graph.add_edge("revise", "writer")
    graph.add_conditional_edges("compliance", lambda state: ComplianceVerdict.model_validate(
        state["compliance_verdict"],
    ).allowed, {True: "dry_run", False: "block"})
    graph.add_edge("block", END)
    graph.add_edge("dry_run", "human_approval")
    graph.add_conditional_edges("human_approval", lambda state: state["approval"]["action"],
                                {"approve": "save_local_draft", "reject": END, "edit": "claim_verification"})
    graph.add_edge("save_local_draft", END)
    return graph.compile(checkpointer=checkpointer)
