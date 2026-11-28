"""Shared MCP client and tool-by-role access for the GigBid agents."""

import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.sessions import StdioConnection

from agent.settings import PROJECT_ROOT, load_config, setting
from mcp_servers.local_support import MOCK_MODE

SERVER_MODULES = {
    "portfolio": "mcp_servers.portfolio.server",
    "marketplace": "mcp_servers.marketplace.server",
    "workspace": "mcp_servers.workspace.server",
}

AGENT_TOOLS = {
    "scout": {"marketplace": ("search_jobs", "get_job")},
    "analyst": {},
    "risk_assessor": {"marketplace": ("get_client_history",)},
    "fit_matcher": {"portfolio": ("search_evidence", "get_case_study", "list_skills")},
    "pricing": {"marketplace": ("search_jobs", "get_connects_balance")},
    "writer": {"portfolio": ("search_evidence", "get_case_study")},
    "claim_verifier": {"portfolio": ("search_evidence", "get_case_study")},
    "critic": {"portfolio": ("search_evidence", "get_case_study")},
    "compliance": {},
    "client_liaison": {
        "marketplace": ("list_messages", "get_client_history"),
        "workspace": ("list_free_slots",),
    },
}


def build_mcp_client(
    *, marketplace_mode: str | None = None, mock_db: Path | None = None,
    portfolio_variant: str | None = None,
) -> MultiServerMCPClient:
    mode = marketplace_mode or setting("MARKETPLACE_MODE") or load_config()["marketplace"]["mode"]
    if mode != MOCK_MODE:
        raise ValueError("Only marketplace mode local_mock is implemented.")
    db_path = str(mock_db.resolve()) if mock_db is not None else setting("GIGBID_MOCK_DB")
    configured_variant = portfolio_variant or setting("GIGBID_RAG_VARIANT")
    db_env = {"GIGBID_MOCK_DB": db_path} if db_path else {}
    portfolio_env = {"GIGBID_RAG_VARIANT": configured_variant} if configured_variant else {}
    connections: dict[str, StdioConnection] = {
        server: {
            "transport": "stdio",
            "command": sys.executable,
            "args": ["-m", module],
            "cwd": PROJECT_ROOT,
            "env": portfolio_env if server == "portfolio" else db_env,
            "session_kwargs": {
                "read_timeout_seconds": timedelta(seconds=45 if server == "portfolio" else 10),
            },
        }
        for server, module in SERVER_MODULES.items()
    }
    return MultiServerMCPClient(connections, handle_tool_errors=False)


async def get_agent_tools(client: MultiServerMCPClient, role: str) -> list[BaseTool]:
    """Expose only tools named in this role's allowlist."""
    tools = []
    for server, names in AGENT_TOOLS[role].items():
        available = {tool.name: tool for tool in await client.get_tools(server_name=server)}
        tools.extend(available[name] for name in names)
    return tools


async def invoke_tool(
    tool: BaseTool, arguments: dict[str, Any], *, call_id: str,
) -> dict[str, Any]:
    """Call a discovered LangChain tool and return MCP's structured result."""
    result: ToolMessage = await tool.ainvoke({
        "type": "tool_call", "id": call_id, "name": tool.name, "args": arguments,
    })
    if result.status == "error":
        raise RuntimeError(f"MCP tool {tool.name!r} failed.")
    if result.artifact is None or "structured_content" not in result.artifact:
        raise RuntimeError(f"MCP tool {tool.name!r} returned no structured content.")
    return result.artifact["structured_content"]
