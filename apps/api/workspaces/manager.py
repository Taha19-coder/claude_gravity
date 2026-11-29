"""Git worktree management for TwinForge tasks.

Each task runs in an isolated Git worktree to prevent interference
with the main working tree and between concurrent tasks.
"""

import logging
import os
import subprocess
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)


class WorktreeManager:
    """Manages Git worktrees for TwinForge tasks."""

    def __init__(self, workspace_root: str = "./workspaces"):
        self.workspace_root = Path(workspace_root).resolve()
        self.workspace_root.mkdir(parents=True, exist_ok=True)

    def create_worktree(
        self,
        repo_path: str,
        task_id: str,
        base_branch: str = "main",
    ) -> Dict[str, Any]:
        """Create an isolated Git worktree for a task.

        Args:
            repo_path: Path to the source Git repository.
            task_id: Unique task ID.
            base_branch: Base branch to create the task branch from.

        Returns:
            Dict with worktree path, branch name, base commit, and status.
        """
        repo = Path(repo_path).resolve()

        # Verify it's a valid Git repository
        if not self._is_git_repo(repo):
            return {
                "success": False,
                "error": f"Not a valid Git repository: {repo_path}",
            }

        # Get base commit
        base_commit = self._get_base_commit(repo, base_branch)
        if not base_commit:
            return {
                "success": False,
                "error": f"Could not get base commit for branch {base_branch}",
            }

        # Create unique branch name
        branch_name = f"twinforge/task-{task_id}"

        # Create worktree directory
        worktree_path = self.workspace_root / f"task-{task_id}"
        worktree_path.mkdir(parents=True, exist_ok=True)

        try:
            # Create worktree with a new branch in one command
            # git worktree add -b <branch> <path> <start-point>
            self._run_git(
                repo,
                ["worktree", "add", "-b", branch_name, str(worktree_path), base_commit],
            )

            logger.info(f"Created worktree for task {task_id} at {worktree_path}")

            return {
                "success": True,
                "worktree_path": str(worktree_path),
                "branch_name": branch_name,
                "base_commit": base_commit,
                "base_branch": base_branch,
            }

        except subprocess.CalledProcessError as e:
            logger.exception(f"Failed to create worktree for task {task_id}")
            # Clean up on failure
            self._cleanup_worktree(repo, worktree_path, branch_name)
            return {
                "success": False,
                "error": str(e),
            }

    def remove_worktree(
        self,
        repo_path: str,
        task_id: str,
        force: bool = False,
        preserve_for_debug: bool = False,
    ) -> Dict[str, Any]:
        """Remove a Git worktree for a task.

        Args:
            repo_path: Path to the source Git repository.
            task_id: Unique task ID.
            force: Force removal even if worktree has modifications.
            preserve_for_debug: If True, keep the worktree directory but remove the Git worktree link.

        Returns:
            Dict with success status.
        """
        repo = Path(repo_path).resolve()
        branch_name = f"twinforge/task-{task_id}"
        worktree_path = self.workspace_root / f"task-{task_id}"

        try:
            # Remove the worktree link
            if worktree_path.exists():
                if force:
                    self._run_git(repo, ["worktree", "remove", str(worktree_path), "--force"])
                else:
                    self._run_git(repo, ["worktree", "remove", str(worktree_path)])

                if preserve_for_debug:
                    logger.info(f"Preserved worktree directory for debugging: {worktree_path}")
                else:
                    # Clean up the directory
                    import shutil
                    if worktree_path.exists():
                        shutil.rmtree(worktree_path, ignore_errors=True)

            # Delete the branch
            try:
                self._run_git(repo, ["branch", "-D", branch_name])
            except subprocess.CalledProcessError:
                pass  # Branch might not exist or already deleted

            logger.info(f"Removed worktree for task {task_id}")
            return {"success": True}

        except subprocess.CalledProcessError as e:
            logger.exception(f"Failed to remove worktree for task {task_id}")
            return {
                "success": False,
                "error": str(e),
            }

    def get_diff(
        self,
        repo_path: str,
        task_id: str,
        base_commit: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get the diff of changes in a task worktree.

        Args:
            repo_path: Path to the source Git repository.
            task_id: Unique task ID.
            base_commit: Base commit to diff against. If None, uses the branch base.

        Returns:
            Dict with diff content and changed files.
        """
        worktree_path = self.workspace_root / f"task-{task_id}"
        branch_name = f"twinforge/task-{task_id}"

        if not worktree_path.exists():
            return {
                "success": False,
                "error": f"Worktree not found: {worktree_path}",
            }

        try:
            # Run git diff inside the worktree, comparing against base_commit
            if base_commit:
                diff_args = ["diff", base_commit, "HEAD"]
            else:
                diff_args = ["diff"]

            # Get changed files
            result = self._run_git(
                worktree_path,
                ["diff", "--name-only"] + ([] if base_commit else []) + ([base_commit, "HEAD"] if base_commit else []),
            )
            changed_files = [f.strip() for f in result.stdout.split("\n") if f.strip()]

            # Get full diff
            diff_result = self._run_git(worktree_path, diff_args)

            return {
                "success": True,
                "diff": diff_result.stdout,
                "changed_files": changed_files,
                "branch_name": branch_name,
                "worktree_path": str(worktree_path),
            }

        except subprocess.CalledProcessError as e:
            logger.exception(f"Failed to get diff for task {task_id}")
            return {
                "success": False,
                "error": str(e),
            }

    def commit_changes(
        self,
        repo_path: str,
        task_id: str,
        message: str,
    ) -> Dict[str, Any]:
        """Commit changes in a task worktree.

        Args:
            repo_path: Path to the source Git repository.
            task_id: Unique task ID.
            message: Commit message.

        Returns:
            Dict with success status and commit hash.
        """
        repo = Path(repo_path).resolve()
        worktree_path = self.workspace_root / f"task-{task_id}"

        try:
            # Stage all changes
            self._run_git(worktree_path, ["add", "-A"])

            # Commit
            result = self._run_git(
                worktree_path,
                ["commit", "-m", message],
            )

            # Get commit hash
            commit_hash = self._run_git(worktree_path, ["rev-parse", "HEAD"]).stdout.strip()

            logger.info(f"Committed changes for task {task_id}: {commit_hash}")
            return {
                "success": True,
                "commit_hash": commit_hash,
                "message": message,
            }

        except subprocess.CalledProcessError as e:
            logger.exception(f"Failed to commit changes for task {task_id}")
            return {
                "success": False,
                "error": str(e),
            }

    def list_worktrees(self, repo_path: str) -> List[Dict[str, str]]:
        """List all Git worktrees for a repository.

        Args:
            repo_path: Path to the source Git repository.

        Returns:
            List of worktree info dicts.
        """
        repo = Path(repo_path).resolve()

        try:
            result = self._run_git(repo, ["worktree", "list", "--porcelain"])
            worktrees = []
            current = {}
            for line in result.stdout.split("\n"):
                if line == "":
                    if current:
                        worktrees.append(current)
                        current = {}
                elif line.startswith("worktree "):
                    current["path"] = line[len("worktree "):]
                elif line.startswith("branch "):
                    current["branch"] = line[len("branch "):]
            if current:
                worktrees.append(current)
            return worktrees
        except subprocess.CalledProcessError:
            return []

    # ---- Private helpers ----

    def _is_git_repo(self, path: Path) -> bool:
        """Check if a path is a valid Git repository."""
        try:
            self._run_git(path, ["rev-parse", "--is-inside-work-tree"])
            return True
        except subprocess.CalledProcessError:
            return False

    def _get_base_commit(self, repo: Path, branch: str) -> Optional[str]:
        """Get the base commit for a branch."""
        try:
            result = self._run_git(repo, ["rev-parse", branch])
            return result.stdout.strip()
        except subprocess.CalledProcessError:
            return None

    def _run_git(self, cwd: Path | str, args: List[str]) -> subprocess.CompletedProcess:
        """Run a Git command."""
        return subprocess.run(
            ["git"] + args,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )

    def _cleanup_worktree(
        self,
        repo: Path,
        worktree_path: Path,
        branch_name: str,
    ) -> None:
        """Clean up a failed worktree creation."""
        try:
            self._run_git(repo, ["worktree", "remove", str(worktree_path), "--force"])
        except subprocess.CalledProcessError:
            pass
        try:
            self._run_git(repo, ["branch", "-D", branch_name])
        except subprocess.CalledProcessError:
            pass
        import shutil
        if worktree_path.exists():
            shutil.rmtree(worktree_path, ignore_errors=True)


# Singleton instance
worktree_manager = WorktreeManager()
