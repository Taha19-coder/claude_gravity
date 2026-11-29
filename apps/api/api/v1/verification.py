from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database.session import get_db
from database.models import VerificationRun, Task

router = APIRouter()


@router.get("/{task_id}/verification")
async def list_verification(task_id: str, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return db.query(VerificationRun).filter(VerificationRun.task_id == task_id).all()
