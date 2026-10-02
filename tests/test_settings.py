from app.config import Settings


def test_frontend_origins_include_configured_and_local_development(monkeypatch):
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://ebook-generathor-frontend.vercel.app")
    monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)
    monkeypatch.setenv("APP_ENV", "development")

    settings = Settings()

    assert "https://ebook-generathor-frontend.vercel.app" in settings.frontend_origins
    assert "http://localhost:4321" in settings.frontend_origins
    assert "http://127.0.0.1:4321" in settings.frontend_origins


def test_frontend_origins_support_comma_separated_list(monkeypatch):
    monkeypatch.setenv(
        "FRONTEND_ORIGINS",
        "https://one.example.com, https://two.example.com/",
    )
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://fallback.example.com")
    monkeypatch.setenv("APP_ENV", "production")

    settings = Settings()

    assert settings.frontend_origins == [
        "https://one.example.com",
        "https://two.example.com",
        "https://fallback.example.com",
    ]


def test_production_does_not_allow_localhost_by_default(monkeypatch):
    monkeypatch.delenv("FRONTEND_ORIGIN", raising=False)
    monkeypatch.delenv("FRONTEND_ORIGINS", raising=False)
    monkeypatch.setenv("APP_ENV", "production")

    settings = Settings()

    assert settings.frontend_origins == []


def test_legacy_postgres_url_is_normalized(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://user:secret@db.example.com/ebooks")

    settings = Settings()

    assert settings.database_url == "postgresql://user:secret@db.example.com/ebooks"

