"""Metadata-only operational tracing for the local workflow."""

import json
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

logger = logging.getLogger("uvicorn.error")
request_id: ContextVar[str] = ContextVar("gigbid_request_id", default="")
run_id: ContextVar[str] = ContextVar("gigbid_run_id", default="")
FIELDS = {
    "request_id", "run_id", "operation", "role", "tool", "node", "model",
    "status", "elapsed_ms", "tokens", "error_type", "method", "route", "attempt",
}


def log_event(event: str, **fields) -> None:
    payload = {"event": event, "request_id": request_id.get(), "run_id": run_id.get()}
    payload.update({key: value for key, value in fields.items() if key in FIELDS})
    logger.info("gigbid %s", json.dumps(payload, separators=(",", ":")))


@contextmanager
def observe(operation: str, **fields):
    start = perf_counter()
    details = {}
    try:
        yield details
    except BaseException as exc:
        log_event(operation, **fields, status="failed", error_type=type(exc).__name__,
                  elapsed_ms=round((perf_counter() - start) * 1000, 2))
        raise
    else:
        log_event(operation, **fields, **details, status="ok",
                  elapsed_ms=round((perf_counter() - start) * 1000, 2))


class ServiceUnavailable(RuntimeError):
    def __init__(self, service: str):
        self.service = service
        super().__init__(f"{service} is unavailable")
