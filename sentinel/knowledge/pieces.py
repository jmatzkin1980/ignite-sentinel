"""H29b R2: the typed pieces ledger (``kb_pieces_json``), versioned and append-only.

A piece is one governed statement with a stable content-derived id (``<kind>:<key>``), typed
attributes from the registry and verbatim citations. The ledger keeps one row per ``piece_id`` in
``pieces`` and every retired version in ``history``: a changed statement moves the old row to
``history`` (``retracted_at``) and writes version n+1, a statement nobody states any more turns
``superseded`` and stays queryable. Nothing is ever deleted, and ``recorded_at`` never moves while a
piece is unchanged, so a refresh with identical inputs writes the same bytes.

This file is a sibling of the KLU ledger (``knowledge_state_json``), which it never touches: the KLU
units are imported as pieces (``klu_id`` back-link) by ``backfill.from_klu``. The ledger is the authority
of the pieces; memory (LanceDB/JSON) is only a rebuildable index over it.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any

from ..core import layout
from ..core.io import read_json, write_json_if_changed
from ..core.paths import workspace_path
from . import registry

KEY_LIMIT = 80
CITATION_FIELDS = ("source_id", "path", "line_start", "line_end", "quote", "match", "role", "kind")
# What a refresh updates in place while the statement itself (its fingerprint) is the same: where it is
# cited and how it is linked, never what it says.
_DESCRIPTIVE = ("title", "citations", "links", "entity_keys", "aliases", "klu_id", "scope", "valid_from", "valid_to")


def sha8(text: str) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()[:8]


def canonical_key(text: str) -> str:
    """NFKC, casefolded, accents folded, every run of non-alphanumerics one ``_``; at most 80 characters."""
    folded = unicodedata.normalize("NFKC", str(text or "")).casefold()
    folded = "".join(ch for ch in unicodedata.normalize("NFD", folded) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "_", folded).strip("_")[:KEY_LIMIT].strip("_")


def _under_cache(path: object) -> bool:
    """Unredacted originals live in ``.sentinel/cache/originals``: no piece ever cites a path in the cache."""
    return f"/{layout.CACHE}/".casefold() in "/" + str(path or "").replace("\\", "/").casefold().lstrip("/")


def _citation(raw: dict[str, Any]) -> dict[str, Any] | None:
    cite = {name: raw.get(name) for name in CITATION_FIELDS}
    if cite["path"] is not None:
        cite["path"] = str(cite["path"]).replace("\\", "/")
        if _under_cache(cite["path"]):
            return None
    if cite["quote"] is not None:
        cite["quote"] = " ".join(str(cite["quote"]).split())
    return cite


def fingerprint(kind: str, attrs: dict[str, Any], citations: list[dict[str, Any]], narrative: str) -> str:
    quotes = sorted(str(c.get("quote") or "") for c in citations)
    blob = json.dumps([kind, sorted((k, attrs[k]) for k in attrs), quotes, narrative],
                      ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def make_piece(
    *,
    kind: str,
    key: str,
    title: str,
    narrative: str,
    citations: list[dict[str, Any]],
    certainty: str,
    scope: dict[str, Any],
    attrs: dict[str, Any] | None = None,
    links: list[dict[str, Any]] | None = None,
    entity_keys: list[str] | None = None,
    aliases: list[str] | None = None,
    klu_id: str | None = None,
    valid_from: str | None = None,
    valid_to: str | None = None,
) -> dict[str, Any]:
    """One deterministic piece (origin ``deterministic``, status ``current``), validated against the registry."""
    spec = registry.KINDS.get(kind)
    if spec is None:
        raise ValueError(f"unknown piece kind {kind!r}; expected one of {sorted(registry.KINDS)}")
    if certainty not in registry.CERTAINTIES:
        raise ValueError(f"unknown certainty {certainty!r}; expected one of {list(registry.CERTAINTIES)}")
    given = {name: value for name, value in (attrs or {}).items() if value is not None}
    unknown = sorted(set(given) - set(spec["attrs"]))
    if unknown:
        raise ValueError(f"piece kind {kind!r} has no attribute {unknown}; allowed: {list(spec['attrs'])}")
    kept = [c for c in (_citation(dict(raw)) for raw in citations or []) if c is not None]
    if certainty == "confirmed" and not any(c.get("source_id") for c in kept):
        certainty = "inferred"  # "confirmed" means anchored: no surviving citation with a source id, no confirmation
    narrative = " ".join(str(narrative or "").split())
    return {
        "piece_id": f"{kind}:{key}",
        "kind": kind,
        "lens": spec["lens"],
        "title": " ".join(str(title or "").split()),
        "narrative": narrative,
        "attrs": given,
        "citations": kept,
        "certainty": certainty,
        "origin": "deterministic",
        "scope": {"project_id": scope.get("project_id"), "change_id": scope.get("change_id"),
                  "client_id": scope.get("client_id")},
        "status": "current",
        "status_reason": None,
        "valid_from": valid_from,
        "valid_to": valid_to,
        "recorded_at": None,
        "retracted_at": None,
        "version": 1,
        "supersedes": [],
        "superseded_by": None,
        "invalidated_by": None,
        "links": [dict(link) for link in links or []],
        "entity_keys": list(entity_keys or []),
        "aliases": list(aliases or []),
        "klu_id": klu_id,
        "fingerprint": fingerprint(kind, given, kept, narrative),
    }


def empty_ledger(project_id: str) -> dict[str, Any]:
    return _payload(project_id, [], [])


def _summary(rows: list[dict[str, Any]], history: list[dict[str, Any]]) -> dict[str, Any]:
    by_kind: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for row in rows:
        by_kind[row["kind"]] = by_kind.get(row["kind"], 0) + 1
        by_status[row["status"]] = by_status.get(row["status"], 0) + 1
    return {"total": len(rows), "history": len(history), "by_kind": dict(sorted(by_kind.items())),
            "by_status": dict(sorted(by_status.items()))}


def _payload(project_id: str, rows: list[dict[str, Any]], history: list[dict[str, Any]]) -> dict[str, Any]:
    rows = sorted(rows, key=lambda r: r["piece_id"])
    history = sorted(history, key=lambda r: (r["piece_id"], int(r.get("version") or 0)))
    return {"project_id": project_id, "artifact": "knowledge_pieces", "version": 1,
            "kinds_version": registry.KINDS_VERSION, "pieces": rows, "history": history,
            "summary": _summary(rows, history)}


def _dedupe(emitted: list[dict[str, Any]], old: dict[str, dict[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """One piece per id. Two statements with the same id and different fingerprints both stay: the second
    (by sorted fingerprint) takes ``#<sha8 of its fingerprint>``; identical duplicates collapse. A variant whose
    fingerprint equals the previous row under the bare id keeps the bare id, whatever its sort position."""
    by_id: dict[str, dict[str, dict[str, Any]]] = {}
    for piece in emitted:
        by_id.setdefault(piece["piece_id"], {}).setdefault(piece["fingerprint"], piece)
    out: dict[str, dict[str, Any]] = {}
    for piece_id, variants in by_id.items():
        kept = (old or {}).get(piece_id, {}).get("fingerprint")
        order = sorted(variants, key=lambda f: (f != kept, f))
        for position, fingerprint_ in enumerate(order):
            piece = dict(variants[fingerprint_])
            if position:
                piece["piece_id"] = f"{piece_id}#{sha8(fingerprint_)}"
            out[piece["piece_id"]] = piece
    return out


def _same_statement(previous: dict[str, Any], piece: dict[str, Any]) -> bool:
    return previous.get("fingerprint") == piece["fingerprint"] and previous.get("certainty") == piece["certainty"]


def _retired(row: dict[str, Any], now: str) -> dict[str, Any]:
    return {**row, "retracted_at": row.get("retracted_at") or now}


def merge_pieces(previous: dict[str, Any], emitted: list[dict[str, Any]], now: str,
                 reasons: dict[str, str] | None = None) -> dict[str, Any]:
    """The ledger after one refresh: pure, ``now`` injected, inputs untouched.

    - same statement: the row stays (``recorded_at`` and ``version`` do not move; only where it is cited and
      how it is linked refresh);
    - changed statement: the old row goes to ``history`` (``retracted_at``, ``superseded_by``), the new one is
      ``version + 1``, ``supersedes`` names the old version;
    - a ``current`` row nobody emits any more turns ``superseded`` (reason from ``reasons``, else
      ``no_longer_stated``), stays in ``pieces`` and gets ``retracted_at``;
    - an emitted piece that is already ``superseded`` (its source was retired) flips in place.
    """
    project_id = str(previous.get("project_id") or "")
    reasons = reasons or {}
    old = {row["piece_id"]: dict(row) for row in previous.get("pieces", []) if isinstance(row, dict)}
    history = [dict(row) for row in previous.get("history", []) if isinstance(row, dict)]
    current = _dedupe(emitted, old)
    rows: dict[str, dict[str, Any]] = {}
    for piece_id, piece in current.items():
        prior = old.get(piece_id)
        piece = {**piece, "piece_id": piece_id}
        gone = piece["status"] == "superseded"
        if prior is None:
            rows[piece_id] = {**piece, "recorded_at": now, "retracted_at": now if gone else None, "version": 1}
        elif _same_statement(prior, piece) and (prior["status"] == "superseded") == gone:
            row = {**prior, **{name: piece[name] for name in _DESCRIPTIVE}}
            if gone:
                row["status_reason"] = piece["status_reason"]
            rows[piece_id] = row
        elif _same_statement(prior, piece) and prior["status"] != "superseded" and gone:
            rows[piece_id] = {**prior, **{name: piece[name] for name in _DESCRIPTIVE}, "status": "superseded",
                              "status_reason": piece["status_reason"], "retracted_at": now}
        else:
            version = int(prior.get("version") or 1)
            history.append({**_retired(prior, now), "superseded_by": f"{piece_id}@v{version + 1}"})
            rows[piece_id] = {**piece, "recorded_at": now, "retracted_at": now if gone else None,
                              "version": version + 1, "supersedes": [f"{piece_id}@v{version}"]}
    for piece_id, prior in old.items():
        if piece_id in rows:
            continue
        if prior.get("status") == "superseded":
            rows[piece_id] = prior
        else:
            rows[piece_id] = {**prior, "status": "superseded",
                              "status_reason": reasons.get(piece_id) or "no_longer_stated", "retracted_at": now}
    return _payload(project_id, list(rows.values()), history)


def _path(project_id: str):
    return layout.artifact_path(workspace_path(project_id), "kb_pieces_json")


def load_ledger(project_id: str) -> dict[str, Any]:
    """The stored ledger, or an empty one when the project has none (a 0.56 workspace)."""
    data = read_json(_path(project_id), None)
    if not isinstance(data, dict) or data.get("artifact") != "knowledge_pieces":
        return empty_ledger(project_id)
    data.setdefault("pieces", [])
    data.setdefault("history", [])
    return data


def save_ledger(project_id: str, payload: dict[str, Any]) -> bool:
    """Write the ledger; False (file untouched) when it already holds these bytes."""
    return write_json_if_changed(_path(project_id), payload)


def as_of(payload: dict[str, Any], timestamp: str) -> list[dict[str, Any]]:
    """The rows (live and history) that were held at ``timestamp``: recorded by then and not yet retracted.

    Timestamps are the ledger's UTC ISO-8601 strings (``utc_now``): fixed width and one offset, so a
    lexicographic comparison is a chronological one (same rule as ``ledger._current_as_of``)."""
    ts = str(timestamp or "").strip()
    if not ts:
        return []
    rows = [*payload.get("pieces", []), *payload.get("history", [])]
    held = [row for row in rows
            if row.get("recorded_at") and str(row["recorded_at"]) <= ts
            and (row.get("retracted_at") is None or str(row["retracted_at"]) > ts)]
    # A row that turned ``superseded`` in place after ``ts`` was ``current`` at ``ts``: show it as it stood then.
    return [{**row, "status": "current", "status_reason": None, "retracted_at": None}
            if row.get("status") == "superseded" and row.get("retracted_at") else row for row in held]


def history_of(payload: dict[str, Any], piece_id: str) -> list[dict[str, Any]]:
    """Every version of a piece, oldest to newest; ``superseded_by`` and ``status_reason`` give the chain."""
    rows = [row for row in [*payload.get("history", []), *payload.get("pieces", [])] if row.get("piece_id") == piece_id]
    return sorted(rows, key=lambda row: int(row.get("version") or 0))
