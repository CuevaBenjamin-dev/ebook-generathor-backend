from fastapi.testclient import TestClient

from app.main import app


def test_modules_propose_returns_controlled_error_without_openai_config():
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

