"""H29b R2: search over the pieces ledger, with an evidence flag the agent must obey.

One scoring path for both backends. The candidate set is the ledger rows that pass the query's filters; with
LanceDB the ``kb_pieces`` table prefilters the scalar columns (``store.candidates``), without it the ledger is
scanned, and the same Python function below scores whatever remains, so a hit list is identical on both. Filters
that need the history (``as_of``, ``include_history``) are always applied in Python over the ledger rows: the
table holds only the live rows.

Reused from ``memory``: the lexical tokenizer and ``lexical_text`` (paths a document cites are not evidence),
``cosine`` over token counts, the broker's embedder (``detect_embedder``, hash fallback) with ``embedding_cosine``,
and ``reciprocal_rank`` to fuse the lexical and the embedding ranking.

The flag ``evidence`` is deterministic: ``none`` when no hit shares a non-stopword token with the query (the agent
must register a gap or ``[PENDING INPUT]``, never answer), ``present`` when the top hit covers at least
strictly more than ``PRESENT_MIN_COVERAGE`` of the query's content words with at least ``PRESENT_MIN_SHARED`` shared
words (the best coverage among the hits), else ``weak``.
"""
from __future__ import annotations

import unicodedata
from collections import Counter
from dataclasses import dataclass, replace
from typing import Any

from .. import memory
from . import pieces, registry, store

DEFAULT_STATUSES = ("current", "contradicted")
ALL_STATUSES = registry.STATUSES
# R-11: calibrated on the KB golden items (tests/fixtures/kb_golden/compras/golden.json `kb_items`).
PRESENT_MIN_COVERAGE = 0.5  # coverage must be strictly above it ...
PRESENT_MIN_SHARED = 2  # ... and the best hit shares at least this many content words (a 1-word query is at most weak)
# A semantic (model) embedder may relate words a query does not share; below this cosine it is noise.
SEMANTIC_MIN_COSINE = 0.55
BOOST_CONFIRMED = 0.05
BOOST_ENTITY = 0.10
SNIPPET_CHARS = 160
STEM_CHARS = 6
EMBED_CACHE_LIMIT = 20000
STOPWORDS = frozenset("""
a an and are as at be but by can do does for from has have how i if in into is it its of on or that the their them
then there these this to was were what when where which who whom why will with would you your about all any been being
more not only than too very
al algo ante con como cual cuales cuando cuanto cuantos de del desde donde el ella ellas ellos en entre es esa ese eso
esta estan este esto fue ha han hay la las le les lo los mas me mi muy no nos o para pero por porque que quien quienes
se sea ser si sin sobre son su sus te tiene tienen tu un una uno unos unas y ya
""".split())

_EMBEDDINGS: dict[tuple[str, str], list[float]] = {}


@dataclass(frozen=True)
class KBQuery:
    """A KB search. ``statuses`` defaults to current + contradicted; naming ``("superseded",)`` returns superseded
    pieces without ``include_history``. ``include_history`` adds the replaced versions and widens the *default*
    statuses to all four; explicitly given ``statuses`` are kept as given."""

    query: str
    kinds: tuple[str, ...] = ()
    lenses: tuple[str, ...] = ()
    statuses: tuple[str, ...] = DEFAULT_STATUSES
    certainty: str = ""
    origin: str = ""
    entity: str = ""
    change_id: str = ""
    source_id: str = ""
    as_of: str = ""
    include_history: bool = False
    limit: int = 10
    response_format: str = "concise"


# --- text ------------------------------------------------------------------------------------------


def _fold(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch))


def _stem(token: str) -> str:
    """Prefix stem: ``rechazado`` / ``rechazada``, ``aprobación`` / ``aprobaciones``, ``proveedor`` / ``proveedores``
    meet, in Spanish and English, without a per-language stemmer (the broker's FTS recipe keeps ``stem=False``)."""
    return token[:STEM_CHARS] if len(token) > STEM_CHARS else token


def content_tokens(text: object) -> list[str]:
    """Memory's lexical tokens, accents folded, stopwords (ES + EN) dropped, prefix-stemmed."""
    folded = (_fold(tok) for tok in memory.tokenize(memory.lexical_text(str(text or ""))))
    return [_stem(t) for t in folded if t not in STOPWORDS]


