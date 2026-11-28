"""Nomic task prefixes and a content-addressed SQLite document vector cache."""

import hashlib
import sqlite3
from collections.abc import Callable, Sequence
from contextlib import closing
from pathlib import Path

import httpx
import numpy as np
from langchain_ollama import OllamaEmbeddings


class NomicEmbedder:
    def __init__(self, model: str, base_url: str, cache_path: Path):
        self.model = model
        self.cache_path = cache_path
        self.client = OllamaEmbeddings(
            model=model, base_url=base_url, client_kwargs={"timeout": 25},
        )
        response = httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=10)
        response.raise_for_status()
        names = {model, f"{model}:latest"} if ":" not in model else {model}
        self.digest = next(
            (row["digest"] for row in response.json()["models"] if row["name"] in names), None,
        )
        if not self.digest:
            raise RuntimeError(f"Ollama embedding model {model!r} is unavailable.")

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return cached_documents(
            self.cache_path, self.digest, [f"search_document: {text}" for text in texts],
            self.client.embed_documents,
        )

    def embed_queries(self, texts: list[str]) -> np.ndarray:
        return np.asarray(
            self.client.embed_documents([f"search_query: {text}" for text in texts]),
            dtype=np.float32,
        )


def cached_documents(
    path: Path, model_digest: str, inputs: Sequence[str],
    encode: Callable[[list[str]], list[list[float]]],
) -> np.ndarray:
    keys = [hashlib.sha256(f"{model_digest}\0{text}".encode()).hexdigest() for text in inputs]
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, vector BLOB NOT NULL)")
        known = {}
        for key in dict.fromkeys(keys):
            row = db.execute("SELECT vector FROM vectors WHERE key = ?", (key,)).fetchone()
            if row is not None:
                known[key] = row[0]
        missing = {key: text for key, text in zip(keys, inputs, strict=True) if key not in known}
        if missing:
            encoded = encode(list(missing.values()))
            additions = {
                key: np.asarray(vector, dtype="<f4").tobytes()
                for key, vector in zip(missing, encoded, strict=True)
            }
            with db:
                db.executemany("INSERT OR IGNORE INTO vectors VALUES (?, ?)", additions.items())
            known.update(additions)
    return np.asarray([np.frombuffer(known[key], dtype="<f4") for key in keys], dtype=np.float32)
