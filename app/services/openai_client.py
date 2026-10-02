from __future__ import annotations

import json
from typing import Any

from openai import OpenAI, OpenAIError
from pydantic import BaseModel, Field, ValidationError, model_validator

from app.config import settings
from app.schemas.module import ProposeModulesResponse, ProposedModule
from app.services.page_allocator import allocate_pages
from app.services.research_service import ResearchContext, research_context_from_raw
from app.utils.errors import OpenAIConfigurationError, UserFacingError


MODULES_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "modules": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "position": {"type": "integer"},
                    "title": {"type": "string"},
                    "objective": {"type": "string"},
                    "target_pages": {"type": "integer"},
                    "subtopics": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["position", "title", "objective", "target_pages", "subtopics"],
                "additionalProperties": False,
            },
        },
        "total_pages_assigned": {"type": "integer"},
    },
    "required": ["modules", "total_pages_assigned"],
    "additionalProperties": False,
}


PAGES_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "module_title": {"type": "string"},
        "pages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "module_page_number": {"type": "integer"},
                    "title": {"type": "string"},
                    "body_markdown": {"type": "string"},
                },
                "required": ["module_page_number", "title", "body_markdown"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["module_title", "pages"],
    "additionalProperties": False,
}


class GeneratedPage(BaseModel):
    module_page_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=140)
    body_markdown: str = Field(min_length=20)


class GeneratedModulePages(BaseModel):
    module_title: str
    pages: list[GeneratedPage]

    @model_validator(mode="after")
    def validate_unique_page_numbers(self) -> "GeneratedModulePages":
        numbers = [page.module_page_number for page in self.pages]
        if len(numbers) != len(set(numbers)):
            raise ValueError("Las páginas generadas tienen números duplicados.")
        return self


def _require_configured() -> None:
    if not settings.ready_for_openai:
        raise OpenAIConfigurationError()


def _client() -> OpenAI:
    _require_configured()
    return OpenAI(api_key=settings.openai_api_key)


def _extract_json_from_text(text: str) -> dict[str, Any] | str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.removeprefix("json").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
    return text


def _chat_json(prompt: str, schema: dict[str, Any], schema_name: str) -> dict[str, Any]:
    try:
        response = _client().chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": "Responde exclusivamente JSON válido."},
                {"role": "user", "content": prompt},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "schema": schema,
                    "strict": True,
                },
            },
        )
    except OpenAIConfigurationError:
        raise
    except OpenAIError as exc:
        raise UserFacingError("No se pudo conectar con OpenAI. Intenta nuevamente.", status_code=502) from exc

    content = response.choices[0].message.content or "{}"
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise UserFacingError("OpenAI devolvió una estructura inválida. Intenta nuevamente.", status_code=502) from exc


def _normalize_modules(payload: dict[str, Any], module_count: int, total_content_pages: int) -> ProposeModulesResponse:
    modules = [ProposedModule.model_validate(item) for item in payload.get("modules", [])]
    if len(modules) != module_count:
        raise ValueError("La cantidad de módulos devuelta no coincide.")

    modules = sorted(modules, key=lambda item: item.position)
    normalized_input = [
        {
            "position": index + 1,
            "title": module.title.strip(),
            "objective": module.objective.strip(),
            "target_pages": module.target_pages,
            "subtopics": module.subtopics,
        }
        for index, module in enumerate(modules)
    ]
    allocated = allocate_pages(total_content_pages, normalized_input)
    normalized_modules = [ProposedModule.model_validate(item) for item in allocated]
    return ProposeModulesResponse(modules=normalized_modules, total_pages_assigned=total_content_pages)


def propose_modules(
    *,
    topic: str,
    module_count: int,
    total_content_pages: int,
    audience: str,
    tone: str,
) -> ProposeModulesResponse:
    prompt = f"""
Eres un arquitecto experto de ebooks educativos.
Tu tarea es crear una estructura modular para un ebook.

Tema: {topic}
Cantidad exacta de módulos: {module_count}
Cantidad exacta de páginas de contenido: {total_content_pages}
Audiencia: {audience}
Tono: {tone}

Reglas obligatorias:
- Devuelve exactamente {module_count} módulos.
- La suma de target_pages debe ser exactamente {total_content_pages}.
- Cada módulo debe tener mínimo 1 página.
- Los títulos deben ser claros, progresivos y no repetidos.
- Ordena los módulos de lo introductorio a lo avanzado.
- Cada objetivo debe indicar qué habilidad concreta desarrollará el lector.
- Incluye subtopics accionables, ejemplos, ejercicios o casos prácticos.
- No incluyas portada, índice ni cierre en target_pages.
- Responde solo en el JSON solicitado.
"""
    last_error: Exception | None = None
    for _ in range(2):
        try:
            raw_payload = _chat_json(prompt, MODULES_JSON_SCHEMA, "ebook_modules")
            return _normalize_modules(raw_payload, module_count, total_content_pages)
        except UserFacingError as exc:
            if exc.status_code == 400:
                raise
            last_error = exc
            prompt += "\nCorrige la respuesta anterior: debe cumplir exactamente el esquema y la suma de páginas."
        except (ValidationError, ValueError) as exc:
            last_error = exc
            prompt += "\nCorrige la respuesta anterior: debe cumplir exactamente el esquema y la suma de páginas."

    raise UserFacingError("No se pudo generar una estructura válida de módulos. Intenta nuevamente.", status_code=502) from last_error


