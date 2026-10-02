from pathlib import Path
from zipfile import ZipFile

import pytest
from pypdf import PdfReader
from sqlmodel import Session, SQLModel, create_engine

from app.config import settings
from app.models.ebook import Ebook, EbookStatus, EbookType, ModuleMode
from app.models.ebook_module import EbookModule
from app.models.ebook_page import EbookPage
from app.services.export_epub import generate_epub
from app.services.export_pdf import generate_pdf
from app.services.teacher_training_cover import (
    PHOTO_BACKGROUND_PATH,
    PHOTO_PREVIEW_PATH,
    SPECIALIZATION_PROFILES,
    collection_artifact_is_current,
    teacher_training_cover_svg,
)


@pytest.mark.parametrize(
    ("ebook_type", "topic"),
    [
        (EbookType.teacher_training, "Trabajo colaborativo"),
        (EbookType.law, "Derecho procesal penal"),
    ],
)
def test_collection_exports_share_the_modern_cover(tmp_path, monkeypatch, ebook_type, topic):
    monkeypatch.setattr(settings, "exports_dir", str(tmp_path))
    test_engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(test_engine)

    with Session(test_engine) as session:
        ebook = Ebook(
            user_topic=topic,
            title=topic,
            status=EbookStatus.completed,
            module_mode=ModuleMode.manual,
            ebook_type=ebook_type.value,
            total_content_pages=1,
        )
        session.add(ebook)
        session.commit()
        session.refresh(ebook)
        module = EbookModule(
            ebook_id=ebook.id,
            position=1,
            title="Fundamentos",
            objective="Aplicar estrategias colaborativas",
            is_active=True,
            target_pages=1,
        )
        session.add(module)
        session.commit()
        session.refresh(module)
        session.add(
            EbookPage(
                ebook_id=ebook.id,
                module_id=module.id,
                page_number=1,
                module_page_number=1,
                title="Aprendizaje entre pares",
                body_markdown="Contenido educativo suficientemente amplio para la prueba de exportación.",
            )
        )
        session.commit()

        pdf_path = Path(generate_pdf(session, ebook.id))
        epub_path = Path(generate_epub(session, ebook.id))

    cover_path = tmp_path / ebook.id / "cover.svg"
    assert cover_path.exists()
    assert PHOTO_BACKGROUND_PATH.exists()
    assert PHOTO_PREVIEW_PATH.exists()
    assert pdf_path.exists()
    assert epub_path.exists()
    assert collection_artifact_is_current(ebook.id, "ebook.pdf", ebook_type)
    assert collection_artifact_is_current(ebook.id, "ebook.epub", ebook_type)
    assert len(PdfReader(str(pdf_path)).pages) == 5

    with ZipFile(epub_path) as archive:
        names = set(archive.namelist())
        assert "EPUB/cover.svg" in names
        assert "EPUB/cover.xhtml" in names


def test_teacher_training_preview_uses_a_sans_serif_font():
    svg = teacher_training_cover_svg("Lectura crítica y análisis literario").decode("utf-8")

    assert "CAPACITACIÓN DOCENTE" in svg
    assert "Arial, Helvetica, sans-serif" in svg
    assert "font-size: 18.5px" in svg
    assert "TeacherTrainingVera" not in svg


def test_every_specialization_profile_has_print_and_preview_assets():
    assert set(SPECIALIZATION_PROFILES) == {
        EbookType.law,
        EbookType.public_management,
        EbookType.office,
        EbookType.health,
        EbookType.technology,
        EbookType.civil_engineering,
        EbookType.agronomy,
    }
    for profile in SPECIALIZATION_PROFILES.values():
        assert profile.background_path.exists()
        assert profile.preview_path.exists()
