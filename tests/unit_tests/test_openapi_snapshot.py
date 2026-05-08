"""
OpenAPI boundary snapshot — pins the entire /openapi.json so a pure structural
refactor cannot move any byte of the public API contract. See step 1.6a of
mealie-two-parts.md.

If this snapshot diff appears, the refactor changed observable behaviour;
investigate before considering --snapshot-update.

Mask: `default` values on `format: date-time` fields are masked because at least
one schema (mealie/schema/recipe/recipe_timeline_events.py:43, `timestamp:
datetime = datetime.now(UTC)`) evaluates the default at module import time, so
the OpenAPI dump is non-deterministic across boots. The snapshot still pins the
field's existence, type, and format — only the live timestamp string is
masked.
"""

from typing import Any

from fastapi.testclient import TestClient


def _normalise(spec: dict[str, Any]) -> dict[str, Any]:
    """Strip the known non-determinism out of the OpenAPI dump.

    1. `default` on date-time fields — set at module import time
       (mealie/schema/recipe/recipe_timeline_events.py:43,
       mealie/schema/reports/reports.py:30). Pins the field exists, type,
       format; masks the live timestamp.
    2. `tags` order on path operations — `list(set(route.tags))` at
       mealie/app.py:162-164 has non-deterministic iteration order.
       Sort to make the snapshot stable. (Tracked as
       docs/architecture/open-questions.md §3 row 12.)
    """
    # Schema-level: mask date-time defaults
    for schema in spec.get("components", {}).get("schemas", {}).values():
        for prop in schema.get("properties", {}).values():
            if isinstance(prop, dict) and prop.get("format") == "date-time" and "default" in prop:
                prop["default"] = "<masked-non-deterministic-default>"
    # Path-level: sort tags
    for path_item in spec.get("paths", {}).values():
        for op in path_item.values():
            if isinstance(op, dict) and isinstance(op.get("tags"), list):
                op["tags"] = sorted(op["tags"])
    return spec


def test_openapi_unchanged(api_client: TestClient, snapshot):
    response = api_client.get("/openapi.json")
    assert response.status_code == 200
    assert _normalise(response.json()) == snapshot
