"""Claude planning API endpoints."""

from typing import Optional
from uuid import uuid4
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import Task, Project, AgentRun
from agents.claude_adapter import claude_adapter, ClaudePlanOutput
from orchestration.state_machine import TaskStatus, validate_transition, is_terminal
from orchestration.events import emit_event
from orchestration.service import OrchestrationService

router = APIRouter()


class ClaudePlanRequest(BaseModel):
    project_path: str
    project_instructions: Optional[str] = None


class ClaudePlanResponse(BaseModel):
    success: bool
    plan: Optional[dict] = None
    error: Optional[str] = None
    token_usage: int = 0
    duration: float = 0.0


@router.post("/{task_id}/claude-plan", response_model=ClaudePlanResponse)
async def claude_plan(
    task_id: str,
    request: ClaudePlanRequest,
    db: Session = Depends(get_db),
):
    """Request a structured plan from Claude for a task.

    This endpoint:
    1. Validates the task is in PLANNING state
    2. Calls the Claude Agent SDK to produce a plan
    3. Saves the plan to the task
    4. Transitions the task to PLAN_READY
    5. Records an AgentRun for Claude
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if is_terminal(task.status):
        raise HTTPException(status_code=400, detail=f"Task is in terminal state: {task.status}")

    # Transition to PLANNING if not already (from ANALYZING)
    if task.status != TaskStatus.PLANNING:
        try:
            validate_transition(task.status, TaskStatus.PLANNING)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        service = OrchestrationService(db)
        service.transition_task(task, TaskStatus.PLANNING)

    # Record agent run
    from datetime import datetime as _dt
    agent_run = AgentRun(
        task_id=task_id,
        agent_name="claude",
        role="planner",
        status="started",
        started_at=_dt.utcnow(),
    )
    db.add(agent_run)
    db.commit()
    db.refresh(agent_run)

    # Call Claude adapter
    context = {
        "project_path": request.project_path,
        "project_instructions": request.project_instructions or "",
        "risk_level": task.risk_level,
    }

    result = await claude_adapter.execute(task.description, context)

    if not result.success:
        # Mark agent run as failed
        agent_run.status = "failed"
        agent_run.completed_at = _dt.utcnow()
        agent_run.error_message = result.error
        db.add(agent_run)
        db.commit()

        emit_event(db, task_id, "claude.planning_failed", {"error": result.error})
        return ClaudePlanResponse(
            success=False,
            error=result.error,
            token_usage=result.token_usage,
            duration=result.duration,
        )

    # Parse and save the plan
    plan_data = result.output
    task.plan_json = plan_data
    task.acceptance_criteria = "\n".join(
        ac.get("description", "") for ac in plan_data.get("acceptance_criteria", [])
    )
    task.updated_at = _dt.utcnow()
    db.add(task)
    db.commit()
    db.refresh(task)

    # Complete the agent run
    agent_run.status = "completed"
    agent_run.completed_at = _dt.utcnow()
    agent_run.token_usage = result.token_usage
    db.add(agent_run)
    db.commit()

    # Transition to PLAN_READY
    service = OrchestrationService(db)
    service.transition_task(task, TaskStatus.PLAN_READY, {"plan": plan_data})

    emit_event(db, task_id, "task.plan_ready", {"plan": plan_data})

    return ClaudePlanResponse(
        success=True,
        plan=plan_data,
        token_usage=result.token_usage,
        duration=result.duration,
    )
