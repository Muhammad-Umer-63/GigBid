"""Reusable async entry points for the local bid and conversation graphs."""

import asyncio
from collections import defaultdict
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command
from pydantic import BaseModel, TypeAdapter

from agent.agent_services import AgentServices
from agent.graphs.bid_graph import build_bid_graph
from agent.graphs.conversation_graph import build_conversation_graph
from agent.handoffs import ApprovalInput
from agent.marketplace_port import DraftText, Identifier
from agent.mcp_client import build_mcp_client
from agent.observability import log_event, observe, run_id
from agent.settings import PROJECT_ROOT, load_config
from agent.state import JSON

WorkflowKind = Literal["bid", "conversation"]
StepListener = Callable[[str], None]
GRAPH_BUILDERS = {"bid": build_bid_graph, "conversation": build_conversation_graph}
DEFAULT_DB = PROJECT_ROOT / "data" / "processed" / "graph_checkpoints.sqlite3"


class WorkflowRun(BaseModel):
    kind: WorkflowKind
    thread_id: str
    status: str
    state: JSON
    pending: list[JSON]
    next_nodes: tuple[str, ...]


class WorkflowService:
    """Use one local service per app process so operations on a thread serialize."""

    def __init__(
        self, checkpoint_db: Path = DEFAULT_DB, *, mock_db: Path | None = None,
        local: bool = False, services: AgentServices | None = None,
    ):
        self.checkpoint_db = checkpoint_db.resolve()
        self.services = services if services is not None else AgentServices(
            build_mcp_client(marketplace_mode="local_mock", mock_db=mock_db), local=local,
        )
        self._locks = defaultdict(asyncio.Lock)
        self._step_limit = load_config()["budgets"]["max_graph_steps"]

    def _config(self, kind: WorkflowKind, thread_id: str) -> dict:
        thread_id = TypeAdapter(Identifier).validate_python(thread_id)
        return {"configurable": {"thread_id": f"{kind}:{thread_id}"}, "recursion_limit": self._step_limit}

    @asynccontextmanager
    async def _graph(self, kind: WorkflowKind):
        self.checkpoint_db.parent.mkdir(parents=True, exist_ok=True)
        async with AsyncSqliteSaver.from_conn_string(str(self.checkpoint_db)) as saver:
            yield GRAPH_BUILDERS[kind](self.services, saver)

    def _result(self, kind: WorkflowKind, thread_id: str, snapshot) -> WorkflowRun:
        if not snapshot.values:
            raise LookupError(f"Unknown {kind} thread {thread_id!r}.")
        return WorkflowRun(
            kind=kind, thread_id=thread_id, status=snapshot.values["status"], state=snapshot.values,
            pending=[{"id": item.id, "value": item.value} for task in snapshot.tasks for item in task.interrupts],
            next_nodes=snapshot.next,
        )

    async def _invoke(self, graph, input_value, config, on_step: StepListener | None) -> None:
        # API thread IDs are UUIDs. Hash a CLI-supplied label before writing it to logs.
        from hashlib import sha256
        from uuid import UUID

        kind, thread = config["configurable"]["thread_id"].split(":", 1)
        try:
            label = str(UUID(thread))
        except ValueError:
            label = sha256(thread.encode()).hexdigest()[:16]
        token = run_id.set(f"{kind}:{label}")
        try:
            with observe("workflow"):
                async for update in graph.astream(input_value, config, durability="sync", stream_mode="updates"):
                    for node in update:
                        log_event("node_update", node=node)
                        if on_step is not None:
                            on_step(node)
        finally:
            run_id.reset(token)

    async def _start(
        self, kind: WorkflowKind, thread_id: str, state: JSON, on_step: StepListener | None,
    ) -> WorkflowRun:
        thread_id = TypeAdapter(Identifier).validate_python(thread_id)
        config = self._config(kind, thread_id)
        async with self._locks[kind, thread_id], self._graph(kind) as graph:
            snapshot = await graph.aget_state(config)
            if snapshot.values:
                raise ValueError(f"{kind} thread {thread_id!r} already exists. Use get_run or resume.")
            await self._invoke(graph, {"thread_id": thread_id, "status": "running", **state}, config, on_step)
            return self._result(kind, thread_id, await graph.aget_state(config))

    async def start_bid(
        self, thread_id: str, job_id: str, *, freelancer_id: str = "sample-ai-engineer",
        on_step: StepListener | None = None,
    ) -> WorkflowRun:
        return await self._start("bid", thread_id, {
            "job_id": TypeAdapter(Identifier).validate_python(job_id),
            "freelancer_id": TypeAdapter(Identifier).validate_python(freelancer_id),
            "revisions": 0,
        }, on_step)

    async def start_conversation(
        self, thread_id: str, job_id: str, message: str, *, day: date | None = None,
        on_step: StepListener | None = None,
    ) -> WorkflowRun:
        return await self._start("conversation", thread_id, {
            "job_id": TypeAdapter(Identifier).validate_python(job_id),
            "incoming_message": TypeAdapter(DraftText).validate_python(message),
            "interview_day": (day or date.today()).isoformat(),
        }, on_step)

    async def get_run(self, kind: WorkflowKind, thread_id: str) -> WorkflowRun:
        config = self._config(kind, thread_id)
        async with self._graph(kind) as graph:
            return self._result(kind, thread_id, await graph.aget_state(config))

    async def resume(
        self, kind: WorkflowKind, thread_id: str, approval: ApprovalInput, *, on_step: StepListener | None = None,
    ) -> WorkflowRun:
        thread_id = TypeAdapter(Identifier).validate_python(thread_id)
        config = self._config(kind, thread_id)
        async with self._locks[kind, thread_id], self._graph(kind) as graph:
            run = self._result(kind, thread_id, await graph.aget_state(config))
            if not run.pending:
                if run.status == "saved" and approval.action == "approve":
                    return run
                if run.status == "rejected" and approval.action == "reject":
                    return run
                if run.status != "approved" or approval.action != "approve" or "save_local_draft" not in run.next_nodes:
                    raise ValueError("This thread has no pending approval.")
                # The approval is already durable. Only the idempotent save remains.
                input_value = None
            else:
                interrupt_id = run.pending[0]["id"]
                if approval.interrupt_id is not None and approval.interrupt_id != interrupt_id:
                    raise ValueError("This approval refers to an outdated draft. Refresh the pending review.")
                input_value = Command(resume=approval.model_copy(
                    update={"interrupt_id": interrupt_id},
                ).model_dump())
            await self._invoke(graph, input_value, config, on_step)
            return self._result(kind, thread_id, await graph.aget_state(config))

    async def history(self, kind: WorkflowKind, thread_id: str) -> list[JSON]:
        config = self._config(kind, thread_id)
        async with self._graph(kind) as graph:
            return [
                {"step": snapshot.metadata.get("step"), "next": list(snapshot.next),
                 "active_tasks": [task.name for task in snapshot.tasks],
                 "status": snapshot.values.get("status")}
                async for snapshot in graph.aget_state_history(config)
            ]
