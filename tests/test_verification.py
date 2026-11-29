"""Tests for the TwinForge verification engine."""

import tempfile
import shutil
import subprocess
from pathlib import Path

from verification.engine import VerificationEngine, VerificationResult, redact_secrets, truncate_log


def test_redact_secrets():
    """Test that secrets are redacted from text."""
    text = 'api_key=sk-1234567890abcdef'
    result = redact_secrets(text)
    assert 'sk-1234567890abcdef' not in result
    assert '[REDACTED]' in result
    assert 'api_key=' in result

    text = 'password=mysecret123'
    result = redact_secrets(text)
    assert 'mysecret123' not in result
    assert '[REDACTED]' in result

    text = 'normal text without secrets'
    result = redact_secrets(text)
    assert result == text

    print("test_redact_secrets: PASSED")


def test_truncate_log():
    """Test log truncation."""
    short_text = "short log"
    result = truncate_log(short_text, max_size=100)
    assert result == short_text

    long_text = "x" * 100000
    result = truncate_log(long_text, max_size=1000)
    assert len(result) <= 1000 + 200  # Allow some overhead for the truncation notice
    assert "[LOG TRUNCATED" in result

    print("test_truncate_log: PASSED")


def test_detect_project_type_python():
    """Test Python project detection."""
    tmpdir = Path(tempfile.mkdtemp())
    try:
        # Create a Python project
        (tmpdir / "requirements.txt").write_text("pytest\n")
        (tmpdir / "main.py").write_text("print('hello')\n")

        engine = VerificationEngine(workspace_path=str(tmpdir))
        project_type = engine.detect_project_type()
        assert project_type == "python"

        commands = engine.get_verification_commands()
        assert len(commands) > 0
        assert any(c["name"] == "pytest" for c in commands)
        assert any(c["name"] == "ruff" for c in commands)

        print("test_detect_project_type_python: PASSED")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def test_detect_project_type_typescript():
    """Test TypeScript project detection."""
    tmpdir = Path(tempfile.mkdtemp())
    try:
        import json
        (tmpdir / "package.json").write_text(json.dumps({
            "dependencies": {
                "typescript": "^5.0.0",
                "react": "^18.0.0"
            }
        }))

        engine = VerificationEngine(workspace_path=str(tmpdir))
        project_type = engine.detect_project_type()
        assert project_type == "typescript"

        commands = engine.get_verification_commands()
        assert len(commands) > 0
        assert any(c["name"] == "tsc" for c in commands)
        assert any(c["name"] == "eslint" for c in commands)

        print("test_detect_project_type_typescript: PASSED")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def test_detect_project_type_unknown():
    """Test unknown project type."""
    tmpdir = Path(tempfile.mkdtemp())
    try:
        engine = VerificationEngine(workspace_path=str(tmpdir))
        project_type = engine.detect_project_type()
        assert project_type == "unknown"

        commands = engine.get_verification_commands()
        assert commands == []

        print("test_detect_project_type_unknown: PASSED")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def test_verification_result_to_dict():
    """Test VerificationResult serialization."""
    result = VerificationResult(
        command="pytest",
        status="passed",
        exit_code=0,
        duration=1.5,
        stdout="1 passed",
        stderr="",
    )
    d = result.to_dict()
    assert d["command"] == "pytest"
    assert d["status"] == "passed"
    assert d["exit_code"] == 0
    assert d["duration"] == 1.5
    assert d["stdout"] == "1 passed"
    assert "timestamp" in d

    print("test_verification_result_to_dict: PASSED")


def test_get_summary():
    """Test verification summary generation."""
    from verification.engine import VerificationEngine

    engine = VerificationEngine(workspace_path=".")
    results = [
        VerificationResult("pytest", "passed", 0, 1.0, "ok", ""),
        VerificationResult("ruff", "passed", 0, 0.5, "ok", ""),
        VerificationResult("mypy", "failed", 1, 2.0, "", "error"),
    ]
    summary = engine.get_summary(results)
    assert summary["total"] == 3
    assert summary["passed"] == 2
    assert summary["failed"] == 1
    assert summary["errors"] == 0
    assert summary["all_passed"] == False

    print("test_get_summary: PASSED")


def test_run_nonexistent_command():
    """Test running a command that doesn't exist."""
    tmpdir = Path(tempfile.mkdtemp())
    try:
        engine = VerificationEngine(workspace_path=str(tmpdir))

        import asyncio
        result = asyncio.run(engine.run_command(
            name="nonexistent",
            command="nonexistent-command-xyz",
            timeout=10,
        ))
        assert result.status in ("failed", "error")
        assert result.exit_code != 0

        print("test_run_nonexistent_command: PASSED")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    test_redact_secrets()
    test_truncate_log()
    test_detect_project_type_python()
    test_detect_project_type_typescript()
    test_detect_project_type_unknown()
    test_verification_result_to_dict()
    test_get_summary()
    test_run_nonexistent_command()
    print("\nAll verification tests passed!")
