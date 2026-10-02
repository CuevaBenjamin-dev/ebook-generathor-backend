from sqlmodel import Session, SQLModel, create_engine

from app.models.ebook import Ebook, EbookStatus, ModuleMode
from app.models.generation_job import GenerationJob, GenerationJobStatus
from app.services.generation_service import recover_interrupted_generation_jobs


def test_interrupted_cloud_job_becomes_retryable():
    test_engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(test_engine)

    with Session(test_engine) as session:
        ebook = Ebook(
            user_topic="Aprendizaje activo",
            status=EbookStatus.generating,
            module_mode=ModuleMode.manual,
            total_content_pages=1,
        )
        session.add(ebook)
        session.commit()
        session.refresh(ebook)
        job = GenerationJob(
            ebook_id=ebook.id,
            status=GenerationJobStatus.running,
            current_step="Generando contenido",
        )
        session.add(job)
        session.commit()
        ebook_id = ebook.id
        job_id = job.id

    assert recover_interrupted_generation_jobs(test_engine) == 1

    with Session(test_engine) as session:
        recovered_ebook = session.get(Ebook, ebook_id)
        recovered_job = session.get(GenerationJob, job_id)

    assert recovered_ebook is not None
    assert recovered_ebook.status == EbookStatus.failed
    assert recovered_job is not None
    assert recovered_job.status == GenerationJobStatus.failed
    assert "reinicio" in (recovered_job.error_message or "")
