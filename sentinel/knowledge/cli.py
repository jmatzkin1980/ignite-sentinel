"""H29b R2: the read-only ``/knowledge`` command (--list, --show, --history, --search) over the pieces ledger.

It never builds the ledger: a project without one (a 0.56 workspace, or before the first ``/reindex``) answers
empty with the next step. Search and one-piece lookups are ``knowledge.search``; the list reuses its filters.
"""
from __future__ import annotations

from typing import Any

from ..errors import InputError
from . import pieces, search
from .search import KBQuery

LIST_FORMATS = ("concise", "detailed")


def _query(args: Any, text: str = "") -> KBQuery:
    statuses = tuple(args.status or ())
    return KBQuery(
        query=text,
        kinds=tuple(args.kind or ()),
        lenses=tuple(args.lens or ()),
        statuses=statuses or search.DEFAULT_STATUSES,
        entity=args.entity or "",
        change_id=args.change or "",
        source_id=args.source or "",
        as_of=args.as_of or "",
        include_history=bool(args.include_history),
        limit=max(int(args.limit), 0),
        response_format=args.format or "concise",
    )


def _empty(project_id: str, ledger: dict[str, Any]) -> bool:
    return not ledger.get("pieces") and not ledger.get("history")


def _concise(row: dict[str, Any]) -> dict[str, Any]:
    return {"piece_id": row["piece_id"], "kind": row["kind"], "lens": row.get("lens"), "status": row["status"],
            "certainty": row.get("certainty"), "title": row.get("title"), "snippet": search.snippet(row)}


def run_knowledge(args: Any) -> dict[str, Any]:
    project_id = args.project_id
    ledger = pieces.load_ledger(project_id)
    if _empty(project_id, ledger) and not args.search:
        return {"project_id": project_id, "pieces": [], "next_step": f"/reindex {project_id}"}
    if args.show:
        found = search.get_piece(project_id, args.show, as_of=args.as_of or "", expand=int(args.expand or 0))
        if found is None:
            raise InputError(f"unknown piece {args.show!r} in project {project_id}" + (f" as of {args.as_of}" if args.as_of else ""),
                             next_step=f"/knowledge {project_id} --list")
        return {"project_id": project_id, **found}
    if args.history:
        versions = search.piece_history(project_id, args.history)
        if not versions:
            raise InputError(f"unknown piece {args.history!r} in project {project_id}", next_step=f"/knowledge {project_id} --list")
        return {"project_id": project_id, "piece_id": args.history, "versions": versions}
    if args.search:
        if _empty(project_id, ledger):
            return {"project_id": project_id, "evidence": "none", "coverage": {}, "hits": [],
                    "next_step": f"/reindex {project_id}"}
        return {"project_id": project_id, **search.search(project_id, _query(args, args.search))}
    q = _query(args)
    rows, _ = search._filtered(project_id, q, ledger, "json")
    rows = sorted(rows, key=lambda r: (r["piece_id"], -int(r.get("version") or 0)))
    total = len(rows)
    rows = rows[: q.limit] if q.limit else rows
    shown = rows if q.response_format == "detailed" else [_concise(r) for r in rows]
    return {"project_id": project_id, "total": total, "pieces": shown}
