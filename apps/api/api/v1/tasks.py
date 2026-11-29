from typing import List, Optional, Any
from uuid import uuid4
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import Task, Project, TaskEvent, VerificationRun
from orchestration.state_machine import validate_transition, is_terminal, TaskStatus
from orchestration.events import emit_event
from orchestration.risk import classify_risk
from orchestration.budget import check_token_budget, check_cost_budget, check_retry_limit
from orchestration.service import OrchestrationService

router = APIRouter()


class TaskCreate(BaseModel):
    project_id: str
    title: str
    description: str
    risk_level: str = "medium"
    token_budget: int = 100000
    cost_budget: float = 10.00
    max_retries: int = 2


class TaskResponse(BaseModel):
    id: str
    project_id: str
    title: str
    description: str
    status: str
    risk_level: str
    plan_json: Optional[dict] = None
    acceptance_criteria: Optional[str] = None
    base_commit: Optional[str] = None
    branch_name: Optional[str] = None
    worktree_path: Optional[str] = None
    retry_count: int
    max_retries: int
    token_budget: int
    cost_budget: float
    actual_token_usage: int
    estimated_cost: float
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PlanReady(BaseModel):
    plan_json: dict
    acceptance_criteria: str


class VerificationComplete(BaseModel):
    passed: bool
    exit_code: int
    duration: float
    stdout_path: Optional[str] = None
    stderr_path: Optional[str] = None


class ReviewComplete(BaseModel):
    review_status: str
    summary: Optional[str] = None
    findings: Optional[list] = None


