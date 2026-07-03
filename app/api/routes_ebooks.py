from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import delete, func
from sqlmodel import Session, select

from app.config import settings
from app.database import engine
from app.models.ebook import Ebook, EbookStatus, utc_now
from app.models.ebook_module import EbookModule
from app.models.ebook_page import EbookPage
from app.models.generation_job import GenerationJob, GenerationJobStatus
from app.schemas.ebook import (
    EbookCreateRequest,
    EbookCreateResponse,
    EbookDetailModule,
    EbookDetailPage,
    EbookDetailResponse,
    EbookListItem,
    EbookListResponse,
    EbookModulesUpdateRequest,
)
from app.schemas.generation import GenerationStartResponse
from app.schemas.module import EbookModuleInput
from app.services.export_epub import generate_epub
from app.services.export_pdf import generate_pdf
from app.services.generation_service import run_generation_job
from app.services.page_allocator import allocate_pages
from app.utils.filesystem import export_dir_for_ebook


router = APIRouter()


@router.post("/ebooks", response_model=EbookCreateResponse)
def create_ebook(payload: EbookCreateRequest) -> EbookCreateResponse:
    with Session(engine) as session:
        ebook = Ebook(
            user_topic=payload.topic,
            title=payload.topic,
            status=EbookStatus.draft,
            module_mode=payload.module_mode,
            total_content_pages=payload.total_content_pages,
        )
        session.add(ebook)
        session.commit()
        session.refresh(ebook)

        _replace_modules(session, ebook, payload.modules, payload.total_content_pages)
        return EbookCreateResponse(ebook_id=ebook.id, status=ebook.status)


@router.get("/ebooks", response_model=EbookListResponse)
def list_ebooks() -> EbookListResponse:
    with Session(engine) as session:
        ebooks = session.exec(select(Ebook).order_by(Ebook.created_at.desc())).all()
        items: list[EbookListItem] = []
        for ebook in ebooks:
            active_modules = session.exec(
                select(func.count()).select_from(EbookModule).where(
                    EbookModule.ebook_id == ebook.id,
                    EbookModule.is_active == True,  # noqa: E712
                )
            ).one()
            items.append(
                EbookListItem(
                    id=ebook.id,
                    topic=ebook.user_topic,
                    title=ebook.title,
                    status=ebook.status,
                    total_content_pages=ebook.total_content_pages,
                    active_modules=int(active_modules),
                    created_at=ebook.created_at,
                )
            )
        return EbookListResponse(items=items)


@router.get("/ebooks/{ebook_id}", response_model=EbookDetailResponse)
def get_ebook(ebook_id: str) -> EbookDetailResponse:
    with Session(engine) as session:
        ebook = _get_ebook_or_404(session, ebook_id)
        return _ebook_detail_response(session, ebook)


@router.patch("/ebooks/{ebook_id}/modules", response_model=EbookDetailResponse)
def update_modules(ebook_id: str, payload: EbookModulesUpdateRequest) -> EbookDetailResponse:
    with Session(engine) as session:
        ebook = _get_ebook_or_404(session, ebook_id)
        if ebook.status == EbookStatus.generating:
            raise HTTPException(status_code=409, detail="No se pueden editar modulos mientras el ebook se esta generando.")
        if ebook.status == EbookStatus.completed:
            raise HTTPException(status_code=400, detail="No se pueden editar modulos de un ebook completado.")

        ebook.total_content_pages = payload.total_content_pages
        ebook.status = EbookStatus.draft
        ebook.generation_error = None
        ebook.updated_at = utc_now()
        session.add(ebook)
        session.exec(delete(EbookPage).where(EbookPage.ebook_id == ebook_id))
        session.exec(delete(EbookModule).where(EbookModule.ebook_id == ebook_id))
        session.commit()
        _replace_modules(session, ebook, payload.modules, payload.total_content_pages)
        return _ebook_detail_response(session, ebook)


@router.post("/ebooks/{ebook_id}/generate", response_model=GenerationStartResponse)
def generate_ebook(ebook_id: str, background_tasks: BackgroundTasks) -> GenerationStartResponse:
    with Session(engine) as session:
        ebook = _get_ebook_or_404(session, ebook_id)
        if ebook.status == EbookStatus.generating:
            raise HTTPException(status_code=409, detail="Este ebook ya se esta generando.")
        if ebook.status == EbookStatus.completed:
            raise HTTPException(status_code=400, detail="Este ebook ya esta completado.")

        job = GenerationJob(
            ebook_id=ebook.id,
            status=GenerationJobStatus.pending,
            progress=0,
            current_step="Pendiente",
        )
        session.add(job)
        session.commit()
        session.refresh(job)

    background_tasks.add_task(run_generation_job, ebook_id, job.id)
    return GenerationStartResponse(job_id=job.id, ebook_id=ebook_id, status=job.status)


