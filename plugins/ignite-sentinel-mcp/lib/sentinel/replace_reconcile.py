"""IMP-450 (0.49.0, H28 2b): `/ingest --replace` keeps what was decided and asks about what the new document leaves out.

Replacing the primary requirement used to rewrite `gaps.md` and `requirements.md` from scratch: the decided EARS rules went
with the old file (the next answer reused `REQ-EARS-001`, H28-16) and the questions no detection produces again
(`GAP-COV-*`, `GAP-SPLIT-*`) vanished while the state still held them open (I-3 of 0.44.0, H28-15). `ingest` now takes a
`ReplaceSnapshot` before it writes anything and hands it to `reconcile_replace` afterwards:

- the "Normalized Requirements (EARS)" block is appended back to `requirements.md` as it was: ids are never reused;
- `gaps.md` keeps the surviving questions with their status and answer (`carry_question_rows`) and, P3 (Jose,
  2026-12-04), the answered gaps whose rules are kept stay closed with their answer;
- H28-17: a Requirement Unit the new document no longer has (the IMP-150 delta, `REMOVED`, and not merely reworded) whose
  rules are in force opens "replace or complement?" (`open_omission`, one question per gap); P2: the rules the new document
  retires explicitly (`Delta: REMOVED` next to the id or a quote, `explicit_retirements`) are retired without asking
  (`retire_explicitly`); P1: a rule tied to no element the old document had stays in force and is listed (`rules_carried`).

Nothing here pairs by position: a rule belongs to an element by its gap's `unit` (the anchor discovery recorded) or by
`match_by_text`, the one matcher of the coverage question, against the sentences that cited the element.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .core import layout
from .core.io import read_json, write_text

EARS_HEADING = "## Normalized Requirements (EARS)"
CAUSE = "replaced_document"


@dataclass(frozen=True)
class ReplaceSnapshot:
    """What the workspace had decided before `/ingest --replace` overwrote it."""

    gap_rows: list[dict[str, str]]
    ears_rows: list[dict[str, str]]
    ears_block: str
    units: dict[str, dict[str, str]]
    raw_text: str = ""


def snapshot_before_replace(base: Path) -> ReplaceSnapshot:
    """The gap rows (with `unit`), the EARS rows and their block verbatim, the Requirement Units and the old raw text."""
    from .discovery.intake import requirement_unit_snapshot
    from .gaps import parse_gap_rows
    from .generation import parse_ears_requirements

    gaps_path = layout.artifact_path(base, "gaps")
    gap_rows = ([r for r in parse_gap_rows(gaps_path.read_text(encoding="utf-8")) if str(r.get("id", "")).strip("`") != "NONE"]
                if gaps_path.is_file() else [])
    req_path = layout.artifact_path(base, "requirements")
    req_text = req_path.read_text(encoding="utf-8") if req_path.is_file() else ""
    start = req_text.find(EARS_HEADING)
    block = req_text[start:].rstrip() + "\n" if start >= 0 else ""
    raw = str(read_json(layout.artifact_path(base, "state"), {}).get("artifacts", {}).get("raw_input", ""))
    raw_path = Path(raw) if raw else None
    if raw_path is not None and not raw_path.is_absolute() and not raw_path.is_file():
        raw_path = base / raw_path
    raw_text = raw_path.read_text(encoding="utf-8", errors="replace") if raw_path is not None and raw_path.is_file() else ""
    return ReplaceSnapshot(gap_rows=gap_rows, ears_rows=parse_ears_requirements(req_text) if block else [], ears_block=block,
                           units=requirement_unit_snapshot(base), raw_text=raw_text)


def _scoped(unit: dict[str, str], text: str) -> dict[str, str]:
    """The element as a coverage item: its id and the sentences of `text` that cite it (its label when none does)."""
    from .discovery.detection import unit_scope_text

    scope = unit_scope_text({"evidence_mention": unit.get("evidence", ""), "label": unit.get("label", "")}, text) if text else ""
    return {"id": str(unit.get("id", "")), "label": str(unit.get("label", "")), "statement": scope or str(unit.get("label", ""))}


def removed_elements(before_units: dict[str, dict[str, str]], units: list[dict[str, str]], old_text: str = "",
                     new_text: str = "") -> list[dict[str, str]]:
    """The elements of the old document the new one no longer has: the `REMOVED` entries of the IMP-150 delta.

    The delta is keyed by label, so a rewording near the trigger word shows as REMOVED + ADDED. With the texts, a REMOVED
    element whose citing sentences `match_by_text` those of an ADDED one was only reworded (Review Focus 2) and is left
    out. Each element carries `statement`: the sentences of the old text that cite it."""
    from .coverage_question import match_by_text
    from .deltas import DeltaStatus
    from .discovery.intake import requirement_unit_delta_entries

    entries = requirement_unit_delta_entries(before_units, units)
    removed = [_scoped(e, old_text) for e in entries if e["status"] == DeltaStatus.REMOVED.value]
    added = [_scoped(e, new_text) for e in entries if e["status"] == DeltaStatus.ADDED.value]
    if not (removed and added and old_text and new_text):
        return removed
    reworded, _ = match_by_text(removed, added)
    return [element for element in removed if element["id"] not in reworded]


def rules_of_element(element: dict[str, str], gap_rows: list[dict[str, str]], rules_in_force: list[dict[str, str]]) -> list[dict[str, str]]:
    """The rules in force that belong to `element`: their gap is anchored to it (`unit`) or their statement matches the
    sentences that cited it (`match_by_text`, the coverage question's threshold). Each rule item carries its `gap`."""
    from .coverage_question import match_by_text

    anchored = {str(r.get("id", "")).strip("`") for r in gap_rows if str(r.get("unit", "") or "").strip("`") == element["id"]}
    found: list[dict[str, str]] = []
    for rule in rules_in_force:
        matched, _ = match_by_text([element], [rule])
        if rule.get("gap") in anchored or matched:
            found.append(rule)
    return found


def _ears_gaps(rows: list[dict[str, str]]) -> list[str]:
    from .compilers.specs import _EARS_SOURCE_RE

    seen: list[str] = []
    for row in rows:
        match = _EARS_SOURCE_RE.match(str(row.get("source", "")).strip())
        if match and match.group(1) not in seen:
            seen.append(match.group(1))
    return seen


def _keep_answered(previous: list[dict[str, str]], rows: list[dict[str, str]], gaps: list[str]) -> tuple[list[dict[str, str]], list[str]]:
    """P3: the answered gaps whose rules are kept take their previous row (status and answer), in place or appended."""
    answered = {str(r["id"]).strip("`"): dict(r) for r in previous
                if str(r.get("id", "")).strip("`") in gaps and str(r.get("status", "")).strip("`").upper() != "OPEN"}
    if not answered:
        return rows, []
    out = [answered.get(str(r.get("id", "")).strip("`"), r) for r in rows]
    present = {str(r.get("id", "")).strip("`") for r in out}
    out += [row for gap, row in answered.items() if gap not in present]
    return out, sorted(answered)


def reconcile_replace(project_id: str, before: ReplaceSnapshot, new_text: str, units: list[dict[str, str]], language: str,
                      cause_ref: str = "") -> dict[str, list[str]]:
    """Carry the decided rules and the open questions into the replaced requirement; ask about what it leaves out.

    Runs after `ingest` wrote the new `requirements.md` and `gaps.md`. Returns the keys `ingest` adds to `replaced`:
    `rules_carried` (in force, kept without a question), `rules_retired` (explicitly, P2), `questions_opened` (new
    `GAP-COV-*` about what the document leaves out), `questions_carried` (`GAP-COV-*` / `GAP-SPLIT-*` rows kept) and
    `questions_retired` (open questions whose rules were all retired) and `questions_released` (open omission questions of an
    earlier replace whose element the new document mentions again: nothing is left to ask, they close as no longer needed)."""
    from .coverage_question import (SURVIVING_PREFIXES, carry_question_rows, close_retired, explicit_retirements, open_omission,
                                    KIND_DOCUMENT, open_question_naming, questions, release_project_moot, retire_explicitly,
                                    rules_in_force)
    from .gaps import count_gaps, parse_gap_rows, readiness_stage_after_gap_change, render_gaps
    from .workspace import update_state, workspace_path

    base = workspace_path(project_id)
    result: dict[str, list[str]] = {"rules_carried": [], "rules_retired": [], "questions_opened": [], "questions_carried": [],
                                    "questions_retired": [], "questions_released": []}
    gaps_with_rules = _ears_gaps(before.ears_rows)
    in_force = {gap: [{**item, "gap": gap} for group in rules_in_force(project_id, gap, before.ears_rows, "") for item in group]
                for gap in gaps_with_rules}
    every_rule = [rule for rules in in_force.values() for rule in rules]
    retired = explicit_retirements(new_text, every_rule)

    # (1) the decided rules are never dropped: their block goes back as it was, so ids continue
    req_path = layout.artifact_path(base, "requirements")
    if before.ears_block and req_path.is_file():
        current = req_path.read_text(encoding="utf-8")
        if EARS_HEADING not in current:
            write_text(req_path, current.rstrip() + "\n\n" + before.ears_block)

    # (4) gaps.md keeps the questions no detection produces again, (5) P3: and the answered gaps whose rules are kept
    gaps_path = layout.artifact_path(base, "gaps")
    if gaps_path.is_file():
        current_rows = [r for r in parse_gap_rows(gaps_path.read_text(encoding="utf-8")) if str(r.get("id", "")).strip("`") != "NONE"]
        rows = carry_question_rows(before.gap_rows, current_rows, retired, language)
        result["questions_carried"] = [str(r["id"]).strip("`") for r in before.gap_rows
                                       if str(r.get("id", "")).strip("`").startswith(SURVIVING_PREFIXES)]
        rows, kept_answered = _keep_answered(before.gap_rows, rows, gaps_with_rules)
        if result["questions_carried"] or kept_answered:
            req_id = str(rows[0].get("parent", "REQ-001")).strip("`") if rows else "REQ-001"
            write_text(gaps_path, render_gaps(project_id, rows, req_id, language))
            counts = count_gaps(rows)
            update_state(project_id, gap_counts=counts, readiness_stage=readiness_stage_after_gap_change(project_id, counts))

    # (2) P2: what the document retires explicitly is retired without asking
    for gap, rules in in_force.items():
        gone = [{"id": r["id"], "statement": r["statement"]} for r in rules if r["id"] in retired]
        if gone:
            retire_explicitly(project_id, gap, gone, CAUSE, cause_ref)
    result["rules_retired"] = [r["id"] for r in every_rule if r["id"] in retired]
    from .rule_twins import settle_retired

    twins = [item["rule"] for item in settle_retired(project_id)]  # final fix wave: an identical twin dropped earlier is retired too
    if twins:
        result["twins_retired"] = twins
    result["questions_retired"] = close_retired(project_id, retired) if retired else []

    # (2) H28-17: the rules of an element the new document no longer has are asked about, one question per gap
    lens = {str(r.get("id", "")).strip("`"): str(r.get("lens", "")) for r in before.gap_rows}
    asked: dict[str, list[dict[str, str]]] = {}
    labels: dict[str, list[str]] = {}
    for element in removed_elements(before.units, units, before.raw_text, new_text):
        for rule in rules_of_element(element, before.gap_rows, [r for r in every_rule if r["id"] not in retired]):
            bucket = asked.setdefault(rule["gap"], [])
            if rule["id"] not in {r["id"] for r in bucket}:
                bucket.append({"id": rule["id"], "statement": rule["statement"]})
            if element["label"] not in labels.setdefault(rule["gap"], []):
                labels[rule["gap"]].append(element["label"])
    known = {i for i, e in questions(project_id).items() if e.get("status") != "moot"}
    asked_ids: set[str] = set()
    still_asked: set[str] = set()
    for gap, rules in asked.items():
        order = [r["id"] for r in in_force[gap]]
        rules.sort(key=lambda r: order.index(r["id"]))
        already = open_question_naming(project_id, gap, {r["id"] for r in rules})
        if already:
            still_asked.add(already)
            asked_ids.update(r["id"] for r in rules)  # final review I-1: already asked about by an open question of the gap
            continue
        gap_id = open_omission(project_id, gap, rules, CAUSE, cause_ref, language, lens.get(gap, ""), elements=labels.get(gap, []))
        still_asked.add(gap_id)
        if gap_id not in known:
            result["questions_opened"].append(gap_id)
        if questions(project_id).get(gap_id, {}).get("status") == "open":  # answered B earlier: they stay carried
            asked_ids.update(r["id"] for r in rules)
    # final review M-2: an omission question of an earlier replace whose element the new document has again is released
    # (every element it was asked for is again a Requirement Unit, by label; an element absent from both documents is not back)
    present = {" ".join(str(unit.get("label", "")).split()).lower() for unit in units}
    stale = [i for i, e in questions(project_id).items() if e.get("kind") == KIND_DOCUMENT and e.get("cause") == CAUSE
             and e.get("status") == "open" and i not in still_asked and e.get("elements")
             and all(" ".join(str(label).split()).lower() in present for label in e["elements"])]
    result["questions_released"] = release_project_moot(project_id, stale, "element_back", language)
    # (3) P1: a rule tied to nothing the old document said stays in force, and the result lists it
    result["rules_carried"] = [r["id"] for r in every_rule if r["id"] not in retired and r["id"] not in asked_ids]
    return result
