"""Orchestration service — ties state machine, events, risk, and budget together."""

from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from database.models import Task, AgentRun, VerificationRun, Review, TaskEvent
from orchestration.state_machine import (
    validate_transition,
    is_terminal,
    TaskStatus,
    REVIEW_ROUTING_OUTCOMES,
)
from orchestration.events import emit_event
from orchestration.risk import classify_risk, requires_muse_review
from orchestration.budget import check_token_budget, check_cost_budget, check_retry_limit


class OrchestrationService:
    """Service for managing task lifecycle through the state machine."""

    def __init__(self, db: Session):
        self.db = db

    def create_task_event(self, task_id: str, event_type: str, payload: Optional[Dict[str, Any]] = None) -> TaskEvent:
        return emit_event(self.db, task_id, event_type, payload)

    def transition_task(self, task: Task, new_status: str, payload: Optional[Dict[str, Any]] = None) -> Task:
        """Transition a task to a new status with validation and event emission.

        Args:
            task: The task to transition.
            new_status: The new status string.
            payload: Optional event payload.

        Returns:
            The updated task.

        Raises:
            ValueError: If the transition is invalid or the task is terminal.
        """
        if is_terminal(task.status):
            raise ValueError(f"Task {task.id} is already in terminal state: {task.status}")

        validate_transition(task.status, new_status)

        old_status = task.status
        task.status = new_status
        task.updated_at = __import__("datetime").datetime.utcnow()

        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)

        self.create_task_event(
            task.id,
            "task.transitioned",
            {
                "from": old_status,
                "to": new_status,
                "task_id": task.id,
            },
        )

        return task

    def classify_and_set_risk(self, task: Task) -> Task:
        """Classify a task's risk level and save it.

        Args:
            task: The task to classify.

        Returns:
            The updated task.
        """
        risk = classify_risk(task.description, task.title)
        task.risk_level = risk.value
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)

        self.create_task_event(
            task.id,
            "task.risk_classified",
            {"risk_level": risk.value},
        )

        return task

    def check_budgets(self, task: Task) -> Optional[str]:
        """Check all budgets for a task. Returns a reason string if exceeded, None otherwise.

        Args:
            task: The task to check.

        Returns:
            Budget exceeded reason, or None if within budget.
        """
        token_check = check_token_budget(task.actual_token_usage, task.token_budget)
        if not token_check.within_budget:
            return token_check.reason

        cost_check = check_cost_budget(task.estimated_cost, task.cost_budget)
        if not cost_check.within_budget:
            return cost_check.reason

        retry_check = check_retry_limit(task.retry_count, task.max_retries)
        if not retry_check.within_budget:
            return retry_check.reason

        return None

    def enforce_budget_or_fail(self, task: Task) -> Optional[Task]:
        """Check budgets and transition to BUDGET_EXCEEDED if exceeded.

        Args:
            task: The task to check.

        Returns:
            The task if transitioned to BUDGET_EXCEEDED, None if within budget.
        """
        reason = self.check_budgets(task)
        if reason:
            self.transition_task(task, TaskStatus.BUDGET_EXCEEDED, {"reason": reason})
            return task
        return None

    def should_route_to_muse(self, task: Task, verification_passed: bool) -> bool:
        """Determine if a task should be routed to Muse for review.

        Args:
            task: The task.
            verification_passed: Whether automated verification passed.

        Returns:
            True if Muse review is required.
        """
        from orchestration.risk import RiskLevel
        risk = RiskLevel(task.risk_level)
        return requires_muse_review(risk, verification_passed)

    def get_next_status_after_review(self, review_status: str) -> str:
        """Map a Muse review status to the next task status.

        Args:
            review_status: The review status (approved, needs_changes, blocked, review_error).

        Returns:
            The next task status.
        """
        return REVIEW_ROUTING_OUTCOMES.get(review_status, TaskStatus.REVIEW_BLOCKED)

    def record_agent_run(
        self,
        task_id: str,
        agent_name: str,
        role: str,
        status: str = "started",
        session_id: Optional[str] = None,
    ) -> AgentRun:
        """Create an AgentRun record.

        Args:
            task_id: Parent task ID.
            agent_name: Name of the agent (claude, antigravity, muse).
            role: Role of the agent (planner, developer, reviewer).
            status: Initial status.
            session_id: Optional agent session ID.

        Returns:
            The created AgentRun.
        """
        from datetime import datetime

        run = AgentRun(
            task_id=task_id,
            agent_name=agent_name,
            role=role,
            status=status,
            session_id=session_id,
            started_at=datetime.utcnow() if status == "started" else None,
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        self.create_task_event(
            task_id,
            "agent.started",
            {
                "agent_name": agent_name,
                "role": role,
                "agent_run_id": run.id,
            },
        )

        return run

    def complete_agent_run(
        self,
        agent_run: AgentRun,
        status: str = "completed",
        token_usage: int = 0,
        estimated_cost: float = 0.0,
        error_message: Optional[str] = None,
        exit_code: Optional[int] = None,
    ) -> AgentRun:
        """Mark an AgentRun as completed.

        Args:
            agent_run: The AgentRun to complete.
            status: Final status.
            token_usage: Tokens used.
            estimated_cost: Estimated cost.
            error_message: Optional error message.
            exit_code: Optional exit code.

        Returns:
            The updated AgentRun.
        """
        from datetime import datetime

        agent_run.status = status
        agent_run.completed_at = datetime.utcnow()
        agent_run.token_usage = token_usage
        agent_run.estimated_cost = estimated_cost
        agent_run.error_message = error_message
        agent_run.exit_code = exit_code

        self.db.add(agent_run)
        self.db.commit()
        self.db.refresh(agent_run)

        self.create_task_event(
            agent_run.task_id,
            "agent.completed",
            {
                "agent_name": agent_run.agent_name,
                "role": agent_run.role,
                "status": status,
                "agent_run_id": agent_run.id,
                "token_usage": token_usage,
                "estimated_cost": estimated_cost,
            },
        )

        return agent_run

    def record_verification_run(
        self,
        task_id: str,
        command: str,
        status: str = "started",
    ) -> VerificationRun:
        """Create a VerificationRun record.

        Args:
            task_id: Parent task ID.
            command: The verification command.
            status: Initial status.

        Returns:
            The created VerificationRun.
        """
        from datetime import datetime

        run = VerificationRun(
            task_id=task_id,
            command=command,
            status=status,
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        self.create_task_event(
            task_id,
            "verification.started",
            {
                "command": command,
                "verification_run_id": run.id,
            },
        )

        return run

    def complete_verification_run(
        self,
        verification_run: VerificationRun,
        status: str = "completed",
        exit_code: Optional[int] = None,
        duration: Optional[float] = None,
        stdout_path: Optional[str] = None,
        stderr_path: Optional[str] = None,
    ) -> VerificationRun:
        """Mark a VerificationRun as completed.

        Args:
            verification_run: The VerificationRun to complete.
            status: Final status.
            exit_code: Command exit code.
            duration: Execution duration in seconds.
            stdout_path: Path to stdout log.
            stderr_path: Path to stderr log.

        Returns:
            The updated VerificationRun.
        """
        from datetime import datetime

        verification_run.status = status
        verification_run.exit_code = exit_code
        verification_run.duration = duration
        verification_run.stdout_path = stdout_path
        verification_run.stderr_path = stderr_path

        self.db.add(verification_run)
        self.db.commit()
        self.db.refresh(verification_run)

        self.create_task_event(
            verification_run.task_id,
            "verification.completed",
            {
                "command": verification_run.command,
                "status": status,
                "exit_code": exit_code,
                "duration": duration,
                "verification_run_id": verification_run.id,
            },
        )

        return verification_run

    def record_review(
        self,
        task_id: str,
        agent_run_id: Optional[str],
        status: str,
        summary: Optional[str] = None,
        findings: Optional[list] = None,
    ) -> Review:
        """Record a review.

        Args:
            task_id: Parent task ID.
            agent_run_id: Associated AgentRun ID.
            status: Review status (approved, needs_changes, blocked, review_error).
            summary: Review summary.
            findings: List of findings.

        Returns:
            The created Review.
        """
        review = Review(
            task_id=task_id,
            agent_run_id=agent_run_id,
            status=status,
            summary=summary,
            findings_json=findings or [],
        )
        self.db.add(review)
        self.db.commit()
        self.db.refresh(review)

        self.create_task_event(
            task_id,
            "review.completed",
            {
                "status": status,
                "summary": summary,
                "findings_count": len(findings or []),
                "review_id": review.id,
            },
        )

        return review

    def record_approval(
        self,
        task_id: str,
        approval_type: str,
        status: str = "pending",
    ) -> Any:
        """Record an approval request.

        Args:
            task_id: Parent task ID.
            approval_type: Type of approval (merge, push, deploy).
            status: Initial status.

        Returns:
            The created Approval.
        """
        from database.models import Approval
        from datetime import datetime

        approval = Approval(
            task_id=task_id,
            approval_type=approval_type,
            status=status,
            requested_at=datetime.utcnow(),
        )
        self.db.add(approval)
        self.db.commit()
        self.db.refresh(approval)

        self.create_task_event(
            task_id,
            "approval.required",
            {
                "approval_type": approval_type,
                "approval_id": approval.id,
            },
        )

        return approval
