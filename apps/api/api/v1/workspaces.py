"""Worktree management API endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import Task, Project
from workspaces.manager import worktree_manager
from orchestration.state_machine import TaskStatus, validate_transition, is_terminal
from orchestration.events import emit_event
from orchestration.service import OrchestrationService

router = APIRouter()


class WorktreeCreateRequest(BaseModel):
    repository_path: str
    base_branch: str = "main"


class WorktreeCreateResponse(BaseModel):
    success: bool
    worktree_path: Optional[str] = None
    branch_name: Optional[str] = None
    base_commit: Optional[str] = None
    error: Optional[str] = None


class WorktreeRemoveRequest(BaseModel):
    force: bool = False
    preserve_for_debug: bool = False


class DiffResponse(BaseModel):
    success: bool
    diff: Optional[str] = None
    changed_files: Optional[list] = None
    branch_name: Optional[str] = None
    worktree_path: Optional[str] = None
    error: Optional[str] = None


@router.post("/{task_id}/worktree", response_model=WorktreeCreateResponse)
async def create_worktree(
    task_id: str,
    request: WorktreeCreateRequest,
    db: Session = Depends(get_db),
):
    """Create an isolated Git worktree for a task."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if is_terminal(task.status):
        raise HTTPException(status_code=400, detail=f"Task is in terminal state: {task.status}")

    # Transition to WORKSPACE_CREATING
    try:
        validate_transition(task.status, TaskStatus.WORKSPACE_CREATING)
    except ValueError as e:
        if task.status != TaskStatus.WORKSPACE_CREATING:
            raise HTTPException(status_code=400, detail=str(e))

    if task.status != TaskStatus.WORKSPACE_CREATING:
        service = OrchestrationService(db)
        service.transition_task(task, TaskStatus.WORKSPACE_CREATING)

    # Get project for repository path
    project = db.query(Project).filter(Project.id == task.project_id).first()
    repo_path = request.repository_path or (project.repository_path if project else None)
    if not repo_path:
        raise HTTPException(status_code=400, detail="No repository path provided")

    result = worktree_manager.create_worktree(repo_path, task_id, request.base_branch)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])

    # Update task with worktree info
    task.branch_name = result["branch_name"]
    task.worktree_path = result["worktree_path"]
    task.base_commit = result["base_commit"]
    task.updated_at = __import__("datetime").datetime.utcnow()
    db.add(task)
    db.commit()
    db.refresh(task)

    # Transition to IMPLEMENTING
    service = OrchestrationService(db)
    service.transition_task(task, TaskStatus.IMPLEMENTING)

    emit_event(db, task_id, "task.worktree_created", {
        "worktree_path": result["worktree_path"],
        "branch_name": result["branch_name"],
        "base_commit": result["base_commit"],
    })

    return WorktreeCreateResponse(
        success=True,
        worktree_path=result["worktree_path"],
        branch_name=result["branch_name"],
        base_commit=result["base_commit"],
    )


@router.delete("/{task_id}/worktree")
async def remove_worktree(
    task_id: str,
    force: bool = False,
    preserve_for_debug: bool = False,
    db: Session = Depends(get_db),
):
    """Remove a task's Git worktree."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    project = db.query(Project).filter(Project.id == task.project_id).first()
    repo_path = project.repository_path if project else None
    if not repo_path:
        raise HTTPException(status_code=400, detail="No repository path configured")

    result = worktree_manager.remove_worktree(
        repo_path,
        task_id,
        force=force,
        preserve_for_debug=preserve_for_debug,
    )

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])

    # Clear worktree info from task
    task.worktree_path = None
    task.updated_at = __import__("datetime").datetime.utcnow()
    db.add(task)
    db.commit()

    emit_event(db, task_id, "task.worktree_removed", {"preserve_for_debug": preserve_for_debug})

    return {"success": True}


@router.get("/{task_id}/diff", response_model=DiffResponse)
async def get_task_diff(
    task_id: str,
    db: Session = Depends(get_db),
):
    """Get the diff of changes in a task worktree."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if not task.worktree_path:
        raise HTTPException(status_code=400, detail="No worktree for this task")

    project = db.query(Project).filter(Project.id == task.project_id).first()
    repo_path = project.repository_path if project else None
    if not repo_path:
        raise HTTPException(status_code=400, detail="No repository path configured")

    result = worktree_manager.get_diff(repo_path, task_id, task.base_commit)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])

    return DiffResponse(
        success=True,
        diff=result["diff"],
        changed_files=result["changed_files"],
        branch_name=result["branch_name"],
        worktree_path=result["worktree_path"],
    )


@router.get("/{task_id}/worktrees")
async def list_worktrees(
    db: Session = Depends(get_db),
):
    """List all Git worktrees (for debugging)."""
    # Return worktrees from the first project (or all projects)
    projects = db.query(Project).all()
    all_worktrees = []
    for project in projects:
        wts = worktree_manager.list_worktrees(project.repository_path)
        for wt in wts:
            wt["project_id"] = project.id
            wt["project_name"] = project.name
            all_worktrees.append(wt)
    return {"worktrees": all_worktrees}
