from __future__ import annotations

import html

from ebooklib import epub
from sqlmodel import Session, select

from app.models.ebook import Ebook
from app.models.ebook_module import EbookModule
from app.models.ebook_page import EbookPage
from app.services.markdown_utils import markdown_to_html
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

    book = epub.EpubBook()
    title = ebook.title or ebook.user_topic
    book.set_identifier(ebook.id)
    book.set_title(title)
    book.set_language("es")
    book.add_author("Generador de eBooks IA")

    cover = epub.EpubHtml(title="Portada", file_name="cover.xhtml", lang="es")
    cover.content = f"<h1>{html.escape(title)}</h1><p>{html.escape(ebook.user_topic)}</p>"
    book.add_item(cover)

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

    book.toc = tuple(chapters)
    book.spine = ["nav", cover, *chapters]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    output_path = export_dir_for_ebook(ebook_id) / "ebook.epub"
    epub.write_epub(str(output_path), book)
    return relative_to_backend(output_path)

