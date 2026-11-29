"""End-to-end tests for TwinForge Phase 8 — Hardening.

Tests the complete task lifecycle from project creation to approval,
including security policy enforcement, error handling, and edge cases.
"""

from fastapi.testclient import TestClient
import main
from agents.muse_adapter import muse_adapter, MuseReviewOutput
from agents.base import AgentResult


def test_full_e2e_workflow():
    """Test the complete task lifecycle end-to-end."""
    client = TestClient(main.app)

    # Mock Muse adapter to return approval (since SDK not installed in test env)
    async def mock_muse_execute(task_description, context):
        return AgentResult(
            success=True,
            output=MuseReviewOutput(
                status="approved",
                summary="Implementation satisfies requirements",
                findings=[],
            ).to_dict(),
            token_usage=500,
            duration=1.5,
        )
    muse_adapter.execute = mock_muse_execute

    # 1. Create project
    r = client.post("/api/projects", json={
        "name": "E2E Test Project",
        "repository_path": "C:/test/e2e-repo",
        "default_branch": "main",
    })
    assert r.status_code == 200
    project = r.json()
    pid = project["id"]
    assert project["name"] == "E2E Test Project"

    # 2. Create task
    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "Add authentication feature",
        "description": "Add login and logout with password hashing",
        "risk_level": "high",
        "max_retries": 2,
    })
    assert r.status_code == 200
    task = r.json()
    tid = task["id"]
    assert task["status"] == "CREATED"
    assert task["risk_level"] == "high"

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
        "project_path": "C:/test/e2e-repo",
        "project_instructions": "Use secure password hashing",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["success"] == False
    assert "error" in data

    # 6. Plan ready (manual)
    r = client.post(f"/api/tasks/{tid}/plan-ready", json={
        "plan_json": {
            "summary": "Implement authentication",
            "risk": "high",
            "acceptance_criteria": [
                {"id": "AC-1", "description": "User can log in", "verifiable": True},
                {"id": "AC-2", "description": "Passwords are hashed", "verifiable": True},
            ],
        },
        "acceptance_criteria": "AC-1: User can log in\nAC-2: Passwords are hashed",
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
        "duration": 2.5,
    })
    assert r.status_code == 200
    assert r.json()["status"] == "REVIEW_ROUTING"

    # 10. Review complete (approved → READY_FOR_APPROVAL)
    r = client.post(f"/api/muse/{tid}/review", json={
        "diff": "diff content",
        "acceptance_criteria": "AC-1: User can log in\nAC-2: Passwords are hashed",
        "changed_files": ["src/auth.py"],
        "plan": {},
    })
    assert r.status_code == 200
    data = r.json()
    assert data["success"] == True
    assert data["status"] == "approved"
    # Task should transition to READY_FOR_APPROVAL
    r = client.get(f"/api/tasks/{tid}")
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

    print("test_full_e2e_workflow: PASSED")


def test_error_handling_invalid_transition():
    """Test that invalid state transitions return proper errors."""
    client = TestClient(main.app)

    # Create project and task
    r = client.post("/api/projects", json={
        "name": "Error Test",
        "repository_path": "C:/test/error-repo",
    })
    pid = r.json()["id"]

    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "Error test task",
        "description": "Test error handling",
        "risk_level": "low",
    })
    tid = r.json()["id"]

    # Try to approve a CREATED task (invalid transition)
    r = client.post(f"/api/tasks/{tid}/approve")
    assert r.status_code == 400
    assert "Invalid transition" in r.json()["message"]

    # Try to cancel a non-existent task
    r = client.post("/api/tasks/non-existent-id/cancel")
    assert r.status_code == 404

    print("test_error_handling_invalid_transition: PASSED")


def test_security_policy_destructive_commands():
    """Test that the security policy blocks destructive commands."""
    from security.policy import CommandPolicy

    policy = CommandPolicy()

    # Destructive commands should be blocked
    destructive_commands = [
        "rm -rf /",
        "rm -rf /home/user",
        "git push --force",
        "git reset --hard",
        "git clean -fd",
        "sudo rm -rf /",
        "format C:",
        "del /f /q C:\\*.*",
    ]

    for cmd in destructive_commands:
        result = policy.check(cmd)
        assert result.allowed == False, f"Command should be blocked: {cmd}"
        assert result.requires_approval == True

    # Safe commands should be allowed
    safe_commands = [
        "git status",
        "git log",
        "git diff",
        "ls -la",
        "pytest tests/",
        "ruff check .",
        "npm test",
        "npx tsc --noEmit",
    ]

    for cmd in safe_commands:
        result = policy.check(cmd)
        assert result.allowed == True, f"Command should be allowed: {cmd}"

    # Commands requiring approval
    approval_commands = [
        "git commit -m 'message'",
        "git merge feature-branch",
        "npm install",
        "pip install package",
        "docker build -t myapp .",
    ]

    for cmd in approval_commands:
        result = policy.check(cmd)
        assert result.allowed == True, f"Command should be allowed (with approval): {cmd}"
        assert result.requires_approval == True, f"Command should require approval: {cmd}"

    print("test_security_policy_destructive_commands: PASSED")


