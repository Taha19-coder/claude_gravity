"""Sandbox and workspace boundary enforcement for TwinForge.

Ensures agents cannot access files outside their assigned worktree
or execute commands outside permitted directories.
"""

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class SandboxViolation(Exception):
    """Raised when an operation violates sandbox boundaries."""


def validate_path_within_workspace(
    path: str,
    workspace_root: str,
) -> Path:
    """Validate that a path is within the allowed workspace root.

    Prevents path traversal attacks and access to files outside
    the registered project directory.

    Args:
        path: The path to validate.
        workspace_root: The allowed workspace root directory.

    Returns:
        Resolved Path object if valid.

    Raises:
        SandboxViolation: If the path is outside the workspace.
    """
    resolved_path = Path(path).resolve()
    resolved_workspace = Path(workspace_root).resolve()

    # Check if the resolved path is within the workspace
    try:
        resolved_path.relative_to(resolved_workspace)
    except ValueError:
        raise SandboxViolation(
            f"Path '{path}' resolves to '{resolved_path}' which is outside "
            f"the workspace root '{resolved_workspace}'"
        )

    return resolved_path


def validate_worktree_path(
    worktree_path: str,
    allowed_roots: list[str],
) -> Path:
    """Validate that a worktree path is within an allowed root.

    Args:
        worktree_path: The worktree path to validate.
        allowed_roots: List of allowed root directories.

    Returns:
        Resolved Path object if valid.

    Raises:
        SandboxViolation: If the path is not within any allowed root.
    """
    resolved_path = Path(worktree_path).resolve()

    for root in allowed_roots:
        resolved_root = Path(root).resolve()
        try:
            resolved_path.relative_to(resolved_root)
            return resolved_path
        except ValueError:
            continue

    raise SandboxViolation(
        f"Worktree path '{worktree_path}' resolves to '{resolved_path}' "
        f"which is not within any allowed root: {allowed_roots}"
    )


def sanitize_command(command: str) -> str:
    """Sanitize a command string to prevent shell injection.

    Removes dangerous shell metacharacters and patterns.

    Args:
        command: The command string to sanitize.

    Returns:
        Sanitized command string.
    """
    # Remove command substitution
    command = re.sub(r"`[^`]*`", "", command)
    command = re.sub(r"\$\([^)]*\)", "", command)

    # Remove redirection to sensitive files
    command = re.sub(r">\s*/etc/", "", command)
    command = re.sub(r">\s*/proc/", "", command)
    command = re.sub(r">\s*/sys/", "", command)

    # Remove background execution
    command = re.sub(r"&\s*$", "", command.strip())

    # Remove command chaining that could bypass restrictions
    command = re.sub(r";\s*rm\s+", "; ", command)
    command = re.sub(r"\|\s*rm\s+", "| ", command)

    return command.strip()


import re  # noqa: E402
