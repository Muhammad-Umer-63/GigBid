"""Public API models for the local GigBid workspace."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from agent.handoffs import (
    ApprovalInput,
    BidDecision,
    ComplianceVerdict,
    Critique,
    FitReport,
    JobSpec,
    LiaisonReport,
    PriceQuote,
    ProposalDraft,
    RiskReport,
)
from agent.marketplace_port import DraftReceipt, DraftText, Identifier, Job, MessageDraftInput
from agent.workflows import WorkflowKind
from mcp_servers.portfolio.tools import EvidenceItem
from rag.verify import ClaimVerdict


class JobList(BaseModel):
    mode: Literal["local_mock"] = "local_mock"
    jobs: list[Job]


class JobDetail(BaseModel):
    mode: Literal["local_mock"] = "local_mock"
    job: Job


class StartRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    thread_id: UUID


class StartBid(StartRun):
    freelancer_id: Identifier = "sample-ai-engineer"


class StartConversation(StartRun):
    message: DraftText
    day: date | None = None


class ReviewInput(ApprovalInput):
    interrupt_id: str = Field(min_length=1, max_length=200)


class TraceEvent(BaseModel):
    model_config = ConfigDict(extra="allow")
    node: str


class ReviewPayload(BaseModel):
    kind: WorkflowKind
    thread_id: str
    job_id: str
    preview: DraftReceipt
    job: JobSpec | None = None
    risk: RiskReport | None = None
    fit: FitReport | None = None
    price: PriceQuote | None = None
    evidence: list[EvidenceItem] = Field(default_factory=list)
    claim_verification: dict[str, list[ClaimVerdict]] = Field(default_factory=dict)
    critique: Critique | None = None
    analysis: LiaisonReport | None = None


class PendingReview(BaseModel):
    id: str
    value: ReviewPayload


class RunStateView(BaseModel):
    job_id: str
    reason: str | None = None
    trace: list[TraceEvent] = Field(default_factory=list)
    llm_tokens: int = 0
    job_spec: JobSpec | None = None
    risk_report: RiskReport | None = None
    fit_report: FitReport | None = None
    decision: BidDecision | None = None
    evidence: list[EvidenceItem] = Field(default_factory=list)
    price_quote: PriceQuote | None = None
    verified_draft: ProposalDraft | None = None
    claim_verification: dict[str, list[ClaimVerdict]] = Field(default_factory=dict)
    critique: Critique | None = None
    compliance_verdict: ComplianceVerdict | None = None
    revisions: int = 0
    draft_receipt: DraftReceipt | None = None
    liaison_report: LiaisonReport | None = None
    incoming_message: str | None = None
    message_draft: MessageDraftInput | None = None


class RunView(BaseModel):
    mode: Literal["local_mock"] = "local_mock"
    kind: WorkflowKind
    thread_id: str
    status: Literal["running", "pending_approval", "needs_attention", "skipped", "approved", "rejected", "saved"]
    state: RunStateView
    pending: list[PendingReview]
    next_nodes: list[str]


class CheckpointStep(BaseModel):
    step: int | None
    next: list[str]
    active_tasks: list[str]
    status: str | None


class RagMetrics(BaseModel):
    recall_at_5: float = Field(validation_alias="recall@5")
    mrr_at_10: float = Field(validation_alias="mrr@10")
    ndcg_at_10: float = Field(validation_alias="ndcg@10")
    compound_recall_at_5: float = Field(validation_alias="compound_recall@5")
    negative_abstentions: int
    corrective_retries: int


class RagVariant(BaseModel):
    aggregate: RagMetrics


class RagReport(BaseModel):
    dataset: str
    scope: str
    embedding_model: str
    evidence_count: int
    chunk_count: int
    positive_queries: int
    negative_queries: int
    variants: dict[str, RagVariant]
