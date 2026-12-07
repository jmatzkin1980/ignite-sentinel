"""Readiness stage after a change in the gap counts, and the one way to open a gap of the project in gaps.md."""
from __future__ import annotations

from ..workspace import read_state


def readiness_stage_for_counts(counts: dict[str, int]) -> str:
    if counts.get("blocking_open", 0):
        return "CLIENT_RESPONSE_NEEDED"
    if counts.get("open", 0) or counts.get("partially_closed", 0) or counts.get("answered", 0):
        return "DOMAIN_RESPONSE_NEEDED"
    return "READY_FOR_PROJECT_BRIEF"


# IMP-292: stages that only /brief, /specs or /backlog move past. Rewriting gaps
# must not drop a project out of them unless a blocking gap is now open.
POST_BRIEF_STAGES = frozenset({
    "READY_FOR_SPECS",
    "SPECS_BELOW_THRESHOLD",
    "READY_FOR_BACKLOG",
    "BRIEF_BELOW_THRESHOLD",
    "SELF_CORRECTION_FAILED",
    "UNITS_NOT_IMPLEMENTABLE",
})


def next_readiness_stage(current: object, counts: dict[str, int]) -> str:
    """Stage after a command rewrote gaps.md: back only when something blocks."""
    if counts.get("blocking_open", 0):
        return "CLIENT_RESPONSE_NEEDED"
    if current in POST_BRIEF_STAGES:
        return str(current)
    return readiness_stage_for_counts(counts)


def readiness_stage_after_gap_change(project_id: str, counts: dict[str, int]) -> str:
    return next_readiness_stage(read_state(project_id, {}).get("readiness_stage"), counts)


def open_project_gap(project_id: str, row: dict[str, str], language: str, note: str = "") -> None:
    """Open a gap row in the PROJECT's gaps.md once; reopen it if it was closed. A workspace without gaps.md is left alone.

    IMP-441: extracted from `release_split.open_split_gap` so the series' client question and the coverage question
    (`GAP-COV-*`) open a gap the same way. The gap of a change goes through `merge_change_gaps` instead."""
    from ..core.io import write_text
    from ..series_scope import series_scope
    from ..workspace import update_state
    from .model import count_gaps
    from .render import parse_gap_rows, render_gaps

    path = series_scope(project_id).gaps_path
    if not path.exists():
        return
    rows = [r for r in parse_gap_rows(path.read_text(encoding="utf-8")) if r.get("id") != "NONE"]
    current = next((r for r in rows if r.get("id", "").strip("`") == row["id"]), None)
    if current is not None and str(current.get("status", "")).upper() != "CLOSED":
        return
    if current is not None:
        current.update(status="OPEN", resolution_note=note)
    else:
        rows.append(row)
    req_id = rows[0].get("parent", "REQ-001").strip("`") if rows else "REQ-001"
    write_text(path, render_gaps(project_id, rows, req_id, language))
    counts = count_gaps(rows)
    update_state(project_id, gap_counts=counts, readiness_stage=readiness_stage_after_gap_change(project_id, counts))
