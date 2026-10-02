from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlmodel import Session

from app.models.ebook import Ebook
from app.utils.filesystem import export_dir_for_ebook


class ResearchSource(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    url: str = Field(min_length=8, max_length=500)
    note: str = Field(default="", max_length=500)

    @field_validator("title", "url", "note")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()


class ResearchContext(BaseModel):
    topic: str
    summary: str = ""
    key_points: list[str] = Field(default_factory=list)
    sources: list[ResearchSource] = Field(default_factory=list)
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_prompt_context(self) -> str:
        source_lines = [
            f"[F{index}] {source.title}: {source.url} - {source.note}"
            for index, source in enumerate(self.sources, start=1)
        ]
        key_point_lines = [f"- {point}" for point in self.key_points]
        return "\n".join(
            [
                f"Resumen investigado: {self.summary}",
                "Puntos clave actuales:",
                *key_point_lines,
                "Fuentes verificables:",
                *source_lines,
            ]
        ).strip()


def research_file_path(ebook_id: str) -> Path:
    return export_dir_for_ebook(ebook_id) / "research.json"


def save_research_context(
    ebook_id: str,
    research: ResearchContext,
    session: Session | None = None,
) -> None:
    payload = research.model_dump_json(indent=2)
    if session is not None:
        ebook = session.get(Ebook, ebook_id)
        if ebook is not None:
            ebook.research_json = payload
            session.add(ebook)

    try:
        research_file_path(ebook_id).write_text(payload, encoding="utf-8")
    except OSError:
        # The database is the durable source in cloud deployments.  The local
        # JSON file is only a cache and may live on an ephemeral filesystem.
        if session is None:
            raise


def load_research_context(
    ebook_id: str,
    session: Session | None = None,
) -> ResearchContext | None:
    if session is not None:
        ebook = session.get(Ebook, ebook_id)
        if ebook is not None and ebook.research_json:
            try:
                return ResearchContext.model_validate_json(ebook.research_json)
            except (ValidationError, json.JSONDecodeError):
                pass

    path = research_file_path(ebook_id)
    if not path.exists():
        return None
    try:
        return ResearchContext.model_validate_json(path.read_text(encoding="utf-8"))
    except (ValidationError, json.JSONDecodeError, OSError):
        return None


def research_context_from_raw(topic: str, raw_payload: dict[str, Any] | str) -> ResearchContext:
    if isinstance(raw_payload, dict):
        try:
            return ResearchContext.model_validate({"topic": topic, **raw_payload})
        except ValidationError:
            pass
    return ResearchContext(
        topic=topic,
        summary=str(raw_payload).strip()[:1500],
        key_points=[],
        sources=[],
    )

