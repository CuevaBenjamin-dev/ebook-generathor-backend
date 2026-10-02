import pytest
from pydantic import ValidationError

from app.models.ebook import EbookType, ModuleMode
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


def test_ebook_type_defaults_to_standard_and_accepts_all_collections():
    standard = EbookCreateRequest.model_validate(_valid_payload())
    assert standard.ebook_type == EbookType.standard

    for ebook_type in EbookType:
        payload = _valid_payload()
        payload["ebook_type"] = ebook_type.value
        validated = EbookCreateRequest.model_validate(payload)
        assert validated.ebook_type == ebook_type
