from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class JobSpec(BaseModel):
    job_id: str
    title: str
    deliverables: list[str] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)
    budget_min: float | None = None
    budget_max: float | None = None
    currency: str = "USD"
    duration_days: int | None = None
    screening_questions: list[str] = Field(default_factory=list)


class RiskReport(BaseModel):
    score: float = Field(ge=0, le=1)
    flags: list[str] = Field(default_factory=list)
    explanation: str


class FitReport(BaseModel):
    score: float = Field(ge=0, le=1)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class ProposalDraft(BaseModel):
    job_id: str
    cover_letter: str
    screening_answers: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    status: str = "pending_review"


class BidDecision(BaseModel):
    action: Literal["bid", "skip"]
    reason: str


class PriceQuote(BaseModel):
    amount: float | None = Field(ge=0)
    currency: str
    connects_required: int = Field(ge=0)
    connects_available: int = Field(ge=0)
    feasible: bool
    rationale: str


class DraftContent(BaseModel):
    cover_letter: str
    screening_answers: list[str]


class Critique(BaseModel):
    accepted: bool
    feedback: list[str]


class ComplianceVerdict(BaseModel):
    allowed: bool
    violations: list[str]


class ApprovalInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["approve", "reject", "edit"]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)] | None = None
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)] | None = None
    interrupt_id: str | None = None

    @model_validator(mode="after")
    def validate_edit(self):
        if (self.action == "edit") != (self.text is not None):
            raise ValueError("An edit requires replacement text. Approve and reject accept no text.")
        return self


class InterviewSlot(BaseModel):
    slot_id: str
    start: str
    end: str


class LiaisonReport(BaseModel):
    intent: Literal["interview", "negotiation", "question", "suspicious", "general"]
    prior_messages: int = Field(ge=0)
    available_slots: list[InterviewSlot]
