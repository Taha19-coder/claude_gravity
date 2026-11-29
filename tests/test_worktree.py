"""Tests for Git worktree management."""

import tempfile
import shutil
import subprocess
from pathlib import Path

from workspaces.manager import WorktreeManager


def test_worktree_create_and_remove():
    """Test creating and removing a Git worktree."""
    tmpdir = Path(tempfile.mkdtemp())
    try:
        repo_path = tmpdir / "test-repo"
        repo_path.mkdir()

        # Init git repo
        subprocess.run(["git", "init"], cwd=repo_path, capture_output=True, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@test.com"],
            cwd=repo_path, capture_output=True, check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test"],
            cwd=repo_path, capture_output=True, check=True,
        )

        # Create a test file and commit
        test_file = repo_path / "hello.py"
        test_file.write_text('print("hello")\n')
        subprocess.run(["git", "add", "."], cwd=repo_path, capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "initial"], cwd=repo_path, capture_output=True, check=True)
        subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, capture_output=True, check=True)

        # Test worktree manager
        wtm = WorktreeManager(workspace_root=str(tmpdir / "workspaces"))

        result = wtm.create_worktree(str(repo_path), "test-task-123", "main")
        assert result["success"], f"Failed to create worktree: {result.get('error')}"
        assert result["worktree_path"] is not None
        assert result["branch_name"] == "twinforge/task-test-task-123"
        assert result["base_commit"] is not None
        assert Path(result["worktree_path"]).exists()

        # Get diff (should be empty since no changes yet)
        diff_result = wtm.get_diff(str(repo_path), "test-task-123", result["base_commit"])
        assert diff_result["success"]
        assert diff_result["changed_files"] == []

        # Remove worktree
        remove_result = wtm.remove_worktree(str(repo_path), "test-task-123")
        assert remove_result["success"]

        print("test_worktree_create_and_remove: PASSED")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def test_worktree_invalid_repo():
    """Test that creating a worktree in a non-git directory fails."""
    tmpdir = Path(tempfile.mkdtemp())
    try:
        not_a_repo = tmpdir / "not-a-repo"
        not_a_repo.mkdir()

        wtm = WorktreeManager(workspace_root=str(tmpdir / "workspaces"))
        result = wtm.create_worktree(str(not_a_repo), "test-task-456", "main")
        assert not result["success"]
        assert "error" in result

        print("test_worktree_invalid_repo: PASSED")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    test_worktree_create_and_remove()
    test_worktree_invalid_repo()
    print("\nAll worktree tests passed!")
