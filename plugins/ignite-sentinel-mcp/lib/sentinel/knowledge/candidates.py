"""H29b R4: ask the knowledge base before asking the client (generalizes ``prior_decisions.find_prior_decision``).

When a gap is opened the question is looked up in the pieces ledger once. The lookup is recorded in a side file (layout
key ``kb_candidates``, one per project and one per change) for every gap, also when the KB has nothing (``evidence`` none
or weak, ``pieces`` empty): that record is the "KB lookup was made" that the health gate reads. A *candidate* exists only
when the search says ``evidence == "present"`` and the piece is ``current`` and ``confirmed``. A candidate never closes,
pre-decides or re-ranks a gap (R-9): the gap stays OPEN and the interview lists it for the BA to confirm (R-10).
"""
from __future__ import annotations

import sys

from pathlib import Path
from typing import Any

from ..core import layout
from ..core.io import read_json, write_json
from ..core.paths import workspace_path
from ..core.time import utc_now
from . import pieces, search

MAX_CANDIDATES = 3
SEARCH_LIMIT = 50  # wide enough that the change-scope filter below does not starve the candidates
# gap lens -> piece lens (the pieces' four lenses); an unknown lens searches every piece lens
_PIECE_LENS = {"business": "business", "product": "business", "compliance": "business", "quality": "business",
               "design": "design", "frontend": "design",
               "technical": "technical", "technology": "technical", "backend": "technical", "delivery": "technical"}
INTERACTIONS = "interactions"  # decisions and commitments answer across lenses: a lens filter never hides them


def lens_for_gap_lens(lens: str) -> str | None:
    """The piece lens of a gap lens, or None (no lens filter) when the gap lens is not known."""
    return _PIECE_LENS.get(str(lens or "").strip("`").strip().lower())


def candidates_path(base: Path, change_id: str | None) -> Path | None:
    """The side file of the project or of a change; None for a 0.5x workspace (the key has no legacy form)."""
    try:
        return layout.artifact_path(base, "kb_candidates", **({"change": change_id} if change_id else {}))
    except layout.LayoutError:
        return None


def load_lookups(base: Path, change_id: str | None = None) -> dict[str, dict[str, Any]]:
    path = candidates_path(base, change_id)
    data = read_json(path, {}) if path is not None else {}
    return {str(k): v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def _query_text(gap: dict) -> str:
    return " ".join(str(gap.get(key) or "").strip() for key in ("description", "question") if str(gap.get(key) or "").strip())


def kb_candidates_for_gap(project_id: str, gap: dict, change_id: str | None = None) -> dict[str, Any]:
    """One lookup: ``{gap_id, query, evidence, pieces, snippets, at}``. ``pieces`` holds the candidates only."""
    gap_id = str(gap.get("id") or "").strip("`")
    query = _query_text(gap)
    entry: dict[str, Any] = {"gap_id": gap_id, "query": query, "evidence": "none", "pieces": [], "snippets": {}, "at": utc_now()}
    if not query or not pieces.load_ledger(project_id).get("pieces"):
        return entry  # no pieces ledger (a 0.56 project) or nothing to ask: the lookup is still recorded
    lens = lens_for_gap_lens(str(gap.get("lens") or ""))
    found = search.search(project_id, search.KBQuery(
        query, statuses=("current",), certainty="confirmed", lenses=(lens, INTERACTIONS) if lens else (),
        limit=SEARCH_LIMIT, response_format="detailed"))
    entry["evidence"] = found["evidence"]
    if found["evidence"] not in ("present", "weak"):
        return entry
    entry["evidence"] = "weak"  # present only when an in-scope hit passes the bar below
    for hit in found["hits"]:
        scope_change = (hit.get("scope") or {}).get("change_id")
        if scope_change and scope_change != change_id:
            continue  # another change's piece is not this question's answer
        match = hit.get("match") or {}
        if not search.hit_is_present(float(match.get("coverage") or 0.0), int(match.get("shared") or 0)):
            continue  # a candidate must itself pass the evidence bar: a one-word overlap is not an answer
        entry["evidence"] = "present"
        entry["pieces"].append(hit["piece_id"])
        entry["snippets"][hit["piece_id"]] = hit["snippet"]
        if len(entry["pieces"]) >= MAX_CANDIDATES:
            break
    return entry


def record_lookups(project_id: str, gaps: list[dict], change_id: str | None = None) -> dict[str, dict[str, Any]]:
    """Look up each gap once and merge the entries into the side file (an existing gap entry is never overwritten).
    An existing entry is never re-searched: a reworded or reopened gap keeps its first lookup.
    Returns the entries written now. A failure of the KB never fails the command that opened the gaps."""
    base = workspace_path(project_id)
    path = candidates_path(base, change_id)
    if path is None or not gaps:
        return {}
    stored = load_lookups(base, change_id)
    fresh: dict[str, dict[str, Any]] = {}
    from .accept import dedicated_closure

    for gap in gaps:
        gap_id = str(gap.get("id") or "").strip("`")
        if not gap_id or gap_id in stored or gap_id in fresh:
            continue
        try:
            if dedicated_closure(gap, change_id):  # 0.58.0: a gap with its own closure path never gets a candidate
                fresh[gap_id] = {"gap_id": gap_id, "query": _query_text(gap), "evidence": "none", "pieces": [],
                                 "snippets": {}, "at": utc_now(), "dedicated": True}
                continue
            fresh[gap_id] = kb_candidates_for_gap(project_id, gap, change_id)
        except Exception as exc:  # derived help, never authority: the gap is opened either way
            print(f"sentinel: KB lookup skipped for {gap_id}: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
    if fresh:
        write_json(path, {**stored, **fresh})
    return fresh


def candidate_map(entries: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    """``{gap_id: [piece_id]}`` of the entries that have candidates (what a command result reports)."""
    return {gid: list(e["pieces"]) for gid, e in entries.items() if e.get("pieces")}


def candidate_snippets(project_id: str, change_id: str | None = None) -> dict[str, list[dict[str, str]]]:
    """``{gap_id: [{piece_id, snippet}]}`` from the side file, each piece re-validated against the ledger (loaded once, no
    search): a piece that is no longer ``current`` and ``confirmed`` is dropped, a gap left with none is not listed, and
    the snippet is rendered from the live ledger row (the stored one is only informational)."""
    live = {r["piece_id"]: r for r in pieces.load_ledger(project_id).get("pieces", [])
            if r.get("status") == "current" and r.get("certainty") == "confirmed"}
    out: dict[str, list[dict[str, str]]] = {}
    for gap_id, entry in load_lookups(workspace_path(project_id), change_id).items():
        snippets = entry.get("snippets") or {}
        rows = [{"piece_id": pid, "snippet": search.snippet(live[pid]) or str(snippets.get(pid, ""))} for pid in entry.get("pieces") or [] if pid in live]
        if rows:
            out[gap_id] = rows
    return out
