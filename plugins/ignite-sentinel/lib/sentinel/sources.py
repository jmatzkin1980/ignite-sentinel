from __future__ import annotations

from collections.abc import Collection
from pathlib import Path
from typing import Any

from .core.words import localize_words
from .source_formats import SUPPORTED_SUFFIXES
from .core.hashing import content_sha256, file_content_hash, hash_matches
from .source_registry import (
    COPY_STATUSES,
    REGISTERING_STATUSES,
    attach_alias,
    attach_copy,
    close_row,
    SourceRegistryError,
    ensure_registry,
    RELIABILITY_VALUES,
    set_derived,
    set_reliability,
    normalize_role,
    display_role,
    set_role,
    find_row,
    format_source_id,
    mark_pending_version,
    row_role,
    harvest_role_message,
    is_harvested,
    open_row,
    PROJECT_SCOPE,
    in_scope,
    key_scope,
    registry_summary,
    source_groups,
    SOURCE_ROLES,
    role_is_declared,
    role_is_from_folder,
    row_for_content,
    row_for_hash,
    source_kind,
    update_row,
    write_source_log,
)
from .core import layout
from .core.io import write_text
from .source_routing import (
    cascade_impact,
    closing_report,
    default_authority,
    is_own_artifact_key,
    find_row_or_raise,
    role_authority,
    mark_cell,
    render_closing_report,
    resolve_precedence,
    row_authority,
    seed_impact,
    set_authority,
)
from .workspace import load_config, read_json, state_path, utc_now, workspace_path, write_json


TRACKED_SUFFIXES = set(SUPPORTED_SUFFIXES)  # REL-061: one list, `source_formats` (text + .docx/.xlsx/.pptx)
# IMP-293: files Sentinel writes into the scanned change-input buckets. They are
# never client input, even after a person edits them: a PROPOSED gap response
# is applied only through an explicit `/resolve-gaps --source`.
SENTINEL_OUTPUT_SUFFIXES: tuple[str, ...] = (
    "_impact_report.md",
    "_interaction_digest.md",
    "_gap_response_proposed.md",
    "_gap_resolution_report.md",
)

def source_manifest_path(project_id: str) -> Path:
    return layout.artifact_path(workspace_path(project_id), "source_manifest")


def source_log_path(project_id: str) -> Path:
    return layout.artifact_path(workspace_path(project_id), "source_log")


def load_source_manifest(project_id: str) -> dict[str, Any]:
    return ensure_registry(read_json(source_manifest_path(project_id), {"sources": {}}))


def save_source_manifest(project_id: str, manifest: dict[str, Any]) -> None:
    write_json(source_manifest_path(project_id), manifest)
    if manifest.get("registry"):  # IMP-250a: the human render follows every write
        write_source_log(project_id, manifest, source_log_path(project_id), _language(project_id))


def _language(project_id: str) -> str:
    language = read_json(state_path(project_id), {}).get("project_language", "en")
    return str(language if language in {"es", "en"} else "en")


def source_key(path: Path) -> str:
    """Workspace-root-relative key for a source; absolute only when it lives outside.

    Compares like with like (IMP-246): resolved against resolved, and the path as
    written against the cwd as written, because Windows can reach one folder by two
    spellings (8.3 short names such as RUNNER~1, junctions, symlinks).
    """
    cwd = Path.cwd()
    for candidate, base in ((path.resolve(), cwd.resolve()), (path.absolute(), cwd.absolute())):
        try:
            return candidate.relative_to(base).as_posix()
        except ValueError:
            continue
    return path.resolve().as_posix()


def file_hash(path: Path) -> str:
    return file_content_hash(path)  # IMP-291: a line-ending flip is not a new version


def source_record(path: Path, status: str, event_id: str | None = None, source_id: str | None = None) -> dict[str, Any]:
    stat = path.stat()
    record: dict[str, Any] = {
        "path": source_key(path),
        "hash": file_hash(path),
        "size": stat.st_size,
        "mtime": int(stat.st_mtime),
        "status": status,
        "event_id": event_id,
        "last_seen_at": utc_now(),
        "last_processed_at": utc_now(),
    }
    if source_id:
        record["source_id"] = source_id
    return record


def refuse_frozen(project_id: str, key: str | None = None, row: dict[str, Any] | None = None) -> None:
    """0.58.0 (owner ruling 4): a file under a closed change's folder is not registered, and a row a closed change froze
    (`change_close.closed_change_of_row`) is not reopened, aliased or changed: GateRefusal, exit 4, nothing written."""
    from .change_close import refuse_closed_path, refuse_frozen_row

    if key is not None:
        refuse_closed_path(project_id, key, str((row or {}).get("id", "")))
    if row is not None:
        refuse_frozen_row(project_id, row)


def frozen_ids(project_id: str, manifest: dict[str, Any]) -> set[str]:
    """The ids of the rows closed changes froze (read once per manifest; empty while no change is closed)."""
    from .change_close import _closed_ids, closed_change_of_row
    from .core.state import read_state

    state = read_state(project_id, {})
    if not _closed_ids(state):
        return set()
    return {str(row["id"]) for row in manifest.get("registry", []) if closed_change_of_row(project_id, row, state)}


def open_source_row(
    project_id: str, path: Path, via: str, event_id: str | None = None, fallback_kind: str | None = None
) -> str:
    """IMP-250a: open the F-NN row before a command crosses the source; returns its id.

    IMP-370: `fallback_kind` (the kind the /sync routing implies) gives the row its
    authority when its folder would leave it `unclassified`.
    """
    manifest = load_source_manifest(project_id)
    key = source_key(path)
    digest = file_hash(path)
    refuse_frozen(project_id, key, row_for_hash(manifest, digest, key_scope(key)))  # 0.58.0: never reopens a frozen row
    row = open_row(manifest, key, digest, via, event_id, scope=key_scope(key))  # R29: content + scope
    if fallback_kind and not row.get("authority") and row_authority(row) == "unclassified":
        row["authority"] = default_authority(fallback_kind, source_key(path))
    seed_impact(row)  # IMP-250b: authority + impact matrix on first sight
    save_source_manifest(project_id, manifest)
    return str(row["id"])


def declare_source_role(project_id: str, source_id: str, role: str) -> None:
    """IMP-400: persist the role a source plays in a change on its F-NN row."""
    manifest = load_source_manifest(project_id)
    row = find_row(manifest, source_id)
    if row is None:
        raise SourceRegistryError(f"fuente desconocida: {source_id}")
    set_role(row, role)
    save_source_manifest(project_id, manifest)


def _load_language(project_id: str, change_id: str | None) -> str:
    if change_id:
        from .changes import change_language, list_changes

        entry = list_changes(project_id).get(change_id)
        if entry:
            return change_language(project_id, entry)
    return _language(project_id)


def _inside(path: Path, folder: Path) -> bool:
    try:
        path.resolve().relative_to(folder.resolve())
        return True
    except ValueError:
        return False


def in_sources(project_id: str, path: Path) -> bool:
    """H29a (spec §3.3): `path` sits in `1_sources/` of the project or of one of its changes, where a dropped file is
    the registered source itself (registered in place, never copied)."""
    base = workspace_path(project_id)
    if not _inside(path, base):
        return False
    return layout.is_under_sources(path.resolve().relative_to(base.resolve()).as_posix())


def kinds_message(language: str, what: str = "") -> str:
    """The refusal of a file from outside the workspace that came with no kind (spec §3.2.4), with the kind list."""
    names = [kind for kind in layout.kinds() if kind != layout.UNSORTED]
    lead = what + ": " if what else ""
    if language == "es":
        return f"{lead}un archivo de afuera del workspace necesita --kind KIND; kinds: {', '.join(names)}"
    return f"{lead}a file from outside the workspace needs --kind KIND; kinds: {', '.join(names)}"


def check_kind(kind: str | None, language: str = "en") -> str:
    """A kind a file can be placed in (`unsorted` is where a file waits, never a destination)."""
    from .errors import InputError

    if not kind or kind not in layout.kinds() or kind == layout.UNSORTED:
        raise InputError(kinds_message(language, f"--kind {kind}" if kind else ""))
    return kind


