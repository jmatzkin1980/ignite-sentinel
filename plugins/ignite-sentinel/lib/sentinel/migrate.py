"""H29a R-a (spec §9): `/migrate` moves a 0.5x workspace (flat `workspaces/<pid>/`, numbered `0x_` folders) into the
v2 layout (`workspaces/<client>/projects/<pid>/` with `1_sources`, `2_work`, `3_deliverables`, `4_changes`, `.sentinel`).

This is the one module that reads the 0.5x layout (with `layout.legacy_to_new`, the published map of §9). It is
conservative on purpose, because it moves the user's files:

- ``/migrate PROJECT`` (or ``--dry-run``) writes only the report (builder decision B1);
- ``--apply`` refuses before anything moves when a v2 destination already holds something else (B2), writes a
  backup zip first, moves with ``os.replace`` (nothing is copied, nothing is deleted: only empty legacy folders are
  removed, B3), and writes a journal before every step, so an interrupted run (a file held open by an antivirus or a
  sync client) resumes where it stopped;
- ids never change; every moved source keeps its old path as an alias on its F-NN row;
- a second ``--apply`` on a migrated workspace is a no-op.

The steps of ``apply_migration`` (each journaled in ``layout.rel("migration_journal")`` before it runs):

1. conflicts (B2): exit 2, nothing moved;
2. the folder moves into the client tree (``workspace.ensure_client`` creates a new client as ``/init --client`` does);
3. backup ``layout.rel("migration_backup")`` (without the memory index, which is rebuilt);
4. the file moves of the plan; the F-NN rows follow (new path first, old path as alias, copies emptied, kind mapped
   to its v2 kind, the role a 0.5x folder implied written on the row, outside originals recorded ``outside_origin``);
5. path strings rewritten (``layout.rewrite_paths``) in the Markdown and JSON of the working, deliverable, change and
   state folders; recorded hashes of the rewritten files follow, so no rewrite reads as a hand edit or as drift;
6. config without ``memory.context_folders``, the workspace ``.gitignore`` of v2 (user lines kept, B5),
   ``layout_version: 2`` and ``client_id`` in the state, the generated indexes (``_refresh_indexes``);
7. the memory rebuilt (``/reindex --full``), the reports written, empty legacy folders removed, the journal removed.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from .core import layout
from .core.hashing import content_sha256, file_content_hash
from .core.io import move, parse_json, read_json, remove, write_json, write_text
from .core.paths import (
    forget_workspace, is_client_dir, is_valid_client_id, repo_root, validate_project_id, workspace_path_for,
)
from .core.time import utc_now
from .errors import InputError, WorkspaceBusy

# Review Focus 2: a test stops step 4 after this many moves (read only when SENTINEL_TESTING=1), the public hook of
# `test_interrupted_apply_resumes`; never set in production.
FAIL_AFTER_MOVES: int | None = None
# I2 (review): the same hook for step 5, after this many rewritten files.
FAIL_AFTER_REWRITES: int | None = None
_REWRITE_BATCH = 10  # step 5 journals the hash pairs of each batch before it writes the batch's files

JOURNAL_VERSION = 1
STEPS = 7
V2_LAYOUT_VERSION = 2  # what steps 1-7 write: the layout of 0.55.0; migrate_v3 takes it to LAYOUT_VERSION (R-b)
LEGACY_STATE = layout.CATALOG["state"].legacy                    # state.json at the root of the flat folder
LEGACY_MANIFEST = layout.CATALOG["source_manifest"].legacy       # 00_raw/source_manifest.json
_V2_HEADS = tuple(f"{door}/" for door in layout.DOORS) + (f"{layout.STATE}/", f"{layout.CACHE}/")
_REWRITE_ROOTS = tuple(door for door in layout.DOORS if door != layout.rel("sources_root")) + (layout.STATE,)
_REWRITE_SUFFIXES = (".md", ".json", ".jsonl")
_CHANGE_RE = re.compile(r"CHG-\d{3,}", re.IGNORECASE)
_HASH_RE = re.compile(r"\b[0-9a-f]{64}\b")
# The 0.5x folders whose place implied a change role (the v2 runtime never infers a role from a kind, addendum 6).
_ROLE_BY_LEGACY_KEY = {"raw_baseline": "linea_de_base", "raw_prior_plan": "plan_previo",
                       "raw_new_design": "diseno_nuevo", "raw_change_request": "pedido"}
# The legacy row kinds and their v2 kind (brief of Task 12); the rest follow where the file lands.
_KIND_BY_LEGACY = {"client_requirement": "request", "business_context": "product", "technology_context": "technology",
                   "design_context": "design", "quality_context": "quality", "baseline": "technology",
                   "prior_plan": "product", "new_design": "design", "client_response": "answers",
                   "meeting": "meetings", "mail_slack": "conversations"}
# B9 (Task 10c): the agent payloads nothing re-reads go to the cache; the re-read ones keep their state place.
_PAYLOAD_KEYS = {"refinements_dir": "refinements_payload_dir", "compositions_dir": "compositions_payload_dir",
                 "self_review_dir": "self_review_payload_dir", "feedback_dir": "feedback_payload_dir"}
# B4: the 0.5x `.sentinel/` sub-folders that become empty once their files moved.
_LEGACY_SENTINEL_DIRS = tuple(layout.CATALOG[key].legacy for key in ("hand_edits_dir", "themes_dir")) + (".sentinel/derived",)
# Critical 1 (review): Sentinel's runtime files, never the user's -- the command locks (the 0.5x one, truncated but never
# deleted, B4; the v2 one /migrate itself holds) and the orphan temporary file of an interrupted atomic write.
_RUNTIME_LOCKS = tuple(rel.casefold() for rel in (layout.CATALOG["lock"].legacy, layout.rel("lock")))
# N1 (re-review): only the shapes Sentinel writes -- `tempfile.mkstemp(prefix=".<name>.", suffix=".tmp")` and the
# backup's `.partial` -- never a user's own `.notes.tmp` or `export.partial`.
_TEMP_RE = re.compile(r"^\..+\.[a-z0-9_]{6,}\.tmp$|^" + re.escape(layout.CATALOG["migration_backup"].v2.rsplit("/", 1)[-1])
                      + r"\.partial$", re.IGNORECASE)
_LEGACY_TOP = re.compile(r"^(?:00_raw|0[0-9]_[a-z][a-z_]*|memory\.lancedb|\.series_work)(?:/|$)", re.IGNORECASE)

TEXT = {
    "es": {
        "no_workspace": "no hay un workspace 0.5x ni uno migrado para {project}",
        "no_workspace_next": "Revisá el PROJECT_ID; /dashboard lista los proyectos.",
        "bad_client": "--client inválido {client!r}: usá 1-64 letras, dígitos, '_' o '-', empezando por letra o dígito "
                      "(_own y _template están reservados)",
        "conflict": "/migrate no movió nada: {count} destino(s) del layout nuevo ya existen con otro contenido",
        "conflict_next": "Resolvé los archivos listados en `conflicts` (un workspace movido a mano a medias) y corré "
                         "/migrate {project} --apply de nuevo.",
        "interrupted": "/migrate se interrumpió en el paso {step} ({detail}); no se perdió nada",
        "interrupted_next": "Cerrá el programa que tiene abierto el archivo (antivirus, OneDrive, editor) y corré "
                            "/migrate {project} --apply: retoma desde el journal.",
        "title": "Migración al layout v2: {project}",
        "intro_dry": "Corrida en seco: no se movió nada. Para migrar: `/migrate {project} --apply`.",
        "intro_apply": "Migración aplicada. Backup: `{backup}`.",
        "already": "El workspace ya está en el layout v2: nada que hacer.",
        "moves": "Archivos", "old": "Antes", "new": "Después", "why": "Motivo",
        "rewrites": "Archivos con rutas reescritas", "unmapped": "Rutas que no se pudieron mapear",
        "conflicts": "Conflictos (nada se movió)", "none": "(ninguno)", "notes": "Notas",
        "stays": "queda", "not_registered": "not registered (no registrado: el próximo /sync lo registra)",
        "registered": "fuente {sid}", "unmapped_file": "sin mapa: a 2_work/unmapped/",
        "payload": "payload de agente: a la cache", "collision": "colisión con {other}: nombre con sufijo",
        "in_place": "ya estaba en su lugar con el mismo contenido", "map": "mapa de la spec §9",
        "config_note": "sentinel.config.yaml: se quitó memory.context_folders (lo reemplaza la tabla de kinds).",
        "gitignore_note": ".gitignore del workspace: reglas v2; se conservaron las líneas propias.",
        "gitignore_rewritten": ".gitignore del workspace: la línea propia `{line}` nombra una carpeta 0.5x; se conservó y "
                               "se agregó su forma v2: {new}.",
        "reindex_failed": "La memoria no se pudo reconstruir ({error}); corré /reindex {project} --full.",
        "repo_ignore": ".gitignore de tu repo (/migrate nunca lo edita): {why}; el workspace migrado queda en "
                       "`workspaces/{client}/projects/{project}/` y la regla `workspaces/*` lo ignora, así que dejaría de "
                       "versionarse. Agregá a mano la línea `!workspaces/{client}/`.",
        "repo_ignore_tracked": "hay {count} archivo(s) del workspace versionados en `workspaces/{project}/`",
        "repo_ignore_rule": "`workspaces/{project}/` no está ignorado (una regla `!` lo libera)",
        "client_not_client": "--client {client!r} nombra una carpeta que no es un cliente (un proyecto 0.5x u otra "
                             "carpeta): workspaces/{client}/; nada se movió",
        "client_not_client_next": "Elegí otro nombre de --client, o migrá primero ese proyecto con /migrate {client}.",
        "runtime": "Archivos de runtime de Sentinel (no se migran; se borran y quedan en el backup)",
        "dest_exists": "el destino {path} ya existe con otro contenido",
    },
    "en": {
        "no_workspace": "there is neither a 0.5x nor a migrated workspace for {project}",
        "no_workspace_next": "Check the PROJECT_ID; /dashboard lists the projects.",
        "bad_client": "invalid --client {client!r}: use 1-64 letters, digits, '_' or '-', starting with a letter or "
                      "digit (_own, _template, projects and library are reserved)",
        "conflict": "/migrate moved nothing: {count} destination(s) of the new layout already exist with other content",
        "conflict_next": "Resolve the files listed in `conflicts` (a workspace half moved by hand), then run "
                         "/migrate {project} --apply again.",
        "interrupted": "/migrate was interrupted at step {step} ({detail}); nothing was lost",
        "interrupted_next": "Close the program that holds the file open (antivirus, OneDrive, an editor), then run "
                            "/migrate {project} --apply: it resumes from the journal.",
        "title": "Migration to the v2 layout: {project}",
        "intro_dry": "Dry run: nothing was moved. To migrate: `/migrate {project} --apply`.",
        "intro_apply": "Migration applied. Backup: `{backup}`.",
        "already": "The workspace is already in the v2 layout: nothing to do.",
        "moves": "Files", "old": "Before", "new": "After", "why": "Why",
        "rewrites": "Files whose paths were rewritten", "unmapped": "Paths that could not be mapped",
        "conflicts": "Conflicts (nothing was moved)", "none": "(none)", "notes": "Notes",
        "stays": "stays", "not_registered": "not registered (the next /sync registers it)",
        "registered": "source {sid}", "unmapped_file": "no rule: to 2_work/unmapped/",
        "payload": "agent payload: to the cache", "collision": "collides with {other}: suffixed name",
        "in_place": "already in place with the same content", "map": "spec §9 map",
        "config_note": "sentinel.config.yaml: memory.context_folders removed (the kind table replaces it).",
        "gitignore_note": "workspace .gitignore: v2 rules; your own lines were kept.",
        "gitignore_rewritten": "workspace .gitignore: your line `{line}` names a 0.5x folder; it was kept and its v2 "
                               "form was added: {new}.",
        "reindex_failed": "The memory could not be rebuilt ({error}); run /reindex {project} --full.",
        "repo_ignore": "your repo's .gitignore (/migrate never edits it): {why}; the migrated workspace lives at "
                       "`workspaces/{client}/projects/{project}/` and the `workspaces/*` rule ignores it, so it would "
                       "stop being versioned. Add the line `!workspaces/{client}/` by hand.",
        "repo_ignore_tracked": "{count} file(s) of the workspace are versioned under `workspaces/{project}/`",
        "repo_ignore_rule": "`workspaces/{project}/` is not ignored (a `!` rule un-ignores it)",
        "client_not_client": "--client {client!r} names a folder that is not a client (a 0.5x project or another "
                             "folder): workspaces/{client}/; nothing was moved",
        "client_not_client_next": "Choose another --client name, or migrate that project first with /migrate {client}.",
        "runtime": "Sentinel runtime files (not migrated; removed, and kept in the backup)",
        "dest_exists": "the destination {path} already exists with other content",
    },
}


@dataclass
class Move:
    old: str          # relative to the project folder, 0.5x form
    new: str          # relative to the project folder, v2 form (== old: the file stays)
    reason: str       # "map", "payload", "unmapped", "not registered", "collision", "in place", "stays"
    registered: str | None  # the F-NN row of the file, or None


@dataclass
class MigrationPlan:
    project_id: str
    client: str
    moves: list[Move]
    rewrites: list[str]
    unmapped: list[str]
    conflicts: list[str]
    already_v2: bool
    language: str = "en"
    resumed_step: int = 0
    notes: list[str] = field(default_factory=list)
    runtime: list[str] = field(default_factory=list)  # Sentinel's locks and orphan temp files: never moved

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MigrationPlan":
        moves = [Move(**item) for item in data.get("moves", [])]
        return cls(**{**data, "moves": moves})


# --- where things are ----------------------------------------------------------------------------------------------


def _root(root: Path | None) -> Path:
    return Path(root) if root is not None else repo_root()


def _flat(project_id: str, root: Path) -> Path:
    return root / "workspaces" / project_id


def flat_workspace(project_id: str, root: Path | None = None) -> Path:
    """The 0.5x folder ``workspaces/<pid>`` (the CLI locks it while /migrate moves it)."""
    return _flat(project_id, _root(root))


def _text(language: str) -> dict[str, str]:
    return TEXT["es" if language == "es" else "en"]


def _journal_path(base: Path) -> Path:
    return layout.artifact_path(base, "migration_journal")


def _flat_relative(key: object, project_id: str) -> str | None:
    """The part of a stored path under the flat folder ``workspaces/<pid>/`` (the last such segment: a release mirror
    nests one), else None. Strict on purpose (addendum 5): ``workspaces/<c>/projects/<pid>/`` is a v2 path, and a flat
    workspace's own ``projects/<x>/`` sub-folder is just a folder of that workspace, never another project."""
    text = str(key or "").replace("\\", "/")
    matches = list(re.finditer(rf"(?:^|/)workspaces/{re.escape(project_id)}/", text, re.IGNORECASE))
    return text[matches[-1].end():] if matches else None


