from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer
from sqlmodel import Session, select

from app.models.ebook import Ebook
from app.models.ebook_module import EbookModule
from app.models.ebook_page import EbookPage
from app.services.markdown_utils import markdown_to_plain_text
from app.utils.filesystem import export_dir_for_ebook, relative_to_backend


def generate_pdf(session: Session, ebook_id: str) -> str:
    ebook = session.get(Ebook, ebook_id)
    if ebook is None:
        raise ValueError("Ebook no encontrado.")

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

    output_dir = export_dir_for_ebook(ebook_id)
    output_path = output_dir / "ebook.pdf"
    _build_pdf(output_path, ebook, modules, pages_by_module)
    return relative_to_backend(output_path)


def _build_pdf(
    output_path: Path,
    ebook: Ebook,
    modules: list[EbookModule],
    pages_by_module: dict[str, list[EbookPage]],
) -> None:
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "EbookTitle",
        parent=styles["Title"],
        fontSize=28,
        textColor=colors.HexColor("#111827"),
        leading=34,
        spaceAfter=24,
    )
    heading_style = ParagraphStyle(
        "ModuleHeading",
        parent=styles["Heading1"],
        textColor=colors.HexColor("#4f32d8"),
        spaceBefore=18,
        spaceAfter=12,
    )
    page_title_style = ParagraphStyle(
        "PageTitle",
        parent=styles["Heading2"],
        fontSize=16,
        textColor=colors.HexColor("#111827"),
        spaceBefore=8,
        spaceAfter=8,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=10.5,
        leading=15,
        textColor=colors.HexColor("#374151"),
        spaceAfter=8,
    )

    story: list = []
    ebook_title = ebook.title or ebook.user_topic

    story.append(Spacer(1, 1.8 * inch))
    story.append(Paragraph(ebook_title, title_style))
    story.append(Paragraph(f"Tema: {ebook.user_topic}", body_style))
    story.append(Paragraph("Generado con Generador de eBooks IA", body_style))
    story.append(PageBreak())

    story.append(Paragraph("Indice", heading_style))
    for module in modules:
        story.append(Paragraph(f"{module.position}. {module.title}", body_style))
    story.append(PageBreak())

    for module in modules:
        story.append(Paragraph(module.title, heading_style))
        if module.objective:
            story.append(Paragraph(module.objective, body_style))
        for page in pages_by_module.get(module.id, []):
            story.append(Paragraph(f"Pagina de contenido {page.page_number}: {page.title}", page_title_style))
            for paragraph in markdown_to_plain_text(page.body_markdown).split("\n"):
                paragraph = paragraph.strip()
                if paragraph:
                    story.append(Paragraph(paragraph, body_style))
            story.append(Spacer(1, 0.12 * inch))

    story.append(PageBreak())
    story.append(Paragraph("Cierre", heading_style))
    story.append(Paragraph("Has llegado al final de este eBook. Revisa los módulos cuando quieras reforzar ideas clave.", body_style))

    doc.build(story)

