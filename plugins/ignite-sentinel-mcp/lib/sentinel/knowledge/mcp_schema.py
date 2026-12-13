"""H29b R4: the output schemas of the MCP knowledge tools and the shape of a resource link.

The tools return the envelope every Sentinel MCP tool uses (``exit_code`` plus ``output``); a failure raises
(``failing_tools_raise``), so a result that reaches the client always carries ``output``. The schemas are plain
JSON Schema (draft 2020-12 subset) so a client can validate without a library.
"""
from __future__ import annotations

from typing import Any

from . import registry
from .search import _uri_id

KB_CORE_MAX_CHARS = 4000
EVIDENCE_LEVELS = ("none", "weak", "present")
RESPONSE_FORMATS = ("concise", "detailed")

_STR = {"type": "string"}
_NULLABLE_STR = {"type": ["string", "null"]}

RESOURCE_LINK: dict[str, Any] = {
    "type": "object",
    "required": ["type", "uri", "name", "mimeType"],
    "properties": {"type": {"enum": ["resource_link"]}, "uri": _STR, "name": _STR, "mimeType": _STR},
}

_HIT: dict[str, Any] = {
    "type": "object",
    "required": ["piece_id", "title", "kind", "status", "certainty", "score", "snippet", "why_retrieved", "resource_link"],
    "properties": {
        "piece_id": _STR, "title": _STR, "kind": {"enum": list(registry.KINDS)},
        "status": {"enum": list(registry.STATUSES)}, "certainty": {"enum": list(registry.CERTAINTIES)},
        "score": {"type": "number"}, "version": {"type": ["integer", "null"]}, "snippet": _STR,
        "why_retrieved": _STR, "resource_link": RESOURCE_LINK, "superseded_by": _NULLABLE_STR, "gap_id": _STR,
    },
}

_PIECE: dict[str, Any] = {
    "type": "object",
    "required": ["piece_id", "kind", "status", "certainty", "title", "resource_link"],
    "properties": {
        "piece_id": _STR, "kind": {"enum": list(registry.KINDS)}, "lens": _STR,
        "status": {"enum": list(registry.STATUSES)}, "certainty": {"enum": list(registry.CERTAINTIES)},
        "title": _STR, "snippet": _STR, "version": {"type": ["integer", "null"]}, "resource_link": RESOURCE_LINK,
        "narrative": _STR, "attrs": {"type": "object"}, "citations": {"type": "array"}, "links": {"type": "array"},
    },
}


def _envelope(output: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "required": ["exit_code", "output"],
            "properties": {"exit_code": {"type": "integer"}, "output": output}}


KB_OUTPUT_SCHEMAS: dict[str, dict[str, Any]] = {
    "kb_search": _envelope({
        "type": "object", "required": ["evidence", "coverage", "backend", "hits"],
        "properties": {
            "evidence": {"enum": list(EVIDENCE_LEVELS)}, "coverage": {"type": "object"}, "backend": _STR,
            "hits": {"type": "array", "items": _HIT}, "degraded_reason": _STR,
        },
    }),
    "kb_get": _envelope({
        "type": "object", "required": ["project_id", "piece", "neighbors"],
        "properties": {
            "project_id": _STR, "piece": _PIECE,
            "neighbors": {"type": "array", "items": {
                "type": "object", "required": ["piece_id", "rel", "hops", "resource_link"],
                "properties": {"piece_id": _STR, "rel": _STR, "hops": {"type": "integer"},
                               "resource_link": RESOURCE_LINK}}},
        },
    }),
    "kb_history": _envelope({
        "type": "object", "required": ["project_id", "piece_id", "versions"],
        "properties": {
            "project_id": _STR, "piece_id": _STR,
            "versions": {"type": "array", "items": {
                "type": "object", "required": ["piece_id", "version", "status", "resource_link"],
                "properties": {"piece_id": _STR, "version": {"type": ["integer", "null"]},
                               "status": {"enum": list(registry.STATUSES)}, "status_reason": _NULLABLE_STR,
                               "title": _STR, "narrative": _STR, "recorded_at": _NULLABLE_STR,
                               "retracted_at": _NULLABLE_STR, "superseded_by": _NULLABLE_STR,
                               "resource_link": RESOURCE_LINK}}},
        },
    }),
}


def piece_uri(project_id: str, piece_id: str) -> str:
    return f"sentinel://{project_id}/piece/{_uri_id(piece_id)}"


def resource_link(project_id: str, piece_id: str, name: str = "") -> dict[str, str]:
    return {"type": "resource_link", "uri": piece_uri(project_id, piece_id), "name": name or piece_id,
            "mimeType": "application/json"}
