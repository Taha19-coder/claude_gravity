"""Database session helper for the worker."""

from sqlalchemy.orm import Session
from apps.api.database.session import SessionLocal


def get_db_session() -> Session:
    """Get a new database session."""
    return SessionLocal()
