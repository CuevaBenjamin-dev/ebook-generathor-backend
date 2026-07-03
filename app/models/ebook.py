from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4

from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class EbookStatus(str, Enum):
    draft = "draft"
    generating = "generating"
    completed = "completed"
    failed = "failed"


class ModuleMode(str, Enum):
    ai_suggested = "ai_suggested"
    manual = "manual"


class Ebook(SQLModel, table=True):
    __tablename__ = "ebooks"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    user_topic: str = Field(index=True)
    title: Optional[str] = None
    status: EbookStatus = Field(default=EbookStatus.draft, index=True)
    module_mode: ModuleMode
    total_content_pages: int
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    generation_error: Optional[str] = None
    pdf_path: Optional[str] = None
    epub_path: Optional[str] = None

