"""Get one explicitly selected job through the marketplace MCP server."""

from agent.marketplace_port import Job
from agent.state import GigBidState, event


async def scout(state: GigBidState, services) -> dict:
    data = await services.read("scout", "get_job", {"job_id": state["job_id"]}, call_id="scout-get-job")
    job = Job.model_validate(data["job"])
    return {"job": job.model_dump(mode="json"), "trace": event("scout", job_id=job.job_id, tool="get_job")}
