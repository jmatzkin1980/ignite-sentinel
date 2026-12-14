"""R-b (0.56.0, spec §11): `/migrate` upgrades a layout-2 workspace to layout 3.

The one step: the epic (`EPIC-CHG-NNN.md`) and the stories (`US-*.md` with `change: CHG-NNN` in their frontmatter) of every
change that is still open move from the project backlog (`3_deliverables/backlog/`) into the folder of their change
(`4_changes/CHG-NNN/3_deliverables/backlog/`). Ids never change. The stories of a closed change stay in the project
backlog: that is where closing a change puts them.

Conservative on purpose, because it moves the user's files (the contract of `migrate.py`):

- without ``--apply`` only the report is written (``2_work/migration_report.md``, section "layout v3");
- a destination that already holds other content refuses before anything moves (exit 4, a `GateRefusal`);
- ``--apply`` writes a backup zip of every file it will move or rewrite first (``layout.rel("migration_v3_backup")``),
  journals the plan and each move done (``layout.rel("migration_v3_journal")``), so an interrupted run resumes;
- path strings that cite a moved file are rewritten as R41 says (a JSON file on its decoded strings, re-serialized in
  its own form; a recorded hash tied to a rewritten file follows its new hash); a citation no rule maps is listed;
- a second run is a no-op.

The steps of ``apply_v3`` (each journaled before it runs): 1 the plan, 2 the backup, 3 the moves, 4 the rewrites,
5 ``layout_version: 3`` in the state, 6 the generated indexes, the board and the memory.
"""
from __future__ import annotations

import hashlib
import os
import re
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import migrate as v2
from .core import layout
from .core.hashing import content_sha256
from .core.io import move, read_json, remove, write_bytes, write_json, write_text
from .core.markdown import parse_frontmatter
from .core.paths import forget_workspace
from .core.time import utc_now
from .errors import GateRefusal, InputError, WorkspaceBusy

FAIL_AFTER_MOVES: int | None = None  # test hook (read only with SENTINEL_TESTING=1): stop step 3 after this many moves
FAIL_AFTER_REWRITES: int | None = None  # the same for step 4
JOURNAL_VERSION = 1
SECTION = "## layout v3"

