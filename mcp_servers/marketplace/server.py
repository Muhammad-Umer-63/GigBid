"""Marketplace MCP tools backed by the explicit synthetic-only adapter."""

from typing import Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from agent.marketplace_port import (
    ClientHistory,
    ConnectsBalance,
    DraftReceipt,
    Identifier,
    Job,
    MarketplaceMessage,
    MarketplacePort,
    MessageDraftInput,
    ProposalDraftInput,
    SearchText,
)
from mcp_servers.local_support import LOCAL_DRAFT, READ_ONLY
from mcp_servers.marketplace.adapters.local_mock import LocalMockMarketplace


class LocalResponse(BaseModel):
    mode: Literal["local_mock"] = "local_mock"


class JobSearchResult(LocalResponse):
    jobs: list[Job]


class JobResult(LocalResponse):
    job: Job


class ClientResult(LocalResponse):
    client: ClientHistory


class ConnectsResult(LocalResponse):
    balance: ConnectsBalance


class MessageListResult(LocalResponse):
    messages: list[MarketplaceMessage]


class DraftResult(LocalResponse):
    draft: DraftReceipt


def build_server(adapter: MarketplacePort | None = None) -> FastMCP:
    marketplace = adapter if adapter is not None else LocalMockMarketplace()
    server = FastMCP("GigBid Marketplace (local mock)", log_level="WARNING")

    @server.tool(annotations=READ_ONLY)
    async def search_jobs(query: SearchText = "") -> JobSearchResult:
        """Search synthetic job fixtures. An empty query lists all sample jobs."""
        return JobSearchResult(jobs=await marketplace.search_jobs(query))

    @server.tool(annotations=READ_ONLY)
    async def get_job(job_id: Identifier) -> JobResult:
        """Read a synthetic job by its exact local ID."""
        return JobResult(job=await marketplace.get_job(job_id))

    @server.tool(annotations=READ_ONLY)
    async def get_client_history(client_id: Identifier) -> ClientResult:
        """Read synthetic client history by its exact local ID."""
        return ClientResult(client=await marketplace.get_client_history(client_id))

    @server.tool(annotations=READ_ONLY)
    async def get_connects_balance() -> ConnectsResult:
        """Read the fixed synthetic Connects balance. No real account is connected."""
        return ConnectsResult(balance=await marketplace.get_connects_balance())

    @server.tool(annotations=READ_ONLY)
    async def list_messages(job_id: Identifier) -> MessageListResult:
        """List incoming messages for a local job. The starter fixtures have no messages."""
        return MessageListResult(messages=await marketplace.list_messages(job_id))

    @server.tool(annotations=LOCAL_DRAFT)
    async def create_proposal_draft(
        payload: ProposalDraftInput, idempotency_key: Identifier, dry_run: bool = True,
    ) -> DraftResult:
        """Preview or save a synthetic proposal draft locally. Nothing is submitted or spent."""
        return DraftResult(draft=await marketplace.create_proposal_draft(
            payload, idempotency_key, dry_run=dry_run,
        ))

    @server.tool(annotations=LOCAL_DRAFT)
    async def create_message_draft(
        payload: MessageDraftInput, idempotency_key: Identifier, dry_run: bool = True,
    ) -> DraftResult:
        """Preview or save a synthetic message draft locally. Nothing is sent."""
        return DraftResult(draft=await marketplace.create_message_draft(
            payload, idempotency_key, dry_run=dry_run,
        ))

    return server


if __name__ == "__main__":
    build_server().run(transport="stdio")
