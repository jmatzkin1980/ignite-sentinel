from __future__ import annotations

from ..errors import GateRefusal  # IMP-302: typed errors

import re
import sys
from pathlib import Path
from typing import Any

from .gates import backlog_gate_config
from .rollup import backlog_status
from .status import append_status_log, story_lifecycle_state, update_story_frontmatter
from ..core import layout
from ..core.graph import add_edge, add_node
from ..ids import EVENT_PREFIX
from ..story_ids import find_story_path, story_dirs
from ..workspace import load_config, read_json, state_path, update_state, utc_now, workspace_path, write_json


SPEC_UNIT_RE = re.compile(r"\bSPEC-U-\d{3}\b")
# IMP-369: the "activity divergence" rule (a story moving to In Progress / In Review / Done
# marked the Draft and Ready stories of its spec unit or domain Stale) is gone. A sibling's
# progress changes no source or spec; Stale now comes only from a real change.

BACKLOG_PRIVACY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "credential_assignment",
        re.compile(
            r"\b(password|passwd|secret|api[_ -]?key|access[_ -]?token|refresh[_ -]?token|credential)\b\s*[:=]\s*\S+",
            re.IGNORECASE,
        ),
    ),
    ("auth_header", re.compile(r"\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{12,}", re.IGNORECASE)),
    (
        "external_endpoint",
        re.compile(r"\bhttps?://(?!localhost\b|127\.0\.0\.1\b|0\.0\.0\.0\b|example\.(com|org|net)\b)[^\s)>\]]+", re.IGNORECASE),
    ),
    ("email_address", re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)),
    (
        "private_identifier",
        re.compile(r"\b(account|tenant|customer|client)[ _-]?id\s*[:=]\s*[A-Za-z0-9_-]{6,}", re.IGNORECASE),
    ),
)
PRIVACY_SCAN_MODES = {"off", "warn", "block"}
DEFAULT_PRIVACY_SCAN_MODE = "warn"


def stale_spec_units_from_change(source: Path, text: str) -> list[str]:
    units = set(SPEC_UNIT_RE.findall(text))
    if SPEC_UNIT_RE.fullmatch(source.stem):
        units.add(source.stem)
    return sorted(units)


def mark_stale_stories_for_spec_units(
    project_id: str,
    stale_spec_units: list[str],
    reason: str,
    change_id: str | None = None,
) -> dict[str, Any]:
    units = sorted({unit for unit in stale_spec_units if SPEC_UNIT_RE.fullmatch(str(unit))})
    if not units:
        return {"stale_spec_units": [], "stale_stories": []}

    base, readiness_path, readiness, stories = _readiness_story_pack(project_id)
    affected: list[dict[str, Any]] = []
    for item in stories:
        story_units = story_spec_units(item)
        matched = sorted(story_units.intersection(units))
        if matched:
            affected.append({"story_id": str(item.get("story_id", "")), "units": matched, "readiness": item})

    if not affected:
        return {"stale_spec_units": units, "stale_stories": []}

    lifecycle = story_lifecycle_state(project_id)
    timestamp = utc_now()
    stale_story_ids: list[str] = []
    for match in affected:
        story_id = match["story_id"]
        if not story_id:
            continue
        previous = lifecycle.get(story_id, {})
        previous_status = str(previous.get("status", "Draft"))
        if previous_status == "Stale":
            continue
        owner = str(previous.get("owner", "")).strip()
        detail = {"stale_spec_units": match["units"]}
        _apply_story_staleness(
            project_id,
            base=base,
            lifecycle=lifecycle,
            story_id=story_id,
            previous_status=previous_status,
            owner=owner,
            reason=reason,
            detail=detail,
            readiness_item=match["readiness"],
            change_message=f"{story_id} marked Stale by spec-unit change",
            timestamp=timestamp,
            change_id=change_id,
        )
        stale_story_ids.append(story_id)

    update_state(
        project_id,
        story_lifecycle=lifecycle,
        last_story_staleness_update=timestamp,
        stale_stories={"reason": reason, "spec_units": units, "stories": stale_story_ids, "updated_at": timestamp},
    )
    if isinstance(readiness, dict):
        write_json(readiness_path, readiness)
    backlog_status(project_id)
    return {"stale_spec_units": units, "stale_stories": stale_story_ids}


