"""Synthetic fixture access and durable draft storage for the local MCP servers."""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from mcp.types import ToolAnnotations

DATA_ROOT = Path(__file__).resolve().parents[1] / "data"
MOCK_MODE = "local_mock"
READ_ONLY = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
)
LOCAL_DRAFT = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False,
)


def read_sample(filename: str) -> list[dict[str, Any]]:
    return json.loads((DATA_ROOT / "sample" / filename).read_text(encoding="utf-8"))


class LocalDraftStore:
    """Persist local draft receipts across subprocesses and enforce idempotency."""

    def __init__(self, path: Path | None = None):
        self.path = path or Path(
            os.getenv("GIGBID_MOCK_DB") or DATA_ROOT / "processed" / "mcp_mock.sqlite3"
        )

    @contextmanager
    def _transaction(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as connection, connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS local_drafts (
                    tool TEXT NOT NULL,
                    request_key TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    exclusive_id TEXT,
                    PRIMARY KEY (tool, request_key),
                    UNIQUE (tool, exclusive_id)
                )"""
            )
            yield connection

    def save(
        self,
        tool: str,
        key: str,
        payload: dict,
        receipt: dict,
        *,
        exclusive_id: str | None = None,
    ) -> dict:
        payload_json = json.dumps(payload, sort_keys=True)
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO local_drafts VALUES (?, ?, ?, ?, ?) ON CONFLICT DO NOTHING",
                (tool, key, payload_json, json.dumps(receipt), exclusive_id),
            )
            row = connection.execute(
                "SELECT payload_json, receipt_json FROM local_drafts WHERE tool=? AND request_key=?",
                (tool, key),
            ).fetchone()
            if row is None:
                raise ValueError("That local slot already has a tentative hold.")
            if row[0] != payload_json:
                raise ValueError("The idempotency key was already used with a different payload.")
            return json.loads(row[1])

    def reserved_ids(self, tool: str) -> set[str]:
        if not self.path.exists():
            return set()
        with self._transaction() as connection:
            return {
                row[0]
                for row in connection.execute(
                    "SELECT exclusive_id FROM local_drafts WHERE tool=? AND exclusive_id IS NOT NULL",
                    (tool,),
                )
            }
