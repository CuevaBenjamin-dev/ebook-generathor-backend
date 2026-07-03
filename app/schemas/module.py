from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class EbookModuleInput(BaseModel):
    position: int = Field(ge=1)
    title: str = Field(default="", max_length=90)
    objective: Optional[str] = Field(default=None, max_length=500)
    is_active: bool = True
    target_pages: Optional[int] = Field(default=None, ge=1)

    @field_validator("title")
    @classmethod
    def trim_title(cls, value: str) -> str:
        return value.strip()

    @field_validator("objective")
    @classmethod
    def trim_objective(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ProposedModule(BaseModel):
    position: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=90)
    objective: str = Field(min_length=1, max_length=500)
    target_pages: int = Field(ge=1)
    subtopics: list[str] = Field(default_factory=list)

    @field_validator("title", "objective")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El texto no puede estar vacío.")
        return value


class ProposeModulesRequest(BaseModel):
    topic: str = Field(min_length=5, max_length=160)
    module_count: int = Field(ge=1, le=20)
    total_content_pages: int = Field(ge=5, le=300)
    audience: str = Field(default="principiantes", max_length=120)
    tone: str = Field(default="educativo y claro", max_length=120)

    @field_validator("topic", "audience", "tone")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_pages_vs_modules(self) -> "ProposeModulesRequest":
        if self.total_content_pages < self.module_count:
            raise ValueError("La cantidad de páginas debe ser igual o mayor a la cantidad de módulos")
        return self


class ProposeModulesResponse(BaseModel):
    modules: list[ProposedModule]
    total_pages_assigned: int