TEXT = {
    "es": {
        "title": "Migración al layout v3: {project}",
        "intro_dry": "Corrida en seco: no se movió nada. Para migrar: `/migrate {project} --apply`.",
        "intro_apply": "Migrado al layout v3. Copia de lo movido y reescrito: `{backup}`.",
        "moves": "Movimientos",
        "old": "Antes",
        "new": "Después",
        "why": "Por qué",
        "story": "historia de {change}, abierto",
        "epic": "épica de {change}, abierto",
        "rewrites": "Archivos con rutas reescritas",
        "unmapped": "Citas sin regla (quedaron como estaban)",
        "conflicts": "Conflictos",
        "notes": "Notas",
        "none": "- (ninguno)",
        "already": "El workspace ya está en el layout 3: nada que hacer.",
        "conflict": "/migrate no movió nada: {count} destino(s) del layout 3 ya existen con otro contenido: {files}",
        "conflict_next": "Resolvé esos archivos (el de la carpeta del cambio o el del backlog del proyecto) y corré "
                         "/migrate {project} --apply de nuevo.",
        "interrupted": "/migrate (layout 3) se interrumpió en el paso {step} ({detail}); no se perdió nada",
        "interrupted_next": "Cerrá el programa que tiene abierto el archivo (antivirus, OneDrive, editor) y corré "
                            "/migrate {project} --apply: retoma desde el journal.",
        "orphan": "{story} dice `change: {change}`, un cambio que el estado no conoce: queda en el backlog del proyecto.",
        "board_failed": "No se regeneró el tablero del backlog ({error}); corré /backlog-status {project}.",
        "reindex_failed": "No se actualizó la memoria ({error}); corré /reindex {project}.",
        "from_05x": "Después del layout v2, `--apply` hace un paso más (layout 3): mueve las historias y la épica de los "
                    "cambios abiertos a la carpeta de su cambio.",
        "no_workspace": "no hay un workspace migrado para {project}",
    },
    "en": {
        "title": "Layout v3 migration: {project}",
        "intro_dry": "Dry run: nothing was moved. To migrate: `/migrate {project} --apply`.",
        "intro_apply": "Migrated to layout v3. A copy of what moved and was rewritten: `{backup}`.",
        "moves": "Moves",
        "old": "Old",
        "new": "New",
        "why": "Why",
        "story": "story of {change}, open",
        "epic": "epic of {change}, open",
        "rewrites": "Files with rewritten paths",
        "unmapped": "Citations no rule maps (left as they were)",
        "conflicts": "Conflicts",
        "notes": "Notes",
        "none": "- (none)",
        "already": "The workspace is already at layout 3: nothing to do.",
        "conflict": "/migrate moved nothing: {count} destination(s) of layout 3 already exist with other content: {files}",
        "conflict_next": "Resolve those files (the one in the change folder or the one in the project backlog), then run "
                         "/migrate {project} --apply again.",
        "interrupted": "/migrate (layout 3) was interrupted at step {step} ({detail}); nothing was lost",
        "interrupted_next": "Close the program that holds the file open (antivirus, OneDrive, an editor), then run "
                            "/migrate {project} --apply: it resumes from the journal.",
        "orphan": "{story} says `change: {change}`, a change the state does not know: it stays in the project backlog.",
        "board_failed": "The backlog board was not regenerated ({error}); run /backlog-status {project}.",
        "reindex_failed": "The memory was not updated ({error}); run /reindex {project}.",
        "from_05x": "After layout v2, `--apply` takes one more step (layout 3): it moves the stories and the epic of the "
                    "open changes into their change folder.",
        "no_workspace": "there is no migrated workspace for {project}",
    },
}


@dataclass
class Move:
    old: str      # relative to the project folder, layout 2 form
    new: str      # relative to the project folder, layout 3 form
    id: str       # US-NNN or EPIC-CHG-NNN
    change: str   # CHG-NNN


@dataclass
class V3Plan:
    project_id: str
    client: str
    moves: list[Move]
    rewrites: list[str]
    conflicts: list[str]
    already: bool
    language: str = "en"
    resumed_step: int = 0
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "V3Plan":
        return cls(**{**data, "moves": [Move(**item) for item in data.get("moves", [])]})


def _text(language: str) -> dict[str, str]:
    return TEXT["es" if language == "es" else "en"]


def _journal_path(base: Path) -> Path:
    return layout.artifact_path(base, "migration_v3_journal")


def _write_journal(base: Path, journal: dict[str, Any]) -> None:
    write_json(_journal_path(base), journal, root=base)


# --- the rewrite of path strings ---------------------------------------------------------------------------------------

_WORK, _DELIVERABLES, _CHANGES = layout.DOORS[1], layout.DOORS[2], layout.DOORS[3]
_BACKLOG = layout.rel("backlog_dir")  # `<deliverables>/<backlog>`: the folder the stories leave
_BACKLOG_FOLDER = _BACKLOG.rsplit("/", 1)[-1]
_TAIL = re.compile(re.escape(_DELIVERABLES) + r"(?P<sep>[/\\]{1,2})" + re.escape(_BACKLOG_FOLDER)
                   + r"[/\\]{1,2}(?P<name>[A-Za-z0-9_\-]+)\.md", re.IGNORECASE)
_RELATIVE_HEAD = re.compile(r"(?:^|[^\w.\-/\\])(?:\.{1,2}[/\\]{1,2})+$")
_PATHLIKE = re.compile(re.escape(_DELIVERABLES), re.IGNORECASE)
_LOOKBEHIND = 400


