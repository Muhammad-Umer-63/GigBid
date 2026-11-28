from datetime import date

import pytest

from agent.handoffs import ApprovalInput, DraftContent
from agent.marketplace_port import MessageDraftInput, ProposalDraftInput
from agent.workflows import WorkflowService
from mcp_servers.local_support import LocalDraftStore, read_sample
from mcp_servers.marketplace.adapters.local_mock import LocalMockMarketplace
from mcp_servers.workspace.server import day_slots
from rag.verify import Assessment, split_claims, validate_assessment

GROUNDED = (
    "I built a reproducible classification experiment using Python and scikit-learn "
    "and documented precision and recall [evidence-001]."
)
FABRICATED = "I deployed the model to 12 banks."
PLAN = "For this project I would report precision and recall."
SAMPLE_ID = "sample-job-001"


class FixtureServices:
    """Deterministic model doubles for testing graph control flow."""

    def __init__(self, path, *, bad=False, fail_after_save=False):
        self.store = LocalDraftStore(path)
        self.marketplace = LocalMockMarketplace(self.store)
        self.generation_count = 0
        self.saves = []
        self.bad = bad
        self.fail_after_save = fail_after_save

    async def read(self, role, tool, args, *, call_id):
        if tool == "search_jobs":
            return {"jobs": [job.model_dump() for job in await self.marketplace.search_jobs(args["query"])]}
        if tool == "get_job":
            return {"job": (await self.marketplace.get_job(args["job_id"])).model_dump()}
        if tool == "search_evidence":
            return {"evidence": read_sample("portfolio_items.json")}
        if tool == "get_connects_balance":
            return {"balance": (await self.marketplace.get_connects_balance()).model_dump()}
        if tool == "list_messages":
            return {"messages": []}
        if tool == "list_free_slots":
            slots = day_slots(date.fromisoformat(args["day"]))
            return {"slots": [slot.model_dump(mode="json") for slot in slots]}
        raise KeyError(f"Unexpected tool {tool}")

    async def generate(self, role, schema, prompt, facts):
        self.generation_count += 1
        text = FABRICATED if self.bad else f"{GROUNDED} {FABRICATED} {PLAN}"
        return DraftContent(cover_letter=text, screening_answers=[PLAN]), 25

    async def verify(self, sections, evidence):
        sources = {item["evidence_id"]: item for item in evidence}
        verified = {}
        for key, text in sections.items():
            verified[key] = []
            for index, claim in enumerate(split_claims(text)):
                if "12 banks" in claim.text:
                    status, evidence_id, quote = "unsupported", "", ""
                elif claim.text.startswith("I built"):
                    status, evidence_id = "supported", "evidence-001"
                    quote = "Built a reproducible classification experiment using Python and scikit-learn."
                else:
                    status, evidence_id, quote = "proposed", "", ""
                assessed = Assessment(claim_id=index, status=status, evidence_id=evidence_id,
                                      support_quote=quote, reason="deterministic control-flow test")
                verified[key].append(validate_assessment(claim, assessed, sources))
        return verified, 10

    async def draft(self, name, args, *, call_id):
        if name == "create_proposal_draft":
            method, data = self.marketplace.create_proposal_draft, ProposalDraftInput
        else:
            method, data = self.marketplace.create_message_draft, MessageDraftInput
        result = await method(data.model_validate(args["payload"]), args["idempotency_key"], dry_run=args["dry_run"])
        if not args["dry_run"]:
            self.saves.append(result.draft_id)
            if self.fail_after_save:
                raise OSError("Simulated crash after the SQLite draft write")
        return {"mode": "local_mock", "draft": result.model_dump(mode="json")}


