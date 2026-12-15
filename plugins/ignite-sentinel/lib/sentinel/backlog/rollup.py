from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..core import layout
from ..core.markdown import parse_frontmatter
from ..core.text import project_language
from ..decisions import register_gate_override
from ..story_ids import change_backlog_dir, change_story_paths, open_change_ids
from ..workspace import read_json, state_path, update_state, workspace_path
from ..core.io import write_text


STATUSES = ("Draft", "Ready", "In Progress", "In Review", "Done", "Blocked", "Stale")


_NO_STORIES = {"es": "{pid} todavía no tiene historias: no hay tablero para escribir", "en": "{pid} has no stories yet: there is no board to write"}


def backlog_status(project_id: str, write: bool = True, override_source: Path | None = None) -> dict[str, Any]:
    base = workspace_path(project_id)
    stories = collect_story_rows(project_id)
    epics = rollup_by_epic(stories)
    summary = rollup_summary(stories, epics)
    gate = backlog_status_gate(stories)
    path = layout.artifact_path(base, "backlog_board")
    # C5: no stories (project or open change), no board; writing one made /health DIRTY for a backlog that never existed
    change_lines = open_change_lines(project_id)
    write = write and bool(stories or change_lines)
    if write:
        write_text(path, render_backlog_board(project_id, summary, epics, stories, change_lines))
        update_state(project_id, backlog_rollup=summary, backlog_board_path=path.relative_to(base).as_posix())
    result: dict[str, Any] = {
        "project_id": project_id,
        "path": str(path.as_posix()),
        "summary": summary,
        "gate": gate,
        "epics": epics,
        "stories": stories,
    }
    if not stories and not change_lines:
        result["path"] = None
        result["note"] = _NO_STORIES.get(project_language(project_id), _NO_STORIES["en"]).format(pid=project_id)
        result["next_step"] = f"/backlog {project_id}"
    if override_source:
        result["override"] = register_gate_override(
            project_id,
            "backlog-status",
            override_source,
            verdict=str(gate.get("verdict", "PASS")),
            findings=[str(item.get("message", "")) for item in gate.get("warnings", []) if str(item.get("message", "")).strip()],
        )
    return result


def collect_story_rows(project_id: str) -> list[dict[str, Any]]:
    base = workspace_path(project_id)
    state = read_json(state_path(project_id), {})
    lifecycle = state.get("story_lifecycle", {}) if isinstance(state.get("story_lifecycle", {}), dict) else {}
    gates = state.get("story_gates", {}) if isinstance(state.get("story_gates", {}), dict) else {}
    readiness = readiness_by_story(project_id)
    rows: list[dict[str, Any]] = []
    backlog_dir = layout.artifact_path(base, "backlog_dir")
    for path in sorted(backlog_dir.glob("US-*.md")) if backlog_dir.exists() else []:
        story_id = path.stem
        text = path.read_text(encoding="utf-8")
        frontmatter = parse_frontmatter(text)
        item = readiness.get(story_id, {})
        life = lifecycle.get(story_id, {}) if isinstance(lifecycle.get(story_id), dict) else {}
        gate = gates.get(story_id, {}) if isinstance(gates.get(story_id), dict) else {}
        status = str(life.get("status") or item.get("story_status") or frontmatter.get("status") or "Draft")
        owner = str(life.get("owner") or item.get("owner") or frontmatter.get("owner") or "").strip()
        rows.append(
            {
                "story_id": story_id,
                "title": story_title(text, story_id),
                "epic_id": str(frontmatter.get("parent_epic") or "EPIC-001"),
                "status": status if status in STATUSES else "Draft",
                "owner": owner,
                "readiness_score": float(item.get("readiness_score", 0.0) or 0.0),
                "readiness": str(item.get("readiness", "")),
                "pending": [str(value) for value in item.get("pending", [])],
                "dor_passed": bool(gate.get("dor", {}).get("passed", item.get("dor", {}).get("passed", False))) if isinstance(gate.get("dor", item.get("dor", {})), dict) else False,
                "dod_passed": bool(gate.get("dod", {}).get("passed", item.get("dod", {}).get("passed", False))) if isinstance(gate.get("dod", item.get("dod", {})), dict) else False,
                "dor_missing": missing_from_gate(gate, item, "dor"),
                "dod_missing": missing_from_gate(gate, item, "dod"),
                "dependencies": [str(value) for value in item.get("dependencies", [])],
                "source_unit": str(item.get("source_unit", "")),
                "path": path.relative_to(base).as_posix(),
            }
        )
    return rows


