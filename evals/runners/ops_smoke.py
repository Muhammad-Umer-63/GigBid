"""Measure actual local HTTP workflows on the two synthetic starter jobs."""

import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

import httpx


def timed_request(client: httpx.Client, method: str, path: str, **kwargs) -> tuple[dict, float, str | None]:
    start = perf_counter()
    response = client.request(method, path, **kwargs)
    elapsed = round((perf_counter() - start) * 1000, 2)
    response.raise_for_status()
    return response.json(), elapsed, response.headers.get("X-Request-ID")


def measure(base: str, repetitions: int) -> dict:
    parsed = urlsplit(base)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("This smoke evaluator only runs against the local HTTP demo.")
    samples = []
    with httpx.Client(base_url=base, timeout=120) as client:
        assert timed_request(client, "GET", "/api/jobs")[0]["mode"] == "local_mock"
        for job_id, expected in (("sample-job-001", "pending_approval"), ("sample-job-002", "skipped")):
            for _ in range(repetitions):
                thread = str(uuid4())
                run, start_ms, correlation = timed_request(
                    client, "POST", f"/api/jobs/{job_id}/bids", json={"thread_id": thread},
                )
                snapshot, read_ms, _ = timed_request(client, "GET", f"/api/runs/bid/{thread}")
                if snapshot["thread_id"] != thread or snapshot["status"] != run["status"]:
                    raise ValueError("The durable checkpoint did not match the run.")
                sample = {
                    "job_id": job_id, "thread_id": thread, "request_id": correlation,
                    "status": run["status"], "expected_status": expected,
                    "start_ms": start_ms, "snapshot_ms": read_ms,
                    "reported_llm_tokens": snapshot["state"]["llm_tokens"],
                    "model_steps": [{"node": event["node"], "reported_tokens": event["tokens"]}
                                    for event in snapshot["state"]["trace"] if "tokens" in event],
                }
                if run["pending"]:
                    rejected, review_ms, _ = timed_request(
                        client, "POST", f"/api/runs/bid/{thread}/approval",
                        json={"action": "reject", "interrupt_id": run["pending"][0]["id"],
                              "reason": "Latency smoke measurement"},
                    )
                    if rejected["status"] != "rejected" or rejected["state"]["draft_receipt"] is not None:
                        raise ValueError("The measured review must end without a saved draft.")
                    sample["reject_ms"] = review_ms
                samples.append(sample)

    aggregates = {}
    for label in ("pending_approval", "skipped"):
        matching = [sample for sample in samples if sample["expected_status"] == label]
        aggregates[label] = {
            "count": len(matching),
            "expected_outcomes": sum(sample["status"] == label for sample in matching),
            "median_start_ms": round(median(sample["start_ms"] for sample in matching), 2),
            "max_start_ms": max(sample["start_ms"] for sample in matching),
            "median_reported_llm_tokens": median(sample["reported_llm_tokens"] for sample in matching),
        }
    return {
        "scope": "local synthetic smoke only",
        "method": "Sequential HTTP wall time, provider-reported total LLM tokens, drafts reaching review rejected after read.",
        "aggregates": aggregates, "samples": samples,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--repetitions", type=int, choices=range(1, 6), default=2)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = json.dumps(measure(args.base_url, args.repetitions), indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
