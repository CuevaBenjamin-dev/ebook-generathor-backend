from __future__ import annotations

from sqlalchemy import delete, func
from sqlmodel import Session, select

from app.config import settings
from app.database import engine
from app.models.ebook import Ebook, EbookStatus, utc_now
from app.models.ebook_module import EbookModule
from app.models.ebook_page import EbookPage
from app.models.generation_job import GenerationJob, GenerationJobStatus
from app.services.export_epub import generate_epub
from app.services.export_pdf import generate_pdf
from app.services.openai_client import generate_module_pages, research_topic
from app.services.page_allocator import allocate_pages
from app.services.research_service import save_research_context
from app.utils.errors import OPENAI_NOT_CONFIGURED_MESSAGE, UserFacingError


GENERATION_STEPS = [
    "Analizando tema",
    "Investigando fuentes actualizadas",
    "Organizando estructura",
    "Generando contenido por modulo",
    "Validando paginas",
    "Creando archivos exportables",
    "Finalizando",
]


def recover_interrupted_generation_jobs(target_engine=engine) -> int:
    """Convert jobs interrupted by a process restart into retryable failures."""
    recovered = 0
    with Session(target_engine, expire_on_commit=False) as session:
        jobs = session.exec(
            select(GenerationJob).where(
                GenerationJob.status.in_(
                    [GenerationJobStatus.pending, GenerationJobStatus.running]
                )
            )
        ).all()
        for job in jobs:
            message = "La generación fue interrumpida por un reinicio del servicio. Puedes intentarlo nuevamente."
            job.status = GenerationJobStatus.failed
            job.current_step = "Generación interrumpida"
            job.error_message = message
            job.finished_at = utc_now()
            job.updated_at = utc_now()
            session.add(job)

            ebook = session.get(Ebook, job.ebook_id)
            if ebook is not None and ebook.status == EbookStatus.generating:
                ebook.status = EbookStatus.failed
                ebook.generation_error = message
                ebook.updated_at = utc_now()
                session.add(ebook)
            recovered += 1
        if recovered:
            session.commit()
    return recovered


def run_generation_job(ebook_id: str, job_id: str) -> None:
    with Session(engine, expire_on_commit=False) as session:
        job = session.get(GenerationJob, job_id)
        ebook = session.get(Ebook, ebook_id)
        if job is None or ebook is None:
            return

        try:
            _mark_running(session, ebook, job)

            if not settings.ready_for_openai:
                raise UserFacingError(OPENAI_NOT_CONFIGURED_MESSAGE, status_code=400)

            active_modules = session.exec(
                select(EbookModule)
                .where(EbookModule.ebook_id == ebook_id, EbookModule.is_active == True)  # noqa: E712
                .order_by(EbookModule.position)
            ).all()
            if not active_modules:
                raise UserFacingError("Debe haber al menos un modulo activo.")

            _update_job(session, job, 10, GENERATION_STEPS[0])
            allocated_modules = allocate_pages(ebook.total_content_pages, list(active_modules))
            _update_job(session, job, 14, GENERATION_STEPS[1])
            research_context = research_topic(
                topic=ebook.user_topic,
                module_titles=[module.title for module in allocated_modules],
            )
            save_research_context(ebook.id, research_context, session=session)
            _update_job(session, job, 20, GENERATION_STEPS[2])

            for module in allocated_modules:
                module.updated_at = utc_now()
                session.add(module)
            session.commit()

            session.exec(delete(EbookPage).where(EbookPage.ebook_id == ebook_id))
            session.commit()

            page_number = 1
            module_count = len(allocated_modules)
            for module_index, module in enumerate(allocated_modules, start=1):
                _update_job(
                    session,
                    job,
                    20 + int((module_index - 1) / module_count * 55),
                    f"Generando contenido del modulo {module_index} de {module_count}",
                )
                generated = generate_module_pages(
                    topic=ebook.user_topic,
                    module_title=module.title,
                    module_objective=module.objective,
                    target_pages=module.target_pages,
                    research_context=research_context,
                )
                if len(generated.pages) != module.target_pages:
                    raise UserFacingError("No se pudo generar el contenido del modulo. Intenta nuevamente.", status_code=502)

                for page in sorted(generated.pages, key=lambda item: item.module_page_number):
                    session.add(
                        EbookPage(
                            ebook_id=ebook.id,
                            module_id=module.id,
                            page_number=page_number,
                            module_page_number=page.module_page_number,
                            title=page.title,
                            body_markdown=page.body_markdown,
                        )
                    )
                    page_number += 1
                session.commit()

            _update_job(session, job, 80, GENERATION_STEPS[4])
            stored_pages = session.exec(
                select(func.count()).select_from(EbookPage).where(EbookPage.ebook_id == ebook_id)
            ).one()
            if int(stored_pages) != ebook.total_content_pages:
                raise UserFacingError(
                    f"El ebook debe tener exactamente {ebook.total_content_pages} paginas de contenido.",
                    status_code=502,
                )

            _update_job(session, job, 88, "Creando archivo PDF")
            ebook.pdf_path = generate_pdf(session, ebook.id)
            session.add(ebook)
            session.commit()

            _update_job(session, job, 94, "Creando archivo EPUB")
            ebook.epub_path = generate_epub(session, ebook.id)
            ebook.status = EbookStatus.completed
            ebook.title = ebook.title or ebook.user_topic
            ebook.generation_error = None
            ebook.updated_at = utc_now()
            session.add(ebook)

            job.status = GenerationJobStatus.completed
            job.progress = 100
            job.current_step = GENERATION_STEPS[6]
            job.error_message = None
            job.finished_at = utc_now()
            job.updated_at = utc_now()
            session.add(job)
            session.commit()
        except Exception as exc:
            session.rollback()
            _mark_failed(session, ebook, job, exc)


def _mark_running(session: Session, ebook: Ebook, job: GenerationJob) -> None:
    if ebook.status == EbookStatus.completed:
        raise UserFacingError("Este ebook ya esta completado. Crea uno nuevo para regenerarlo.")
    ebook.status = EbookStatus.generating
    ebook.generation_error = None
    ebook.updated_at = utc_now()
    session.add(ebook)

    job.status = GenerationJobStatus.running
    job.progress = 2
    job.current_step = "Iniciando generacion"
    job.error_message = None
    job.started_at = utc_now()
    job.updated_at = utc_now()
    session.add(job)
    session.commit()


def _update_job(session: Session, job: GenerationJob, progress: int, step: str) -> None:
    job.progress = max(0, min(100, progress))
    job.current_step = step
    job.updated_at = utc_now()
    session.add(job)
    session.commit()


def _mark_failed(session: Session, ebook: Ebook, job: GenerationJob, exc: Exception) -> None:
    message = exc.message if isinstance(exc, UserFacingError) else "No se pudo generar el ebook. Intenta nuevamente."
    ebook.status = EbookStatus.failed
    ebook.generation_error = message
    ebook.updated_at = utc_now()
    session.add(ebook)

    job.status = GenerationJobStatus.failed
    job.progress = job.progress if job.progress else 0
    job.current_step = "Error de generacion"
    job.error_message = message
    job.finished_at = utc_now()
    job.updated_at = utc_now()
    session.add(job)
    session.commit()