def _norm(rel: object) -> str:
    text = str(rel or "").replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    return text.strip("/")


def _runtime_file(rel: str) -> bool:
    """A command lock or the orphan temporary file of an interrupted write (``.<name>.<random>.tmp``, a ``.partial``
    backup): Sentinel's own, never a file of the user, so it is never moved (a moved 0.5x lock would land on the lock
    /migrate holds)."""
    return rel.casefold() in _RUNTIME_LOCKS or bool(_TEMP_RE.search(rel.rsplit("/", 1)[-1]))


def _stays(rel: str) -> bool:
    """A file that keeps its place: already in a v2 folder (a dry-run report, the lock), or a root file whose v2 place
    is the same (`sentinel.config.yaml`, `.gitignore`)."""
    if rel.casefold().startswith(tuple(head.casefold() for head in _V2_HEADS)):
        return True
    return rel in (layout.CATALOG["config"].legacy, layout.CATALOG["workspace_gitignore"].legacy)


def _payload_destination(rel: str) -> str | None:
    """B9: an agent payload of the 0.5x layout that no command re-reads goes to its cache folder (addendum 8); the
    re-read ones (accepted refinements and blocks, extraction submissions, cross records) keep their catalog place."""
    found = layout.key_for_legacy(rel)
    if found is None:
        return None
    key, change, release, name = found
    target = _PAYLOAD_KEYS.get(key)
    if not target or release or not name or "/" in name or not name.lower().endswith(".json"):
        return None
    try:
        return layout.rel(target, change=change, name=name)
    except layout.LayoutError:
        return None


# --- the plan --------------------------------------------------------------------------------------------------------


def _rows_by_flat_path(manifest: dict[str, Any], project_id: str) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for row in manifest.get("registry") or []:
        for key in [*(row.get("paths") or []), *(row.get("copies") or [])]:
            rel = _flat_relative(key, project_id)
            if rel:
                found.setdefault(_norm(rel).casefold(), row)
    return found


def _change_lookup(state: dict[str, Any], rows: dict[str, dict[str, Any]],
                   project_id: str) -> Callable[[str], str | None]:
    """Which change a source belongs to (spec §9: `09_request/<f>` and change answers go to the row's change): the
    change whose `source` or `responses` name the file, else the change that lists the file's row in `sources`."""
    by_path: dict[str, str] = {}
    by_source: dict[str, str] = {}
    for change_id, change in (state.get("changes") or {}).items():
        if not isinstance(change, dict) or not _CHANGE_RE.fullmatch(str(change_id)):
            continue
        for value in [change.get("source"), *(change.get("responses") or [])]:
            if isinstance(value, str) and value:
                rel = _flat_relative(value, project_id) or value
                by_path[_norm(rel).casefold()] = str(change_id).upper()
        for source_id in change.get("sources") or []:
            by_source[str(source_id)] = str(change_id).upper()

    def change_of(rel: str) -> str | None:
        key = _norm(rel).casefold()
        if key in by_path:
            return by_path[key]
        row = rows.get(key)
        return by_source.get(str(row.get("id"))) if row else None

    return change_of


