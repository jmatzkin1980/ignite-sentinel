"""H29-08 (0.54.0, SC-06): the values a confirmed decision settled, read back from `decisions.md`.

A threshold contradiction closed with "The approval threshold is 80,000 USD" lived only in `decisions.md`; the brief, the
PRD and the specs kept saying "above the approval threshold" with no value. This module reads the confirmed gap-resolution
decisions that settle a value (a closed contradiction, or a decision text holding a number) with the person who decided,
so the deliverables can list them. The rule text itself is never rewritten: that would be inference.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .core import layout
from .core.markdown import DECIDED_BY_HEADER, split_table_row
from .gaps.model import NON_GOAL_KIND
from .workspace import workspace_path

CONTRADICTION_PREFIX = "GAP-CTR-"

TEXT = {
    "es": {"title": "Valores decididos", "no_owner": "responsable sin indicar"},
    "en": {"title": "Decided values", "no_owner": "owner not stated"},
}


@dataclass(frozen=True)
class DecidedValue:
    decision_id: str  # AUTO-DEC-EVT-008-005
    gap_id: str  # GAP-CTR-2DBC01
    text: str  # the confirmed decision text, verbatim
    decided_by: str  # from the answer's "Owner / source:" ("" when the answer had none, or a legacy row)
    event_id: str  # EVT-008


def _unsettled_gaps(project_id: str, change_id: str | None) -> set[str]:
    """Review I-2: the gaps whose row in gaps.md is not CLOSED now, or was reopened for a false premise.

    A decision a later answer reopened is not a decided value any more. A gap with no row in gaps.md (a legacy or hand-built
    log) is not judged: only a row that says it is open (or reopened) takes its decision out."""
    from .gaps import parse_gap_rows
    from .series_scope import series_scope

    path = series_scope(project_id, change_id).gaps_path
    if not path.is_file():
        return set()
    return {str(r.get("id", "")).strip("`") for r in parse_gap_rows(path.read_text(encoding="utf-8"))
            if str(r.get("status", "")).strip("`").upper() != "CLOSED"
            or str(r.get("closure_reason") or "").strip("`").strip().lower() == "reopened_false_premise"}


def decided_values(project_id: str, change_id: str | None = None) -> list[DecidedValue]:
    """The confirmed decisions of a contradiction (`GAP-CTR-*`) or holding a number, newest first, one per gap.

    A gap decided twice yields its latest decision. With `change_id`, only the decisions that event wrote. A row of a
    `decisions.md` written before the `Decided by` column reads `decided_by == ""`. A non-goal is not a decided value."""
    path = layout.artifact_path(workspace_path(project_id), "decisions")
    if not path.exists():
        return []
    latest: dict[str, tuple[int, DecidedValue, str]] = {}
    with_column = False
    for position, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = split_table_row(stripped)
        if cells[0] == "Decision ID":
            with_column = len(cells) > 4 and cells[4] == DECIDED_BY_HEADER
            continue
        if not cells[0].startswith("AUTO-DEC-") or len(cells) < (7 if with_column else 6):
            continue
        decided_by, source, kind = (cells[4], cells[5], cells[6]) if with_column else ("", cells[4], cells[5])
        gap_id, text = cells[1], cells[3]
        if cells[2].upper() != "CONFIRMED" or not gap_id.startswith("GAP-"):
            continue
        if change_id is not None and source != change_id:
            continue
        # the latest confirmed decision of a gap wins first; a later one that settles no value supersedes an earlier one
        latest[gap_id] = (position, DecidedValue(cells[0], gap_id, text, decided_by, source), kind.strip().lower())
    unsettled = _unsettled_gaps(project_id, change_id)
    settled = [(position, value) for position, value, kind in latest.values()
               if kind != NON_GOAL_KIND and (value.gap_id.startswith(CONTRADICTION_PREFIX) or re.search(r"\d", value.text))
               and value.gap_id not in unsettled]
    return [value for _, value in sorted(settled, key=lambda item: -item[0])]


def decided_value_line(value: DecidedValue, language: str) -> str:
    """`- {text} — {who decided} ({decision id}, {event})`, in the project language."""
    who = value.decided_by or TEXT["es" if language == "es" else "en"]["no_owner"]
    return f"- {value.text} — {who} ({value.decision_id}, {value.event_id})"


def render_decided_values(values: list[DecidedValue], language: str, heading: str, cite=None) -> list[str]:
    """The lines of a "Decided values" subsection under `heading` (e.g. `###`); nothing when there is no value to list.

    `cite(value)` adds a citation to each line (the brief v2 anchors every statement it makes)."""
    if not values:
        return []
    text = TEXT["es" if language == "es" else "en"]
    return [f"{heading} {text['title']}", "", *(decided_value_line(v, language) + (" " + cite(v) if cite else "") for v in values), ""]
