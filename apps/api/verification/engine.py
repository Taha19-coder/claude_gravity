"""TwinForge verification engine.

Runs deterministic verification checks without AI tokens:
- Python: pytest, Ruff, mypy
- JavaScript/TypeScript: npm test, ESLint, TypeScript type checking, production build
- Web applications: Playwright tests

Features:
- Timeouts for all commands
- Capture stdout and stderr
- Record exit codes and execution duration
- Limit log size
- Redact secrets
- Store structured results
"""

import asyncio
import json
import logging
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)

# Secret patterns to redact from logs
SECRET_PATTERNS = [
    re.compile(r'(?i)(api[_-]?key|apikey)\s*[:=]\s*["\']?([^\s"\']+)', re.IGNORECASE),
    re.compile(r'(?i)(secret|password|passwd|pwd)\s*[:=]\s*["\']?([^\s"\']+)', re.IGNORECASE),
    re.compile(r'(?i)(token|access[_-]?token|bearer)\s*[:=]\s*["\']?([^\s"\']+)', re.IGNORECASE),
    re.compile(r'(?i)(private[_-]?key|ssh[_-]?key)\s*[:=]\s*["\']?([^\s"\']+)', re.IGNORECASE),
    re.compile(r'(?i)(database[_-]?url|db[_-]?url|connection[_-]?string)\s*[:=]\s*["\']?([^\s"\']+)', re.IGNORECASE),
    re.compile(r'(?i)(aws[_-]?access[_-]?key|aws[_-]?secret[_-]?key)', re.IGNORECASE),
    re.compile(r'(?i)(github[_-]?token|gitlab[_-]?token)', re.IGNORECASE),
]

# Max log size in characters
MAX_LOG_SIZE = 50000


def redact_secrets(text: str) -> str:
    """Redact potential secrets from text.

    Args:
        text: The text to redact.

    Returns:
        Text with secrets replaced by [REDACTED].
    """
    result = text
    for pattern in SECRET_PATTERNS:
        result = pattern.sub(r'\1=[REDACTED]', result)
    return result


def truncate_log(text: str, max_size: int = MAX_LOG_SIZE) -> str:
    """Truncate a log to a maximum size.

    Args:
        text: The text to truncate.
        max_size: Maximum size in characters.

    Returns:
        Truncated text with a notice if truncated.
    """
    if len(text) <= max_size:
        return text
    half = max_size // 2
    return (
        text[:half]
        + f"\n\n... [LOG TRUNCATED: {len(text)} total characters, showing first and last {half} chars] ...\n\n"
        + text[-half:]
    )


class VerificationResult:
    """Result of a verification command execution."""

    def __init__(
        self,
        command: str,
        status: str,  # passed, failed, error, skipped
        exit_code: Optional[int],
        duration: float,
        stdout: str,
        stderr: str,
        stdout_path: Optional[str] = None,
        stderr_path: Optional[str] = None,
    ):
        self.command = command
        self.status = status
        self.exit_code = exit_code
        self.duration = duration
        self.stdout = stdout
        self.stderr = stderr
        self.stdout_path = stdout_path
        self.stderr_path = stderr_path
        self.timestamp = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "command": self.command,
            "status": self.status,
            "exit_code": self.exit_code,
            "duration": self.duration,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "stdout_path": self.stdout_path,
            "stderr_path": self.stderr_path,
            "timestamp": self.timestamp.isoformat(),
        }


