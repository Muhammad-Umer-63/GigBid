"""Build a structured job specification from the marketplace fields."""

import re

from agent.handoffs import JobSpec
from agent.marketplace_port import Job
from agent.state import GigBidState, event


def analyze_job(state: GigBidState) -> dict:
    job = Job.model_validate(state["job"])
    spec = JobSpec(
        job_id=job.job_id, title=job.title, required_skills=job.required_skills,
        deliverables=[sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+|\n+", job.description)
                      if sentence.strip()][:8],
        budget_min=job.budget.min, budget_max=job.budget.max, currency=job.budget.currency,
        duration_days=job.duration_days, screening_questions=job.screening_questions,
    )
    return {"job_spec": spec.model_dump(), "trace": event("analyst", requirements=len(spec.required_skills))}
