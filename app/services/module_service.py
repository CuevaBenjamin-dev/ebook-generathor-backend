from __future__ import annotations

from app.schemas.module import ProposeModulesRequest, ProposeModulesResponse
from app.services.openai_client import propose_modules


def propose_modules_for_request(payload: ProposeModulesRequest) -> ProposeModulesResponse:
    return propose_modules(
        topic=payload.topic,
        module_count=payload.module_count,
        total_content_pages=payload.total_content_pages,
        audience=payload.audience,
        tone=payload.tone,
    )

