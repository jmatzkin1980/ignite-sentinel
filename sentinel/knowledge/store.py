"""H29b R2: the rebuildable ``kb_pieces`` LanceDB table over the pieces ledger.

The JSON ledger (``kb_pieces_json``) is the authority; this table is a derived index that lives next to
``ba_memory`` in the broker's LanceDB directory (``<memory dir>/lance``, the connection ``ContextBroker`` opens).
It is overwritten wholesale whenever the ledger content changes (the ledger fingerprint is kept in
``kb_pieces_table_json``, a rebuildable file next to the memory index), never merged.

Lance here is only a **prefilter**: ``candidates`` answers which ledger rows pass the scalar filters (status, kind,
lens, certainty, origin, change); ``search`` then scores them with the one Python scoring path it uses for the JSON
fallback, so both backends return identical results. Every failure of Lance degrades to the JSON path with a reason
(``last_degraded``); it never raises into a command.

Reused from ``memory``: ``memory_path`` (the broker's directory), ``lancedb_table_names`` / ``lancedb_literal`` (the
broker's Lance helpers), ``detect_embedder`` (the broker's embedder, hash fallback) and ``_pyarrow``.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from ..core import layout
from ..core.io import read_json, write_json
from ..core.paths import memory_path, workspace_path
from .. import memory
from . import pieces

TABLE_NAME = "kb_pieces"
SCHEMA_VERSION = 1
# Why the last Lance attempt fell back to JSON (process-wide, informational; "" when it did not).
last_degraded = ""


def lance_dir(project_id: str) -> Path:
    """The directory the project's ``ContextBroker`` opens as its LanceDB connection."""
    return memory_path(project_id).parent / "lance"


def lance_available() -> bool:
    """LanceDB importable and not switched off by ``SENTINEL_MEMORY_BACKEND=json``."""
    if os.environ.get("SENTINEL_MEMORY_BACKEND", "").strip().lower() == "json":
        return False
    try:
        import importlib.util

        return importlib.util.find_spec("lancedb") is not None
    except (ImportError, ValueError):
        return False


def _meta_path(project_id: str) -> Path:
    return layout.artifact_path(workspace_path(project_id), "kb_pieces_table_json")


def ledger_fingerprint(payload: dict[str, Any], embedder_version: str) -> str:
    """Hash of the live rows (not the history) and of the embedder that vectorized them."""
    blob = json.dumps([SCHEMA_VERSION, embedder_version, payload.get("pieces", [])], ensure_ascii=False,
                      sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:20]


def _quotes(row: dict[str, Any]) -> list[str]:
    return [str(c.get("quote")) for c in row.get("citations", []) if c.get("quote")]


def table_rows(payload: dict[str, Any], project_id: str, embed: Any) -> list[dict[str, Any]]:
    """One table row per live ledger row (current, contradicted, superseded, pending); history stays JSON-only."""
    from .search import document_text

    out: list[dict[str, Any]] = []
    for row in payload.get("pieces", []):
        scope = row.get("scope") or {}
        sources = [str(c["source_id"]) for c in row.get("citations", []) if c.get("source_id")]
        out.append({
            "piece_id": row["piece_id"], "kind": row["kind"], "lens": row["lens"], "status": row["status"],
            "certainty": row["certainty"], "origin": row.get("origin") or "", "project_id": project_id,
            "change_id": scope.get("change_id") or "", "client_id": scope.get("client_id") or "",
            "entity_keys": [str(k) for k in row.get("entity_keys", [])],
            "source_ids": sorted(set(sources)),
            "link_targets": [str(link.get("target")) for link in row.get("links", []) if link.get("target")],
            "valid_from": row.get("valid_from") or "", "valid_to": row.get("valid_to") or "",
            "recorded_at": row.get("recorded_at") or "", "retracted_at": row.get("retracted_at") or "",
            "title": row.get("title") or "", "narrative": row.get("narrative") or "",
            "quote_text": " ".join(_quotes(row)), "text": document_text(row),
            "attrs_json": json.dumps(row.get("attrs") or {}, ensure_ascii=False, sort_keys=True),
            "vector": [float(v) for v in embed(document_text(row))],
        })
    return out


def table_schema(dimensions: int) -> Any:
    pa = memory._pyarrow()
    strings = ("piece_id", "kind", "lens", "status", "certainty", "origin", "project_id", "change_id", "client_id",
               "valid_from", "valid_to", "recorded_at", "retracted_at", "title", "narrative", "quote_text", "text",
               "attrs_json")
    fields = [pa.field(name, pa.string()) for name in strings]
    fields += [pa.field(name, pa.list_(pa.string())) for name in ("entity_keys", "source_ids", "link_targets")]
    fields.append(pa.field("vector", pa.list_(pa.float32(), dimensions)))
    return pa.schema(fields)


