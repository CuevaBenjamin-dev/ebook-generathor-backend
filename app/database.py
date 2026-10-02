from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import inspect, text
from sqlmodel import Session, SQLModel, create_engine

from app.config import settings


def _sqlite_file_from_url(database_url: str) -> Path | None:
    if not database_url.startswith("sqlite:///"):
        return None
    raw_path = database_url.replace("sqlite:///", "", 1)
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return settings.backend_path(raw_path)


def ensure_storage_dirs() -> None:
    settings.backend_path(settings.exports_dir).mkdir(parents=True, exist_ok=True)
    settings.backend_path(settings.tmp_dir).mkdir(parents=True, exist_ok=True)
    sqlite_file = _sqlite_file_from_url(settings.database_url)
    if sqlite_file is not None:
        sqlite_file.parent.mkdir(parents=True, exist_ok=True)


ensure_storage_dirs()

connect_args = {}
engine_options = {"pool_pre_ping": True}

if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
else:
    # Serverless Postgres providers may close idle connections while Render is
    # sleeping. Recycling connections avoids serving a stale pooled connection.
    engine_options["pool_recycle"] = 300

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    **engine_options,
)

def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)
    _ensure_ebook_type_column()


def _ensure_ebook_type_column(target_engine=engine) -> None:
    """Add backward-compatible Ebook columns without a migration tool."""
    inspector = inspect(target_engine)
    if "ebooks" not in inspector.get_table_names():
        return
    column_names = {column["name"] for column in inspector.get_columns("ebooks")}
    with target_engine.begin() as connection:
        if "ebook_type" not in column_names:
            connection.execute(
                text("ALTER TABLE ebooks ADD COLUMN ebook_type VARCHAR(32) NOT NULL DEFAULT 'standard'")
            )
        if "research_json" not in column_names:
            connection.execute(text("ALTER TABLE ebooks ADD COLUMN research_json TEXT"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_ebooks_ebook_type ON ebooks (ebook_type)"))


def get_session() -> Generator[Session, None, None]:
    with Session(engine, expire_on_commit=False) as session:
        yield session