def mark_stories_stale(project_id: str, story_ids: list[str], reason: str, change_id: str) -> list[str]:
    """IMP-393: mark these stories Stale because a change affects them. Only the ones given, by id.

    The caller passes the stories that are not implemented (Draft, Ready, Blocked); a story that is
    already Stale is left as it is. Callers must pass only not-implemented ids: a Done or in-progress story is
    never staled by a change (it gets a change request instead). Returns the ids this call marked.
    """
    base, readiness_path, readiness, items = _readiness_story_pack(project_id)
    by_id = {str(item.get("story_id", "")): item for item in items}
    lifecycle = story_lifecycle_state(project_id)
    timestamp = utc_now()
    marked: list[str] = []
    for story_id in dict.fromkeys(story_ids):
        previous = lifecycle.get(story_id, {})
        previous_status = str(previous.get("status", "Draft"))
        if previous_status == "Stale":
            continue
        _apply_story_staleness(
            project_id,
            base=base,
            lifecycle=lifecycle,
            story_id=story_id,
            previous_status=previous_status,
            owner=str(previous.get("owner", "")).strip(),
            reason=reason,
            detail={"change_id": change_id},
            readiness_item=by_id.setdefault(story_id, {}),
            change_message=f"{story_id} marked Stale by change {change_id}",
            timestamp=timestamp,
            change_id=change_id,
        )
        marked.append(story_id)
    if not marked:
        return []
    update_state(
        project_id,
        story_lifecycle=lifecycle,
        last_story_staleness_update=timestamp,
        stale_stories={"reason": reason, "change_id": change_id, "stories": marked, "updated_at": timestamp},
    )
    if isinstance(readiness, dict):
        write_json(readiness_path, readiness)
    backlog_status(project_id)
    return marked


_NOT_IMPLEMENTED = ("Draft", "Ready", "Blocked")


def _legacy_withdrawable(project_id: str, recorded: dict[str, Any], pairs: dict[str, str], stories: list[dict[str, Any]]) -> dict[str, str]:
    """Final review I-1: {story: status to restore} for the 0.43.0 replacements (no `previous`) a reconciliation withdrew.

    Only stories whose unit holds an old row of a question the reconciliation opened (`legacy: true`). The status is the
    one before Stale in `status_log.md` (Draft, Ready or Blocked), else Draft."""
    from ..compilers.specs import read_spec_units
    from ..coverage_question import legacy_old_rows

    held = legacy_old_rows(project_id)
    if not held:
        return {}
    ears_of_unit = {str(unit["id"]): {str(e) for e in unit.get("ears", [])} for unit in read_spec_units(project_id)}
    unit_of_story = {str(story["id"]): str(story.get("source_unit", "")) for story in stories}
    out: dict[str, str] = {}
    for old, rec in recorded.items():
        if old in pairs or not isinstance(rec, dict) or rec.get("previous") or rec.get("action") != "stale":
            continue
        if ears_of_unit.get(unit_of_story.get(old, ""), set()) & held:
            out[old] = _status_before_stale(project_id, old)
    return out


def _status_before_stale(project_id: str, story_id: str) -> str:
    path = layout.artifact_path(workspace_path(project_id), "status_log")
    before = "Draft"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
            if len(cells) >= 4 and cells[1] == story_id and cells[3] == "Stale" and cells[2] in _NOT_IMPLEMENTED:
                before = cells[2]
    return before


