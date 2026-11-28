"""Portfolio contracts and a replaceable local keyword search."""

import datetime
import re
from collections.abc import Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent.marketplace_port import Identifier

EvidenceType = Literal["case_study", "proposal", "cv", "review", "readme", "code"]
EvidenceLimit = Annotated[int, Field(ge=1, le=20)]


class EvidenceItem(BaseModel):
    evidence_id: str
    freelancer_id: str
    type: EvidenceType
    title: str
    summary: str
    skills: list[str]
    outcome: str | None = None
    source: str
    date: datetime.date | None = None


class EvidenceFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    freelancer_id: Identifier | None = None
    type: EvidenceType | None = None
    skills: list[Identifier] = Field(default_factory=list, max_length=20)


def keyword_search(
    requirement: str, k: int, filters: EvidenceFilters, items: Sequence[EvidenceItem],
) -> list[EvidenceItem]:
    """Rank fixtures by matching word count after applying metadata filters."""
    query = set(re.findall(r"\w+", requirement.casefold()))
    required_skills = {skill.casefold() for skill in filters.skills}
    matches = []
    for item in items:
        if filters.freelancer_id and item.freelancer_id != filters.freelancer_id:
            continue
        if filters.type and item.type != filters.type:
            continue
        if not required_skills.issubset(skill.casefold() for skill in item.skills):
            continue
        text = f"{item.title} {item.summary} {' '.join(item.skills)}"
        score = len(query.intersection(re.findall(r"\w+", text.casefold())))
        if score:
            matches.append((score, item))
    matches.sort(key=lambda match: (-match[0], match[1].evidence_id))
    return [item for _, item in matches[:k]]