def _mapper(table: dict[str, str], change_of: Callable[[str], str | None]) -> Callable[[str], str | None]:
    """legacy relative path -> v2 relative path: the plan's own moves first, then the §9 map."""
    def mapper(rel: str) -> str | None:
        key = _norm(rel).casefold()
        if key in table:
            return table[key]
        if key.startswith(tuple(head.casefold() for head in _V2_HEADS)):
            return _norm(rel)  # already a v2 path (a resumed run rewrites a file twice)
        if not _LEGACY_TOP.match(key) and not key.startswith(".sentinel/") and key != LEGACY_STATE:
            return None
        return _payload_destination(rel) or layout.legacy_to_new(rel, change_of=change_of)
    return mapper


def _suffixed(new: str, taken: set[str]) -> str:
    stem, dot, suffix = new.rpartition(".")
    if not dot or "/" in suffix:
        stem, suffix = new, ""
    for index in range(2, 10_000):
        candidate = f"{stem}-{index}.{suffix}" if suffix else f"{stem}-{index}"
        if candidate.casefold() not in taken:
            return candidate
    raise InputError(f"no free name for {new}")


def _language(state: dict[str, Any]) -> str:
    return "es" if state.get("project_language") == "es" else "en"


def _check_client(client: str | None, language: str, root: Path | None = None) -> None:
    if client is not None and not is_valid_client_id(client):  # B12: the grammar of /init --client
        raise InputError(_text(language)["bad_client"].format(client=client))
    folder = root / "workspaces" / client if client is not None and root is not None else None
    if (folder is not None and folder.exists() and not is_client_dir(folder)  # I3: never nest a project in a project
            and any(path.is_file() for path in folder.rglob("*"))):  # N4: a folder without files is free
        text = _text(language)
        raise InputError(text["client_not_client"].format(client=client),
                         next_step=text["client_not_client_next"].format(client=client))


def plan_migration(project_id: str, client: str | None = None, root: Path | None = None) -> MigrationPlan:
    """What ``/migrate`` would do (nothing is written): every file of the 0.5x workspace with its destination, the
    files whose paths would be rewritten, the strings no rule maps, and the conflicts that stop ``--apply``."""
    root = _root(root)
    validate_project_id(project_id, root)
    flat = _flat(project_id, root)
    _check_client(client, "en", root)
    resumed = _find_journal(project_id, client, root)
    if resumed is not None:
        journal, _base = resumed
        plan = MigrationPlan.from_dict(journal["plan"])
        plan.resumed_step = int(journal.get("step", 0))
        return plan
    if not (flat / LEGACY_STATE).is_file():
        migrated = _migrated_workspace(project_id, client, root)
        if migrated is None:
            raise InputError(TEXT["en"]["no_workspace"].format(project=project_id),
                             next_step=TEXT["en"]["no_workspace_next"])
        state = read_json(layout.artifact_path(migrated, "state"), {}) or {}
        if client is not None and client != migrated.parent.parent.name:
            # H29a-A6: --client OTHER on a project that already lives under a client was ignored in silence
            language = _language(state)
            lives = migrated.parent.parent.name
            raise InputError(
                (f"{project_id} ya está migrado y vive en el cliente {lives!r}, no en {client!r}; nada se movió"
                 if language == "es" else
                 f"{project_id} is already migrated and lives under client {lives!r}, not {client!r}; nothing was moved"),
                next_step=f"/migrate {project_id} --client {lives}")
        return MigrationPlan(project_id, migrated.parent.parent.name, [], [], [], [], True, _language(state))
    state = read_json(flat / LEGACY_STATE, {}) or {}
    language = _language(state)
    _check_client(client, language, root)
    client = client or layout.DEFAULT_CLIENT
    manifest = read_json(flat / LEGACY_MANIFEST, {}) or {}
    rows = _rows_by_flat_path(manifest, project_id)
    change_of = _change_lookup(state, rows, project_id)

    every = sorted((path for path in flat.rglob("*") if path.is_file()), key=lambda p: p.relative_to(flat).as_posix())
    runtime = [path.relative_to(flat).as_posix() for path in every if _runtime_file(path.relative_to(flat).as_posix())]
    files = [path for path in every if path.relative_to(flat).as_posix() not in runtime]
    existing = {path.relative_to(flat).as_posix().casefold(): path for path in files}
    taken: set[str] = set()
    moves: list[Move] = []
    conflicts: list[str] = []
    for path in files:
        rel = path.relative_to(flat).as_posix()
        if _stays(rel):
            moves.append(Move(rel, rel, "stays", None))
            taken.add(rel.casefold())
    for path in files:
        rel = path.relative_to(flat).as_posix()
        if _stays(rel):
            continue
        row = rows.get(rel.casefold())
        registered = str(row["id"]) if row else None
        payload = _payload_destination(rel)
        new = payload or layout.legacy_to_new(rel, row=row, change_of=change_of) or _state_backup(rel)
        reason = "payload" if payload else "map"
        if new is None:
            new, reason = layout.unmapped_path(rel), "unmapped"
        elif layout.is_under_sources(new) and registered is None:
            reason = "not registered"
        if new.casefold() in taken:
            twin = existing.get(new.casefold())
            if twin is not None and _stays(new):  # a v2 file already in the flat folder (a workspace half moved by hand)
                if twin.read_bytes() == path.read_bytes():
                    reason = "in place"
                else:
                    conflicts.append(new)
            else:  # two 0.5x files with one v2 place (B2): the second takes a suffix, its old path stays an alias
                other = next((m.old for m in moves if m.new.casefold() == new.casefold()), new)
                new, reason = _suffixed(new, taken), f"collision:{other}"
        taken.add(new.casefold())
        moves.append(Move(rel, new, reason, registered))

    target = workspace_path_for(project_id, client, root)
    if target.exists():
        conflicts.extend(sorted(p.relative_to(root).as_posix() for p in target.rglob("*") if p.is_file()))
    workspaces = root / "workspaces"
    for other in sorted(workspaces.iterdir()) if workspaces.is_dir() else []:
        holder = other / "projects" / project_id
        if other.name != client and is_client_dir(other) and holder.exists():
            conflicts.append(holder.relative_to(root).as_posix() + "/")

    table = {m.old.casefold(): m.new for m in moves}
    mapper = _mapper(table, change_of)
    rewrites: list[str] = []
    unmapped: list[str] = []
    for item in moves:
        if not _rewritable(item.new):
            continue
        text = _read_text(flat / item.old)
        if text is None:
            continue
        new_text, missed = _rewrite_text(item.new, text, mapper, table, project_id, client)
        if new_text != text:
            rewrites.append(item.new)
        unmapped.extend(f"{item.new}: {value}" for value in dict.fromkeys(missed))
    notes = _repo_ignore_notes(project_id, client, root, language)
    return MigrationPlan(project_id, client, moves, rewrites, unmapped, conflicts, False, language, notes=notes,
                         runtime=runtime)


def _git_out(root: Path, *args: str) -> "subprocess.CompletedProcess[str] | None":
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None  # git absent: the check is skipped quietly


def _repo_ignore_notes(project_id: str, client: str, root: Path, language: str) -> list[str]:
    """R46 (I2): the repo-root ``.gitignore`` is the user's and /migrate never edits it. A 0.5x workspace the repo
    versions (tracked files under ``workspaces/<pid>/``, or a ``!`` rule that un-ignores the folder) moves to a path the
    blanket ``workspaces/*`` rule ignores: the note names the exact ``!workspaces/<client>/`` line to add."""
    inside = _git_out(root, "rev-parse", "--is-inside-work-tree")
    if inside is None or inside.returncode != 0 or inside.stdout.strip() != "true":
        return []
    old, new = f"workspaces/{project_id}", workspace_path_for(project_id, client, root).relative_to(root).as_posix()
    probe = f"{new}/{layout.rel('gaps')}"
    if (_git_out(root, "check-ignore", "-q", "--no-index", probe) or inside).returncode != 0:
        return []  # the new path is versioned as it is: nothing to add
    tracked = _git_out(root, "ls-files", "--", old)
    count = len([line for line in (tracked.stdout.splitlines() if tracked and tracked.returncode == 0 else []) if line])
    unignored = (_git_out(root, "check-ignore", "-q", "--no-index", f"{old}/{layout.rel('gaps')}") or inside).returncode == 1
    text = _text(language)
    if count:
        why = text["repo_ignore_tracked"].format(count=count, project=project_id)
    elif unignored:
        why = text["repo_ignore_rule"].format(project=project_id)
    else:
        return []
    return [text["repo_ignore"].format(why=why, client=client, project=project_id)]


def _state_backup(rel: str) -> str | None:
    """Minor 1 (B4): any ``.sentinel/state.json.bak*`` (not only the two names of the catalog) goes to the state."""
    head = layout.CATALOG["state_backup"].legacy
    if rel.casefold().startswith(head.casefold()) and "/" not in rel[len(head):]:
        return f"{layout.STATE}/{rel.rsplit('/', 1)[-1]}"
    return None


