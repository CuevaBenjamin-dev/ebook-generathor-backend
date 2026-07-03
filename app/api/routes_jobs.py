from fastapi import APIRouter, HTTPException
from sqlmodel import Session

from app.database import engine
from app.models.generation_job import GenerationJob
from app.schemas.generation import GenerationJobResponse


router = APIRouter()


@router.get("/jobs/{job_id}", response_model=GenerationJobResponse)
def get_job(job_id: str) -> GenerationJobResponse:
    with Session(engine) as session:
        job = session.get(GenerationJob, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job no encontrado.")
        return GenerationJobResponse(
            job_id=job.id,
            ebook_id=job.ebook_id,
            status=job.status,
            progress=job.progress,
            current_step=job.current_step,
            error_message=job.error_message,
        )

