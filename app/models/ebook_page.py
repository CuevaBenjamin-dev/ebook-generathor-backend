from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlmodel import Field, SQLModel

from app.models.ebook import utc_now


class EbookPage(SQLModel, table=True):
    __tablename__ = "ebook_pages"

    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    ebook_id: str = Field(index=True, foreign_key="ebooks.id")
    module_id: str = Field(index=True, foreign_key="ebook_modules.id")
    page_number: int = Field(index=True)
    module_page_number: int
    title: str
    body_markdown: str
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

