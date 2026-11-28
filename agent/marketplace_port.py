"""Typed marketplace contract shared by the MCP server and its adapters."""

from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
DraftText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
SearchText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class Budget(BaseModel):
    min: float = Field(ge=0)
    max: float = Field(ge=0)
    currency: str


class Job(BaseModel):
    job_id: str
    title: str
    description: str
    required_skills: list[str]
    budget: Budget
    duration_days: int
    screening_questions: list[str]
    warning_signals: list[str]
    connects_cost: int
    client_id: str | None = None


class ClientHistory(BaseModel):
    client_id: str
    completed_projects: int
    average_rating: float
    payment_verified: bool
    notes: str


class ConnectsBalance(BaseModel):
    available: int = Field(ge=0)


class MarketplaceMessage(BaseModel):
    job_id: str
    message_id: str
    body: str


class ProposalDraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: Identifier
    cover_letter: DraftText
    screening_answers: list[DraftText] = Field(default_factory=list, max_length=20)
    evidence_ids: list[Identifier] = Field(default_factory=list, max_length=30)


class MessageDraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: Identifier
    body: DraftText


class DraftReceipt(BaseModel):
    status: Literal["preview", "local_draft"]
    draft_id: str | None = None
    connects_if_submitted: int = Field(ge=0)
    connects_spent: int = Field(ge=0)
    payload: ProposalDraftInput | MessageDraftInput


class MarketplacePort(Protocol):
    async def search_jobs(self, query: str) -> list[Job]: ...
    async def get_job(self, job_id: str) -> Job: ...
    async def get_client_history(self, client_id: str) -> ClientHistory: ...
    async def get_connects_balance(self) -> ConnectsBalance: ...
    async def list_messages(self, job_id: str) -> list[MarketplaceMessage]: ...
    async def create_proposal_draft(
        self, payload: ProposalDraftInput, idempotency_key: str, *, dry_run: bool = True,
    ) -> DraftReceipt: ...
    async def create_message_draft(
        self, payload: MessageDraftInput, idempotency_key: str, *, dry_run: bool = True,
    ) -> DraftReceipt: ...
