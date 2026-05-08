"""
Behaviour snapshot for the query-filter parser — the engine consumed by the
top-violation grandfathered import (`mealie.repos.repository_generic ->
mealie.services.query_filter.builder`, see docs/architecture/layering-analysis.md).
The cure (step 1.7) relocates `query_filter` from `services` to `pkgs`; this test
must remain green throughout — no `__repr__` change, no error-message change.

If a diff surfaces during the cure, STOP — the refactor changed behaviour.
"""

from __future__ import annotations

import pytest

from mealie.services.query_filter.builder import QueryFilterBuilder


@pytest.mark.parametrize(
    ("label", "filter_string"),
    [
        ("happy", 'recipe_servings = "4 servings"'),
        ("alt-logical-and", 'recipe_servings = "4 servings" AND name LIKE "Pizza"'),
    ],
    ids=lambda x: x if isinstance(x, str) and x in {"happy", "alt-logical-and"} else "_",
)
def test_query_filter_valid_repr(label: str, filter_string: str, snapshot):
    """Valid filter strings parse and stringify deterministically."""
    builder = QueryFilterBuilder(filter_string)
    assert repr(builder) == snapshot


@pytest.mark.parametrize(
    ("label", "filter_string"),
    [
        ("error-unbalanced-parens", "((name = test"),
    ],
    ids=lambda x: x if isinstance(x, str) and x.startswith("error") else "_",
)
def test_query_filter_invalid_raises(label: str, filter_string: str, snapshot):
    """Malformed filter strings raise ValueError with a stable message."""
    with pytest.raises(ValueError) as excinfo:
        QueryFilterBuilder(filter_string)
    assert str(excinfo.value) == snapshot
