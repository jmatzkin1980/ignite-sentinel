"""IMP-450 (0.49.0, H28 2b): a new version of a source that no longer answers a decided gap asks "replace or complement?".

`/sources --id F-OLD --superseded-by F-NEW` says that F-NEW is the new version of F-OLD. On the project side the rules a
`/sync` of F-OLD decided (the EARS rows whose Source cites one of its `EVT-nnn` records) stay in force; for each gap F-NEW no
longer answers with any EARS row, the omission question opens (`coverage_question.open_omission`, cause
`superseded_source`). The exception (P2, 2026-12-04): F-NEW's copy retires a rule explicitly (`Delta: REMOVED` next to its
id or a quote of it), and that rule is retired without asking (`retire_explicitly`). A gap F-NEW answered again already went
through `screen_rows` in its own `/sync` (2a), so it is never asked twice. Before the first backlog too (0.52.0, final review
I-1, the H29-02 ruling that re-answers are screened before the backlog): an explicit `Delta: REMOVED` retires its rule and an
omission asks, the same as after it. The change side keeps running its touched set (`sources._touched_set_after_confirm`).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .core import layout


def records_of_source(manifest: dict[str, Any], source_id: str) -> set[str]:
    """The `event_id`s (`EVT-nnn` of `/sync`) recorded on the source row `source_id`; empty for a row with no /sync event."""
    from .source_registry import find_row

    row = find_row(manifest, source_id) or {}
    return {str(event["event_id"]) for event in row.get("events") or [] if isinstance(event, dict) and event.get("event_id")}


def _copy_text(project_id: str, records: set[str]) -> str:
    """The stored (redacted) copy each record of the new version points at, joined; '' when none is readable."""
    from .core.graph import load_graph
    from .core.paths import workspace_path, workspace_relative

    base = workspace_path(project_id)
    texts: list[str] = []
    for node in load_graph(project_id).get("nodes", []):
        if str(node.get("id", "")) not in records:
            continue
        stored = Path(str(node.get("path", "")))
        path = stored if stored.is_absolute() and stored.is_file() else base / workspace_relative(project_id, node.get("path"))
        if path.is_file():
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(texts)


def settle_superseded(project_id: str, old_id: str, new_id: str, language: str) -> dict[str, list[str]]:
    """Ask for (or retire, when explicit) the rules in force of `old_id` that `new_id` no longer answers.

    Returns `{"questions_opened": [GAP-COV ids], "rules_retired": [REQ-EARS ids]}` (both empty when nothing applies: a row
    with no /sync event, no rules in force, or a workspace with no project gaps.md / requirements.md)."""
    from .core.paths import workspace_path
    from .coverage_question import (
        explicit_retirements, open_omission, open_question_naming, retire_explicitly, rules_by_record, rules_in_force,
    )
    from .gaps import parse_gap_rows
    from .generation import parse_ears_requirements
    from .sources import load_source_manifest

    settled: dict[str, list[str]] = {"questions_opened": [], "rules_retired": []}
    base = workspace_path(project_id)
    requirements, gaps = layout.artifact_path(base, "requirements"), layout.artifact_path(base, "gaps")
    if not (requirements.is_file() and gaps.is_file()):
        return settled
    manifest = load_source_manifest(project_id)
    old_records = records_of_source(manifest, old_id)
    if not old_records:
        return settled
    new_records = records_of_source(manifest, new_id)
    rows = parse_ears_requirements(requirements.read_text(encoding="utf-8"))
    answered_again = set(rules_by_record(rows, new_records))
    lens = {str(r.get("id", "")).strip("`"): str(r.get("lens", "")).strip("`") for r in parse_gap_rows(gaps.read_text(encoding="utf-8"))}
    copy = None
    for gap_id, decided in rules_by_record(rows, old_records).items():
        if gap_id in answered_again:
            continue
        in_force = {item["id"] for group in rules_in_force(project_id, gap_id, rows, "") for item in group}
        left_out = [rule for rule in decided if rule["id"] in in_force]
        if not left_out:
            continue
        copy = _copy_text(project_id, new_records) if copy is None else copy
        retired = explicit_retirements(copy, left_out)
        if retired:
            retire_explicitly(project_id, gap_id, [r for r in left_out if r["id"] in retired], "superseded_source", new_id)
            settled["rules_retired"].extend(r["id"] for r in left_out if r["id"] in retired)
            from .rule_twins import settle_retired

            twins = [item["rule"] for item in settle_retired(project_id)]  # an identical twin dropped earlier is retired too
            if twins:
                settled.setdefault("twins_retired", []).extend(twins)
        asked = [r for r in left_out if r["id"] not in retired]
        if asked and open_question_naming(project_id, gap_id, {r["id"] for r in asked}):
            continue  # final review I-1: a prose re-answer already asks about exactly these rules; never a second question
        if asked:
            settled["questions_opened"].append(
                open_omission(project_id, gap_id, asked, "superseded_source", new_id, language, lens.get(gap_id, "")))
    return settled
