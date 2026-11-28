"""MCP and model dependencies shared by graph nodes."""

import asyncio
import json
from typing import TypeVar

from groq import APIError
from httpx import HTTPError
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import ToolException
from langchain_groq import ChatGroq
from mcp.shared.exceptions import McpError
from ollama import ResponseError
from pydantic import BaseModel, ValidationError

from agent.mcp_client import AGENT_TOOLS, get_agent_tools, invoke_tool
from agent.observability import ServiceUnavailable, observe
from agent.settings import build_chat_model, load_prompt
from rag.verify import verify_sections

Schema = TypeVar("Schema", bound=BaseModel)
DRAFT_TOOLS = {"create_proposal_draft", "create_message_draft"}
TRANSPORT_ERRORS = (ExceptionGroup, McpError, OSError, HTTPError)
MODEL_ERRORS = (APIError, HTTPError, ResponseError, ValidationError, RuntimeError, OSError, TypeError)


class AgentServices:
    def __init__(self, client, *, local: bool = False):
        self.client = client
        self.local = local
        self._role_tools = {}
        self._draft_tools = None

    async def read(self, role: str, tool: str, args: dict, *, call_id: str) -> dict:
        server = next(server for server, names in AGENT_TOOLS[role].items() if tool in names)
        for attempt in (1, 2):
            try:
                with observe("mcp_read", role=role, tool=tool, attempt=attempt):
                    if role not in self._role_tools:
                        self._role_tools[role] = {item.name: item for item in await get_agent_tools(self.client, role)}
                    return await invoke_tool(self._role_tools[role][tool], args, call_id=call_id)
            except TRANSPORT_ERRORS as exc:
                if attempt == 2:
                    raise ServiceUnavailable(server) from exc
                self._role_tools.pop(role, None)
                await asyncio.sleep(0.2)
            except ToolException as exc:
                if "Unknown local job " in str(exc):
                    raise
                raise ServiceUnavailable(server) from exc

    async def draft(self, name: str, args: dict, *, call_id: str) -> dict:
        if name not in DRAFT_TOOLS:
            raise ValueError("Only synthetic draft tools may be invoked.")
        try:
            with observe("mcp_preview" if args["dry_run"] else "mcp_save", tool=name):
                if self._draft_tools is None:
                    self._draft_tools = {
                        item.name: item for item in await self.client.get_tools(server_name="marketplace")
                        if item.name in DRAFT_TOOLS
                    }
                result = await invoke_tool(self._draft_tools[name], args, call_id=call_id)
        except (*TRANSPORT_ERRORS, ToolException) as exc:
            self._draft_tools = None
            raise ServiceUnavailable("marketplace") from exc
        if result["mode"] != "local_mock" or result["draft"]["connects_spent"] != 0:
            raise RuntimeError("Expected a local draft operation with zero Connects spent.")
        return result

    async def generate(self, role: str, schema: type[Schema], prompt: str, facts: dict) -> tuple[Schema, int]:
        try:
            with observe("model_call", role=role) as metrics:
                model = build_chat_model(role, local=self.local)
                metrics["model"] = model.model_name if isinstance(model, ChatGroq) else model.model
                options = {"method": "json_schema", "strict": True} if isinstance(model, ChatGroq) else {}
                response = await model.with_structured_output(schema, include_raw=True, **options).ainvoke([
                    SystemMessage(content=load_prompt(prompt)),
                    HumanMessage(content=json.dumps(facts, ensure_ascii=False)),
                ])
                parsed = response["parsed"]
                if not isinstance(parsed, schema):
                    raise TypeError(f"{role} returned an invalid structured hand-off.")
                tokens = (response["raw"].usage_metadata or {}).get("total_tokens", 0)
                metrics["tokens"] = tokens
                return parsed, tokens
        except MODEL_ERRORS as exc:
            raise ServiceUnavailable("model") from exc

    async def verify(self, sections: dict[str, str], evidence: list[dict]):
        try:
            with observe("model_call", role="claim_verifier") as metrics:
                usage: list[int] = []
                model = build_chat_model("claim_verifier", local=self.local)
                metrics["model"] = model.model_name if isinstance(model, ChatGroq) else model.model
                verdicts = await verify_sections(sections, evidence, chat=model, usage=usage)
                tokens = sum(usage)
                metrics["tokens"] = tokens
                return verdicts, tokens
        except MODEL_ERRORS as exc:
            raise ServiceUnavailable("model") from exc
