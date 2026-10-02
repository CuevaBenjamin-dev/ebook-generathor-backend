from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def test_modules_propose_returns_controlled_error_without_openai_config(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "PEGA_AQUI_TU_OPENAI_API_KEY")
    monkeypatch.setattr(settings, "openai_model", "PEGA_AQUI_EL_MODELO_DE_OPENAI")
    client = TestClient(app)

    response = client.post(
        "/api/v1/modules/propose",
        json={
            "topic": "Marketing digital para principiantes",
            "module_count": 3,
            "total_content_pages": 9,
            "audience": "principiantes",
            "tone": "educativo y claro",
        },
    )

    assert response.status_code == 400
    assert "OpenAI no esta configurado" in response.json()["detail"] or "OpenAI no está configurado" in response.json()["detail"]
