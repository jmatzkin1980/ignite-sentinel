"""H29b R4: pointer-only knowledge-base hits for the retrieval-plan sections of the generation contexts.

A plan section that declares ``kb: {kinds, limit}`` gets, next to its chunk ``results``, ``kb: {evidence, hits}``. A hit
is a pointer (``piece_id``, ``title``, ``kind``, ``status``, ``snippet``, ``resource_link``): the agent reads the piece
with ``kb_get`` / the resource link; the pack never carries the piece itself. The hits are added after the chunk budget
passes, so the existing chunk budgets do not move. A project without a pieces ledger gets no ``kb`` key at all.
"""
from __future__ import annotations

from typing import Any

from ..retrieval_plans import compose_plan_query, select_source_context
from . import pieces, search

POINTER_FIELDS = ("piece_id", "title", "kind", "status", "snippet", "resource_link")


def kb_section(project_id: str, retrieval: dict[str, Any], source_context: str = "") -> dict[str, Any] | None:
    """``{evidence, hits}`` for one normalized plan section, or None (no ``kb`` declared, no pieces, or the KB failed)."""
    spec = retrieval.get("kb")
    if not isinstance(spec, dict) or not spec.get("kinds"):
        return None
    try:
        if not pieces.load_ledger(project_id).get("pieces"):
            return None
        found = search.search(project_id, search.KBQuery(
            compose_plan_query(retrieval, source_context), kinds=tuple(spec["kinds"]), limit=int(spec.get("limit", 3))))
    except Exception:  # noqa: BLE001 - the KB is derived help; generation never fails because of it
        return None
    return {"evidence": found["evidence"], "hits": [{k: hit.get(k) for k in POINTER_FIELDS} for hit in found["hits"]]}


def attach_kb(project_id: str, sections: dict[str, Any], plan: dict[str, Any], source_documents: dict[str, str] | None = None) -> None:
    """Add ``kb`` to each pack section whose plan section declares one (in place)."""
    for name, retrieval in plan.get("sections", {}).items():
        block = kb_section(project_id, retrieval, select_source_context(source_documents or {}, retrieval)) if name in sections else None
        if block is not None:
            sections[name]["kb"] = block
