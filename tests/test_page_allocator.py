import pytest

from app.services.page_allocator import allocate_pages


def test_allocate_pages_even_distribution_with_remainder():
    modules = [
        {"title": "Modulo 1", "target_pages": None},
        {"title": "Modulo 2", "target_pages": None},
        {"title": "Modulo 3", "target_pages": None},
    ]

    result = allocate_pages(10, modules)

    assert [module["target_pages"] for module in result] == [4, 3, 3]
    assert sum(module["target_pages"] for module in result) == 10


def test_allocate_pages_respects_manual_assignments():
    modules = [
        {"title": "Modulo 1", "target_pages": 5},
        {"title": "Modulo 2", "target_pages": None},
        {"title": "Modulo 3", "target_pages": None},
    ]

    result = allocate_pages(10, modules)

    assert [module["target_pages"] for module in result] == [5, 3, 2]


def test_allocate_pages_fails_when_pages_less_than_modules():
    modules = [
        {"title": "Modulo 1", "target_pages": None},
        {"title": "Modulo 2", "target_pages": None},
        {"title": "Modulo 3", "target_pages": None},
    ]

    with pytest.raises(ValueError):
        allocate_pages(2, modules)


def test_allocate_pages_requires_exact_sum_when_all_assigned():
    modules = [
        {"title": "Modulo 1", "target_pages": 2},
        {"title": "Modulo 2", "target_pages": 2},
    ]

    with pytest.raises(ValueError):
        allocate_pages(5, modules)

