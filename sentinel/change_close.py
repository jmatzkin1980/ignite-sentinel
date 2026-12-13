"""R-b (0.56.0, spec §5): `/change PROJECT --close CHG-NNN --by NAME`.

A change is a unit with a life: it opens with `/ingest --change`, matures, and closes. Closing checks five gates
(quality, blocking gaps, sources, impact cells, the seal), seals the brief, writes the close record into `CHANGE.md`,
moves the change's epic and stories into the project backlog (tagged `change: CHG-NNN`, in the project's numbering),
and marks the change `closed`: every later mutating command with `--change CHG-NNN` is refused.
Spec units and the slice plan stay in the change folder (units are history; the graph resolves them by id).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, TypedDict

from .core import layout
from .core.io import move
from .core.markdown import parse_frontmatter
from .core.time import utc_now
from .errors import GateRefusal, InputError, WorkspaceBusy

_CHANGE_ID = re.compile(r"^CHG-\d{3,}$")
_UNIT_PREFIX = "SPEC-U-"
_STORY_PREFIX = "US-"
_RULE_PREFIXES = ("RULE-", "RN-", "BR-")

TEXT = {
    "es": {
        "refused": "{cid} no se puede cerrar: {n} condición(es) sin cumplir. {detail}",
        "miss": "{gate}: {what} (corré {command})",
        "quality": "no hay una auditoría de calidad vigente de las historias",
        "gaps": "preguntas bloqueantes abiertas sin diferir con motivo: {ids}",
        "sources": "fuentes sin cerrar: {ids}",
        "impact": "celdas de impacto pendientes: {ids}",
        "seal": "el brief sellado no está al día y el export final lo rechaza: {why}",
        "closed": "{cid} ya está cerrado ({date}): es de solo lectura",
        "read_only": "{cid} está cerrado ({date}): es de solo lectura",
        "move_failed": "{cid} no se cerró: no se pudo mover un archivo ({error}); lo movido volvió a su lugar. Cerrá el programa que lo tiene abierto y corré el cierre de nuevo",
        "by": "/change --close necesita --by NOMBRE: quién cierra el cambio",
        "conflict": "{cid} no se cierra: el backlog del proyecto ya tiene {files}; nada se movió",
        "unknown": "{cid} no es un cambio de {pid}",
        "reason": "TEXTO",
    },
    "en": {
        "refused": "{cid} cannot be closed: {n} unmet condition(s). {detail}",
        "miss": "{gate}: {what} (run {command})",
        "quality": "there is no current quality audit of the stories",
        "gaps": "blocking questions open and not deferred with a reason: {ids}",
        "sources": "sources not closed: {ids}",
        "impact": "impact cells still pending: {ids}",
        "seal": "the sealed brief is not current and the final export refuses it: {why}",
        "closed": "{cid} is already closed ({date}): it is read-only",
        "read_only": "{cid} is closed ({date}): read-only",
        "move_failed": "{cid} was not closed: a file could not be moved ({error}); what had moved is back in place. Close the program that holds it open and run the close again",
        "by": "/change --close needs --by NAME: who closes the change",
        "conflict": "{cid} is not closed: the project backlog already has {files}; nothing moved",
        "unknown": "{cid} is not a change of {pid}",
        "reason": "TEXT",
    },
}


class GateMiss(TypedDict):
    gate: str
    missing: list[str]
    command: str


# --- the closed state ----------------------------------------------------------------------------------------------


def is_closed(state: dict[str, Any] | None, change_id: str) -> bool:
    """True when `state["changes"][change_id]` is closed (the state is the single place that says it)."""
    record = ((state or {}).get("changes") or {}).get(str(change_id).upper())
    return isinstance(record, dict) and str(record.get("status", "")).lower() == "closed"


def closed_date(state: dict[str, Any] | None, change_id: str) -> str:
    record = ((state or {}).get("changes") or {}).get(str(change_id).upper()) or {}
    return str(record.get("closed_at", ""))[:10]


def _language(project_id: str, change_id: str | None = None) -> str:
    from .changes import refusal_language

    try:
        return "es" if refusal_language(project_id, change_id or "") == "es" else "en"
    except Exception:  # noqa: BLE001 - a refusal never fails on the language it speaks
        return "en"


def refuse_if_closed(command: str, project_id: str, change_id: str | None, state: dict[str, Any] | None = None) -> None:
    """A mutating command of a closed change is refused (read-only after the close). READ_ONLY commands never reach here."""
    if not change_id:
        return
    from .commands import MUTATING_COMMANDS

    if command not in MUTATING_COMMANDS:
        return
    if state is None:
        from .core.state import read_state

        state = read_state(project_id, {})
    cid = str(change_id).upper()
    if is_closed(state, cid):
        text = TEXT[_language(project_id, cid)]["read_only"].format(cid=cid, date=closed_date(state, cid))
        raise GateRefusal(text, next_step=f"/status {project_id} --change {cid}")


# --- the gates -----------------------------------------------------------------------------------------------------


def _change_rows(project_id: str, change: dict) -> list[dict]:
    from .sources import load_source_manifest

    wanted = {str(item) for item in change.get("sources") or []}
    return [row for row in load_source_manifest(project_id).get("registry", []) if str(row.get("id")) in wanted]


def _open_blocking_gaps(project_id: str, change_id: str, change: dict) -> tuple[list[str], list[dict[str, str]]]:
    """(blocking gaps open and not deferred, the open gaps deferred with a reason as operational)."""
    from .changes import change_gaps_path
    from .gaps import BLOCKING_GAP_STATUSES, blocking_severities, is_blocking, parse_gap_rows
    from .workspace import load_config, workspace_path

    path = change_gaps_path(workspace_path(project_id), change_id)
    rows = parse_gap_rows(path.read_text(encoding="utf-8-sig")) if path.is_file() else []
    severities = blocking_severities(load_config(project_id))
    classed = change.get("gap_impact") or {}
    held: list[str] = []
    deferred: list[dict[str, str]] = []
    for row in rows:
        gap_id = str(row.get("id", "")).strip().strip("`")
        if gap_id in ("", "NONE"):
            continue
        status = str(row.get("status", "OPEN")).strip("`").upper()
        mark = classed.get(gap_id) or {}
        reason = str(mark.get("reason", "")).strip()
        is_deferred = mark.get("impact") == "operativo" and bool(reason)
        if status in BLOCKING_GAP_STATUSES and is_deferred:
            deferred.append({"gap": gap_id, "reason": reason})
        if is_blocking(row, severities, BLOCKING_GAP_STATUSES) and not is_deferred:
            held.append(gap_id)
    return held, deferred


def _seal_miss(project_id: str, change_id: str) -> str:
    """"" when the final export would pass (or the seal is current); the refusal text otherwise. Writes nothing."""
    from .export import _check_final_change, _sealed_final_current

    if _sealed_final_current(project_id, change_id):
        return ""
    try:
        _check_final_change(project_id, change_id)
    except GateRefusal as exc:
        return str(exc)
    return ""


def close_gates(project_id: str, change_id: str) -> list[GateMiss]:
    """Every gate of the close, all evaluated; each miss names what is missing and the command that fixes it."""
    from .changes import get_change
    from .readiness_verdict import _change_quality_old
    from .source_routing import pending_cells

    change = get_change(project_id, change_id)
    text = TEXT[_language(project_id, change_id)]
    misses: list[GateMiss] = []
    if not change.get("quality") or _change_quality_old(project_id, change_id, change):
        misses.append({"gate": "quality", "missing": [text["quality"]], "command": f"/quality {project_id} --change {change_id}"})
    held, _deferred = _open_blocking_gaps(project_id, change_id, change)
    if held:
        misses.append({"gate": "gaps", "missing": held, "command": f"/resolve-gaps {project_id} --change {change_id}"})
    rows = _change_rows(project_id, change)
    open_rows = [str(row["id"]) for row in rows if row.get("lifecycle") != "closed"]
    if open_rows:
        misses.append({"gate": "sources", "missing": open_rows, "command": f"/sources {project_id} --id {open_rows[0]} --close"})
    cells = [f"{row['id']}:{cell['document']}/{cell['section']}" for row in rows for cell in pending_cells(row)]
    if cells:
        first_id, _, first_cell = cells[0].partition(":")
        misses.append({"gate": "impact", "missing": cells,
                       "command": f"/sources {project_id} --id {first_id} --cell {first_cell} --mark reviewed "
                                  f"--reason \"{text['reason']}\""})
    why = _seal_miss(project_id, change_id)
    if why:
        misses.append({"gate": "seal", "missing": [why],
                       "command": f"/export {project_id} --artifact brief --change {change_id} --final"})
    return misses


def _refusal(project_id: str, change_id: str, misses: list[GateMiss]) -> GateRefusal:
    text = TEXT[_language(project_id, change_id)]
    lines = [text["miss"].format(gate=miss["gate"], command=miss["command"],
                                 what=text[miss["gate"]].format(ids=", ".join(miss["missing"]), why=", ".join(miss["missing"])))
             for miss in misses]
    return GateRefusal(text["refused"].format(cid=change_id, n=len(misses), detail=" | ".join(lines)),
                       next_step=misses[0]["command"])


# --- the close -----------------------------------------------------------------------------------------------------


def _frontmatter_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value).strip()] if value else []


def collect_supersedes(project_id: str, change_id: str) -> dict[str, list[str]]:
    """What of the project the change replaces: the `modifica` ids of its stories, by id prefix, and its decisions."""
    from .decision_memory import closed_decisions, decision_id
    from .story_ids import change_story_paths
    from .workspace import workspace_path

    found: dict[str, list[str]] = {"units": [], "stories": [], "rules": [], "decisions": []}
    for path in change_story_paths(workspace_path(project_id), change_id):
        front = parse_frontmatter(path.read_text(encoding="utf-8"))
        for item in _frontmatter_list(front.get("modifica")):
            if item.startswith(_UNIT_PREFIX):
                found["units"].append(item)
            elif item.startswith(_STORY_PREFIX):
                found["stories"].append(item)
            elif item.startswith(_RULE_PREFIXES):
                found["rules"].append(item)
    found["decisions"] = [decision_id(change_id, str(row["id"])) for row in closed_decisions(project_id, change_id)]
    return {key: sorted(dict.fromkeys(values)) for key, values in found.items()}


def _items_to_move(base: Path, change_id: str) -> list[tuple[str, Path, Path]]:
    """(name, from, to): the epic and every story of the change, from its folder to the project backlog."""
    from .compilers.change_backlog import epic_id_for
    from .story_ids import change_item_path, change_story_paths

    project_dir = layout.artifact_path(base, "backlog_dir")
    items = [(epic_id_for(change_id), change_item_path(base, change_id, epic_id_for(change_id)))]
    items += [(path.stem, path) for path in change_story_paths(base, change_id)]
    return [(name, source, project_dir / f"{name}.md") for name, source in items if source.is_file()]


def _reindex_moved(project_id: str, moved: list[tuple[str, Path, Path]], change_id: str) -> None:
    from .memory import shared_broker

    broker = shared_broker(project_id)
    story_ids = [name for name, _s, _t in moved if name.startswith(_STORY_PREFIX)]
    for name, _source, target in moved:
        kind = "user_story" if name in story_ids else "epic"
        trace = [name, change_id, *story_ids] if kind == "epic" else [name, change_id]
        broker.index_artifact(name, kind, target, target.read_text(encoding="utf-8"), trace_ids=trace)


def close_change(project_id: str, change_id: str, by: str) -> dict[str, Any]:
    """The close of one change; returns the close record. Refuses (a GateRefusal, exit 4) with every unmet gate and its command."""
    from .changes import get_change
    from .core.graph import load_graph, save_graph
    from .core.paths import workspace_relative
    from .core.state import read_state, update_state
    from .workspace import workspace_path

    change_id = str(change_id).strip().upper()
    if not _CHANGE_ID.match(change_id):
        raise InputError(f"--close takes a change id (CHG-NNN), not {change_id!r}")
    es = _language(project_id, change_id) == "es"
    text = TEXT["es" if es else "en"]
    if not str(by or "").strip():
        raise InputError(text["by"])
    base = workspace_path(project_id)
    state = read_state(project_id, {})
    if change_id not in (state.get("changes") or {}):
        get_change(project_id, change_id)  # the standard refusal naming the known changes
    if is_closed(state, change_id):
        raise GateRefusal(text["closed"].format(cid=change_id, date=closed_date(state, change_id)),
                          next_step=f"/status {project_id} --change {change_id}")
    misses = close_gates(project_id, change_id)
    if misses:
        raise _refusal(project_id, change_id, misses)
    moves = _items_to_move(base, change_id)
    taken = [target.name for _n, _s, target in moves if target.exists()]
    if taken:
        raise GateRefusal(text["conflict"].format(cid=change_id, files=", ".join(taken)), next_step=f"/status {project_id} --change {change_id}")

    from .export import _sealed_final_current, export_artifact

    if not _sealed_final_current(project_id, change_id):  # ruling Q3: the close seals by calling the final export itself
        try:
            export_artifact(project_id, "brief", final=True, change_id=change_id)
        except GateRefusal as exc:
            raise _refusal(project_id, change_id, [{"gate": "seal", "missing": [str(exc)],
                                                    "command": f"/export {project_id} --artifact brief --change {change_id} --final"}]) from exc
    change = get_change(project_id, change_id)
    sealed = str((change.get("final_export") or {}).get("path", ""))
    supersedes = collect_supersedes(project_id, change_id)
    _held, deferred = _open_blocking_gaps(project_id, change_id, change)

    moved_paths: list[str] = []
    done: list[tuple[Path, Path]] = []
    try:
        for _name, source, target in moves:
            move(source, target)
            done.append((source, target))
            moved_paths.append(target.relative_to(base).as_posix())
    except (OSError, WorkspaceBusy) as exc:  # nothing is lost: what moved goes back, and the close can be run again
        for source, target in reversed(done):
            move(target, source)
        raise WorkspaceBusy(text["move_failed"].format(cid=change_id, error=exc),
                            next_step=f"/change {project_id} --close {change_id} --by NAME") from exc
    graph = load_graph(project_id)
    new_rel = {name: target.relative_to(base).as_posix() for name, _s, target in moves}
    by_old = {source.relative_to(base).as_posix().casefold(): target.relative_to(base).as_posix() for _n, source, target in moves}
    for node in graph.get("nodes", []):
        stored = workspace_relative(project_id, str(node.get("path") or "")).replace("\\", "/").casefold() if node.get("path") else ""
        if node.get("id") in new_rel:
            node["path"] = new_rel[str(node["id"])]
        elif stored in by_old:  # every node that cites a moved file (the AC-NNN nodes cite their story)
            node["path"] = by_old[stored]
        elif node.get("id") == change_id and node.get("type") == "change":
            node["status"] = "closed"
    save_graph(project_id, graph)
    from .change_release import relink_release_stories

    relink_release_stories(base, change_id)

    record = {"supersedes": supersedes, "moved": moved_paths, "sealed": sealed, "deferred": deferred}
    changes = {key: dict(value) for key, value in (read_state(project_id, {}).get("changes") or {}).items()}
    changes[change_id].update(status="closed", closed_at=utc_now(), closed_by=str(by).strip(), close=record)
    update_state(project_id, changes=changes)
    _reindex_moved(project_id, moves, change_id)

    from .backlog.rollup import backlog_status
    from .layout_index import refresh_indexes

    backlog_status(project_id)  # the board lists the moved stories
    refresh_indexes(project_id)  # CHANGE.md carries the close record
    return {"project_id": project_id, "change_id": change_id, "status": "closed", "closed_at": changes[change_id]["closed_at"],
            "closed_by": changes[change_id]["closed_by"], **record}
