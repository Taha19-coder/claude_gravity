"""Base agent adapter interface for TwinForge."""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class AgentResult:
    """Standard result from an agent execution."""
    success: bool
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    token_usage: int = 0
    estimated_cost: float = 0.0
    duration: float = 0.0


class AgentAdapter(ABC):
    """Abstract base class for all agent adapters."""

    @abstractmethod
    async def execute(self, task_description: str, context: Dict[str, Any]) -> AgentResult:
        """Execute a task with the agent.

        Args:
            task_description: Description of the task to execute.
            context: Additional context (plan, acceptance criteria, workspace path, etc.).

        Returns:
            AgentResult with success status and output.
        """
        pass

    @abstractmethod
    async def get_status(self, session_id: str) -> Dict[str, Any]:
        """Get the status of an agent session.

        Args:
            session_id: The agent session ID.

        Returns:
            Dict with status information.
        """
        pass

    @abstractmethod
    async def cancel(self, session_id: str) -> bool:
        """Cancel an agent session.

        Args:
            session_id: The agent session ID.

        Returns:
            True if cancellation was successful.
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the agent name."""
        pass

    @property
    @abstractmethod
    def role(self) -> str:
        """Return the agent role (planner, developer, reviewer)."""
        pass

    @property
    @abstractmethod
    def is_available(self) -> bool:
        """Return whether the agent is available for use."""
        pass