def test_sandbox_path_validation():
    """Test that sandbox path validation blocks traversal attacks."""
    from security.sandbox import validate_path_within_workspace, SandboxViolation

    workspace_root = "C:/projects/my-repo"

    # Valid paths
    valid_paths = [
        "C:/projects/my-repo/src/main.py",
        "C:/projects/my-repo/tests/test_auth.py",
        "C:/projects/my-repo/README.md",
    ]

    for path in valid_paths:
        result = validate_path_within_workspace(path, workspace_root)
        assert result is not None

    # Invalid paths (traversal or outside workspace)
    invalid_paths = [
        "C:/projects/other-repo/src/main.py",
        "C:/Windows/System32/config",
        "C:/projects/my-repo/../../../etc/passwd",
    ]

    for path in invalid_paths:
        try:
            validate_path_within_workspace(path, workspace_root)
            assert False, f"Path should be rejected: {path}"
        except SandboxViolation:
            pass  # Expected

    print("test_sandbox_path_validation: PASSED")


def test_retry_limit_enforcement():
    """Test that retry limits are enforced."""
    client = TestClient(main.app)

    r = client.post("/api/projects", json={
        "name": "Retry Limit Test",
        "repository_path": "C:/test/retry-repo",
    })
    pid = r.json()["id"]

    r = client.post("/api/tasks", json={
        "project_id": pid,
        "title": "Retry limit test",
        "description": "Test retry limit enforcement",
        "risk_level": "medium",
        "max_retries": 1,
    })
    tid = r.json()["id"]

    # Run through the failure flow twice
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

    # Run through again
    client.post(f"/api/tasks/{tid}/start")
    client.post(f"/api/tasks/{tid}/plan")
    client.post(f"/api/tasks/{tid}/plan-ready", json={
        "plan_json": {}, "acceptance_criteria": "AC1"
    })
    client.post(f"/api/tasks/{tid}/workspace-ready")
    client.post(f"/api/tasks/{tid}/implementation-complete")

    # Second failure → max retries exceeded → FAILED
    r = client.post(f"/api/tasks/{tid}/verification-complete", json={
        "passed": False, "exit_code": 1, "duration": 1.0,
    })
    assert r.json()["status"] == "FAILED"

    # Try to retry again (should fail - max retries exceeded)
    r = client.post(f"/api/tasks/{tid}/retry")
    assert r.status_code == 400
    assert "Max retries exceeded" in r.json()["message"]

    print("test_retry_limit_enforcement: PASSED")


def test_health_endpoint():
    """Test that the health endpoint works."""
    client = TestClient(main.app)
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"
    assert r.json()["service"] == "twinforge"
    print("test_health_endpoint: PASSED")


def test_agents_status_endpoint():
    """Test that the agents status endpoint works."""
    client = TestClient(main.app)
    r = client.get("/api/agents/status")
    assert r.status_code == 200
    data = r.json()
    assert "claude" in data
    assert "antigravity" in data
    assert "muse" in data
    print("test_agents_status_endpoint: PASSED")


def test_settings_endpoint():
    """Test that the settings endpoint works."""
    client = TestClient(main.app)
    r = client.get("/api/settings")
    assert r.status_code == 200
    data = r.json()
    assert "default_token_budget" in data
    assert "default_max_retries" in data
    assert "workspace_root" in data
    print("test_settings_endpoint: PASSED")


if __name__ == "__main__":
    test_health_endpoint()
    test_agents_status_endpoint()
    test_settings_endpoint()
    test_security_policy_destructive_commands()
    test_sandbox_path_validation()
    test_full_e2e_workflow()
    test_error_handling_invalid_transition()
    test_retry_limit_enforcement()
    print("\nAll E2E tests passed!")
