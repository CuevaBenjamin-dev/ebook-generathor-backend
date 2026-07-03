import pytest
from pydantic import ValidationError

from app.models.ebook import ModuleMode
from app.schemas.ebook import EbookCreateRequest


def _valid_payload():
    return {
        "topic": "Marketing digital para principiantes",
        "module_mode": ModuleMode.manual,
        "total_content_pages": 6,
        "modules": [
            {"position": 1, "title": "Introduccion", "is_active": True, "target_pages": 3},
            {"position": 2, "title": "Canales", "is_active": True, "target_pages": 3},
        ],
    }


def test_empty_topic_fails():
    payload = _valid_payload()
    payload["topic"] = "     "

    with pytest.raises(ValidationError):
        EbookCreateRequest.model_validate(payload)


def test_duplicate_module_titles_fail():
    payload = _valid_payload()
    payload["modules"][1]["title"] = "Introduccion"

    with pytest.raises(ValidationError):
        EbookCreateRequest.model_validate(payload)


def test_active_module_without_title_fails():
    payload = _valid_payload()
    payload["modules"][0]["title"] = " "

    with pytest.raises(ValidationError):
        EbookCreateRequest.model_validate(payload)


def test_wrong_page_sum_fails():
    payload = _valid_payload()
    payload["modules"][1]["target_pages"] = 2

    with pytest.raises(ValidationError):
        EbookCreateRequest.model_validate(payload)

