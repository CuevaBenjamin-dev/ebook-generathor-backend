from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from sqlmodel import Session, select

from app.models.ebook import Ebook
from app.models.ebook_module import EbookModule
from app.models.ebook_page import EbookPage
from app.services.research_service import ResearchContext, load_research_context
from app.services.teacher_training_cover import (
    draw_collection_cover,
    ensure_collection_cover_svg,
    has_collection_cover,
    mark_collection_artifact_current,
)
from app.utils.filesystem import export_dir_for_ebook, relative_to_backend


PAGE_WIDTH, PAGE_HEIGHT = letter
MARGIN_X = 0.68 * inch
MARGIN_TOP = 0.62 * inch
MARGIN_BOTTOM = 0.58 * inch
PRIMARY = colors.HexColor("#4f32d8")
TEXT = colors.HexColor("#111827")
MUTED = colors.HexColor("#4b5563")
BORDER = colors.HexColor("#e5e7eb")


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
    research = load_research_context(ebook_id, session=session)

    output_dir = export_dir_for_ebook(ebook_id)
    output_path = output_dir / "ebook.pdf"
    if has_collection_cover(ebook.ebook_type):
        ensure_collection_cover_svg(ebook.id, ebook.user_topic, ebook.ebook_type)
    _build_pdf(output_path, ebook, modules, pages, research)
    if has_collection_cover(ebook.ebook_type):
        mark_collection_artifact_current(ebook.id, "ebook.pdf", ebook.ebook_type)
    return relative_to_backend(output_path)


def _build_pdf(
    output_path: Path,
    ebook: Ebook,
    modules: list[EbookModule],
    pages: list[EbookPage],
    research: ResearchContext | None = None,
) -> None:
    pdf = canvas.Canvas(str(output_path), pagesize=letter)
    title = ebook.title or ebook.user_topic
    total_pages = len(pages) + 4

    if has_collection_cover(ebook.ebook_type):
        draw_collection_cover(pdf, ebook.user_topic, ebook.ebook_type)
    else:
        _draw_cover(pdf, title, ebook.user_topic, len(pages), total_pages)
    pdf.showPage()
    pdf.setPageSize(letter)

    _draw_intro_index(pdf, title, modules, len(pages), total_pages)
    pdf.showPage()

    module_titles = {module.id: module.title for module in modules}
    for page in pages:
        _draw_content_page(
            pdf,
            page=page,
            module_title=module_titles.get(page.module_id, ""),
            total_content_pages=len(pages),
        )
        pdf.showPage()

    _draw_references_page(pdf, research)
    pdf.showPage()

    _draw_annex_page(pdf, title, modules, research)
    pdf.showPage()
    pdf.save()


def _draw_cover(pdf: canvas.Canvas, title: str, topic: str, content_pages: int, total_pages: int) -> None:
    pdf.setFillColor(PRIMARY)
    pdf.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 28)
    _draw_wrapped_lines(pdf, title, MARGIN_X, PAGE_HEIGHT - 2.15 * inch, PAGE_WIDTH - 2 * MARGIN_X, 34, "Helvetica-Bold", 28)
    pdf.setFont("Helvetica", 13)
    _draw_wrapped_lines(pdf, f"Tema: {topic}", MARGIN_X, PAGE_HEIGHT - 3.45 * inch, PAGE_WIDTH - 2 * MARGIN_X, 18, "Helvetica", 13)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(MARGIN_X, 1.65 * inch, f"{content_pages} paginas de contenido + 4 paginas editoriales = {total_pages} paginas PDF")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(MARGIN_X, 1.35 * inch, "Generado con Generador de eBooks IA")


def _draw_intro_index(pdf: canvas.Canvas, title: str, modules: list[EbookModule], content_pages: int, total_pages: int) -> None:
    _draw_page_header(pdf, "Introduccion e indice", "")
    y = PAGE_HEIGHT - 1.18 * inch
    y = _draw_heading(pdf, title, y)
    intro = (
        "Este material esta organizado como una experiencia educativa practica: cada pagina de contenido "
        "desarrolla una idea central, explica su valor, propone ejemplos o actividades y cierra con una accion "
        "concreta para reforzar el aprendizaje."
    )
    y = _draw_paragraph(pdf, intro, MARGIN_X, y, PAGE_WIDTH - 2 * MARGIN_X, 10.5, 14.2)
    y -= 0.12 * inch
    y = _draw_paragraph(
        pdf,
        f"El documento contiene {content_pages} paginas de contenido y {total_pages} paginas PDF en total.",
        MARGIN_X,
        y,
        PAGE_WIDTH - 2 * MARGIN_X,
        10.5,
        14.2,
    )
    y -= 0.2 * inch
    pdf.setFont("Helvetica-Bold", 12)
    pdf.setFillColor(PRIMARY)
    pdf.drawString(MARGIN_X, y, "Indice de modulos")
    y -= 0.28 * inch

    for module in modules:
        text = f"{module.position}. {module.title} ({module.target_pages} paginas)"
        y = _draw_paragraph(pdf, text, MARGIN_X, y, PAGE_WIDTH - 2 * MARGIN_X, 10.2, 13.6)
        y -= 0.03 * inch
    _draw_footer(pdf, "")


