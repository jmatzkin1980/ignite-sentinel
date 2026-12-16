"""R-b (spec §6): the client library, the documents shared by the projects of one client.

`workspaces/<CLIENT>/library/1_sources/<kind>/` has the kind folders of a project and its own registry
(`layout.library_manifest_path`): rows `L-NN`, the same rows as a project's (`source_registry`, manifest key
`id_prefix: "L"`). Projects never write to it. It changes only through three commands:

- `/library CLIENT --add PATH --kind KIND`: register a shared document (copied once into its kind folder, a secret
  redacted like any source, the unredacted original kept in `library/.sentinel/cache/originals/`).
- `/library CLIENT --promote PROJECT F-NN`: move a project source into the library; the project row keeps its F-NN and
  gains a `link` to the library row (its old path stays an alias).
- `/library CLIENT --version L-NN PATH`: a new version of a shared document. The old row is `superseded`; every
  project with a current row linked to it gets a *candidate* new version (`pending_version_of`), the existing flow:
  its BA confirms with `/sources PROJECT --id OLD --superseded-by NEW`. No project changes silently.

A file move is refused up front, with nothing moved, on every condition `promote` lists; the unredacted originals of a
project (`.sentinel/cache/originals/`) never leave its cache. The library lock and, in turn, each project's lock are
taken through `core.lock.exclusive` (the library first, a project second).

Project row link: `link = {"client_id", "library_id", "path", "sha256"}` (`path` repo-relative, like manifest keys).
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from typing import Any, Iterator

from .core import layout
from .core.hashing import file_content_hash
from .core.io import copy_file, read_json, remove, write_bytes, write_json
from .core.text import unique_path
from .core.time import utc_now
from .errors import InputError
from .source_registry import (
    LIBRARY_ID_RE,
    PROJECT_SCOPE,
    SOURCE_ID_RE,
    _set_validity,
    attach_alias,
    close_row,
    ensure_registry,
    find_row,
    mark_pending_version,
    open_row,
    row_for_content,
    row_for_hash,
    update_row,
)

LIBRARY_PREFIX = "L"
LIBRARY_VIA = {"add": "library_add", "promote": "library_promote", "version": "library_version"}


def _t(language: str, es: str, en: str) -> str:
    return es if language == "es" else en


# --- the client, its language, its folders ---------------------------------------------------------------------------


def check_client(client: str) -> str:
    """`client` names a client folder of this repository (`_own` included) and its library may be used."""
    from .core.paths import client_path, is_client_dir, validate_client_id

    if client != layout.DEFAULT_CLIENT:
        validate_client_id(client)  # the id grammar, no reserved name, no clash in letter case; a ValueError is exit 3
    folder = client_path(client)
    if not is_client_dir(folder):
        raise InputError(f"unknown client {client!r}: there is no workspaces/{client}/ with a client marker",
                         # H29a (extra): `_own` is reserved (`--client _own` is refused): a project with no --client creates it
                         next_step=("/init PROJECT_ID (with no --client) creates the _own client" if client == layout.DEFAULT_CLIENT
                                    else f"/init PROJECT_ID --client {client} creates the client"))
    library = layout.library_root(client)
    if library.exists() and not _inside(library, folder):
        raise InputError(f"workspaces/{client}/library resolves outside the client folder (a link or junction?)",
                         next_step="move the library inside the client folder or remove the link")
    return client


def client_projects(client: str) -> list[str]:
    """The ids of the projects of `client` in the v2 layout (a 0.5x folder is never touched), by name."""
    from .core.paths import client_path

    projects = client_path(client) / "projects"
    if not projects.is_dir():
        return []
    found = []
    for folder in sorted((p for p in projects.iterdir() if p.is_dir()), key=lambda p: p.name.lower()):
        if layout.artifact_path(folder, "state").is_file() and not layout.is_legacy_workspace(folder):
            found.append(folder.name)
    return found


def _language(client: str) -> str:
    for project in client_projects(client):
        from .core.text import project_language

        try:
            language = project_language(project)
        except Exception:  # noqa: BLE001 - an unreadable project never decides the language of a refusal
            continue
        if language in ("es", "en"):
            return language
    return "en"


def _inside(path: Path, folder: Path) -> bool:
    """`path` really lies in `folder`: both resolved, so a link or junction out of it does not count."""
    try:
        Path(os.path.realpath(path)).relative_to(Path(os.path.realpath(folder)))
        return True
    except ValueError:
        return False


@contextmanager
def _locked(client: str) -> Iterator[None]:
    """The library lock (reusing `core.lock`); the library folder is created first, the lock lives inside it."""
    from .core.lock import exclusive

    root = layout.library_root(client)
    root.mkdir(parents=True, exist_ok=True)
    with exclusive("library", root):
        yield


# --- the manifest ----------------------------------------------------------------------------------------------------


def load_library(client: str) -> dict[str, Any]:
    """The library manifest of `client` (an empty registry with `id_prefix: "L"` when there is none yet)."""
    manifest = read_json(layout.library_manifest_path(client), None)
    if not isinstance(manifest, dict):
        manifest = {"sources": {}, "registry": [], "next_source_number": 1}
    manifest["id_prefix"] = LIBRARY_PREFIX
    manifest["client_id"] = client
    manifest.setdefault("sources", {})
    return ensure_registry(manifest)


def save_library(client: str, manifest: dict[str, Any]) -> None:
    """Write the library manifest (call it under the library lock) and bring `CLIENT.md` up to date."""
    manifest["id_prefix"] = LIBRARY_PREFIX
    write_json(layout.library_manifest_path(client), manifest, root=layout.library_root(client))
    refresh_client_index(client)


def refresh_client_index(client: str) -> None:
    """`CLIENT.md` is derived: the one renderer, written only when its text changed."""
    from .core.io import write_text_if_changed
    from .core.paths import client_path
    from .layout_index import render_client_index

    folder = client_path(client)
    write_text_if_changed(folder / layout.CLIENT_INDEX, render_client_index(client), root=folder)


def library_key(path: Path) -> str:
    """The repo-relative key of a library file, like the keys of a project manifest."""
    from .sources import source_key

    return source_key(path)


def _row(manifest: dict[str, Any], library_id: str) -> dict[str, Any]:
    if not LIBRARY_ID_RE.match(str(library_id)):
        raise InputError(f"{library_id!r} is not a library id (L-NN)", next_step="/library CLIENT --add PATH --kind KIND registers one")
    row = find_row(manifest, library_id)
    if row is None:
        raise InputError(f"unknown library row: {library_id}")
    return row


def _file_of(row: dict[str, Any]) -> Path | None:
    """The file a library row stands on: its first path that exists."""
    for key in row.get("paths") or []:
        found = Path(key) if Path(key).is_absolute() else Path.cwd() / key
        if found.is_file():
            return found
    return None


# --- --add -----------------------------------------------------------------------------------------------------------


def _kind_in_library(client: str, path: Path) -> str | None:
    """The kind of a file already inside `library/1_sources/<kind>/`, None when it sits elsewhere in the library or out."""
    root = layout.library_root(client)
    if not _inside(path, root):
        return None
    relative = Path(os.path.realpath(path)).relative_to(Path(os.path.realpath(root))).as_posix()
    return layout.kind_for_path(relative)


def _check_kind(client: str, kind: str | None) -> str:
    from .sources import check_kind

    return check_kind(kind, _language(client))


def _refuse_cache_source(source: Path) -> None:
    """An unredacted original lives in a `.sentinel/cache/` (project, change or library): it never reaches the library."""
    parts = [part.casefold() for part in Path(os.path.realpath(source)).parts]
    asked = [part.casefold() for part in Path(os.path.abspath(source)).parts]
    for names in (parts, asked):
        if any(f"{a}/{b}" == layout.CACHE for a, b in zip(names, names[1:])):
            raise InputError(f"{source.name} is inside a .sentinel/cache/ folder: cached originals never enter the library",
                             next_step="add the registered (redacted) file of the project instead")


def _current_or_refuse(manifest: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    """`row` when it is current; else a refusal naming the current version it leads to (or its own validity)."""
    if row.get("validity", "current") == "current":
        return row
    seen, head = {row["id"]}, row
    while head.get("superseded_by") and head["superseded_by"] not in seen:
        seen.add(head["superseded_by"])
        head = find_row(manifest, str(head["superseded_by"])) or head
        if head.get("validity", "current") == "current":
            break
    if head is not row and head.get("validity", "current") == "current":
        raise InputError(f"that content is {row['id']}, superseded: the current version is {head['id']}",
                         next_step=f"use the file of {head['id']}, or /library CLIENT --version {head['id']} PATH for a newer one")
    raise InputError(f"that content is {row['id']}, which is {row.get('validity')}: it is not reused")


def _register(client: str, manifest: dict[str, Any], source: Path, kind: str, via: str, *, reuse: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    """Register `source` in the library under `kind`: the row and what was done (`reused`, `copied`, `redaction`).

    A file inside `library/1_sources/<kind>/` is registered where it is; one from outside is copied once, redacted when
    it holds a secret (the same redaction as `/sources --load`), the unredacted original going to the library cache.
    The same content as a row is that row again (`reuse`), without a copy.
    """
    from .secrets_scan import detect_secrets, originals_path, sanitize_text
    from .source_formats import media_dir_name, read_source, target_suffix

    root = layout.library_root(client)
    folder = layout.library_sources_dir(client, kind)
    if not _inside(folder, root):
        raise InputError("the library kind folder resolves outside the library (a link or junction?)")
    _refuse_cache_source(source)
    home = _kind_in_library(client, source)
    if home is not None and home != kind:
        raise InputError(f"{source.name} sits in library/1_sources/{home}/, not in {kind}/",
                         next_step=f"/library {client} --add {source.as_posix()} --kind {home}")
    existing = row_for_content(manifest, file_content_hash(source))
    if existing is not None and reuse:
        _current_or_refuse(manifest, existing)
        return existing, {"reused": True, "copied": False, "redaction": None}
    cache = layout.library_cache_dir(client)
    in_place = home is not None
    info: dict[str, Any] = {"reused": False, "copied": not in_place, "redaction": None}
    origin_hash = file_content_hash(source)
    original_copy: tuple[Path, str] | None = None
    if in_place:
        target = source
        extracted = read_source(source, media_stem=None)
        if extracted.kind != "text":  # a binary in place: its extraction is the versioned text (nothing is redacted in it)
            findings = detect_secrets(extracted.text)
            if findings:
                raise InputError(f"{source.name} is a document with secrets: it cannot be redacted in place",
                                 next_step="add it from outside the library, so its redacted extraction is what is registered")
            digest = file_content_hash(source)
        else:
            sanitized = sanitize_text(cache, source.name, extracted.text)
            if sanitized.redactions:
                original_copy = (source, source.name)
                write_bytes(source, sanitized.text.encode("utf-8"), root=root)  # redacted where it is
                info["redaction"] = {"redactions": sanitized.redactions}
            digest = file_content_hash(source)
    else:
        target = unique_path(folder / f"{source.stem}{target_suffix(source)}")
        extracted = read_source(source, media_stem=target.stem)
        sanitized = sanitize_text(cache, source.name, extracted.text)
        if sanitized.redactions or extracted.kind != "text":
            write_bytes(target, sanitized.text.encode("utf-8"), root=root)
        else:
            copy_file(source, target, root=root)
        media_folder = target.parent / media_dir_name(target.stem)
        media_existed = media_folder.exists()
        for name, data in extracted.images:
            write_bytes(media_folder / name, data, root=root)
        if sanitized.redactions:
            original_copy = (source, source.name)
            info["redaction"] = {"redactions": sanitized.redactions}
        digest = file_content_hash(target)
    twin = row_for_hash(manifest, digest)
    if twin is not None and not in_place:  # the redacted copy equals a row already there: the copy just written is not needed
        remove(target, root=root)
        if not media_existed and media_folder.is_dir():  # the images written for the copy that was not needed
            _remove_tree(media_folder)
        if not reuse:
            raise InputError(f"that content is already {twin['id']}: it is not a new version")
        _current_or_refuse(manifest, twin)
        return twin, {"reused": True, "copied": False, "redaction": None}
    key = library_key(target)
    row = open_row(manifest, key, digest, via)
    row["kind"] = kind
    if row.get("impact") is None:
        row["impact"] = []
    if origin_hash != row["hash"]:
        row["origin_hash"] = origin_hash
    close_row(row)
    manifest["sources"][key] = {"path": key, "hash": digest, "status": "library", "source_id": row["id"],
                                "last_processed_at": utc_now()}
    if original_copy is not None:  # the unredacted original never leaves the machine: library cache only
        original = unique_path(originals_path(root, row["id"]) / original_copy[1])
        if in_place:  # the file is already redacted: the original text is what was read before
            write_bytes(original, extracted.text.encode("utf-8"), root=root)
        else:
            copy_file(original_copy[0], original, root=root)
        info["redaction"]["original"] = library_key(original.parent) + "/"
    if extracted.kind != "text":
        _store_extraction(root, row["id"], target, extracted, sanitized.text if not in_place else extracted.text)
    return row, info


def _store_extraction(root: Path, library_id: str, path: Path, extracted: Any, text: str) -> None:
    from .secrets_scan import write_extraction

    if path.suffix.lower() != ".md":  # a binary kept as it is: its extraction is the versioned text
        write_extraction(root, library_id, path, extracted, text)


def _add(client: str, path: str | Path, kind: str | None) -> tuple[dict[str, Any], dict[str, Any]]:
    check_client(client)
    kind = _check_kind(client, kind)
    source = Path(path)
    if not source.is_file():
        raise InputError(f"--add must be a file: {path}", next_step="pass the file itself, with --kind KIND")
    _refuse_cache_source(source)
    with _locked(client):
        manifest = load_library(client)
        row, info = _register(client, manifest, source, kind, LIBRARY_VIA["add"], reuse=True)
        save_library(client, manifest)
    return row, info


def add(client: str, path: str | Path, kind: str | None) -> dict[str, Any]:
    """`/library CLIENT --add PATH --kind KIND`: the L-NN row of the document (a new one, or the one that has this content)."""
    return _add(client, path, kind)[0]


# --- --promote -------------------------------------------------------------------------------------------------------


def _project_file(project_id: str, row: dict[str, Any], language: str) -> tuple[Path, str]:
    """The file of `row` in the project's own `1_sources/<kind>/` and its kind, or a refusal (nothing was touched)."""
    from .core.paths import workspace_path
    from .sources import in_sources

    base = workspace_path(project_id)
    sources_root = layout.sources_dir(base)
    in_change = False
    for key in row.get("paths") or []:
        path = Path(key) if Path(key).is_absolute() else Path.cwd() / key
        if not path.is_file() or not in_sources(project_id, path):
            continue
        relative = Path(os.path.realpath(path)).relative_to(Path(os.path.realpath(base))).as_posix()
        if layout.change_for_path(relative) is not None:
            in_change = True
            continue
        if not _inside(path, sources_root):
            continue
        kind = layout.kind_for_path(relative)
        if kind is None or kind == layout.UNSORTED or kind not in layout.kinds():
            raise InputError(_t(language, f"{row['id']} está en 1_sources/ sin un kind: clasificá el archivo primero",
                                f"{row['id']} sits in 1_sources/ with no kind: classify the file first"),
                             next_step=f"/sources {project_id} --id {row['id']} --kind KIND")
        return path, kind
    if in_change:
        raise InputError(_t(language, f"{row['id']} es de un cambio (4_changes/*/1_sources): solo las fuentes del proyecto se promueven",
                            f"{row['id']} belongs to a change (4_changes/*/1_sources): only project sources are promoted"))
    raise InputError(_t(language, f"{row['id']} no tiene un archivo en 1_sources/ del proyecto para mover",
                        f"{row['id']} has no file in the project's 1_sources/ to move"))


