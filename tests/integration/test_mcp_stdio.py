import pytest

from agent.mcp_client import build_mcp_client, get_agent_tools, invoke_tool


@pytest.mark.asyncio
async def test_role_discovery_and_real_stdio_calls(tmp_path):
    client = build_mcp_client(
        marketplace_mode="local_mock", mock_db=tmp_path / "mock.sqlite3", portfolio_variant="keyword",
    )
    assert await get_agent_tools(client, "analyst") == []
    writer = {tool.name: tool for tool in await get_agent_tools(client, "writer")}
    assert set(writer) == {"search_evidence", "get_case_study"}
    evidence = await invoke_tool(writer["search_evidence"], {
        "requirement": "churn", "filters": {"skills": ["Python"]},
    }, call_id="test-search")
    assert evidence["evidence"][0]["evidence_id"] == "evidence-001"

    scout = {tool.name: tool for tool in await get_agent_tools(client, "scout")}
    assert set(scout) == {"search_jobs", "get_job"}
    result = await invoke_tool(scout["get_job"], {"job_id": "sample-job-001"}, call_id="test-job")
    assert result["mode"] == "local_mock"
    assert result["job"]["connects_cost"] == 8

    operator = {tool.name: tool for tool in await client.get_tools(server_name="marketplace")}
    assert {"submit_proposal", "send_message"}.isdisjoint(operator)
    draft = operator["create_proposal_draft"]
    args = {
        "payload": {"job_id": "sample-job-001", "cover_letter": "Synthetic draft."},
        "idempotency_key": "test-persist-across-stdio",
        "dry_run": False,
    }
    first = await invoke_tool(draft, args, call_id="test-save")
    replay = await invoke_tool(draft, args, call_id="test-replay")
    assert first == replay
    assert first["draft"]["connects_spent"] == 0


def test_gigsim_mode_fails_explicitly():
    with pytest.raises(ValueError, match="Only marketplace mode local_mock"):
        build_mcp_client(marketplace_mode="gigsim")