def _registered_file(project_id: str, source: Path, change: str | None = None) -> Path | None:
    """The file in `1_sources/` already registered for this content (Review Focus 4: one row, no second copy).

    A source headed for a change's own folder reuses only a file of that change, and one headed for the project only a
    project file: two changes may start from the same text, and each keeps its own request (review 10a, minor 6)."""
    base = workspace_path(project_id)
    row = row_for_content(load_source_manifest(project_id), file_hash(source), change or PROJECT_SCOPE)  # R29
    for candidate in [*(row or {}).get("paths", []), *(row or {}).get("copies", [])]:
        found = Path(candidate) if Path(candidate).is_absolute() else Path.cwd() / candidate
        if found.is_file() and _inside(found, base) and in_sources(project_id, found):
            if layout.change_for_path(found.as_posix()) != change:
                continue
            return found
    return None


def stage_source(project_id: str, source: Path, kind: str | None, change: str | None = None,
                 language: str = "en") -> dict[str, Any]:
    """Where `source` is registered and the text to read from it (spec §3.2, §3.3).

    In `1_sources/` (project or change): the file itself, never copied. From outside: the file already registered
    for the same content, or one copy (redacted, `unique_path`) in the folder of `kind` (of `change` when given);
    without a kind the file is refused with the list of kinds. Reads before writing, so an unreadable format leaves
    nothing behind. A file in `1_sources/` goes through `register_in_place` (redacted in place, its original kept in the
    cache; a binary's extraction stored as state); any other file already in the workspace is redacted in memory only.
    """
    from .secrets_scan import ingest_source, pii_report_enabled, sanitize_text
    from .source_formats import read_source

    base = workspace_path(project_id)
    pii = pii_report_enabled(load_config(project_id))
    if in_sources(project_id, source):
        return stage_in_place(project_id, source, pii)
    # a file Sentinel wrote is read where it is, never copied: it is an echo, not a source (IMP-251)
    in_place = is_own_artifact_key(source_key(source))
    target = source if in_place else _registered_file(project_id, source, change)
    if target is not None:
        extracted = read_source(target)
        sanitized = sanitize_text(base, target.name, extracted.text, pii)
        text = sanitized.text.replace("\r\n", "\n").replace("\r", "\n")
        return {"target": target, "in_place": in_place, "copied": False, "text": text, "sanitized": sanitized,
                "extracted": extracted}
    target = place_outside_path(project_id, source, check_kind(kind, language), change)
    extracted = read_source(source, media_stem=target.stem)
    text, sanitized = ingest_source(base, source, target, pii, extracted)
    return {"target": target, "in_place": False, "copied": True, "text": text, "sanitized": sanitized,
            "extracted": extracted, "origin_hash": file_hash(source)}


def registration_scope(project_id: str, path: Path, change: str | None = None) -> str:
    """R29: the scope `path` registers in, as `stage_source` places it. A file registered where it is (in `1_sources/`
    of the project or a change, or a file Sentinel wrote): the scope of its path (`key_scope`); any other file: where
    its copy goes, the folder of `change` when given (a change-role kind, spec §5) or the project."""
    if in_sources(project_id, path) or is_own_artifact_key(source_key(path)):
        return key_scope(path.resolve().relative_to(workspace_path(project_id).resolve()).as_posix()
                         if _inside(path, workspace_path(project_id)) else source_key(path))
    return change or PROJECT_SCOPE


def planned_source_id(project_id: str, digest: str, scope: str | None = None) -> str:
    """The id `open_row` will give content with this hash in `scope` (R29): its row, or the next free F-NN."""
    manifest = load_source_manifest(project_id)
    row = row_for_hash(manifest, digest, scope)
    return str(row["id"]) if row is not None else format_source_id(int(manifest["next_source_number"]))


def stage_in_place(project_id: str, source: Path, pii: bool = False) -> dict[str, Any]:
    """A file in `1_sources/` is the registered source (spec §3.3): `register_in_place` redacts it where it is (the
    original to `.sentinel/cache/originals/<F-NN>/`) or, for a binary with secrets, replaces it with `<stem>.md` (the
    binary's path then joins the row as an alias). The row id is the one the row will get (`planned_source_id`)."""
    from .secrets_scan import in_place_digest, register_in_place

    base = workspace_path(project_id)
    source_id = planned_source_id(project_id, in_place_digest(base, source), registration_scope(project_id, source))
    sanitized = register_in_place(base, source, source_id, pii_report=pii)
    target = sanitized.path or source
    staged: dict[str, Any] = {"target": target, "in_place": True, "copied": False, "sanitized": sanitized,
                              "planned_id": source_id,
                              "text": sanitized.text.replace("\r\n", "\n").replace("\r", "\n"),
                              "extracted": sanitized.extracted}
    if sanitized.replaced is not None:
        staged["aliases"] = [source_key(sanitized.replaced)]
    if sanitized.original is not None:
        staged["redaction"] = redaction_notice(project_id, source_id, target, sanitized)
    return staged


def register_reading(project_id: str, draft: Path, target: Path, via: str) -> str:
    """Spec §3.4: a Sentinel reading (`crossed`, `harvested`) is registered on its file in `2_work/` (`target`, already
    written). The file the agent handed over (`draft`: outside the workspace or its claims scratch in the cache) is only
    the origin record that makes the same path with new content a candidate new version; it is never the row's path."""
    in_place = draft.resolve() == target.resolve()
    staged = {"target": str(target), "in_place": in_place, "copied": not in_place, "origin_hash": file_hash(draft)}
    source_id = open_staged_row(project_id, staged, draft, via)
    return mark_source_processed(project_id, target, via, source_id=source_id) or source_id


def check_planned_id(staged: dict[str, Any], source_id: str) -> None:
    """The original of an in-place redaction was filed under the id the row was expected to get (`planned_source_id`);
    a different id would leave it, and the notice, under another row's name: a bug, so it fails loudly."""
    planned = staged.get("planned_id")
    if planned is not None and str(planned) != str(source_id):
        raise RuntimeError(f"in-place registration planned {planned} but the row is {source_id}: "
                           f"the original was filed under {planned}")


def redaction_notice(project_id: str, source_id: str, target: Path, sanitized: Any) -> dict[str, Any]:
    """What the command result says about an in-place redaction (spec §3.3): the registered file, where the original
    went, and a sentence in the project language."""
    from .core.paths import workspace_relative

    original = workspace_relative(project_id, sanitized.original.parent.as_posix()) + "/"
    where = workspace_relative(project_id, target.as_posix())
    count = sanitized.redactions
    if sanitized.replaced is not None:
        old = sanitized.replaced.name
        message = _text(_language(project_id),
                        f"{source_id}: {old} tenía {count} secreto(s) y no se puede redactar en sitio; su extracción "
                        f"redactada lo reemplaza como {where} y el original quedó en {original} (ignorado por git, nunca "
                        "sale de la máquina).",
                        f"{source_id}: {old} had {count} secret(s) and cannot be redacted in place; its redacted extraction "
                        f"replaces it as {where} and the original was moved to {original} (git-ignored, it never leaves "
                        "the machine).")
    else:
        message = _text(_language(project_id),
                        f"{source_id}: se redactaron {count} secreto(s) en sitio en {where}; el original quedó en "
                        f"{original} (ignorado por git, nunca sale de la máquina).",
                        f"{source_id}: {count} secret(s) redacted in place in {where}; the original was moved to "
                        f"{original} (git-ignored, it never leaves the machine).")
    return {"source_id": source_id, "path": where, "original": original, "redactions": count, "message": message}


def place_outside_path(project_id: str, source: Path, kind: str, change: str | None = None) -> Path:
    """The free name the copy of an outside `source` takes in the folder of `kind` (spec §3.2.2)."""
    from .core.text import unique_path
    from .source_formats import target_suffix

    folder = layout.sources_dir(workspace_path(project_id), kind, change)
    return unique_path(folder / f"{source.stem}{target_suffix(source)}")


