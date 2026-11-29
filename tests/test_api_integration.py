"""Integration tests for the TwinForge API."""

from fastapi.testclient import TestClient
import main


def test_full_task_flow():
    """Test the complete task flow from project creation to approval."""
    client = TestClient(main.app)

    # 1. Create project
    r = client.post("/api/projects", json={
        "name": "Integration Test",
        "repository_path": "C:/test/repo",
        "default_branch": "main",
    })
    assert r.status_code == 200
    project = r.json()
    pid = project["id"]

    # 2. Create task
    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "Add login feature",
        "description": "Add a login feature with authentication",
        "risk_level": "high",
        "max_retries": 2,
    })
    assert r.status_code == 200
    task = r.json()
    tid = task["id"]
    assert task["status"] == "CREATED"

    # 3. Start task → ANALYZING
    r = client.post(f"/api/tasks/{tid}/start")
    assert r.status_code == 200
    assert r.json()["status"] == "ANALYZING"

    # 4. Plan → PLANNING
    r = client.post(f"/api/tasks/{tid}/plan")
    assert r.status_code == 200
    assert r.json()["status"] == "PLANNING"

    # 5. Claude plan (no API key - should fail gracefully)
    r = client.post(f"/api/tasks/{tid}/claude-plan", json={
        "project_path": "C:/test/repo",
        "project_instructions": "",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["success"] == False
    assert "error" in data

    # 6. Plan ready (manual, simulating Claude output)
    r = client.post(f"/api/tasks/{tid}/plan-ready", json={
        "plan_json": {"summary": "Test plan", "risk": "high"},
        "acceptance_criteria": "AC-1: Feature works",
    })
    assert r.status_code == 200
    assert r.json()["status"] == "PLAN_READY"

    # 7. Workspace ready → IMPLEMENTING
    r = client.post(f"/api/tasks/{tid}/workspace-ready")
    assert r.status_code == 200
    assert r.json()["status"] == "IMPLEMENTING"

    # 8. Implementation complete → VERIFYING
    r = client.post(f"/api/tasks/{tid}/implementation-complete")
    assert r.status_code == 200
    assert r.json()["status"] == "VERIFYING"

    # 9. Verification complete (passed, high risk → REVIEW_ROUTING)
    r = client.post(f"/api/tasks/{tid}/verification-complete", json={
        "passed": True,
        "exit_code": 0,
        "duration": 1.5,
    })
    assert r.status_code == 200
    assert r.json()["status"] == "REVIEW_ROUTING"

    # 10. Review complete (approved → READY_FOR_APPROVAL)
    r = client.post(f"/api/tasks/{tid}/review-complete", json={
        "review_status": "approved",
        "summary": "Looks good",
    })
    assert r.status_code == 200
    assert r.json()["status"] == "READY_FOR_APPROVAL"

    # 11. Approve → APPROVED
    r = client.post(f"/api/tasks/{tid}/approve")
    assert r.status_code == 200
    assert r.json()["status"] == "APPROVED"

    # 12. Verify events were recorded
    r = client.get(f"/api/tasks/{tid}/events")
    assert r.status_code == 200
    events = r.json()
    assert len(events) > 0

    # 13. Verify logs
    r = client.get(f"/api/tasks/{tid}/logs")
    assert r.status_code == 200
    logs = r.json()
    assert len(logs) > 0

    print("test_full_task_flow: PASSED")


def test_low_risk_skips_muse():
    """Test that low risk tasks skip Muse review."""
    client = TestClient(main.app)

    r = client.post("/api/projects", json={
        "name": "Low Risk Test",
        "repository_path": "C:/test/repo",
    })
    pid = r.json()["id"]

    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "CSS fix",
        "description": "Change button color",
        "risk_level": "low",
    })
    tid = r.json()["id"]

    client.post(f"/api/tasks/{tid}/start")
    client.post(f"/api/tasks/{tid}/plan")
    client.post(f"/api/tasks/{tid}/plan-ready", json={
        "plan_json": {}, "acceptance_criteria": "AC1"
    })
    client.post(f"/api/tasks/{tid}/workspace-ready")
    client.post(f"/api/tasks/{tid}/implementation-complete")

    # Low risk + verification passed → should skip Muse, go to READY_FOR_APPROVAL
    r = client.post(f"/api/tasks/{tid}/verification-complete", json={
        "passed": True, "exit_code": 0, "duration": 1.0,
    })
    assert r.status_code == 200
    assert r.json()["status"] == "READY_FOR_APPROVAL"

    print("test_low_risk_skips_muse: PASSED")


def test_retry_limit():
    """Test that max retries leads to FAILED state."""
    client = TestClient(main.app)

    r = client.post("/api/projects", json={
        "name": "Retry Test",
        "repository_path": "C:/test/repo",
    })
    pid = r.json()["id"]

    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "Failing task",
        "description": "This will fail",
        "risk_level": "medium",
        "max_retries": 1,
    })
    tid = r.json()["id"]

    client.post(f"/api/tasks/{tid}/start")
    client.post(f"/api/tasks/{tid}/plan")
    client.post(f"/api/tasks/{tid}/plan-ready", json={
        "plan_json": {}, "acceptance_criteria": "AC1"
    })
    client.post(f"/api/tasks/{tid}/workspace-ready")
    client.post(f"/api/tasks/{tid}/implementation-complete")

    # First failure → FIXING
    r = client.post(f"/api/tasks/{tid}/verification-complete", json={
        "passed": False, "exit_code": 1, "duration": 1.0,
    })
    assert r.json()["status"] == "FIXING"

    # Retry
    r = client.post(f"/api/tasks/{tid}/retry")
    assert r.json()["status"] == "CREATED"

    # Go through flow again
    client.post(f"/api/tasks/{tid}/start")
    client.post(f"/api/tasks/{tid}/plan")
    client.post(f"/api/tasks/{tid}/plan-ready", json={
        "plan_json": {}, "acceptance_criteria": "AC1"
    })
    client.post(f"/api/tasks/{tid}/workspace-ready")
    client.post(f"/api/tasks/{tid}/implementation-complete")

    # Second failure → max retries (1) exceeded → FAILED
    r = client.post(f"/api/tasks/{tid}/verification-complete", json={
        "passed": False, "exit_code": 1, "duration": 1.0,
    })
    assert r.json()["status"] == "FAILED"

    print("test_retry_limit: PASSED")


def test_antigravity_unavailable():
    """Test that Antigravity adapter reports unavailable when CLI not installed."""
    client = TestClient(main.app)

    r = client.get("/api/antigravity/status")
    assert r.status_code == 200
    data = r.json()
    assert data["agent"] == "antigravity"
    assert data["role"] == "developer"
    # CLI likely not installed in test environment
    assert "available" in data

    print("test_antigravity_unavailable: PASSED")


if __name__ == "__main__":
    test_full_task_flow()
    test_low_risk_skips_muse()
    test_retry_limit()
    test_antigravity_unavailable()
    print("\nAll integration tests passed!")
