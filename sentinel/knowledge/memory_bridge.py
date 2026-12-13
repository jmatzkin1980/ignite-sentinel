"""H29b R2 (R-8): the current pieces rendered into ``ba_memory`` so ``/retrieve`` and the context packs find them.

Pattern of ``decision_memory.index_change_decisions``: one small markdown document per piece, artifact id
``KB-<piece_id>``, artifact type ``kb_<kind>`` (``kb_term``, ``kb_decision``...), the typed fields in ``metadata`` and
``trace_ids = [piece_id, *source_ids]``. A default ``retrieve`` does not serve them (they restate what the sources
carry and would reorder the chunks specs and backlog read); a query by artifact type or trace id does. Only ``current`` pieces are rendered; a piece that stopped being current is
forgotten from memory (its history stays in the ledger, the authority). Memory is a rebuildable index, never the
authority of a piece.
"""
from __future__ import annotations

from typing import Any

from ..core import layout
from ..core.paths import workspace_path
from ..memory import KB_ARTIFACT_PREFIX as TYPE_PREFIX, ContextBroker
from . import pieces

ARTIFACT_PREFIX = "KB-"
_LENS_DOMAIN = {"interactions": "product", "design": "design", "technical": "technical", "business": "business"}


def artifact_id(piece_id: str) -> str:
    return f"{ARTIFACT_PREFIX}{piece_id}"


def render_piece(row: dict[str, Any]) -> str:
    """The document memory indexes: the statement, what it is, the names it answers to and the words it cites."""
    lines = [f"# {row.get('title') or row['piece_id']}", "", str(row.get("narrative") or "")]
    lines += ["", f"- {row['kind']} ({row['lens']}), {row['certainty']}"]
    names = [*row.get("entity_keys", []), *row.get("aliases", [])]
    if names:
        lines.append(f"- names: {', '.join(dict.fromkeys(str(n) for n in names))}")
    for key, value in sorted((row.get("attrs") or {}).items()):
        lines.append(f"- {key}: {value}")
    for cite in row.get("citations", []):
        if not cite.get("quote"):
            continue
        where = str(cite.get("source_id") or cite.get("path") or "")
        if where and cite.get("line_start"):
            where += f":{cite['line_start']}"
        words = f"≈ {cite['quote']}" if cite.get("match") == "normalized" else f"«{cite['quote']}»"
        lines.append(f"- cites {where + ' ' if where else ''}{words}")
    return "\n".join(lines) + "\n"


def index_pieces(project_id: str, broker: ContextBroker, full: bool = False) -> dict[str, list[str]]:
    """Render the current pieces of the ledger into memory and forget the ``KB-`` documents that no longer stand."""
    ledger = pieces.load_ledger(project_id)
    ledger_path = layout.artifact_path(workspace_path(project_id), "kb_pieces_json")
    indexed: list[str] = []
    skipped: list[str] = []
    wanted: set[str] = set()
    with broker.deferred_saves():
        for row in ledger.get("pieces", []):
            if row.get("status") != "current":
                continue
            doc_id = artifact_id(row["piece_id"])
            wanted.add(doc_id)
            sources = [str(c["source_id"]) for c in row.get("citations", []) if c.get("source_id")]
            scope = row.get("scope") or {}
            done = broker.index_artifact(
                doc_id, f"{TYPE_PREFIX}{row['kind']}", ledger_path, render_piece(row),
                domain=_LENS_DOMAIN.get(row["lens"], "business"),
                trace_ids=list(dict.fromkeys([row["piece_id"], *sources])), title=row.get("title") or row["piece_id"],
                metadata={"piece_id": row["piece_id"], "kind": row["kind"], "status": row["status"],
                          "certainty": row["certainty"], "change_id": scope.get("change_id"),
                          "client_id": scope.get("client_id")},
                skip_unchanged=not full,
                provenance={"change_id": scope.get("change_id"), "source_id": sources[0] if sources else None})
            (indexed if done else skipped).append(doc_id)
        stale = {str(a["artifact_id"]) for a in broker.data.get("artifacts", [])
                 if str(a["artifact_id"]).startswith(ARTIFACT_PREFIX) and a["artifact_id"] not in wanted}
        removed = broker.forget_artifacts(stale) if stale else []
    return {"indexed": indexed, "skipped": skipped, "removed": removed}