class VerificationEngine:
    """Runs verification commands for a project.

    Detects the project environment and runs appropriate checks.
    All commands run with timeouts and output is captured and redacted.
    """

    def __init__(self, workspace_path: str, log_root: str = "./logs"):
        self.workspace_path = Path(workspace_path).resolve()
        self.log_root = Path(log_root).resolve()
        self.log_root.mkdir(parents=True, exist_ok=True)

    def detect_project_type(self) -> str:
        """Detect the project type based on files in the workspace.

        Returns:
            One of: 'python', 'javascript', 'typescript', 'web', 'unknown'
        """
        if (self.workspace_path / "package.json").exists():
            pkg = self._read_json("package.json")
            if pkg:
                deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
                if "typescript" in deps:
                    return "typescript"
                if "react" in deps or "next" in deps or "vue" in deps:
                    return "web"
                return "javascript"

        if (self.workspace_path / "pyproject.toml").exists() or \
           (self.workspace_path / "requirements.txt").exists() or \
           (self.workspace_path / "setup.py").exists() or \
           (self.workspace_path / "setup.cfg").exists():
            return "python"

        return "unknown"

    def _read_json(self, filename: str) -> Optional[dict]:
        """Read a JSON file from the workspace."""
        try:
            with open(self.workspace_path / filename, "r") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return None

    def get_verification_commands(self) -> List[Dict[str, str]]:
        """Get the list of verification commands for the project.

        Returns:
            List of dicts with 'name' and 'command' keys.
        """
        project_type = self.detect_project_type()

        if project_type == "python":
            return [
                {"name": "pytest", "command": "pytest -v"},
                {"name": "ruff", "command": "ruff check ."},
                {"name": "mypy", "command": "mypy ."},
            ]
        elif project_type == "typescript":
            return [
                {"name": "tsc", "command": "npx tsc --noEmit"},
                {"name": "eslint", "command": "npx eslint ."},
                {"name": "npm test", "command": "npm test -- --watchAll=false"},
                {"name": "build", "command": "npm run build"},
            ]
        elif project_type == "javascript":
            return [
                {"name": "eslint", "command": "npx eslint ."},
                {"name": "npm test", "command": "npm test -- --watchAll=false"},
            ]
        elif project_type == "web":
            return [
                {"name": "playwright", "command": "npx playwright test"},
                {"name": "npm test", "command": "npm test -- --watchAll=false"},
                {"name": "build", "command": "npm run build"},
            ]
        else:
            return []

    async def run_command(
        self,
        name: str,
        command: str,
        timeout: int = 120,
        cwd: Optional[str] = None,
    ) -> VerificationResult:
        """Run a single verification command.

        Args:
            name: Human-readable name of the check.
            command: Shell command to run.
            timeout: Timeout in seconds.
            cwd: Working directory (defaults to workspace).

        Returns:
            VerificationResult with execution details.
        """
        start = datetime.utcnow()
        work_dir = cwd or str(self.workspace_path)

        # Write command to a temp file for logging
        log_prefix = f"{name}_{start.strftime('%Y%m%d_%H%M%S')}"

        try:
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=work_dir,
            )

            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                duration = (datetime.utcnow() - start).total_seconds()
                return VerificationResult(
                    command=command,
                    status="error",
                    exit_code=-1,
                    duration=duration,
                    stdout="",
                    stderr=f"Command timed out after {timeout} seconds",
                )

            duration = (datetime.utcnow() - start).total_seconds()

            stdout = redact_secrets(stdout_bytes.decode("utf-8", errors="replace"))
            stderr = redact_secrets(stderr_bytes.decode("utf-8", errors="replace"))

            stdout = truncate_log(stdout)
            stderr = truncate_log(stderr)

            # Save logs to files
            stdout_path = self._save_log(log_prefix + "_stdout.log", stdout)
            stderr_path = self._save_log(log_prefix + "_stderr.log", stderr)

            if process.returncode == 0:
                status = "passed"
            else:
                status = "failed"

            return VerificationResult(
                command=command,
                status=status,
                exit_code=process.returncode,
                duration=duration,
                stdout=stdout,
                stderr=stderr,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
            )

        except Exception as e:
            logger.exception(f"Verification command failed: {command}")
            duration = (datetime.utcnow() - start).total_seconds()
            return VerificationResult(
                command=command,
                status="error",
                exit_code=-1,
                duration=duration,
                stdout="",
                stderr=str(e),
            )

    async def run_all(
        self,
        commands: Optional[List[Dict[str, str]]] = None,
        timeout: int = 120,
    ) -> List[VerificationResult]:
        """Run all verification commands.

        Args:
            commands: List of command dicts. If None, auto-detects from project type.
            timeout: Timeout per command in seconds.

        Returns:
            List of VerificationResult objects.
        """
        if commands is None:
            commands = self.get_verification_commands()

        results = []
        for cmd in commands:
            result = await self.run_command(
                name=cmd["name"],
                command=cmd["command"],
                timeout=timeout,
            )
            results.append(result)

            # Log the result
            logger.info(
                f"Verification {result.status}: {cmd['name']} "
                f"(exit_code={result.exit_code}, duration={result.duration:.2f}s)"
            )

        return results

    def _save_log(self, filename: str, content: str) -> str:
        """Save log content to a file.

        Args:
            filename: Log filename.
            content: Log content.

        Returns:
            Path to the saved log file.
        """
        log_path = self.log_root / filename
        try:
            with open(log_path, "w", encoding="utf-8") as f:
                f.write(content)
        except OSError as e:
            logger.warning(f"Failed to save log file {log_path}: {e}")
        return str(log_path)

    def get_summary(self, results: List[VerificationResult]) -> Dict[str, Any]:
        """Get a summary of verification results.

        Args:
            results: List of VerificationResult objects.

        Returns:
            Summary dict with pass/fail counts and details.
        """
        passed = sum(1 for r in results if r.status == "passed")
        failed = sum(1 for r in results if r.status == "failed")
        errors = sum(1 for r in results if r.status == "error")
        skipped = sum(1 for r in results if r.status == "skipped")
        total_duration = sum(r.duration for r in results)

        return {
            "total": len(results),
            "passed": passed,
            "failed": failed,
            "errors": errors,
            "skipped": skipped,
            "all_passed": failed == 0 and errors == 0,
            "total_duration": round(total_duration, 2),
            "results": [r.to_dict() for r in results],
        }


# Singleton instance
verification_engine = VerificationEngine(workspace_path=".")
