from __future__ import annotations

import html

from ebooklib import epub
from sqlmodel import Session, select

from app.models.ebook import Ebook
from app.models.ebook_module import EbookModule
from app.models.ebook_page import EbookPage
from app.services.markdown_utils import markdown_to_html
from app.services.research_service import load_research_context
from app.services.teacher_training_cover import (
    ensure_collection_cover_svg,
    has_collection_cover,
    mark_collection_artifact_current,
)
from app.utils.filesystem import export_dir_for_ebook, relative_to_backend


def generate_epub(session: Session, ebook_id: str) -> str:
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
    research = load_research_context(ebook_id, session=session)

    book = epub.EpubBook()
    title = ebook.title or ebook.user_topic
    book.set_identifier(ebook.id)
    book.set_title(title)
    book.set_language("es")
    book.add_author("Generador de eBooks IA")

    if has_collection_cover(ebook.ebook_type):
        cover_path = ensure_collection_cover_svg(ebook.id, ebook.user_topic, ebook.ebook_type)
        book.set_cover("cover.svg", cover_path.read_bytes())
        spine_cover: str | epub.EpubHtml = "cover"
    else:
        cover = epub.EpubHtml(title="Portada", file_name="cover.xhtml", lang="es")
        cover.content = f"<h1>{html.escape(title)}</h1><p>{html.escape(ebook.user_topic)}</p>"
        book.add_item(cover)
        spine_cover = cover

    chapters = []
    for module in modules:
        chapter = epub.EpubHtml(
            title=module.title,
            file_name=f"module-{module.position}.xhtml",
            lang="es",
        )
        body_parts = [f"<h1>{html.escape(module.title)}</h1>"]
        if module.objective:
            body_parts.append(f"<p><strong>Objetivo:</strong> {html.escape(module.objective)}</p>")
        for page in pages_by_module.get(module.id, []):
            body_parts.append(f"<section><h2>{html.escape(page.title)}</h2>")
            body_parts.append(markdown_to_html(page.body_markdown))
            body_parts.append("</section>")
        chapter.content = "\n".join(body_parts)
        book.add_item(chapter)
        chapters.append(chapter)

    references = epub.EpubHtml(title="Referencias", file_name="references.xhtml", lang="es")
    if research and research.sources:
        reference_items = "".join(
            f"<li><strong>[F{index}] {html.escape(source.title)}</strong>. "
            f"<a href=\"{html.escape(source.url)}\">{html.escape(source.url)}</a>. "
            f"{html.escape(source.note)}</li>"
            for index, source in enumerate(research.sources, start=1)
        )
        references.content = f"<h1>Referencias</h1><p>Fuentes consultadas durante la investigacion del ebook.</p><ol>{reference_items}</ol>"
    else:
        references.content = "<h1>Referencias</h1><p>No se registraron fuentes externas para este ebook.</p>"
    book.add_item(references)
    chapters.append(references)

    annex = epub.EpubHtml(title="Anexo practico", file_name="annex.xhtml", lang="es")
    annex.content = """
    <h1>Anexo practico</h1>
    <p>Usa este material como plan de estudio: antes de iniciar define tu objetivo, durante cada modulo completa las actividades y al final convierte tus aprendizajes en acciones concretas.</p>
    <ul>
      <li>Escribe una meta de aprendizaje medible.</li>
      <li>Resume cada modulo en tres ideas aplicables.</li>
      <li>Elige una accion para implementar en los proximos siete dias.</li>
      <li>Revisa que funciono y que necesitas reforzar.</li>
    </ul>
    """
    book.add_item(annex)
    chapters.append(annex)

    book.toc = tuple(chapters)
    book.spine = ["nav", spine_cover, *chapters]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    output_path = export_dir_for_ebook(ebook_id) / "ebook.epub"
    epub.write_epub(str(output_path), book)
    if has_collection_cover(ebook.ebook_type):
        mark_collection_artifact_current(ebook.id, "ebook.epub", ebook.ebook_type)
    return relative_to_backend(output_path)
