"""Worker-side orchestration service wrapper.

Adapts the API OrchestrationService for use in Celery worker tasks.
"""

from typing import Optional, Dict, Any
from datetime import datetime

from apps.api.database.models import Task, AgentRun, VerificationRun, Review
from apps.api.orchestration.state_machine import (
    validate_transition,
    is_terminal,
    TaskStatus,
    REVIEW_ROUTING_OUTCOMES,
)
from apps.api.orchestration.events import emit_event
from apps.api.orchestration.risk import classify_risk, requires_muse_review, RiskLevel
from apps.api.orchestration.budget import (
    check_token_budget,
    check_cost_budget,
    check_retry_limit,
    BudgetCheck,
)


class OrchestrationServiceWrapper:
    """Wrapper that runs the task state machine in a worker context."""

    def __init__(self, db):
        self.db = db

    def run_task(self, task_id: str) -> dict:
        """Run a task through the state machine.

        This is a synchronous implementation that advances the task
        through as many states as possible without external agent calls.
        States requiring agent interaction (PLANNING, IMPLEMENTING, REVIEW_ROUTING)
        will stop and wait for external triggers.

        Args:
            task_id: ID of the task.

        Returns:
            Dict with final status and summary.
        """
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "error", "reason": f"Task {task_id} not found"}

        if is_terminal(task.status):
            return {"status": task.status, "reason": "Task already in terminal state"}

        # Advance through automatic states
        max_iterations = 10  # Prevent infinite loops
        for _ in range(max_iterations):
            if is_terminal(task.status):
                break

            # Check budgets before each iteration
            budget_reason = self._check_budgets(task)
            if budget_reason:
                self._transition(task, TaskStatus.BUDGET_EXCEEDED, {"reason": budget_reason})
                task = self.db.query(Task).filter(Task.id == task_id).first()
                break

            current = task.status

            if current == TaskStatus.CREATED:
                self._transition(task, TaskStatus.ANALYZING)
                task = self.db.query(Task).filter(Task.id == task_id).first()
                continue

            if current == TaskStatus.ANALYZING:
                self._classify_risk(task)
                self._transition(task, TaskStatus.PLANNING)
                task = self.db.query(Task).filter(Task.id == task_id).first()
                continue

            if current == TaskStatus.PLANNING:
                # Planning requires Claude agent — stop and wait for external trigger
                break

            if current == TaskStatus.PLAN_READY:
                self._transition(task, TaskStatus.WORKSPACE_CREATING)
                task = self.db.query(Task).filter(Task.id == task_id).first()
                continue

            if current == TaskStatus.WORKSPACE_CREATING:
                # Workspace creation requires external action — stop and wait
                break

            if current == TaskStatus.IMPLEMENTING:
                # Implementation requires Antigravity agent — stop and wait
                break

            if current == TaskStatus.VERIFYING:
                # Verification requires external action — stop and wait
                break

            if current == TaskStatus.REVIEW_ROUTING:
                # Review routing requires Muse or decision — stop and wait
                break

            if current == TaskStatus.FIXING:
                # Fixing requires Antigravity — stop and wait
                break

            if current == TaskStatus.READY_FOR_APPROVAL:
                # Waiting for human approval — stop and wait
                break

            # Unknown state — stop
            break

        task = self.db.query(Task).filter(Task.id == task_id).first()
        return {
            "status": task.status,
            "task_id": task.id,
            "risk_level": task.risk_level,
            "retry_count": task.retry_count,
            "max_retries": task.max_retries,
        }

    def cancel_task(self, task_id: str) -> dict:
        """Cancel a task.

        Args:
            task_id: ID of the task.

        Returns:
            Dict with cancellation result.
        """
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "error", "reason": f"Task {task_id} not found"}

        if is_terminal(task.status):
            return {"status": task.status, "reason": "Task already terminal"}

        self._transition(task, TaskStatus.CANCELLED, {"reason": "User cancelled"})
        return {"status": TaskStatus.CANCELLED, "task_id": task.id}

    def plan_ready(self, task_id: str, plan_json: dict, acceptance_criteria: str) -> dict:
        """Mark planning as complete and transition to PLAN_READY.

        Args:
            task_id: ID of the task.
            plan_json: The structured plan from Claude.
            acceptance_criteria: The acceptance criteria.

        Returns:
            Dict with result.
        """
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "error", "reason": f"Task {task_id} not found"}

        if task.status != TaskStatus.PLANNING:
            return {"status": "error", "reason": f"Task not in PLANNING state: {task.status}"}

        task.plan_json = plan_json
        task.acceptance_criteria = acceptance_criteria
        self.db.add(task)
        self.db.commit()

        self._transition(task, TaskStatus.PLAN_READY)
        return {"status": TaskStatus.PLAN_READY, "task_id": task.id}

    def verification_complete(
        self,
        task_id: str,
        passed: bool,
        exit_code: int,
        duration: float,
        stdout_path: Optional[str] = None,
        stderr_path: Optional[str] = None,
    ) -> dict:
        """Mark verification as complete and route accordingly.

        Args:
            task_id: ID of the task.
            passed: Whether verification passed.
            exit_code: Command exit code.
            duration: Execution duration.
            stdout_path: Path to stdout log.
            stderr_path: Path to stderr log.

        Returns:
            Dict with next status.
        """
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "error", "reason": f"Task {task_id} not found"}

        if task.status != TaskStatus.VERIFYING:
            return {"status": "error", "reason": f"Task not in VERIFYING state: {task.status}"}

        # Find the latest verification run and complete it
        from sqlalchemy import desc
        vr = (
            self.db.query(VerificationRun)
            .filter(VerificationRun.task_id == task_id)
            .order_by(desc(VerificationRun.created_at))
            .first()
        )
        if vr:
            from apps.api.orchestration.service import OrchestrationService
            service = OrchestrationService(self.db)
            service.complete_verification_run(
                vr,
                status="completed" if passed else "failed",
                exit_code=exit_code,
                duration=duration,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
            )

        if passed:
            # Route to review or ready for approval
            from apps.api.orchestration.service import OrchestrationService
            service = OrchestrationService(self.db)
            if service.should_route_to_muse(task, True):
                self._transition(task, TaskStatus.REVIEW_ROUTING)
                return {"status": TaskStatus.REVIEW_ROUTING, "task_id": task.id}
            else:
                self._transition(task, TaskStatus.READY_FOR_APPROVAL)
                return {"status": TaskStatus.READY_FOR_APPROVAL, "task_id": task.id}
        else:
            # Verification failed — go to fixing if retries remain
            budget_reason = self._check_budgets(task)
            if budget_reason:
                self._transition(task, TaskStatus.BUDGET_EXCEEDED, {"reason": budget_reason})
                return {"status": TaskStatus.BUDGET_EXCEEDED, "task_id": task.id}

            if task.retry_count < task.max_retries:
                self._transition(task, TaskStatus.FIXING)
                return {"status": TaskStatus.FIXING, "task_id": task.id}
            else:
                self._transition(task, TaskStatus.FAILED, {"reason": "Verification failed, max retries exceeded"})
                return {"status": TaskStatus.FAILED, "task_id": task.id}

    def review_complete(
        self,
        task_id: str,
        review_status: str,
        summary: Optional[str] = None,
        findings: Optional[list] = None,
        agent_run_id: Optional[str] = None,
    ) -> dict:
        """Mark Muse review as complete and route accordingly.

        Args:
            task_id: ID of the task.
            review_status: Review status (approved, needs_changes, blocked, review_error).
            summary: Review summary.
            findings: List of findings.
            agent_run_id: Associated AgentRun ID.

        Returns:
            Dict with next status.
        """
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "error", "reason": f"Task {task_id} not found"}

        if task.status != TaskStatus.REVIEW_ROUTING:
            return {"status": "error", "reason": f"Task not in REVIEW_ROUTING state: {task.status}"}

        from apps.api.orchestration.service import OrchestrationService
        service = OrchestrationService(self.db)
        service.record_review(task_id, agent_run_id, review_status, summary, findings)

        next_status = service.get_next_status_after_review(review_status)

        if next_status == TaskStatus.FIXING:
            budget_reason = self._check_budgets(task)
            if budget_reason:
                self._transition(task, TaskStatus.BUDGET_EXCEEDED, {"reason": budget_reason})
                return {"status": TaskStatus.BUDGET_EXCEEDED, "task_id": task.id}
            if task.retry_count >= task.max_retries:
                self._transition(task, TaskStatus.FAILED, {"reason": "Max retries exceeded after review"})
                return {"status": TaskStatus.FAILED, "task_id": task.id}

        self._transition(task, next_status)
        return {"status": next_status, "task_id": task.id}

    def increment_retry(self, task_id: str) -> dict:
        """Increment the retry count and reset to CREATED for re-execution.

        Args:
            task_id: ID of the task.

        Returns:
            Dict with result.
        """
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return {"status": "error", "reason": f"Task {task_id} not found"}

        task.retry_count += 1
        task.status = TaskStatus.CREATED
        task.updated_at = datetime.utcnow()
        self.db.add(task)
        self.db.commit()

        emit_event(
            self.db,
            task_id,
            "task.retrying",
            {"retry_count": task.retry_count, "max_retries": task.max_retries},
        )

        return {"status": TaskStatus.CREATED, "retry_count": task.retry_count, "task_id": task.id}

    # ---- Private helpers ----

    def _transition(self, task: Task, new_status: TaskStatus, payload: Optional[Dict[str, Any]] = None) -> None:
        """Validate and perform a state transition, emitting an event."""
        old_status = task.status
        validate_transition(old_status, new_status.value)
        task.status = new_status.value
        task.updated_at = datetime.utcnow()
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)

        emit_event(
            self.db,
            task.id,
            "task.transitioned",
            {"from": old_status, "to": new_status.value, "task_id": task.id, **(payload or {})},
        )

    def _classify_risk(self, task: Task) -> None:
        """Classify task risk and save."""
        risk = classify_risk(task.description, task.title)
        task.risk_level = risk.value
        self.db.add(task)
        self.db.commit()

        emit_event(
            self.db,
            task.id,
            "task.risk_classified",
            {"risk_level": risk.value},
        )

    def _check_budgets(self, task: Task) -> Optional[str]:
        """Check all budgets. Returns reason string if exceeded, None otherwise."""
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
