"""Muse Code SDK adapter for TwinForge reviewer role.

Integrates with the Muse Code SDK (`@muse-code/sdk`) for independent QA review.

Muse is responsible for:
- Reviewing Antigravity's diff
- Comparing changes against acceptance criteria
- Finding logic errors and missing edge cases
- Identifying potential regressions
- Checking security-sensitive code
- Reviewing test quality
- Producing actionable findings

Muse operates in read-only mode and must not modify the workspace.

IMPORTANT: Muse Code SDK is a Developer Preview. If it cannot be integrated
reliably, this adapter returns an unavailable state with a clear message.
Do not fake successful reviews.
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


class MuseReviewOutput:
    """Structured review output from Muse."""

    def __init__(
        self,
        status: str,
        summary: str,
        findings: list[Dict[str, Any]],
    ):
        self.status = status  # approved | needs_changes | blocked | review_error
        self.summary = summary
        self.findings = findings

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "summary": self.summary,
            "findings": self.findings,
        }


class MuseAdapter(AgentAdapter):
    """Muse Code agent adapter using the Muse Code SDK.

    Muse Code SDK is a TypeScript SDK for controlling Muse Code sessions
    over the Muse Session Protocol (MSP). It is a Developer Preview.

    If the SDK or Muse runtime is not available, this adapter reports
    itself as unavailable and the system continues without Muse review.
    """

    def __init__(self):
        self.sdk_path = settings.MUSE_RUNTIME_PATH or "npx @muse-code/sdk"
        self._available = self._check_sdk_available()

    @property
    def name(self) -> str:
        return "muse"

    @property
    def role(self) -> str:
        return "reviewer"

    @property
    def is_available(self) -> bool:
        return self._available

    def _check_sdk_available(self) -> bool:
        """Check if the Muse Code SDK is available."""
        try:
            result = subprocess.run(
                ["npx", "@muse-code/sdk", "--help"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            return False

    async def execute(self, task_description: str, context: Dict[str, Any]) -> AgentResult:
        """Review Antigravity's implementation using Muse.

        Args:
            task_description: The original task description.
            context: Must include 'diff', 'acceptance_criteria', 'plan', 'changed_files'.

        Returns:
            AgentResult with structured review findings.
        """
        start = datetime.utcnow()

        if not self._available:
            return AgentResult(
                success=False,
                error=(
                    "Muse Code SDK not available. "
                    "Install with: npm install @muse-code/sdk. "
                    "Muse review is optional — the system continues without it."
                ),
                output={
                    "status": "review_error",
                    "summary": "Muse Code SDK not configured",
                    "findings": [],
                },
            )

        diff = context.get("diff", "")
        acceptance_criteria = context.get("acceptance_criteria", "")
        changed_files = context.get("changed_files", [])
        plan = context.get("plan", {})

        try:
            result = await asyncio.to_thread(
                self._run_muse_review,
                task_description,
                diff,
                acceptance_criteria,
                changed_files,
                plan,
            )

            duration = (datetime.utcnow() - start).total_seconds()

            if result["returncode"] == 0:
                review = self._parse_muse_output(result["stdout"])
                return AgentResult(
                    success=True,
                    output=review.to_dict(),
                    duration=duration,
                )
            else:
                return AgentResult(
                    success=False,
                    error=result["stderr"] or "Muse review failed",
                    output={
                        "status": "review_error",
                        "summary": f"Muse review failed: {result['stderr']}",
                        "findings": [],
                    },
                    duration=duration,
                )

        except Exception as e:
            logger.exception("Muse review failed")
            duration = (datetime.utcnow() - start).total_seconds()
            return AgentResult(
                success=False,
                error=str(e),
                output={
                    "status": "review_error",
                    "summary": str(e),
                    "findings": [],
                },
                duration=duration,
            )

    def _run_muse_review(
        self,
        task_description: str,
        diff: str,
        acceptance_criteria: str,
        changed_files: list[str],
        plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Run Muse Code SDK review synchronously.

        This is run in a thread via asyncio.to_thread.
        """
        # Build the review input as JSON
        review_input = {
            "task": task_description,
            "diff": diff,
            "acceptance_criteria": acceptance_criteria,
            "changed_files": changed_files,
            "plan": plan,
            "mode": "read-only",
            "output_format": "json",
        }

        # Write input to a temp file for the SDK to read
        input_path = os.path.join(os.getcwd(), "muse_review_input.json")
        try:
            with open(input_path, "w") as f:
                json.dump(review_input, f)

            cmd = [
                "npx", "@muse-code/sdk",
                "review",
                "--input", input_path,
                "--format", "json",
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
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
                "stderr": "Muse review timed out after 120 seconds",
            }
        finally:
            # Clean up temp file
            try:
                os.remove(input_path)
            except OSError:
                pass

    def _parse_muse_output(self, stdout: str) -> MuseReviewOutput:
        """Parse Muse's JSON output into a structured review."""
        try:
            data = json.loads(stdout)
            return MuseReviewOutput(
                status=data.get("status", "review_error"),
                summary=data.get("summary", "No summary provided"),
                findings=data.get("findings", []),
            )
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"Failed to parse Muse output: {e}")
            logger.warning(f"Raw output: {stdout[:500]}...")
            return MuseReviewOutput(
                status="review_error",
                summary=f"Failed to parse Muse output: {e}",
                findings=[],
            )

    async def get_status(self, session_id: str) -> Dict[str, Any]:
        """Get the status of a Muse session."""
        return {
            "session_id": session_id,
            "agent": self.name,
            "role": self.role,
            "available": self.is_available,
            "status": "idle",
        }

    async def cancel(self, session_id: str) -> bool:
        """Cancel a Muse session."""
        try:
            subprocess.run(
                ["pkill", "-f", "muse"],
                capture_output=True,
                timeout=10,
            )
            return True
        except Exception:
            return False


# Singleton instance
muse_adapter = MuseAdapter()
