from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlmodel import Field, SQLModel

from app.models.ebook import utc_now


class EbookModule(SQLModel, table=True):
    __tablename__ = "ebook_modules"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    ebook_id: str = Field(index=True, foreign_key="ebooks.id")
    position: int
    title: str
    objective: Optional[str] = None
    is_active: bool = True
    target_pages: int
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