def _check_promotable(client: str, project_id: str, source_id: str, lm: dict[str, Any]) -> dict[str, Any]:
    """Every refusal of `/library --promote`, in one place and before anything moves. Returns the plan."""
    from .core.paths import project_client, validate_project_id, workspace_path
    from .sources import load_source_manifest

    language = _language(client)
    validate_project_id(project_id)
    if not SOURCE_ID_RE.match(source_id):
        raise InputError(_t(language, f"{source_id!r} no es un id de fuente de proyecto (F-NN)",
                            f"{source_id!r} is not a project source id (F-NN)"))
    base = workspace_path(project_id)
    if not base.is_dir():
        raise InputError(f"unknown project: {project_id}")
    if layout.is_legacy_workspace(base):
        old = layout.workspace_layout_version(base) >= 2  # R-b: layout 2 needs the one-step /migrate --apply
        raise InputError(_t(language, f"{project_id} usa el layout {'2' if old else '0.5x'}",
                            f"{project_id} uses the {'layout 2' if old else '0.5x layout'}"),
                         next_step=f"/migrate {project_id}" + (" --apply" if old else ""))
    owner = project_client(project_id)
    if owner != client:
        raise InputError(_t(language, f"{project_id} es del cliente {owner!r}, no de {client!r}: la biblioteca es de un solo cliente",
                            f"{project_id} belongs to client {owner!r}, not {client!r}: a library serves one client"))
    pm = load_source_manifest(project_id)
    row = find_row(pm, source_id)
    if row is None:
        raise InputError(_t(language, f"{project_id} no tiene la fuente {source_id}", f"{project_id} has no source {source_id}"))
    from .change_close import refuse_frozen_row

    refuse_frozen_row(project_id, row)  # 0.58.0 (owner ruling 4): a closed change's source is read-only (exit 4)
    validity = row.get("validity", "current")
    if validity != "current":
        raise InputError(_t(language, f"{source_id} no está vigente ({validity}): solo se promueve una fuente vigente",
                            f"{source_id} is not current ({validity}): only a current source is promoted"))
    if row.get("link"):
        raise InputError(_t(language, f"{source_id} ya está vinculada a {row['link'].get('library_id')}",
                            f"{source_id} is already linked to {row['link'].get('library_id')}"))
    path, kind = _project_file(project_id, row, language)
    digest = file_content_hash(path)
    if digest != row.get("hash"):
        raise InputError(_t(language, f"{path.name} cambió desde que se registró {source_id} (edición a mano): no se mueve",
                            f"{path.name} changed since {source_id} was registered (a hand edit): it is not moved"),
                         next_step=f"/sync {project_id} --source {library_key(path)}")
    folder = layout.library_sources_dir(client, kind)
    if not _inside(folder, layout.library_root(client)):
        raise InputError("the library kind folder resolves outside the library (a link or junction?)")
    twin = row_for_hash(lm, digest)
    if twin is not None:
        _current_or_refuse(lm, twin)  # a superseded twin would pin the project to a dead version
    twin_file = _file_of(twin) if twin is not None else None
    destination = twin_file if twin_file is not None else folder / path.name
    if twin_file is None:
        if destination.exists() and (destination.is_dir() or file_content_hash(destination) != digest):
            raise InputError(_t(language, f"library/1_sources/{kind}/{path.name} ya existe con otro contenido",
                                f"library/1_sources/{kind}/{path.name} already exists with different content"),
                             next_step=_t(language, "renombrá el archivo del proyecto y volvé a promoverlo",
                                          "rename the project file and promote it again"))
        if not _inside(destination.parent, layout.library_root(client)):
            raise InputError("the library destination resolves outside the library (a link or junction?)")
    media = path.parent / f"{path.stem}_media"
    media_target = destination.parent / f"{destination.stem}_media"
    if twin_file is None and media.is_dir() and media_target.exists():
        raise InputError(_t(language, f"{media_target.name}/ ya existe en la biblioteca", f"{media_target.name}/ already exists in the library"))
    return {"project_id": project_id, "row": row, "path": path, "kind": kind, "digest": digest, "destination": destination,
            "twin": twin, "twin_file": twin_file, "media": media if media.is_dir() else None, "media_target": media_target}


