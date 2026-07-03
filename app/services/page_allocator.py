from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel


T = TypeVar("T")


def _get_value(item: Any, field_name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(field_name, default)
    return getattr(item, field_name, default)


def _copy_with(item: T, **changes: Any) -> T:
    if isinstance(item, BaseModel):
        return item.model_copy(update=changes)  # type: ignore[return-value]
    if isinstance(item, dict):
        updated = dict(item)
        updated.update(changes)
        return updated  # type: ignore[return-value]

    clone = item
    for key, value in changes.items():
        setattr(clone, key, value)
    return clone


def allocate_pages(total_pages: int, active_modules: list[T]) -> list[T]:
    if total_pages < 1:
        raise ValueError("La cantidad total de páginas debe ser mayor a cero.")
    if not active_modules:
        raise ValueError("Debe haber al menos un módulo activo.")
    if total_pages < len(active_modules):
        raise ValueError("La cantidad de páginas debe ser igual o mayor a la cantidad de módulos")

    assigned = 0
    unassigned_indexes: list[int] = []

    for index, module in enumerate(active_modules):
        target_pages = _get_value(module, "target_pages")
        if target_pages is None:
            unassigned_indexes.append(index)
            continue
        if int(target_pages) < 1:
            raise ValueError("Ningún módulo activo puede tener menos de 1 página.")
        assigned += int(target_pages)

    if not unassigned_indexes:
        if assigned != total_pages:
            raise ValueError(f"La suma de páginas por módulo debe ser exactamente {total_pages}.")
        return [_copy_with(module, target_pages=int(_get_value(module, "target_pages"))) for module in active_modules]

    remaining = total_pages - assigned
    if remaining < len(unassigned_indexes):
        raise ValueError(f"La suma de páginas por módulo debe ser exactamente {total_pages}.")

    base_pages = remaining // len(unassigned_indexes)
    extra_pages = remaining % len(unassigned_indexes)
    allocated = list(active_modules)

    for order, module_index in enumerate(unassigned_indexes):
        target_pages = base_pages + (1 if order < extra_pages else 0)
        allocated[module_index] = _copy_with(allocated[module_index], target_pages=target_pages)

    final_total = sum(int(_get_value(module, "target_pages")) for module in allocated)
    if final_total != total_pages:
        raise ValueError(f"La suma de páginas por módulo debe ser exactamente {total_pages}.")

    return allocated

