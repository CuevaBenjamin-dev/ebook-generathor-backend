from __future__ import annotations

from pathlib import Path

from app.config import settings


def export_dir_for_ebook(ebook_id: str) -> Path:
    path = settings.backend_path(settings.exports_dir) / ebook_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def relative_to_backend(path: Path) -> str:
    try:
        return str(path.relative_to(settings.backend_path(".")))
    except ValueError:
        return str(path)