def promote(client: str, project_id: str, source_id: str) -> dict[str, Any]:
    """`/library CLIENT --promote PROJECT F-NN`: move the project's file into the library and link the row to it.

    Refused, exit 3 and nothing moved, when: the project is of another client; the row is not `current`; it is already
    linked; it belongs to a change only; the file is not the one registered (hand-edited or missing); the library holds
    another content under the same name. The file is copied, verified and only then removed from the project, with every
    manifest written in between; any failure puts it all back. The project's `.sentinel/cache/originals/` stays where
    it is: an original never moves.
    """
    from .core.lock import exclusive
    from .core.paths import workspace_path
    from .sources import _repoint_moved_file, load_source_manifest, save_source_manifest, source_key

    from .core.paths import validate_project_id

    check_client(client)
    validate_project_id(project_id)  # before any lock is taken on a folder it names
    with _locked(client), exclusive("library", workspace_path(project_id)):
        lm = load_library(client)
        plan = _check_promotable(client, project_id, source_id, lm)
        source, destination, digest, kind = plan["path"], plan["destination"], plan["digest"], plan["kind"]
        root = layout.library_root(client)
        snapshots = (deepcopy(lm), deepcopy(load_source_manifest(project_id)))
        pm = load_source_manifest(project_id)
        row = find_row(pm, source_id)
        created: list[Path] = []
        overwritten: list[tuple[Path, bytes]] = []  # files a step replaced: a rollback writes their old bytes back
        old_key = source_key(source)
        try:
            if plan["twin_file"] is None:
                existed = destination.exists()  # identical bytes already there (an orphan): rollback must keep them
                copy_file(source, destination, root=root)
                if not existed:
                    created.append(destination)
                if file_content_hash(destination) != digest:
                    raise InputError("the library copy does not match the project file; nothing was moved")
                if plan["media"] is not None:
                    _copy_tree(plan["media"], plan["media_target"], root, created)
            lrow = plan["twin"]
            if lrow is None:
                lrow = open_row(lm, library_key(destination), digest, LIBRARY_VIA["promote"])
                lrow["kind"] = kind
                if lrow.get("impact") is None:
                    lrow["impact"] = []
                close_row(lrow)
            else:
                attach_alias(lrow, library_key(destination))
            lm["sources"][library_key(destination)] = {"path": library_key(destination), "hash": digest, "status": "library",
                                                       "source_id": lrow["id"], "last_processed_at": utc_now()}
            if source.suffix.lower() not in (".md", ".txt", ".html", ".htm"):
                created += _extract_into_library(client, lrow["id"], destination, project_id, overwritten)
            link_row(row, client, lrow, library_key(destination))
            records = pm.setdefault("sources", {})
            if old_key in records:  # the registered file is now the library's: the record follows it, like a reclassify
                records[library_key(destination)] = {**records.pop(old_key), "path": library_key(destination), "status": "linked"}
            save_library(client, lm)
            save_source_manifest(project_id, pm)
        except BaseException:
            for path in reversed(created):
                _discard(path, root)
            for path, data in overwritten:
                try:
                    write_bytes(path, data, root=root)
                except OSError:
                    pass
            if plan["media"] is not None and plan["twin_file"] is None and plan["media_target"].is_dir():
                _discard_tree(plan["media_target"], root)  # the folder this call created (a pre-existing one is refused earlier)
            write_json(layout.library_manifest_path(client), snapshots[0], root=root)
            save_source_manifest(project_id, snapshots[1])
            _refresh(project_id, client)  # CLIENT.md was written with the link: it follows the restored manifest
            raise
        leftover: list[str] = []
        try:  # the project's file goes last, once both manifests hold the link: until here nothing was lost
            remove(source)
            if plan["media"] is not None and plan["twin_file"] is None:  # only what was moved
                _remove_tree(plan["media"])
        except OSError as exc:  # held open by another program: the library copy and the link are valid, the file is a duplicate
            leftover.append(f"{source_key(source)}: {exc}")
        try:
            _repoint_moved_file(project_id, source, destination)
        except Exception as exc:  # noqa: BLE001 - the move is committed: say so, never leave a traceback
            _refresh(project_id, client)
            raise InputError(f"{source_id} is promoted to {lrow['id']} and linked, but the references to the old file could not be "
                             f"updated: {exc}", next_step=f"/health {project_id}") from exc
        _refresh(project_id, client)
    result = {"library_row": lrow, "project_row": row}
    if leftover:
        result["leftover"] = leftover
    return result