def _draw_content_page(pdf: canvas.Canvas, page: EbookPage, module_title: str, total_content_pages: int) -> None:
    _draw_page_header(pdf, f"Modulo: {module_title}", f"Pagina de contenido {page.page_number} de {total_content_pages}")
    _draw_footer(pdf, f"Contenido {page.page_number}/{total_content_pages}")

    title_lines = _wrap_text(page.title, PAGE_WIDTH - 2 * MARGIN_X, "Helvetica-Bold", 14.5)
    y = PAGE_HEIGHT - 1.08 * inch
    pdf.setFillColor(TEXT)
    pdf.setFont("Helvetica-Bold", 14.5)
    for line in title_lines[:3]:
        pdf.drawString(MARGIN_X, y, line)
        y -= 18

    y -= 6
    blocks = _markdown_to_blocks(page.body_markdown)
    _draw_blocks_fit_one_page(pdf, blocks, MARGIN_X, y, PAGE_WIDTH - 2 * MARGIN_X, y - MARGIN_BOTTOM - 0.15 * inch)


def _draw_references_page(pdf: canvas.Canvas, research: ResearchContext | None) -> None:
    _draw_page_header(pdf, "Referencias", "Fuentes consultadas")
    y = PAGE_HEIGHT - 1.08 * inch
    y = _draw_heading(pdf, "Referencias y fuentes", y)

    if research and research.sources:
        intro = "Estas fuentes se usaron como contexto para fundamentar datos actuales y orientar el contenido educativo."
        y = _draw_paragraph(pdf, intro, MARGIN_X, y, PAGE_WIDTH - 2 * MARGIN_X, 10.2, 13.6)
        y -= 0.12 * inch
        for index, source in enumerate(research.sources, start=1):
            item = f"[F{index}] {source.title}. {source.url}. {source.note}"
            y = _draw_paragraph(pdf, item, MARGIN_X, y, PAGE_WIDTH - 2 * MARGIN_X, 9.4, 12.4)
            y -= 0.05 * inch
            if y < 1.0 * inch:
                break
    else:
        fallback = (
            "No se registraron fuentes externas para este ebook. Cuando la investigacion web este activa, "
            "esta pagina listara las referencias utilizadas por el backend durante la generacion."
        )
        _draw_paragraph(pdf, fallback, MARGIN_X, y, PAGE_WIDTH - 2 * MARGIN_X, 10.2, 13.6)
    _draw_footer(pdf, "Referencias")


def _draw_annex_page(pdf: canvas.Canvas, title: str, modules: list[EbookModule], research: ResearchContext | None) -> None:
    _draw_page_header(pdf, "Anexo", "Guia de uso")
    y = PAGE_HEIGHT - 1.08 * inch
    y = _draw_heading(pdf, "Anexo practico", y)
    y = _draw_paragraph(
        pdf,
        f"Usa este anexo para convertir el ebook \"{title}\" en un plan de estudio aplicable.",
        MARGIN_X,
        y,
        PAGE_WIDTH - 2 * MARGIN_X,
        10.4,
        13.8,
    )
    y -= 0.16 * inch
    activities = [
        "1. Antes de estudiar: escribe que problema concreto quieres resolver con este material.",
        "2. Durante cada modulo: completa las actividades y subraya las decisiones que puedes aplicar esta semana.",
        "3. Al terminar: crea una lista de 5 acciones, ordenadas de menor a mayor esfuerzo.",
        "4. A los 7 dias: revisa que aprendiste, que aplicaste y que necesitas reforzar.",
    ]
    for activity in activities:
        y = _draw_paragraph(pdf, activity, MARGIN_X, y, PAGE_WIDTH - 2 * MARGIN_X, 10.2, 13.6)
        y -= 0.08 * inch

    y -= 0.08 * inch
    pdf.setFont("Helvetica-Bold", 12)
    pdf.setFillColor(PRIMARY)
    pdf.drawString(MARGIN_X, y, "Mapa rapido de modulos")
    y -= 0.26 * inch
    for module in modules:
        y = _draw_paragraph(pdf, f"- {module.title}: {module.objective or 'Reforzar aprendizaje aplicado.'}", MARGIN_X, y, PAGE_WIDTH - 2 * MARGIN_X, 9.4, 12.4)
        if y < 1.2 * inch:
            break
    _draw_footer(pdf, "Anexo")


