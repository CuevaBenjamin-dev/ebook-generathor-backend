from sqlmodel import Session, SQLModel, create_engine

from app.config import settings
from app.models.ebook import Ebook, ModuleMode
from app.services.research_service import ResearchContext, ResearchSource, load_research_context, save_research_context


def test_research_context_survives_without_export_files(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "exports_dir", str(tmp_path))
    test_engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(test_engine)

    with Session(test_engine) as session:
        ebook = Ebook(
            user_topic="Evaluación formativa",
            module_mode=ModuleMode.manual,
            total_content_pages=1,
        )
        session.add(ebook)
        session.commit()
        session.refresh(ebook)

        research = ResearchContext(
            topic=ebook.user_topic,
            summary="Resumen persistente",
            sources=[ResearchSource(title="Fuente", url="https://example.com", note="Nota")],
        )
        save_research_context(ebook.id, research, session=session)
        session.commit()

        research_path = tmp_path / ebook.id / "research.json"
        research_path.unlink()

        restored = load_research_context(ebook.id, session=session)

    assert restored is not None
    assert restored.summary == "Resumen persistente"
    assert restored.sources[0].url == "https://example.com"