def _extract_into_library(client: str, library_id: str, path: Path, project_id: str,
                          saved: list[tuple[Path, bytes]]) -> list[Path]:
    """A binary promoted (a `.docx`) carries its extraction as library state; every library reader takes its text from
    there (`linked_text`). Returns the files it created (the extraction and its images) and adds to `saved` the bytes
    of each file it overwrote, so a failed promote takes the new ones back and restores the old ones.

    The library serves every project of the client, so no project's allowlist applies to it: a document with a secret
    (one the project let through) is refused, exit 3, nothing kept - the same as a binary with secrets added in place.
    A twin row whose extraction is already valid for these bytes keeps it as it is (it is shared, never rewritten)."""
    from .secrets_scan import detect_secrets, extraction_path, read_extraction, redact
    from .source_formats import read_source

    root = layout.library_root(client)
    target = extraction_path(root, library_id)
    media = layout.artifact_path(root, "extracted_media", name=library_id)
    extracted = read_source(path)  # no images written yet: the checks come first
    if detect_secrets(extracted.text):
        raise InputError(f"{path.name} is a document with a secret (the project's allowlist let it through): the client "
                         "library is shared by every project of the client, so it cannot be promoted as a binary",
                         next_step=f"/library {client} --add FILE --kind KIND with a copy of the document from outside the "
                                   "library: its redacted text is what is registered; then /sources PROJECT --link L-NN")
    if read_extraction(root, library_id, path) is not None:
        return []
    before = {found for found in [target, *(media.rglob("*") if media.is_dir() else [])] if found.is_file()}
    saved += [(found, found.read_bytes()) for found in sorted(before)]
    if media.is_dir():
        before.add(media)
    extracted = read_source(path, media_stem=library_id)
    text = redact(extracted.text, detect_secrets(extracted.text))  # no allowlist: the library is client-wide
    _store_extraction(root, library_id, path, extracted, text)
    written = [target] if target.exists() else []
    if media.is_dir():
        written += [media, *sorted(media.rglob("*"), key=lambda p: len(p.parts))]  # a rollback walks it backwards
    return [found for found in written if found not in before]


