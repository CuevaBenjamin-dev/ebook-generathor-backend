from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from app.models.generation_job import GenerationJobStatus


class GenerationStartResponse(BaseModel):
    job_id: str
    ebook_id: str
    status: GenerationJobStatus


class GenerationJobResponse(BaseModel):
    job_id: str
    ebook_id: str
    status: GenerationJobStatus
    progress: int
    current_step: str
    error_message: Optional[str] = None

