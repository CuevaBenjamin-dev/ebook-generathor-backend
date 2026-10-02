import pytest
from pypdf import PdfReader

from app.models.ebook import Ebook, EbookType, ModuleMode
from app.models.ebook_module import EbookModule
from app.models.ebook_page import EbookPage
from app.services.export_pdf import _build_pdf
from app.services.research_service import ResearchContext, ResearchSource
from app.services.teacher_training_cover import (
    calculate_title_layout,
    write_collection_cover_pdf,
    write_teacher_training_cover_pdf,
)


def test_pdf_has_exact_content_pages_plus_four_editorial_pages(tmp_path):
    ebook = Ebook(
        user_topic="Aprendizaje efectivo",
        title="Aprendizaje efectivo",
        module_mode=ModuleMode.manual,
        total_content_pages=3,
    )
    module = EbookModule(
        ebook_id=ebook.id,
        position=1,
        title="Fundamentos",
        objective="Aprender conceptos base",
        is_active=True,
        target_pages=3,
    )
    pages = [
        EbookPage(
            ebook_id=ebook.id,
            module_id=module.id,
            page_number=index,
            module_page_number=index,
            title=f"Pagina educativa {index}",
            body_markdown=(
                "## Idea central\n"
                "Esta pagina explica un concepto con claridad y propone una actividad practica.\n\n"
                "- Revisa el ejemplo.\n"
                "- Aplica el paso sugerido.\n"
                "- Responde una pregunta de reflexion.\n"
            )
            * 8,
        )
        for index in range(1, 4)
    ]
    research = ResearchContext(
        topic=ebook.user_topic,
        summary="Sintesis investigada.",
        key_points=["Punto clave"],
        sources=[
            ResearchSource(
                title="Fuente de prueba",
                url="https://example.com/source",
                note="Fuente usada para verificar el layout.",
            )
        ],
    )
    output_path = tmp_path / "ebook.pdf"

    _build_pdf(output_path, ebook, [module], pages, research)

    reader = PdfReader(str(output_path))
    assert len(reader.pages) == 7
    assert float(reader.pages[0].mediabox.width) == pytest.approx(612, abs=0.1)
    assert "Generado con Generador de eBooks IA" in (reader.pages[0].extract_text() or "")


def test_teacher_training_cover_is_a4_complete_and_contains_only_allowed_text(tmp_path):
    topic = (
        "Características y desarrollo del estudiante en relación con su aprendizaje: "
        "desarrollo cognitivo, socioemocional y de la identidad"
    )
    output_path = tmp_path / "teacher-training-cover.pdf"

    write_teacher_training_cover_pdf(output_path, topic)

    reader = PdfReader(str(output_path))
    assert len(reader.pages) == 1
    first_page = reader.pages[0]
    assert float(first_page.mediabox.width) == pytest.approx(595.2756, abs=0.1)
    assert float(first_page.mediabox.height) == pytest.approx(841.8898, abs=0.1)

    extracted = " ".join((first_page.extract_text() or "").split())
    assert "CAPACITACIÓN DOCENTE" in extracted
    assert topic.upper() in extracted
    assert f"Tema: {topic}" in extracted
    assert "Generado con" not in extracted
    assert "páginas" not in extracted.casefold()


def test_teacher_training_title_layout_preserves_every_word_and_fits_height():
    topic = (
        "Estrategias de evaluación formativa y retroalimentación para fortalecer "
        "el aprendizaje autónomo de estudiantes"
    )

    layout = calculate_title_layout(topic)

    assert " ".join(layout.lines) == topic.upper()
    assert len(layout.lines) >= 4
    assert len(layout.lines) * layout.leading <= 841.8898 * 0.33


def test_teacher_training_ebook_uses_a4_cover_without_changing_other_pages(tmp_path):
    ebook = Ebook(
        user_topic="Trabajo colaborativo",
        title="Trabajo colaborativo",
        module_mode=ModuleMode.manual,
        ebook_type=EbookType.teacher_training.value,
        total_content_pages=0,
    )
    output_path = tmp_path / "teacher-training-ebook.pdf"

    _build_pdf(output_path, ebook, [], [], None)

    reader = PdfReader(str(output_path))
    assert len(reader.pages) == 4
    assert float(reader.pages[0].mediabox.width) == pytest.approx(595.2756, abs=0.1)
    assert float(reader.pages[0].mediabox.height) == pytest.approx(841.8898, abs=0.1)
    assert float(reader.pages[1].mediabox.width) == pytest.approx(612, abs=0.1)
    assert float(reader.pages[1].mediabox.height) == pytest.approx(792, abs=0.1)


@pytest.mark.parametrize(
    ("ebook_type", "topic"),
    [
        (EbookType.law, "Derecho Procesal Penal"),
        (EbookType.public_management, "Gestión Pública"),
        (EbookType.office, "Ofimática Profesional"),
        (EbookType.health, "Enfermería en Primeros Auxilios"),
        (EbookType.technology, "Reparación y mantenimiento de celulares y laptops"),
        (EbookType.civil_engineering, "Ingeniería Civil"),
        (EbookType.agronomy, "Agronomía y Cultivo"),
    ],
)
def test_specialization_cover_is_a4_and_preserves_dynamic_topic(tmp_path, ebook_type, topic):
    output_path = tmp_path / f"{ebook_type.value}.pdf"

    write_collection_cover_pdf(output_path, topic, ebook_type)

    reader = PdfReader(str(output_path))
    assert len(reader.pages) == 1
    first_page = reader.pages[0]
    assert float(first_page.mediabox.width) == pytest.approx(595.2756, abs=0.1)
    assert float(first_page.mediabox.height) == pytest.approx(841.8898, abs=0.1)
    extracted = " ".join((first_page.extract_text() or "").split())
    assert "CURSO DE ESPECIALIZACIÓN" in extracted
    assert topic.upper() in extracted
    assert f"Tema: {topic}" in extracted
