"""Review and save a grounded synthetic client reply."""

from functools import partial

from langgraph.graph import END, START, StateGraph

from agent.marketplace_port import MessageDraftInput
from agent.nodes.approval import draft_key, review
from agent.nodes.client_liaison import liaise
from agent.nodes.compliance import check_text
from agent.settings import load_config
from agent.state import ConversationState, event
from rag.verify import sanitize_draft


async def verify_message_edit(state: ConversationState, services) -> dict:
    text = state["message_draft"]["body"]
    verdicts, tokens = await services.verify({"reply": text}, [])
    clean, _ = sanitize_draft(verdicts["reply"])
    return {"message_draft": {"job_id": state["job_id"], "body": clean}, "llm_tokens": tokens,
            "claim_verification": {"reply": [row.model_dump() for row in verdicts["reply"]]},
            "trace": event("verify_message_edit", retained=bool(clean), tokens=tokens)}


def check_reply(state: ConversationState, patterns: dict, max_tokens: int) -> dict:
    text = state["message_draft"]["body"]
    verdict = check_text(text, patterns)
    violations = list(verdict.violations)
    if not text.strip():
        violations.append("empty_verified_reply")
    if state.get("llm_tokens", 0) >= max_tokens:
        violations.append("token_budget_exhausted")
    return {"compliance_verdict": {"allowed": not violations, "violations": violations},
            "trace": event("compliance", allowed=not violations, violations=violations)}


def block_reply(state: ConversationState) -> dict:
    reason = "Reply requires attention: " + ", ".join(state["compliance_verdict"]["violations"])
    return {"status": "needs_attention", "reason": reason, "trace": event("block", reason=reason)}


async def preview_reply(state: ConversationState, services) -> dict:
    payload = MessageDraftInput.model_validate(state["message_draft"])
    result = await services.draft("create_message_draft", {
        "payload": payload.model_dump(), "idempotency_key": draft_key("conversation", state["thread_id"]),
        "dry_run": True,
    }, call_id="liaison-preview")
    return {"preview": result["draft"], "status": "pending_approval", "reason": "Awaiting human review.",
            "trace": event("dry_run", mode=result["mode"])}


def approve_reply(state: ConversationState) -> dict:
    approval = review({
        "kind": "conversation", "thread_id": state["thread_id"], "job_id": state["job_id"],
        "preview": state["preview"], "analysis": state["liaison_report"],
    })
    update = {"approval": approval.model_dump(), "trace": event("human_approval", action=approval.action)}
    if approval.action == "edit":
        return {**update, "status": "running", "editing": True,
                "message_draft": {"job_id": state["job_id"], "body": approval.text}}
    if approval.action == "reject":
        return {**update, "status": "rejected", "reason": approval.reason or "Reviewer rejected the reply."}
    return {**update, "status": "approved", "reason": "Reviewer approved the preview."}


async def save_reply(state: ConversationState, services) -> dict:
    if state["status"] != "approved" or state["approval"]["action"] != "approve":
        raise RuntimeError("A message draft requires explicit approval.")
    result = await services.draft("create_message_draft", {
        "payload": state["preview"]["payload"], "idempotency_key": draft_key("conversation", state["thread_id"]),
        "dry_run": False,
    }, call_id="liaison-save")
    receipt = result["draft"]
    return {"draft_receipt": receipt, "status": "saved", "reason": "Approved synthetic message draft saved.",
            "trace": event("save_local_draft", draft_id=receipt["draft_id"], connects_spent=receipt["connects_spent"])}


def build_conversation_graph(services, checkpointer=None):
    settings = load_config()
    graph = StateGraph(ConversationState)
    graph.add_node("client_liaison", partial(liaise, services=services))
    graph.add_node("verify_edit", partial(verify_message_edit, services=services))
    graph.add_node("compliance", partial(check_reply, patterns=settings["compliance"],
                                        max_tokens=settings["budgets"]["max_tokens_per_job"]))
    graph.add_node("block", block_reply)
    graph.add_node("dry_run", partial(preview_reply, services=services))
    graph.add_node("human_approval", approve_reply)
    graph.add_node("save_local_draft", partial(save_reply, services=services))
    graph.add_edge(START, "client_liaison")
    graph.add_edge("client_liaison", "compliance")
    graph.add_edge("verify_edit", "compliance")
    graph.add_conditional_edges("compliance", lambda state: state["compliance_verdict"]["allowed"],
                                {True: "dry_run", False: "block"})
    graph.add_edge("block", END)
    graph.add_edge("dry_run", "human_approval")
    graph.add_conditional_edges("human_approval", lambda state: state["approval"]["action"],
                                {"approve": "save_local_draft", "reject": END, "edit": "verify_edit"})
    graph.add_edge("save_local_draft", END)
    return graph.compile(checkpointer=checkpointer)