def open_staged_row(project_id: str, staged: dict[str, Any], source: Path, via: str, event_id: str | None = None) -> str:
    """Open the F-NN row of a staged source on its registered file (`stage_source`) and return its id.

    A copy of an outside file keeps what made the outside file that source: the hash it had (`origin_hash`, when the
    copy was redacted) and its path, so the same outside path passed again with new content is a candidate new
    version of that row, as before H29a (the copy itself takes a free name each time)."""
    target = Path(staged["target"])
    source_id = open_source_row(project_id, target, via, event_id)
    check_planned_id(staged, source_id)
    if staged.get("aliases"):  # a binary replaced by its redacted extraction: its old path still names the row
        manifest = load_source_manifest(project_id)
        row = find_row(manifest, source_id)
        for alias in staged["aliases"]:
            attach_alias(row, alias)
        save_source_manifest(project_id, manifest)
    if staged.get("in_place"):
        return source_id
    manifest = load_source_manifest(project_id)
    row = find_row(manifest, source_id)
    origin_key = source_key(source)
    records = manifest.setdefault("sources", {})
    previous_id = (records.get(origin_key) or {}).get("source_id")
    if row is not None:
        origin = staged.get("origin_hash")
        if origin and row.get("hash") != origin:
            row["origin_hash"] = origin
        previous = find_row(manifest, str(previous_id)) if previous_id else None
        if (staged.get("copied") and previous is not None and str(previous["id"]) != source_id
                and previous.get("validity", "current") == "current"
                and in_scope(previous, key_scope(source_key(target)))):  # R29: never a version of another scope's row
            mark_pending_version(manifest, row, str(previous["id"]))
    if staged.get("copied") or origin_key not in records:
        # a dated answer snapshot's working file (spec §3.5) is not an outside original to let go of
        status = "snapshot_origin" if staged.get("snapshot") else "outside_origin"
        records[origin_key] = {"path": origin_key, "status": status, "source_id": source_id,
                               "copied_to": source_key(target), "last_seen_at": utc_now()}
    save_source_manifest(project_id, manifest)
    return source_id


def _text(language: str, es: str, en: str) -> str:
    return es if language == "es" else localize_words(en, language)  # H29-10: an English workspace is told English role words


def load_source(
    project_id: str,
    source: Path,
    role: str,
    change_id: str | None = None,
    derived_from: str | None = None,
    reliability: str | None = None,
    kind: str | None = None,
) -> dict[str, Any]:
    """IMP-400: register `source` with the role it plays in a change.

    H29a (spec §3.2): a file in `1_sources/` (of the project or a change) is registered in place, whatever its kind; a
    file from outside is copied once into the folder of `kind`, or of the role's default kind (`pedido` -> request,
    `linea_de_base` -> technology, `plan_previo` -> product, `diseno_nuevo` -> design): the change's own folder for a
    kind with a change role (request, design), the project's for the rest (spec §5). Kind and role are orthogonal.
    The same content reuses its F-NN row and its file.
    """
    from .changes import get_change, list_changes
    from .errors import InputError
    from .injection import shield_source
    from .memory import _sentinel_output_paths, index_context_folders
    from .source_formats import read_source
    from .workspace import ensure_workspace, update_state

    language = _load_language(project_id, change_id)
    role = normalize_role(role)  # H29-10: `request`, `baseline`, `prior_plan`, `new_design` are accepted; the key stored is Spanish
    if role not in SOURCE_ROLES:
        raise InputError(_text(
            language,
            f"rol desconocido: {role}; roles válidos: {', '.join(SOURCE_ROLES)}",
            f"unknown role: {role}; valid roles: {', '.join(display_role(r, 'en') for r in SOURCE_ROLES)}"
            f" ({', '.join(SOURCE_ROLES)} also work)",
        ))
    if role == "pedido" and not change_id:
        raise InputError(
            _text(language, "el pedido de un proyecto entra con /ingest", "a project's request enters with /ingest"),
            next_step=_text(
                language,
                f"Usá /ingest {project_id} --source NOTA (proyecto) o /ingest {project_id} --source NOTA --change (cambio); "
                "--role pedido de /sources va con --change CHG-NNN.",
                f"Use /ingest {project_id} --source NOTE (project) or /ingest {project_id} --source NOTE --change (change); "
                "/sources --role pedido goes with --change CHG-NNN.",
            ),
        )
    if kind is not None:
        check_kind(kind, language)
    if change_id:
        get_change(project_id, change_id)
    if derived_from:
        _check_derived_origin(project_id, change_id, role, derived_from, language)
    if reliability:
        _check_reliability(role, reliability, language)
    if not source.is_file():
        raise InputError(_text(language, f"--load debe ser un archivo: {source}", f"--load must be a file: {source}"))

    ensure_workspace(project_id)
    base = workspace_path(project_id)
    key = source_key(source)
    resolved = source.resolve()
    own = {str(Path(item).resolve()) for item in _sentinel_output_paths(project_id)}
    if (
        _inside(source, layout.artifact_path(base, "raw_harvest_dir"))
        or str(resolved) in own
        or default_authority(source_kind(key), key) == "own_artifact"
        or source.name.endswith(SENTINEL_OUTPUT_SUFFIXES)
    ):
        raise _harvest_refusal(source.name, language)

    in_place = in_sources(project_id, source)
    if in_place:
        read_source(source)  # a file Sentinel cannot read is refused before any row exists (SourceFormatError)
    kind = kind or layout.DEFAULT_KIND_BY_ROLE[role]
    # Spec §5: a document that belongs only to the change (its request, its new design: the kinds with a change role,
    # §3.6) goes to the change's folder; the as-is baseline and prior plans are project context, shared by every change.
    home = change_id if change_id and layout.kinds()[kind].default_role else None
    # R29: the row of this content in the scope it registers in (a file in place: its folder's; a copy: `home`'s)
    manifest = load_source_manifest(project_id)
    existing = row_for_content(manifest, file_hash(source), registration_scope(project_id, source, home))
    # 0.58.0 (owner ruling 4): a frozen row is not reloaded (role, origin, reliability, authority, a change's list)
    refuse_frozen(project_id, source_key(source) if in_place else None, existing)
    if existing is not None and is_harvested(existing):  # the same content as a harvest draft
        raise _harvest_refusal(source.name, language)
    if derived_from and existing is not None and str(existing["id"]) == derived_from:
        raise InputError(_text(language, "una fuente no puede derivar de sí misma", "a source cannot derive from itself"))
    if derived_from and existing is not None and existing.get("derived_from") and str(existing["derived_from"]) != derived_from:
        raise InputError(_text(  # the shared row keeps its first origin: another view may be showing it
            language,
            f"{existing['id']} ya deriva de {existing['derived_from']}; no se cambia a {derived_from}",
            f"{existing['id']} already derives from {existing['derived_from']}; it is not changed to {derived_from}",
        ))
    if (existing is not None and role_is_declared(existing) and not role_is_from_folder(existing)
            and existing["role"] != role):
        raise InputError(
            _text(
                language,
                f"{existing['id']} ya está registrada como {existing['role']}; "
                f"para cambiarlo usá /sources {project_id} --id {existing['id']} --role {role}",
                f"{existing['id']} is already registered as {display_role(existing['role'], language)}; "
                f"to change it use /sources {project_id} --id {existing['id']} --role {role}",
            )
        )

    reused = existing is not None
    staged = stage_source(project_id, source, kind, home, language)
    target = Path(staged["target"])
    if staged["copied"]:
        shield_source(base, source.name, staged["text"])
    if reused:
        source_id = str(existing["id"])
        if staged.get("redaction"):  # an original was filed under the planned id: it must be this row's
            check_planned_id(staged, source_id)
        if in_place or staged["copied"]:  # the hand-dropped path (or a new copy of a row left with none) joins its row
            mark_source_processed(project_id, target, "role_loaded", source_id=source_id)
    else:
        source_id = open_staged_row(project_id, staged, source, "role_loaded")
        mark_source_processed(project_id, target, "role_loaded", source_id=source_id)

    # A declared role overwrites an inferred one; the role gives the row its authority
    # (built / spec / prototype) unless a person or the routing already set one.
    manifest = load_source_manifest(project_id)
    row = find_row(manifest, source_id)
    set_role(row, role, language)
    if derived_from:
        set_derived(row, derived_from)
    if reliability:  # H27 inc 7a: declared on load, or on a reload of the same file (the row is `reused`)
        set_reliability(row, reliability)
    # A kind folder is shared by the project path and the roles (a baseline sits in `1_sources/technology`): an
    # authority that only the kind gave yields to the role's own (spec §3.1, `by_role`; ruling R17).
    kind_default = not row.get("authority") or row.get("authority") == default_authority(str(row.get("kind") or ""), "")
    if row_authority(row) == "unclassified" or kind_default:
        by_role = role_authority(role)
        if by_role not in ("unclassified", row_authority(row)):
            set_authority(row, by_role)
    save_source_manifest(project_id, manifest)
    if change_id:
        changes = {k: dict(v) for k, v in list_changes(project_id).items()}
        listed = list(changes[change_id].get("sources") or [])
        if source_id not in listed:
            listed.append(source_id)
        changes[change_id]["sources"] = listed
        update_state(project_id, changes=changes)
    index_context_folders(project_id)
    write_source_log(project_id, load_source_manifest(project_id), source_log_path(project_id), _language(project_id))
    from .source_versions import check_versions_for

    # IMP-400: with --change, that change; a non-request source without --change, every change.
    version_gaps = check_versions_for(project_id, change_id) if (change_id or role != "pedido") else []
    result = {
        "source_id": source_id,
        "role": role,
        "kind": str(row.get("kind") or ""),
        "path": source_key(target),
        "change_id": change_id,
        "reused": reused,
        "in_place": in_place,
        "version_gaps": version_gaps,
        "validity": str(row.get("validity") or "current"),
        "replaced_by": row.get("superseded_by") or row.get("replacement"),
    }
    if derived_from:
        result["derived_from"] = derived_from
    if reliability:
        result["reliability"] = reliability
    if staged.get("redaction"):  # spec §3.3: the result says the file was redacted in place and where the original went
        result["redaction"] = staged["redaction"]
    notice = in_place_kind_notice(project_id, source, kind, source_id)
    if notice:
        result["kind_notice"] = notice
    return result