def mark_replaced_stories(project_id: str, stories: list[dict[str, Any]]) -> dict[str, Any]:
    """IMP-439 (D-15): the story of a unit that a later answer replaced is Stale with `replaced_by`, once.

    `pairs` is every old story with the one that replaced it (it is also set on the story specs, so the file carries
    `replaced_by`). A story not implemented goes Stale; one in progress or Done is only flagged for review (its work
    exists, nobody restales it); a story already Stale just learns what replaced it, so it stops blocking health.
    The pair is recorded in `story_replacements`: what the BA does with the story afterwards is not undone by the next
    `/backlog`. Returns `pairs`, `marked` (Stale now) and `review` (flagged now).
    """
    from ..compilers.specs import read_spec_units

    spec_units = read_spec_units(project_id)
    replaced_unit = {str(unit["id"]): str(unit["replaced_by"]) for unit in spec_units if unit.get("replaced_by")}
    retired_unit = {str(unit["id"]): str(unit["retired_by"]) for unit in spec_units if unit.get("retired_by") and not unit.get("replaced_by")}
    story_of_unit = {str(story.get("source_unit", "")): str(story["id"]) for story in stories if story.get("source_unit")}
    pairs = {story_of_unit[old]: story_of_unit[new] for old, new in replaced_unit.items() if old in story_of_unit and new in story_of_unit}
    by_id = {str(story["id"]): story for story in stories}
    for old, new in pairs.items():
        by_id[old]["replaced_by"] = new
    # IMP-450: a story whose rule an answer A retired with no successor: Stale with the question that retired it
    retired = {story_of_unit[unit]: gap for unit, gap in retired_unit.items() if unit in story_of_unit and story_of_unit[unit] not in pairs}
    for old, gap in retired.items():
        by_id[old]["retired_by"] = gap
    state = read_json(state_path(project_id), {})
    recorded = state.get("story_replacements", {})
    recorded = dict(recorded) if isinstance(recorded, dict) else {}
    fresh = {old: new for old, new in pairs.items() if (recorded.get(old) or {}).get("replaced_by") != new}
    fresh_retired = {old: gap for old, gap in retired.items() if (recorded.get(old) or {}).get("retired_by") != gap}
    result: dict[str, Any] = {"pairs": pairs, "marked": {}, "review": {}, "retired": {}}
    reason = "a later answer to the same question replaced this story's rule"
    retired_reason = "an answer retired this story's rule with nothing in its place"
    # IMP-441 (D-43): a replacement a coverage answer withdrew (A flipped to B) is undone: the story goes back to the status
    # it had, unless the BA already moved it (only entries that recorded `previous` are touched)
    legacy = _legacy_withdrawable(project_id, recorded, pairs, stories)
    withdrawn = {old: ({**rec, "previous": legacy[old]} if old in legacy else rec) for old, rec in recorded.items()
                 if old not in pairs and old not in retired and isinstance(rec, dict) and (rec.get("previous") or old in legacy)}
    if withdrawn:
        lifecycle = story_lifecycle_state(project_id)
        for old, rec in withdrawn.items():
            item = lifecycle.get(old)
            if (isinstance(item, dict) and rec.get("action") == "stale" and item.get("status") == "Stale"
                    and item.get("stale_reason") in (reason, retired_reason)):
                lifecycle[old] = {k: v for k, v in {**item, "status": rec["previous"], "updated_at": utc_now()}.items()
                                  if k not in ("stale_reason", "replaced_by", "retired_by")}
                append_status_log(project_id, old, "Stale", str(rec["previous"]), str(item.get("owner", "")).strip())
                if old in by_id:
                    by_id[old]["status"] = rec["previous"]
            elif isinstance(item, dict) and rec.get("action") == "review":
                lifecycle[old] = {k: v for k, v in item.items() if k != "replacement_review"}
            recorded.pop(old, None)
        update_state(project_id, story_lifecycle=lifecycle, story_replacements=recorded)
    if not fresh and not fresh_retired:
        return result
    lifecycle = story_lifecycle_state(project_id)
    timestamp = utc_now()
    marks = [(old, new, "replaced_by", reason, "marked") for old, new in fresh.items()]
    marks += [(old, gap, "retired_by", retired_reason, "retired") for old, gap in fresh_retired.items()]
    for old, new, key, why, bucket in marks:
        previous = lifecycle.get(old, {})
        previous = previous if isinstance(previous, dict) else {}
        status = str(previous.get("status", "Draft"))
        owner = str(previous.get("owner", "")).strip()
        if status in _NOT_IMPLEMENTED:
            lifecycle[old] = {"status": "Stale", "owner": owner, "updated_at": timestamp, "stale_reason": why, key: new}
            append_status_log(project_id, old, status, "Stale", owner)
            by_id[old]["status"] = "Stale"
            result[bucket][old] = new
            action = "stale"
        elif status == "Stale":
            lifecycle[old] = {**previous, key: new}
            result[bucket][old] = new
            action = "stale"
        else:
            lifecycle[old] = {**previous, "replacement_review": new}
            result["review"][old] = new
            action = "review"
        recorded[old] = {key: new, "action": action, "recorded_at": timestamp,
                         **({"previous": status} if action == "stale" and status in _NOT_IMPLEMENTED else {})}
    update_state(project_id, story_lifecycle=lifecycle, story_replacements=recorded, last_story_staleness_update=timestamp)
    return result


