"""Muse Code review API endpoints."""

from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import Task, Project, AgentRun, Review
from agents.muse_adapter import muse_adapter, MuseReviewOutput
from orchestration.state_machine import TaskStatus, is_terminal, REVIEW_ROUTING_OUTCOMES
from orchestration.events import emit_event
from orchestration.service import OrchestrationService

router = APIRouter()


class MuseReviewRequest(BaseModel):
    diff: str
    acceptance_criteria: str
    changed_files: Optional[List[str]] = None
    plan: Optional[dict] = None


class MuseReviewResponse(BaseModel):
    success: bool
    status: Optional[str] = None
    summary: Optional[str] = None
    findings: Optional[List[dict]] = None
    error: Optional[str] = None
    token_usage: int = 0
    duration: float = 0.0


@router.post("/{task_id}/review", response_model=MuseReviewResponse)
async def muse_review(
    task_id: str,
    request: MuseReviewRequest,
    db: Session = Depends(get_db),
):
    """Request a Muse Code review of Antigravity's implementation.

    This endpoint:
    1. Validates the task is in REVIEW_ROUTING state
    2. Calls the Muse Code SDK to review the diff
    3. Saves the review to the database
    4. Transitions the task based on the review outcome
    5. Returns the structured review
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if is_terminal(task.status):
        raise HTTPException(status_code=400, detail=f"Task is in terminal state: {task.status}")

    if task.status != TaskStatus.REVIEW_ROUTING:
        raise HTTPException(
            status_code=400,
            detail=f"Task must be in REVIEW_ROUTING state, got {task.status}",
        )

    # Record agent run
    agent_run = AgentRun(
        task_id=task_id,
        agent_name="muse",
        role="reviewer",
        status="started",
        started_at=datetime.utcnow(),
    )
    db.add(agent_run)
    db.commit()
    db.refresh(agent_run)

    # Call Muse adapter
    context = {
        "diff": request.diff,
        "acceptance_criteria": request.acceptance_criteria,
        "changed_files": request.changed_files or [],
        "plan": request.plan or {},
    }

    result = await muse_adapter.execute(task.description, context)

    if not result.success:
        agent_run.status = "failed"
        agent_run.completed_at = datetime.utcnow()
        agent_run.error_message = result.error
        db.add(agent_run)
        db.commit()

        emit_event(db, task_id, "muse.review_failed", {"error": result.error})
        return MuseReviewResponse(
            success=False,
            error=result.error,
            token_usage=result.token_usage,
            duration=result.duration,
        )

    # Parse the review output
    review_data = result.output
    review_status = review_data.get("status", "review_error")
    summary = review_data.get("summary", "")
    findings = review_data.get("findings", [])

    # Complete the agent run
    agent_run.status = "completed"
    agent_run.completed_at = datetime.utcnow()
    db.add(agent_run)
    db.commit()

    # Save the review
    review = Review(
        task_id=task_id,
        agent_run_id=agent_run.id,
        status=review_status,
        summary=summary,
        findings_json=findings,
    )
    db.add(review)
    db.commit()
    db.refresh(review)

    # Emit event
    emit_event(db, task_id, "muse.review_completed", {
        "status": review_status,
        "summary": summary,
        "findings_count": len(findings),
        "review_id": review.id,
    })

    # Transition task based on review outcome
    service = OrchestrationService(db)
    next_status = service.get_next_status_after_review(review_status)

    if next_status == TaskStatus.FIXING:
        # Check retry budget before transitioning to FIXING
        reason = service.check_budgets(task)
        if reason:
            service.transition_task(task, TaskStatus.BUDGET_EXCEEDED, {"reason": reason})
            return MuseReviewResponse(
                success=True,
                status=review_status,
                summary=summary,
                findings=findings,
                token_usage=result.token_usage,
                duration=result.duration,
            )
        if task.retry_count >= task.max_retries:
            service.transition_task(task, TaskStatus.FAILED, {"reason": "Max retries exceeded after review"})
            return MuseReviewResponse(
                success=True,
                status=review_status,
                summary=summary,
                findings=findings,
                token_usage=result.token_usage,
                duration=result.duration,
            )

    service.transition_task(task, next_status)

    return MuseReviewResponse(
        success=True,
        status=review_status,
        summary=summary,
        findings=findings,
        token_usage=result.token_usage,
        duration=result.duration,
    )


@router.get("/status")
async def get_muse_status():
    """Get Muse Code agent status."""
    return {
        "agent": muse_adapter.name,
        "role": muse_adapter.role,
        "available": muse_adapter.is_available,
        "sdk_path": muse_adapter.sdk_path,
    }