# --- R-b (spec §6): a project row that follows a document of the client library --------------------------------------


def linked_rows(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """The current rows of a project manifest that follow a library row (`link`)."""
    from .evidence_scope import linked_rows as current_linked

    return current_linked(manifest)


def link_source(project_id: str, library_id: str, change_id: str | None = None, role: str | None = None) -> dict[str, Any]:
    """`/sources PROJECT --link L-NN [--change CHG] [--role ROLE]`: give the project its own F-NN row for a document of
    its client's library. The row has the library row's kind, `paths = [library key]`, its hash and `link =
    {client_id, library_id, path, sha256}`; its event is `via: "link"`. The project cites, crosses and indexes it like
    its own source. Linking the same L-NN again returns the same row. Refused (exit 3, nothing written) when the L-NN
    is unknown, not current (the message names the current one), or its file is not the one registered."""
    from . import library
    from .changes import get_change, list_changes
    from .core.paths import project_client
    from .errors import InputError
    from .memory import index_context_folders
    from .source_registry import LIBRARY_ID_RE
    from .workspace import ensure_workspace, update_state

    language = _load_language(project_id, change_id)
    if role is not None:
        role = normalize_role(role)
        if role not in SOURCE_ROLES:
            raise InputError(_text(language, f"rol desconocido: {role}; roles válidos: {', '.join(SOURCE_ROLES)}",
                                   f"unknown role: {role}; valid roles: {', '.join(display_role(r, 'en') for r in SOURCE_ROLES)}"))
        if role == "pedido" and not change_id:
            raise InputError(_text(language, "el pedido de un proyecto entra con /ingest", "a project's request enters with /ingest"))
    if change_id:
        get_change(project_id, change_id)
    ensure_workspace(project_id)
    base = workspace_path(project_id)
    if layout.is_legacy_workspace(base):
        old = layout.workspace_layout_version(base) >= 2  # R-b: layout 2 needs the one-step /migrate --apply
        raise InputError(_text(language, f"{project_id} usa el layout {'2' if old else '0.5x'}",
                               f"{project_id} uses the {'layout 2' if old else '0.5x layout'}"),
                         next_step=f"/migrate {project_id}" + (" --apply" if old else ""))
    client = library.check_client(project_client(project_id))
    if not LIBRARY_ID_RE.match(str(library_id)):
        raise InputError(_text(language, f"{library_id!r} no es un id de biblioteca (L-NN)", f"{library_id!r} is not a library id (L-NN)"),
                         next_step=f"/library {client} --add PATH --kind KIND")
    lm = library.load_library(client)
    lrow = find_row(lm, library_id)
    if lrow is None:
        raise InputError(_text(language, f"la biblioteca de {client} no tiene {library_id}", f"the library of {client} has no {library_id}"),
                         next_step=f"/library {client} --add PATH --kind KIND")
    library._current_or_refuse(lm, lrow)  # a superseded L-NN is refused, naming the current one
    source = library._file_of(lrow)
    if source is None or not library._inside(source, layout.library_sources_dir(client)):
        raise InputError(_text(language, f"el archivo de {library_id} no está en la biblioteca", f"the file of {library_id} is not in the library"))
    if file_hash(source) != lrow.get("hash"):
        raise InputError(_text(language, f"el archivo de {library_id} cambió desde que se registró (edición a mano): no se vincula",
                               f"the file of {library_id} changed since it was registered (a hand edit): it is not linked"),
                         next_step=f"/library {client} --version {library_id} {source_key(source)}")
    manifest = load_source_manifest(project_id)
    row = next((r for r in linked_rows(manifest) if (r["link"] or {}).get("library_id") == library_id
                and (r["link"] or {}).get("client_id") == client), None)
    reused = row is not None
    if row is not None and (role or change_id):
        # 0.58.0: a closed change's linked row keeps its role, and an open change listing it would unfreeze it
        refuse_frozen(project_id, None, row)
    if row is None:
        twin = row_for_hash(manifest, str(lrow["hash"]), scope=PROJECT_SCOPE)  # R29: never a change-scope twin
        refuse_frozen(project_id, None, twin)  # 0.58.0: open_row would reopen a frozen twin
        if twin is not None and twin.get("validity", "current") != "current":  # open_row would reopen a dead row
            raise InputError(_text(language, f"el proyecto ya tiene este contenido como {twin['id']} ({twin.get('validity')}): no se vincula",
                                   f"the project already has this content as {twin['id']} ({twin.get('validity')}): it is not linked"),
                             next_step=f"/sources {project_id} --id {twin['id']} --current")
        row = library.open_link_row(manifest, client, lrow, "link")
    if role:
        set_role(row, role, language)
        if row_authority(row) == "unclassified" or not row.get("authority") or row.get("authority") == default_authority(str(row.get("kind") or ""), ""):
            by_role = role_authority(role)
            if by_role not in ("unclassified", row_authority(row)):
                set_authority(row, by_role)
    save_source_manifest(project_id, manifest)
    if change_id:
        changes = {k: dict(v) for k, v in list_changes(project_id).items()}
        listed = list(changes[change_id].get("sources") or [])
        if str(row["id"]) not in listed:
            listed.append(str(row["id"]))
        changes[change_id]["sources"] = listed
        update_state(project_id, changes=changes)
    index_context_folders(project_id)
    result = {"project_id": project_id, "source_id": str(row["id"]), "library_id": library_id, "client_id": client,
              "kind": str(row.get("kind") or ""), "path": row["link"]["path"], "sha256": row["link"]["sha256"],
              "role": row.get("role"), "change_id": change_id, "reused": reused, "row": row,
              "next_step": f"/sync {project_id}"}
    if change_id:
        from .source_versions import check_versions_for

        result["version_gaps"] = check_versions_for(project_id, change_id)
    result["message"] = _text(language, f"{row['id']} vinculada a {library_id} de {client}: `{row['link']['path']}`",
                              f"{row['id']} linked to {library_id} of {client}: `{row['link']['path']}`")
    return result


def in_place_kind_notice(project_id: str, source: Path, kind: str | None, source_id: str) -> str | None:
    """`--kind` on a file already in `1_sources/`: the folder is its kind (spec §3.2.1), so a different `--kind` changes
    nothing; say so and name the command that does (review 10a, minor 4). None when it agrees or no `--kind` was given."""
    if not kind or not in_sources(project_id, source):
        return None
    folder = layout.kind_for_path(source.resolve().relative_to(workspace_path(project_id).resolve()).as_posix())
    if folder == kind:
        return None
    return _text(_language(project_id),
                 f"--kind {kind} no se aplicó: {source.name} ya está en 1_sources/ con el kind de su carpeta ({folder}). "
                 f"Para cambiarlo: /sources {project_id} --id {source_id} --kind {kind}",
                 f"--kind {kind} was not applied: {source.name} already sits in 1_sources/ with its folder's kind ({folder}). "
                 f"To change it: /sources {project_id} --id {source_id} --kind {kind}")


def request_kind_notice(project_id: str, source: Path, source_id: str) -> str | None:
    """H29a (extra): `/ingest` of a file that sits in another kind's folder keeps that folder's kind and authority
    (spec §3.2.1); the BA never asked for it, so say it and name the command that makes it a request. Shares the
    folder reading and the fix command with `in_place_kind_notice`; None when the file is in `request/` or outside."""
    if not in_sources(project_id, source):
        return None
    folder = layout.kind_for_path(source.resolve().relative_to(workspace_path(project_id).resolve()).as_posix())
    if folder == "request":
        return None
    return _text(_language(project_id),
                 f"{source.name} se cargó como pedido pero está en 1_sources/ con el kind de su carpeta ({folder}) y lo conserva, "
                 f"con su autoridad. Para que sea un pedido: /sources {project_id} --id {source_id} --kind request",
                 f"{source.name} was loaded as the request but sits in 1_sources/ with its folder's kind ({folder}) and keeps it, "
                 f"with its authority. To make it a request: /sources {project_id} --id {source_id} --kind request")


def _check_reliability(role: str, reliability: str, language: str) -> None:
    """`--reliability documental|codigo|mixta` goes with `--role linea_de_base`; nothing is written."""
    from .errors import InputError

    if reliability not in RELIABILITY_VALUES:
        raise InputError(_text(language, "--reliability es documental, codigo o mixta",
                               "--reliability is documental, codigo or mixta"))
    if role != "linea_de_base":
        raise InputError(_text(language, "--reliability va con --role linea_de_base",
                               "--reliability goes with --role linea_de_base"))


def _check_derived_origin(project_id: str, change_id: str | None, role: str, origin_id: str, language: str) -> None:
    """`--derived-from` names a current `diseno_nuevo` source of the same view (change or project); nothing is written."""
    from .changes import resolve_scope
    from .errors import InputError

    if role != "diseno_nuevo":
        raise InputError(_text(language, "--derived-from va con --role diseno_nuevo", "--derived-from goes with --role diseno_nuevo"))
    scope = resolve_scope(project_id, change_id)
    row = find_row(load_source_manifest(project_id), origin_id)
    if (
        row is None
        or origin_id not in {str(i) for i in scope.entry.get("sources") or []}
        or row.get("validity", "current") != "current"
        or row_role(row) != "diseno_nuevo"
    ):
        view = change_id or project_id
        raise InputError(_text(
            language,
            f"{origin_id} no es un prototipo vigente de {view}: --derived-from nombra la fuente original",
            f"{origin_id} is not a current prototype of {view}: --derived-from names the original source",
        ))


def _harvest_refusal(name: str, language: str) -> Exception:
    from .errors import InputError

    return InputError(
        harvest_role_message(name, language),
        next_step=_text(
            language,
            "Cargá el documento original del cliente que Sentinel leyó.",
            "Load the client's original document that Sentinel read.",
        ),
    )


def load_message(project_id: str, result: dict[str, Any]) -> str:
    language = _load_language(project_id, result.get("change_id"))
    change_id = result.get("change_id")
    where = (f", en {change_id}" if language == "es" else f", in {change_id}") if change_id else ""
    message = _text(
        language,
        f"{result['source_id']} registrada como {result['role']}{where}: `{result['path']}`",
        f"{result['source_id']} registered as {result['role']}{where}: `{result['path']}`",
    )
    validity = result.get("validity") or "current"
    if validity != "current":  # reloading a dead document is not a plain success
        newer = result.get("replaced_by")
        message += _text(
            language,
            f". Atención: {result['source_id']} no está vigente ({validity})"
            + (f"; la reemplaza {newer}." if newer else "; no tiene reemplazo registrado."),
            f". Note: {result['source_id']} is not current ({validity})"
            + (f"; it is replaced by {newer}." if newer else "; no replacement is registered."),
        )
    return message


def mark_source_processed(
    project_id: str,
    path: Path,
    status: str,
    event_id: str | None = None,
    source_id: str | None = None,
    impacted: list[str] | None = None,
) -> str | None:
    """Record a processed path. A registering status closes its F-NN row; a copy joins it."""
    manifest = load_source_manifest(project_id)
    key = source_key(path)
    digest = file_hash(path)
    row = find_row(manifest, source_id) if source_id else None
    if status in REGISTERING_STATUSES:  # 0.58.0: a frozen row is neither reopened nor aliased, a closed change gets no row
        reused = row if row is not None and row.get("hash") == digest else row_for_hash(manifest, digest, key_scope(key))
        refuse_frozen(project_id, key, reused)
    elif status in COPY_STATUSES and row is not None:
        refuse_frozen(project_id, None, row)
    if status in REGISTERING_STATUSES:
        if row is None or row.get("hash") != digest:
            row = open_row(manifest, key, digest, status, event_id, scope=key_scope(key))  # R29
            seed_impact(row)
        attach_alias(row, key)
        close_row(row, event_id, impacted)
    elif status in COPY_STATUSES and row is not None:
        attach_copy(row, key)
    else:
        row = None
    manifest.setdefault("sources", {})[key] = source_record(path, status, event_id, row["id"] if row else None)
    save_source_manifest(project_id, manifest)
    return str(row["id"]) if row else None


RERUN_VIAS = ("gap_resolved", "crossed", "harvested")


def settle_rerun(project_id: str, source_id: str, via: str,
                 previous_ids: Collection[str] | None = None) -> str | None:
    """H27: a new file over a previous run of the same Sentinel command is a re-run, not a candidate version.

    `via` is the command that opened both rows (`gap_resolved`, `crossed` or `harvested`). The
    candidate note is cleared only when the row it would replace belongs to `previous_ids` (the
    earlier runs of that same command in that scope); `None` applies no filter. Returns the
    replaced row id, or None when the candidate note must stay.
    """
    if via not in RERUN_VIAS:
        raise ValueError(f"via must be one of {', '.join(RERUN_VIAS)}: {via}")
    manifest = load_source_manifest(project_id)
    row = find_row(manifest, source_id)
    previous_id = row.get("pending_version_of") if row else None
    if not row or not previous_id:
        return None
    from .change_close import closed_change_of_row

    if closed_change_of_row(project_id, row):  # 0.58.0: a closed change's row is never rewritten by a re-run
        return None
    if previous_ids is not None and str(previous_id) not in {str(i) for i in previous_ids}:
        return None
    previous = find_row(manifest, str(previous_id))
    events = row.get("events") or []
    before = (previous or {}).get("events") or []
    if previous is None or not events or events[0].get("via") != via:
        return None
    if not before:
        return None
    if via == "gap_resolved":
        if any(e.get("via") != via for e in before):
            return None
    elif before[0].get("via") != via:
        return None
    row["pending_version_of"] = None
    row["rerun_of"] = str(previous_id)
    save_source_manifest(project_id, manifest)
    return str(previous_id)


def settle_answer_rerun(project_id: str, source_id: str) -> str | None:
    """H27: a new answers file over a previous /resolve-gaps run is a re-run (see `settle_rerun`)."""
    return settle_rerun(project_id, source_id, "gap_resolved")


def discover_source_novelty(project_id: str, paths: list[Path] | None = None) -> dict[str, list[dict[str, Any]]]:
    """Pending sources, plus unseen paths whose content is already a registered row.

    Novelty is decided by content hash or by a missing row, never by date (IMP-250a).
    H27: `paths` limits the scan to those files (the role folders of a change); None scans as always.
    """
    from .change_close import _closed_ids
    from .core.state import read_state

    manifest = load_source_manifest(project_id)
    known = manifest.get("sources", {})
    state = read_state(project_id, {})
    closed = set(_closed_ids(state))  # 0.58.0: a closed change's folder is sealed history, never news
    frozen = frozen_ids(project_id, manifest) if closed else set()
    pending: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    sealed: list[dict[str, str]] = []
    first_new: dict[tuple[str, str], str] = {}  # (scope, hash) -> key of the first unseen path with it in this scan
    for path in (scan_candidate_sources(project_id) if paths is None else paths):
        key = source_key(path)
        if closed and (key_scope(key) in closed or str((known.get(key) or {}).get("source_id")) in frozen):
            if key_scope(key) in closed and (known.get(key) is None or not hash_matches(known[key].get("hash"), path.read_bytes())):
                sealed.append({"key": key, "change_id": key_scope(key)})  # new or edited there: said, never registered
            continue
        data = path.read_bytes()
        current_hash = content_sha256(data)
        previous = known.get(key)
        if previous is None:
            scope = key_scope(key)  # R29: the same text in another scope is new there, never that scope's duplicate
            row = row_for_hash(manifest, current_hash, scope)
            if row is not None or (scope, current_hash) in first_new:
                duplicates.append({
                    "path": path,
                    "key": key,
                    "hash": current_hash,
                    "source_id": row["id"] if row is not None else None,
                    "same_as": None if row is not None else first_new[(scope, current_hash)],
                })
                continue
            first_new[(scope, current_hash)] = key
            reason = "new"
        elif not hash_matches(previous.get("hash"), data):
            reason = "modified"
        else:
            continue
        pending.append({"path": path, "key": key, "hash": current_hash, "reason": reason})
    return {"pending": pending, "duplicates": duplicates, "sealed": sealed}


def _record_file(key: str) -> Path:
    return Path(key) if Path(key).is_absolute() else Path.cwd() / key


def hand_edited_sources(project_id: str) -> list[dict[str, Any]]:
    """SC-15 (spec §3.3): registered files in `1_sources/` whose content no longer matches what was registered (a hand
    edit). Each is a candidate new version of its own row, never a new source; nothing is written here."""
    from .core.paths import workspace_relative

    manifest = load_source_manifest(project_id)
    found: list[dict[str, Any]] = []
    for key, record in (manifest.get("sources") or {}).items():
        if not isinstance(record, dict) or not record.get("source_id"):
            continue
        path = _record_file(key)
        if not path.is_file() or not in_sources(project_id, path):
            continue
        data = path.read_bytes()
        if hash_matches(record.get("hash"), data):
            continue
        found.append({"source_id": str(record["source_id"]), "key": key, "hash": content_sha256(data),
                      "path": key if not Path(key).is_absolute() else workspace_relative(project_id, path.as_posix())})
    found.extend(_hand_edited_links(project_id, manifest))
    return found


def _hand_edited_links(project_id: str, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """R-b (spec §6): a library file a current linked row stands on whose bytes are no longer the pinned `link.sha256`.
    A candidate new version of that row, never evidence: the pinned hash stays what the row says it is."""
    from .evidence_scope import LINK_STALE, link_state, linked_file

    base = workspace_path(project_id)
    found: list[dict[str, Any]] = []
    for row in linked_rows(manifest):
        if link_state(base, row) != LINK_STALE:
            continue
        path = linked_file(base, row)
        if path is not None:
            found.append({"source_id": str(row["id"]), "key": str(row["link"]["path"]), "hash": file_hash(path),
                          "path": str(row["link"]["path"]), "linked": True, "library_id": str(row["link"].get("library_id"))})
    return found


def missing_linked_sources(project_id: str) -> list[dict[str, Any]]:
    """R-b: a current linked row whose library file is gone. Its evidence is dropped (the link is never read); the BA
    restores the file or removes the library entry's link. Nothing is written here."""
    from .evidence_scope import LINK_MISSING, link_state

    base = workspace_path(project_id)
    manifest = load_source_manifest(project_id)
    return [{"source_id": str(row["id"]), "path": str(row["link"]["path"]), "linked": True, "missing": True,
             "library_id": str(row["link"].get("library_id"))}
            for row in linked_rows(manifest) if link_state(base, row) == LINK_MISSING]


def missing_link_message(project_id: str, item: dict[str, Any]) -> str:
    source_id, path, library_id = item["source_id"], item["path"], item.get("library_id") or "L-NN"
    return _text(_language(project_id),
                 f"{source_id} (vinculada a {library_id}) no tiene su archivo en la biblioteca: {path} no está. Su "
                 f"evidencia quedó fuera de lectura; restaurá el archivo en la biblioteca",
                 f"{source_id} (linked to {library_id}) has no library file: {path} is missing. Its evidence is dropped "
                 f"from every read; restore the file in the library")


def candidate_version_message(project_id: str, item: dict[str, Any]) -> str:
    source_id, path = item["source_id"], item["path"]
    if item.get("linked"):  # the library owns the file: the project cannot register a new version of it
        library_id = item.get("library_id") or "L-NN"
        return _text(_language(project_id),
                     f"{source_id} (vinculada a {library_id}) tiene una posible versión nueva: el archivo de la biblioteca {path} "
                     f"cambió después de fijarse por hash. Nada lo lee como evidencia hasta confirmarlo; restaurá el archivo o "
                     f"registralo en la biblioteca con /library CLIENTE --version {library_id} {path}",
                     f"{source_id} (linked to {library_id}) has a candidate new version: the library file {path} changed after "
                     f"it was pinned by hash. Nothing reads it as evidence until confirmed; restore the file or register it in "
                     f"the library with /library CLIENT --version {library_id} {path}")
    return _text(_language(project_id),
                 f"{source_id} tiene una posible versión nueva: {path} cambió después de registrarse. No se "
                 f"registró nada; para registrarla como versión nueva de {source_id}: /sync {project_id} --source {path}",
                 f"{source_id} has a candidate new version: {path} changed after it was registered. Nothing was "
                 f"registered; to register it as a new version of {source_id}: /sync {project_id} --source {path}")


def candidate_version_notices(project_id: str) -> list[str]:
    """The /status and /health line per hand-edited source (`hand_edited_sources`)."""
    return [candidate_version_message(project_id, item) for item in hand_edited_sources(project_id)] + [
        missing_link_message(project_id, item) for item in missing_linked_sources(project_id)]


def record_candidate_versions(project_id: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """`/sync` without `--source` meets hand-edited sources: each stays a candidate new version of its row (the
    `mark_pending_version` flow on the file's record), with no new row and no cross; `/sync --source` registers it."""
    if not items:
        return []
    manifest = load_source_manifest(project_id)
    records = manifest.setdefault("sources", {})
    frozen = frozen_ids(project_id, manifest)
    done: list[dict[str, Any]] = []
    for item in items:
        record = records.get(item["key"])
        if not isinstance(record, dict) or str(item["source_id"]) in frozen:  # 0.58.0: a closed change's row stays as sealed
            continue
        mark_pending_version(manifest, record, str(item["source_id"]))
        record["candidate_hash"] = item["hash"]
        done.append({"source_id": item["source_id"], "path": item["path"],
                     "message": candidate_version_message(project_id, item)})
    save_source_manifest(project_id, manifest)
    return done


def discover_pending_sources(project_id: str) -> list[dict[str, Any]]:
    return discover_source_novelty(project_id)["pending"]


def already_loaded_source(project_id: str, path: Path) -> dict[str, str] | None:
    """IMP-435 (A-10): the F-NN row and the /sync event a file with this very content was already synced as, or None.

    The same reconnection `/sync` without `--source` makes (`duplicate_content`), for `/sync --source FILE`."""
    row = row_for_content(load_source_manifest(project_id), file_hash(path), registration_scope(project_id, path))  # R29
    if row is None:
        return None
    for event in reversed(row.get("events") or []):
        if event.get("via") == "synced" and event.get("event_id"):
            return {"source_id": str(row["id"]), "event_id": str(event["event_id"])}
    return None


def record_duplicate_source(project_id: str, path: Path, source_id: str, frozen: set[str] | None = None) -> None:
    """A second path for content already registered joins that row instead of opening one."""
    manifest = load_source_manifest(project_id)
    row = find_row(manifest, source_id)
    if row is None or source_id in (frozen_ids(project_id, manifest) if frozen is None else frozen):  # 0.58.0: no alias
        return
    attach_alias(row, source_key(path))
    manifest.setdefault("sources", {})[source_key(path)] = source_record(path, "duplicate_content", None, source_id)
    save_source_manifest(project_id, manifest)


def list_sources(project_id: str) -> dict[str, Any]:
    manifest = load_source_manifest(project_id)
    if manifest.get("registry"):
        save_source_manifest(project_id, manifest)  # persists a migration and refreshes the log
    return {
        "project_id": project_id,
        "registry": manifest.get("registry", []),
        "summary": registry_summary(manifest),
        **source_groups(manifest, _language(project_id)),  # spec §3.4: Sentinel readings apart from client evidence
        "source_log": source_log_path(project_id).as_posix() if manifest.get("registry") else None,
    }


def update_source(
    project_id: str,
    source_id: str,
    *,
    authority: str | None = None,
    role: str | None = None,
    cell: str | None = None,
    mark: str | None = None,
    **changes: Any,
) -> dict[str, Any]:
    manifest = load_source_manifest(project_id)
    refuse_frozen(project_id, None, find_row(manifest, source_id))  # 0.58.0 (owner ruling 4): every --id flag
    for other in (changes.get("superseded_by"), changes.get("replacement")):  # the newer row is written too
        if other:
            refuse_frozen(project_id, None, find_row(manifest, str(other)))
    if (cell is None) != (mark is None):
        raise SourceRegistryError("--cell and --mark go together: --cell DOCUMENT/SECTION --mark updated|reviewed|pending.")
    if cell is not None:
        find_row_or_raise(manifest, source_id)
    was_candidate = bool((find_row(manifest, source_id) or {}).get("pending_version_of"))
    row = update_row(manifest, source_id, **{**changes, "reason": None if cell else changes.get("reason")},
                     frozen=frozen_ids(project_id, manifest) if changes.get("retire") else None)
    if authority:
        set_authority(row, authority)
    if role:
        set_role(row, role, _language(project_id))  # IMP-400: fix the role of a row
    if changes.get("retire"):
        cascade_impact(row)  # IMP-250b: a retired source reaches every document
    if cell is not None:
        mark_cell(row, cell, str(mark), changes.get("reason"))
    save_source_manifest(project_id, manifest)
    extra: dict[str, Any] = {}
    synced = _touched_set_after_confirm(project_id, source_id, changes, was_candidate)
    if synced:
        extra["sync"] = synced
    if changes.get("superseded_by"):
        from .superseded_rules import settle_superseded

        # IMP-450 (H28-18): the gaps the new version no longer answers ask "replace or complement?" (or retire, when explicit)
        settled = settle_superseded(project_id, source_id, str(changes["superseded_by"]), _language(project_id))
        if settled["questions_opened"]:
            extra["coverage_questions"] = settled["questions_opened"]
        if settled["rules_retired"]:
            extra["rules_retired"] = settled["rules_retired"]
        if settled.get("twins_retired"):  # final fix wave: an identical twin dropped earlier shares the fate of the rule retired
            extra["twins_retired"] = settled["twins_retired"]
    if role:
        from .source_versions import check_versions_for

        # IMP-400: a fixed role can make a request cite another version; ask now, not at the next load.
        extra["version_gaps"] = check_versions_for(project_id, None)
    if changes.get("retire") or changes.get("superseded_by") or changes.get("current") or changes.get("expire"):
        # IMP-341 / 0.53.0 (D2): a retired or superseded source stops feeding the default
        # /retrieve: its memory rows are marked (kept, queryable with --include-history or
        # --as-of), its files stay on disk; `--current` marks them active again, and so
        # does `--expire` (it clears the validity and `superseded_by` too).
        from .memory import forget_retired_sources

        extra["memory_removed"] = forget_retired_sources(project_id)
    return {
        "project_id": project_id,
        "row": row,
        **extra,
        "summary": registry_summary(manifest),
        "source_log": source_log_path(project_id).as_posix(),
    }


def _touched_set_after_confirm(project_id: str, source_id: str, changes: dict[str, Any], was_candidate: bool) -> list[dict[str, Any]]:
    """H27 inc 6a: confirming a version runs the touched set of every change that holds the old or the new row."""
    newer = changes.get("superseded_by")
    if newer:
        previous_id, new_id = source_id, str(newer)
    elif changes.get("current") and was_candidate:
        previous_id, new_id = None, source_id
    else:
        return []
    from .change_sync import apply_touched_set
    from .changes import list_changes

    done: list[dict[str, Any]] = []
    for change_id, change in list_changes(project_id).items():
        held = {str(i) for i in change.get("sources") or []}
        if not ({new_id} | ({previous_id} if previous_id else set())) & held:
            continue
        result = apply_touched_set(project_id, change_id, previous_id=previous_id, new_id=new_id)
        done.append(result)
    return done


def source_registry_summary(project_id: str) -> dict[str, Any]:
    return registry_summary(load_source_manifest(project_id))


def closing_report_path(project_id: str) -> Path:
    return layout.artifact_path(workspace_path(project_id), "closing_report")


def write_closing_report(project_id: str) -> dict[str, Any]:
    """IMP-250b: closing report by recipient. Writes the report; never deletes a file."""
    manifest = load_source_manifest(project_id)

    def exists(key: str) -> bool:
        return (Path.cwd() / key).exists() or Path(key).exists()

    report = closing_report(manifest, exists)
    path = closing_report_path(project_id)
    write_text(path, render_closing_report(project_id, report, _language(project_id)))
    return {"project_id": project_id, "closing_report": path.as_posix(), **report}


def source_precedence(project_id: str, scope: str, source_ids: list[str]) -> dict[str, Any]:
    """IMP-250b: which of these rows governs in `scope`. Read-only."""
    manifest = load_source_manifest(project_id)
    if len(source_ids) < 2:
        raise SourceRegistryError("--between needs at least two source ids, for example F-01,F-03.")
    candidates = [
        {"id": row["id"], "authority": row_authority(row), "kind": str(row.get("kind") or "")}
        for row in (find_row_or_raise(manifest, source_id) for source_id in source_ids)
    ]
    result = resolve_precedence(scope, candidates, load_config(project_id))
    return {"project_id": project_id, "candidates": candidates, **result}


def source_row(project_id: str, source_id: str) -> dict[str, Any] | None:
    return find_row(load_source_manifest(project_id), source_id)


def _repoint_moved_file(project_id: str, old: Path, new: Path) -> None:
    """After `reclassify` moved a file: every graph node and every state reference (`artifacts.raw_input`, a change's
    `source` / `responses`) that named the old file names the new one, in the same form (absolute, repo-relative or
    workspace-relative). Otherwise /health finds nodes pointing at a missing file and the raw input reads empty."""
    from .core.graph import load_graph, save_graph
    from .core.paths import is_absolute_path, workspace_relative
    from .core.state import read_state, write_state

    old_rel = workspace_relative(project_id, old.as_posix())
    new_rel = workspace_relative(project_id, new.as_posix())

    def repoint(value: Any) -> Any:
        if not isinstance(value, str) or old.name not in value or workspace_relative(project_id, value) != old_rel:
            return value
        if is_absolute_path(value):
            return new.as_posix()
        return source_key(new) if value.replace("\\", "/").startswith("workspaces/") else new_rel

    def walk(value: Any) -> Any:
        if isinstance(value, dict):
            return {key: walk(item) for key, item in value.items()}
        if isinstance(value, list):
            return [walk(item) for item in value]
        return repoint(value)

    graph = load_graph(project_id)
    changed = False
    for node in graph.get("nodes", []):
        path = repoint(node.get("path"))
        if path != node.get("path"):
            node["path"], changed = path, True
    if changed:
        save_graph(project_id, graph)
    state = read_state(project_id, {})
    repointed = walk(state)
    if repointed != state:
        write_state(project_id, repointed)


def reclassify(project_id: str, source_id: str, kind: str) -> dict[str, Any]:
    """`/sources --id F-NN --kind KIND` (spec §3.2.3): move the row's file into the folder of `kind` (of the same
    change, when it sits in one), keep the old path as an alias and set the row's kind. The authority follows the new
    kind only when it was the old kind's default (a person's `--authority` stays)."""
    from .core.io import copy_file, remove
    from .core.text import unique_path
    from .errors import InputError

    language = _language(project_id)
    check_kind(kind, language)
    manifest = load_source_manifest(project_id)
    row = find_row_or_raise(manifest, source_id)
    refuse_frozen(project_id, None, row)  # 0.58.0 (owner ruling 4): a closed change's file is not moved
    base = workspace_path(project_id)
    current = next((Path(p) if Path(p).is_absolute() else Path.cwd() / p for p in reversed(row.get("paths") or [])
                    if (Path(p) if Path(p).is_absolute() else Path.cwd() / p).is_file()
                    and in_sources(project_id, Path(p) if Path(p).is_absolute() else Path.cwd() / p)), None)
    if current is None:
        raise InputError(_text(language, f"{source_id} no tiene un archivo en 1_sources/ para mover",
                               f"{source_id} has no file in 1_sources/ to move"))
    old_kind = str(row.get("kind") or "")
    relative = current.resolve().relative_to(base.resolve()).as_posix()
    moved = current
    if layout.kind_for_path(relative) != kind:
        target = unique_path(layout.sources_dir(base, kind, layout.change_for_path(relative)) / current.name)
        copy_file(current, target)  # through core.io: copied, then the old file removed (never lost halfway)
        remove(current)
        moved = target
        # the new file is the row's path; the old one stays as an alias (a citation of it still resolves to the row)
        row["paths"] = [source_key(moved), *[p for p in row.get("paths") or [] if p != source_key(moved)]]
        records = manifest.setdefault("sources", {})
        if source_key(current) in records:
            records[source_key(moved)] = {**records[source_key(current)], "path": source_key(moved)}
        _repoint_moved_file(project_id, current, moved)
    if not row.get("authority") or row.get("authority") == default_authority(old_kind, ""):
        new_authority = default_authority(kind, "")
        if new_authority != row.get("authority"):
            set_authority(row, new_authority)
    row["kind"] = kind
    save_source_manifest(project_id, manifest)
    return {"project_id": project_id, "row": row, "from_kind": old_kind, "path": source_key(moved),
            "summary": registry_summary(manifest), "source_log": source_log_path(project_id).as_posix()}


def source_roots(project_id: str) -> list[Path]:
    """`1_sources/` of the project and of each of its changes (`4_changes/CHG-NNN/1_sources/`): the only folders the
    scan reads (spec §3.3; the repo `input/` folder is gone)."""
    base = workspace_path(project_id)
    roots = [layout.sources_dir(base)]
    changes_home = layout.change_root(base, "CHG-001").parent
    if changes_home.is_dir():
        roots += [layout.sources_dir(base, change=folder.name.upper()) for folder in sorted(changes_home.iterdir())
                  if folder.is_dir() and layout.change_for_path(f"{changes_home.name}/{folder.name}/x")]
    return roots


def scan_candidate_sources(project_id: str) -> list[Path]:
    candidates: list[Path] = []
    for root in source_roots(project_id):
        candidates.extend(iter_source_files(root))
    candidates.extend(_linked_scan_files(project_id))
    unique: dict[str, Path] = {}
    for path in candidates:
        unique[source_key(path)] = path
    return sorted(unique.values(), key=lambda item: source_key(item))


def _linked_scan_files(project_id: str) -> list[Path]:
    """R-b (spec §6): the library files of the project's current linked rows (pinned or edited: an edited one is met as a
    candidate version). A library file the project did not link is never here."""
    from .evidence_scope import LINK_PINNED, LINK_STALE, link_state, linked_file

    base = workspace_path(project_id)
    found: list[Path] = []
    for row in linked_rows(load_source_manifest(project_id)):
        path = linked_file(base, row)
        if path is not None and link_state(base, row) in (LINK_PINNED, LINK_STALE) and path.suffix.lower() in TRACKED_SUFFIXES:
            found.append(path)
    return found


def _ignored_in_sources(path: Path, root: Path) -> bool:
    """REL-061: what Sentinel or the OS put in `1_sources/` and is never client input: hidden files and folders, Office
    lock files (`~$...`), the `<stem>_media/` folders a binary's extraction fills, Sentinel's own outputs."""
    parts = path.relative_to(root).parts if path.is_relative_to(root) else path.parts[-1:]
    return (any(part.startswith(".") or part.startswith("~$") for part in parts)
            or any(_is_media_dir(root.joinpath(*parts[:index]), part) for index, part in enumerate(parts[:-1]))
            or path.name.endswith(SENTINEL_OUTPUT_SUFFIXES))


def _is_media_dir(parent: Path, name: str) -> bool:
    """`<stem>_media/` is an extraction folder only beside the Office file it came from (`<stem>.docx|.xlsx|.pptx`);
    a client folder that merely ends in `_media` (`social_media/`) is input."""
    from .source_formats import OFFICE_SUFFIXES, media_dir_name

    if not name.endswith("_media"):
        return False
    stem = name[: -len("_media")]
    return media_dir_name(stem) == name and any((parent / f"{stem}{suffix}").exists() for suffix in OFFICE_SUFFIXES)


def iter_source_files(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    return [path for path in folder.rglob("*")
            if path.is_file() and path.suffix.lower() in TRACKED_SUFFIXES and not _ignored_in_sources(path, folder)]


UNSUPPORTED_REASON = {
    "es": "{name}: formato no soportado ({suffix}); Sentinel no lo leyó.",
    "en": "{name}: unsupported format ({suffix}); Sentinel did not read it.",
}
UNSUPPORTED_NEXT = {
    "es": "convertilo a .md (o .docx/.xlsx/.pptx) y ponelo en 1_sources/<tipo>/",
    "en": "convert it to .md (or .docx/.xlsx/.pptx) and place it in 1_sources/<kind>/",
}


def unsupported_sources(base: Path, language: str = "en") -> list[dict[str, str]]:
    """REL-061 (D3): the files in `1_sources/` Sentinel cannot read (PDF, images, anything outside `SUPPORTED_SUFFIXES`),
    each with path (workspace-relative), reason and next step. Read-only; shared by /sync, /doctor and /next."""
    from .change_close import _closed_ids
    from .core.state import read_state

    project_id = base.name
    closed = set(_closed_ids(read_state(project_id, {})))  # a closed change's folder is sealed history, as in the scan
    lang = language if language in UNSUPPORTED_REASON else "en"
    roots = [root for root in source_roots(project_id) if root.is_dir()] if workspace_path(project_id) == base else \
        [root for root in [base / "1_sources"] if root.is_dir()]
    found = []
    for root in roots:
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() in TRACKED_SUFFIXES or _ignored_in_sources(path, root):
                continue
            if closed and key_scope(source_key(path)) in closed:
                continue
            found.append({"path": path.relative_to(base).as_posix(), "status": "unsupported",
                          "reason": UNSUPPORTED_REASON[lang].format(name=path.name, suffix=path.suffix.lower() or "no extension"),
                          "next_step": UNSUPPORTED_NEXT[lang]})
    return found


def waive_baseline(project_id: str, change_id: str, reason: str) -> dict[str, Any]:
    """IMP-400: the change has no baseline to load; record who said so and why (the `baseline` step stops asking)."""
    from .changes import get_change, list_changes
    from .errors import InputError
    from .workspace import update_state

    if not (reason or "").strip():
        language = _load_language(project_id, change_id)
        raise InputError(
            _text(language, "--no-baseline necesita --reason con el porqué: sin motivo no hay dispensa.",
                  "--no-baseline needs --reason with the why: no reason, no waiver."),
            next_step=f'/sources {project_id} --change {change_id} --no-baseline --reason "…"')
    get_change(project_id, change_id)
    waiver = {"reason": reason.strip(), "at": utc_now()}
    changes = {k: dict(v) for k, v in list_changes(project_id).items()}
    changes[change_id]["baseline_waived"] = waiver
    update_state(project_id, changes=changes)
    return {"project_id": project_id, "change_id": change_id, "baseline_waived": waiver}


def keep_single_change(project_id: str, change_id: str, reason: str) -> dict[str, Any]:
    """T2-05: the BA decides the change stays one change; the escalation warnings it covers become one decided notice."""
    from .change_escalation import _raw_warnings
    from .changes import get_change, list_changes
    from .errors import InputError
    from .workspace import update_state

    change = get_change(project_id, change_id)
    language = _load_language(project_id, change_id)
    if not (reason or "").strip():
        raise InputError(
            _text(language, "--keep-single necesita --reason con el porqué: sin motivo no hay decisión.",
                  "--keep-single needs --reason with the why: no reason, no decision."),
            next_step=f'/sources {project_id} --change {change_id} --keep-single --reason "…"')
    from .change_escalation import warning_size

    now = _raw_warnings(project_id, change_id)
    triggers = [w["trigger"] for w in now]
    if not triggers:
        raise InputError(
            _text(language, f"{change_id} no tiene avisos de escalamiento que decidir",
                  f"{change_id} has no escalation warnings to decide on"))
    previous = change.get("keep_single") if isinstance(change.get("keep_single"), dict) else {}
    triggers = list(dict.fromkeys([*(previous.get("triggers") or []), *triggers]))
    sizes = dict(previous.get("sizes") or {})
    for warning in now:  # IMP-412: the size each trigger had when the BA decided; a bigger one warns again
        sizes[warning["trigger"]] = max(int(sizes.get(warning["trigger"], 0)), warning_size(warning))
    decision = {"reason": reason.strip(), "at": utc_now(), "triggers": triggers, "sizes": sizes}
    changes = {k: dict(v) for k, v in list_changes(project_id).items()}
    changes[change_id]["keep_single"] = decision
    update_state(project_id, changes=changes)
    return {"project_id": project_id, "change_id": change_id, "keep_single": decision}
