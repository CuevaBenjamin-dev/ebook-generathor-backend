from fastapi import APIRouter

from app.config import settings
from app.schemas.settings import SettingsStatusResponse


router = APIRouter()


@router.get("/settings/status", response_model=SettingsStatusResponse)
def settings_status() -> SettingsStatusResponse:
    return SettingsStatusResponse(
        backend_ok=True,
        openai_configured=settings.openai_configured,
        model_configured=settings.model_configured,
        model=settings.openai_model if settings.model_configured else "",
    )

