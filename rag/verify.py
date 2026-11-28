"""Split, judge, and conservatively remove unsupported proposal claims."""

import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel

from agent.settings import build_chat_model, load_prompt

Status = Literal["supported", "partly_supported", "unsupported", "proposed", "non_claim"]
PAST_VERBS = "built|used|implemented|worked|delivered|led|deployed|evaluated|designed|documented|achieved|created|trained|managed|increased|reduced|served|measured|compared|reported"
PAST = re.compile(rf"\b(?:previously|(?:I|we)\s+(?:have\s+)?(?:(?:already|successfully)\s+)?(?:{PAST_VERBS}))\b", re.IGNORECASE)
CLAUSE = re.compile(
    rf"\s*[,;]\s*(?:and\s+)?(?=(?:I|we)\s)|\s+and\s+(?=(?:I|we)\s+(?:would|will|{PAST_VERBS})\b)",
    re.IGNORECASE,
)
CITATION = re.compile(r"\[([\w-]+)\]")
NUMBER = re.compile(r"\b\d+(?:[.,]\d+)*(?:%|x)?", re.IGNORECASE)


@dataclass(frozen=True)
class Claim:
    sentence_id: int
    sentence: str
    text: str


class Assessment(BaseModel):
    claim_id: int
    status: Status
    evidence_id: str
    support_quote: str
    reason: str


class VerificationBatch(BaseModel):
    assessments: list[Assessment]


class ClaimVerdict(BaseModel):
    sentence_id: int
    sentence: str
    text: str
    status: Status
    evidence_id: str
    support_quote: str
    reason: str


def split_claims(draft: str) -> list[Claim]:
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“])|\n+", draft.strip())
    return [
        Claim(index, sentence.strip(), part.strip(" ,;"))
        for index, sentence in enumerate(sentences)
        for part in CLAUSE.split(sentence)
        if part.strip(" ,;")
    ]


def _normal(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def validate_assessment(claim: Claim, assessment: Assessment | None, evidence: dict) -> ClaimVerdict:
    status, evidence_id, quote, reason = "unsupported", "", "", "Verifier omitted this claim."
    if assessment is not None:
        status = assessment.status
        evidence_id = assessment.evidence_id
        quote = assessment.support_quote
        reason = assessment.reason
    if status in {"proposed", "non_claim"} and PAST.search(claim.text):
        status, reason = "unsupported", "The clause contains past-work language and requires evidence."
    cited = set(CITATION.findall(claim.text))
    if cited - evidence.keys():
        status, reason = "unsupported", "The clause cites an evidence ID that was not retrieved."
    if status == "supported":
        source = evidence.get(evidence_id, {})
        excerpt = _normal(source.get("summary") or "")
        claim_numbers = set(NUMBER.findall(_normal(CITATION.sub("", claim.text))))
        if not quote.strip() or _normal(quote) not in excerpt or (cited and evidence_id not in cited):
            status, reason = "unsupported", "The support quote or citation did not match retrieved evidence."
        elif not claim_numbers.issubset(NUMBER.findall(excerpt)):
            status, reason = "partly_supported", "Retrieved evidence does not substantiate every quantity."
    return ClaimVerdict(
        sentence_id=claim.sentence_id, sentence=claim.sentence, text=claim.text, status=status,
        evidence_id=evidence_id if status == "supported" else "",
        support_quote=quote if status == "supported" else "", reason=reason,
    )


async def verify_sections(
    sections: dict[str, str], evidence: list[dict], *, chat=None, usage: list[int] | None = None,
) -> dict[str, list[ClaimVerdict]]:
    claims = [(section, claim) for section, draft in sections.items() for claim in split_claims(draft)]
    results: dict[str, list[ClaimVerdict]] = {section: [] for section in sections}
    if not claims:
        return results
    chat = chat if chat is not None else build_chat_model("claim_verifier")
    options = {"method": "json_schema", "strict": True} if isinstance(chat, ChatGroq) else {}
    structured = chat.with_structured_output(VerificationBatch, include_raw=usage is not None, **options)
    sources = {
        item["evidence_id"]: {key: item.get(key) for key in ("type", "summary", "outcome")}
        for item in evidence
    }
    batch = await structured.ainvoke([
        SystemMessage(content=load_prompt("claim_verification_v1.md")),
        HumanMessage(content=json.dumps({
            "claims": [{"id": index, "text": claim.text} for index, (_, claim) in enumerate(claims)],
            "evidence": sources,
        })),
    ])
    if usage is not None:
        usage.append((batch["raw"].usage_metadata or {}).get("total_tokens", 0))
        batch = batch["parsed"]
    if not isinstance(batch, VerificationBatch):
        raise TypeError("Claim verifier returned no valid assessment. The draft cannot be previewed.")
    by_claim = {}
    for row in batch.assessments:
        by_claim[row.claim_id] = row if row.claim_id not in by_claim else None
    for index, (section, claim) in enumerate(claims):
        results[section].append(validate_assessment(claim, by_claim.get(index), sources))
    return results


async def verify_claims(draft: str, evidence: list[dict], *, chat=None) -> list[ClaimVerdict]:
    return (await verify_sections({"draft": draft}, evidence, chat=chat))["draft"]


def sanitize_draft(verdicts: list[ClaimVerdict]) -> tuple[str, list[str]]:
    groups = defaultdict(list)
    for verdict in verdicts:
        groups[verdict.sentence_id].append(verdict)
    kept = []
    used_ids: dict[str, None] = {}
    for group in groups.values():
        if any(item.status in {"unsupported", "partly_supported"} for item in group):
            continue
        sentence = group[0].sentence
        ids = list(dict.fromkeys(item.evidence_id for item in group if item.status == "supported"))
        missing = [f"[{evidence_id}]" for evidence_id in ids if f"[{evidence_id}]" not in sentence]
        if missing:
            sentence = f"{sentence} {' '.join(missing)}"
        kept.append(sentence)
        used_ids.update(dict.fromkeys(ids))
    return " ".join(kept), list(used_ids)