_OPEN_CHANGE_LINE = {"es": "{cid}: {n} historias abiertas en {folder}", "en": "{cid}: {n} stories open in {folder}"}
_OPEN_CHANGES_TITLE = {"es": "Cambios abiertos", "en": "Open Changes"}


def open_change_lines(project_id: str) -> list[str]:
    """R-b: the project board lists project stories only; each open change with stories adds one line pointing at its folder."""
    base = workspace_path(project_id)
    language = project_language(project_id)
    lines: list[str] = []
    for change_id in open_change_ids(base):
        folder = change_backlog_dir(base, change_id)
        count = len(change_story_paths(base, change_id))
        if count and folder != layout.artifact_path(base, "backlog_dir"):
            lines.append(_OPEN_CHANGE_LINE.get(language, _OPEN_CHANGE_LINE["en"]).format(
                cid=change_id, n=count, folder=folder.relative_to(base).as_posix()))
    return lines


def readiness_by_story(project_id: str) -> dict[str, dict[str, Any]]:
    path = layout.artifact_path(workspace_path(project_id), "implementation_readiness")
    pack = read_json(path, {})
    stories = pack.get("stories", []) if isinstance(pack, dict) else []
    return {
        str(item.get("story_id")): item
        for item in stories
        if isinstance(item, dict) and item.get("story_id")
    }


def backlog_status_gate(stories: list[dict[str, Any]]) -> dict[str, Any]:
    warnings: list[dict[str, str]] = []
    for story in stories:
        messages = story_blockers(story)
        if not messages:
            continue
        warnings.append(
            {
                "story_id": str(story.get("story_id", "")),
                "message": "; ".join(messages),
            }
        )
    return {
        "verdict": "PASS" if not warnings else "WARN",
        "warning_count": len(warnings),
        "warnings": warnings,
    }


def missing_from_gate(gate: dict[str, Any], item: dict[str, Any], key: str) -> list[str]:
    source = gate.get(key, {}) if isinstance(gate, dict) else {}
    if not isinstance(source, dict):
        source = item.get(key, {}) if isinstance(item.get(key, {}), dict) else {}
    return [str(value) for value in source.get("missing", [])]


def story_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            return re.sub(r"^US-\d{3}\s*-\s*", "", title) or fallback
    return fallback


