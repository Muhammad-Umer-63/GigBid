import hashlib
import json
from pathlib import Path

import pytest
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import AnyUrl

from mcp_servers.local_support import LocalDraftStore
from mcp_servers.marketplace import server as marketplace
from mcp_servers.marketplace.adapters.local_mock import LocalMockMarketplace
from mcp_servers.portfolio import server as portfolio
from mcp_servers.workspace import server as workspace

SNAPSHOT = Path(__file__).with_name("mcp_tool_schema_sha256.json")


def tool_contract_digest(tool):
    contract = {
        "inputSchema": tool.inputSchema,
        "outputSchema": tool.outputSchema,
        "annotations": tool.annotations.model_dump(exclude_none=True, mode="json"),
    }
    canonical = json.dumps(contract, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@pytest.mark.asyncio
async def test_mcp_tool_schema_snapshot(tmp_path):
    store = LocalDraftStore(tmp_path / "mock.sqlite3")
    servers = {
        "portfolio": portfolio.build_server(),
        "marketplace": marketplace.build_server(LocalMockMarketplace(store)),
        "workspace": workspace.build_server(store),
    }
    actual = {}
    for name, server in servers.items():
        async with create_connected_server_and_client_session(server) as client:
            tools = (await client.list_tools()).tools
            assert all(tool.inputSchema and tool.outputSchema and tool.annotations for tool in tools)
            actual[name] = {tool.name: tool_contract_digest(tool) for tool in tools}
    assert actual == json.loads(SNAPSHOT.read_text(encoding="utf-8"))


@pytest.mark.asyncio
async def test_portfolio_resources_prompt_and_bounds_over_mcp():
    async with create_connected_server_and_client_session(portfolio.build_server()) as client:
        templates = await client.list_resource_templates()
        assert {item.uriTemplate for item in templates.resourceTemplates} == {
            "portfolio://case/{id}", "portfolio://proposal/{id}",
        }
        resource = await client.read_resource(AnyUrl("portfolio://case/evidence-001"))
        assert json.loads(resource.contents[0].text)["evidence_id"] == "evidence-001"
        proposal = await client.read_resource(AnyUrl("portfolio://proposal/syn-claims"))
        assert json.loads(proposal.contents[0].text)["type"] == "proposal"
        case = await client.call_tool("get_case_study", {"id": "evidence-001"})
        assert case.structuredContent["type"] == "case_study"
        skills = await client.call_tool("list_skills")
        assert "Python" in skills.structuredContent["skills"]
        prompts = await client.list_prompts()
        assert [prompt.name for prompt in prompts.prompts] == ["answer_screening_question"]
        prompt = await client.get_prompt("answer_screening_question", {"question": "What did you build?"})
        assert "What did you build?" in prompt.messages[0].content.text
        result = await client.call_tool("search_evidence", {"requirement": "churn", "k": 0})
        assert result.isError


@pytest.mark.asyncio
async def test_marketplace_reads_and_draft_validation_over_mcp(tmp_path):
    adapter = LocalMockMarketplace(LocalDraftStore(tmp_path / "mock.sqlite3"))
    async with create_connected_server_and_client_session(marketplace.build_server(adapter)) as client:
        search = await client.call_tool("search_jobs", {"query": "churn"})
        assert [job["job_id"] for job in search.structuredContent["jobs"]] == ["sample-job-001"]
        history = await client.call_tool("get_client_history", {"client_id": "sample-client-001"})
        assert history.structuredContent["client"]["completed_projects"] == 3
        balance = await client.call_tool("get_connects_balance")
        assert balance.structuredContent["balance"]["available"] == 100
        messages = await client.call_tool("list_messages", {"job_id": "sample-job-001"})
        assert messages.structuredContent == {"mode": "local_mock", "messages": []}

        invalid = await client.call_tool("create_proposal_draft", {
            "payload": {"job_id": "sample-job-001", "cover_letter": ""},
            "idempotency_key": "invalid",
        })
        assert invalid.isError
        message = await client.call_tool("create_message_draft", {
            "payload": {"job_id": "sample-job-001", "body": "Synthetic reply."},
            "idempotency_key": "message-preview",
        })
        assert message.structuredContent["draft"]["status"] == "preview"
        assert message.structuredContent["draft"]["connects_spent"] == 0


@pytest.mark.asyncio
async def test_workspace_hold_preview_and_conflict_over_mcp(tmp_path):
    path = tmp_path / "mock.sqlite3"
    async with create_connected_server_and_client_session(
        workspace.build_server(LocalDraftStore(path)),
    ) as client:
        day = {"day": "2026-11-28"}
        slots = (await client.call_tool("list_free_slots", day)).structuredContent["slots"]
        slot = slots[0]["slot_id"]
        args = {"payload": {"title": "Local interview", "slot_id": slot}, "idempotency_key": "hold-1"}
        preview = await client.call_tool("create_interview_hold", args)
        assert preview.structuredContent["status"] == "preview"
        assert not path.exists()

        saved = await client.call_tool("create_interview_hold", {**args, "dry_run": False})
        replay = await client.call_tool("create_interview_hold", {**args, "dry_run": False})
        assert replay.structuredContent == saved.structuredContent
        assert len((await client.call_tool("list_free_slots", day)).structuredContent["slots"]) == 1

        conflict = await client.call_tool("create_interview_hold", {
            **args, "idempotency_key": "hold-2", "dry_run": False,
        })
        assert conflict.isError
        email_args = {
            "payload": {"to": "sample@example.com", "subject": "Local interview", "body": "Draft"},
            "idempotency_key": "email-1",
        }
        email = await client.call_tool("create_email_draft", email_args)
        assert email.structuredContent["status"] == "preview"
        saved_email = await client.call_tool("create_email_draft", {**email_args, "dry_run": False})
        assert saved_email.structuredContent["status"] == "local_draft"
        replay_email = await client.call_tool("create_email_draft", {**email_args, "dry_run": False})
        assert replay_email.structuredContent == saved_email.structuredContent
