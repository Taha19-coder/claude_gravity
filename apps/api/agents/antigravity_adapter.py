"""Antigravity CLI adapter for TwinForge developer role.

Integrates with the Antigravity CLI (`agy`) via subprocess invocation.

Antigravity is responsible for:
- Implementing the planned feature
- Editing files in the assigned worktree
- Running relevant commands
- Creating or updating tests
- Fixing ordinary implementation errors
- Reporting changed files and completion status
"""

import asyncio
import json
import logging
import os
import subprocess
from datetime import datetime
from typing import Optional, Dict, Any
from pathlib import Path

from agents.base import AgentAdapter, AgentResult
from core.config import settings

logger = logging.getLogger(__name__)


class AntigravityAdapter(AgentAdapter):
    """Antigravity CLI agent adapter.

    Invokes the `agy` CLI as a subprocess to implement tasks in an
    isolated Git worktree. The CLI is the actual Antigravity coding agent
    — the Antigravity Python SDK (google-antigravity) is a different product
    for building agents with Gemini, not for controlling Antigravity.
    """

    def __init__(self):
        self.cli_path = settings.ANTIGRAVITY_CLI_PATH or "agy"
        self._available = self._check_cli_available()

    @property
    def name(self) -> str:
        return "antigravity"

    @property
    def role(self) -> str:
        return "developer"

    @property
    def is_available(self) -> bool:
        return self._available

    def _check_cli_available(self) -> bool:
        """Check if the Antigravity CLI is available on PATH."""
        try:
            result = subprocess.run(
                [self.cli_path, "--help"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            return False

    async def execute(self, task_description: str, context: Dict[str, Any]) -> AgentResult:
        """Execute a task using Antigravity CLI.

        Args:
            task_description: The task to implement.
            context: Must include 'worktree_path', 'plan', 'acceptance_criteria'.

        Returns:
            AgentResult with implementation results.
        """
        start = datetime.utcnow()

        if not self._available:
            return AgentResult(
                success=False,
                error=f"Antigravity CLI not available at {self.cli_path}. Install from https://antigravity.google/cli",
            )

        worktree_path = context.get("worktree_path")
        if not worktree_path:
            return AgentResult(
                success=False,
                error="worktree_path is required in context",
            )

        plan = context.get("plan", {})
        acceptance_criteria = context.get("acceptance_criteria", "")

        try:
            # Build the prompt for Antigravity
            prompt = self._build_implementation_prompt(task_description, plan, acceptance_criteria)

            # Run Antigravity CLI non-interactively
            # Note: We need to verify the actual CLI flags for non-interactive mode
            # This is a placeholder implementation that will need adjustment
            # based on the actual Antigravity CLI API
            result = await asyncio.to_thread(
                self._run_agency,
                worktree_path,
                prompt,
            )

            duration = (datetime.utcnow() - start).total_seconds()

            if result["returncode"] == 0:
                # Parse output to find changed files
                changed_files = self._parse_changed_files(result["stdout"], worktree_path)

                return AgentResult(
                    success=True,
                    output={
                        "changed_files": changed_files,
                        "stdout": result["stdout"],
                        "stderr": result["stderr"],
                        "worktree_path": worktree_path,
                    },
                    duration=duration,
                )
            else:
                return AgentResult(
                    success=False,
                    error=result["stderr"] or "Antigravity CLI failed",
                    output={
                        "stdout": result["stdout"],
                        "stderr": result["stderr"],
                        "worktree_path": worktree_path,
                    },
                    duration=duration,
                )

        except Exception as e:
            logger.exception("Antigravity execution failed")
            duration = (datetime.utcnow() - start).total_seconds()
            return AgentResult(
                success=False,
                error=str(e),
                duration=duration,
            )

    def _run_agency(self, worktree_path: str, prompt: str) -> Dict[str, Any]:
        """Run Antigravity CLI synchronously.

        This is run in a thread via asyncio.to_thread to avoid blocking
        the event loop.
        """
        # Try common non-interactive invocation patterns
        # The actual flags depend on the Antigravity CLI version
        cmd = [
            self.cli_path,
            "--workspace", worktree_path,
            "--prompt", prompt,
            "--non-interactive",
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
                cwd=worktree_path,
            )
            return {
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
        except subprocess.TimeoutExpired:
            return {
                "returncode": -1,
                "stdout": "",
                "stderr": "Antigravity CLI timed out after 300 seconds",
            }

    def _build_implementation_prompt(
        self,
        task_description: str,
        plan: Dict[str, Any],
        acceptance_criteria: str,
    ) -> str:
        """Build the implementation prompt for Antigravity."""
        steps = plan.get("implementation_steps", [])
        steps_text = "\n".join(
            f"  {s.get('step', i+1)}. {s.get('title', '')}: {s.get('description', '')}"
            for i, s in enumerate(steps)
        )

        affected = plan.get("affected_files", [])
        files_text = "\n".join(f"  - {f}" for f in affected) if affected else "  (none specified)"

        ac_list = plan.get("acceptance_criteria", [])
        ac_text = "\n".join(f"  - {ac.get('description', '')}" for ac in ac_list) if ac_list else acceptance_criteria

        return f"""Implement the following task in this workspace.

TASK:
{task_description}

IMPLEMENTATION PLAN:
{steps_text}

ACCEPTANCE CRITERIA:
{ac_text}

FILES TO MODIFY:
{files_text}

Instructions:
1. Implement the feature according to the plan and acceptance criteria
2. Create or update tests as needed
3. Do not modify files outside the listed affected files unless necessary
4. Report which files were changed
5. Do not commit or push changes — TwinForge handles Git operations

Begin implementation now."""

    def _parse_changed_files(self, stdout: str, worktree_path: str) -> list[str]:
        """Parse changed files from Antigravity output.

        This is a heuristic — the actual format depends on the CLI output.
        """
        changed = []
        for line in stdout.split("\n"):
            line = line.strip()
            if line.startswith("- ") or line.startswith("* "):
                changed.append(line[2:].strip())
            elif line.endswith((".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".rb", ".cs")):
                changed.append(line)
        return changed

    async def get_status(self, session_id: str) -> Dict[str, Any]:
        """Get the status of an Antigravity session."""
        return {
            "session_id": session_id,
            "agent": self.name,
            "role": self.role,
            "available": self.is_available,
            "status": "idle",
        }

    async def cancel(self, session_id: str) -> bool:
        """Cancel an Antigravity session."""
        try:
            subprocess.run(
                ["pkill", "-f", "agy"],
                capture_output=True,
                timeout=10,
            )
            return True
        except Exception:
            return False


# Singleton instance
antigravity_adapter = AntigravityAdapter()
