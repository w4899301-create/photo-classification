"""Cross-database query helpers (PostgreSQL + SQLite)."""

from sqlalchemy import ColumnElement, func

from app.database import is_sqlite


def ilike(column: ColumnElement, value: str) -> ColumnElement:
    """Case-insensitive substring match. SQLite has no ILIKE — use lower().like()."""
    pattern = f"%{value}%"
    if is_sqlite():
        return func.lower(column).like(pattern.lower())
    return column.ilike(pattern)