def _copy_tree(folder: Path, target: Path, root: Path, created: list[Path]) -> None:
    for child in sorted(folder.rglob("*")):
        if child.is_file():
            existed = (target / child.relative_to(folder)).exists()
            copied = copy_file(child, target / child.relative_to(folder), root=root)
            if not existed:
                created.append(copied)


def _remove_tree(folder: Path) -> None:
    for child in sorted(folder.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        remove(child)
    remove(folder)


def _discard_tree(folder: Path, root: Path) -> None:
    for child in sorted(folder.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        _discard(child, root)
    _discard(folder, root)


def _discard(path: Path, root: Path) -> None:
    try:
        remove(path, root=root)
    except OSError:
        pass


def _refresh(project_id: str, client: str) -> None:
    """The project README and `CLIENT.md` follow the move (indexes are views: a failure never fails the command)."""
    try:
        from .layout_index import refresh_indexes

        refresh_indexes(project_id)
        refresh_client_index(client)
    except Exception:  # noqa: BLE001
        pass


# --- links -----------------------------------------------------------------------------------------------------------


def link_value(client: str, library_row: dict[str, Any], key: str | None = None) -> dict[str, str]:
    """The `link` field of a project row that follows `library_row` (`key`: the file it stands on, else its first path)."""
    return {"client_id": client, "library_id": str(library_row["id"]), "path": str(key or (library_row.get("paths") or [""])[0]),
            "sha256": str(library_row.get("hash") or "")}


def link_row(row: dict[str, Any], client: str, library_row: dict[str, Any], key: str | None = None) -> dict[str, Any]:
    """Make `row` (a project row) follow `library_row`: its `link`, and its `paths` gain the library key first (every
    path it had stays an alias, so a citation of the old project path still names the row)."""
    value = link_value(client, library_row, key)
    row["link"] = value
    row["paths"] = [value["path"], *[p for p in row.get("paths") or [] if p != value["path"]]]
    return row


def open_link_row(pm: dict[str, Any], client: str, library_row: dict[str, Any], via: str, pending_of: str | None = None) -> dict[str, Any]:
    """Open (or reuse) the project row of a library row in the project manifest `pm`: `link` set, kind and authority
    of its kind, closed. With `pending_of` it is a candidate new version of that F-NN row (nothing is superseded)."""
    from .source_routing import default_authority, row_authority, seed_impact

    value = link_value(client, library_row)
    key, digest = value["path"], value["sha256"]
    row = open_row(pm, key, digest, via, scope=PROJECT_SCOPE)  # R29: a link is project scope, never a change's twin
    row["kind"] = str(library_row.get("kind") or row.get("kind"))
    row["link"] = value
    if not row.get("authority") and row_authority(row) == "unclassified":
        row["authority"] = default_authority(row["kind"], key)
    seed_impact(row)
    if pending_of:
        mark_pending_version(pm, row, pending_of)
    close_row(row)
    pm.setdefault("sources", {})[key] = {"path": key, "hash": digest, "status": "linked", "source_id": row["id"],
                                         "last_seen_at": utc_now()}
    return row


def linked_text(base: Path, row: dict[str, Any]) -> str | None:
    """0.58.0 (A2): the one text a project reads from its linked row's library file, for every consumer (memory, PRD
    composition, backlog refinement, assumptions, by_baseline, the export bundle).

    Only while the link is pinned (`evidence_scope.link_state`): a text file its own UTF-8 text; a binary (`.docx`) the
    library's stored extraction of the linked L-NN (`<library>/.sentinel/state/extracted/<L-NN>.md`, written by
    `--add` in place and by `--promote`), only while its `from_hash` is the binary's hash. None otherwise: a stale,
    missing or foreign link, a binary with no valid extraction, a non-UTF-8 file. The extraction is the redacted text;
    the unredacted original in the library cache is never read."""
    from .evidence_scope import LINK_PINNED, link_state, linked_file
    from .secrets_scan import stored_text

    if link_state(base, row) != LINK_PINNED:
        return None
    path = linked_file(base, row)
    if path is None:
        return None
    link = row["link"]
    return stored_text(layout.library_root(str(link["client_id"])), str(link.get("library_id") or ""), path)


def linked_projects(client: str, library_id: str) -> list[tuple[str, str]]:
    """The (project id, F-NN) pairs of the client's projects with a current row linked to `library_id`."""
    found: list[tuple[str, str]] = []
    for project_id, row in _linked_rows(client, library_id):
        found.append((project_id, str(row["id"])))
    return found


def _linked_rows(client: str, library_id: str) -> list[tuple[str, dict[str, Any]]]:
    from .core.paths import workspace_path

    found: list[tuple[str, dict[str, Any]]] = []
    for project_id in client_projects(client):
        manifest = read_json(layout.artifact_path(workspace_path(project_id), "source_manifest"), None)
        if not isinstance(manifest, dict):
            continue
        for row in manifest.get("registry") or []:
            link = row.get("link")
            if (isinstance(link, dict) and link.get("library_id") == library_id and link.get("client_id") == client
                    and row.get("validity", "current") == "current"):
                found.append((project_id, row))
    return found


# --- --version -------------------------------------------------------------------------------------------------------


def propagate_version(client: str, old_id: str, new_id: str,
                      skipped: list[dict[str, str]] | None = None) -> dict[str, str]:
    """For each project of `client` with a current row linked to `old_id`, open a candidate F-NN row linked to
    `new_id` (`pending_version_of` = the confirmed F-NN; each project under its own lock). The current row is never
    superseded (the project's BA confirms), but an older candidate still pending is: only the latest stays pending. Returns {project id: candidate F-NN}; a project that already has the candidate keeps it.

    0.58.0 (Q1 = C): a row a closed change froze (`change_close.closed_change_of_row`) is skipped, never refused: each
    one is appended to `skipped` as {project_id, source_id, change_id, note}, and the rest of the client goes on."""
    from .change_close import closed_change_of_row
    from .core.lock import exclusive
    from .core.state import read_state
    from .core.paths import workspace_path
    from .sources import load_source_manifest, save_source_manifest

    lm = load_library(client)
    new_row = _row(lm, new_id)
    _row(lm, old_id)
    candidates: dict[str, str] = {}
    for project_id in client_projects(client):
        with exclusive("library", workspace_path(project_id)):
            pm = load_source_manifest(project_id)
            ensure_registry(pm)
            changed = False
            project_state = read_state(project_id, {})
            for old in [r for r in pm["registry"] if (r.get("link") or {}).get("library_id") == old_id
                        and (r.get("link") or {}).get("client_id") == client and r.get("validity", "current") == "current"]:
                frozen_by = closed_change_of_row(project_id, old, project_state)
                confirmed_row = next((r for r in pm["registry"] if str(r.get("id")) == str(old.get("pending_version_of") or "")), None)
                if not frozen_by and confirmed_row is not None:  # a pending version of a sealed row: no candidate on it either
                    frozen_by = closed_change_of_row(project_id, confirmed_row, project_state)
                if frozen_by:
                    if skipped is not None:
                        skipped.append({"project_id": project_id, "source_id": str(old["id"]), "change_id": frozen_by,
                                        "note": _t(_language(client),
                                                   f"{frozen_by} está cerrado: a {old['id']} de {project_id} no se le ofrece la versión nueva {new_id}",
                                                   f"{frozen_by} is closed: {old['id']} of {project_id} is not offered the new version {new_id}")})
                    continue
                # stacked versions: an older candidate still pending is replaced; the new one follows the confirmed row
                confirmed = str(old.get("pending_version_of") or old["id"])
                known = next((r for r in pm["registry"] if (r.get("link") or {}).get("library_id") == new_id
                              and r.get("pending_version_of") == confirmed and r.get("validity", "current") == "current"), None)
                if known is None:
                    known = open_link_row(pm, client, new_row, LIBRARY_VIA["version"], pending_of=confirmed)
                    changed = True
                if confirmed != str(old["id"]):
                    _set_validity(old, "superseded", superseded_by=str(known["id"]), reason=f"superseded by the newer library version {new_id}")
                    old["pending_version_of"] = None
                    changed = True
                candidates[project_id] = str(known["id"])
            if changed:
                save_source_manifest(project_id, pm)
    return candidates


def version(client: str, library_id: str, path: str | Path) -> dict[str, Any]:
    """`/library CLIENT --version L-NN PATH`: a new file in the kind folder of `L-NN`, a new row, the old one
    `superseded`; then the projects linked to the old row each get a candidate (`propagate_version`)."""
    check_client(client)
    source = Path(path)
    if not source.is_file():
        raise InputError(f"--version needs a file: {path}", next_step="pass the new version of the document")
    _refuse_cache_source(source)
    with _locked(client):
        lm = load_library(client)
        old = _row(lm, library_id)
        language = _language(client)
        if old.get("validity", "current") != "current":
            raise InputError(_t(language, f"{library_id} ya no está vigente ({old.get('validity')}): versioná la vigente",
                                f"{library_id} is not current ({old.get('validity')}): version the current one"),
                             next_step=_t(language, f"su versión nueva es {old.get('superseded_by')}" if old.get("superseded_by") else "",
                                          f"its newer version is {old.get('superseded_by')}" if old.get("superseded_by") else ""))
        same = row_for_content(lm, file_content_hash(source))
        if same is not None:
            raise InputError(_t(language, f"ese contenido ya es {same['id']}: no es una versión nueva",
                                f"that content is already {same['id']}: it is not a new version"))
        row, info = _register(client, lm, source, str(old["kind"]), LIBRARY_VIA["version"], reuse=False)
        update_row(lm, str(old["id"]), superseded_by=str(row["id"]))
        save_library(client, lm)
        try:
            skipped: list[dict[str, str]] = []
            candidates = propagate_version(client, str(old["id"]), str(row["id"]), skipped)
        except Exception as exc:  # the library is consistent (new row, old superseded); a project that was missed can --link it
            raise InputError(f"{row['id']} is registered in the library but a project could not get its candidate: {exc}",
                             next_step=f"/sources PROJECT --link {row['id']}") from exc
        refresh_client_index(client)
    result = {"library_row": row, "candidates": candidates, "superseded": old["id"], "redaction": info.get("redaction")}
    if skipped:  # 0.58.0 (Q1 = C): a closed change's linked row keeps the version it was sealed with
        result["skipped"] = skipped
        result["notes"] = [item["note"] for item in skipped]
    return result


# --- the report CLIENT.md and the commands print ---------------------------------------------------------------------


def library_report(client: str, root: Path | None = None) -> dict[str, Any]:
    """The library as `CLIENT.md` shows it: its documents with the projects linked to each, and the pending versions
    (project, old F-NN, candidate F-NN, L-NN of the candidate). Read only."""
    from .core.paths import client_path

    manifest = read_json(layout.library_manifest_path(client, root), None)
    rows = [r for r in (manifest or {}).get("registry") or [] if isinstance(r, dict)]
    documents = {str(r["id"]): {"id": str(r["id"]), "kind": str(r.get("kind") or ""), "validity": str(r.get("validity") or "current"),
                                "superseded_by": r.get("superseded_by"), "path": _relative_to_client(client, (r.get("paths") or [""])[0], root),
                                "linked_by": []} for r in rows}
    pending: list[dict[str, str]] = []
    projects = client_path(client, root) / "projects"
    for project in sorted(projects.iterdir(), key=lambda p: p.name.lower()) if projects.is_dir() else []:
        pm = read_json(layout.artifact_path(project, "source_manifest"), None)
        if not isinstance(pm, dict):
            continue
        by_id = {str(r.get("id")): r for r in pm.get("registry") or [] if isinstance(r, dict)}
        for r in by_id.values():
            link = r.get("link")
            if not isinstance(link, dict) or link.get("client_id") != client:
                continue
            doc = documents.get(str(link.get("library_id")))
            if r.get("pending_version_of") and r.get("validity", "current") == "current":
                pending.append({"project": project.name, "old": str(r["pending_version_of"]), "candidate": str(r["id"]),
                                "library_id": str(link.get("library_id"))})
            elif doc is not None and r.get("validity", "current") == "current":
                doc["linked_by"].append({"project": project.name, "id": str(r["id"])})
    return {"documents": list(documents.values()), "pending": pending}


def _relative_to_client(client: str, key: str, root: Path | None = None) -> str:
    from .core.paths import client_path

    text = str(key).replace("\\", "/")
    prefix = f"workspaces/{client}/"
    if text.startswith(prefix):
        return text[len(prefix):]
    try:
        return Path(text).resolve().relative_to(client_path(client, root).resolve()).as_posix()
    except (ValueError, OSError):
        return text


# --- the command -----------------------------------------------------------------------------------------------------


def run_library(client: str, *, add_path: str | None = None, kind: str | None = None, promote_args: list[str] | None = None,
                version_args: list[str] | None = None) -> dict[str, Any]:
    """`/library CLIENT` with exactly one of --add, --promote, --version; the result the CLI prints."""
    chosen = [name for name, value in (("--add", add_path), ("--promote", promote_args), ("--version", version_args)) if value]
    if len(chosen) != 1:
        raise InputError("/library takes exactly one of --add PATH --kind KIND, --promote PROJECT F-NN, --version L-NN PATH",
                         next_step=f"/library {client} --add PATH --kind KIND")
    if kind and not add_path:
        raise InputError("--kind goes with --add (a promoted or versioned document keeps its kind)")
    result: dict[str, Any] = {"client": client}
    if add_path:
        row, info = _add(client, add_path, kind)
        result.update(action="add", library_row=row, reused=info["reused"], redaction=info["redaction"],
                      next_step=f"/sources PROJECT --link {row['id']}")
    elif promote_args:
        project_id, source_id = promote_args
        done = promote(client, project_id, source_id)
        result.update(action="promote", **done, next_step=f"/reindex {project_id}")
    else:
        library_id, path = version_args  # type: ignore[misc]
        done = version(client, library_id, path)
        confirms = [f"/sources {project} --id {_old_of(client, project, candidate)} --superseded-by {candidate}"
                    for project, candidate in done["candidates"].items()]
        result.update(action="version", **done, confirm_with=confirms)
    return result


def _old_of(client: str, project_id: str, candidate: str) -> str:
    from .sources import load_source_manifest

    row = find_row(load_source_manifest(project_id), candidate) or {}
    return str(row.get("pending_version_of") or "F-NN")
