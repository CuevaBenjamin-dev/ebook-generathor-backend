from fastapi import APIRouter

from app.schemas.module import ProposeModulesRequest, ProposeModulesResponse
from app.services.module_service import propose_modules_for_request


router = APIRouter()


@router.post("/modules/propose", response_model=ProposeModulesResponse)
def propose_modules(payload: ProposeModulesRequest) -> ProposeModulesResponse:
    return propose_modules_for_request(payload)

