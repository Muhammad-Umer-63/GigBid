"""Load portfolio sources and create provenance-bearing fixed-word chunks."""

import json
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

from mcp_servers.local_support import DATA_ROOT, read_sample
from mcp_servers.portfolio.tools import EvidenceItem

SYNTHETIC_ROOT = DATA_ROOT / "synthetic_rag"


@dataclass(frozen=True)
class PortfolioDocument:
    item: EvidenceItem
    body: str
    project: str | None = None
    client_industry: str | None = None


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    evidence_id: str
    text: str
    start_word: int
    end_word: int
    metadata: dict


def load_source(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    elif path.suffix.lower() in {".md", ".txt", ".py", ".js", ".ts", ".json"}:
        text = path.read_text(encoding="utf-8-sig")
    else:
        raise ValueError(f"Unsupported portfolio format: {path.suffix}")
    if not text.strip():
        raise ValueError(f"No readable text in {path.name}")
    return text


def load_documents() -> list[PortfolioDocument]:
    documents = [
        PortfolioDocument(EvidenceItem.model_validate(row), row["summary"])
        for row in read_sample("portfolio_items.json")
    ]
    for row in json.loads(load_source(SYNTHETIC_ROOT / "portfolio.json")):
        item = EvidenceItem.model_validate(row)
        if relative := row.get("path"):
            path = (SYNTHETIC_ROOT / relative).resolve()
            if not path.is_relative_to(SYNTHETIC_ROOT.resolve()):
                raise ValueError("Portfolio source is outside the fixture directory.")
            body = load_source(path)
        else:
            body = row.get("body", item.summary)
        documents.append(PortfolioDocument(item, body, row["project"], row["client_industry"]))
    if len({doc.item.evidence_id for doc in documents}) != len(documents):
        raise ValueError("Portfolio evidence IDs must be unique.")
    return documents


def chunk_document(doc: PortfolioDocument, size: int = 80, overlap: int = 15) -> list[Chunk]:
    if not 0 <= overlap < size:
        raise ValueError("Chunk overlap must be nonnegative and smaller than size.")
    words = doc.body.split()
    metadata = doc.item.model_dump(mode="json", exclude={"summary", "title"})
    metadata.update(project=doc.project, client_industry=doc.client_industry)
    chunks = []
    for start in range(0, len(words), size - overlap):
        end = min(start + size, len(words))
        chunks.append(Chunk(
            chunk_id=f"{doc.item.evidence_id}:{start}",
            evidence_id=doc.item.evidence_id,
            text=f"{doc.item.title}\n{' '.join(words[start:end])}",
            start_word=start,
            end_word=end,
            metadata=metadata,
        ))
        if end == len(words):
            break
    return chunks