@router.post("", response_model=TaskResponse)
async def create_task(
    task_in: TaskCreate,
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == task_in.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    task = Task(
        id=str(uuid4()),
        project_id=task_in.project_id,
        title=task_in.title,
        description=task_in.description,
        status="CREATED",
        risk_level=task_in.risk_level,
        token_budget=task_in.token_budget,
        cost_budget=task_in.cost_budget,
        max_retries=task_in.max_retries,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    emit_event(db, task.id, "task.created", {"title": task_in.title, "project_id": task_in.project_id})

    return task


@router.get("", response_model=List[TaskResponse])
async def list_tasks(db: Session = Depends(get_db)):
    return db.query(Task).all()


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/{task_id}/start")
async def start_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    try:
        service.transition_task(task, TaskStatus.ANALYZING)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    emit_event(db, task_id, "task.started", {})
    return db.query(Task).filter(Task.id == task_id).first()


@router.post("/{task_id}/cancel")
async def cancel_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    try:
        service.transition_task(task, TaskStatus.CANCELLED)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    emit_event(db, task_id, "task.cancelled", {})
    return db.query(Task).filter(Task.id == task_id).first()


@router.post("/{task_id}/retry", response_model=TaskResponse)
async def retry_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    reason = service.check_budgets(task)
    if reason:
        raise HTTPException(status_code=400, detail=reason)

    task.retry_count += 1
    task.status = "CREATED"
    task.updated_at = datetime.utcnow()
    db.add(task)
    db.commit()
    db.refresh(task)

    emit_event(db, task_id, "task.retrying", {"retry_count": task.retry_count, "max_retries": task.max_retries})
    return task


@router.post("/{task_id}/plan")
async def plan(task_id: str, db: Session = Depends(get_db)):
    """Mark task as in planning — Claude is producing the plan."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    try:
        service.transition_task(task, TaskStatus.PLANNING)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    emit_event(db, task_id, "task.planning", {})
    return db.query(Task).filter(Task.id == task_id).first()


@router.post("/{task_id}/plan-ready", response_model=TaskResponse)
async def plan_ready(task_id: str, plan_in: PlanReady, db: Session = Depends(get_db)):
    """Mark planning complete — called after Claude produces a plan."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    try:
        service.transition_task(task, TaskStatus.PLAN_READY)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    task.plan_json = plan_in.plan_json
    task.acceptance_criteria = plan_in.acceptance_criteria
    task.updated_at = datetime.utcnow()
    db.add(task)
    db.commit()
    db.refresh(task)

    emit_event(db, task_id, "task.plan_ready", {"plan": plan_in.plan_json})
    return task


@router.post("/{task_id}/workspace-ready")
async def workspace_ready(task_id: str, db: Session = Depends(get_db)):
    """Mark workspace creation complete — transition to IMPLEMENTING."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    try:
        service.transition_task(task, TaskStatus.WORKSPACE_CREATING)
        service.transition_task(task, TaskStatus.IMPLEMENTING)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    emit_event(db, task_id, "task.workspace_ready", {})
    return db.query(Task).filter(Task.id == task_id).first()


@router.post("/{task_id}/implementation-complete")
async def implementation_complete(task_id: str, db: Session = Depends(get_db)):
    """Mark implementation complete — transition to VERIFYING."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    try:
        service.transition_task(task, TaskStatus.VERIFYING)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    emit_event(db, task_id, "task.implementation_complete", {})
    return db.query(Task).filter(Task.id == task_id).first()


@router.post("/{task_id}/verification-complete")
async def verification_complete(task_id: str, verification_in: VerificationComplete, db: Session = Depends(get_db)):
    """Mark verification complete — called after verification engine runs."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)

    vr = VerificationRun(
        task_id=task_id,
        command="verification",
        status="completed" if verification_in.passed else "failed",
        exit_code=verification_in.exit_code,
        duration=verification_in.duration,
        stdout_path=verification_in.stdout_path,
        stderr_path=verification_in.stderr_path,
    )
    db.add(vr)
    db.commit()
    db.refresh(vr)

    service.complete_verification_run(
        vr,
        status="completed" if verification_in.passed else "failed",
        exit_code=verification_in.exit_code,
        duration=verification_in.duration,
        stdout_path=verification_in.stdout_path,
        stderr_path=verification_in.stderr_path,
    )

    if verification_in.passed:
        # Always route through REVIEW_ROUTING first
        service.transition_task(task, TaskStatus.REVIEW_ROUTING)

        # If Muse review is not required, auto-approve and go to READY_FOR_APPROVAL
        if not service.should_route_to_muse(task, True):
            service.transition_task(task, TaskStatus.READY_FOR_APPROVAL, {"reason": "review_not_required"})
            return {"status": TaskStatus.READY_FOR_APPROVAL, "task_id": task.id}

        return {"status": TaskStatus.REVIEW_ROUTING, "task_id": task.id}
    else:
        # No retries left — go to FAILED
        if task.retry_count >= task.max_retries:
            service.transition_task(task, TaskStatus.FAILED, {"reason": "Verification failed, max retries exceeded"})
            return {"status": TaskStatus.FAILED, "task_id": task.id}

        # Retries remain — check token/cost budgets before going to FIXING
        reason = service.check_budgets(task)
        if reason:
            service.transition_task(task, TaskStatus.BUDGET_EXCEEDED, {"reason": reason})
            return {"status": TaskStatus.BUDGET_EXCEEDED, "task_id": task.id}

        service.transition_task(task, TaskStatus.FIXING)
        return {"status": TaskStatus.FIXING, "task_id": task.id}


@router.post("/{task_id}/review-complete")
async def review_complete(task_id: str, review_in: ReviewComplete, db: Session = Depends(get_db)):
    """Mark Muse review complete — called after Muse reviews the diff."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)

    service.record_review(
        task_id,
        agent_run_id=None,
        status=review_in.review_status,
        summary=review_in.summary,
        findings=review_in.findings,
    )

    next_status = service.get_next_status_after_review(review_in.review_status)

    if next_status == TaskStatus.FIXING:
        reason = service.check_budgets(task)
        if reason:
            service.transition_task(task, TaskStatus.BUDGET_EXCEEDED, {"reason": reason})
            return {"status": TaskStatus.BUDGET_EXCEEDED, "task_id": task.id}
        if task.retry_count >= task.max_retries:
            service.transition_task(task, TaskStatus.FAILED, {"reason": "Max retries exceeded after review"})
            return {"status": TaskStatus.FAILED, "task_id": task.id}

    service.transition_task(task, next_status)
    return {"status": next_status, "task_id": task.id}


@router.get("/{task_id}/events")
async def list_events(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return db.query(TaskEvent).filter(TaskEvent.task_id == task_id).order_by(TaskEvent.created_at).all()


@router.get("/{task_id}/diff")
async def get_diff(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {
        "task_id": task_id,
        "branch_name": task.branch_name,
        "worktree_path": task.worktree_path,
        "diff": None,
    }


@router.get("/{task_id}/logs")
async def get_logs(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    events = db.query(TaskEvent).filter(TaskEvent.task_id == task_id).order_by(TaskEvent.created_at).all()
    return [{"event_type": e.event_type, "payload": e.payload_json, "created_at": e.created_at} for e in events]


@router.post("/{task_id}/approve")
async def approve_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    try:
        service.transition_task(task, TaskStatus.APPROVED)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    emit_event(db, task_id, "task.approved", {})
    return {"status": TaskStatus.APPROVED, "task_id": task.id}


@router.post("/{task_id}/reject")
async def reject_task(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    service = OrchestrationService(db)
    try:
        service.transition_task(task, TaskStatus.REJECTED)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    emit_event(db, task_id, "task.rejected", {})
    return {"status": TaskStatus.REJECTED, "task_id": task.id}