def story_spec_units(item: dict[str, Any]) -> set[str]:
    units: set[str] = set()
    grouped = item.get("source_units", [])  # IMP-433: a grouped story of a change lists every unit it covers
    for value in (item.get("source_unit"), *item.get("trace", []), *(grouped if isinstance(grouped, list) else [])):
        if isinstance(value, str) and SPEC_UNIT_RE.fullmatch(value):
            units.add(value)
    return units


def _readiness_story_pack(project_id: str) -> tuple[Path, Path, dict[str, Any], list[dict[str, Any]]]:
    base = workspace_path(project_id)
    readiness_path = layout.artifact_path(base, "implementation_readiness")
    readiness = read_json(readiness_path, {})
    stories = readiness.get("stories", []) if isinstance(readiness, dict) else []
    return base, readiness_path, readiness, [item for item in stories if isinstance(item, dict)]


def _apply_story_staleness(
    project_id: str,
    *,
    base: Path,
    lifecycle: dict[str, dict[str, Any]],
    story_id: str,
    previous_status: str,
    owner: str,
    reason: str,
    detail: dict[str, Any],
    readiness_item: dict[str, Any],
    change_message: str,
    timestamp: str,
    change_id: str | None,
) -> None:
    lifecycle[story_id] = {
        "status": "Stale",
        "owner": owner,
        "updated_at": timestamp,
        "stale_reason": reason,
        **detail,
    }
    story_path = find_story_path(base, story_id) or layout.artifact_path(base, "backlog_item", name=story_id)
    if story_path.exists():
        update_story_frontmatter(story_path, "Stale", owner)
    append_status_log(project_id, story_id, previous_status, "Stale", owner)
    readiness_item["story_status"] = "Stale"
    readiness_item["staleness"] = {"reason": reason, **detail, "updated_at": timestamp}
    change_node = add_node(
        project_id,
        EVENT_PREFIX,  # IMP-451 (H28 2d): an event, never a change number
        "story_staleness",
        layout.artifact_path(base, "status_log"),
        change_message,
        status="applied",
        domain="delivery",
    )
    if change_id:
        add_edge(project_id, change_id, change_node, "triggers_story_staleness")
    add_edge(project_id, change_node, story_id, "marks_story_stale")


def pre_handoff_gate(project_id: str, readiness_pack: dict[str, Any]) -> dict[str, Any]:
    gate = backlog_gate_config(project_id)
    warnings: list[dict[str, Any]] = []
    for item in readiness_pack.get("stories", []) if isinstance(readiness_pack, dict) else []:
        if not isinstance(item, dict):
            continue
        story_id = str(item.get("story_id", "")).strip()
        dor = item.get("dor", {})
        missing = dor.get("missing", []) if isinstance(dor, dict) else []
        if dor.get("passed") is not True:
            warnings.append(
                {
                    "story_id": story_id,
                    "severity": "blocker" if gate["strict"] else "warning",
                    "missing": [str(value) for value in missing] or ["DoR has not passed."],
                }
            )
    verdict = "PASS" if not warnings else ("BLOCKED" if gate["strict"] else "WARN")
    return {"strict": gate["strict"], "threshold": gate["threshold"], "verdict": verdict, "warnings": warnings}


