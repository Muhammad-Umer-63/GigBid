"""Correlate local HTTP requests without recording URLs, bodies or credentials."""

from time import perf_counter
from uuid import uuid4

from fastapi import Request

from agent.observability import log_event, request_id


async def trace_request(request: Request, call_next):
    correlation = uuid4().hex
    token = request_id.set(correlation)
    start = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = correlation
        return response
    finally:
        route = getattr(request.scope.get("route"), "path", "<unmatched>")
        log_event("http", method=request.method, route=route, status=status,
                  elapsed_ms=round((perf_counter() - start) * 1000, 2))
        request_id.reset(token)
