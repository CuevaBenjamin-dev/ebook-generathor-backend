from __future__ import annotations

from pathlib import Path
from typing import Generator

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

if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine, expire_on_commit=False) as session:
        yield session
