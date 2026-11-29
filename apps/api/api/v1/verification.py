from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import Task, Project, VerificationRun
from verification.engine import VerificationEngine, VerificationResult
from orchestration.state_machine import TaskStatus, is_terminal
from orchestration.events import emit_event
from orchestration.service import OrchestrationService

router = APIRouter()


class VerificationCommand(BaseModel):
    name: str
    command: str


class VerificationRunRequest(BaseModel):
    commands: Optional[List[VerificationCommand]] = None
    timeout: int = 120


class VerificationResultResponse(BaseModel):
    command: str
    status: str
    exit_code: Optional[int]
    duration: float
    stdout: str
    stderr: str
    stdout_path: Optional[str] = None
    stderr_path: Optional[str] = None


class VerificationSummaryResponse(BaseModel):
    total: int
    passed: int
    failed: int
    errors: int
    skipped: int
    all_passed: bool
    total_duration: float
    results: List[VerificationResultResponse]


@router.post("/{task_id}/run", response_model=VerificationSummaryResponse)
async def run_verification(
    task_id: str,
    request: VerificationRunRequest,
    db: Session = Depends(get_db),
):
    """Run verification commands for a task.

    This endpoint:
    1. Validates the task is in VERIFYING state
    2. Detects project type or uses provided commands
    3. Runs all verification commands
    4. Saves results to VerificationRun records
    5. Returns summary
    """
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if is_terminal(task.status):
        raise HTTPException(status_code=400, detail=f"Task is in terminal state: {task.status}")

    if task.status != TaskStatus.VERIFYING:
        raise HTTPException(
            status_code=400,
            detail=f"Task must be in VERIFYING state, got {task.status}",
        )

    project = db.query(Project).filter(Project.id == task.project_id).first()
    workspace_path = task.worktree_path or (project.repository_path if project else None)
    if not workspace_path:
        raise HTTPException(status_code=400, detail="No workspace path available")

    # Create verification engine for this workspace
    engine = VerificationEngine(workspace_path=workspace_path)

    # Determine commands
    if request.commands:
        commands = [{"name": c.name, "command": c.command} for c in request.commands]
    else:
        commands = engine.get_verification_commands()

    if not commands:
        raise HTTPException(
            status_code=400,
            detail="No verification commands available for this project",
        )

    # Run all commands
    results = await engine.run_all(commands=commands, timeout=request.timeout)
    summary = engine.get_summary(results)

    # Save each result to VerificationRun
    for result in results:
        vr = VerificationRun(
            task_id=task_id,
            command=result.command,
            status=result.status,
            exit_code=result.exit_code,
            duration=result.duration,
            stdout_path=result.stdout_path,
            stderr_path=result.stderr_path,
        )
        db.add(vr)
    db.commit()

    # Emit event
    emit_event(db, task_id, "verification.completed", {
        "passed": summary["passed"],
        "failed": summary["failed"],
        "errors": summary["errors"],
        "all_passed": summary["all_passed"],
    })

    return VerificationSummaryResponse(
        total=summary["total"],
        passed=summary["passed"],
        failed=summary["failed"],
        errors=summary["errors"],
        skipped=summary["skipped"],
        all_passed=summary["all_passed"],
        total_duration=summary["total_duration"],
        results=[
            VerificationResultResponse(
                command=r["command"],
                status=r["status"],
                exit_code=r["exit_code"],
                duration=r["duration"],
                stdout=r["stdout"],
                stderr=r["stderr"],
                stdout_path=r["stdout_path"],
                stderr_path=r["stderr_path"],
            )
            for r in summary["results"]
        ],
    )


@router.get("/{task_id}/runs", response_model=List[VerificationResultResponse])
async def list_verification_runs(
    task_id: str,
    db: Session = Depends(get_db),
):
    """List all verification runs for a task."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    runs = db.query(VerificationRun).filter(VerificationRun.task_id == task_id).all()
    return [
        VerificationResultResponse(
            command=r.command,
            status=r.status,
            exit_code=r.exit_code,
            duration=r.duration or 0.0,
            stdout="",
            stderr="",
            stdout_path=r.stdout_path,
            stderr_path=r.stderr_path,
        )
        for r in runs
    ]


@router.get("/{task_id}/detect")
async def detect_project_type(
    task_id: str,
    db: Session = Depends(get_db),
):
    """Detect the project type for a task's workspace."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    project = db.query(Project).filter(Project.id == task.project_id).first()
    workspace_path = task.worktree_path or (project.repository_path if project else None)
    if not workspace_path:
        raise HTTPException(status_code=400, detail="No workspace path available")

    engine = VerificationEngine(workspace_path=workspace_path)
    project_type = engine.detect_project_type()
    commands = engine.get_verification_commands()

    return {
        "project_type": project_type,
        "commands": commands,
        "workspace_path": workspace_path,
    }