def _migrated_workspace(project_id: str, client: str | None, root: Path) -> Path | None:
    candidates = [workspace_path_for(project_id, client, root)] if client else []
    workspaces = root / "workspaces"
    if workspaces.is_dir():
        candidates += [entry / "projects" / project_id for entry in sorted(workspaces.iterdir()) if is_client_dir(entry)]
    for candidate in candidates:
        state = layout.artifact_path(candidate, "state")
        if state.is_file() and (read_json(state, {}) or {}).get("layout_version") in (V2_LAYOUT_VERSION, layout.LAYOUT_VERSION):
            return candidate
    return None


def _find_journal(project_id: str, client: str | None, root: Path) -> tuple[dict[str, Any], Path] | None:
    """The journal of an interrupted ``--apply``: in the flat folder (stopped before the folder moved) or in the
    project's new folder (after)."""
    bases = [_flat(project_id, root)]
    workspaces = root / "workspaces"
    if workspaces.is_dir():
        bases += [entry / "projects" / project_id for entry in sorted(workspaces.iterdir()) if is_client_dir(entry)]
    if client:
        bases.insert(1, workspace_path_for(project_id, client, root))
    for base in bases:
        path = _journal_path(base)
        if path.is_file():
            journal = read_json(path, {}) or {}
            if journal.get("version") != JOURNAL_VERSION or not journal.get("plan"):
                continue
            if base == bases[0] and int(journal.get("step", 1)) >= 2:
                continue  # I4: a journal past the folder move cannot sit in the flat folder (a restored backup): plan anew
            return journal, base
    return None


def _rewritable(rel: str) -> bool:
    folded = rel.casefold()
    if not folded.endswith(_REWRITE_SUFFIXES) or folded.startswith(layout.UNMAPPED_DIR.casefold() + "/"):
        return False
    if folded in (layout.rel("source_manifest").casefold(), layout.rel("migration_journal").casefold(),
                  layout.rel("migration_report_json").casefold(), layout.rel("migration_report_md").casefold()):
        return False  # the manifest is migrated row by row (its aliases must keep the old paths)
    return any(folded == root.casefold() or folded.startswith(root.casefold() + "/") for root in _REWRITE_ROOTS)


def _is_json(rel: str) -> bool:
    return rel.lower().endswith((".json", ".jsonl"))


def _read_text(path: Path) -> str | None:
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


# --- apply -----------------------------------------------------------------------------------------------------------


def _testing_failure(done: int) -> None:
    if os.environ.get("SENTINEL_TESTING") == "1" and FAIL_AFTER_MOVES is not None and done >= FAIL_AFTER_MOVES:
        raise OSError(f"FAIL_AFTER_MOVES={FAIL_AFTER_MOVES} (test hook)")


def _refresh_indexes(project_id: str, base: Path) -> None:
    """Step 6: the generated README.md / CHANGE.md / CLIENT.md (Task 13b, ruling R37), for the migrated workspace."""
    from .layout_index import refresh_indexes

    # base = <root>/workspaces/<client>/projects/<pid>
    refresh_indexes(project_id, root=base.parents[3])


def _write_journal(base: Path, journal: dict[str, Any]) -> None:
    write_json(_journal_path(base), journal, root=base)


def _interrupted(plan: MigrationPlan, step: int, exc: BaseException) -> WorkspaceBusy:
    text = _text(plan.language)
    return WorkspaceBusy(text["interrupted"].format(step=step, detail=str(exc) or type(exc).__name__),
                         text["interrupted_next"].format(project=plan.project_id))


def apply_migration(plan: MigrationPlan, root: Path | None = None) -> dict[str, Any]:
    """Run the plan (the seven journaled steps of the module docstring) and return the command's JSON."""
    root = _root(root)
    text = _text(plan.language)
    if plan.already_v2:
        return {"project_id": plan.project_id, "client": plan.client, "applied": False, "already_v2": True, "moved": 0,
                "message": text["already"]}
    if plan.conflicts:  # step 1 (B2): refuse before anything moves
        return {"project_id": plan.project_id, "client": plan.client, "applied": False, "moved": 0,
                "conflicts": plan.conflicts, "message": text["conflict"].format(count=len(plan.conflicts)),
                "next_step": text["conflict_next"].format(project=plan.project_id)}
    flat = _flat(plan.project_id, root)
    target = workspace_path_for(plan.project_id, plan.client, root)
    found = _find_journal(plan.project_id, plan.client, root)
    journal = found[0] if found else {"version": JOURNAL_VERSION, "project_id": plan.project_id, "client": plan.client,
                                      "started_at": utc_now(), "step": 1, "plan": plan.to_dict()}
    base = found[1] if found else flat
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

    _write_journal(base, journal)  # step 1 (no conflict) is recorded before anything moves
    if step(2):
        try:
            _move_folder(flat, target, plan, root)
        except (OSError, WorkspaceBusy) as exc:
            raise _interrupted(plan, 2, exc) from exc
        base = target
        finish(2)
    base = target
    if step(3):
        _backup(target)
        finish(3)
    if step(4):
        try:
            _apply_moves(target, plan)
        except WorkspaceBusy as exc:
            raise WorkspaceBusy(text["interrupted"].format(step=4, detail=str(exc)),
                                text["interrupted_next"].format(project=plan.project_id)) from exc
        except OSError as exc:
            raise _interrupted(plan, 4, exc) from exc
        _migrate_rows(target, plan, root)
        finish(4)
    report: dict[str, Any] = {"rewritten": [], "unmapped": [], "notes": []}
    if step(5):
        if "series_before" not in journal:  # R41: the series' brief hashes as the series code computes them, pre-rewrite
            journal["series_before"] = _series_hashes(target, plan)
            _write_journal(target, journal)
        try:
            _rewrite_files(target, plan, journal)
        except WorkspaceBusy as exc:
            raise WorkspaceBusy(text["interrupted"].format(step=5, detail=str(exc)),
                                text["interrupted_next"].format(project=plan.project_id)) from exc
        except OSError as exc:
            raise _interrupted(plan, 5, exc) from exc
        _follow_hashes(target, plan, journal["file_hashes"])
        _follow_series(target, plan, journal.get("series_before") or {}, journal["file_hashes"])
        finish(5)
    report["rewritten"] = list(journal.get("rewritten", []))
    report["unmapped"] = list(journal.get("unmapped", []))
    if step(6):
        journal["notes"] = _finish_settings(target, plan)
        finish(6)
    report["notes"] = [*journal.get("notes", []), *plan.notes]  # plan.notes: the repo .gitignore advice (R46)
    forget_workspace(plan.project_id)
    reindex = _reindex(plan)
    if reindex.get("error"):
        report["notes"].append(text["reindex_failed"].format(error=reindex["error"], project=plan.project_id))
    moved_total = sum(1 for m in plan.moves if m.new != m.old and m.reason != "in place")  # Minor 9: the plan's moves
    result = {
        "project_id": plan.project_id, "client": plan.client, "applied": True, "moved": moved_total,
        "workspace": target.relative_to(root).as_posix(),
        "backup": layout.rel("migration_backup"),
        "not_registered": [m.new for m in plan.moves if m.reason == "not registered"],
        "unmapped_files": [m.new for m in plan.moves if m.reason == "unmapped"],
        "unmapped_strings": report["unmapped"], "rewritten": report["rewritten"], "notes": report["notes"],
        "reindex": reindex, "report": [layout.rel("migration_report_json"), layout.rel("migration_report_md")],
    }
    result["runtime_files"] = list(plan.runtime)
    _write_reports(target, plan, result, applied=True)
    _remove_runtime_files(target, plan)
    _remove_empty_legacy_folders(target)
    remove(_journal_path(target), root=target)
    forget_workspace(plan.project_id)
    return result


def _move_folder(flat: Path, target: Path, plan: MigrationPlan, root: Path) -> None:
    """Step 2: ``workspaces/<pid>`` -> ``workspaces/<client>/projects/<pid>``. The command's lock file lives inside the
    folder; Windows cannot rename a folder holding an open file, so the lock moves with it (addendum 1)."""
    from .core.lock import relocate

    if not flat.exists() and target.exists():
        return  # moved by the interrupted run
    from .workspace import ensure_client

    ensure_client(plan.client, root, created_by="/migrate")  # N4: the marker first, then CLIENT.md, .gitignore, projects/
    if target.is_dir() and not any(path.is_file() for path in target.rglob("*")):  # Minor 5: only empty folders
        for folder in sorted(target.rglob("*"), key=lambda p: len(p.parts), reverse=True):
            remove(folder, root=target)
        remove(target, root=target.parent)
    relocate(flat, target, lambda: move(flat, target, root=root / "workspaces"))
    forget_workspace(plan.project_id)


def _backup(base: Path) -> None:
    """Step 3: ``layout.rel("migration_backup")`` with every file of the 0.5x workspace except the memory index
    (rebuilt in step 7) and the cache (the lock, earlier backups)."""
    backup = layout.artifact_path(base, "migration_backup")
    if backup.is_file():
        return
    memory = layout.CATALOG["memory_dir"].legacy
    cache = layout.CACHE
    own = {layout.rel(key) for key in ("migration_journal", "migration_report_json", "migration_report_md")}  # I4
    partial = backup.with_name(backup.name + ".partial")
    partial.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(base.rglob("*")):
            rel = path.relative_to(base).as_posix()
            if not path.is_file() or rel == memory or rel in own or rel.startswith((memory + "/", cache + "/")):
                continue
            archive.write(path, rel)
    move(partial, backup, root=base)


