import pytest
from pydantic import ValidationError

from agent.marketplace_port import MessageDraftInput, ProposalDraftInput
from mcp_servers.local_support import LocalDraftStore
from mcp_servers.marketplace.adapters.local_mock import LocalMockMarketplace


@pytest.mark.asyncio
async def test_search_and_missing_ids(tmp_path):
    adapter = LocalMockMarketplace(LocalDraftStore(tmp_path / "mock.sqlite3"))
    jobs = await adapter.search_jobs("CHURN classification")
    assert [job.job_id for job in jobs] == ["sample-job-001"]
    assert len(await adapter.search_jobs("")) == 2
    assert (await adapter.get_client_history("sample-client-001")).payment_verified
    with pytest.raises(ValueError, match="Unknown local job"):
        await adapter.get_job("missing")


@pytest.mark.asyncio
async def test_proposal_preview_is_read_only_and_draft_is_idempotent(tmp_path):
    path = tmp_path / "mock.sqlite3"
    adapter = LocalMockMarketplace(LocalDraftStore(path))
    payload = ProposalDraftInput(job_id="sample-job-001", cover_letter="Synthetic proposal.")

    preview = await adapter.create_proposal_draft(payload, "sample-key")
    assert preview.status == "preview"
    assert preview.payload == payload
    assert preview.draft_id is None
    assert preview.connects_if_submitted == 8
    assert preview.connects_spent == 0
    assert not path.exists()

    stored = await adapter.create_proposal_draft(payload, "sample-key", dry_run=False)
    restarted = LocalMockMarketplace(LocalDraftStore(path))
    replay = await restarted.create_proposal_draft(payload, "sample-key", dry_run=False)
    assert replay == stored
    assert stored.status == "local_draft" and stored.draft_id
    assert (await restarted.get_connects_balance()).available == 100

    changed = payload.model_copy(update={"cover_letter": "Different text."})
    with pytest.raises(ValueError, match="different payload"):
        await restarted.create_proposal_draft(changed, "sample-key", dry_run=False)


@pytest.mark.asyncio
async def test_message_draft_leaves_incoming_messages_empty(tmp_path):
    adapter = LocalMockMarketplace(LocalDraftStore(tmp_path / "mock.sqlite3"))
    payload = MessageDraftInput(job_id="sample-job-001", body="Local draft only.")
    draft = await adapter.create_message_draft(payload, "message-key", dry_run=False)
    assert draft.payload == payload
    assert draft.status == "local_draft" and draft.draft_id
    assert draft.connects_spent == 0
    assert await adapter.list_messages(payload.job_id) == []


def test_draft_inputs_reject_blank_text_and_extra_fields():
    with pytest.raises(ValidationError):
        ProposalDraftInput(job_id="sample-job-001", cover_letter="    ")
    with pytest.raises(ValidationError):
        MessageDraftInput.model_validate({"job_id": "sample-job-001", "body": "Draft", "send": True})
