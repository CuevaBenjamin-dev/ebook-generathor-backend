from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.ebook import EbookStatus, EbookType, ModuleMode
from app.schemas.module import EbookModuleInput


def validate_topic(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("El tema es obligatorio.")
    if len(value) < 5:
        raise ValueError("El tema debe tener al menos 5 caracteres.")
    if len(value) > 160:
        raise ValueError("El tema debe tener máximo 160 caracteres.")
    return value


def validate_module_collection(total_pages: int, modules: list[EbookModuleInput]) -> None:
    if not modules:
        raise ValueError("Debes agregar al menos un módulo.")
    if len(modules) > 20:
        raise ValueError("No se permiten más de 20 módulos.")

    active_modules = [module for module in modules if module.is_active]
    if not active_modules:
        raise ValueError("Debe haber al menos un módulo activo.")

    if total_pages < len(active_modules):
        raise ValueError("La cantidad de páginas debe ser igual o mayor a la cantidad de módulos")

    titles: set[str] = set()
    for module in active_modules:
        if not module.title:
            raise ValueError("Los módulos activos deben tener título.")
        if module.title in titles:
            raise ValueError("No se permiten títulos duplicados exactos.")
        titles.add(module.title)

    assigned = sum(module.target_pages or 0 for module in active_modules)
    unassigned_count = sum(1 for module in active_modules if module.target_pages is None)

    if unassigned_count == 0 and assigned != total_pages:
        raise ValueError(f"La suma de páginas por módulo debe ser exactamente {total_pages}.")
    if unassigned_count > 0 and assigned + unassigned_count > total_pages:
        raise ValueError(f"La suma de páginas por módulo debe ser exactamente {total_pages}.")


class EbookCreateRequest(BaseModel):
    topic: str = Field(min_length=5, max_length=160)
    module_mode: ModuleMode
    ebook_type: EbookType = EbookType.standard
    total_content_pages: int = Field(ge=5, le=300)
    modules: list[EbookModuleInput] = Field(min_length=1, max_length=20)

    @field_validator("topic")
    @classmethod
    def validate_topic_value(cls, value: str) -> str:
        return validate_topic(value)

    @model_validator(mode="after")
    def validate_modules(self) -> "EbookCreateRequest":
        validate_module_collection(self.total_content_pages, self.modules)
        return self


class EbookModulesUpdateRequest(BaseModel):
    total_content_pages: int = Field(ge=5, le=300)
    modules: list[EbookModuleInput] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_modules(self) -> "EbookModulesUpdateRequest":
        validate_module_collection(self.total_content_pages, self.modules)
        return self


class EbookCreateResponse(BaseModel):
    ebook_id: str
    status: EbookStatus


class EbookListItem(BaseModel):
    id: str
    topic: str
    title: Optional[str]
    status: EbookStatus
    ebook_type: EbookType
    total_content_pages: int
    active_modules: int
    created_at: datetime


class EbookListResponse(BaseModel):
    items: list[EbookListItem]


class EbookDetailModule(BaseModel):
    id: str
    position: int
    title: str
    objective: Optional[str]
    is_active: bool
    target_pages: int


class EbookDetailPage(BaseModel):
    id: str
    module_id: str
    page_number: int
    module_page_number: int
    title: str
    body_markdown: str


class EbookDetailResponse(BaseModel):
    ebook: dict
    modules: list[EbookDetailModule]
    pages: list[EbookDetailPage]
    exports: dict[str, Optional[str]]
