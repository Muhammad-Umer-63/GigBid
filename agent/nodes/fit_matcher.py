"""Match required skills against evidence returned by Portfolio MCP."""

from agent.handoffs import FitReport
from agent.marketplace_port import Job
from agent.state import GigBidState, event
from mcp_servers.portfolio.tools import EvidenceItem


async def match_fit(state: GigBidState, services) -> dict:
    job = Job.model_validate(state["job"])
    question = f"{job.title}. Required skills: {', '.join(job.required_skills)}"[:500]
    result = await services.read("fit_matcher", "search_evidence", {
        "requirement": question, "k": 5, "filters": {"freelancer_id": state["freelancer_id"]},
    }, call_id="fit-search-evidence")
    evidence = [EvidenceItem.model_validate(row) for row in result["evidence"]]
    represented = {skill.casefold() for row in evidence for skill in row.skills}
    matched = [skill for skill in job.required_skills if skill.casefold() in represented]
    missing = [skill for skill in job.required_skills if skill.casefold() not in represented]
    score = len(matched) / len(job.required_skills) if job.required_skills else 0.0
    report = FitReport(score=score, matched_skills=matched, missing_skills=missing,
                       evidence_ids=[row.evidence_id for row in evidence])
    return {"fit_report": report.model_dump(), "evidence": [row.model_dump(mode="json") for row in evidence],
            "trace": event("fit_matcher", tool="search_evidence", score=score, evidence_ids=report.evidence_ids)}
