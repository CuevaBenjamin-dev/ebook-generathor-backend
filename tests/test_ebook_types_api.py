from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine

from app.api import routes_ebooks
from app.config import settings
from app.main import app
from app.models.ebook import EbookType


def _payload(topic: str, ebook_type: str) -> dict:
    return {
        "topic": topic,
        "module_mode": "manual",
        "ebook_type": ebook_type,
        "total_content_pages": 5,
        "modules": [
            {
                "position": 1,
                "title": "Fundamentos",
                "objective": "Comprender el tema",
                "is_active": True,
                "target_pages": 5,
            }
        ],
    }


def test_create_list_filter_and_cover_endpoint(tmp_path, monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(test_engine)
    monkeypatch.setattr(routes_ebooks, "engine", test_engine)
    monkeypatch.setattr(settings, "exports_dir", str(tmp_path))
    client = TestClient(app)

    standard = client.post("/api/v1/ebooks", json=_payload("Aprendizaje efectivo", "standard"))
    assert standard.status_code == 200
    topics = {
        EbookType.teacher_training: "Trabajo colaborativo",
        EbookType.law: "Derecho procesal penal",
        EbookType.public_management: "Gestión pública moderna",
        EbookType.office: "Ofimática profesional",
        EbookType.health: "Primeros auxilios clínicos",
        EbookType.technology: "Mantenimiento de computadoras",
        EbookType.civil_engineering: "Ingeniería civil aplicada",
        EbookType.agronomy: "Agronomía y cultivos",
    }
    created_ids: dict[EbookType, str] = {}
    for ebook_type, topic in topics.items():
        created = client.post("/api/v1/ebooks", json=_payload(topic, ebook_type.value))
        assert created.status_code == 200
        created_ids[ebook_type] = created.json()["ebook_id"]

        filtered = client.get(f"/api/v1/ebooks?ebook_type={ebook_type.value}")
        assert filtered.status_code == 200
        assert len(filtered.json()["items"]) == 1
        assert filtered.json()["items"][0]["ebook_type"] == ebook_type.value

    teacher_cover = client.get(f"/api/v1/ebooks/{created_ids[EbookType.teacher_training]}/cover")
    assert teacher_cover.status_code == 200
    assert "CAPACITACIÓN DOCENTE" in teacher_cover.text

    law_cover = client.get(f"/api/v1/ebooks/{created_ids[EbookType.law]}/cover")
    assert law_cover.status_code == 200
    assert law_cover.headers["content-type"].startswith("image/svg+xml")
    assert "CURSO DE ESPECIALIZACIÓN" in law_cover.text