def _connect(project_id: str) -> Any:
    os.environ.setdefault("LANCEDB_LOG", "error")
    try:
        import lancedb  # type: ignore
    except ImportError as exc:
        raise RuntimeError(f"lancedb unavailable: {exc}") from exc
    directory = lance_dir(project_id)
    directory.mkdir(parents=True, exist_ok=True)
    return lancedb.connect(str(directory))


def _degrade(reason: str) -> None:
    global last_degraded
    last_degraded = reason


def table_is_current(project_id: str) -> bool:
    """Read-only: Lance usable and the table holds exactly the ledger as it stands (fingerprint and table present)."""
    _degrade("")
    if not lance_available():
        return False
    try:
        embedder = memory.detect_embedder()
        fingerprint = ledger_fingerprint(pieces.load_ledger(project_id), embedder.status.version)
        meta = read_json(_meta_path(project_id), {}) or {}
        return meta.get("fingerprint") == fingerprint and TABLE_NAME in memory.lancedb_table_names(_connect(project_id))
    except Exception as exc:  # noqa: BLE001
        _degrade(f"{type(exc).__name__}: {exc}")
        return False


def sync_table(project_id: str) -> str:
    """Rebuild the ``kb_pieces`` table from the ledger when its content changed; the backend name.

    ``"lancedb"`` when the table now matches the ledger, else ``"json"`` (Lance missing, switched off, or failed:
    the reason is in ``last_degraded``). Idempotent: a table whose stored fingerprint equals the ledger's is kept."""
    _degrade("")
    if not lance_available():
        return "json"  # not a degradation: Lance is absent or switched off
    try:
        payload = pieces.load_ledger(project_id)
        embedder = memory.detect_embedder()
        fingerprint = ledger_fingerprint(payload, embedder.status.version)
        db = _connect(project_id)
        meta = read_json(_meta_path(project_id), {}) or {}
        if meta.get("fingerprint") == fingerprint and TABLE_NAME in memory.lancedb_table_names(db):
            return "lancedb"
        rows = table_rows(payload, project_id, embedder.embed)
        schema = table_schema(embedder.status.dimensions)
        if rows:
            db.create_table(TABLE_NAME, data=rows, schema=schema, mode="overwrite")
        else:
            db.create_table(TABLE_NAME, schema=schema, mode="overwrite")
        write_json(_meta_path(project_id), {"table": TABLE_NAME, "fingerprint": fingerprint, "rows": len(rows),
                                            "embedder": embedder.status.version, "schema_version": SCHEMA_VERSION})
        return "lancedb"
    except Exception as exc:  # noqa: BLE001 - the table is a rebuildable index; JSON is always there
        _degrade(f"{type(exc).__name__}: {exc}")
        return "json"


def _where(q: Any) -> str | None:
    """The scalar prefilter of a query; a superset of what ``search`` keeps (Python decides)."""
    def one(column: str, values: tuple[str, ...] | list[str]) -> str:
        quoted = ", ".join(f"'{memory.lancedb_literal(str(v))}'" for v in values)
        return f"{column} IN ({quoted})"

    clauses: list[str] = []
    if q.statuses:
        clauses.append(one("status", list(q.statuses)))
    if q.kinds:
        clauses.append(one("kind", list(q.kinds)))
    if q.lenses:
        clauses.append(one("lens", list(q.lenses)))
    if q.certainty:
        clauses.append(one("certainty", [q.certainty]))
    if q.origin:
        clauses.append(one("origin", [q.origin]))
    if q.change_id:
        clauses.append(one("change_id", [q.change_id]))
    return " AND ".join(clauses) or None


def candidates(project_id: str, q: Any) -> list[dict[str, Any]] | None:
    """The ledger rows that pass the query's scalar filters in the Lance table (``piece_id``, ``status``, ``kind``);
    ``None`` when Lance is unavailable, the table is missing or stale, or it fails (the caller scans JSON). Never writes."""
    if not table_is_current(project_id):
        return None  # reads never write: only refresh/reindex rebuild the table; the JSON scan answers identically
    try:
        table = _connect(project_id).open_table(TABLE_NAME)
        total = table.count_rows()
        if not total:
            return []
        query = table.search()
        where = _where(q)
        if where:
            query = query.where(where, prefilter=True)
        return [{"piece_id": r["piece_id"], "status": r["status"], "kind": r["kind"]}
                for r in query.select(["piece_id", "status", "kind"]).limit(total).to_list()]
    except Exception as exc:  # noqa: BLE001
        _degrade(f"{type(exc).__name__}: {exc}")
        return None
