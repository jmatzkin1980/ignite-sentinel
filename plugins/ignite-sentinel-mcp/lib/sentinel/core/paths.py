from __future__ import annotations

import os
import re
from contextlib import suppress
from functools import lru_cache
from pathlib import Path

from . import layout

# IMP-243: one id grammar for every command (CLI, slash aliases and MCP tools).
PROJECT_ID_PATTERN = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
_PROJECT_ID_RE = re.compile(PROJECT_ID_PATTERN, re.ASCII)
PROJECT_ID_EXAMPLE = "ALTA_PROV"
# Windows device names cannot be used as folder names reliably (git, zip, Explorer).
_RESERVED_RE = re.compile(r"(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", re.IGNORECASE)


class InvalidProjectId(ValueError):
    """A PROJECT_ID that could escape workspaces/ or break file names (IMP-243)."""


def is_valid_project_id(project_id: object) -> bool:
    return (
        isinstance(project_id, str)
        and _PROJECT_ID_RE.fullmatch(project_id) is not None
        and _RESERVED_RE.fullmatch(project_id) is None
    )


def validate_project_id(project_id: object, root: Path | None = None) -> str:
    """Return ``project_id`` if it is safe, else raise ``InvalidProjectId``.

    Safe means: matches ``PROJECT_ID_PATTERN`` (letters, digits, ``_`` and ``-``,
    starting with a letter or digit, at most 64 characters) and resolves to a folder
    directly inside ``workspaces/`` (a flat 0.5x workspace) or inside a client's
    ``workspaces/<client>/projects/`` (H29a). Ids stay unique across clients, also in
    letter case.
    """
    message = (
        f"invalid PROJECT_ID {project_id!r}: use 1-64 letters, digits, '_' or '-', "
        f"starting with a letter or digit (for example {PROJECT_ID_EXAMPLE})"
    )
    if not is_valid_project_id(project_id):
        raise InvalidProjectId(message)
    project_id = str(project_id)
    workspaces_dir = (root or repo_root()) / "workspaces"
    resolved_workspaces = workspaces_dir.resolve()
    parent = workspace_path(project_id, root).resolve().parent
    nested = parent.name == "projects" and parent.parent.parent == resolved_workspaces
    if parent != resolved_workspaces and not nested:
        raise InvalidProjectId(
            f"workspace {project_id!r} resolves outside workspaces/ (a symlink or junction?); "
            "move it inside workspaces/ or remove the link"
        )
    if workspaces_dir.is_dir():
        for sibling in _case_siblings(workspaces_dir):
            if sibling.name != project_id and sibling.name.casefold() == project_id.casefold():
                raise InvalidProjectId(
                    f"PROJECT_ID {project_id!r} differs only in letter case from the existing workspace "
                    f"{sibling.name!r}; use {sibling.name!r} (ids are case-sensitive, Windows folders are not)"
                )
    return project_id


def _case_siblings(workspaces_dir: Path) -> list[Path]:
    """Every folder a project id must not collide with: the flat entries of ``workspaces/`` and every client's
    projects (H29a: ids are unique across clients)."""
    found: list[Path] = []
    for entry in workspaces_dir.iterdir():
        if _is_client_dir(entry):
            projects = entry / "projects"
            if projects.is_dir():
                found.extend(projects.iterdir())
        else:
            found.append(entry)
    return found


def repo_root() -> Path:
    return Path.cwd()


# H29a: resolved workspaces, positive hits only (a missing workspace is looked up again until it exists).
_FOUND: dict[tuple[str, str], Path] = {}
_FOUND_MAX = 4096
# The state file of a flat 0.5x workspace (`workspaces/<pid>/state.json`), whatever the active layout.
_LEGACY_STATE = layout.CATALOG["state"].legacy


def _is_client_dir(entry: Path) -> bool:
    """A client folder: ``_own``, or a folder holding the client marker (``.sentinel/state/client.json``)."""
    if entry.name == layout.TEMPLATE_DIR:
        return False
    if entry.name == layout.DEFAULT_CLIENT:
        return entry.is_dir()
    return (entry / layout.CLIENT_MARKER).is_file()


is_client_dir = _is_client_dir  # public name for the portfolio scans (/doctor)