@router.get("/ebooks/{ebook_id}/preview")
def get_preview(ebook_id: str) -> dict:
    with Session(engine) as session:
        ebook = _get_ebook_or_404(session, ebook_id)
        modules = session.exec(
            select(EbookModule)
            .where(EbookModule.ebook_id == ebook_id, EbookModule.is_active == True)  # noqa: E712
            .order_by(EbookModule.position)
        ).all()
        pages = session.exec(
            select(EbookPage).where(EbookPage.ebook_id == ebook_id).order_by(EbookPage.page_number)
        ).all()
        pages_by_module: dict[str, list[EbookPage]] = {}
        for page in pages:
            pages_by_module.setdefault(page.module_id, []).append(page)

        return {
            "ebook": {
                "id": ebook.id,
                "title": ebook.title or ebook.user_topic,
                "topic": ebook.user_topic,
                "total_content_pages": ebook.total_content_pages,
                "status": ebook.status,
            },
            "modules": [
                {
                    "id": module.id,
                    "position": module.position,
                    "title": module.title,
                    "pages": [
                        {
                            "page_number": page.page_number,
                            "title": page.title,
                            "body_markdown": page.body_markdown,
                        }
                        for page in pages_by_module.get(module.id, [])
                    ],
                }
                for module in modules
            ],
        }


@router.get("/ebooks/{ebook_id}/export/pdf")
def download_pdf(ebook_id: str) -> FileResponse:
    path = _ensure_export(ebook_id, "pdf")
    return FileResponse(path, media_type="application/pdf", filename="ebook.pdf")


@router.get("/ebooks/{ebook_id}/export/epub")
def download_epub(ebook_id: str) -> FileResponse:
    path = _ensure_export(ebook_id, "epub")
    return FileResponse(path, media_type="application/epub+zip", filename="ebook.epub")


@router.delete("/ebooks/{ebook_id}")
def delete_ebook(ebook_id: str) -> dict[str, bool]:
    with Session(engine) as session:
        ebook = _get_ebook_or_404(session, ebook_id)
        session.exec(delete(EbookPage).where(EbookPage.ebook_id == ebook_id))
        session.exec(delete(EbookModule).where(EbookModule.ebook_id == ebook_id))
        session.exec(delete(GenerationJob).where(GenerationJob.ebook_id == ebook_id))
        session.delete(ebook)
        session.commit()

    export_dir = export_dir_for_ebook(ebook_id)
    if export_dir.exists():
        shutil.rmtree(export_dir)
    return {"deleted": True}


def _get_ebook_or_404(session: Session, ebook_id: str) -> Ebook:
    ebook = session.get(Ebook, ebook_id)
    if ebook is None:
        raise HTTPException(status_code=404, detail="Ebook no encontrado.")
    return ebook


def _replace_modules(
    session: Session,
    ebook: Ebook,
    modules: list[EbookModuleInput],
    total_content_pages: int,
) -> None:
    active_inputs = [module for module in modules if module.is_active]
    allocated_active = allocate_pages(total_content_pages, active_inputs)
    pages_by_position = {module.position: module.target_pages for module in allocated_active}

    for index, module in enumerate(sorted(modules, key=lambda item: item.position), start=1):
        session.add(
            EbookModule(
                ebook_id=ebook.id,
                position=index,
                title=module.title or f"Modulo {index}",
                objective=module.objective,
                is_active=module.is_active,
                target_pages=pages_by_position.get(module.position, 0) if module.is_active else 0,
            )
        )
    ebook.updated_at = utc_now()
    session.add(ebook)
    session.commit()


def _ebook_detail_response(session: Session, ebook: Ebook) -> EbookDetailResponse:
    modules = session.exec(
        select(EbookModule).where(EbookModule.ebook_id == ebook.id).order_by(EbookModule.position)
    ).all()
    pages = session.exec(
        select(EbookPage).where(EbookPage.ebook_id == ebook.id).order_by(EbookPage.page_number)
    ).all()
    return EbookDetailResponse(
        ebook={
            "id": ebook.id,
            "topic": ebook.user_topic,
            "title": ebook.title,
            "status": ebook.status,
            "module_mode": ebook.module_mode,
            "total_content_pages": ebook.total_content_pages,
            "created_at": ebook.created_at,
            "updated_at": ebook.updated_at,
            "generation_error": ebook.generation_error,
        },
        modules=[
            EbookDetailModule(
                id=module.id,
                position=module.position,
                title=module.title,
                objective=module.objective,
                is_active=module.is_active,
                target_pages=module.target_pages,
            )
            for module in modules
        ],
        pages=[
            EbookDetailPage(
                id=page.id,
                module_id=page.module_id,
                page_number=page.page_number,
                module_page_number=page.module_page_number,
                title=page.title,
                body_markdown=page.body_markdown,
            )
            for page in pages
        ],
        exports={
            "pdf": f"/api/v1/ebooks/{ebook.id}/export/pdf" if ebook.pdf_path else None,
            "epub": f"/api/v1/ebooks/{ebook.id}/export/epub" if ebook.epub_path else None,
        },
    )


def _ensure_export(ebook_id: str, kind: str) -> Path:
    with Session(engine) as session:
        ebook = _get_ebook_or_404(session, ebook_id)
        if ebook.status != EbookStatus.completed:
            raise HTTPException(status_code=400, detail="El ebook todavia no esta completado.")

        if kind == "pdf":
            if not ebook.pdf_path:
                ebook.pdf_path = generate_pdf(session, ebook_id)
                session.add(ebook)
                session.commit()
            path = settings.backend_path(ebook.pdf_path)
        else:
            if not ebook.epub_path:
                ebook.epub_path = generate_epub(session, ebook_id)
                session.add(ebook)
                session.commit()
            path = settings.backend_path(ebook.epub_path)

    if not path.exists():
        raise HTTPException(status_code=404, detail="Archivo de exportacion no encontrado.")
    return path