def rollup_by_epic(stories: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    epics: dict[str, dict[str, Any]] = {}
    for story in stories:
        epic_id = str(story.get("epic_id", "EPIC-001"))
        epic = epics.setdefault(epic_id, new_epic_rollup(epic_id))
        epic["stories_total"] += 1
        epic["status_counts"][story["status"]] = epic["status_counts"].get(story["status"], 0) + 1
        if story["status"] == "Ready":
            epic["ready_count"] += 1
        if story["status"] == "Done":
            epic["done_count"] += 1
        if story["owner"]:
            epic["owners"].append(story["owner"])
        blockers = story_blockers(story)
        if blockers:
            epic["blockers"].append({"story_id": story["story_id"], "items": blockers})
        epic["readiness_scores"].append(float(story.get("readiness_score", 0.0)))
    for epic in epics.values():
        total = max(int(epic["stories_total"]), 1)
        epic["ready_percent"] = round(int(epic["ready_count"]) / total, 3)
        epic["done_percent"] = round(int(epic["done_count"]) / total, 3)
        scores = epic.pop("readiness_scores")
        epic["avg_readiness_score"] = round(sum(scores) / len(scores), 3) if scores else 0.0
        epic["owners"] = sorted(set(epic["owners"]))
    return dict(sorted(epics.items()))


def new_epic_rollup(epic_id: str) -> dict[str, Any]:
    return {
        "epic_id": epic_id,
        "stories_total": 0,
        "status_counts": {status: 0 for status in STATUSES},
        "ready_count": 0,
        "done_count": 0,
        "ready_percent": 0.0,
        "done_percent": 0.0,
        "avg_readiness_score": 0.0,
        "owners": [],
        "blockers": [],
        "readiness_scores": [],
    }


def rollup_summary(stories: list[dict[str, Any]], epics: dict[str, dict[str, Any]]) -> dict[str, Any]:
    counts = {status: 0 for status in STATUSES}
    for story in stories:
        counts[story["status"]] = counts.get(story["status"], 0) + 1
    total = len(stories)
    scores = [float(story.get("readiness_score", 0.0)) for story in stories]
    return {
        "stories_total": total,
        "epics_total": len(epics),
        "status_counts": counts,
        "ready_percent": round(counts.get("Ready", 0) / total, 3) if total else 0.0,
        "done_percent": round(counts.get("Done", 0) / total, 3) if total else 0.0,
        "avg_readiness_score": round(sum(scores) / len(scores), 3) if scores else 0.0,
        "blocker_count": sum(1 for story in stories if story_blockers(story)),
        "owners": sorted({story["owner"] for story in stories if story.get("owner")}),
    }


def story_blockers(story: dict[str, Any]) -> list[str]:
    blockers: list[str] = []
    blockers.extend(str(item) for item in story.get("pending", []))
    blockers.extend(f"DoR: {item}" for item in story.get("dor_missing", []))
    if story.get("status") == "Done":
        blockers.extend(f"DoD: {item}" for item in story.get("dod_missing", []))
    return blockers


def render_backlog_board(
    project_id: str,
    summary: dict[str, Any],
    epics: dict[str, dict[str, Any]],
    stories: list[dict[str, Any]],
    open_changes: list[str] | None = None,
) -> str:
    story_files = layout.rel("backlog_item", name="US-NNN")
    readiness_file = layout.rel("implementation_readiness")
    return f"""# Backlog Board - {project_id}

This board is generated from `state.json`, `{story_files}`, and `{readiness_file}`. It is a review view, not a second source of truth. Update story state through `/story-status`.

## Summary

| Stories | Epics | Ready | Done | Avg Readiness | Stories With Blockers | Owners |
| --- | --- | --- | --- | --- | --- | --- |
| {summary['stories_total']} | {summary['epics_total']} | {percent(summary['ready_percent'])} | {percent(summary['done_percent'])} | {summary['avg_readiness_score']:.3f} | {summary['blocker_count']} | {', '.join(summary['owners']) or 'N/A'} |

## Epic Rollup

{render_epic_rollup_table(epics)}

## Board By Status

{render_status_board(stories)}
{render_open_changes(open_changes or [], project_id)}"""


def render_open_changes(lines: list[str], project_id: str) -> str:
    if not lines:
        return ""
    title = _OPEN_CHANGES_TITLE.get(project_language(project_id), _OPEN_CHANGES_TITLE["en"])
    return f"\n## {title}\n\n" + "\n".join(f"- {line}" for line in lines) + "\n"


def render_epic_rollup_table(epics: dict[str, dict[str, Any]]) -> str:
    if not epics:
        return "| Epic | Stories | Ready | Done | Avg Readiness | Owners | Blockers |\n| --- | --- | --- | --- | --- | --- | --- |\n| N/A | 0 | 0% | 0% | 0.000 | N/A | 0 |"
    rows = []
    for epic in epics.values():
        rows.append(
            "| {epic} | {total} | {ready} | {done} | {score:.3f} | {owners} | {blockers} |".format(
                epic=epic["epic_id"],
                total=epic["stories_total"],
                ready=percent(epic["ready_percent"]),
                done=percent(epic["done_percent"]),
                score=epic["avg_readiness_score"],
                owners=", ".join(epic["owners"]) or "N/A",
                blockers=len(epic["blockers"]),
            )
        )
    return "| Epic | Stories | Ready | Done | Avg Readiness | Owners | Blockers |\n| --- | --- | --- | --- | --- | --- | --- |\n" + "\n".join(rows)


def render_status_board(stories: list[dict[str, Any]]) -> str:
    blocks = []
    for status in STATUSES:
        rows = [story for story in stories if story["status"] == status]
        blocks.append(f"### {status}\n\n{render_story_table(rows)}")
    return "\n\n".join(blocks)


def render_story_table(stories: list[dict[str, Any]]) -> str:
    if not stories:
        return "| Story | Epic | Owner | Readiness | Blockers |\n| --- | --- | --- | --- | --- |\n| N/A | N/A | N/A | N/A | N/A |"
    rows = []
    for story in stories:
        blockers = story_blockers(story)
        rows.append(
            "| `{story}` | {epic} | {owner} | {score:.3f} | {blockers} |".format(
                story=story["story_id"],
                epic=story["epic_id"],
                owner=story["owner"] or "N/A",
                score=float(story.get("readiness_score", 0.0)),
                blockers="; ".join(blockers) if blockers else "None",
            )
        )
    return "| Story | Epic | Owner | Readiness | Blockers |\n| --- | --- | --- | --- | --- |\n" + "\n".join(rows)


def percent(value: float) -> str:
    return f"{round(value * 100, 1)}%"
