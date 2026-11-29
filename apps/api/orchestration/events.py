"""Task event persistence and emission."""

from typing import Optional, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session

from database.models import TaskEvent


def emit_event(
    db: Session,
    task_id: str,
    event_type: str,
    payload: Optional[Dict[str, Any]] = None,
) -> TaskEvent:
    """Persist a task event.

    Args:
        db: Database session.
        task_id: ID of the task.
        event_type: Type of event (e.g. 'task.started', 'agent.completed').
        payload: Optional JSON-serializable event data.

    Returns:
        The created TaskEvent.
    """
    event = TaskEvent(
        task_id=task_id,
        event_type=event_type,
        payload_json=payload or {},
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event
