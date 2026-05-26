from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def is_sqlite() -> bool:
    return settings.database_url.strip().lower().startswith("sqlite")


def create_db_engine():
    if is_sqlite():
        return create_engine(
            settings.database_url,
            connect_args={"check_same_thread": False},
        )
    return create_engine(settings.database_url, pool_pre_ping=True)


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Columns added after initial SQLite files were created (create_all does not ALTER).
_SQLITE_COLUMN_PATCHES: dict[str, list[tuple[str, str]]] = {
    "submissions": [("photo_hash", "VARCHAR(16)")],
}


def init_db() -> None:
    """Create tables and apply lightweight SQLite migrations."""
    Base.metadata.create_all(bind=engine)
    if not is_sqlite():
        return
    insp = inspect(engine)
    with engine.begin() as conn:
        for table, columns in _SQLITE_COLUMN_PATCHES.items():
            if table not in insp.get_table_names():
                continue
            existing = {c["name"] for c in insp.get_columns(table)}
            for name, col_type in columns:
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {col_type}"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
