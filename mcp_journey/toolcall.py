"""Helpers for calling MCP tools through logical operation names and parsing the results."""
from __future__ import annotations

import json
from typing import Any


def render(template: Any, values: dict[str, Any]) -> Any:
    """Fill {placeholders} in a JSON-like template. A string that is exactly '{x}' keeps the value's type."""
    if isinstance(template, str):
        if template.startswith("{") and template.endswith("}") and template[1:-1] in values:
            return values[template[1:-1]]
        try:
            return template.format(**values)
        except (KeyError, IndexError):
            return template
    if isinstance(template, dict):
        return {k: render(v, values) for k, v in template.items()}
    if isinstance(template, list):
        return [render(v, values) for v in template]
    return template


def parse_result(result: Any) -> tuple[bool, Any, str]:
    """Return (ok, parsed JSON or text, raw text) from an MCP CallToolResult."""
    parts = [getattr(c, "text", "") for c in getattr(result, "content", []) or []]
    raw = "\n".join(p for p in parts if p)
    try:
        data: Any = json.loads(raw)
    except ValueError:
        data = raw
    return (not getattr(result, "isError", False)), data, raw


def pick(payload: Any, keys: list[str]) -> Any:
    """Depth-first search for the first value under any of the keys."""
    if isinstance(payload, dict):
        for key in keys:
            if key in payload and payload[key] not in (None, ""):
                return payload[key]
        for value in payload.values():
            hit = pick(value, keys)
            if hit is not None:
                return hit
    elif isinstance(payload, list):
        for value in payload:
            hit = pick(value, keys)
            if hit is not None:
                return hit
    return None
