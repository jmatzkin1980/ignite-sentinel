"""R-b (0.56.0, spec §5): `/change PROJECT --close CHG-NNN --by NAME`.

A change is a unit with a life: it opens with `/ingest --change`, matures, and closes. Closing checks five gates
(quality, blocking gaps, sources, impact cells, the seal), seals the brief, writes the close record into `CHANGE.md`,
moves the change's epic and stories into the project backlog (tagged `change: CHG-NNN`, in the project's numbering),
and marks the change `closed`: every later mutating command with `--change CHG-NNN` is refused.
Spec units and the slice plan stay in the change folder (units are history; the graph resolves them by id).
"""
from __future__ import annotations

import copy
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
        "hand_edit": "archivos del cambio editados fuera del CLI (sus bytes difieren de lo que produjo el último comando): {ids}; revertí la edición o llevá el cambio por el comando dueño",
        "closed": "{cid} ya está cerrado ({date}): es de solo lectura",
        "read_only": "{cid} está cerrado ({date}): es de solo lectura",
        "move_failed": "{cid} no se cerró: no se pudo mover un archivo ({error}); lo movido volvió a su lugar. Cerrá el programa que lo tiene abierto y corré el cierre de nuevo",
        "by": "/change --close necesita --by NOMBRE: quién cierra el cambio",
        "conflict": "{cid} no se cierra: el backlog del proyecto ya tiene {files}; nada se movió",
        "unknown": "{cid} no es un cambio de {pid}",
        "reason": "TEXTO",
        "export_closed": "{cid} está cerrado ({date}): es de solo lectura; lo único que /export entrega es la copia de su brief sellado: {command}",
        "sealed_missing": "{cid} está cerrado pero su brief sellado no está ({path}): no se re-genera",
        "sealed_tampered": "{cid} está cerrado y su brief sellado ({path}) no es el que registró el cierre (se editó): no se entrega ni se re-genera",
        "row_read_only": "{sid} es una fuente de {cid}, que está cerrado ({date}): es de solo lectura",
        "rollback_failed": "{cid} no se cerró: no se pudo mover un archivo ({error}) y tampoco volver todo a su lugar. Quedaron fuera de lugar: {stuck}. Movelos a mano a la ruta indicada y corré el cierre de nuevo",
        "after_failed": "{cid} no se cerró: falló un paso después de mover el backlog ({error}); {undo}",
        "undone": "lo movido volvió a su lugar y el estado quedó como estaba",
        "undo_failed": "y no se pudo deshacer todo ({rollback}). Quedaron fuera de lugar: {stuck}",
    },
    "en": {
        "refused": "{cid} cannot be closed: {n} unmet condition(s). {detail}",
        "miss": "{gate}: {what} (run {command})",
        "quality": "there is no current quality audit of the stories",
        "gaps": "blocking questions open and not deferred with a reason: {ids}",
        "sources": "sources not closed: {ids}",
        "impact": "impact cells still pending: {ids}",
        "seal": "the sealed brief is not current and the final export refuses it: {why}",
        "hand_edit": "change files edited outside the CLI (their bytes differ from what the last command produced): {ids}; revert the edit or carry the change through the owning command",
        "closed": "{cid} is already closed ({date}): it is read-only",
        "read_only": "{cid} is closed ({date}): read-only",
        "move_failed": "{cid} was not closed: a file could not be moved ({error}); what had moved is back in place. Close the program that holds it open and run the close again",
        "by": "/change --close needs --by NAME: who closes the change",
        "conflict": "{cid} is not closed: the project backlog already has {files}; nothing moved",
        "unknown": "{cid} is not a change of {pid}",
        "reason": "TEXT",
        "export_closed": "{cid} is closed ({date}): read-only; the one thing /export hands out is the copy of its sealed brief: {command}",
        "sealed_missing": "{cid} is closed but its sealed brief is missing ({path}): it is not re-rendered",
        "sealed_tampered": "{cid} is closed and its sealed brief ({path}) is not the one the close recorded (it was edited): it is neither handed out nor re-rendered",
        "row_read_only": "{sid} is a source of {cid}, which is closed ({date}): read-only",
        "rollback_failed": "{cid} was not closed: a file could not be moved ({error}) and not everything could be moved back. Out of place: {stuck}. Move them by hand to the path shown and run the close again",
        "after_failed": "{cid} was not closed: a step after moving the backlog failed ({error}); {undo}",
        "undone": "what had moved is back in place and the state is as it was",
        "undo_failed": "and not everything could be undone ({rollback}). Out of place: {stuck}",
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


def refuse_if_closed(command: str, project_id: str, change_id: str | None, state: dict[str, Any] | None = None,
                     artifact: str | None = None, fmt: str | None = None) -> None:
    """A mutating command of a closed change is refused (read-only after the close). READ_ONLY commands never reach here.

    0.58.0 (owner ruling 3): `/export --artifact brief` (md) is the exception, it hands out the sealed copy
    (`sealed_copy`); any other export names that command in its refusal."""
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
        if command == "export":
            if is_sealed_copy_request(artifact, fmt):
                return
            refuse_closed_export(project_id, cid, state)
        text = TEXT[_language(project_id, cid)]["read_only"].format(cid=cid, date=closed_date(state, cid))
        raise GateRefusal(text, next_step=f"/status {project_id} --change {cid}")


# --- 0.58.0 (owner ruling 3): /export --change on a closed change hands out its sealed brief -------------------------


def is_sealed_copy_request(artifact: str | None, fmt: str | None) -> bool:
    """The one export a closed change still answers: its sealed form (`--artifact brief`, md), copied, never re-rendered."""
    return str(artifact or "").lower() == "brief" and str(fmt or "md").lower() == "md"


def sealed_copy_command(project_id: str, change_id: str) -> str:
    return f"/export {project_id} --artifact brief --change {str(change_id).upper()}"


def file_sha256(path: Path) -> str:
    """The raw bytes' sha256 (no line-ending folding): a sealed copy is byte-identical or it is not handed out."""
    import hashlib

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def refuse_closed_export(project_id: str, change_id: str, state: dict[str, Any] | None = None) -> None:
    """Any other export of a closed change is refused (exit 4); the message names the sealed copy command."""
    if state is None:
        from .core.state import read_state

        state = read_state(project_id, {})
    cid = str(change_id).upper()
    command = sealed_copy_command(project_id, cid)
    text = TEXT[_language(project_id, cid)]["export_closed"].format(cid=cid, date=closed_date(state, cid), command=command)
    raise GateRefusal(text, next_step=command)


def sealed_copy(project_id: str, change_id: str) -> dict[str, Any]:
    """`/export P --artifact brief --change CID` on a closed change: the sealed brief the close recorded, byte for byte.

    The copy goes to the project's export folder as `<CID>-project-brief.md` (outside the closed change's folders, which
    are read-only); when that path is the sealed file itself (the 0.5x layout keeps both in one folder) nothing is
    written. Refused (exit 4, nothing written) when the sealed file is missing or its bytes are not the ones the close
    recorded (`close.sealed_sha256`, else `final_export.file_sha256`). A close made before 0.58.0 recorded no hash of the
    file: the copy is handed out with `verified: false`. Never renders, never touches state.json."""
    from .core.io import copy_file
    from .core.paths import workspace_relative
    from .core.state import read_state
    from .workspace import workspace_path

    cid = str(change_id).upper()
    state = read_state(project_id, {})
    record = ((state.get("changes") or {}).get(cid) or {})
    close = record.get("close") or {}
    final = record.get("final_export") or {}
    text = TEXT[_language(project_id, cid)]
    base = workspace_path(project_id)
    rel_sealed = str(close.get("sealed") or final.get("path") or "")
    sealed = base / rel_sealed if rel_sealed else layout.artifact_path(base, "sealed_change_brief", change=cid)
    next_step = f"/status {project_id} --change {cid}"
    if not sealed.is_file():
        raise GateRefusal(text["sealed_missing"].format(cid=cid, path=workspace_relative(project_id, sealed)), next_step=next_step)
    recorded = str(close.get("sealed_sha256") or final.get("file_sha256") or "")
    actual = file_sha256(sealed)
    if recorded and recorded != actual:
        raise GateRefusal(text["sealed_tampered"].format(cid=cid, path=workspace_relative(project_id, sealed)), next_step=next_step)
    target = layout.artifact_path(base, "exports_dir") / f"{cid}-project-brief.md"
    if target.resolve() != sealed.resolve():
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_file(sealed, target)
    return {"project_id": project_id, "artifact": "brief", "format": "md", "change_id": cid, "sealed_copy": True,
            "source": workspace_relative(project_id, sealed), "path": target.as_posix(), "sha256": actual,
            "verified": bool(recorded), "deliverable": "final"}


# --- 0.58.0 (owner ruling 4, Q1 = A + C): a closed change's sources are read-only ------------------------------------

_PROJECT = ""  # the scope of a path in the project's own folders (not under 4_changes/)


def _row_scopes(base: Path, row: dict[str, Any]) -> set[str]:
    """The scopes of the row's paths inside the workspace: `CHG-NNN` for a change folder, `_PROJECT` for the project's
    own folders. A path outside the workspace (a library file, an outside original) has no scope here."""
    from .core.paths import workspace_relative

    scopes: set[str] = set()
    for key in row.get("paths") or []:
        text = str(key).replace("\\", "/")
        rel_path = workspace_relative(base.name, text)  # wherever the process runs (an MCP server's cwd is not the repo)
        if rel_path == text or rel_path.startswith("workspaces/"):  # outside the workspace (a library file, an original)
            continue
        scopes.add(layout.change_for_path(rel_path) or _PROJECT)
    return scopes


def _closed_ids(state: dict[str, Any]) -> list[str]:
    return [str(cid).upper() for cid in (state.get("changes") or {}) if is_closed(state, str(cid))]


def closed_change_of_row(project_id: str, row: dict[str, Any] | None, state: dict[str, Any] | None = None) -> str | None:
    """The closed change that freezes `row`, or None when the row is mutable.

    Frozen (ruling Q1 = A): a row whose file lives under a closed change's folder (`layout.change_for_path`), and a row
    listed in `state.changes[*].sources` only by closed changes. Still mutable: a row with a path in the project's own
    folders (the project uses it) and a row an open change uses (by its folder or its `sources` list)."""
    if not isinstance(row, dict):
        return None
    if state is None:
        from .core.state import read_state

        state = read_state(project_id, {})
    closed = _closed_ids(state)
    if not closed:
        return None
    from .workspace import workspace_path

    scopes = _row_scopes(workspace_path(project_id), row)
    if _PROJECT in scopes:
        return None
    row_id = str(row.get("id", ""))
    listed = {str(cid).upper() for cid, record in (state.get("changes") or {}).items()
              if isinstance(record, dict) and row_id in {str(item) for item in record.get("sources") or []}}
    users = scopes | listed
    if any(cid not in closed for cid in users):
        return None
    frozen = sorted(cid for cid in users if cid in closed)
    return frozen[0] if frozen else None


def closed_scope_of_path(project_id: str, key: str, state: dict[str, Any] | None = None) -> str | None:
    """The closed change whose folder holds `key` (a registry key or a path), or None: a new file there is refused."""
    from .workspace import workspace_path

    scopes = _row_scopes(workspace_path(project_id), {"paths": [key]})
    candidates = [scope for scope in scopes if scope]
    if not candidates:
        return None
    if state is None:
        from .core.state import read_state

        state = read_state(project_id, {})
    return next((cid for cid in candidates if is_closed(state, cid)), None)


def frozen_row_refusal(project_id: str, source_id: str, change_id: str, state: dict[str, Any] | None = None) -> GateRefusal:
    if state is None:
        from .core.state import read_state

        state = read_state(project_id, {})
    cid = str(change_id).upper()
    text = TEXT[_language(project_id, cid)]["row_read_only"].format(sid=source_id, cid=cid, date=closed_date(state, cid))
    return GateRefusal(text, next_step=f"/status {project_id} --change {cid}")


def refuse_frozen_row(project_id: str, row: dict[str, Any] | None, state: dict[str, Any] | None = None) -> None:
    """Refuse (GateRefusal, exit 4) a mutation of a row a closed change froze; nothing is written."""
    if state is None and isinstance(row, dict):
        from .core.state import read_state

        state = read_state(project_id, {})
    cid = closed_change_of_row(project_id, row, state)
    if cid:
        raise frozen_row_refusal(project_id, str((row or {}).get("id", "")), cid, state)


def refuse_closed_path(project_id: str, key: str, source_id: str = "", state: dict[str, Any] | None = None) -> None:
    """Refuse registering a file under a closed change's folder (a new row there would reopen the change)."""
    cid = closed_scope_of_path(project_id, key, state)
    if cid:
        raise frozen_row_refusal(project_id, source_id or Path(str(key)).name, cid, state)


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


def _owning_command(project_id: str, change_id: str, rel: str) -> str:
    """The Sentinel command that owns a governed file of the change (the same owners as `sentinel.governed_artifacts`)."""
    flag = f"{project_id} --change {change_id}"
    if rel.endswith("/brief/project-brief.md"):
        return f"/brief {flag}"
    if "/prd/" in rel or "/specs/" in rel:
        return f"/specs {flag}"
    return f"/gaps {flag}"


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
    from .protocols import hand_edited_artifacts

    edited = [rel for rel in hand_edited_artifacts(project_id) if rel.startswith(f"4_changes/{change_id}/") and "/backlog/" not in rel]  # rel-061 D-6
    if edited:
        misses.append({"gate": "hand_edit", "missing": edited, "command": _owning_command(project_id, change_id, edited[0])})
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


def _move_back(done: list[tuple[Path, Path]]) -> list[tuple[Path, Path]]:
    """Move each (source, target) of `done` back, newest first, every one tried; returns the pairs still out of place."""
    stuck: list[tuple[Path, Path]] = []
    for source, target in reversed(done):
        try:
            move(target, source)
        except (OSError, WorkspaceBusy):
            stuck.append((source, target))
    return stuck


def _stuck_text(base: Path, stuck: list[tuple[Path, Path]]) -> str:
    def rel_of(path: Path) -> str:
        try:
            return path.relative_to(base).as_posix()
        except ValueError:
            return path.as_posix()

    return ", ".join(f"{rel_of(target)} -> {rel_of(source)}" for source, target in stuck)


def _undo_close(project_id: str, change_id: str, base: Path, done: list[tuple[Path, Path]], graph: dict,
                changes: dict) -> dict[str, Any]:
    """Undo a close that failed after its moves: the files back, the graph and the changes of state.json as they were,
    the release index relinked. Every step is tried; returns {"stuck": pairs out of place, "errors": what failed}."""
    from .change_release import relink_release_stories
    from .core.graph import save_graph
    from .core.state import update_state

    errors: list[str] = []
    stuck = _move_back(done)
    for name, call in (("graph", lambda: save_graph(project_id, graph)),
                       ("state", lambda: update_state(project_id, changes=changes)),
                       ("release index", lambda: relink_release_stories(base, change_id))):
        try:
            call()
        except Exception as exc:  # noqa: BLE001 - collected and reported with the original failure
            errors.append(f"{name}: {exc}")
    return {"stuck": stuck, "errors": errors}


def close_change(project_id: str, change_id: str, by: str) -> dict[str, Any]:
    """The close of one change; returns the close record. Refuses (a GateRefusal, exit 4) with every unmet gate and its command."""
    from .changes import get_change
    from .core.graph import load_graph, save_graph
    from .core.paths import workspace_relative
    from .core.state import read_state, update_state
    from .workspace import workspace_path

    change_id = str(change_id).strip().upper()
    if not _CHANGE_ID.match(change_id):
        from .core.text import project_language

        raise InputError(f"--close recibe un id de cambio (CHG-NNN), no {change_id!r}" if project_language(project_id) == "es"
                         else f"--close takes a change id (CHG-NNN), not {change_id!r}")  # H29a-A9: workspace language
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
        stuck = _move_back(done)
        if stuck:
            raise WorkspaceBusy(text["rollback_failed"].format(cid=change_id, error=exc, stuck=_stuck_text(base, stuck)),
                                next_step=f"/change {project_id} --close {change_id} --by NAME") from exc
        raise WorkspaceBusy(text["move_failed"].format(cid=change_id, error=exc),
                            next_step=f"/change {project_id} --close {change_id} --by NAME") from exc
    graph_before = load_graph(project_id)
    graph_snapshot = copy.deepcopy(graph_before)
    changes_before = {key: dict(value) for key, value in (read_state(project_id, {}).get("changes") or {}).items()}
    try:  # 0.58.0: the steps that make the close (graph, release index, state) undo with the moves when one fails
        graph = graph_before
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
        sealed_file = base / sealed if sealed else None
        if sealed_file is not None and sealed_file.is_file():
            record["sealed_sha256"] = file_sha256(sealed_file)  # what /export --change hands out after the close
        changes = {key: dict(value) for key, value in changes_before.items()}
        changes[change_id].update(status="closed", closed_at=utc_now(), closed_by=str(by).strip(), close=record)
        update_state(project_id, changes=changes)
    except Exception as exc:  # noqa: BLE001 - every failure undoes what it can and says what it could not
        problems = _undo_close(project_id, change_id, base, done, graph_snapshot, changes_before)
        if problems["stuck"] or problems["errors"]:
            undo = text["undo_failed"].format(rollback="; ".join(problems["errors"]) or "-",
                                              stuck=_stuck_text(base, problems["stuck"]) or "-")
        else:
            undo = text["undone"]
        raise WorkspaceBusy(text["after_failed"].format(cid=change_id, error=exc, undo=undo),
                            next_step=f"/change {project_id} --close {change_id} --by NAME") from exc

    # the close is made: what follows is derived (memory, board, CHANGE.md) and rebuilt by its own command when it fails
    warnings: list[dict[str, str]] = []
    from .backlog.rollup import backlog_status
    from .layout_index import refresh_indexes

    for step, command, call in (
            ("reindex", f"/reindex {project_id}", lambda: _reindex_moved(project_id, moves, change_id)),
            ("backlog-status", f"/backlog-status {project_id}", lambda: backlog_status(project_id)),  # the board lists the moved stories
            ("indexes", f"/status {project_id} --change {change_id}", lambda: refresh_indexes(project_id))):  # CHANGE.md: the record
        try:
            call()
        except Exception as exc:  # noqa: BLE001 - reported, never silent; the close itself stands
            warnings.append({"step": step, "error": str(exc), "command": command})
    if warnings:
        record = {**record, "warnings": warnings}
    return {"project_id": project_id, "change_id": change_id, "status": "closed", "closed_at": changes[change_id]["closed_at"],
            "closed_by": changes[change_id]["closed_by"], **record}
