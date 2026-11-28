"""MCP and model dependencies shared by graph nodes."""

import json
from typing import TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel

from agent.mcp_client import get_agent_tools, invoke_tool
from agent.settings import build_chat_model, load_prompt
from rag.verify import verify_sections

Schema = TypeVar("Schema", bound=BaseModel)
DRAFT_TOOLS = {"create_proposal_draft", "create_message_draft"}


class AgentServices:
    def __init__(self, client, *, local: bool = False):
        self.client = client
        self.local = local
        self._role_tools = {}
        self._draft_tools = None

    async def read(self, role: str, tool: str, args: dict, *, call_id: str) -> dict:
        if role not in self._role_tools:
            self._role_tools[role] = {item.name: item for item in await get_agent_tools(self.client, role)}
        return await invoke_tool(self._role_tools[role][tool], args, call_id=call_id)

    async def draft(self, name: str, args: dict, *, call_id: str) -> dict:
        if name not in DRAFT_TOOLS:
            raise ValueError("Only synthetic draft tools may be invoked.")
        if self._draft_tools is None:
            self._draft_tools = {
                item.name: item for item in await self.client.get_tools(server_name="marketplace")
                if item.name in DRAFT_TOOLS
            }
        result = await invoke_tool(self._draft_tools[name], args, call_id=call_id)
        if result["mode"] != "local_mock" or result["draft"]["connects_spent"] != 0:
            raise RuntimeError("Expected a local draft operation with zero Connects spent.")
        return result

    async def generate(self, role: str, schema: type[Schema], prompt: str, facts: dict) -> tuple[Schema, int]:
        model = build_chat_model(role, local=self.local)
        options = {"method": "json_schema", "strict": True} if isinstance(model, ChatGroq) else {}
        response = await model.with_structured_output(schema, include_raw=True, **options).ainvoke([
            SystemMessage(content=load_prompt(prompt)),
            HumanMessage(content=json.dumps(facts, ensure_ascii=False)),
        ])
        parsed = response["parsed"]
        if not isinstance(parsed, schema):
            raise TypeError(f"{role} returned an invalid structured hand-off.")
        return parsed, (response["raw"].usage_metadata or {}).get("total_tokens", 0)

    async def verify(self, sections: dict[str, str], evidence: list[dict]):
        usage: list[int] = []
        verdicts = await verify_sections(
            sections, evidence, chat=build_chat_model("claim_verifier", local=self.local), usage=usage,
        )
        return verdicts, sum(usage)
