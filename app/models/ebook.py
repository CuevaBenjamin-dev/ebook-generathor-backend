from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4

from sqlalchemy import Column, Text
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    # SQLModel 0.0.47+ validates timezone-aware DateTime parameters before
    # sending them to PostgreSQL. Keep UTC information instead of stripping it.
    return datetime.now(timezone.utc)


class EbookStatus(str, Enum):
    draft = "draft"
    generating = "generating"
    completed = "completed"
    failed = "failed"


class ModuleMode(str, Enum):
    ai_suggested = "ai_suggested"
    manual = "manual"


class EbookType(str, Enum):
    standard = "standard"
    teacher_training = "teacher_training"
    law = "law"
    public_management = "public_management"
    office = "office"
    health = "health"
    technology = "technology"
    civil_engineering = "civil_engineering"
    agronomy = "agronomy"


class Ebook(SQLModel, table=True):
    __tablename__ = "ebooks"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    user_topic: str = Field(index=True)
    title: Optional[str] = None
    status: EbookStatus = Field(default=EbookStatus.draft, index=True)
    module_mode: ModuleMode
    ebook_type: str = Field(default=EbookType.standard.value, index=True, max_length=32)
    total_content_pages: int
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    generation_error: Optional[str] = None
    research_json: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    pdf_path: Optional[str] = None
    epub_path: Optional[str] = None