def _draw_page_header(pdf: canvas.Canvas, left: str, right: str) -> None:
    pdf.setStrokeColor(BORDER)
    pdf.line(MARGIN_X, PAGE_HEIGHT - 0.48 * inch, PAGE_WIDTH - MARGIN_X, PAGE_HEIGHT - 0.48 * inch)
    pdf.setFillColor(PRIMARY)
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(MARGIN_X, PAGE_HEIGHT - 0.38 * inch, left[:72])
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 8.2)
    pdf.drawRightString(PAGE_WIDTH - MARGIN_X, PAGE_HEIGHT - 0.38 * inch, right[:42])


def _draw_footer(pdf: canvas.Canvas, text: str) -> None:
    pdf.setStrokeColor(BORDER)
    pdf.line(MARGIN_X, 0.45 * inch, PAGE_WIDTH - MARGIN_X, 0.45 * inch)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 8)
    pdf.drawString(MARGIN_X, 0.28 * inch, text)


def _draw_heading(pdf: canvas.Canvas, text: str, y: float) -> float:
    pdf.setFillColor(TEXT)
    pdf.setFont("Helvetica-Bold", 17)
    lines = _wrap_text(text, PAGE_WIDTH - 2 * MARGIN_X, "Helvetica-Bold", 17)
    for line in lines[:3]:
        pdf.drawString(MARGIN_X, y, line)
        y -= 22
    return y - 8


def _draw_paragraph(pdf: canvas.Canvas, text: str, x: float, y: float, width: float, font_size: float, leading: float) -> float:
    pdf.setFillColor(TEXT)
    pdf.setFont("Helvetica", font_size)
    for line in _wrap_text(text, width, "Helvetica", font_size):
        pdf.drawString(x, y, line)
        y -= leading
    return y


def _draw_wrapped_lines(
    pdf: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    width: float,
    leading: float,
    font_name: str,
    font_size: float,
) -> float:
    pdf.setFont(font_name, font_size)
    for line in _wrap_text(text, width, font_name, font_size):
        pdf.drawString(x, y, line)
        y -= leading
    return y


def _draw_blocks_fit_one_page(pdf: canvas.Canvas, blocks: list[tuple[str, str]], x: float, y: float, width: float, height: float) -> None:
    for columns in (1, 2):
        for font_size in (9.6, 9.0, 8.4, 7.8, 7.2):
            leading = font_size * 1.32
            column_gap = 0.22 * inch
            column_width = width if columns == 1 else (width - column_gap) / 2
            lines = _blocks_to_lines(blocks, column_width, font_size)
            capacity_per_column = int(height // leading)
            if len(lines) <= capacity_per_column * columns:
                _draw_lines_in_columns(pdf, lines, x, y, column_width, column_gap, capacity_per_column, font_size, leading)
                return

    font_size = 7.0
    leading = font_size * 1.22
    column_gap = 0.18 * inch
    column_width = (width - column_gap) / 2
    lines = _blocks_to_lines(blocks, column_width, font_size)
    capacity_per_column = int(height // leading)
    _draw_lines_in_columns(pdf, lines[: capacity_per_column * 2], x, y, column_width, column_gap, capacity_per_column, font_size, leading)


def _draw_lines_in_columns(
    pdf: canvas.Canvas,
    lines: list[tuple[str, str]],
    x: float,
    y: float,
    column_width: float,
    column_gap: float,
    capacity_per_column: int,
    font_size: float,
    leading: float,
) -> None:
    for index, (style, line) in enumerate(lines):
        column = index // capacity_per_column
        row = index % capacity_per_column
        draw_x = x + column * (column_width + column_gap)
        draw_y = y - row * leading
        if style == "heading":
            pdf.setFont("Helvetica-Bold", font_size + 0.8)
            pdf.setFillColor(PRIMARY)
        else:
            pdf.setFont("Helvetica", font_size)
            pdf.setFillColor(TEXT)
        pdf.drawString(draw_x, draw_y, line)


def _markdown_to_blocks(markdown: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            blocks.append(("space", ""))
            continue
        if line.startswith(("#", "##", "###")):
            blocks.append(("heading", re.sub(r"^#{1,6}\s*", "", line)))
        elif line.startswith("- "):
            blocks.append(("body", f"• {line[2:]}"))
        else:
            blocks.append(("body", line))
    return blocks


def _blocks_to_lines(blocks: list[tuple[str, str]], width: float, font_size: float) -> list[tuple[str, str]]:
    lines: list[tuple[str, str]] = []
    for style, text in blocks:
        if style == "space":
            lines.append(("body", ""))
            continue
        font_name = "Helvetica-Bold" if style == "heading" else "Helvetica"
        size = font_size + 0.8 if style == "heading" else font_size
        for line in _wrap_text(_clean_inline_markdown(text), width, font_name, size):
            lines.append((style, line))
    while lines and not lines[-1][1]:
        lines.pop()
    return lines


def _clean_inline_markdown(text: str) -> str:
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1 (\2)", text)
    return text


def _wrap_text(text: str, width: float, font_name: str, font_size: float) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if stringWidth(candidate, font_name, font_size) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines
