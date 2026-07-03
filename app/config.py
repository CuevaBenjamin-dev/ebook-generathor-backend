from __future__ import annotations

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BASE_DIR / ".env"
ENV_EXAMPLE_FILE = BASE_DIR / ".env.example"


def ensure_env_file() -> None:
    if not ENV_FILE.exists() and ENV_EXAMPLE_FILE.exists():
        shutil.copyfile(ENV_EXAMPLE_FILE, ENV_FILE)


ensure_env_file()
load_dotenv(ENV_FILE)


class Settings:
    app_name = "ebook-generator-backend"

    def __init__(self) -> None:
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        self.openai_model = os.getenv("OPENAI_MODEL", "")
        self.frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:4321")
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./data/ebooks.db")
        self.exports_dir = os.getenv("EXPORTS_DIR", "./exports")
        self.tmp_dir = os.getenv("TMP_DIR", "./tmp")
        self.app_env = os.getenv("APP_ENV", "development")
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
    def ready_for_openai(self) -> bool:
        return self.openai_configured and self.model_configured

    def backend_path(self, value: str) -> Path:
        path = Path(value)
        if path.is_absolute():
            return path
        return BASE_DIR / path


settings = Settings()

