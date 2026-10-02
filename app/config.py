from __future__ import annotations

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BASE_DIR / ".env"
ENV_EXAMPLE_FILE = BASE_DIR / ".env.example"


def ensure_env_file() -> None:
    # In production, configuration must come from the hosting provider.  Copying
    # development placeholders there can hide missing environment variables.
    if os.getenv("APP_ENV", "development").strip().lower() != "development":
        return
    if not ENV_FILE.exists() and ENV_EXAMPLE_FILE.exists():
        shutil.copyfile(ENV_EXAMPLE_FILE, ENV_FILE)


ensure_env_file()
load_dotenv(ENV_FILE)


class Settings:
    app_name = "ebook-generator-backend"

    def __init__(self) -> None:
        self.app_env = os.getenv("APP_ENV", "development").strip().lower()
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        self.openai_model = os.getenv("OPENAI_MODEL", "")
        raw_research_model = os.getenv("OPENAI_RESEARCH_MODEL", "").strip()
        self.openai_research_model = (
            self.openai_model
            if not raw_research_model or raw_research_model == "PEGA_AQUI_EL_MODELO_DE_OPENAI"
            else raw_research_model
        )
        self.web_research_enabled = os.getenv("WEB_RESEARCH_ENABLED", "true").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        default_frontend_origin = "http://localhost:4321" if self.app_env == "development" else ""
        self.frontend_origin = os.getenv("FRONTEND_ORIGIN", default_frontend_origin)
        self.frontend_origins = self._read_frontend_origins()
        self.database_url = self._normalize_database_url(
            os.getenv("DATABASE_URL", "sqlite:///./data/ebooks.db")
        )
        self.exports_dir = os.getenv("EXPORTS_DIR", "./exports")
        self.tmp_dir = os.getenv("TMP_DIR", "./tmp")
        self.log_level = os.getenv("LOG_LEVEL", "info")

    @property
    def openai_configured(self) -> bool:
        key = self.openai_api_key.strip()
        return bool(key) and key != "PEGA_AQUI_TU_OPENAI_API_KEY"

    @property
    def model_configured(self) -> bool:
        model = self.openai_model.strip()
        return bool(model) and model != "PEGA_AQUI_EL_MODELO_DE_OPENAI"

    @property
    def research_model_configured(self) -> bool:
        model = self.openai_research_model.strip()
        return bool(model) and model != "PEGA_AQUI_EL_MODELO_DE_OPENAI"

    @property
    def ready_for_openai(self) -> bool:
        return self.openai_configured and self.model_configured

    def backend_path(self, value: str) -> Path:
        path = Path(value)
        if path.is_absolute():
            return path
        return BASE_DIR / path

    def _read_frontend_origins(self) -> list[str]:
        raw_origins = os.getenv("FRONTEND_ORIGINS", self.frontend_origin)
        origins = [origin.strip().rstrip("/") for origin in raw_origins.split(",") if origin.strip()]

        if self.frontend_origin:
            origin = self.frontend_origin.strip().rstrip("/")
            if origin and origin not in origins:
                origins.append(origin)

        if self.app_env == "development":
            for local_origin in ("http://localhost:4321", "http://127.0.0.1:4321"):
                if local_origin not in origins:
                    origins.append(local_origin)

        return origins

    @staticmethod
    def _normalize_database_url(database_url: str) -> str:
        """Accept the legacy Postgres URL form returned by some providers."""
        value = database_url.strip()
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql://", 1)
        return value


settings = Settings()
