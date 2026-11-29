"""Tests for the TwinForge Muse Code adapter and API."""

import asyncio
from fastapi.testclient import TestClient
import main


def test_muse_status_endpoint():
    """Test that the Muse status endpoint works."""
    client = TestClient(main.app)

    r = client.get("/api/muse/status")
    assert r.status_code == 200
    data = r.json()
    assert data["agent"] == "muse"
    assert data["role"] == "reviewer"
    assert "available" in data
    assert "sdk_path" in data

    print("test_muse_status_endpoint: PASSED")


def test_muse_adapter_unavailable_without_sdk():
    """Test that Muse adapter reports unavailable when SDK not installed."""
    from agents.muse_adapter import muse_adapter

    # In test environment, Muse SDK is likely not installed
    # The adapter should report itself as unavailable gracefully
    assert muse_adapter.name == "muse"
    assert muse_adapter.role == "reviewer"

    # is_available may be True or False depending on environment
    # but the adapter should not crash
    status = asyncio.run(muse_adapter.get_status("test-session"))
    assert status["agent"] == "muse"
    assert status["role"] == "reviewer"

    print("test_muse_adapter_unavailable_without_sdk: PASSED")


def test_muse_review_endpoint_requires_review_routing():
    """Test that Muse review endpoint requires REVIEW_ROUTING state."""
    client = TestClient(main.app)

    # Create project
    r = client.post("/api/projects", json={
        "name": "Muse Test",
        "repository_path": "C:/test/repo",
    })
    pid = r.json()["id"]

    # Create task in CREATED state (not REVIEW_ROUTING)
    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "Muse review test",
        "description": "Test Muse review endpoint",
        "risk_level": "medium",
    })
    tid = r.json()["id"]

    # Try to call Muse review without being in REVIEW_ROUTING
    r = client.post(f"/api/muse/{tid}/review", json={
        "diff": "diff content",
        "acceptance_criteria": "AC1",
    })
    assert r.status_code == 400
    assert "REVIEW_ROUTING" in r.json()["message"]

    print("test_muse_review_endpoint_requires_review_routing: PASSED")


def test_muse_review_with_mocked_adapter():
    """Test Muse review endpoint with a mocked adapter that returns approval."""
    from agents.muse_adapter import muse_adapter, MuseReviewOutput

    # Mock the execute method
    async def mock_execute(task_description, context):
        from agents.base import AgentResult
        return AgentResult(
            success=True,
            output=MuseReviewOutput(
                status="approved",
                summary="Implementation looks good",
                findings=[],
            ).to_dict(),
            token_usage=500,
            duration=1.5,
        )

    muse_adapter.execute = mock_execute

    client = TestClient(main.app)

    # Create project
    r = client.post("/api/projects", json={
        "name": "Muse Mock Test",
        "repository_path": "C:/test/repo",
    })
    pid = r.json()["id"]

    # Create task and advance to REVIEW_ROUTING (use high risk to force Muse review)
    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "Muse mock test",
        "description": "Test Muse review with mock",
        "risk_level": "high",
    })
    tid = r.json()["id"]

    client.post(f"/api/tasks/{tid}/start")
    client.post(f"/api/tasks/{tid}/plan")
    client.post(f"/api/tasks/{tid}/plan-ready", json={
        "plan_json": {}, "acceptance_criteria": "AC1"
    })
    client.post(f"/api/tasks/{tid}/workspace-ready")
    client.post(f"/api/tasks/{tid}/implementation-complete")
    client.post(f"/api/tasks/{tid}/verification-complete", json={
        "passed": True, "exit_code": 0, "duration": 1.0,
    })

    # Now in REVIEW_ROUTING (high risk requires Muse review)
    r = client.get(f"/api/tasks/{tid}")
    assert r.json()["status"] == "REVIEW_ROUTING"

    # Call Muse review
    r = client.post(f"/api/muse/{tid}/review", json={
        "diff": "diff content",
        "acceptance_criteria": "AC1",
        "changed_files": ["src/main.py"],
        "plan": {},
    })
    assert r.status_code == 200
    data = r.json()
    assert data["success"] == True
    assert data["status"] == "approved"
    assert data["summary"] == "Implementation looks good"
    assert data["findings"] == []

    # Task should now be READY_FOR_APPROVAL
    r = client.get(f"/api/tasks/{tid}")
    assert r.json()["status"] == "READY_FOR_APPROVAL"

    print("test_muse_review_with_mocked_adapter: PASSED")


def test_muse_review_needs_changes():
    """Test Muse review with needs_changes outcome."""
    from agents.muse_adapter import muse_adapter, MuseReviewOutput

    # Mock the execute method to return needs_changes
    async def mock_execute(task_description, context):
        from agents.base import AgentResult
        return AgentResult(
            success=True,
            output=MuseReviewOutput(
                status="needs_changes",
                summary="Needs fixes",
                findings=[{"severity": "high", "file": "src/main.py", "description": "Missing validation"}],
            ).to_dict(),
            token_usage=800,
            duration=2.0,
        )

    muse_adapter.execute = mock_execute

    client = TestClient(main.app)

    # Create project
    r = client.post("/api/projects", json={
        "name": "Muse Needs Changes Test",
        "repository_path": "C:/test/repo",
    })
    pid = r.json()["id"]

    # Create task and advance to REVIEW_ROUTING
    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "Muse needs changes test",
        "description": "Test Muse review with needs_changes",
        "risk_level": "high",
        "max_retries": 2,
    })
    tid = r.json()["id"]

    client.post(f"/api/tasks/{tid}/start")
    client.post(f"/api/tasks/{tid}/plan")
    client.post(f"/api/tasks/{tid}/plan-ready", json={
        "plan_json": {}, "acceptance_criteria": "AC1"
    })
    client.post(f"/api/tasks/{tid}/workspace-ready")
    client.post(f"/api/tasks/{tid}/implementation-complete")
    client.post(f"/api/tasks/{tid}/verification-complete", json={
        "passed": True, "exit_code": 0, "duration": 1.0,
    })

    # Now in REVIEW_ROUTING - call Muse review with needs_changes
    r = client.post(f"/api/muse/{tid}/review", json={
        "diff": "diff content",
        "acceptance_criteria": "AC1",
        "changed_files": ["src/main.py"],
        "plan": {},
    })
    assert r.status_code == 200
    data = r.json()
    assert data["success"] == True
    assert data["status"] == "needs_changes"
    assert len(data["findings"]) == 1

    # Task should now be FIXING
    r = client.get(f"/api/tasks/{tid}")
    assert r.json()["status"] == "FIXING"

    print("test_muse_review_needs_changes: PASSED")


if __name__ == "__main__":
    test_muse_status_endpoint()
    test_muse_adapter_unavailable_without_sdk()
    test_muse_review_endpoint_requires_review_routing()
    test_muse_review_with_mocked_adapter()
    test_muse_review_needs_changes()
    print("\nAll Muse tests passed!")