def _prefixed_head(project_id: str) -> re.Pattern[str]:
    return re.compile(rf"workspaces[/\\]{{1,2}}(?:[^/\\\s`'\"]+[/\\]{{1,2}}projects[/\\]{{1,2}})?{re.escape(project_id)}"
                      rf"[/\\]{{1,2}}$", re.IGNORECASE)


def _make_rewriter(plan: V3Plan) -> Callable[[str], str]:
    """The function that maps one string (decoded JSON text, or a whole Markdown file): every citation of a moved file
    as `3_deliverables/backlog/<id>.md` (bare, relative `../`, or under `workspaces/<client>/projects/<pid>/`) names the
    change folder; a citation of any other file, or already inside a change folder, is never touched."""
    table = {Path(m.old).stem.casefold(): m.new for m in plan.moves}
    head = _prefixed_head(plan.project_id)

    def rewrite(text: str) -> str:
        if not table or _DELIVERABLES not in text:
            return text

        def sub(match: re.Match[str]) -> str:
            new = table.get(match.group("name").casefold())
            if new is None:
                return match.group(0)
            before = text[max(0, match.start() - _LOOKBEHIND):match.start()]
            bare = not before or not re.match(r"[\w.\-/\\]", before[-1])
            if not (bare or head.search(before) or _RELATIVE_HEAD.search(before)):
                return match.group(0)
            return new.replace("/", match.group("sep"))
        return _TAIL.sub(sub, text)
    return rewrite


def _rewrite_file_text(rel: str, text: str, rewrite: Callable[[str], str]) -> tuple[str, list[str]]:
    """The text of one file after the rewrite (R41): a JSON file on its decoded strings, so an ASCII-escaped citation or
    a path with a backslash maps whole and the file keeps its own form; Markdown, and a file that is not valid JSON, on
    the text. The second value lists the strings that could not be replaced in place."""
    folded = rel.casefold()
    if folded.endswith(".json"):
        done = v2._rewrite_json(text, None, {}, "", "", string_fn=lambda value: (rewrite(value), []), pathlike=_PATHLIKE)
        if done is not None:
            return done
    elif folded.endswith(".jsonl"):
        out: list[str] = []
        missed: list[str] = []
        for line in text.split("\n"):
            done = v2._rewrite_json(line, None, {}, "", "", string_fn=lambda value: (rewrite(value), []),
                                    pathlike=_PATHLIKE) if line.strip() else (line, [])
            if done is None:
                done = (rewrite(line), [])
            out.append(done[0])
            missed.extend(done[1])
        return "\n".join(out), missed
    return rewrite(text), []


_SKIP_STATE = (v2.layout.rel("migration_report_json").casefold(), v2.layout.rel("migration_journal").casefold(),
               v2.layout.rel("source_manifest").casefold())  # the manifest cites sources, never stories
_STATE_SUFFIXES = (".json", ".jsonl", ".md")


def _scan_rels(base: Path, state: dict[str, Any] | None = None) -> list[str]:
    """The files whose strings may cite a moved story: the state, the working and deliverable folders, and the working
    folder of each open change. Sealed or exported files of a change are never scanned (their hashes are the seal), nor
    is the working folder of a closed change (read-only) nor the extracted text of the sources (a copy of the source)."""
    from .change_close import is_closed

    if state is None:
        state = read_json(layout.artifact_path(base, "state"), {}) or {}
    found: list[str] = []
    roots = [layout.STATE, _WORK, _DELIVERABLES]
    changes = base / _CHANGES
    if changes.is_dir():
        roots += [f"{_CHANGES}/{folder.name}/{_WORK}" for folder in sorted(changes.iterdir())
                  if folder.is_dir() and not is_closed(state, folder.name)]
    extracted = layout.rel("extracted_dir").casefold() + "/"
    report_md = layout.rel("migration_report_md").casefold()
    for root in roots:
        folder = base / root
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(base).as_posix()
            folded = rel.casefold()
            if folded == report_md or folded in _SKIP_STATE or folded.startswith(layout.UNMAPPED_DIR.casefold() + "/"):
                continue
            if folded.startswith(extracted):
                continue
            if folded.endswith(_STATE_SUFFIXES if root == layout.STATE else (".md",)):
                found.append(rel)
    return found


