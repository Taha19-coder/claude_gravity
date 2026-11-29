"""Celery tasks for TwinForge task orchestration.

Implements the deterministic state machine workflow:
CREATED -> ANALYZING -> PLANNING -> PLAN_READY -> WORKSPACE_CREATING ->
IMPLEMENTING -> VERIFYING -> REVIEW_ROUTING -> [READY_FOR_APPROVAL | FIXING]
"""

from typing import Optional

from worker.celery_app import celery_app
from worker.db import get_db_session
from worker.orchestration_service import OrchestrationServiceWrapper


@celery_app.task(bind=True, name="worker.orchestrate.run_task")
def run_task(self, task_id: str) -> dict:
    """Run a task through the full orchestration state machine.

    Args:
        task_id: ID of the task to run.

    Returns:
        Dict with final status and summary.
    """
    db = get_db_session()
    try:
        service = OrchestrationServiceWrapper(db)
        result = service.run_task(task_id)
        return result
    finally:
        db.close()


@celery_app.task(bind=True, name="worker.orchestrate.cancel_task")
def cancel_task(self, task_id: str) -> dict:
    """Cancel a running task.

    Args:
        task_id: ID of the task to cancel.

    Returns:
        Dict with cancellation result.
    """
    db = get_db_session()
    try:
        service = OrchestrationServiceWrapper(db)
        result = service.cancel_task(task_id)
        return result
    finally:
        db.close()


@celery_app.task(name="worker.orchestrate.health_check")
def health_check() -> dict:
    """Health check task for the worker."""
    return {"status": "ok", "worker": "orchestrator"}