def enforce_pre_handoff_gate(project_id: str, readiness_pack: dict[str, Any]) -> dict[str, Any]:
    gate = pre_handoff_gate(project_id, readiness_pack)
    if gate["strict"] and gate["warnings"]:
        story_ids = ", ".join(str(item.get("story_id")) for item in gate["warnings"])
        raise GateRefusal(f"Pre-handoff DoR gate blocks backlog handoff for: {story_ids}.")
    return gate


def scan_backlog_privacy(project_id: str) -> list[dict[str, Any]]:
    if backlog_privacy_scan_mode(project_id) == "off":
        return []
    base = workspace_path(project_id)
    from ..change_requirements import known_change_ids

    # the refinements (the project's and each change's) are inside the backlog folder in the 0.5x layout and apart from it in v2
    # (outermost: no double walk)
    scopes = [{}, *({"change": cid} for cid in known_change_ids(base))]
    # v2: the refinement's JSON state (`accepted_refinements.json`, the folder's `v2_json`) is under `.sentinel/state`, still
    # scanned; the agent's archived payloads are in the cache (spec §3.4), ignored and never versioned, so not scanned
    roots = layout.outermost([*story_dirs(base),
                              *(layout.artifact_path(base, "refinements_dir", **scope) for scope in scopes),
                              *(layout.artifact_path(base, "refinements_dir", name="x.json", **scope).parent for scope in scopes)])
    files = {path for root in roots if root.exists() for path in root.rglob("*") if path.is_file()}
    files |= {path for path in (layout.artifact_path(base, "accepted_refinements", **scope) for scope in scopes) if path.is_file()}
    if not files:
        return []
    return scan_backlog_texts(base, {path: path.read_text(encoding="utf-8") for path in sorted(files) if path.suffix.lower() in {".md", ".json"}})


def scan_backlog_texts(base: Path, texts: dict[Path, str]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for path, text in texts.items():
        relative = path.relative_to(base).as_posix() if path.is_absolute() and path.is_relative_to(base) else path.as_posix()
        for line_number, line in enumerate(text.splitlines(), start=1):
            for pattern_id, pattern in BACKLOG_PRIVACY_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        {
                            "path": relative,
                            "line": line_number,
                            "pattern": pattern_id,
                            "message": "Backlog artifact contains a sensitive identifier, endpoint, credential, or private datum.",
                        }
                    )
    return findings


def backlog_privacy_scan_mode(project_id: str) -> str:
    config = load_config(project_id)
    scan = config.get("privacy_scan", {}) if isinstance(config.get("privacy_scan", {}), dict) else {}
    mode = str(scan.get("mode", DEFAULT_PRIVACY_SCAN_MODE)).strip().lower()
    return mode if mode in PRIVACY_SCAN_MODES else DEFAULT_PRIVACY_SCAN_MODE


def evaluate_backlog_privacy(project_id: str, findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    mode = backlog_privacy_scan_mode(project_id)
    findings = [] if mode == "off" else (scan_backlog_privacy(project_id) if findings is None else findings)
    if mode == "off" or not findings:
        verdict = "PASS"
    else:
        verdict = "BLOCKED" if mode == "block" else "WARN"
    return {"mode": mode, "verdict": verdict, "findings": findings}


def assert_backlog_privacy_clean(project_id: str, findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    result = evaluate_backlog_privacy(project_id, findings)
    if result["verdict"] == "BLOCKED":
        first = result["findings"][0]
        raise GateRefusal(
            "Backlog privacy scan blocked handoff: "
            f"{first['path']}:{first['line']} matched {first['pattern']}."
        )
    if result["verdict"] == "WARN":
        first = result["findings"][0]
        print(
            "Backlog privacy scan warning: "
            f"{len(result['findings'])} finding(s); first is {first['path']}:{first['line']} matched {first['pattern']}.",
            file=sys.stderr,
        )
    return result
