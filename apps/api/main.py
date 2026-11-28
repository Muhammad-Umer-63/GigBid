from fastapi import FastAPI

from agent.workflows import WorkflowService
from apps.api.operations import trace_request
from apps.api.routers.workspace import router
from apps.api.streaming import RunEvents


def create_app(workflows: WorkflowService | None = None) -> FastAPI:
    application = FastAPI(title="GigBid API", version="0.1.0")
    application.state.workflows = workflows if workflows is not None else WorkflowService()
    application.state.run_events = RunEvents()
    application.middleware("http")(trace_request)
    application.include_router(router)

    @application.get("/health")
    async def health():
        return {"status": "ok", "service": "gigbid-api"}

    return application


app = create_app()