def _client_dirs(workspaces_dir: Path) -> list[Path]:
    """The client folders under ``workspaces/``, ``_own`` first."""
    try:
        entries = list(workspaces_dir.iterdir())
    except OSError:
        return []
    clients = [entry for entry in entries if _is_client_dir(entry)]
    return sorted(clients, key=lambda entry: (entry.name != layout.DEFAULT_CLIENT, entry.name))


def project_dirs(root: Path | None = None) -> list[Path]:
    """Every project folder under ``workspaces/``, for the scans of the whole portfolio (/dashboard, /doctor, /setup).

    The projects of each client (``workspaces/<client>/projects/<pid>``, ``_own`` first, by name), then the flat 0.5x
    folders (``workspaces/<pid>`` holding a root ``state.json``), which only ``/migrate`` acts on. Not the template.
    """
    workspaces_dir = (root or repo_root()) / "workspaces"
    found: list[Path] = []
    for client in _client_dirs(workspaces_dir):
        projects = client / "projects"
        with suppress(OSError):
            found.extend(sorted((entry for entry in projects.iterdir() if entry.is_dir()), key=lambda e: e.name.lower()))
    with suppress(OSError):
        found.extend(sorted((entry for entry in workspaces_dir.iterdir()
                             if entry.is_dir() and (entry / _LEGACY_STATE).is_file()), key=lambda e: e.name.lower()))
    return found


def workspace_path(project_id: str, root: Path | None = None) -> Path:
    """The folder of ``project_id`` (H29a, design "Resolución de workspace").

    1. ``workspaces/<client>/projects/<pid>`` under a client folder (``_own`` or one with the client marker);
    2. else a flat 0.5x ``workspaces/<pid>`` holding its root ``state.json``;
    3. else where ``/init`` creates it: ``workspaces/_own/projects/<pid>`` in the v2 layout, ``workspaces/<pid>``
       in the legacy one.

    A hit is cached per (id, root) until ``forget_workspace``; a miss is looked up again (IMP-304: this runs
    hundreds of times per command).
    """
    base = root or repo_root()
    key = (project_id, os.path.abspath(base))  # the absolute root: a relative one would follow chdir
    found = _FOUND.get(key)
    if found is not None:
        return found
    workspaces_dir = base / "workspaces"
    for client in _client_dirs(workspaces_dir):
        candidate = client / "projects" / project_id
        if candidate.is_dir():
            return _remember(key, candidate)
    flat = workspaces_dir / project_id
    if (flat / _LEGACY_STATE).is_file():
        return _remember(key, flat)
    if layout.ACTIVE == "legacy":
        return flat
    return workspace_path_for(project_id, layout.DEFAULT_CLIENT, root)


def _remember(key: tuple[str, str], path: Path) -> Path:
    if len(_FOUND) >= _FOUND_MAX:
        _FOUND.clear()
    _FOUND[key] = path
    return path


def forget_workspace(project_id: str | None = None) -> None:
    """Drop the cached folder of ``project_id`` (under every root), or of every project when None.

    ``/init`` and ``/migrate`` call it after they create or move a workspace.
    """
    if project_id is None:
        _FOUND.clear()
        return
    for key in [key for key in _FOUND if key[0] == project_id]:
        del _FOUND[key]


def client_path(client_id: str, root: Path | None = None) -> Path:
    """``workspaces/<client>``: the folder of a client (``_own`` holds the projects with no client)."""
    return (root or repo_root()) / "workspaces" / client_id


def workspace_path_for(project_id: str, client: str, root: Path | None = None) -> Path:
    """``workspaces/<client>/projects/<pid>``: where ``/init --client`` creates a project."""
    return client_path(client, root) / "projects" / project_id


def _nested_client(path: Path, root: Path | None) -> str | None:
    """The client of a workspace folder under ``workspaces/<client>/projects/``, else None (flat)."""
    parent = path.parent
    if parent.name == "projects" and parent.parent.parent == (root or repo_root()) / "workspaces":
        return parent.parent.name
    return None


def project_client(project_id: str, root: Path | None = None) -> str:
    """The client a project belongs to: its client folder, or ``_own`` for a flat 0.5x workspace."""
    return _nested_client(workspace_path(project_id, root), root) or layout.DEFAULT_CLIENT