def document_text(row: dict[str, Any]) -> str:
    """What a piece says, in one string: title, narrative, attributes, names and the quotes it cites."""
    parts = [row.get("title"), row.get("narrative")]
    parts += [value for value in (row.get("attrs") or {}).values() if isinstance(value, (str, int, float))]
    parts += [*row.get("aliases", []), *row.get("entity_keys", [])]
    parts += [c.get("quote") for c in row.get("citations", [])]
    return " ".join(str(p) for p in parts if p not in (None, ""))


def _embed(embedder: Any, text: str) -> list[float]:
    key = (embedder.status.version, text)
    found = _EMBEDDINGS.get(key)
    if found is None:
        if len(_EMBEDDINGS) >= EMBED_CACHE_LIMIT:
            _EMBEDDINGS.clear()
        found = _EMBEDDINGS[key] = embedder.embed(text)
    return found


def _keys(row: dict[str, Any]) -> set[str]:
    """Canonical names a piece answers to: entity keys, aliases, title and a term's canonical form."""
    names = [*row.get("entity_keys", []), *row.get("aliases", []), row.get("title"), (row.get("attrs") or {}).get("canonical")]
    return {pieces.canonical_key(n) for n in names if n}


def _entity_in_query(keys: set[str], query_key: str) -> bool:
    """An exact name of the piece appears in the query as whole underscore-delimited tokens."""
    padded = f"_{query_key}_"
    return any(key and f"_{key}_" in padded for key in keys)


# --- candidates ------------------------------------------------------------------------------------


def _view(row: dict[str, Any], *, history: bool) -> dict[str, Any]:
    """A row as a candidate: a history version is a replaced one, whatever status it carried when it was current."""
    return {**row, "status": "superseded", "_history": True} if history else {**row, "_history": False}


def _rows(project_id: str, q: KBQuery, ledger: dict[str, Any]) -> list[dict[str, Any]]:
    if q.as_of:
        return [_view(r, history=False) for r in pieces.as_of(ledger, q.as_of)]
    rows = [_view(r, history=False) for r in ledger.get("pieces", [])]
    if q.include_history:
        rows += [_view(r, history=True) for r in ledger.get("history", [])]
    return rows


def _passes(row: dict[str, Any], q: KBQuery, statuses: tuple[str, ...], entity: str) -> bool:
    scope = row.get("scope") or {}
    if row["status"] not in statuses:
        return False
    if q.kinds and row["kind"] not in q.kinds:
        return False
    if q.lenses and row["lens"] not in q.lenses:
        return False
    if q.certainty and row["certainty"] != q.certainty:
        return False
    if q.origin and row["origin"] != q.origin:
        return False
    if q.change_id and scope.get("change_id") != q.change_id:
        return False
    if q.source_id and q.source_id not in {c.get("source_id") for c in row.get("citations", [])}:
        return False
    return not entity or entity in _keys(row)


def _filtered(project_id: str, q: KBQuery, ledger: dict[str, Any], backend: str | None) -> tuple[list[dict[str, Any]], str]:
    statuses = tuple(q.statuses or DEFAULT_STATUSES)
    if q.include_history and statuses == DEFAULT_STATUSES:
        statuses = ALL_STATUSES
    entity = pieces.canonical_key(q.entity) if q.entity else ""
    rows = _rows(project_id, q, ledger)
    used = "json"
    if backend != "json" and not q.as_of and not q.include_history:
        found = store.candidates(project_id, replace(q, statuses=statuses))
        if found is not None:
            keep = {c["piece_id"] for c in found}
            rows = [r for r in rows if r["piece_id"] in keep]
            used = "lancedb"
    return [r for r in rows if _passes(r, q, statuses, entity)], used


# --- scoring ---------------------------------------------------------------------------------------


def hit_is_present(coverage: float, shared: int) -> bool:
    """The R-11 bar for one hit (strictly above the coverage floor, at least the shared-word minimum)."""
    return coverage > PRESENT_MIN_COVERAGE and shared >= PRESENT_MIN_SHARED


