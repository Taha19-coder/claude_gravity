"""TwinForge task state machine.

Defines valid states, transitions, and transition validation.
"""

from enum import Enum
from typing import Optional


class TaskStatus(str, Enum):
    CREATED = "CREATED"
    ANALYZING = "ANALYZING"
    PLANNING = "PLANNING"
    PLAN_READY = "PLAN_READY"
    WORKSPACE_CREATING = "WORKSPACE_CREATING"
    IMPLEMENTING = "IMPLEMENTING"
    VERIFYING = "VERIFYING"
    REVIEW_ROUTING = "REVIEW_ROUTING"
    REVIEW_BLOCKED = "REVIEW_BLOCKED"
    FIXING = "FIXING"
    READY_FOR_APPROVAL = "READY_FOR_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"


# Valid transitions: from_state -> set of allowed to_states
# BUDGET_EXCEEDED is reachable from any non-terminal state
_VALID_BASE = {
    TaskStatus.CREATED: {
        TaskStatus.ANALYZING,
        TaskStatus.CANCELLED,
        TaskStatus.FAILED,
    },
    TaskStatus.ANALYZING: {
        TaskStatus.PLANNING,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.PLANNING: {
        TaskStatus.PLAN_READY,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.PLAN_READY: {
        TaskStatus.WORKSPACE_CREATING,
        TaskStatus.CANCELLED,
    },
    TaskStatus.WORKSPACE_CREATING: {
        TaskStatus.IMPLEMENTING,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.IMPLEMENTING: {
        TaskStatus.VERIFYING,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.VERIFYING: {
        TaskStatus.REVIEW_ROUTING,
        TaskStatus.FIXING,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.REVIEW_ROUTING: {
        TaskStatus.READY_FOR_APPROVAL,
        TaskStatus.FIXING,
        TaskStatus.REVIEW_BLOCKED,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.REVIEW_BLOCKED: {
        TaskStatus.FIXING,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.FIXING: {
        TaskStatus.VERIFYING,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.READY_FOR_APPROVAL: {
        TaskStatus.APPROVED,
        TaskStatus.REJECTED,
        TaskStatus.CANCELLED,
    },
}

# Add BUDGET_EXCEEDED to all non-terminal states
VALID_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    state: transitions | {TaskStatus.BUDGET_EXCEEDED}
    for state, transitions in _VALID_BASE.items()
}
# Terminal states — no outgoing transitions
VALID_TRANSITIONS[TaskStatus.APPROVED] = set()
VALID_TRANSITIONS[TaskStatus.REJECTED] = set()
VALID_TRANSITIONS[TaskStatus.FAILED] = set()
VALID_TRANSITIONS[TaskStatus.CANCELLED] = set()
VALID_TRANSITIONS[TaskStatus.BUDGET_EXCEEDED] = set()
VALID_TRANSITIONS[TaskStatus.REVIEW_BLOCKED] = set()


class TransitionError(ValueError):
    """Raised when an invalid state transition is attempted."""


def validate_transition(from_status: str, to_status: str) -> None:
    """Validate that a state transition is allowed.

    Args:
        from_status: Current task status.
        to_status: Desired new task status.

    Raises:
        TransitionError: If the transition is not valid.
    """
    from_enum = TaskStatus(from_status)
    to_enum = TaskStatus(to_status)

    if to_enum not in VALID_TRANSITIONS.get(from_enum, set()):
        raise TransitionError(
            f"Invalid transition from {from_status} to {to_status}. "
            f"Allowed: {[s.value for s in VALID_TRANSITIONS.get(from_enum, set())]}"
        )


def is_terminal(status: str) -> bool:
    """Check if a status is terminal (no outgoing transitions)."""
    return TaskStatus(status) in {
        TaskStatus.APPROVED,
        TaskStatus.REJECTED,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
        TaskStatus.BUDGET_EXCEEDED,
        TaskStatus.REVIEW_BLOCKED,
    }


TERMINAL_STATES = frozenset({
    TaskStatus.APPROVED,
    TaskStatus.REJECTED,
    TaskStatus.FAILED,
    TaskStatus.CANCELLED,
    TaskStatus.BUDGET_EXCEEDED,
    TaskStatus.REVIEW_BLOCKED,
})

REVIEW_ROUTING_OUTCOMES = {
    "approved": TaskStatus.READY_FOR_APPROVAL,
    "needs_changes": TaskStatus.FIXING,
    "blocked": TaskStatus.REVIEW_BLOCKED,
    "review_error": TaskStatus.REVIEW_BLOCKED,
    "not_required": TaskStatus.READY_FOR_APPROVAL,
}