# B12: `--client` takes the PROJECT_ID grammar; `_own` (the default), `_template` and the client's own folder names
# (`projects`, `library`: M6) are the runtime's.
RESERVED_CLIENT_IDS = (layout.DEFAULT_CLIENT, layout.TEMPLATE_DIR, *layout.CLIENT_LAYOUT_WORDS)


class InvalidClientId(ValueError):
    """A ``--client`` that breaks the id grammar, names a reserved or non-client folder, or clashes in letter case."""


def is_valid_client_id(client_id: object) -> bool:
    """The PROJECT_ID grammar, minus the reserved names (in any letter case: Windows folders ignore it)."""
    reserved = {name.casefold() for name in RESERVED_CLIENT_IDS}
    return is_valid_project_id(client_id) and str(client_id).casefold() not in reserved


def validate_client_id(client_id: object, root: Path | None = None) -> str:
    """Return ``client_id`` if ``/init --client`` may use it, else raise ``InvalidClientId``.

    Valid means: the PROJECT_ID grammar, not a reserved name (``_own``, ``_template``, ``projects``, ``library``); ``workspaces/<client>`` is a client already or
    does not exist (a flat 0.5x project or any other folder is never turned into a client); and no other client differs
    from it only in letter case.
    """
    if not is_valid_client_id(client_id):
        raise InvalidClientId(
            f"invalid --client {client_id!r}: use 1-64 letters, digits, '_' or '-', starting with a letter or digit; "
            f"{' and '.join(RESERVED_CLIENT_IDS)} are reserved (a project with no --client goes under {layout.DEFAULT_CLIENT})"
        )
    client_id = str(client_id)
    folder = client_path(client_id, root)
    if folder.exists() and not _is_client_dir(folder):
        raise InvalidClientId(
            f"--client {client_id!r} names a folder that is not a client (a 0.5x project or another folder): "
            f"workspaces/{client_id}/; choose another --client name, or migrate that project first with /migrate {client_id}"
        )
    for other in _client_dirs((root or repo_root()) / "workspaces"):
        if other.name != client_id and other.name.casefold() == client_id.casefold():
            raise InvalidClientId(
                f"--client {client_id!r} differs only in letter case from the existing client {other.name!r}; "
                f"use {other.name!r}"
            )
    return client_id


# A drive path (C:/ or C:\) or a UNC path (//server/share); a rooted path with no
# drive (\x) is relative on Windows, as PureWindowsPath says.
_WINDOWS_ABSOLUTE_RE = re.compile(r"[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+")
_CASE_INSENSITIVE_PATHS = os.name == "nt"


def is_absolute_path(value: str) -> bool:
    """True for an absolute path in either OS's form (a Windows path read on Linux too).

    The same answer as ``PurePosixPath(v).is_absolute() or PureWindowsPath(v).is_absolute()``,
    without building two path objects: it runs for every stored path (IMP-304).
    """
    return value.startswith("/") or _WINDOWS_ABSOLUTE_RE.match(value) is not None


@lru_cache(maxsize=256)
def _workspace_forms(base: str) -> tuple[str, ...]:
    """Every form of the workspace folder ``base`` to strip, longest first.

    IMP-304: resolving the folder is a filesystem call; doing it per stored path
    made path conversion a third of a whole flow on Windows. It is done once per
    workspace folder and process.
    """
    forms = {base}
    with suppress(OSError):
        forms.add(Path(base).resolve().as_posix())
    return tuple(sorted(forms, key=len, reverse=True))


def _roots(project_id: str, root: Path | None) -> tuple[str, tuple[str, ...]]:
    """The workspace folder as written, and every form of it to strip, longest first."""
    base = workspace_path(project_id, root).as_posix()
    return base, _workspace_forms(base)


@lru_cache(maxsize=256)
def _prefix_re(project_id: str, ignore_case: bool) -> re.Pattern[str]:
    """``workspaces/<pid>/`` (flat 0.5x) or ``workspaces/<client>/projects/<pid>/`` (H29a)."""
    pattern = r"workspaces/(?:[^/]+/projects/)?" + re.escape(project_id) + "/"
    return re.compile(pattern, re.IGNORECASE if ignore_case else 0)


