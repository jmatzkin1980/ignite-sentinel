"""IMP-250a: governed source registry, F-NN rows inside the source manifest (`layout.rel("source_manifest")`).

The manifest already kept one record per path with its sha256. This module adds a
row per *source content* on top of it, so the same document delivered under two
paths is one source:

- **Registry.** Every source that enters through `/ingest`, `/sync` or
  `/resolve-gaps` gets an `F-NN` row. The counter never restarts, even when a row
  is retired. Sentinel's own copies of the source attach to the same row.
- **Novelty by hash or by missing row, never by date.** A path never seen whose
  content matches an existing row is that row again, not a new source. A known
  path whose content changed is a new row, recorded as a *candidate* new version
  of the previous one. The registry never decides that the newest version governs:
  a person confirms it with `/sources --superseded-by` or `--current`.
- **Row lifecycle.** A row opens when its command starts and closes when the cross
  finishes. A row left open means a cross that never finished, and `/status`
  reports it.
- **Validity.** current / superseded ("corrects F-NN") / retired (a dead source,
  with its replacement) / expired by a cut-off date, optionally only for one topic.

The source log (`layout.rel("source_log")`) is the human render of the rows. It is regenerated on
every write and is never edited by hand.
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any, Collection

from .core import layout
from .core.io import write_text
from .core.time import utc_now
from .core.words import display_role, normalize_role  # noqa: F401  (H29-10)

SOURCE_ID_RE = re.compile(r"^F-(\d{2,})$")
# R-b (spec §6): the client library keeps its rows in the same module under the prefix `L` (`id_prefix` in its manifest);
# a project manifest has no `id_prefix` and keeps `F`.
LIBRARY_ID_RE = re.compile(r"^L-(\d{2,})$")
DEFAULT_ID_PREFIX = "F"
_ID_RES = {DEFAULT_ID_PREFIX: SOURCE_ID_RE, "L": LIBRARY_ID_RE}
# Commands whose `source` argument is information entering the project.
REGISTERING_STATUSES = {"initial_ingested", "change_ingested", "synced", "gap_resolved", "harvested", "crossed", "role_loaded"}  # IMP-262: a code harvest
# Sentinel's verbatim copies of a registered source (redacted, so the hash may differ).
COPY_STATUSES = {"raw_copy", "change_copy", "gap_response_copy"}
VALIDITY_VALUES = ("current", "superseded", "retired", "expired")
LIFECYCLE_VALUES = ("open", "closed")
# IMP-400: the role a source plays in a change (brownfield path). Rows of the project path
# never carry one; the harvest is Sentinel's reading and has no role.
SOURCE_ROLES = ("pedido", "linea_de_base", "plan_previo", "diseno_nuevo")
# H29a (spec §3.6): a row whose role came from the kind folder of a change (`request` -> pedido, `design` ->
# diseno_nuevo) carries `role_origin: folder`; a role declared with `--role` overrides it without a refusal.
ROLE_FROM_FOLDER = "folder"


def declared_role_files(project_id: str, base: Path) -> dict[str, str]:
    """The files (relative to the project) of sources that play a role in a change, and the role: a declared role (or
    the default role of a change's kind folder), or `pedido` for the request `/ingest --change` registered.

    v2 files every source by kind (a baseline sits in `1_sources/technology`), so a folder no longer tells a baseline
    from technology context: the role does (ruling R17). The project's own request (`/ingest` without `--change`) plays
    no change role: dropped in `1_sources/request/` and ingested in place, it is still the Product context it was.
    """
    from .sources import load_source_manifest

    out: dict[str, str] = {}
    for row in load_source_manifest(project_id).get("registry", []):
        events = row.get("events") or []
        change_request = bool(events) and events[0].get("via") == "change_ingested"
        role = None if is_harvested(row) else (row.get("role") or ("pedido" if change_request else None))
        if not role:
            continue
        for relative in row_workspace_paths(project_id, row):
            out[relative] = str(role)
    return out


def row_workspace_paths(project_id: str, row: dict[str, Any]) -> list[str]:
    """The row's paths and copies that lie inside the project's workspace, relative to it (`1_sources/request/a.md`);
    a path outside the workspace (an outside original) is left out."""
    from .core.paths import workspace_relative

    found: list[str] = []
    for value in [*(row.get("paths") or []), *(row.get("copies") or [])]:
        text = str(value).replace("\\", "/")
        relative = workspace_relative(project_id, text)
        if relative != text and relative not in found:
            found.append(relative)
    return found


class SourceRegistryError(ValueError):
    """A `/sources` request that would leave the registry inconsistent."""


def role_is_declared(row: dict[str, Any]) -> bool:
    return bool(row.get("role"))


def is_harvested(row: dict[str, Any]) -> bool:
    """Una lectura de Sentinel: harvest o cruce. Nunca es una fuente con rol."""
    return any(event.get("via") in ("harvested", "crossed") for event in row.get("events") or [])


# spec §3.4 (SC-14): the cross-reads and the harvest are Sentinel readings, not evidence. `/sources`, `/status` and the
# source log list them in their own group, never next to the client's evidence. The heading is the group's fixed name.
READINGS_HEADING = "Sentinel readings"
EVIDENCE_HEADING = "Client evidence"
_GROUP_NOTES = {
    "es": {
        "client_evidence": "Lo que entregó el cliente o el equipo: las fuentes que se citan como evidencia.",
        "sentinel_readings": "Lecturas de Sentinel (cruces y harvest): tienen su F-NN, pero no son evidencia del cliente.",
    },
    "en": {
        "client_evidence": "What the client or the team handed over: the sources cited as evidence.",
        "sentinel_readings": "Readings by Sentinel (cross-reads and the harvest): they keep their F-NN, but are not client evidence.",
    },
}


def source_groups(manifest: dict[str, Any], language: str = "en") -> dict[str, dict[str, Any]]:
    """The F-NN ids in two groups (spec §3.4): `client_evidence` and `sentinel_readings` (rows `via: crossed|harvested`)."""
    notes = _GROUP_NOTES["es" if language == "es" else "en"]
    rows = ensure_registry(manifest).get("registry", [])
    return {
        "client_evidence": {"heading": EVIDENCE_HEADING, "note": notes["client_evidence"],
                            "ids": [str(row["id"]) for row in rows if not is_harvested(row)]},
        "sentinel_readings": readings_group([str(row["id"]) for row in rows if is_harvested(row)], language),
    }


def readings_group(ids: list[str], language: str = "en") -> dict[str, Any]:
    """The `sentinel_readings` group (heading, note, ids): one shape for `/sources`, `/status` and `/status --change`."""
    return {"heading": READINGS_HEADING, "note": _GROUP_NOTES["es" if language == "es" else "en"]["sentinel_readings"],
            "ids": list(ids)}


def harvest_role_message(name: str, language: str) -> str:
    if language == "es":
        return f"{name} es una lectura de Sentinel, no una fuente: no se carga con rol."
    return f"{name} is a reading by Sentinel, not a source: it is not loaded with a role."


def row_role(row: dict[str, Any]) -> str | None:
    """The declared role (or the default role of the change kind folder it was registered in), else `pedido` for an
    ingested request; None otherwise. The kind alone implies no role (spec §3.5: kind and role are orthogonal).

    A harvested row has no role, even if one was declared on it (IMP-400 final review).
    """
    if is_harvested(row):
        return None
    if row.get("role"):
        return str(row["role"])
    events = row.get("events") or []
    if events and events[0].get("via") in ("change_ingested", "initial_ingested"):
        return "pedido"
    return None


def set_role(row: dict[str, Any], role: str, language: str = "en") -> None:
    role = normalize_role(role)  # H29-10: the English word is accepted, the canonical key is stored
    if role not in SOURCE_ROLES:
        raise SourceRegistryError(
            f"rol desconocido: {role}; roles válidos: {', '.join(SOURCE_ROLES)}" if language == "es"
            else f"unknown role: {role}; valid roles: {', '.join(SOURCE_ROLES)}"
        )
    if is_harvested(row):
        raise SourceRegistryError(harvest_role_message(str(row.get("id") or "?"), language))
    row["role"] = role
    row.pop("role_origin", None)  # declared now: no longer the folder's default


def role_is_from_folder(row: dict[str, Any]) -> bool:
    """The row's role is only the default of the change kind folder it was registered in (spec §3.6)."""
    return row.get("role_origin") == ROLE_FROM_FOLDER


RELIABILITY_VALUES = ("documental", "codigo", "mixta")


def set_reliability(row: dict[str, Any], reliability: str) -> None:
    """H27 inc 7a: how far a baseline source was checked against the code. `codigo` is the default: no key."""
    if reliability == "codigo":
        row.pop("reliability", None)
    else:
        row["reliability"] = reliability


def set_derived(row: dict[str, Any], origin_id: str) -> None:
    """H27 inc 7a: `row` is a readable copy derived from the source `origin_id` (a prototype with no visible text)."""
    row["derived_from"] = origin_id


def source_kind(key: str) -> str:
    """The kind a path declares by its folder (spec §3.2): `1_sources/<kind>/` of the project or a change, `unsorted`
    at the root of `1_sources/` or in an unknown subfolder, `external` outside `1_sources/`. Read once, when the row
    opens (`open_row`); the row keeps it and never re-derives it from the path."""
    return layout.kind_for_path(key) or "external"


def folder_role(key: str) -> str | None:
    """The default role of the change kind folder `key` sits in (spec §3.6: `request` -> pedido, `design` ->
    diseno_nuevo), or None: a project-level file, and every other kind, has no role until one is declared."""
    if layout.change_for_path(key) is None:
        return None
    kind = layout.kind_for_path(key)
    spec = layout.kinds().get(kind) if kind else None
    return spec.default_role if spec is not None else None


def format_source_id(number: int, prefix: str = DEFAULT_ID_PREFIX) -> str:
    return f"{prefix}-{number:02d}"


def id_prefix(manifest: dict[str, Any]) -> str:
    """The id prefix of a manifest's rows: `F` for a project, the one it declares (`L` for a client library)."""
    return str(manifest.get("id_prefix") or DEFAULT_ID_PREFIX)


def ensure_registry(manifest: dict[str, Any]) -> dict[str, Any]:
    """Add the registry to a manifest, migrating path records written before IMP-250a.

    Each distinct content that a registering command processed becomes one closed,
    current row, in the order it was processed. Copies attach by event id.
    """
    if isinstance(manifest.get("registry"), list):
        manifest.setdefault("next_source_number", _max_number(manifest["registry"], id_prefix(manifest)) + 1)
        for row in manifest["registry"]:
            # IMP-250b: rows written before the impact matrix keep an empty one.
            row.setdefault("authority", None)
            row.setdefault("impact", [])
        return manifest
    records = manifest.setdefault("sources", {})
    rows: list[dict[str, Any]] = []
    by_hash: dict[str, dict[str, Any]] = {}
    by_event: dict[str, dict[str, Any]] = {}
    registering = sorted(
        (item for item in records.items() if item[1].get("status") in REGISTERING_STATUSES),
        key=lambda item: (str(item[1].get("last_processed_at", "")), item[0]),
    )
    for key, record in registering:
        digest = str(record.get("hash", ""))
        row = by_hash.get(digest)
        if row is None:
            row = _new_row(format_source_id(len(rows) + 1), digest, key, str(record.get("last_processed_at") or utc_now()))
            row.update(lifecycle="closed", closed_at=row["registered_at"], migrated=True, impact=[])
            rows.append(row)
            by_hash[digest] = row
        elif key not in row["paths"]:
            row["paths"].append(key)
        record["source_id"] = row["id"]
        if record.get("event_id"):
            by_event[str(record["event_id"])] = row
    for key, record in records.items():
        row = by_event.get(str(record.get("event_id"))) if record.get("status") in COPY_STATUSES else None
        if row is not None:
            row["copies"].append(key)
            record["source_id"] = row["id"]
    manifest["registry"] = rows
    manifest["next_source_number"] = len(rows) + 1
    return manifest


def _max_number(rows: list[dict[str, Any]], prefix: str = DEFAULT_ID_PREFIX) -> int:
    pattern = _ID_RES.get(prefix, SOURCE_ID_RE)
    numbers = [int(match.group(1)) for row in rows if (match := pattern.match(str(row.get("id", ""))))]
    return max(numbers, default=0)


def _new_row(source_id: str, digest: str, key: str, at: str) -> dict[str, Any]:
    row = {
        "id": source_id,
        "hash": digest,
        "kind": source_kind(key),
        "from": None,
        "registered_at": at,
        "paths": [key],
        "copies": [],
        "events": [],
        "impacted": [],
        "lifecycle": "open",
        "closed_at": None,
        "validity": "current",
        "superseded_by": None,
        "replacement": None,
        "cutoff": None,
        "topic": None,
        "reason": None,
        "pending_version_of": None,
        # IMP-250b: filled by source_routing.seed_impact when the row is first opened.
        "authority": None,
        "impact": None,
    }
    role = folder_role(key)
    if role:  # spec §3.6: "folder declares, row stores"
        row.update(role=role, role_origin=ROLE_FROM_FOLDER)
    return row


def find_row(manifest: dict[str, Any], source_id: str) -> dict[str, Any] | None:
    return next((row for row in manifest.get("registry", []) if row.get("id") == source_id), None)


PROJECT_SCOPE = "project"


def key_scope(key: object) -> str:
    """R29 (0.58.0): the scope a registry key registers in, derived from the path (never stored): `CHG-NNN` for a file
    under `4_changes/CHG-NNN/`, else the project (`PROJECT_SCOPE`), including a project-kind file a `--change` load
    copied to the project folder (ruling R28) and a library key."""
    return layout.change_for_path(str(key)) or PROJECT_SCOPE


def in_scope(row: dict[str, Any], scope: str | None) -> bool:
    """`row` belongs to `scope` when any of its `paths` is in it (a 0.57 row shared by the project and a change has a
    path in each and answers to both: it is read as it is, never rewritten). Copies and records (outside originals) do
    not count. A row with no path answers to every scope, and `scope=None` matches every row (a library manifest)."""
    if scope is None:
        return True
    scopes = {key_scope(key) for key in row.get("paths") or []}
    return not scopes or scope in scopes


def row_for_hash(manifest: dict[str, Any], digest: str, scope: str | None = None) -> dict[str, Any] | None:
    """The first row with this hash in `scope` (R29: the dedupe key is content + scope; None = any scope)."""
    return next((row for row in manifest.get("registry", []) if row.get("hash") == digest and in_scope(row, scope)), None)


def _norm_key(value: object) -> str:
    return str(value).replace("\\", "/").strip("/").casefold()


def _names(key: object, wanted: str) -> tuple[bool, bool]:
    """(exact, suffix) for one registry key against a normalized citation."""
    text = str(key).replace("\\", "/").casefold()
    return text == wanted, text.endswith("/" + wanted)


def _path_tiers(manifest: dict[str, Any], path: str, records: bool) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(rows with a key equal to `path`, rows with a key ending in `/path` and none equal), distinct, registry order."""
    wanted = _norm_key(path)
    if not wanted:
        return [], []
    registry = manifest.get("registry", [])
    exact: dict[str, dict[str, Any]] = {}
    suffix: dict[str, dict[str, Any]] = {}

    def note(row: dict[str, Any] | None, key: object) -> None:
        if row is None:
            return
        is_exact, is_suffix = _names(key, wanted)
        if is_exact:
            exact.setdefault(str(row.get("id")), row)
        elif is_suffix:
            suffix.setdefault(str(row.get("id")), row)

    for row in registry:
        for key in [*(row.get("paths") or []), *(row.get("copies") or [])]:
            note(row, key)
    for key, record in (manifest.get("sources") or {}).items() if records else ():
        if isinstance(record, dict) and record.get("source_id"):
            note(find_row(manifest, str(record["source_id"])), key)
    return ([row for row in registry if str(row.get("id")) in exact],
            [row for row in registry if str(row.get("id")) in suffix and str(row.get("id")) not in exact])


def rows_for_path(manifest: dict[str, Any], path: str, *, records: bool = True) -> list[dict[str, Any]]:
    """The distinct rows that `path` names, in registry order. A key equal to `path` is an exact match and, when any
    row has one, the only answer; otherwise the rows with a key ending in `/path` (a citation relative to the project,
    such as a 0.5x raw-sources path that `/migrate` kept as an alias). With `records` a manifest record of the row
    (the outside original a file was copied from) counts as a key too; a by_baseline citation passes False (ruling
    R1). Windows separators and letter case do not matter. Several rows is an ambiguous name (ruling R47)."""
    exact, suffix = _path_tiers(manifest, path, records)
    return exact or suffix


def row_for_path(manifest: dict[str, Any], path: str, *, records: bool = True) -> dict[str, Any] | None:
    """The row `path` names: an exact key wins (the first, in registry order, when a hand-edited file left the same key
    on its old and new row); else the one row a key ends with `/path`. A name that several rows end with is ambiguous
    and resolves to None, never to the first (ruling R47: fail closed; `rows_for_path` lists the candidates)."""
    exact, suffix = _path_tiers(manifest, path, records)
    if exact:
        return exact[0]
    return suffix[0] if len(suffix) == 1 else None


def ambiguity_message(path: str, rows: list[dict[str, Any]], language: str = "es") -> str:
    """The finding for a citation several rows answer to: it names the candidate keys, so the citation can be longer."""
    wanted = _norm_key(path)
    keys = []
    for row in rows:
        named = next((key for key in [*(row.get("paths") or []), *(row.get("copies") or [])] if any(_names(key, wanted))), None)
        # a row named only through its record (the outside original it was copied from) is listed by its id
        keys.append(str(named).replace("\\", "/") if named is not None else str(row.get("id")))
    listed = ", ".join(f"`{key}`" for key in keys)
    if language == "en":
        return f"`{path}` is ambiguous: {len(rows)} registered sources end with that name ({listed}). Cite the full path."
    return f"`{path}` es ambigua: {len(rows)} fuentes registradas terminan con ese nombre ({listed}). Citá la ruta completa."


def row_for_content(manifest: dict[str, Any], digest: str, scope: str | None = None) -> dict[str, Any] | None:
    """The row of this content in `scope`: its hash, or the hash of the outside file its redacted copy came from
    (`origin_hash`). R29: None = any scope (a library manifest)."""
    return row_for_hash(manifest, digest, scope) or next(
        (row for row in manifest.get("registry", []) if row.get("origin_hash") == digest and in_scope(row, scope)), None)


def open_row(manifest: dict[str, Any], key: str, digest: str, via: str, event_id: str | None = None,
             scope: str | None = None) -> dict[str, Any]:
    """Open the row for this content, reusing the row that already has the same hash in `scope`.

    R29 (0.58.0): a project manifest passes the scope of `key` (`key_scope`), so the same text in the project and in a
    change is two rows, each with its own role and first event; None (a library manifest) reuses any row, as before.
    A known path with different content opens a new row and records the row it may
    replace as `pending_version_of`; nothing is superseded until a person says so.
    """
    ensure_registry(manifest)
    now = utc_now()
    row = row_for_hash(manifest, digest, scope)
    if row is None:
        row = _new_row(format_source_id(int(manifest["next_source_number"]), id_prefix(manifest)), digest, key, now)
        manifest["next_source_number"] = int(manifest["next_source_number"]) + 1
        previous_id = manifest.get("sources", {}).get(key, {}).get("source_id")
        previous = find_row(manifest, str(previous_id)) if previous_id else None
        if previous is not None and previous.get("validity") == "current":
            row["pending_version_of"] = previous["id"]
        manifest["registry"].append(row)
    else:
        row["lifecycle"] = "open"
        row["closed_at"] = None
        if key not in row["paths"]:
            row["paths"].append(key)
    row["events"].append({"via": via, "event_id": event_id, "at": now})
    return row


def close_row(row: dict[str, Any], event_id: str | None = None, impacted: list[str] | None = None) -> None:
    row["lifecycle"] = "closed"
    row["closed_at"] = utc_now()
    if event_id and row["events"] and not row["events"][-1].get("event_id"):
        row["events"][-1]["event_id"] = event_id
    for node_id in impacted or []:
        if node_id not in row["impacted"]:
            row["impacted"].append(node_id)


def attach_copy(row: dict[str, Any], key: str) -> None:
    if key not in row["copies"] and key not in row["paths"]:
        row["copies"].append(key)


def attach_alias(row: dict[str, Any], key: str) -> None:
    if key not in row["paths"]:
        row["paths"].append(key)


# --- /sources: the only way a person changes a row ---------------------------------


def update_row(
    manifest: dict[str, Any],
    source_id: str,
    *,
    from_who: str | None = None,
    superseded_by: str | None = None,
    retire: bool = False,
    replacement: str | None = None,
    expire: str | None = None,
    topic: str | None = None,
    current: bool = False,
    close: bool = False,
    reason: str | None = None,
    frozen: Collection[str] | None = None,
) -> dict[str, Any]:
    """`frozen` (0.58.0): ids of rows a closed change froze; a `--retire` leaves their pending versions alone."""
    ensure_registry(manifest)
    row = find_row(manifest, source_id)
    if row is None:
        raise SourceRegistryError(f"Unknown source row: {source_id}")
    validity_changes = [bool(superseded_by), retire, bool(expire), current]
    if sum(validity_changes) > 1:
        raise SourceRegistryError("Pass only one of --superseded-by, --retire, --expire or --current.")
    if replacement and not retire:
        raise SourceRegistryError("--replacement only applies with --retire.")
    if topic and not expire:
        raise SourceRegistryError("--topic only applies with --expire.")
    if from_who is not None:
        row["from"] = from_who.strip() or None
    if superseded_by:
        newer = _existing_other(manifest, row, superseded_by)
        if _supersedes_chain(manifest, newer, row["id"]):
            raise SourceRegistryError(f"{superseded_by} is already superseded by {row['id']}; that would be a cycle.")
        _set_validity(row, "superseded", reason=reason, superseded_by=newer["id"])
        if newer.get("pending_version_of") == row["id"]:
            newer["pending_version_of"] = None
    elif retire:
        if not (reason or "").strip():
            raise SourceRegistryError("--retire needs --reason: say why the source is dead.")
        if replacement:
            _existing_other(manifest, row, replacement)
        _set_validity(row, "retired", reason=reason, replacement=replacement)
        _clear_pending_versions(manifest, row["id"], frozen)
    elif expire:
        try:
            date.fromisoformat(expire)
        except ValueError as exc:
            raise SourceRegistryError(f"--expire needs an ISO date (YYYY-MM-DD), got {expire!r}.") from exc
        _set_validity(row, "expired", reason=reason, cutoff=expire, topic=(topic or "").strip() or None)
    elif current:
        _set_validity(row, "current", reason=reason)
        row["pending_version_of"] = None
    if close:
        row["lifecycle"] = "closed"
        row["closed_at"] = utc_now()
        if reason and not any(validity_changes):
            row["reason"] = reason
    return row


def _existing_other(manifest: dict[str, Any], row: dict[str, Any], other_id: str) -> dict[str, Any]:
    other = find_row(manifest, other_id)
    if other is None:
        raise SourceRegistryError(f"Unknown source row: {other_id}")
    if other["id"] == row["id"]:
        raise SourceRegistryError(f"{row['id']} cannot point at itself.")
    return other


def _supersedes_chain(manifest: dict[str, Any], start: dict[str, Any], target_id: str) -> bool:
    seen: set[str] = set()
    current: dict[str, Any] | None = start
    while current is not None and current.get("superseded_by") and current["id"] not in seen:
        seen.add(current["id"])
        if current["superseded_by"] == target_id:
            return True
        current = find_row(manifest, str(current["superseded_by"]))
    return False


def _set_validity(row: dict[str, Any], validity: str, **fields: Any) -> None:
    """Set the row's validity and record when, as a `validity:<value>` event.

    0.53.0: memory reads that event as the `invalid_at` of a retired or superseded
    source (`memory.source_status_marks`), so the time survives a `--full` rebuild.
    """
    row.update(validity=validity, superseded_by=None, replacement=None, cutoff=None, topic=None)
    row.update({key: value for key, value in fields.items() if value is not None})
    row.setdefault("events", []).append({"via": f"validity:{validity}", "at": utc_now()})


def _clear_pending_versions(manifest: dict[str, Any], source_id: str, frozen: Collection[str] | None = None) -> None:
    skip = {str(item) for item in frozen or ()}
    for other in manifest.get("registry", []):
        if other.get("pending_version_of") == source_id and str(other.get("id")) not in skip:
            other["pending_version_of"] = None


# --- findings ---------------------------------------------------------------------


def registry_summary(manifest: dict[str, Any]) -> dict[str, Any]:
    rows = ensure_registry(manifest).get("registry", [])
    by_validity = {value: 0 for value in VALIDITY_VALUES}
    for row in rows:
        by_validity[str(row.get("validity", "current"))] = by_validity.get(str(row.get("validity", "current")), 0) + 1
    return {
        "rows": len(rows),
        "open": [row["id"] for row in rows if row.get("lifecycle") == "open"],
        "unconfirmed_versions": [
            {"id": row["id"], "version_of": row["pending_version_of"]} for row in rows if row.get("pending_version_of")
        ],
        "by_validity": by_validity,
        "impact_pending": {
            row["id"]: pending
            for row in rows
            if (pending := sum(1 for cell in row.get("impact") or [] if cell.get("state") == "pending"))
        },
    }


def change_unconfirmed_versions(manifest: dict[str, Any], source_ids: Collection[str]) -> list[dict[str, str]]:
    """H27 inc 6a: the unconfirmed versions (same summary as the project's) where the new row or the old one is the change's."""
    wanted = {str(i) for i in source_ids}
    return [
        {"id": str(item["id"]), "version_of": str(item["version_of"])}
        for item in registry_summary(manifest)["unconfirmed_versions"]
        if item["id"] in wanted or item["version_of"] in wanted
    ]


def registry_warnings(summary: dict[str, Any]) -> list[str]:
    warnings: list[str] = []
    if summary["open"]:
        warnings.append(
            f"Source rows still open, their cross never finished: {', '.join(summary['open'])}. "
            "Re-run the command or close them with /sources --close."
        )
    for item in summary["unconfirmed_versions"]:
        warnings.append(
            f"{item['id']} is a new version of {item['version_of']} (same path, new content). "
            f"Confirm which one governs: /sources --id {item['version_of']} --superseded-by {item['id']}, "
            f"or /sources --id {item['id']} --current."
        )
    return warnings


def row_validity(manifest: dict[str, Any], key: str, on: str | None = None, topic: str | None = None) -> str | None:
    """Validity of the row behind a path. IMP-258 uses it to flag a cited dead source."""
    record = ensure_registry(manifest).get("sources", {}).get(key) or {}
    row = find_row(manifest, str(record.get("source_id"))) if record.get("source_id") else None
    if row is None:
        return None
    if row.get("validity") == "expired":
        applies = not row.get("topic") or (topic or "").strip().lower() == str(row["topic"]).lower()
        if not applies or (on and str(row.get("cutoff")) > on):
            return "current"
    return str(row.get("validity"))


# --- render -------------------------------------------------------------------------

_COPY = {
    "en": {
        "title": "# Source log - {project}",
        "intro": (
            "GENERATED artifact: the human render of the F-NN rows in `" + layout.rel("source_manifest") + "`. "
            "Change rows only through `/sources`, never by hand. A row opens when its command starts "
            "and closes when the cross finishes; novelty is decided by content hash, never by date."
        ),
        "empty": "_No sources registered yet._",
        "headers": ("ID", "Registered", "Kind", "From", "sha256", "Paths", "Lifecycle", "Validity", "Notes"),
        "lifecycle": {"open": "open", "closed": "closed"},
        "validity": {"current": "current", "superseded": "superseded", "retired": "retired", "expired": "expired"},
        "corrected_by": "corrected by {id}",
        "replaced_by": "replaced by {id}",
        "cutoff": "expired on {date}",
        "topic": "topic: {topic}",
        "candidate": "candidate new version of {id}, not confirmed",
        "rerun": "re-run of {id}",
        "copies": "copies: {n}",
        "authority": "authority: {authority}",
        "role": "role: {role}",
        "derived": "derived from {id}",
        "cells": "impact cells pending: {n}",
        "missing": "original no longer present",
        "unknown": "unknown",
        "readings": "## " + READINGS_HEADING,
        "readings_intro": _GROUP_NOTES["en"]["sentinel_readings"],
    },
    "es": {
        "title": "# Registro de fuentes - {project}",
        "intro": (
            "Artefacto GENERADO: render humano de las filas F-NN de `" + layout.rel("source_manifest") + "`. "
            "Las filas se cambian solo con `/sources`, nunca a mano. Una fila se abre cuando arranca su "
            "comando y se cierra cuando termina el cruce; la novedad se decide por hash del contenido, nunca por fecha."
        ),
        "empty": "_Todavía no hay fuentes registradas._",
        "headers": ("ID", "Registrada", "Tipo", "De quién", "sha256", "Rutas", "Ciclo", "Vigencia", "Notas"),
        "lifecycle": {"open": "abierta", "closed": "cerrada"},
        "validity": {"current": "vigente", "superseded": "superada", "retired": "retirada", "expired": "vencida"},
        "corrected_by": "la corrige {id}",
        "replaced_by": "reemplazo: {id}",
        "cutoff": "vencida el {date}",
        "topic": "tema: {topic}",
        "candidate": "posible versión nueva de {id}, sin confirmar",
        "rerun": "nueva corrida de {id}",
        "copies": "copias: {n}",
        "authority": "autoridad: {authority}",
        "role": "rol: {role}",
        "derived": "derivado de {id}",
        "cells": "celdas de impacto pendientes: {n}",
        "missing": "el original ya no está",
        "unknown": "sin dato",
        "readings": "## Lecturas de Sentinel (" + READINGS_HEADING + ")",
        "readings_intro": _GROUP_NOTES["es"]["sentinel_readings"],
    },
}


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ") if value not in (None, "") else "—"


def render_source_log(project_id: str, manifest: dict[str, Any], language: str = "en", root: Path | None = None) -> str:
    copy = _COPY["es" if language == "es" else "en"]
    rows = ensure_registry(manifest).get("registry", [])
    lines = [copy["title"].format(project=project_id), "", copy["intro"], ""]
    if not rows:
        return "\n".join(lines + [copy["empty"], ""])
    base = root or Path.cwd()
    evidence = [row for row in rows if not is_harvested(row)]
    readings = [row for row in rows if is_harvested(row)]
    if evidence:
        lines += _log_table(evidence, copy, base)
    if readings:  # spec §3.4: Sentinel's readings in their own table, never next to the client's evidence
        lines += ([""] if evidence else []) + [copy["readings"], "", copy["readings_intro"], ""] + _log_table(readings, copy, base)
    return "\n".join(lines) + "\n"


def _log_table(rows: list[dict[str, Any]], copy: dict[str, Any], base: Path) -> list[str]:
    lines = ["| " + " | ".join(copy["headers"]) + " |", "|" + "---|" * len(copy["headers"])]
    for row in rows:
        notes: list[str] = []
        if row.get("superseded_by"):
            notes.append(copy["corrected_by"].format(id=row["superseded_by"]))
        if row.get("replacement"):
            notes.append(copy["replaced_by"].format(id=row["replacement"]))
        if row.get("cutoff"):
            notes.append(copy["cutoff"].format(date=row["cutoff"]))
        if row.get("topic"):
            notes.append(copy["topic"].format(topic=row["topic"]))
        if row.get("pending_version_of"):
            notes.append(copy["candidate"].format(id=row["pending_version_of"]))
        if row.get("rerun_of"):
            notes.append(copy["rerun"].format(id=row["rerun_of"]))
        if row.get("copies"):
            notes.append(copy["copies"].format(n=len(row["copies"])))
        if role_is_declared(row):
            notes.append(copy["role"].format(role=row["role"]))
        if row.get("derived_from"):
            notes.append(copy["derived"].format(id=row["derived_from"]))
        if row.get("authority"):
            notes.append(copy["authority"].format(authority=row["authority"]))
        pending = sum(1 for cell in row.get("impact") or [] if cell.get("state") == "pending")
        if pending:
            notes.append(copy["cells"].format(n=pending))
        if row.get("paths") and not any((base / path).exists() or Path(path).exists() for path in row["paths"]):
            notes.append(copy["missing"])
        if row.get("reason"):
            notes.append(str(row["reason"]))
        cells = (
            row["id"],
            str(row.get("registered_at", ""))[:10],
            row.get("kind"),
            row.get("from") or copy["unknown"],
            f"`{str(row.get('hash', ''))[:12]}`",
            "<br>".join(f"`{display_source_path(path)}`" for path in row.get("paths", [])),
            copy["lifecycle"].get(str(row.get("lifecycle")), row.get("lifecycle")),
            copy["validity"].get(str(row.get("validity")), row.get("validity")),
            "; ".join(notes),
        )
        lines.append("| " + " | ".join(_cell(value) for value in cells) + " |")
    return lines


_ABSOLUTE = re.compile(r"^(?:[A-Za-z]:)?[/\\]")


def display_source_path(path: object) -> str:
    """IMP-435 (B-08): how a deliverable shows a source path. A source inside the working folder keeps its relative key;
    one outside it (stored absolute) shows only its file name, so no machine path or user name travels in a deliverable.
    The key itself (`source_manifest.json`, `paths`) does not change. H29a: a file registered in `1_sources/` (the copy
    of an outside file is now the row's path) shows its file name too, as the outside file did; its F-NN tells it apart."""
    text = str(path)
    if layout.is_under_sources(text):
        return text.replace("\\", "/").rsplit("/", 1)[-1]
    return text.replace("\\", "/").rsplit("/", 1)[-1] if _ABSOLUTE.match(text) else text


def write_source_log(project_id: str, manifest: dict[str, Any], path: Path, language: str = "en") -> None:
    write_text(path, render_source_log(project_id, manifest, language))


def mark_pending_version(manifest: dict[str, Any], row: dict[str, Any], previous_id: str) -> None:
    """H27 inc 6a: `row` may be a new version of `previous_id`; a candidate already marked keeps its mark."""
    if row.get("pending_version_of") or str(row.get("id")) == str(previous_id):
        return
    row["pending_version_of"] = str(previous_id)