def _hit(project_id: str, row: dict[str, Any], score: float, why: str, detailed: bool) -> dict[str, Any]:
    piece_id = row["piece_id"]
    hit: dict[str, Any] = {
        "piece_id": piece_id, "title": row["title"], "kind": row["kind"], "status": row["status"],
        "certainty": row["certainty"], "score": score, "version": row.get("version"),
        "snippet": snippet(row), "why_retrieved": why,
        "resource_link": {"type": "resource_link", "uri": f"sentinel://{project_id}/piece/{_uri_id(piece_id)}",
                          "name": row["title"] or piece_id, "mimeType": "application/json"},
    }
    if row.get("superseded_by"):
        hit["superseded_by"] = row["superseded_by"]
    gap = gap_of(row)
    if gap:
        hit["gap_id"] = gap
    if detailed:
        hit.update({name: row.get(name) for name in ("narrative", "attrs", "citations", "links", "scope", "recorded_at",
                                                     "retracted_at", "valid_from", "valid_to")})
    return hit


def _uri_id(piece_id: str) -> str:
    """The piece id as a URI path segment: ``#`` (a collision suffix), ``%``, ``?`` and spaces escaped."""
    return "".join({"%": "%25", "#": "%23", "?": "%3F", " ": "%20", "/": "%2F"}.get(ch, ch) for ch in piece_id)


def snippet(row: dict[str, Any]) -> str:
    """``F-NN:a-b «quote»`` of the first citation (the place and the words), else the narrative.
    A ``normalized`` citation is not a verbatim quote: it renders ``F-NN ≈ text`` with no guillemets."""
    for cite in row.get("citations", []):
        quote_text = " ".join(str(cite.get("quote") or "").split())
        if not quote_text:
            continue
        where = str(cite.get("source_id") or cite.get("path") or "")
        first, last = cite.get("line_start"), cite.get("line_end")
        if where and first:
            where += f":{first}" + (f"-{last}" if last and last != first else "")
        if cite.get("match") == "normalized":
            return f"{where} ≈ {quote_text[:SNIPPET_CHARS]}".strip()
        return f"{where} «{quote_text[:SNIPPET_CHARS]}»".strip()
    return f"«{str(row.get('narrative') or row.get('title') or '')[:SNIPPET_CHARS]}»"


def gap_of(row: dict[str, Any]) -> str | None:
    """The open gap a contradicted piece points to (``contradicts`` link, else ``invalidated_by``)."""
    if row.get("status") != "contradicted":
        return None
    for link in row.get("links", []):
        if link.get("rel") == "contradicts" and str(link.get("target", "")).startswith("GAP-"):
            return str(link["target"])
    invalidated = str(row.get("invalidated_by") or "")
    return invalidated if invalidated.startswith("GAP-") else None