_LIBRARY_FILE_RE = re.compile(rf"^.*/(workspaces/[^/]+/{layout.CLIENT_LAYOUT_WORDS[1]}/.+)$", re.IGNORECASE)


def _strip_prefix(text: str, head: str) -> str | None:
    start = text[: len(head)]
    if start == head or (_CASE_INSENSITIVE_PATHS and start.casefold() == head.casefold()):
        return text[len(head):]
    return None


def workspace_relative(project_id: str, value: object, root: Path | None = None) -> str:
    """IMP-301: ``value`` as a posix path relative to the workspace, when it lies inside it.

    A path written by another copy of the same workspace (moved or cloned: an
    absolute path with a ``workspaces/<id>/`` segment, or one relative to the repo
    root) maps too. Anything else comes back unchanged, in posix form.
    """
    text = str(value or "").replace("\\", "/")
    if not text:
        return text
    if not is_absolute_path(text):
        text = text[2:] if text.startswith("./") else text
        # a citation from the repo root, in either layout (H29a)
        match = _prefix_re(project_id, False).match(text) if text.startswith("workspaces/") else None
        return text[match.end():] if match else text
    for form in _roots(project_id, root)[1]:
        relative = _strip_prefix(text, form + "/")
        if relative is not None:
            return relative or "."
        if _strip_prefix(text, form) == "":
            return "."
    # The last segment wins: a release mirror nests `workspaces/<id>/` inside the workspace.
    matches = [match for match in _prefix_re(project_id, True).finditer(text)
               if match.start() and text[match.start() - 1] == "/"]
    if matches:
        return text[matches[-1].end():]
    library = _LIBRARY_FILE_RE.match(text)  # R-b (spec §6): a library file is cited from the repo root, wherever the repo is
    return library.group(1) if library else text


def workspace_absolute(project_id: str, value: object, root: Path | None = None) -> str:
    """The posix path ``value`` names, read against the workspace's current folder (IMP-304)."""
    relative = workspace_relative(project_id, value, root)
    if is_absolute_path(relative):
        return relative
    if layout.is_library_key(relative):  # R-b: `workspaces/<client>/library/...` is a repo path, not the workspace's
        return ((root or Path.cwd()) / relative).as_posix()
    base = _roots(project_id, root)[0]
    return base if relative in ("", ".") else f"{base}/{relative}"


def workspace_citation(project_id: str, value: object, root: Path | None = None) -> str:
    """IMP-308: how an artifact cites a path: ``workspaces/<id>/<relative>``, from the repo root.

    The same text wherever the workspace lives, and openable from the repo root, where
    agents and people work. A path outside the workspace is kept as it is.
    """
    relative = workspace_relative(project_id, value, root)
    if not relative or is_absolute_path(relative):
        return relative
    client = _nested_client(workspace_path(project_id, root), root)
    base = f"workspaces/{client}/projects/{project_id}" if client else f"workspaces/{project_id}"
    return base if relative == "." else f"{base}/{relative}"


def resolve_in_workspace(project_id: str, value: object, root: Path | None = None) -> Path:
    """IMP-301: the path ``value`` names, read against the workspace's current folder."""
    return Path(workspace_absolute(project_id, value, root))


def state_path(project_id: str, root: Path | None = None) -> Path:
    return layout.artifact_path(workspace_path(project_id, root), "state")


def derived_state_path(project_id: str, root: Path | None = None) -> Path:
    """IMP-300: the regenerable part of the state (counts, metrics, roll-ups)."""
    return layout.artifact_path(workspace_path(project_id, root), "derived_state")


def command_log_path(project_id: str, root: Path | None = None) -> Path:
    """IMP-300: one JSON line per command, append-only."""
    return layout.artifact_path(workspace_path(project_id, root), "command_log")


def graph_path(project_id: str, root: Path | None = None) -> Path:
    return layout.artifact_path(workspace_path(project_id, root), "graph")


def config_path(project_id: str, root: Path | None = None) -> Path:
    return layout.artifact_path(workspace_path(project_id, root), "config")


def memory_path(project_id: str, root: Path | None = None) -> Path:
    return layout.artifact_path(workspace_path(project_id, root), "memory_json")


def source_manifest_path(project_id: str, root: Path | None = None) -> Path:
    return layout.artifact_path(workspace_path(project_id, root), "source_manifest")
