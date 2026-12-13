"""IMP-393: story ids stay stable once a workspace has changes; change stories are not the project's to touch."""
from __future__ import annotations

import re
from pathlib import Path

from .core import layout
from .core.io import read_json
from .core.markdown import frontmatter_bounds, parse_frontmatter
from . import id_registry

_SPEC_UNIT = re.compile(r"^SPEC-U-\d{3}$")
_HEADING = re.compile(r"^#\s+\S+\s+-\s+(.+?)\s*$", re.MULTILINE)


def is_change_story(path: Path) -> bool:
    """A story written by a change (`change:` in its frontmatter), not by the project /backlog."""
    try:
        front = parse_frontmatter(path.read_text(encoding="utf-8"))
    except OSError:
        return False
    return bool(str(front.get("change", "")).strip())


def open_change_ids(base: Path) -> list[str]:
    state = read_json(layout.artifact_path(base, "state"), {})
    changes = state.get("changes") if isinstance(state, dict) else None
    if not isinstance(changes, dict):
        return []
    return sorted(str(cid) for cid, record in changes.items()
                  if not (isinstance(record, dict) and str(record.get("status", "")).lower() == "closed"))


def _is_closed(base: Path, change_id: str) -> bool:
    state = read_json(layout.artifact_path(base, "state"), {})
    record = ((state.get("changes") or {}).get(change_id.upper()) if isinstance(state, dict) else None)
    return isinstance(record, dict) and str(record.get("status", "")).lower() == "closed"


def change_backlog_dir(base: Path, change_id: str) -> Path:
    """Where the stories and the epic of an open change live (R-b): its own `3_deliverables/backlog/`.
    The 0.5x layout never had a change folder: its change stories sit in the project backlog. A closed change (R-b) moved
    its epic and stories into the project backlog."""
    if layout.ACTIVE == "legacy" or _is_closed(base, change_id):
        return layout.artifact_path(base, "backlog_dir")
    return layout.artifact_path(base, "backlog_dir", change=change_id)


def change_item_path(base: Path, change_id: str, name: str) -> Path:
    """The file `name` (`US-NNN`, `EPIC-CHG-NNN`) of an open change."""
    return change_backlog_dir(base, change_id) / f"{name}.md"


def change_item_rel(change_id: str, name: str) -> str:
    """The workspace-relative form of `change_item_path` (for texts: `US-NNN` as the placeholder)."""
    if layout.ACTIVE == "legacy":
        return layout.rel("backlog_item", name=name)
    return layout.rel("backlog_item", change=change_id, name=name)


def story_dirs(base: Path, *, open_changes: bool = True) -> list[Path]:
    """The folders that hold stories: the project backlog first, then the backlog of each change not closed."""
    dirs = [layout.artifact_path(base, "backlog_dir")]
    if open_changes and layout.ACTIVE != "legacy":
        dirs += [change_backlog_dir(base, cid) for cid in open_change_ids(base)]
    return dirs


def find_story_path(base: Path, story_id: str) -> Path | None:
    """The file of a story or epic by id (`US-NNN`, `EPIC-*`): the first match over `story_dirs`."""
    for folder in story_dirs(base):
        path = folder / f"{story_id}.md"
        if path.is_file():
            return path
    return None


def all_story_paths(base: Path) -> list[Path]:
    """Every `US-*.md` of the project backlog and of the open changes, in folder order then name order."""
    return [path for folder in story_dirs(base) for path in sorted(folder.glob("US-*.md"))]


def change_story_paths(base: Path, change_id: str) -> list[Path]:
    """The `US-*.md` a change wrote: those of its own backlog folder while it is open. After close they sit in the
    project backlog, so a closed change owns the project stories whose frontmatter says `change: <id>`."""
    change_id = change_id.upper()
    if layout.ACTIVE == "legacy" or _is_closed(base, change_id):
        found: list[Path] = []
        for path in sorted(layout.artifact_path(base, "backlog_dir").glob("US-*.md")):
            try:
                front = parse_frontmatter(path.read_text(encoding="utf-8"))
            except OSError:
                continue
            if str(front.get("change", "")).strip().upper() == change_id:
                found.append(path)
        return found
    return sorted(change_backlog_dir(base, change_id).glob("US-*.md"))


def enabler_key(title: str) -> str:
    return f"ENABLER:{title.strip()}"


def ensure_story_ids_seeded(project_id: str, base: Path) -> None:
    """Seed the US family from the stories on disk, once, before any id is assigned."""
    if id_registry.family_seeded(project_id, "US"):
        return
    readiness = read_json(layout.artifact_path(base, "implementation_readiness"), {})
    units_by_story = {
        str(item.get("story_id", "")): str(item.get("source_unit", ""))
        for item in (readiness.get("stories", []) if isinstance(readiness, dict) else [])
        if isinstance(item, dict)
    }
    issued: dict[str, str] = {}
    for path in all_story_paths(base):
        text = path.read_text(encoding="utf-8")
        front = parse_frontmatter(text)
        story_id = str(front.get("id", path.stem)).strip() or path.stem
        if str(front.get("type", "")).strip() == "cross_cutting_enabler":
            match = _HEADING.search(text)
            if match:
                issued.setdefault(enabler_key(match.group(1)), story_id)
            continue
        unit = str(front.get("source_unit", "")).strip()
        if not _SPEC_UNIT.match(unit):
            unit = units_by_story.get(story_id, "")
        if not _SPEC_UNIT.match(unit):
            unit = next((str(t) for t in front.get("trace", []) or [] if _SPEC_UNIT.match(str(t))), "")
        if _SPEC_UNIT.match(unit):
            issued.setdefault(unit, story_id)
    id_registry.seed_family(project_id, "US", issued)


def with_modificada_por(text: str, ids: list[str]) -> str:
    """The story's text with `modificada_por` set to `ids` (removed when empty); nothing else changes."""
    bounds = frontmatter_bounds(text)
    if bounds is None:
        return text
    start, end = bounds
    out: list[str] = []
    skipping = False
    for line in text[start:end].split("\n"):
        if line.startswith("modificada_por:"):
            skipping = True
            continue
        if skipping and line.startswith("  - "):
            continue
        skipping = False
        out.append(line)
    if ids:
        out += ["modificada_por:", *[f"  - {sid}" for sid in ids]]
    return text[:start] + "\n".join(out) + text[end:]


def carry_modificada_por(path: Path, rendered: str) -> str:
    """IMP-393: a project story re-rendered by /backlog keeps the `modificada_por` its file already had
    (the change stories that modify it). A story without that key renders byte-identical."""
    try:
        current = parse_frontmatter(path.read_text(encoding="utf-8")).get("modificada_por", [])
    except OSError:
        return rendered
    ids = [str(i) for i in current] if isinstance(current, list) else ([str(current)] if current else [])
    return with_modificada_por(rendered, ids) if ids else rendered
