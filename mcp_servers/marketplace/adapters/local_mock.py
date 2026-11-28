"""Local fixtures adapter. It has no HTTP or real marketplace write capability."""

from uuid import uuid4

from agent.marketplace_port import (
    ClientHistory,
    ConnectsBalance,
    DraftReceipt,
    Job,
    MarketplaceMessage,
    MessageDraftInput,
    ProposalDraftInput,
)
from mcp_servers.local_support import LocalDraftStore, read_sample


class LocalMockMarketplace:
    def __init__(self, store: LocalDraftStore | None = None):
        self._store = store or LocalDraftStore()
        self._jobs = {row["job_id"]: Job.model_validate(row) for row in read_sample("jobs.json")}
        self._clients = {
            row["client_id"]: ClientHistory.model_validate(row)
            for row in read_sample("client_history.json")
        }

    async def search_jobs(self, query: str) -> list[Job]:
        words = query.casefold().split()
        return [
            job for job in self._jobs.values()
            if all(word in f"{job.title} {job.description} {' '.join(job.required_skills)}".casefold()
                   for word in words)
        ]

    async def get_job(self, job_id: str) -> Job:
        if job_id not in self._jobs:
            raise ValueError(f"Unknown local job {job_id!r}.")
        return self._jobs[job_id]

    async def get_client_history(self, client_id: str) -> ClientHistory:
        if client_id not in self._clients:
            raise ValueError(f"Unknown local client {client_id!r}.")
        return self._clients[client_id]

    async def get_connects_balance(self) -> ConnectsBalance:
        return ConnectsBalance(available=100)

    async def list_messages(self, job_id: str) -> list[MarketplaceMessage]:
        await self.get_job(job_id)
        return []

    async def create_proposal_draft(
        self, payload: ProposalDraftInput, idempotency_key: str, *, dry_run: bool = True,
    ) -> DraftReceipt:
        job = await self.get_job(payload.job_id)
        return self._draft(
            "create_proposal_draft", payload, idempotency_key, dry_run, job.connects_cost,
        )

    async def create_message_draft(
        self, payload: MessageDraftInput, idempotency_key: str, *, dry_run: bool = True,
    ) -> DraftReceipt:
        await self.get_job(payload.job_id)
        return self._draft("create_message_draft", payload, idempotency_key, dry_run, 0)

    def _draft(
        self,
        tool: str,
        payload: ProposalDraftInput | MessageDraftInput,
        key: str,
        dry_run: bool,
        connects_if_submitted: int,
    ) -> DraftReceipt:
        receipt = DraftReceipt(
            status="preview" if dry_run else "local_draft",
            draft_id=None if dry_run else f"local-{uuid4().hex}",
            connects_if_submitted=connects_if_submitted,
            connects_spent=0,
            payload=payload,
        )
        if dry_run:
            return receipt
        return DraftReceipt.model_validate(
            self._store.save(tool, key, payload.model_dump(mode="json"), receipt.model_dump(mode="json")),
        )