def _apply_moves(base: Path, plan: MigrationPlan) -> int:
    """Step 4: the moves, each with ``os.replace``. A move already done (source gone, destination there) is skipped,
    so a resumed run continues where the interrupted one stopped; the filesystem itself is the per-file journal."""
    done_now = 0
    for item in plan.moves:
        if item.new == item.old:
            continue
        source, destination = base / item.old, base / item.new
        if not source.exists():
            continue
        if destination.exists() and destination.read_bytes() != source.read_bytes():  # Minor 4: never overwrite
            raise InputError(_text(plan.language)["dest_exists"].format(path=item.new))
        _testing_failure(done_now)
        move(source, destination, root=base)
        done_now += 1
    return done_now


def _new_key(key: str, project_id: str, client: str, new_rel: str) -> str:
    """A stored path in the new tree, in the form it had (repo-relative, or absolute with the same head)."""
    text = str(key).replace("\\", "/")
    matches = list(re.finditer(rf"(?:^|/)workspaces/{re.escape(project_id)}/", text, re.IGNORECASE))
    head = text[: matches[-1].start()] if matches else ""
    head = head + "/" if head and not head.endswith("/") else head
    return f"{head}workspaces/{client}/projects/{project_id}/{new_rel}"


def _v2_relative(key: str, project_id: str) -> str | None:
    text = str(key).replace("\\", "/")
    matches = list(re.finditer(rf"(?:^|/)workspaces/[^/]+/projects/{re.escape(project_id)}/", text, re.IGNORECASE))
    return text[matches[-1].end():] if matches else None


def _v2_kind(row: dict[str, Any], current_rel: str | None) -> str | None:
    """The row's kind in v2: a v2 kind stays; a 0.5x kind by the table of Task 12; `interaction`, `domain_update` and
    `external` (and an unknown kind) by the kind folder the file now sits in (it was chosen by the row's first event or
    authority, spec §9)."""
    kind = row.get("kind")
    if kind in layout.kinds():
        return kind
    if kind in _KIND_BY_LEGACY:
        return _KIND_BY_LEGACY[kind]
    located = layout.kind_for_path(current_rel) if current_rel else None
    return located or kind


def _migrate_rows(base: Path, plan: MigrationPlan, root: Path) -> None:
    """Step 4, the F-NN rows (spec §9): the file in the new tree becomes the row's path, the old path stays as alias
    (``attach_alias``), ``copies`` is emptied (the copy's file *is* the source now), the kind is the v2 kind, the role
    a 0.5x folder implied is written, and the outside original a copy came from gets an ``outside_origin`` record."""
    from .source_registry import attach_alias, ensure_registry, is_harvested

    path = layout.artifact_path(base, "source_manifest")
    manifest = read_json(path, None)
    if not isinstance(manifest, dict):
        return
    ensure_registry(manifest)
    pid, client = plan.project_id, plan.client
    table = {m.old.casefold(): m.new for m in plan.moves}
    records = manifest.setdefault("sources", {})
    handled: set[str] = set()
    now = utc_now()
    for row in manifest.get("registry") or []:
        current: list[str] = []
        aliases: list[str] = []
        outside: list[str] = []
        role = None
        for key in [*(row.get("copies") or []), *(row.get("paths") or [])]:
            rel = _flat_relative(key, pid)
            if rel is None:
                if _v2_relative(key, pid) is not None:
                    current.append(key)  # already a v2 path (a resumed run)
                elif key not in outside:
                    outside.append(key)
                continue
            new_rel = table.get(_norm(rel).casefold()) or layout.legacy_to_new(rel) or rel
            new_key = _new_key(key, pid, client, new_rel)
            if new_key not in current:
                current.append(new_key)
            aliases.append(key)
            found = layout.key_for_legacy(rel)
            role = role or (_ROLE_BY_LEGACY_KEY.get(found[0]) if found else None)
        if not current:
            continue
        row["paths"] = list(dict.fromkeys([*current, *aliases]))
        had_copies = bool(row.get("copies"))
        row["copies"] = []
        # 0.58.0: no frozen-row guard here on purpose. A 0.5x workspace predates /change --close (0.56.0), so none of its
        # rows can belong to a closed change, and this is the path rewrite of the layout itself, not a mutation of a row.
        for alias in aliases:
            attach_alias(row, alias)
        live = root / current[0]
        if live.is_file():
            digest = file_content_hash(live)
            if had_copies and digest != row.get("hash"):
                row.setdefault("origin_hash", row.get("hash"))
                row["hash"] = digest
        kind = _v2_kind(row, _v2_relative(current[0], pid))
        if kind:
            row["kind"] = kind
        if role and not row.get("role") and not is_harvested(row):
            row["role"] = role
        first = (row.get("events") or [{}])[0] or {}
        for alias in aliases:
            old_record = records.pop(alias, None)
            if old_record is not None or current[0] not in records:
                record = {**(old_record or {}), "path": current[0], "status": first.get("via") or "synced",
                          "source_id": row["id"], "event_id": first.get("event_id")}
                if live.is_file():
                    record.update(hash=file_content_hash(live), size=live.stat().st_size, last_seen_at=now)
                records[current[0]] = {**records.get(current[0], {}), **record}
            handled.add(alias)
        for origin in outside:
            if had_copies:
                records[origin] = {**records.get(origin, {}), "path": origin, "status": "outside_origin",
                                   "source_id": row["id"], "copied_to": current[0]}
        row["paths"] = [p for p in row["paths"] if p not in outside or not had_copies]
    for key in list(records):
        if key in handled:
            continue
        rel = _flat_relative(key, pid)
        if rel is None:
            continue
        new_rel = table.get(_norm(rel).casefold()) or layout.legacy_to_new(rel) or layout.unmapped_path(rel)
        record = records.pop(key)
        new_key = _new_key(key, pid, client, new_rel)
        records[new_key] = {**record, "path": new_key}
    write_json(path, manifest, root=base)


