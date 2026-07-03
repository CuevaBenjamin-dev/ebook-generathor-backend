from pydantic import BaseModel


class SettingsStatusResponse(BaseModel):
    backend_ok: bool
    openai_configured: bool
    model_configured: bool
    model: str

