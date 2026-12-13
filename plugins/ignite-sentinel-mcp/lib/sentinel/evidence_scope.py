"""What an evidence or grounding walk must never read as evidence (spec §3.4, rulings R31/R35/R36).

- The registered cross-reads (`2_work/crosses/`) and their report (`2_work/crosses.md`), of the project and of each
  change: a cross-read is a Sentinel reading, not evidence, and the report renders the agent's claim text.
- The gap registers (`2_work/gaps.md`, project and change): a gap is a question, never evidence (a GAP-CON question
  quotes the cross claim it came from).

The walks that use it: `/compose` and `/refine-backlog` evidence, the decisions grounding and the assumptions grounding.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .core import layout


@dataclass(frozen=True)
class NonEvidence:
    folders: tuple[Path, ...]
    files: frozenset[Path]

    def covers(self, path: Path) -> bool:
        return path in self.files or any(folder in path.parents for folder in self.folders)


def non_evidence(base: Path) -> NonEvidence:
    from .change_requirements import known_change_ids
    from .crosses import reading_dirs

    changes = known_change_ids(base)
    files = {layout.artifact_path(base, "crosses_report"), layout.artifact_path(base, "gaps")}
    for change_id in changes:
        files |= {layout.artifact_path(base, "crosses_report_change", change=change_id),
                  layout.artifact_path(base, "gaps", change=change_id)}
    return NonEvidence(tuple(reading_dirs(base)), frozenset(files))


# --- the client library (R-b, spec §6): what a linked row puts in scope -----------------------------------------------
#
# A project row with a `link` stands on a file of its client's library. That file is evidence for THIS project only,
# and only while it is the file the link pinned: a library file the project did not link is out of scope (the same as
# an unregistered file), and a linked file whose bytes no longer match `link.sha256` (a hand edit) is stale: a
# candidate new version, never evidence, until the BA confirms it. Every check fails closed.

LINK_PINNED, LINK_STALE, LINK_MISSING, LINK_FOREIGN = "pinned", "stale", "missing", "foreign"


def _project_client(base: Path) -> str | None:
    from .core.paths import project_client

    try:
        return project_client(Path(base).name)
    except Exception:  # noqa: BLE001 - a workspace that names no client has no library
        return None


def linked_file(base: Path, row: dict) -> Path | None:
    """The library file the `link` of `row` names, only when it lies in `library/1_sources/` of the project's own
    client (resolved: a junction out of it does not count). None for a row with no link, another client's link, or
    a path outside the library's sources (a cached original included)."""
    import os

    link = row.get("link")
    if not isinstance(link, dict) or not link.get("path"):
        return None
    client = _project_client(base)
    if client is None or link.get("client_id") != client:
        return None
    key = str(link["path"])
    found = Path(key) if Path(key).is_absolute() else Path.cwd() / key
    folder = layout.library_sources_dir(client)
    try:
        Path(os.path.realpath(found)).relative_to(Path(os.path.realpath(folder)))
    except ValueError:
        return None
    return found if found.is_file() else None


def link_state(base: Path, row: dict) -> str | None:
    """None for a row with no link; else `pinned` (the file is the one the link hashed), `stale` (it changed),
    `missing` (no file) or `foreign` (the link does not lead to a file of this project's client library)."""
    from .core.hashing import file_content_hash

    link = row.get("link")
    if not isinstance(link, dict):
        return None
    found = linked_file(base, row)
    if found is None:
        client = _project_client(base)
        folder_ok = client is not None and link.get("client_id") == client
        return LINK_MISSING if folder_ok and _names_library_file(client, link) else LINK_FOREIGN
    return LINK_PINNED if file_content_hash(found) == str(link.get("sha256") or "") else LINK_STALE


def _names_library_file(client: str | None, link: dict) -> bool:
    import os

    if client is None:
        return False
    key = str(link.get("path") or "")
    found = Path(key) if Path(key).is_absolute() else Path.cwd() / key
    try:
        Path(os.path.realpath(found)).relative_to(Path(os.path.realpath(layout.library_sources_dir(client))))
        return True
    except ValueError:
        return False


def stale_link_message(row: dict, language: str = "en") -> str:
    """The finding of a citation or a grounding walk that meets a linked file that is not the pinned one."""
    link = row.get("link") or {}
    if language == "es":
        return (f"{row.get('id')} está vinculada a {link.get('library_id')}, pero el archivo de la biblioteca ya no es el que se "
                "fijó por hash (edición a mano): es una versión candidata y no se lee como evidencia hasta confirmarla "
                "(restaurá el archivo o /library CLIENTE --version " f"{link.get('library_id')} ARCHIVO)")
    return (f"{row.get('id')} is linked to {link.get('library_id')}, but the library file is no longer the one pinned by hash "
            "(a hand edit): it is a candidate version and is not read as evidence until confirmed "
            f"(restore the file or /library CLIENT --version {link.get('library_id')} PATH)")


def linked_rows(manifest: dict) -> list[dict]:
    """The current rows of a project manifest that follow a library row."""
    return [row for row in manifest.get("registry") or []
            if isinstance(row, dict) and isinstance(row.get("link"), dict) and row.get("validity", "current") == "current"]


def linked_evidence_files(base: Path) -> list[Path]:
    """The library files of the project's current linked rows that are still the pinned ones: what an evidence walk adds
    to `1_sources/`. A stale, missing or foreign link adds nothing."""
    from .core.io import read_json

    manifest = read_json(layout.artifact_path(base, "source_manifest"), {})
    found: list[Path] = []
    for row in linked_rows(manifest if isinstance(manifest, dict) else {}):
        if link_state(base, row) == LINK_PINNED:
            path = linked_file(base, row)
            if path is not None and path not in found:
                found.append(path)
    return found