def _rewrite_files(base: Path, plan: MigrationPlan, journal: dict[str, Any]) -> None:
    """Step 5: rewrite the path strings of every Markdown/JSON file of the working, deliverable, change and state
    folders. The journal collects the rewritten files, the strings no rule mapped and old hash -> new hash of each
    rewritten file; each batch's hash pairs are journaled before its files are written (I2), so a run interrupted here
    resumes with every pair (a file already rewritten does not change again, and its pair is already in the journal)."""
    from .core.io import write_bytes

    table = {m.old.casefold(): m.new for m in plan.moves}
    state = read_json(layout.artifact_path(base, "state"), {}) or {}
    manifest = read_json(layout.artifact_path(base, "source_manifest"), {}) or {}
    legacy_rows = {}
    for row in manifest.get("registry") or []:
        for key in row.get("paths") or []:
            rel = _flat_relative(key, plan.project_id)
            if rel:
                legacy_rows.setdefault(_norm(rel).casefold(), row)
    mapper = _mapper(table, _change_lookup(state, legacy_rows, plan.project_id))
    rewritten: list[str] = journal.setdefault("rewritten", [])
    unmapped: list[str] = journal.setdefault("unmapped", [])
    file_hashes: dict[str, dict[str, Any]] = journal.setdefault("file_hashes", {})
    pending: list[tuple[Path, bytes]] = []
    written = 0

    def flush() -> None:
        nonlocal written
        _write_journal(base, journal)
        for target, data in pending:
            if os.environ.get("SENTINEL_TESTING") == "1" and FAIL_AFTER_REWRITES is not None and written >= FAIL_AFTER_REWRITES:
                raise OSError(f"FAIL_AFTER_REWRITES={FAIL_AFTER_REWRITES} (test hook)")
            write_bytes(target, data, root=base)
            written += 1
        pending.clear()

    for path in sorted(base.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(base).as_posix()
        if not _rewritable(rel):
            continue
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        new_text, missed = _rewrite_text(rel, text, mapper, table, plan.project_id, plan.client)
        unmapped.extend(entry for entry in (f"{rel}: {value}" for value in dict.fromkeys(missed)) if entry not in unmapped)
        if new_text == text:
            continue
        data = new_text.encode("utf-8")
        if rel not in rewritten:
            rewritten.append(rel)
        if rel not in file_hashes:  # a resumed run finds the file already rewritten: its first pair stays
            olds = list(dict.fromkeys([content_sha256(raw), hashlib.sha256(raw).hexdigest()]))  # IMP-291: either form
            file_hashes[rel] = {"old": olds, "new": content_sha256(data),  # the old forms -> the same form, new
                                "pairs": {content_sha256(raw): content_sha256(data),
                                          hashlib.sha256(raw).hexdigest(): hashlib.sha256(data).hexdigest()}}
        pending.append((path, data))
        if len(pending) >= _REWRITE_BATCH:
            flush()
    flush()


_PATHLIKE_RE = re.compile(r"workspaces|00_raw|0[0-9]_[a-z]|memory\.lancedb|\.series_work", re.IGNORECASE)


def _rewrite_text(rel: str, text: str, mapper: Callable[[str], str | None], table: dict[str, str], project_id: str,
                  client: str) -> tuple[str, list[str]]:
    """Step 5 (and its forecast in the plan): a JSON file is rewritten on its decoded strings (E2, review), so an
    ASCII-escaped citation (``\\u00f1``) or a path with spaces is mapped whole; Markdown and a file that is not valid
    JSON go through ``layout.rewrite_paths`` on the text."""
    folded = rel.casefold()
    if folded.endswith(".json"):
        done = _rewrite_json(text, mapper, table, project_id, client)
        if done is not None:
            return done
    elif folded.endswith(".jsonl"):
        out: list[str] = []
        missed: list[str] = []
        for line in text.split("\n"):
            done = _rewrite_json(line, mapper, table, project_id, client) if line.strip() else (line, [])
            if done is None:
                done = layout.rewrite_paths(_spaced_moves(line, table), mapper, project_id, client, json_text=True)
            out.append(done[0])
            missed.extend(done[1])
        return "\n".join(out), missed
    return layout.rewrite_paths(_spaced_moves(text, table), mapper, project_id, client, json_text=_is_json(rel))


def _spaced_moves(value: str, table: dict[str, str]) -> str:
    """A moved file whose name has a space (``Proveedores — Alta.md``) is cut by the path scanner at the space; its
    citations are replaced whole first (any letter case), so the rest of the scan sees a v2 path."""
    folded = value.casefold()
    for old, new in sorted(((o, n) for o, n in table.items() if re.search(r"\s", o) and o != n.casefold()),
                           key=lambda pair: -len(pair[0])):
        if old in folded:
            value = re.sub(re.escape(old), lambda _m, new=new: new, value, flags=re.IGNORECASE)
            folded = value.casefold()
    return value


def _rewrite_json(text: str, mapper: Callable[[str], str | None] | None, table: dict[str, str], project_id: str,
                  client: str, *, string_fn: Callable[[str], tuple[str, list[str]]] | None = None,
                  pathlike: re.Pattern[str] | None = None) -> tuple[str, list[str]] | None:
    """The JSON ``text`` with every string (keys too) rewritten as decoded text; each changed string is replaced in
    place in its encoded form (``ensure_ascii`` or not, as the file wrote it), so the file keeps its layout. A string
    whose encoded form is not found (another escape style) is left as it was and listed as unmapped: never a silent
    dangling path. None when ``text`` is not JSON."""
    try:
        data = parse_json(text)
    except ValueError:
        return None
    strings: set[str] = set()

    def collect(node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                strings.add(key)
                collect(value)
        elif isinstance(node, list):
            for value in node:
                collect(value)
        elif isinstance(node, str):
            strings.add(node)

    collect(data)
    out, missed = text, []
    for value in sorted((s for s in strings if (pathlike or _PATHLIKE_RE).search(s)), key=len, reverse=True):
        new, miss = string_fn(value) if string_fn else _rewrite_string(value, mapper, table, project_id, client)  # type: ignore[arg-type]
        missed.extend(miss)
        if new == value:
            continue
        found = False
        for ascii_only in (False, True):
            literal = json.dumps(value, ensure_ascii=ascii_only)
            if literal in out:
                out, found = out.replace(literal, json.dumps(new, ensure_ascii=ascii_only)), True
        if not found:
            missed.append(value)
    return out, missed


def _rewrite_string(value: str, mapper: Callable[[str], str | None], table: dict[str, str], project_id: str,
                    client: str) -> tuple[str, list[str]]:
    """One decoded string: a whole path the plan moves (spaces and any letter allowed) maps as one; else the paths
    inside the text."""
    text = value.replace("\\", "/")
    rel = _flat_relative(text, project_id)
    prefixed = rel is not None
    if rel is None and value == value.strip() and _LEGACY_TOP.match(text):
        rel = text
    if rel is not None and value == value.strip():
        new = table.get(_norm(rel).casefold())
        if new is not None and new != _norm(rel):
            return (_new_key(text, project_id, client, new) if prefixed else new), []
    if "\\" in value:  # item 3 (re-review 2): `00_raw\d+` is a regex, not a path; a backslash path maps only when it
        mapper = _strict_mapper(mapper, table)  # names a moved file or a 0.5x folder, else it is listed as unmapped
    return layout.rewrite_paths(_spaced_moves(value, table), mapper, project_id, client)


def _strict_mapper(mapper: Callable[[str], str | None], table: dict[str, str]) -> Callable[[str], str | None]:
    def strict(rel: str) -> str | None:
        if rel.casefold() in table:
            return table[rel.casefold()]
        found = layout.key_for_legacy(rel)
        return mapper(rel) if found is not None and not found[3] else None
    return strict


def _follow_hashes(base: Path, plan: MigrationPlan, file_hashes: dict[str, dict[str, Any]]) -> None:
    """Step 5: the recorded hash of a file step 5 rewrote follows the rewrite, so a path rewrite never reads as a hand
    edit or as drift. Only a hash tied to that file's path changes (E1, review): a ``{path: hash}`` entry
    (``artifact_hashes``, ``derived_source_fingerprints``) or a record with ``path`` and ``hash`` (the manifest's report
    records); a hash that merely equals the old value (a source with the same bytes) is never touched, and an F-NN row
    (``paths``, no ``path``) never is. A recorded hash that already differed (a real hand edit) stays as it was."""
    if not file_hashes:
        return
    by_path = {rel.casefold(): _pairs(entry) for rel, entry in file_hashes.items()}

    def tied(key: object) -> dict[str, str] | None:
        text = str(key).replace("\\", "/")
        rel = _v2_relative(text, plan.project_id)
        return by_path.get(_norm(rel if rel is not None else text).casefold())

    def follow(node: Any, owner: tuple[str, ...] = ()) -> bool:
        changed = False
        if isinstance(node, dict):
            siblings = [pairs for value in node.values() if isinstance(value, str) and (pairs := tied(value))]
            if len(owner) == 4 and owner[0] == "changes" and owner[2] == "backlog_releases":  # specs_sha256 of a release
                pairs_of = by_path.get(layout.rel("specs", change=owner[1], release=owner[3]).casefold())
                siblings += [pairs_of] if pairs_of else []
            for key, value in list(node.items()):
                if isinstance(value, str) and _HASH_RE.fullmatch(value):
                    entry = tied(key)  # {path: hash}
                    if entry is None and _HASH_FIELD.match(str(key)):  # R41: a hash field of a record naming the file
                        entry = next((pairs for pairs in siblings if value in pairs), None)
                    if entry and value in entry:
                        node[key], changed = entry[value], True
                elif isinstance(value, (dict, list)):
                    changed = follow(value, (*owner, str(key))) or changed
        elif isinstance(node, list):
            for value in node:
                changed = follow(value, owner) or changed
        return changed

    state_dir = base / layout.STATE
    for path in sorted(state_dir.rglob("*.json")) if state_dir.is_dir() else []:
        if not path.is_file() or path == _journal_path(base):
            continue
        data = read_json(path, None)
        if isinstance(data, (dict, list)) and follow(data):
            _write_json_like(path, data, base)


_HASH_FIELD = re.compile(r"^(?:hash|sha256|.+_hash|.+_sha256)$", re.IGNORECASE)
_SERIES_FILES = ("series_proposal", "series_partition", "series_map", "series_report", "split_assessment_json")


def _pairs(entry: dict[str, Any]) -> dict[str, str]:
    """old hash -> new hash of one rewritten file, each in its own form (IMP-291 content form, raw sha256)."""
    if isinstance(entry.get("pairs"), dict):
        return dict(entry["pairs"])
    return {old: entry["new"] for old in entry.get("old") or []}


def _series_scopes(base: Path, plan: MigrationPlan) -> list[str | None]:
    """The project (None) and every change with a series file (proposal, partition, map or assessment)."""
    state = read_json(layout.artifact_path(base, "state"), {}) or {}
    scopes: list[str | None] = [None, *sorted(c for c in (state.get("changes") or {}) if _CHANGE_RE.fullmatch(str(c)))]
    found = []
    for change in scopes:
        try:
            if any(layout.artifact_path(base, key, change=change).is_file() for key in _SERIES_FILES):
                found.append(change)
        except layout.LayoutError:
            continue
    return found


def _series_hashes(base: Path, plan: MigrationPlan) -> dict[str, str]:
    """scope ("" = the project, else the change id) -> the brief hash the series code compares (``series_scope``)."""
    from .series_scope import series_scope

    found: dict[str, str] = {}
    for change in _series_scopes(base, plan):
        forget_workspace(plan.project_id)
        try:
            sha = series_scope(plan.project_id, change).brief_sha256
        except Exception:  # noqa: BLE001 - a scope that cannot be read keeps its stored hashes as they are
            continue
        if sha:
            found[change or ""] = sha
    return found


def _follow_series(base: Path, plan: MigrationPlan, before: dict[str, str], file_hashes: dict[str, dict[str, Any]]) -> None:
    """R41 (re-review 2): the ``brief_sha256`` of the series files (proposal, partition, map, assessment) of a scope
    follows the brief that step 5 rewrote: a series that was current before the rewrite is current after it, so
    ``/split --move`` and ``--confirm`` are not blocked by a path rewrite. A stored hash that already differed (a brief
    changed after the series was confirmed) stays as it was."""
    after = _series_hashes(base, plan)
    for scope, new in after.items():
        change = scope or None
        olds = {before.get(scope)} - {None, new}
        brief = file_hashes.get(layout.rel("brief", change=change))
        if brief:
            olds |= {old for old in _pairs(brief) if old != new}
        if not olds:
            continue
        for key in _SERIES_FILES:
            path = layout.artifact_path(base, key, change=change)
            data = read_json(path, None) if path.is_file() else None
            if isinstance(data, dict) and data.get("brief_sha256") in olds:
                data["brief_sha256"] = new
                _write_json_like(path, data, base)


def _write_json_like(path: Path, data: Any, base: Path) -> None:
    """Write ``data`` back in the form the file had (indent, separators, ``ensure_ascii``, trailing newline; key order
    is the parsed order): only the changed values differ. A form not recognised is written as ``write_json`` does."""
    from .core.io import write_bytes

    raw = _read_text(path) or ""
    newline = "\r\n" if "\r\n" in raw else "\n"  # a Windows checkout or editor: CRLF stays CRLF
    text = raw.replace("\r\n", "\n")
    original = parse_json(text) if text.strip() else None
    body = text.rstrip()
    tail = text[len(body):]
    for indent in (2, 4, None, 1, 3, "\t"):
        for separators in ((",", ": "), (",", ":"), (", ", ": ")):
            for ascii_only in (False, True):
                if indent is not None and separators == (", ", ": "):
                    continue
                if json.dumps(original, indent=indent, separators=separators, ensure_ascii=ascii_only) == body:
                    new = json.dumps(data, indent=indent, separators=separators, ensure_ascii=ascii_only) + tail
                    write_bytes(path, new.replace("\n", newline).encode("utf-8"), root=base)
                    return
    write_json(path, data, root=base)


def _finish_settings(base: Path, plan: MigrationPlan) -> list[str]:
    """Step 6 (B5): config without ``memory.context_folders``, the v2 workspace ``.gitignore`` keeping the user's own
    lines, ``layout_version: 2`` in the state, and the generated indexes."""
    text = _text(plan.language)
    notes: list[str] = []
    config = layout.artifact_path(base, "config")
    current = _read_text(config) if config.is_file() else None
    if current is not None:
        cleaned = _drop_context_folders(current)
        if cleaned != current:
            write_text(config, cleaned, root=base, newline="")
            notes.append(text["config_note"])
    gitignore = layout.artifact_path(base, "workspace_gitignore")
    old = _read_text(gitignore) if gitignore.is_file() else ""
    new, translated = _v2_gitignore(old or "", plan)
    if new != old:
        write_text(gitignore, new, root=base, newline="")
        if _effective_ignore_lines(new) != _effective_ignore_lines(old or ""):  # N5: a reorder or a resumed step 6 says nothing
            notes.append(text["gitignore_note"])
    for line, forms in translated:
        notes.append(text["gitignore_rewritten"].format(line=line, new=", ".join(f"`{form}`" for form in forms)))
    state_file = layout.artifact_path(base, "state")
    state = read_json(state_file, {}) or {}
    if state.get("layout_version") != V2_LAYOUT_VERSION or state.get("client_id") != plan.client:
        state["layout_version"] = V2_LAYOUT_VERSION  # layout 3 is the next step (migrate_v3), run by the same --apply
        state["client_id"] = plan.client  # spec §6, as /init writes it
        _write_json_like(state_file, state, base)
    _refresh_indexes(plan.project_id, base)
    _write_source_log(base, plan)
    return notes


def _write_source_log(base: Path, plan: MigrationPlan) -> None:
    from .source_registry import ensure_registry, write_source_log

    manifest = read_json(layout.artifact_path(base, "source_manifest"), None)
    if isinstance(manifest, dict) and manifest.get("registry"):
        forget_workspace(plan.project_id)
        write_source_log(plan.project_id, ensure_registry(manifest), layout.artifact_path(base, "source_log"), plan.language)


def _drop_context_folders(text: str) -> str:
    """``memory.context_folders`` (a list under ``memory:``) out of the YAML config, every other line kept."""
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    skipping = None
    in_memory = False
    for line in lines:
        stripped = line.strip()
        indent = len(line) - len(line.lstrip(" "))
        if skipping is not None:
            if stripped and (indent > skipping or (indent == skipping and stripped.startswith("- "))):
                continue
            skipping = None
        if indent == 0 and stripped and not stripped.startswith("#"):
            in_memory = stripped.startswith("memory:")  # Minor 6: only the block under `memory:`
        if in_memory and stripped.startswith("context_folders:") and indent > 0:
            skipping = indent
            continue
        out.append(line)
    return "".join(out)


def _ignore_forms(line: str, plan: MigrationPlan) -> list[str]:
    """I1 (review): the v2 forms of a user ignore line that names a 0.5x folder, so what it hid stays hidden: the
    folder its files landed in (the map's folder, or the folder a sub-tree kept its shape under, such as
    ``2_work/unmapped/...``), else each moved file it covered; a pattern goes through the map as it is."""
    stripped = line.strip()
    negated = stripped.startswith("!")
    body = stripped[1:] if negated else stripped
    anchored, folder = body.startswith("/"), body.endswith("/")
    path = body.strip("/")
    mapped = layout.legacy_to_new(path) or _state_backup(path) or layout.unmapped_path(path)
    folders: list[str] = []
    files: list[str] = []
    if re.search(r"[*?\[]", path):
        return [form for form in _glob_forms(path, folder, plan, ("!" if negated else "") + ("/" if anchored else ""))
                if form != stripped]
    else:
        exact = [m.new for m in plan.moves if m.old.casefold() == path.casefold()]
        inner = [m for m in plan.moves if m.old.casefold().startswith(path.casefold() + "/")]
        files.extend(exact)
        for item in inner:
            tail = item.old[len(path) + 1:]
            if item.new.casefold().startswith(mapped.casefold() + "/"):
                folders.append(mapped)
            elif item.new.casefold().endswith("/" + tail.casefold()):
                folders.append(item.new[: -len(tail) - 1])
            else:
                files.append(item.new)
        if not exact and not inner:
            folders.append(mapped)
    prefix = ("!" if negated else "") + ("/" if anchored else "")
    forms = [prefix + f + ("/" if folder else "") for f in dict.fromkeys(folders)]
    forms += [prefix + f for f in dict.fromkeys(files) if not any(f.startswith(d + "/") for d in folders)]
    return [form for form in forms if form != stripped]


def _gitignore_regex(pattern: str, folder: bool) -> re.Pattern[str]:
    """A gitignore pattern (relative to the workspace, without ``!``, leading or trailing ``/``) as a regex over a
    file's workspace path: ``**``, ``*``, ``?`` and ``[...]``; a pattern with a ``/`` is anchored, one without matches at
    any depth; what matches a folder covers everything in it (``folder``: only a folder can match)."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        elif pattern[i] == "[" and "]" in pattern[i + 1:]:
            end = pattern.index("]", i + 1)
            body = pattern[i + 1:end]
            out, i = out + "[" + ("^" + body[1:] if body.startswith("!") else body) + "]", end + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    head = "" if "/" in pattern else "(?:.*/)?"
    return re.compile(head + out + ("/.+" if folder else "(?:/.+)?") + "$", re.IGNORECASE)


def _glob_forms(path: str, folder: bool, plan: MigrationPlan, prefix: str) -> list[str]:
    """I1, glob lines (re-review): the legacy head of the pattern (the segments before the first glob) is translated
    to every v2 folder its files landed in -- the project's (``1_sources/**/*.docx``) and, when the 0.5x folder held a
    change's sources, every change's (``4_changes/*/1_sources/**/*.docx``) -- and a file still not covered gets the
    pattern's last segment in its new folder, else its own path. The original line is kept by the caller."""
    regex = _gitignore_regex(path, folder)
    matched = [m for m in plan.moves if m.new != m.old and regex.match(m.old)]
    segments = path.split("/")
    first = next(i for i, segment in enumerate(segments) if re.search(r"[*?\[]", segment))
    head, rest = "/".join(segments[:first]), "/".join(segments[first:])
    mapped = (layout.legacy_to_new(head) or _state_backup(head) or layout.unmapped_path(head)) if head else ""
    patterns = [f"{mapped}/{rest}" if mapped else rest]
    for item in matched:
        change = re.match(r"(?i)" + re.escape(layout.DOORS[-1]) + r"/[^/]+/(.*)$", item.new)
        if mapped and change and change.group(1).casefold().startswith(mapped.casefold() + "/"):
            patterns.append(f"{layout.DOORS[-1]}/*/{mapped}/{rest}")
    patterns = list(dict.fromkeys(patterns))
    extra: list[str] = []
    for item in matched:
        if any(_gitignore_regex(p, folder).match(item.new) for p in patterns + extra):
            continue
        near = f"{item.new.rsplit('/', 1)[0]}/{segments[-1]}" if "/" in item.new else segments[-1]
        extra.append(near if _gitignore_regex(near, folder).match(item.new) else item.new)
    slash = "/" if folder else ""
    return [prefix + p + slash for p in patterns] + [prefix + p + (slash if p not in (m.new for m in matched) else "")
                                                      for p in dict.fromkeys(extra)]


def _effective_ignore_lines(text: str) -> set[str]:
    """The rules of a ``.gitignore`` (blank lines, comments and order do not change what it ignores)."""
    return {line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")}


def _v2_gitignore(old: str, plan: MigrationPlan) -> tuple[str, list[tuple[str, list[str]]]]:
    """The v2 workspace ``.gitignore`` (B5): the template's rules, then the lines the user added to the 0.5x file (every
    line of the 0.5x template, which Sentinel wrote, is dropped: its ``.sentinel/`` rule would hide the state). A user
    line naming a 0.5x folder is kept and followed by its v2 forms (I1); the second value lists them for the report."""
    from .workspace import workspace_gitignore

    with layout.active("legacy"):
        legacy_lines = set(workspace_gitignore().splitlines())
        # M2 (R47): the 0.5x release rules (IMP-361) are Sentinel's too, in each spelling they were written
        for folder in (layout.rel("series_work_dir"), layout.rel("packs_dir") + "/r*/views/*.html"):
            legacy_lines |= {f"{lead}{folder.rstrip('/')}{tail}" for lead in ("", "/") for tail in ("", "/")
                             if tail == "" or not folder.endswith(".html")}
    sentinel_lines = legacy_lines | {".sentinel/", "# IMP-241: workspace-local themes (brand palettes, fonts) never enter git.",
                                     "# IMP-361: release mirrors (a full workspace copy, raw sources included) and release views."}
    template = workspace_gitignore()
    own: list[str] = []
    translated: list[tuple[str, list[str]]] = []
    present = set(old.splitlines())
    for line in old.splitlines():
        if not line.strip() or line in sentinel_lines or line in template.splitlines() or line == _OWN_HEADER:
            continue  # N3: a resumed step 6 reads its own output (header and added forms) and adds nothing twice
        if line in own:
            continue
        own.append(line)
        if not line.strip().startswith("#") and _LEGACY_TOP.match(line.strip().lstrip("!").lstrip("/")):
            forms = _ignore_forms(line, plan)
            own.extend(form for form in forms if form not in present and form not in own)
            if forms:
                translated.append((line.strip(), forms))
    if not own:
        return template, translated
    return template + _OWN_HEADER + "\n" + "\n".join(own) + "\n", translated


_OWN_HEADER = "# Your own rules (kept by /migrate)"


def _reindex(plan: MigrationPlan) -> dict[str, Any]:
    """Step 7: ``/reindex --full`` in process (spec §9: the memory is rebuilt, never migrated)."""
    from .memory import reindex_workspace

    try:
        result = reindex_workspace(plan.project_id, full=True)
    except Exception as exc:  # noqa: BLE001 - the move is done; a memory failure is reported with its fix
        return {"error": f"{type(exc).__name__}: {exc}"}
    return {key: result[key] for key in ("indexed", "skipped", "embedded") if isinstance(result, dict) and key in result}


def _remove_runtime_files(base: Path, plan: MigrationPlan) -> None:
    """Step 7: the 0.5x lock and orphan temp files (in the backup zip); never the lock this command holds."""
    for rel in plan.runtime:
        path = base / rel
        if rel.casefold() != layout.rel("lock").casefold() and path.is_file():
            remove(path, root=base)


def _remove_empty_legacy_folders(base: Path) -> None:
    """Step 7 (B3): only folders of the 0.5x layout left empty by the moves are removed; nothing else is deleted."""
    folders = sorted((p for p in base.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True)
    for folder in folders:
        rel = folder.relative_to(base).as_posix()
        legacy = _LEGACY_TOP.match(rel) or any(rel == d or rel.startswith(d + "/") for d in _LEGACY_SENTINEL_DIRS)
        if legacy and not any(folder.iterdir()):
            remove(folder, root=base)


# --- report ----------------------------------------------------------------------------------------------------------


def _why(item: Move, text: dict[str, str]) -> str:
    if item.reason == "stays":
        return text["stays"]
    if item.reason == "not registered":
        return text["not_registered"]
    if item.reason == "unmapped":
        return text["unmapped_file"]
    if item.reason == "payload":
        return text["payload"]
    if item.reason == "in place":
        return text["in_place"]
    if item.reason.startswith("collision:"):
        return text["collision"].format(other=f"`{item.reason.split(':', 1)[1]}`")
    return text["registered"].format(sid=item.registered) if item.registered else text["map"]


def render_report(plan: MigrationPlan, result: dict[str, Any] | None, applied: bool) -> str:
    """``2_work/migration_report.md``: every file of the 0.5x workspace with its destination and why, the files whose
    paths were rewritten, the strings no rule mapped, the conflicts."""
    text = _text(plan.language)
    lines = [f"# {text['title'].format(project=plan.project_id)}", "",
             f"{layout.INDEX_HEADER}.", ""]
    if applied and result:
        lines.append(text["intro_apply"].format(backup=result.get("backup", layout.rel("migration_backup"))))
    else:
        lines.append(text["intro_dry"].format(project=plan.project_id))
    lines += ["", f"## {text['moves']}", "", f"| {text['old']} | {text['new']} | {text['why']} |", "|---|---|---|"]
    for item in plan.moves:
        lines.append(f"| `{item.old}` | `{item.new}` | {_why(item, text)} |")
    rewritten = (result or {}).get("rewritten") if applied else plan.rewrites
    unmapped = (result or {}).get("unmapped_strings") if applied else plan.unmapped
    runtime = [rel for rel in plan.runtime if rel.casefold() != layout.rel("lock").casefold()]
    for title, values in ((text["rewrites"], rewritten), (text["unmapped"], unmapped),
                          (text["conflicts"], plan.conflicts), (text["runtime"], runtime)):
        lines += ["", f"## {title}", ""]
        lines += [f"- `{value}`" for value in values or []] or [text["none"]]
    notes = ((result or {}).get("notes") if applied else plan.notes) or []
    if notes:
        lines += ["", f"## {text['notes']}", "", *[f"- {note}" for note in notes]]
    return "\n".join(lines) + "\n"


def _write_reports(base: Path, plan: MigrationPlan, result: dict[str, Any] | None, applied: bool) -> None:
    data = {"project_id": plan.project_id, "client": plan.client, "applied": applied, "generated_at": utc_now(),
            "moves": [asdict(m) for m in plan.moves], "conflicts": plan.conflicts,
            "rewritten": (result or {}).get("rewritten", plan.rewrites) if applied else plan.rewrites,
            "unmapped_strings": (result or {}).get("unmapped_strings", plan.unmapped) if applied else plan.unmapped,
            "notes": (result or {}).get("notes", []) if applied else plan.notes}
    write_json(layout.artifact_path(base, "migration_report_json"), data, root=base)
    write_text(layout.artifact_path(base, "migration_report_md"), render_report(plan, result, applied), root=base,
               newline="")


# --- the command -----------------------------------------------------------------------------------------------------


def migrate(project_id: str, client: str | None = None, apply: bool = False, root: Path | None = None) -> dict[str, Any]:
    """``/migrate PROJECT [--client CLIENT] [--apply | --dry-run]``: the dry run (default) writes only the report into
    the 0.5x folder; ``--apply`` runs the plan."""
    from . import migrate_v3

    root = _root(root)
    plan = plan_migration(project_id, client, root)
    if apply:
        result = apply_migration(plan, root)
        if plan.conflicts:
            return result
        # R-b: the second step, in the same --apply: a workspace of layout 2 (just migrated, or migrated before) -> 3
        step3 = migrate_v3.migrate_v3(project_id, apply=True, root=root, client=plan.client)
        if plan.already_v2:
            return step3
        result["layout_v3"] = step3
        result["layout_version"] = layout.LAYOUT_VERSION
        return result
    if plan.already_v2:  # layout 2: the report of the v3 step; layout 3: a no-op
        return migrate_v3.migrate_v3(project_id, apply=False, root=root, client=plan.client)
    plan.notes.append(migrate_v3.TEXT["es" if plan.language == "es" else "en"]["from_05x"])
    result = {"project_id": project_id, "client": plan.client, "applied": False, "dry_run": True, "moved": 0,
              "already_v2": plan.already_v2, "moves": len([m for m in plan.moves if m.new != m.old]),
              "not_registered": [m.new for m in plan.moves if m.reason == "not registered"],
              "unmapped_files": [m.new for m in plan.moves if m.reason == "unmapped"],
              "unmapped_strings": plan.unmapped, "rewrites": plan.rewrites, "conflicts": plan.conflicts,
              "notes": plan.notes}
    if plan.already_v2:
        result["message"] = _text(plan.language)["already"]
        return result
    base = _flat(project_id, root)
    if plan.resumed_step and not base.exists():
        base = workspace_path_for(project_id, plan.client, root)
    _write_reports(base, plan, None, applied=False)
    result["report"] = [layout.rel("migration_report_json"), layout.rel("migration_report_md")]
    return result