def repair_invalid_structure(payload: dict[str, Any], expected_schema: str) -> dict[str, Any]:
    prompt = f"""
Corrige el siguiente JSON para que cumpla exactamente este esquema: {expected_schema}

JSON a corregir:
{json.dumps(payload, ensure_ascii=False)}

Responde solo JSON válido.
"""
    schema = MODULES_JSON_SCHEMA if expected_schema == "modules" else PAGES_JSON_SCHEMA
    return _chat_json(prompt, schema, f"repair_{expected_schema}")


def generate_module_pages(
    *,
    topic: str,
    module_title: str,
    module_objective: str | None,
    target_pages: int,
    research_context: ResearchContext | None = None,
    audience: str = "principiantes",
    tone: str = "educativo y claro",
) -> GeneratedModulePages:
    research_text = research_context.to_prompt_context() if research_context else "Sin investigación web disponible."
    prompt = f"""
Eres un diseñador instruccional y escritor profesional de ebooks educativos.
Debes escribir contenido original, didáctico, claro, útil y orientado a aprendizaje real.

Tema general del ebook: {topic}
Título del módulo: {module_title}
Objetivo del módulo: {module_objective or "No especificado"}
Páginas exactas a generar para este módulo: {target_pages}
Audiencia: {audience}
Tono: {tone}

Contexto investigado con fuentes:
{research_text}

Reglas obligatorias:
- Genera exactamente {target_pages} páginas.
- Cada página debe tener title y body_markdown.
- El contenido debe estar en español.
- Cada página debe sentirse como una página educativa completa, no como un resumen breve.
- Extensión objetivo por página: 380 a 560 palabras para que quepa en una página PDF real sin quedar vacía.
- Usa lenguaje claro, ejemplos concretos, analogías breves, pasos aplicables y estructura escaneable.
- Incluye al menos una interacción educativa por página: actividad, mini caso, pregunta de reflexión, checklist, ejercicio guiado o autoevaluación.
- Cuando uses datos actuales o afirmaciones dependientes del contexto reciente, apóyate en el contexto investigado y usa marcadores [F1], [F2], etc. si corresponde.
- Si una afirmación no está respaldada por fuentes, explícala como principio general y no como dato específico.
- No repitas texto entre páginas.
- No inventes citas, fuentes ni estadísticas específicas si no están verificadas.
- No incluyas portada, índice ni cierre.
- No incluyas números de página dentro del texto.
- No termines una página con una sola frase decorativa; cada página debe aportar valor práctico.
- Responde solo en el JSON solicitado.
"""
    last_error: Exception | None = None
    for _ in range(2):
        try:
            payload = _chat_json(prompt, PAGES_JSON_SCHEMA, "ebook_module_pages")
            parsed = GeneratedModulePages.model_validate(payload)
            if len(parsed.pages) != target_pages:
                raise ValueError("La cantidad de páginas generadas no coincide.")
            return parsed
        except UserFacingError as exc:
            if exc.status_code == 400:
                raise
            last_error = exc
            prompt += "\nCorrige la respuesta anterior: debe devolver exactamente la cantidad de páginas solicitada."
        except (ValidationError, ValueError) as exc:
            last_error = exc
            prompt += "\nCorrige la respuesta anterior: debe devolver exactamente la cantidad de páginas solicitada."

    raise UserFacingError("No se pudo generar el contenido del módulo. Intenta nuevamente.", status_code=502) from last_error


def research_topic(
    *,
    topic: str,
    module_titles: list[str],
    audience: str = "principiantes",
    tone: str = "educativo y claro",
) -> ResearchContext:
    if not settings.web_research_enabled:
        return ResearchContext(topic=topic, summary="Investigación web desactivada por configuración.")
    if not settings.openai_configured or not settings.research_model_configured:
        raise OpenAIConfigurationError()

    model = settings.openai_research_model or settings.openai_model
    prompt = f"""
Investiga en la web información actual y confiable para crear un ebook educativo en español.

Tema: {topic}
Módulos: {", ".join(module_titles)}
Audiencia: {audience}
Tono: {tone}

Prioriza fuentes primarias, educativas, institucionales, documentación oficial, organismos reconocidos o publicaciones especializadas.
Evita blogs de baja calidad, contenido promocional y fuentes sin autoría clara.

Devuelve solo JSON válido con esta forma:
{{
  "summary": "síntesis de 120 a 180 palabras",
  "key_points": ["8 a 12 puntos prácticos, actuales y verificables"],
  "sources": [
    {{"title": "Nombre de la fuente", "url": "https://...", "note": "qué aporta esta fuente"}}
  ]
}}

Reglas:
- Incluye entre 4 y 8 fuentes si hay fuentes relevantes.
- No inventes URLs.
- No incluyas markdown fuera del JSON.
"""
    try:
        response = _client().responses.create(
            model=model,
            tools=[{"type": "web_search", "search_context_size": "medium"}],
            tool_choice="required",
            input=prompt,
        )
    except OpenAIConfigurationError:
        raise
    except OpenAIError as exc:
        raise UserFacingError(
            "No se pudo realizar la investigación web. Verifica que el modelo soporte web_search en Responses API.",
            status_code=502,
        ) from exc

    raw_text = getattr(response, "output_text", "") or ""
    payload = _extract_json_from_text(raw_text)
    return research_context_from_raw(topic, payload)
