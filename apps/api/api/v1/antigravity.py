"""Antigravity execution API endpoints."""

from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import Task, Project, AgentRun
from agents.antigravity_adapter import antigravity_adapter
from orchestration.state_machine import TaskStatus, is_terminal
from orchestration.events import emit_event
from orchestration.service import OrchestrationService

router = APIRouter()


class AntigravityExecuteRequest(BaseModel):
    worktree_path: str
    plan: dict
    acceptance_criteria: str


class AntigravityExecuteResponse(BaseModel):
    success: bool
    changed_files: Optional[list] = None
    output: Optional[dict] = None
    error: Optional[str] = None
    token_usage: int = 0
    duration: float = 0.0


@router.post("/{task_id}/implement", response_model=AntigravityExecuteResponse)
async def implement_task(
    task_id: str,
    request: AntigravityExecuteRequest,
    db: Session = Depends(get_db),
):
    """Execute implementation using Antigravity in an isolated worktree."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if is_terminal(task.status):
        raise HTTPException(status_code=400, detail=f"Task is in terminal state: {task.status}")

    if task.status != TaskStatus.IMPLEMENTING:
        raise HTTPException(
            status_code=400,
            detail=f"Task must be in IMPLEMENTING state, got {task.status}",
        )

    # Record agent run
    agent_run = AgentRun(
        task_id=task_id,
        agent_name="antigravity",
        role="developer",
        status="started",
        started_at=datetime.utcnow(),
    )
    db.add(agent_run)
    db.commit()
    db.refresh(agent_run)

    # Call Antigravity adapter
    context = {
        "worktree_path": request.worktree_path,
        "plan": request.plan,
        "acceptance_criteria": request.acceptance_criteria,
    }

    result = await antigravity_adapter.execute(task.description, context)

    if not result.success:
        agent_run.status = "failed"
        agent_run.completed_at = datetime.utcnow()
        agent_run.error_message = result.error
        db.add(agent_run)
        db.commit()

        emit_event(db, task_id, "antigravity.failed", {"error": result.error})
        return AntigravityExecuteResponse(
            success=False,
            error=result.error,
            token_usage=result.token_usage,
            duration=result.duration,
        )

    # Complete the agent run
    agent_run.status = "completed"
    agent_run.completed_at = datetime.utcnow()
    agent_run.token_usage = result.token_usage
    db.add(agent_run)
    db.commit()

    # Emit completion event
    emit_event(db, task_id, "antigravity.completed", {
        "changed_files": result.output.get("changed_files", []) if result.output else [],
        "agent_run_id": agent_run.id,
    })

    return AntigravityExecuteResponse(
        success=True,
        changed_files=result.output.get("changed_files", []) if result.output else [],
        output=result.output,
        token_usage=result.token_usage,
        duration=result.duration,
    )


@router.get("/status")
async def get_antigravity_status():
    """Get Antigravity agent status."""
    return {
        "agent": antigravity_adapter.name,
        "role": antigravity_adapter.role,
        "available": antigravity_adapter.is_available,
        "cli_path": antigravity_adapter.cli_path,
    }
