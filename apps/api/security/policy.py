"""Security policy engine for TwinForge.

Implements command allowlists, destructive command detection,
and permission boundaries for agent execution.
"""

import re
import logging
from typing import Optional, List, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class CommandPolicyResult:
    """Result of checking a command against the security policy."""
    allowed: bool
    reason: Optional[str] = None
    requires_approval: bool = False


class CommandPolicy:
    """Command execution policy for agent commands.

    Defines allowlists for safe commands and deny patterns for
    destructive operations. Agents must not execute commands
    that match deny patterns without explicit human approval.
    """

    # Commands that are always allowed (read-only, safe)
    SAFE_COMMANDS = [
        r"^git\s+(status|log|diff|branch|show|rev-parse|ls-files|remote\s+(-v)?)$",
        r"^ls(\s+.*)?$",
        r"^pwd$",
        r"^cat\s+.+$",
        r"^head\s+.+$",
        r"^tail\s+.+$",
        r"^grep\s+.+$",
        r"^find\s+.+$",
        r"^(python\s+(-m\s+)?)?pytest(\s+.*)?$",
        r"^(python\s+(-m\s+)?)?ruff(\s+.*)?$",
        r"^(python\s+(-m\s+)?)?mypy(\s+.*)?$",
        r"^npm\s+(test|run\s+lint|run\s+build|run\s+typecheck)(\s+.*)?$",
        r"^npx\s+(tsc|eslint|playwright)(\s+.*)?$",
        r"^agy\s+--help$",
        r"^agy\s+doctor$",
    ]

    # Patterns that indicate destructive operations
    DESTRUCTIVE_PATTERNS = [
        r"\brm\s+(-rf|-r|-f)\s+",
        r"\brmdir\s+/s\s+/q\s+",
        r"\bdel\s+/f\s+/q\s+",
        r"\bformat\s+",
        r"\bmkfs\s+",
        r"\bdd\s+",
        r"\bshutdown\s+",
        r"\breboot\s+",
        r"\bhalt\s+",
        r"\bpoweroff\s+",
        r"\bgit\s+push(\s+.*)?(--force|-f)",
        r"\bgit\s+push(\s+.*)?--force-with-lease",
        r"\bgit\s+reset\s+--hard",
        r"\bgit\s+clean\s+(-fd|-f|-d)",
        r"\bgit\s+checkout\s+--\.",
        r"\bgit\s+checkout\s+.*--force",
        r"\bsudo\s+",
        r"\brunas\s+",
        r"\bchmod\s+777\s+",
        r"\bchown\s+",
        r"\breg\s+delete\s+",
        r"\breg\s+add\s+",
        r"\bnet\s+stop\s+",
        r"\bnet\s+start\s+",
        r"\bsc\s+delete\s+",
        r"\bsc\s+stop\s+",
    ]

    # Commands that require approval but aren't necessarily destructive
    APPROVAL_REQUIRED_PATTERNS = [
        r"\bgit\s+(commit|merge|push|pull|rebase|cherry-pick)",
        r"\bnpm\s+(install|uninstall|publish|ci)",
        r"\bpip\s+(install|uninstall)",
        r"\bdocker\s+(build|run|push|pull|rm|rmi|stop|start|restart)",
        r"\bagy\s+(run|exec|send)",
    ]

    def __init__(
        self,
        allow_destructive: bool = False,
        require_approval_for: Optional[List[str]] = None,
    ):
        """Initialize the command policy.

        Args:
            allow_destructive: If True, destructive commands are allowed
                (not recommended for production).
            require_approval_for: Additional command patterns that require
                human approval before execution.
        """
        self.allow_destructive = allow_destructive
        self.require_approval_patterns = require_approval_for or []

    def check(self, command: str) -> CommandPolicyResult:
        """Check if a command is allowed under the current policy.

        Args:
            command: The shell command to check.

        Returns:
            CommandPolicyResult with allowed status and reason.
        """
        command = command.strip()

        # Check destructive patterns first
        for pattern in self.DESTRUCTIVE_PATTERNS:
            if re.search(pattern, command, re.IGNORECASE):
                if self.allow_destructive:
                    logger.warning(
                        f"Destructive command allowed (policy override): {command[:100]}"
                    )
                    return CommandPolicyResult(
                        allowed=True,
                        reason="Destructive command allowed by policy override",
                        requires_approval=True,
                    )
                return CommandPolicyResult(
                    allowed=False,
                    reason=(
                        f"Command matches destructive pattern: {pattern}. "
                        f"Destructive operations are not allowed by default."
                    ),
                    requires_approval=True,
                )

        # Check approval-required patterns
        for pattern in self.APPROVAL_REQUIRED_PATTERNS + self.require_approval_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                return CommandPolicyResult(
                    allowed=True,
                    reason="Command requires human approval",
                    requires_approval=True,
                )

        # Check safe commands allowlist
        for pattern in self.SAFE_COMMANDS:
            if re.match(pattern, command, re.IGNORECASE):
                return CommandPolicyResult(
                    allowed=True,
                    reason="Command matches safe allowlist",
                )

        # Default: deny unknown commands
        return CommandPolicyResult(
            allowed=False,
            reason=(
                f"Command not in safe allowlist: {command[:100]}. "
                f"Add to allowlist or request explicit approval."
            ),
            requires_approval=True,
        )


# Default policy instance
default_policy = CommandPolicy()
