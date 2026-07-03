from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

from sqlmodel import Field, SQLModel

from app.models.ebook import utc_now


class GenerationJobStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class GenerationJob(SQLModel, table=True):
    __tablename__ = "generation_jobs"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    ebook_id: str = Field(index=True, foreign_key="ebooks.id")
    status: GenerationJobStatus = Field(default=GenerationJobStatus.pending, index=True)
    progress: int = 0
    current_step: str = "Pendiente"
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