def search(project_id: str, q: KBQuery, *, backend: str | None = None) -> dict[str, Any]:
    """Hits for ``q`` plus ``evidence`` (none/weak/present) and ``coverage`` (hits per requested kind).

    ``backend``: ``None`` uses LanceDB as prefilter when it is available, ``"json"`` forces the ledger scan.
    The ``backend`` of the result is the one that produced the candidates; hits do not depend on it."""
    ledger = pieces.load_ledger(project_id)
    rows, used = _filtered(project_id, q, ledger, backend)
    query_tokens = content_tokens(q.query)
    wanted = set(query_tokens)
    query_key = pieces.canonical_key(q.query)
    embedder = memory.detect_embedder()
    query_embedding = embedder.embed(q.query)
    query_counts = Counter(query_tokens)
    scored: list[dict[str, Any]] = []
    for row in rows:
        text = document_text(row)
        tokens = content_tokens(text)
        shared = sorted(wanted & set(tokens))
        coverage = len(shared) / len(wanted) if wanted else 0.0
        similarity = memory.embedding_cosine(query_embedding, _embed(embedder, text)) if wanted else 0.0
        semantic = embedder.status.semantic and similarity >= SEMANTIC_MIN_COSINE
        if not shared and not semantic:
            continue
        scored.append({"row": row, "shared": shared, "coverage": coverage, "embedding": similarity,
                       "lexical": max(coverage, memory.cosine(query_counts, Counter(tokens))),
                       "entity": _entity_in_query(_keys(row), query_key)})
    lexical_rank = {id(s): n for n, s in enumerate(sorted(scored, key=lambda s: (-s["lexical"], s["row"]["piece_id"])), 1)}
    embedding_rank = {id(s): n for n, s in enumerate(sorted(scored, key=lambda s: (-s["embedding"], s["row"]["piece_id"])), 1)}
    ceiling = 2 * memory.reciprocal_rank(1)
    for s in scored:
        fused = memory.reciprocal_rank(lexical_rank[id(s)]) + memory.reciprocal_rank(embedding_rank[id(s)])
        s["score"] = round(fused / ceiling + (BOOST_CONFIRMED if s["row"]["certainty"] == "confirmed" else 0.0)
                           + (BOOST_ENTITY if s["entity"] else 0.0), 6)
        notes = [f"lexical {len(s['shared'])}/{len(wanted)} ({', '.join(s['shared'])})" if s["shared"] else "semantic only",
                 f"embedding rank {embedding_rank[id(s)]}"]
        if s["entity"]:
            notes.append("exact entity match")
        if s["row"]["certainty"] == "confirmed":
            notes.append("confirmed")
        if s["row"]["status"] == "superseded" and s["row"].get("status_reason"):
            notes.append(f"superseded: {s['row']['status_reason']}")
        s["why"] = "; ".join(notes)
    scored.sort(key=lambda s: (-s["score"], s["row"]["piece_id"], -int(s["row"].get("version") or 0)))
    if not scored or not any(s["shared"] for s in scored):
        evidence = "none"
    else:
        best = max(scored, key=lambda s: (s["coverage"], len(s["shared"])))
        evidence = "present" if hit_is_present(best["coverage"], len(best["shared"])) else "weak"
    top = scored[: int(q.limit)] if int(q.limit) > 0 else scored  # limit 0 = no limit (the guide: "0 lists all")
    detailed = q.response_format == "detailed"
    hits = [_hit(project_id, s["row"], s["score"], s["why"], detailed) for s in top]
    if detailed:
        for hit, s in zip(hits, top):
            hit["match"] = {"coverage": round(s["coverage"], 6), "shared": len(s["shared"])}
    coverage = {kind: 0 for kind in q.kinds}
    for hit in hits:
        coverage[hit["kind"]] = coverage.get(hit["kind"], 0) + 1
    result: dict[str, Any] = {"evidence": evidence, "coverage": coverage, "backend": used, "hits": hits}
    if backend != "json" and used == "json" and store.last_degraded and store.lance_available():
        result["degraded_reason"] = store.last_degraded
    return result


# --- one piece ---------------------------------------------------------------------------------------


def get_piece(project_id: str, piece_id: str, *, as_of: str = "", expand: int = 0,
              skip_superseded: bool = False) -> dict[str, Any] | None:
    """The piece (as of a time when given) and its neighbours up to ``expand`` (<= 2) hops: the pieces its
    ``links`` point to and the pieces that are ``part_of`` it (a screen's components). With ``skip_superseded`` the
    walk never enters a superseded piece, so nothing is reached through one (a hop-2 piece behind it is not a
    neighbour)."""
    ledger = pieces.load_ledger(project_id)
    rows = pieces.as_of(ledger, as_of) if as_of else list(ledger.get("pieces", []))
    by_id = {r["piece_id"]: r for r in rows}
    row = by_id.get(piece_id)
    if row is None:
        return None
    parts: dict[str, list[str]] = {}
    for other in rows:
        for link in other.get("links", []):
            if link.get("rel") == "part_of" and link.get("target"):
                parts.setdefault(str(link["target"]), []).append(other["piece_id"])
    seen = {piece_id}
    frontier = [piece_id]
    neighbors: list[dict[str, Any]] = []
    for hops in range(1, min(max(int(expand), 0), 2) + 1):
        following: list[str] = []
        for current in frontier:
            edges = [(str(link["target"]), str(link.get("rel"))) for link in by_id[current].get("links", [])
                     if link.get("target") in by_id]
            edges += [(child, "part_of") for child in parts.get(current, [])]
            for target, rel in sorted(set(edges)):
                if target in seen or (skip_superseded and by_id[target].get("status") == "superseded"):
                    continue
                seen.add(target)
                following.append(target)
                neighbors.append({"piece_id": target, "rel": rel, "hops": hops})
        frontier = following
    return {"piece": row, "neighbors": neighbors}


def piece_history(project_id: str, piece_id: str) -> list[dict[str, Any]]:
    """Every version of a piece, oldest first (``superseded_by`` / ``status_reason`` give the chain)."""
    return pieces.history_of(pieces.load_ledger(project_id), piece_id)