@pytest.mark.asyncio
async def test_parallel_join_and_edit_requires_fresh_approval(tmp_path):
    db, drafts = tmp_path / "checkpoint.sqlite3", tmp_path / "drafts.sqlite3"
    start = WorkflowService(db, services=FixtureServices(drafts))
    paused = await start.start_bid("bid-edit", SAMPLE_ID)
    assert paused.status == "pending_approval"
    assert "12 banks" not in paused.state["preview"]["payload"]["cover_letter"]
    assert not drafts.exists()
    history = await start.history("bid", "bid-edit")
    assert any({"analyst", "risk_assessor", "fit_matcher"} <= set(row["active_tasks"]) for row in history)
    branches = [event["node"] for event in paused.state["trace"][:5]]
    assert branches[0] == "scout" and branches[-1] == "decision"
    assert set(branches[1:4]) == {"analyst", "risk_assessor", "fit_matcher"}

    restarted = WorkflowService(db, services=FixtureServices(drafts))
    read = await restarted.get_run("bid", "bid-edit")
    old_id = read.pending[0]["id"]
    edited = await restarted.resume("bid", "bid-edit", ApprovalInput(
        action="edit", text=f"{GROUNDED} {PLAN} {FABRICATED}", interrupt_id=old_id,
    ))
    assert edited.status == "pending_approval"
    assert not drafts.exists()
    assert edited.pending[0]["id"] != old_id
    assert "12 banks" not in edited.state["preview"]["payload"]["cover_letter"]
    assert edited.state["claim_verification"]["cover_letter"][-1]["status"] == "unsupported"
    with pytest.raises(ValueError, match="outdated draft"):
        await restarted.resume("bid", "bid-edit", ApprovalInput(action="approve", interrupt_id=old_id))

    approval = ApprovalInput(action="approve", interrupt_id=edited.pending[0]["id"])
    saved = await restarted.resume("bid", "bid-edit", approval)
    replay = await restarted.resume("bid", "bid-edit", approval)
    assert saved.status == replay.status == "saved"
    assert saved.state["draft_receipt"] == replay.state["draft_receipt"]
    assert saved.state["draft_receipt"]["payload"] == edited.state["preview"]["payload"]
    assert saved.state["draft_receipt"]["connects_spent"] == 0
    assert len(restarted.services.saves) == 1


@pytest.mark.asyncio
async def test_risky_skip_and_rejection_never_save(tmp_path):
    drafts = tmp_path / "drafts.sqlite3"
    services = FixtureServices(drafts)
    workflow = WorkflowService(tmp_path / "checkpoint.sqlite3", services=services)
    risky = await workflow.start_bid("risky", "sample-job-002")
    assert risky.status == "skipped"
    assert {"unpaid_work", "off_platform_contact"} <= set(risky.state["risk_report"]["flags"])
    assert services.generation_count == 0
    assert not risky.pending

    await workflow.start_bid("rejected", SAMPLE_ID)
    rejected = await workflow.resume("bid", "rejected", ApprovalInput(action="reject", reason="Not bidding."))
    assert rejected.status == "rejected"
    assert rejected.state["reason"] == "Not bidding."
    assert not services.saves and not drafts.exists()


@pytest.mark.asyncio
async def test_critic_revises_at_most_twice(tmp_path):
    drafts = tmp_path / "drafts.sqlite3"
    services = FixtureServices(drafts, bad=True)
    workflow = WorkflowService(tmp_path / "checkpoint.sqlite3", services=services)
    run = await workflow.start_bid("limited", SAMPLE_ID)
    assert run.status == "needs_attention"
    assert run.state["revisions"] == 2
    assert services.generation_count == 3
    assert not run.pending and not drafts.exists()


@pytest.mark.asyncio
async def test_recover_after_interrupted_local_save_uses_same_draft_id(tmp_path):
    db, drafts = tmp_path / "checkpoint.sqlite3", tmp_path / "drafts.sqlite3"
    failing = FixtureServices(drafts, fail_after_save=True)
    workflow = WorkflowService(db, services=failing)
    await workflow.start_bid("crash-replay", SAMPLE_ID)
    approval = ApprovalInput(action="approve")
    with pytest.raises(OSError, match="Simulated crash"):
        await workflow.resume("bid", "crash-replay", approval)
    assert len(failing.saves) == 1
    recovered = WorkflowService(db, services=FixtureServices(drafts))
    run = await recovered.resume("bid", "crash-replay", approval)
    assert run.status == "saved"
    assert recovered.services.saves == failing.saves
    assert run.state["draft_receipt"]["draft_id"] == failing.saves[0]
    assert recovered.services.generation_count == 0


@pytest.mark.asyncio
async def test_interview_slots_and_approved_local_message(tmp_path):
    drafts = tmp_path / "drafts.sqlite3"
    services = FixtureServices(drafts)
    workflow = WorkflowService(tmp_path / "checkpoint.sqlite3", services=services)
    run = await workflow.start_conversation("interview", SAMPLE_ID, "Can we book an interview?", day=date(2026, 12, 1))
    assert run.status == "pending_approval"
    assert run.state["liaison_report"]["intent"] == "interview"
    assert len(run.state["liaison_report"]["available_slots"]) == 2
    assert "2026-12-01 10:00" in run.state["preview"]["payload"]["body"]
    assert not drafts.exists()
    saved = await workflow.resume("conversation", "interview", ApprovalInput(action="approve"))
    assert saved.state["draft_receipt"]["status"] == "local_draft"
    assert saved.state["draft_receipt"]["connects_spent"] == 0
    assert await services.marketplace.list_messages(SAMPLE_ID) == []