def _leftover_pattern(plan: V3Plan) -> re.Pattern[str] | None:
    names = sorted({re.escape(Path(m.old).stem) for m in plan.moves}, key=len, reverse=True)
    if not names:
        return None
    return re.compile(rf"(?P<pre>(?:{re.escape(_CHANGES)}[/\\]{{1,2}}CHG-\d+[/\\]{{1,2}})?{re.escape(_DELIVERABLES)}[/\\]{{1,2}})"
                      rf"{re.escape(_BACKLOG_FOLDER)}[/\\]{{1,2}}"
                      rf"(?:{'|'.join(names)})\.md", re.IGNORECASE)


# --- the plan ----------------------------------------------------------------------------------------------------------


def _scan_moves(base: Path, state: dict[str, Any], text: dict[str, str]) -> tuple[list[Move], list[str]]:
    """The epic and the stories of every open change, in the project backlog: (moves, notes)."""
    from .change_close import is_closed
    from .compilers.change_backlog import epic_id_for
    from .story_ids import change_backlog_dir

    project_dir = layout.artifact_path(base, "backlog_dir")
    changes = {str(cid).upper() for cid in (state.get("changes") or {})}
    open_changes = sorted(cid for cid in changes if not is_closed(state, cid))
    moves: list[Move] = []
    notes: list[str] = []

    def add(cid: str, name: str) -> None:
        old = (project_dir / f"{name}.md").relative_to(base).as_posix()
        new = (change_backlog_dir(base, cid) / f"{name}.md").relative_to(base).as_posix()
        moves.append(Move(old, new, name, cid))

    for path in sorted(project_dir.glob("US-*.md")) if project_dir.is_dir() else []:
        try:
            front = parse_frontmatter(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        cid = str(front.get("change", "")).strip().upper()
        if not cid:
            continue
        if cid in open_changes:
            add(cid, path.stem)
        elif cid not in changes:
            notes.append(text["orphan"].format(story=path.stem, change=cid))
    for cid in open_changes:
        epic = epic_id_for(cid)
        if (project_dir / f"{epic}.md").is_file():
            add(cid, epic)
    return moves, notes


def _differs(source: Path, destination: Path) -> bool:
    try:
        return destination.read_bytes() != source.read_bytes()
    except OSError:
        return True


def _conflicts(base: Path, moves: list[Move]) -> list[str]:
    """A destination that exists with other content than the file that would land on it (the same bytes is a copy left
    by an interrupted run: it is replaced)."""
    return [m.new for m in moves if (base / m.old).is_file() and (base / m.new).exists() and _differs(base / m.old, base / m.new)]


def _files_to_read(base: Path, plan: V3Plan) -> list[tuple[str, str]]:
    """(rel as it will be named, rel to read it from): the scanned files, minus the moved sources (they are rewritten at
    their destination: a moved story cites other moved files too), plus each destination (read from the source until
    the move is done)."""
    sources = {m.old.casefold() for m in plan.moves}
    found = [(rel, rel) for rel in _scan_rels(base) if rel.casefold() not in sources]
    for item in plan.moves:
        if (base / item.new).is_file():
            found.append((item.new, item.new))
        elif (base / item.old).is_file():
            found.append((item.new, item.old))
    return found


def _rewrite_candidates(base: Path, plan: V3Plan, rewrite: Callable[[str], str]) -> list[tuple[str, bytes, bytes, list[str]]]:
    """(rel, old bytes, new bytes, missed strings) of each scanned file the rewrite changes."""
    found = []
    for rel, read_rel in _files_to_read(base, plan):
        raw = (base / read_rel).read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        new_text, missed = _rewrite_file_text(rel, text, rewrite)
        if new_text != text or missed:
            found.append((rel, raw, new_text.encode("utf-8"), missed))
    return found


def _locate(project_id: str, client: str | None, root: Path) -> Path:
    base = v2._migrated_workspace(project_id, client, root)
    if base is None:
        raise InputError(v2.TEXT["en"]["no_workspace"].format(project=project_id), next_step=v2.TEXT["en"]["no_workspace_next"])
    return base


def plan_v3(project_id: str, root: Path | None = None, client: str | None = None) -> V3Plan:
    """What the layout 2 -> 3 step would do (nothing is written): the moves, the files whose paths are rewritten, the
    conflicts that stop ``--apply``. A workspace at layout 3 with no journal answers ``already``; an interrupted run's
    journal is its plan."""
    root = v2._root(root)
    base = _locate(project_id, client, root)
    journal_file = _journal_path(base)
    if journal_file.is_file():
        journal = read_json(journal_file, {}) or {}
        if journal.get("version") == JOURNAL_VERSION and journal.get("plan"):
            plan = V3Plan.from_dict(journal["plan"])
            plan.resumed_step = int(journal.get("step", 0))
            return plan
    state = read_json(layout.artifact_path(base, "state"), {}) or {}
    language = v2._language(state)
    client_id = base.parent.parent.name
    if layout.workspace_layout_version(base) >= layout.LAYOUT_VERSION:
        return V3Plan(project_id, client_id, [], [], [], True, language)
    text = _text(language)
    moves, notes = _scan_moves(base, state, text)
    plan = V3Plan(project_id, client_id, moves, [], _conflicts(base, moves), False, language, notes=notes)
    plan.rewrites = [rel for rel, _o, _n, _m in _rewrite_candidates(base, plan, _make_rewriter(plan))]
    return plan


# --- apply -------------------------------------------------------------------------------------------------------------


def _interrupted(plan: V3Plan, step: int, exc: BaseException) -> WorkspaceBusy:
    text = _text(plan.language)
    return WorkspaceBusy(text["interrupted"].format(step=step, detail=str(exc) or type(exc).__name__),
                         text["interrupted_next"].format(project=plan.project_id))


def _refusal(plan: V3Plan, conflicts: list[str]) -> GateRefusal:
    text = _text(plan.language)
    return GateRefusal(text["conflict"].format(count=len(conflicts), files=", ".join(f"`{c}`" for c in conflicts)),
                       next_step=text["conflict_next"].format(project=plan.project_id))


def _backup(base: Path, plan: V3Plan) -> None:
    """Step 2: every file the step will move or rewrite, as it is now. A backup already there is kept (a resumed run)."""
    backup = layout.artifact_path(base, "migration_v3_backup")
    if backup.is_file():
        return
    state_files = [p.relative_to(base).as_posix() for p in sorted((base / layout.STATE).rglob("*.json"))]  # hash following edits these
    wanted = [m.old for m in plan.moves] + list(plan.rewrites) + [layout.rel("state")] + state_files
    partial = backup.with_name(backup.name + ".partial")
    partial.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for rel in dict.fromkeys(wanted):
            if (base / rel).is_file():
                archive.write(base / rel, rel)
    move(partial, backup, root=base)


def _apply_moves(base: Path, plan: V3Plan, journal: dict[str, Any]) -> None:
    """Step 3: each move with ``os.replace``; a move already done (source gone) is skipped, and each one done is
    journaled, so a resumed run continues where the interrupted one stopped."""
    done_now = 0
    done = journal.setdefault("done", [])
    for item in plan.moves:
        source, destination = base / item.old, base / item.new
        if not source.exists():
            continue
        if os.environ.get("SENTINEL_TESTING") == "1" and FAIL_AFTER_MOVES is not None and done_now >= FAIL_AFTER_MOVES:
            raise OSError(f"FAIL_AFTER_MOVES={FAIL_AFTER_MOVES} (test hook)")
        move(source, destination, root=base)
        done_now += 1
        done.append(item.new)
        _write_journal(base, journal)


def _rewrite_files(base: Path, plan: V3Plan, journal: dict[str, Any]) -> None:
    """Step 4: the rewrite of every file that cites a moved story. The journal records each file's old -> new hash pairs
    before any file is written (a resumed run finds the files already rewritten and keeps those pairs), the strings no
    rule replaced, and the citations of a moved file that are still in their old form."""
    rewrite = _make_rewriter(plan)
    rewritten: list[str] = journal.setdefault("rewritten", [])
    unmapped: list[str] = journal.setdefault("unmapped", [])
    file_hashes: dict[str, dict[str, Any]] = journal.setdefault("file_hashes", {})
    pending: list[tuple[Path, bytes]] = []
    for rel, raw, data, missed in _rewrite_candidates(base, plan, rewrite):
        unmapped.extend(entry for entry in (f"{rel}: {value}" for value in dict.fromkeys(missed)) if entry not in unmapped)
        if data == raw:
            continue
        if rel not in rewritten:
            rewritten.append(rel)
        if rel not in file_hashes:
            file_hashes[rel] = {"old": list(dict.fromkeys([content_sha256(raw), hashlib.sha256(raw).hexdigest()])),
                                "new": content_sha256(data),
                                "pairs": {content_sha256(raw): content_sha256(data),
                                          hashlib.sha256(raw).hexdigest(): hashlib.sha256(data).hexdigest()}}
        pending.append((base / rel, data))
    _write_journal(base, journal)
    for written, (path, data) in enumerate(pending):
        if os.environ.get("SENTINEL_TESTING") == "1" and FAIL_AFTER_REWRITES is not None and written >= FAIL_AFTER_REWRITES:
            raise OSError(f"FAIL_AFTER_REWRITES={FAIL_AFTER_REWRITES} (test hook)")
        write_bytes(path, data, root=base)
    # a citation of a moved file that no rule reached stays visible (never a silent dangling path)
    pattern = _leftover_pattern(plan)
    if pattern is not None:
        for rel, _read in _files_to_read(base, plan):
            try:
                text = (base / rel).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for match in pattern.finditer(text):
                if _CHANGES not in match.group("pre").casefold():
                    entry = f"{rel}: {match.group(0)}"
                    if entry not in unmapped:
                        unmapped.append(entry)
    v2._follow_hashes(base, plan, file_hashes)  # type: ignore[arg-type]  # only plan.project_id is read
    v2._follow_series(base, plan, journal.get("series_before") or {}, file_hashes)  # type: ignore[arg-type]


def _set_layout_version(base: Path) -> None:
    state_file = layout.artifact_path(base, "state")
    state = read_json(state_file, {}) or {}
    if state.get("layout_version") != layout.LAYOUT_VERSION:
        state["layout_version"] = layout.LAYOUT_VERSION
        v2._write_json_like(state_file, state, base)


def _finish(base: Path, plan: V3Plan, root: Path) -> list[str]:
    """Step 6: the generated indexes, the board of the backlog (it lists the stories where they are now) and the memory
    (the paths of the moved stories). A failure here is a note with its fix: the move is done."""
    from .layout_index import refresh_indexes

    text = _text(plan.language)
    notes: list[str] = []
    forget_workspace(plan.project_id)
    refresh_indexes(plan.project_id, root=root)
    if plan.moves:
        from .change_release import relink_release_stories

        for cid in sorted({item.change for item in plan.moves}):  # the stories.md of a release links its stories
            relink_release_stories(base, cid)
        try:
            from .backlog.rollup import backlog_status

            backlog_status(plan.project_id)
        except Exception as exc:  # noqa: BLE001 - the move is done; the board is regenerated by /backlog-status
            notes.append(text["board_failed"].format(error=f"{type(exc).__name__}: {exc}", project=plan.project_id))
        try:
            from .memory import reindex_workspace

            forget_workspace(plan.project_id)
            reindex_workspace(plan.project_id)
        except Exception as exc:  # noqa: BLE001
            notes.append(text["reindex_failed"].format(error=f"{type(exc).__name__}: {exc}", project=plan.project_id))
    return notes


def _already_result(plan: V3Plan, *, dry_run: bool = False) -> dict[str, Any]:
    return {"project_id": plan.project_id, "client": plan.client, "applied": False, "dry_run": dry_run, "already_v3": True,
            "already_v2": True, "moved": 0, "layout_version": layout.LAYOUT_VERSION, "message": _text(plan.language)["already"]}


def apply_v3(plan: V3Plan, root: Path | None = None) -> dict[str, Any]:
    """Run the plan (the six journaled steps of the module docstring) and return the command's JSON."""
    root = v2._root(root)
    if plan.already:
        return _already_result(plan)
    base = _locate(plan.project_id, plan.client, root)
    conflicts = _conflicts(base, plan.moves)  # every run: a resumed one too (a file put there since)
    if conflicts:
        raise _refusal(plan, conflicts)
    journal_file = _journal_path(base)
    journal = (read_json(journal_file, {}) or {}) if journal_file.is_file() else {}
    if journal.get("version") != JOURNAL_VERSION or not journal.get("plan"):
        journal = {"version": JOURNAL_VERSION, "project_id": plan.project_id, "started_at": utc_now(), "step": 1,
                   "plan": plan.to_dict(), "done": []}
    done = int(journal.get("step", 1))

    def step(number: int) -> bool:
        if done >= number:
            return False
        journal["running"] = number
        _write_journal(base, journal)
        return True

    def finish(number: int) -> None:
        journal["step"] = number
        journal.pop("running", None)
        _write_journal(base, journal)

    _write_journal(base, journal)  # step 1: the plan, before anything moves
    if step(2):
        _backup(base, plan)
        finish(2)
    if step(3):
        try:
            _apply_moves(base, plan, journal)
        except WorkspaceBusy as exc:
            raise WorkspaceBusy(_text(plan.language)["interrupted"].format(step=3, detail=str(exc)),
                                _text(plan.language)["interrupted_next"].format(project=plan.project_id)) from exc
        except OSError as exc:
            raise _interrupted(plan, 3, exc) from exc
        finish(3)
    if step(4):
        if "series_before" not in journal:  # R41: the series' brief hashes as the series code computes them, pre-rewrite
            journal["series_before"] = v2._series_hashes(base, plan)  # type: ignore[arg-type]
            _write_journal(base, journal)
        try:
            _rewrite_files(base, plan, journal)
        except WorkspaceBusy as exc:
            raise WorkspaceBusy(_text(plan.language)["interrupted"].format(step=4, detail=str(exc)),
                                _text(plan.language)["interrupted_next"].format(project=plan.project_id)) from exc
        except OSError as exc:
            raise _interrupted(plan, 4, exc) from exc
        finish(4)
    if step(5):
        _set_layout_version(base)
        finish(5)
    notes = [*plan.notes, *journal.get("notes", [])]
    if step(6):
        journal["notes"] = _finish(base, plan, root)
        finish(6)
        notes = [*plan.notes, *journal["notes"]]
    forget_workspace(plan.project_id)
    result = {
        "project_id": plan.project_id, "client": plan.client, "applied": True, "moved": len(plan.moves),
        "layout_version": layout.LAYOUT_VERSION, "workspace": base.relative_to(root).as_posix(),
        "backup": layout.rel("migration_v3_backup"),
        "moves": [{"old": m.old, "new": m.new, "id": m.id, "change": m.change} for m in plan.moves],
        "rewritten": list(journal.get("rewritten", [])), "unmapped_strings": list(journal.get("unmapped", [])),
        "notes": notes, "report": [layout.rel("migration_report_json"), layout.rel("migration_report_md")],
    }
    _write_reports(base, plan, result, applied=True)
    remove(journal_file, root=base)
    return result


# --- report ------------------------------------------------------------------------------------------------------------


def render_section(plan: V3Plan, result: dict[str, Any] | None, applied: bool) -> str:
    """The "layout v3" section of ``2_work/migration_report.md``: every move with its change, the files whose paths were
    rewritten, the citations no rule mapped, the conflicts."""
    text = _text(plan.language)
    lines = [SECTION, "",
             text["intro_apply"].format(backup=(result or {}).get("backup", layout.rel("migration_v3_backup")))
             if applied else text["intro_dry"].format(project=plan.project_id),
             "", f"### {text['moves']}", "", f"| {text['old']} | {text['new']} | {text['why']} |", "|---|---|---|"]
    for item in plan.moves:
        why = text["epic" if item.id.startswith("EPIC-") else "story"].format(change=item.change)
        lines.append(f"| `{item.old}` | `{item.new}` | {why} |")
    rewritten = (result or {}).get("rewritten") if applied else plan.rewrites
    unmapped = (result or {}).get("unmapped_strings") if applied else []
    for title, values in ((text["rewrites"], rewritten), (text["unmapped"], unmapped), (text["conflicts"], plan.conflicts)):
        lines += ["", f"### {title}", ""]
        lines += [f"- `{value}`" for value in values or []] or [text["none"]]
    notes = ((result or {}).get("notes") if applied else plan.notes) or []
    if notes:
        lines += ["", f"### {text['notes']}", "", *[f"- {note}" for note in notes]]
    return "\n".join(lines) + "\n"


def _write_reports(base: Path, plan: V3Plan, result: dict[str, Any] | None, applied: bool) -> None:
    """The report of the v2 step stays; this section is added to it (or replaces its own earlier copy)."""
    json_file = layout.artifact_path(base, "migration_report_json")
    data = read_json(json_file, {}) if json_file.is_file() else {}
    data = data if isinstance(data, dict) else {}
    data.setdefault("project_id", plan.project_id)
    data.setdefault("client", plan.client)
    data["layout_v3"] = {"applied": applied, "generated_at": utc_now(),
                         "moves": [asdict(m) for m in plan.moves], "conflicts": plan.conflicts,
                         "rewritten": (result or {}).get("rewritten", []) if applied else plan.rewrites,
                         "unmapped_strings": (result or {}).get("unmapped_strings", []) if applied else [],
                         "notes": (result or {}).get("notes", []) if applied else plan.notes}
    write_json(json_file, data, root=base)
    md_file = layout.artifact_path(base, "migration_report_md")
    current = md_file.read_text(encoding="utf-8") if md_file.is_file() else ""
    cut = current.find(SECTION)
    head = current[:cut].rstrip("\n") + "\n\n" if cut >= 0 else (current.rstrip("\n") + "\n\n" if current else "")
    if not head.strip():
        head = f"# {_text(plan.language)['title'].format(project=plan.project_id)}\n\n{layout.INDEX_HEADER}.\n\n"
    write_text(md_file, head + render_section(plan, result, applied), root=base, newline="")


# --- the command -------------------------------------------------------------------------------------------------------


def migrate_v3(project_id: str, apply: bool = False, root: Path | None = None, client: str | None = None) -> dict[str, Any]:
    """The layout 2 -> 3 step of ``/migrate``: the dry run writes only the report; ``--apply`` runs the plan."""
    root = v2._root(root)
    plan = plan_v3(project_id, root, client)
    if apply:
        return apply_v3(plan, root)
    if plan.already:
        return _already_result(plan, dry_run=True)
    base = _locate(project_id, client, root)
    _write_reports(base, plan, None, applied=False)
    return {"project_id": project_id, "client": plan.client, "applied": False, "dry_run": True, "already_v3": False,
            "already_v2": True, "moved": 0, "layout_version": layout.workspace_layout_version(base), "moves": len(plan.moves),
            "planned_moves": [{"old": m.old, "new": m.new, "id": m.id, "change": m.change} for m in plan.moves],
            "rewrites": plan.rewrites, "conflicts": plan.conflicts, "notes": plan.notes,
            "report": [layout.rel("migration_report_json"), layout.rel("migration_report_md")]}
