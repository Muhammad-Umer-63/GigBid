from uuid import uuid4

from fastapi.testclient import TestClient
from test_workflows import FABRICATED, GROUNDED, PLAN, FixtureServices

from agent.workflows import WorkflowService
from apps.api.main import create_app


def test_jobs_run_history_edit_and_approval(tmp_path):
    db = tmp_path / "checkpoint.sqlite3"
    drafts = tmp_path / "drafts.sqlite3"
    service = WorkflowService(db, services=FixtureServices(drafts))
    with TestClient(create_app(service)) as api:
        jobs = api.get("/api/jobs").json()
        assert jobs["mode"] == "local_mock"
        assert len(jobs["jobs"]) == 2
        assert api.get("/api/jobs/sample-job-001").json()["job"]["connects_cost"] == 8
        thread_id = str(uuid4())
        url = f"/api/runs/bid/{thread_id}"
        response = api.post("/api/jobs/sample-job-001/bids", json={"thread_id": thread_id})
        assert response.status_code == 201
        pending = response.json()["pending"][0]
        assert api.get(url).json()["pending"][0]["id"] == pending["id"]
        assert any(len(step["active_tasks"]) == 3 for step in api.get(f"{url}/history").json())
        assert api.post(f"{url}/approval", json={"action": "approve"}).status_code == 422
        edited = api.post(f"{url}/approval", json={
            "action": "edit", "text": f"{GROUNDED} {PLAN} {FABRICATED}", "interrupt_id": pending["id"],
        })
        assert edited.status_code == 200
        replacement = edited.json()["pending"][0]
        assert replacement["id"] != pending["id"]
        assert "12 banks" not in replacement["value"]["preview"]["payload"]["cover_letter"]
        stale = api.post(f"{url}/approval", json={"action": "approve", "interrupt_id": pending["id"]})
        assert stale.status_code == 409
        approval = {"action": "approve", "interrupt_id": replacement["id"]}
        saved = api.post(f"{url}/approval", json=approval).json()
        assert saved["thread_id"] == thread_id and saved["status"] == "saved"
        receipt = saved["state"]["draft_receipt"]
        assert receipt["connects_spent"] == 0
        assert api.post(f"{url}/approval", json=approval).json()["state"]["draft_receipt"] == receipt


def test_conversation_errors_and_measured_evaluation(tmp_path):
    service = WorkflowService(tmp_path / "check.sqlite3", services=FixtureServices(tmp_path / "drafts.sqlite3"))
    with TestClient(create_app(service)) as api:
        assert api.get(f"/api/runs/bid/{uuid4()}").status_code == 404
        assert api.get("/api/runs/bid/not-a-uuid").status_code == 422
        report = api.get("/api/evaluations/rag").json()
        assert report["scope"] == "synthetic development set only"
        assert 0 <= report["variants"]["v2"]["aggregate"]["ndcg_at_10"] <= 1
        thread_id = str(uuid4())
        response = api.post("/api/jobs/sample-job-001/conversations", json={
            "thread_id": thread_id, "message": "Could we schedule an interview?", "day": "2026-12-01",
        })
        assert response.status_code == 201
        review = response.json()["pending"][0]
        assert review["value"]["analysis"]["intent"] == "interview"
        rejected = api.post(f"/api/runs/conversation/{thread_id}/approval", json={
            "action": "reject", "interrupt_id": review["id"], "reason": "Browser demo",
        }).json()
        assert rejected["status"] == "rejected"
        assert rejected["state"]["draft_receipt"] is None
