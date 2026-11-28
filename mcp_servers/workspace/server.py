"""Synthetic calendar holds and email drafts over MCP."""

from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from uuid import uuid4

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field

from agent.marketplace_port import DraftText, Identifier
from mcp_servers.local_support import LOCAL_DRAFT, READ_ONLY, LocalDraftStore

PKT = timezone(timedelta(hours=5))
HOLD_TOOL = "create_interview_hold"


class Slot(BaseModel):
    slot_id: str
    start: datetime
    end: datetime


class Availability(BaseModel):
    mode: Literal["local_mock"] = "local_mock"
    slots: list[Slot]


class HoldInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slot_id: Identifier
    title: Identifier


class EmailDraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    to: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    subject: Identifier
    body: DraftText


class WorkspaceDraft(BaseModel):
    mode: Literal["local_mock"] = "local_mock"
    status: Literal["preview", "tentative_hold", "local_draft"]
    draft_id: str | None = None
    payload: HoldInput | EmailDraftInput


def day_slots(day: date) -> list[Slot]:
    starts = [datetime.combine(day, time(hour), tzinfo=PKT) for hour in (10, 15)]
    return [
        Slot(slot_id=start.isoformat(), start=start, end=start + timedelta(minutes=30))
        for start in starts
    ]


def build_server(store: LocalDraftStore | None = None) -> FastMCP:
    store = store or LocalDraftStore()
    server = FastMCP("GigBid Workspace (local mock)", log_level="WARNING")

    @server.tool(annotations=READ_ONLY)
    def list_free_slots(day: date) -> Availability:
        """List unheld synthetic interview slots for the given date in Pakistan time."""
        reserved = store.reserved_ids(HOLD_TOOL)
        return Availability(slots=[slot for slot in day_slots(day) if slot.slot_id not in reserved])

    @server.tool(annotations=LOCAL_DRAFT)
    def create_interview_hold(
        payload: HoldInput, idempotency_key: Identifier, dry_run: bool = True,
    ) -> WorkspaceDraft:
        """Preview or reserve a mock calendar slot locally without contacting attendees."""
        start = datetime.fromisoformat(payload.slot_id)
        if payload.slot_id not in {slot.slot_id for slot in day_slots(start.date())}:
            raise ValueError("Use a slot_id returned by list_free_slots.")
        if dry_run:
            if payload.slot_id in store.reserved_ids(HOLD_TOOL):
                raise ValueError("That local slot already has a tentative hold.")
            return WorkspaceDraft(status="preview", payload=payload)
        draft = WorkspaceDraft(status="tentative_hold", draft_id=f"local-{uuid4().hex}", payload=payload)
        return WorkspaceDraft.model_validate(store.save(
            HOLD_TOOL, idempotency_key, payload.model_dump(mode="json"), draft.model_dump(mode="json"),
            exclusive_id=payload.slot_id,
        ))

    @server.tool(annotations=LOCAL_DRAFT)
    def create_email_draft(
        payload: EmailDraftInput, idempotency_key: Identifier, dry_run: bool = True,
    ) -> WorkspaceDraft:
        """Preview or save a synthetic email draft locally without sending email."""
        if dry_run:
            return WorkspaceDraft(status="preview", payload=payload)
        draft = WorkspaceDraft(status="local_draft", draft_id=f"local-{uuid4().hex}", payload=payload)
        return WorkspaceDraft.model_validate(store.save(
            "create_email_draft", idempotency_key,
            payload.model_dump(mode="json"), draft.model_dump(mode="json"),
        ))

    return server


if __name__ == "__main__":
    build_server().run(transport="stdio")
