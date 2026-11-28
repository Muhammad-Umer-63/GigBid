"""Typed endpoints over MCP reads and the existing checkpointed workflows."""

import logging
import sqlite3
from contextlib import asynccontextmanager
from functools import partial
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import StreamingResponse
from groq import APIError
from httpx import HTTPError
from langchain_core.tools import ToolException
from mcp.shared.exceptions import McpError
from ollama import ResponseError
from pydantic import ValidationError

from agent.marketplace_port import Job
from agent.observability import ServiceUnavailable
from agent.settings import PROJECT_ROOT
from agent.workflows import WorkflowKind, WorkflowService
from apps.api.schemas.workspace import (
    CheckpointStep,
    JobDetail,
    JobList,
    RagReport,
    ReviewInput,
    RunView,
    StartBid,
    StartConversation,
)

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)
JobId = Annotated[str, Path(min_length=1, max_length=100)]


def get_service(request: Request) -> WorkflowService:
    return request.app.state.workflows


Service = Annotated[WorkflowService, Depends(get_service)]


@asynccontextmanager
async def workflow_errors():
    try:
        yield
    except ServiceUnavailable as exc:
        messages = {
            "marketplace": "Marketplace MCP is unavailable. Restore it and retry.",
            "portfolio": "Portfolio retrieval is unavailable. Check Portfolio MCP and Ollama, then retry.",
            "workspace": "Workspace MCP is unavailable. Restore it and retry.",
            "model": "The model provider is unavailable or returned an invalid response. Check the backend configuration and retry.",
        }
        raise HTTPException(503, messages.get(exc.service, "An upstream service is unavailable.")) from None
    except LookupError as exc:
        if isinstance(exc, KeyError):
            logger.warning("Missing field from an upstream GigBid service.")
            raise HTTPException(503, "An upstream service returned an incomplete response.") from None
        raise HTTPException(404, "This workflow thread does not exist.") from None
    except ValidationError:
        logger.warning("An upstream GigBid response failed validation.")
        raise HTTPException(503, "An upstream service returned invalid data.") from None
    except ValueError as exc:
        message = str(exc)
        if message.startswith("Unknown local job "):
            raise HTTPException(404, "This job does not exist in the local marketplace.") from None
        if message.startswith(("This thread has no", "This approval refers", "bid thread", "conversation thread")):
            raise HTTPException(409, message) from None
        logger.warning("A GigBid workflow returned invalid state.")
        raise HTTPException(503, "The workflow returned invalid state. Check the API terminal.") from None
    except (ExceptionGroup, ToolException, McpError, APIError, HTTPError, ResponseError,
            RuntimeError, OSError, TypeError, sqlite3.Error) as exc:
        if "Unknown local job " in str(exc):
            raise HTTPException(404, "This job does not exist in the local marketplace.") from None
        logger.warning("GigBid upstream service failed (%s).", type(exc).__name__)
        raise HTTPException(503, "Workflow service unavailable. Check MCP, Ollama and the local model provider.") from None


@router.get("/jobs", response_model=JobList)
async def list_jobs(service: Service, q: Annotated[str, Query(max_length=300)] = "") -> JobList:
    async with workflow_errors():
        result = await service.services.read("scout", "search_jobs", {"query": q}, call_id="api-list-jobs")
        return JobList(jobs=[Job.model_validate(job) for job in result["jobs"]])


@router.get("/jobs/{job_id}", response_model=JobDetail)
async def get_job(job_id: JobId, service: Service) -> JobDetail:
    async with workflow_errors():
        result = await service.services.read("scout", "get_job", {"job_id": job_id}, call_id="api-get-job")
        return JobDetail(job=Job.model_validate(result["job"]))


@router.post("/jobs/{job_id}/bids", response_model=RunView, status_code=201)
async def start_bid(job_id: JobId, body: StartBid, service: Service, request: Request) -> RunView:
    async with workflow_errors():
        thread = str(body.thread_id)
        run = await service.start_bid(
            thread, job_id, freelancer_id=body.freelancer_id,
            on_step=partial(request.app.state.run_events.notify, ("bid", thread)),
        )
        return RunView.model_validate(run.model_dump())


@router.post("/jobs/{job_id}/conversations", response_model=RunView, status_code=201)
async def start_conversation(job_id: JobId, body: StartConversation, service: Service, request: Request) -> RunView:
    async with workflow_errors():
        thread = str(body.thread_id)
        run = await service.start_conversation(
            thread, job_id, body.message, day=body.day,
            on_step=partial(request.app.state.run_events.notify, ("conversation", thread)),
        )
        return RunView.model_validate(run.model_dump())


@router.get("/runs/{kind}/{thread_id}", response_model=RunView)
async def get_run(kind: WorkflowKind, thread_id: UUID, service: Service) -> RunView:
    async with workflow_errors():
        run = await service.get_run(kind, str(thread_id))
        return RunView.model_validate(run.model_dump())


@router.get("/runs/{kind}/{thread_id}/history", response_model=list[CheckpointStep])
async def get_history(kind: WorkflowKind, thread_id: UUID, service: Service) -> list[CheckpointStep]:
    async with workflow_errors():
        rows = await service.history(kind, str(thread_id))
    if not rows:
        raise HTTPException(404, "This workflow thread does not exist.")
    return [CheckpointStep.model_validate(row) for row in rows]


@router.post("/runs/{kind}/{thread_id}/approval", response_model=RunView)
async def review_run(
    kind: WorkflowKind, thread_id: UUID, body: ReviewInput, service: Service, request: Request,
) -> RunView:
    async with workflow_errors():
        thread = str(thread_id)
        run = await service.resume(
            kind, thread, body, on_step=partial(request.app.state.run_events.notify, (kind, thread)),
        )
        return RunView.model_validate(run.model_dump())


@router.get(
    "/runs/{kind}/{thread_id}/events", response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def stream_run(kind: WorkflowKind, thread_id: UUID, request: Request) -> StreamingResponse:
    return StreamingResponse(
        request.app.state.run_events.stream((kind, str(thread_id))),
        media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/evaluations/rag", response_model=RagReport)
async def rag_evaluation() -> RagReport:
    path = PROJECT_ROOT / "evals" / "results" / "synthetic_rag.json"
    try:
        return RagReport.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError):
        raise HTTPException(503, "No valid measured RAG evaluation is available. Run the RAG evaluator.") from None
