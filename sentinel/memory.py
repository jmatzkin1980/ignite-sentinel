from __future__ import annotations

import math
import re
import json
import os
import sys
from hashlib import blake2b, sha256
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator

from .core import layout
from .core.paths import source_manifest_path, workspace_absolute, workspace_citation, workspace_relative
from .workspace import memory_path, read_json, write_json, workspace_path


TOKEN_RE = re.compile(r"\w+", re.UNICODE)
RU_ID_RE = re.compile(r"RU-\d{3}")
VECTOR_DIMENSIONS = 128
# v2 (IMP-122): chunks carry a deterministic situational context prefix used only for
# embedding/FTS indexing; the cited content and read_plan anchors are unchanged.
# v3 (0.53.0, KB-02): a block longer than max_chars is split on line boundaries (a
# longer line at whitespace), so no chunk outgrows max_chars (pretty JSON included).
CHUNKING_VERSION = "heading-table:v3"
# IMP-123: deterministic, network-free second-stage re-score over the merged
# shortlist. Weights recency (iteration, then indexed_at) and domain coverage so
# fresh, on-domain context outranks stale context with equivalent vocabulary.
# Bounded so the re-score breaks near-ties without overriding strong relevance
# signals; an optional neural reranker stays off by default and is never required.
RECENCY_WEIGHT = 0.15
COVERAGE_WEIGHT = 0.05
DEFAULT_MODEL2VEC_MODEL = "minishlab/potion-multilingual-128M"
DEFAULT_SENTENCE_TRANSFORMERS_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


# H29a (spec §8): the memory domain and item type of a source come from its row's kind through the kind registry
# (`templates/source_routing.json`), never from its folder; a role is metadata on the chunk, it changes no domain.
def context_kind_spec(kind: str | None) -> tuple[str, str]:
    """`(item_type, domain)` of a kind; an unknown kind (or none) is `unsorted`'s."""
    kinds = layout.kinds()
    spec = kinds.get(str(kind or "")) or kinds[layout.UNSORTED]
    return spec.item_type, spec.domain


# H29a (spec §8): what every chunk says about where it came from. `client_id` is the project's client (the D1
# `scope.client_id` stays the sharing scope, null until the KB library); `linked` is a library source (always False
# in R-a: the library comes with R-b).
PROVENANCE_KEYS = ("source_id", "kind", "role", "change_id", "client_id", "linked")


def project_client_id(project_id: str) -> str:
    """The client of the project (`_own` when it has none, or when its workspace is not there yet)."""
    from .core.paths import project_client

    try:
        return project_client(project_id)
    except Exception:  # noqa: BLE001 - a broker of a project with no workspace (a unit test) keeps the default
        return layout.DEFAULT_CLIENT


INDEXABLE_SUFFIXES = {".md", ".txt", ".html", ".htm"}
# IMP-336: graph nodes whose file is a copy of client material (the /ingest raw copy,
# a /sync or /resolve-gaps change copy); memory indexes them behind the injection shield.
CLIENT_SOURCE_NODE_TYPES = {"raw_input", "change"}
# IMP-126: artifact types that make up the episodic/temporal timeline — changes,
# their impact/metabolism trail, and client/domain interactions. The timeline is
# derived read-only from indexed chunks; it never duplicates the graph.
# H29a (spec §8): the interactions are the item types of the `answers`, `meetings` and `conversations` kinds.
EPISODIC_ARTIFACT_TYPES = {
    "change",
    "impact_report",
    "gap_resolution_report",
    "metabolism_log",
    *(context_kind_spec(kind)[0] for kind in ("answers", "meetings", "conversations")),
}
RETRIEVE_ORDERS = ("relevance", "recency")
# H29b R2: artifact types of the typed knowledge pieces rendered into memory (`kb_term`, `kb_decision`...).
KB_ARTIFACT_PREFIX = "kb_"
# 0.57.0 (BA ruling "only in workflows"): the /retrieve workflows whose results include the rendered pieces; any other
# workflow, and every internal retrieve (generation, packs, discovery), keeps them out of the chunk ranking.
KB_RETRIEVE_WORKFLOWS = frozenset({"specs", "backlog", "implementation"})
# 0.53.0 (D2): memory row statuses. Rows are marked, never deleted; "current" is what a
# default retrieve serves. Nothing sets `contradicted` yet (reserved).
CURRENT_STATUSES = ("active", "contradicted")
# 0.53.0: the FTS recipe for bilingual (es/en) text: accents folded and lower-cased,
# no stemming or stop-word list (both are per-language). No positions: no phrase query
# is used, and on lancedb 0.33 `optimize()` panicked (lance-index 7.0.0, printed to
# stderr) after in-place updates of rows indexed with positions. A table whose index
# was built with positions keeps it until the next rebuild; nothing forces one.
LANCE_FTS_OPTIONS = {
    "ascii_folding": True,
    "stem": False,
    "remove_stop_words": False,
    "lower_case": True,
    "with_position": False,
}
# Final review (0.53.0): a bulk block compacts the table (optimize) only when it leaves at
# least this many rows outside the indexes: 10% of the table, capped at
# LANCE_OPTIMIZE_MIN_ROWS and never below LANCE_OPTIMIZE_FLOOR_ROWS. An explicit /reindex
# (and `deferred_saves(optimize=True)`) always optimizes. Skipping is safe for recall:
# LanceDB FTS and vector search also scan the rows written after the last index build.
LANCE_OPTIMIZE_MIN_ROWS = 500
LANCE_OPTIMIZE_TABLE_SHARE = 0.10
LANCE_OPTIMIZE_FLOOR_ROWS = 50
# The first lancedb release where a plain optimize() with the FTS index in place is
# trusted; None means never. Final review I-1 (owner's ruling): disabled, so the FTS
# drop / optimize / rebuild workaround runs on every version, the 0.40.0 pin included,
# until a run on the hash-pinned 0.40.0 proves the plain path safe. Then set it to (0, 40).
LANCE_PLAIN_OPTIMIZE_VERSION: tuple[int, int] | None = None


def lance_optimize_threshold(table_rows: int) -> int:
    """The unindexed rows a bulk block must leave before it runs optimize()."""
    share = math.ceil(max(int(table_rows), 0) * LANCE_OPTIMIZE_TABLE_SHARE)
    return max(LANCE_OPTIMIZE_FLOOR_ROWS, min(LANCE_OPTIMIZE_MIN_ROWS, share))


def lancedb_needs_fts_rebuild(version: str | None = None) -> bool:
    """True when optimize() must run with the FTS index dropped.

    Always while LANCE_PLAIN_OPTIMIZE_VERSION is None; otherwise below that version, or
    when the version is unknown.
    """
    if LANCE_PLAIN_OPTIMIZE_VERSION is None:
        return True
    if version is None:
        try:
            from importlib.metadata import version as package_version

            version = package_version("lancedb")
        except Exception:
            return True
    parts = re.findall(r"\d+", str(version))[:2]
    if len(parts) < 2:
        return True
    return (int(parts[0]), int(parts[1])) < LANCE_PLAIN_OPTIMIZE_VERSION


def is_lance_panic(exc: BaseException) -> bool:
    """True for a Rust panic surfaced by pyo3 (`PanicException`, a BaseException).

    `except Exception` misses it. KeyboardInterrupt, SystemExit and GeneratorExit are
    never treated as one. Matched by class name (pyo3 registers it as
    `pyo3_runtime.PanicException`, a module that is not importable by name), which also
    keeps this module free of a third-party import.
    """
    if isinstance(exc, (KeyboardInterrupt, SystemExit, GeneratorExit)):
        return False
    return any(cls.__name__ == "PanicException" for cls in type(exc).__mro__)


# 0.53.0: scalar indexes of the `ba_memory` table (column, lance index type).
LANCE_SCALAR_INDEXES = (
    ("status", "BITMAP"),
    ("artifact_type", "BITMAP"),
    ("domain", "BITMAP"),
    ("language", "BITMAP"),
    ("trace_ids", "LABEL_LIST"),
)
# KB-02: the `chunking_note` in a JSON artifact's metadata.
JSON_CHUNKING_NOTE = (
    "json: indexed as text; pretty JSON has no blank lines, so its blocks are split on "
    "line boundaries into chunks of at most max_chars"
)
# IMP-301: stored relative to the workspace, resolved against its current folder on load.
MEMORY_PATH_KEYS = ("source_path", "file_path")


def memory_key(project_id: str, value: object) -> str:
    """IMP-341: one spelling for a file, whether a manifest key or a memory path names it."""
    key = workspace_relative(project_id, value)
    return key.casefold() if os.name == "nt" else key


def source_rows_by_file(project_id: str) -> dict[str, dict[str, Any]]:
    """0.53.0: every file the source manifest knows, as a `memory_key`, mapped to its registry row.

    A file belongs to the row its latest manifest record points at: the original
    path, every alias and Sentinel's raw or change copy. A path whose content
    changed later belongs to the newer row, so an old version never marks the
    current file. The one registry -> file mapping (IMP-341 `retired_source_keys`,
    the D2 marks and the row timestamps all read it).
    """
    manifest = read_json(source_manifest_path(project_id), {})
    if not isinstance(manifest, dict):
        return {}
    rows = {str(row.get("id")): row for row in manifest.get("registry") or [] if isinstance(row, dict)}
    if not rows:
        return {}
    return {
        memory_key(project_id, key): rows[str(record.get("source_id"))]
        for key, record in (manifest.get("sources") or {}).items()
        if isinstance(record, dict) and str(record.get("source_id")) in rows
    }


def retired_source_keys(project_id: str) -> set[str]:
    """IMP-341: the files whose source row is retired, as `memory_key`s.

    Their memory rows are marked `retired` (0.53.0, D2), never removed; a default
    retrieve does not serve them. The files stay on disk.
    """
    return {key for key, row in source_rows_by_file(project_id).items() if row.get("validity") == "retired"}


def legacy_mark_keys(project_id: str) -> dict[str, set[str]]:
    """0.53.0: `retired_keys` / `superseded_keys` for `retrieve_filters`, from one registry read.

    The files whose source is retired or superseded: their rows count as such even
    while they still store a current status (indexed before rows were marked).
    """
    keys: dict[str, set[str]] = {"retired_keys": set(), "superseded_keys": set()}
    for key, mark in source_status_marks(project_id).items():
        if mark["status"] in ("retired", "superseded"):
            keys[f"{mark['status']}_keys"].add(key)
    return keys


def _validity_event_time(row: dict[str, Any], validity: str) -> str | None:
    """The time the registry recorded for the row's latest change to `validity`, if any."""
    for event in reversed(row.get("events") or []):
        if isinstance(event, dict) and event.get("via") in {validity, f"validity:{validity}"} and event.get("at"):
            return str(event["at"])
    return None


def source_status_marks(project_id: str) -> dict[str, dict[str, Any]]:
    """0.53.0 (D2): the memory status every known source file should carry, by `memory_key`.

    `retired` rows -> `retired`; `superseded` rows (or a row with `superseded_by`) ->
    `superseded` with `superseded_by`; every other row -> `active` (which brings a
    file back after `/sources --current`). `invalid_at` is the time of the registry's
    latest `validity:retired` / `validity:superseded` event (written by
    `source_registry._set_validity`), so a `--full` rebuild from an empty memory keeps
    it; a row retired before 0.53.0 has no such event and gets None (`mark_sources`
    then uses the time of marking).
    """
    marks: dict[str, dict[str, Any]] = {}
    for key, row in source_rows_by_file(project_id).items():
        validity = str(row.get("validity") or "current")
        if validity == "retired":
            marks[key] = {"status": "retired", "invalid_at": _validity_event_time(row, "retired"), "superseded_by": None}
        elif validity == "superseded" or row.get("superseded_by"):
            marks[key] = {
                "status": "superseded",
                "invalid_at": _validity_event_time(row, "superseded"),
                "superseded_by": row.get("superseded_by"),
            }
        else:
            marks[key] = {"status": "active", "invalid_at": None, "superseded_by": None}
    return marks


def forget_retired_sources(project_id: str) -> list[str]:
    """IMP-341 / 0.53.0 (D2): mark (never drop) the memory rows of retired and superseded sources.

    Also brings a source back to `active` after `/sources --current`. Keeps its name
    for the callers; returns the artifact ids whose marks changed.
    """
    marks = source_status_marks(project_id)
    return ContextBroker(project_id).mark_sources(marks) if marks else []


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_RE.findall(text)]


# R24 (H29a): a path cited in a chunk (`workspaces/_own/projects/P/3_deliverables/brief/project-brief.md`) is not
# evidence; its segments counted as lexical tokens, so the lexical score of a chunk moved with the length of the
# workspace path (a v2 path has more segments than a 0.5x one). A slash-joined token is a path only when (a) its last
# segment has a file extension, (b) it starts with a workspace or layout folder (`workspaces/`, a door, `.sentinel/`,
# a 0.5x numbered folder), or (c) it starts with a drive letter, a UNC prefix or a URL scheme. Content words joined by a
# slash (`crear/editar/eliminar`, `Admin/Supervisor`, `and/or`, `TCP/IP`, `24/7`, `10/12/2026`) stay (rereview R24).
# One or two separators: a JSON-escaped Windows path doubles its backslashes.
_PATH_CANDIDATE_RE = re.compile(r"(?:[A-Za-z][\w+.-]*://)?(?:[/\\]{2})?[\w.:~-]+(?:[/\\]{1,2}[\w.~-]+)+[/\\]?")
_PATH_ROOT_RE = re.compile(r"^(?:[A-Za-z][\w+.-]*://|[A-Za-z]:[/\\]|[/\\]{2}\w)")
_PATH_EXTENSION_RE = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,5}$")
_PATH_PREFIXES = frozenset(
    {"workspaces", layout.STATE.split("/", 1)[0], *layout.DOORS}
    | {entry.legacy.split("/", 1)[0] for entry in layout.CATALOG.values() if entry.legacy[:1].isdigit()}
)


def _is_path_text(token: str) -> bool:
    if _PATH_ROOT_RE.match(token):
        return True
    segments = [segment for segment in re.split(r"[/\\]+", token) if segment]
    return bool(segments) and (segments[0] in _PATH_PREFIXES or bool(_PATH_EXTENSION_RE.search(segments[-1])))


def lexical_text(text: str) -> str:
    """The text lexical scoring reads: the chunk without the paths it cites."""
    return _PATH_CANDIDATE_RE.sub(lambda match: " " if _is_path_text(match.group(0)) else match.group(0), text)


def text_vector(text: str) -> Counter[str]:
    return Counter(tokenize(text))


def cosine(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(a[token] * b.get(token, 0) for token in a)
    norm_a = math.sqrt(sum(value * value for value in a.values()))
    norm_b = math.sqrt(sum(value * value for value in b.values()))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def hash_embedding(text: str, dimensions: int = VECTOR_DIMENSIONS) -> list[float]:
    """Small deterministic local embedding used when no model service is configured."""
    vector = [0.0] * dimensions
    for token in tokenize(text):
        bucket = int.from_bytes(blake2b(token.encode("utf-8"), digest_size=4).digest(), "big") % dimensions
        vector[bucket] += 1.0
    norm = math.sqrt(sum(value * value for value in vector))
    if not norm:
        return vector
    return [round(value / norm, 6) for value in vector]


@dataclass(frozen=True)
class EmbedderStatus:
    name: str
    level: str
    version: str
    dimensions: int
    detail: str
    semantic: bool


class Embedder:
    """Local-only embedding abstraction with deterministic fallback."""

    status = EmbedderStatus(
        name="hash_embedding",
        level="hash",
        version=f"hash_embedding:v1:{VECTOR_DIMENSIONS}",
        dimensions=VECTOR_DIMENSIONS,
        detail="deterministic local hash fallback",
        semantic=False,
    )

    def embed(self, text: str) -> list[float]:
        return hash_embedding(text, self.status.dimensions)


class HashEmbedder(Embedder):
    pass


class Model2VecEmbedder(Embedder):
    def __init__(self, model: Any, model_ref: str):
        self.model = model
        dimensions = len(self.embed("dimension probe"))
        self.status = EmbedderStatus(
            name="model2vec",
            level="model2vec",
            version=f"model2vec:{model_ref}",
            dimensions=dimensions,
            detail=f"local model2vec model: {model_ref}",
            semantic=True,
        )

    def embed(self, text: str) -> list[float]:
        return normalize_embedding(self.model.encode([text])[0])


class SentenceTransformersEmbedder(Embedder):
    def __init__(self, model: Any, model_ref: str):
        self.model = model
        dimensions = len(self.embed("dimension probe"))
        self.status = EmbedderStatus(
            name="sentence-transformers",
            level="sentence-transformers",
            version=f"sentence-transformers:{model_ref}",
            dimensions=dimensions,
            detail=f"local sentence-transformers model: {model_ref}",
            semantic=True,
        )

    def embed(self, text: str) -> list[float]:
        return normalize_embedding(self.model.encode([text])[0])


def normalize_embedding(values: Any) -> list[float]:
    vector = [float(value) for value in values]
    norm = math.sqrt(sum(value * value for value in vector))
    if not norm:
        return [0.0 for _ in vector]
    return [round(value / norm, 6) for value in vector]


def embedding_cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(left * right for left, right in zip(a, b))


def redact_for_memory(project_id: str, text: str) -> str:
    from .secrets_scan import detect_secrets, load_allowlist, redact

    findings = detect_secrets(text, load_allowlist(workspace_path(project_id)))
    return redact(text, findings) if findings else text


def shield_for_memory(text: str) -> str:
    """IMP-336: blank the injection-flagged lines of client text, as `shield_source` does at ingest."""
    from .injection import detect_injection, neutralize

    return neutralize(text, detect_injection(text))


# IMP-284: the embedding extras run offline only. These flags make the Hugging
# Face stack refuse any download even where a library ignores
# `local_files_only`; they are forced (not defaulted) because local-first is
# not negotiable, and set before the library is imported.
OFFLINE_ENV = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1"}


def _enforce_offline() -> None:
    os.environ.update(OFFLINE_ENV)


def _looks_local_model_ref(model_ref: str) -> bool:
    path = Path(model_ref).expanduser()
    if path.exists():
        return True
    # Hugging Face cache IDs are allowed only when the library can enforce
    # local-files-only loading; no runtime download is attempted by Sentinel.
    return not any(marker in model_ref.lower() for marker in ("http://", "https://"))


def _probe_model2vec(model_ref: str) -> tuple[Embedder | None, dict[str, str]]:
    """Try to load a local model2vec model, recording why it did or did not activate.

    Never reaches the network: remote refs are refused and ``local_files_only`` is
    enforced; the only path that drops the flag requires an existing local path.
    """
    diag: dict[str, str] = {"level": "model2vec", "model_ref": model_ref}
    if not _looks_local_model_ref(model_ref):
        diag.update(outcome="skipped", detail="model ref looks like a remote URL; refusing to fetch (local-first)")
        return None, diag
    _enforce_offline()
    try:
        from model2vec import StaticModel  # type: ignore
    except Exception as exc:  # noqa: BLE001 - report any import failure as package-missing
        diag.update(outcome="package-missing", detail=f"model2vec package not importable ({exc.__class__.__name__})")
        return None, diag
    try:
        try:
            model = StaticModel.from_pretrained(model_ref, local_files_only=True)
        except TypeError:
            if not Path(model_ref).expanduser().exists():
                diag.update(
                    outcome="model-not-local",
                    detail="installed model2vec cannot enforce local_files_only and the ref is not a local path; no download attempted",
                )
                return None, diag
            model = StaticModel.from_pretrained(model_ref)
        embedder = Model2VecEmbedder(model, model_ref)
        diag.update(outcome="active", detail=f"local model2vec model loaded: {model_ref}")
        return embedder, diag
    except Exception as exc:  # noqa: BLE001 - any load failure stays local and falls back
        diag.update(
            outcome="model-unavailable",
            detail=f"model2vec installed but model not available locally ({exc.__class__.__name__}); no download attempted",
        )
        return None, diag


def _probe_sentence_transformers(model_ref: str) -> tuple[Embedder | None, dict[str, str]]:
    """Try to load a local sentence-transformers model, recording the outcome. No network."""
    diag: dict[str, str] = {"level": "sentence-transformers", "model_ref": model_ref}
    if not _looks_local_model_ref(model_ref):
        diag.update(outcome="skipped", detail="model ref looks like a remote URL; refusing to fetch (local-first)")
        return None, diag
    _enforce_offline()
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except Exception as exc:  # noqa: BLE001
        diag.update(outcome="package-missing", detail=f"sentence-transformers package not importable ({exc.__class__.__name__})")
        return None, diag
    try:
        try:
            model = SentenceTransformer(model_ref, local_files_only=True)
        except TypeError:
            if not Path(model_ref).expanduser().exists():
                diag.update(
                    outcome="model-not-local",
                    detail="installed sentence-transformers cannot enforce local_files_only and the ref is not a local path; no download attempted",
                )
                return None, diag
            model = SentenceTransformer(model_ref)
        embedder = SentenceTransformersEmbedder(model, model_ref)
        diag.update(outcome="active", detail=f"local sentence-transformers model loaded: {model_ref}")
        return embedder, diag
    except Exception as exc:  # noqa: BLE001
        diag.update(
            outcome="model-unavailable",
            detail=f"sentence-transformers installed but model not available locally ({exc.__class__.__name__}); no download attempted",
        )
        return None, diag


def _configured_model_ref() -> str | None:
    """Verified model folder written by `/setup --semantic-memory`, or None (see `configured_model`)."""
    from .semantic_setup import configured_model

    return configured_model()[0]


def _probe_embedder() -> tuple[Embedder, list[dict[str, str]]]:
    """Resolve the active local embedder and the per-candidate diagnostic trail.

    Order: model2vec → sentence-transformers → deterministic hash fallback. The hash
    fallback is first-class and always succeeds, so detection never raises or hits the
    network. Returns the embedder plus an ordered list of candidate outcomes.
    """
    diagnostics: list[dict[str, str]] = []

    # Either variable overrides the installed model: an explicit choice of another model wins.
    explicit = os.environ.get("SENTINEL_MODEL2VEC_MODEL") or os.environ.get("SENTINEL_SENTENCE_TRANSFORMERS_MODEL")
    model2vec_ref = (
        os.environ.get("SENTINEL_MODEL2VEC_MODEL")
        or (None if explicit else _configured_model_ref())
        or DEFAULT_MODEL2VEC_MODEL
    )
    embedder, diag = _probe_model2vec(model2vec_ref)
    diagnostics.append(diag)
    if embedder is not None:
        return embedder, diagnostics

    st_ref = os.environ.get("SENTINEL_SENTENCE_TRANSFORMERS_MODEL", DEFAULT_SENTENCE_TRANSFORMERS_MODEL)
    embedder, diag = _probe_sentence_transformers(st_ref)
    diagnostics.append(diag)
    if embedder is not None:
        return embedder, diagnostics

    return HashEmbedder(), diagnostics


def detect_embedder() -> Embedder:
    return _probe_embedder()[0]


def _embedder_recommendation(candidates: list[dict[str, str]]) -> str:
    """Actionable next step when no semantic embedder is active, derived from outcomes."""
    outcomes = {candidate.get("outcome") for candidate in candidates}
    if "package-missing" in outcomes:
        return (
            "Install optional local models with `python -m pip install -c constraints/memory-semantic.txt "
            "-e .[memory-semantic]`, then run sentinel /setup --semantic-memory "
            "(or --offline-from DIR without network)."
        )
    if outcomes & {"model-not-local", "model-unavailable"}:
        return (
            "Semantic packages are installed but no model is available locally. Run sentinel /setup "
            "--semantic-memory, which downloads one pinned model and checks every file's sha256, or "
            "--offline-from DIR on an air-gapped machine."
        )
    if outcomes and outcomes <= {"skipped"}:
        return (
            "Configured model refs look remote and were refused (local-first). Point "
            "SENTINEL_MODEL2VEC_MODEL / SENTINEL_SENTENCE_TRANSFORMERS_MODEL at a local model path."
        )
    return (
        "Install optional local models with `python -m pip install -c constraints/memory-semantic.txt "
        "-e .[memory-semantic]`, then run sentinel /setup --semantic-memory (or --offline-from DIR)."
    )


def active_embedder_status() -> dict[str, Any]:
    status = detect_embedder().status
    return {
        "name": status.name,
        "level": status.level,
        "version": status.version,
        "dimensions": status.dimensions,
        "detail": status.detail,
        "semantic": status.semantic,
    }


def embedder_diagnostics() -> dict[str, Any]:
    """Diagnose local semantic embedder availability without ever using the network.

    Returns the active embedder status, whether semantic retrieval is active, the
    ordered per-candidate outcomes, and an actionable recommendation when the
    deterministic hash fallback is in effect.
    """
    embedder, candidates = _probe_embedder()
    status = embedder.status
    return {
        "active": {
            "name": status.name,
            "level": status.level,
            "version": status.version,
            "dimensions": status.dimensions,
            "detail": status.detail,
            "semantic": status.semantic,
        },
        "semantic": status.semantic,
        "candidates": candidates,
        "recommendation": "" if status.semantic else _embedder_recommendation(candidates),
    }


def read_memory_snapshot(project_id: str) -> dict:
    """The JSON memory index as the broker reads it, without opening LanceDB or the embedder (writes nothing)."""
    return with_memory_paths(
        read_json(memory_path(project_id), {"chunks": [], "artifacts": [], "trace_edges": []}),
        lambda value: workspace_absolute(project_id, value),
    )


class ContextBroker:
    """Local-first retrieval broker backed by LanceDB when available.

    Versionable workspace artifacts remain the source of truth. The vector store
    is a retrieval aid and can be rebuilt from the graph and context folders.
    """

    # IMP-330 class defaults, so a broker built without __init__ (tests) still works.
    _lance_artifact_ids: set[str] | None = None
    _defer_saves = 0
    _save_pending = False
    _disk_state: tuple[int, int] | None = None
    # 0.53.0: the explicit table schema (memory_schema()); LanceDB rows written in a bulk block.
    _schema: Any = None
    _lance_writes_pending = False

    def __init__(self, project_id: str):
        self.project_id = project_id
        self.path = memory_path(project_id)
        self._load_data()
        self.lance_dir = self.path.parent / "lance"
        self.manifest_path = self.path.parent / "artifact_manifest.json"
        self.table_name = "ba_memory"
        self._lancedb = None
        self._table = None
        self.backend = "json-hybrid"
        self.lancedb_degraded_reason = ""
        self.fts_ready = False
        # IMP-124: which path generated the candidate set on the last retrieve()
        # ("lancedb-ann" when the VDB produced candidates, else "json-fullscan").
        self.last_candidate_source = "json-fullscan"
        # IMP-330: artifact ids present in the LanceDB table, read once on demand.
        self._lance_artifact_ids: set[str] | None = None
        # IMP-330: >0 while saves are deferred (see deferred_saves()).
        self._defer_saves = 0
        self._save_pending = False
        self._schema = None
        self._lance_writes_pending = False
        # Final review: LanceDB rows written in the current deferred block, and whether
        # its outermost exit must optimize whatever the count (an explicit /reindex).
        self._lance_rows_written = 0
        self._optimize_forced = False
        self.embedder = detect_embedder()
        self.embedder_status = self.embedder.status
        self._connect_lancedb()

    def _load_data(self) -> None:
        self.data = read_memory_snapshot(self.project_id)
        self._disk_state = self._file_state()

    def _file_state(self) -> tuple[int, int] | None:
        try:
            stat = self.path.stat()
        except OSError:
            return None
        return (stat.st_mtime_ns, stat.st_size)

    def refresh_if_changed(self) -> None:
        """IMP-345: reread the JSON index when another broker wrote it since this one last did.

        A shared broker (see shared_brokers()) must not save over rows another
        broker added in the meantime. Never drops this broker's deferred changes.
        """
        if self._defer_saves or self._file_state() == self._disk_state:
            return
        self._load_data()
        self._lance_artifact_ids = None
        if self._table is not None:
            try:
                self._table.checkout_latest()
            except Exception:
                pass  # a lancedb without checkout_latest: keep the open handle

    def _connect_lancedb(self) -> None:
        # SENTINEL_MEMORY_BACKEND=json keeps the JSON index even when LanceDB is installed
        # (CI runs most modules this way on Windows, where LanceDB tables are slow to create).
        if os.environ.get("SENTINEL_MEMORY_BACKEND", "").strip().lower() == "json":
            self.lancedb_degraded_reason = "disabled by SENTINEL_MEMORY_BACKEND=json"
            return
        try:
            # IMP-439 (D-13): lance logs a WARN to stderr when it creates the first table; the
            # BA reads it as a failure. The level is read when lancedb is first imported.
            os.environ.setdefault("LANCEDB_LOG", "error")
            import lancedb  # type: ignore

            self.lance_dir.mkdir(parents=True, exist_ok=True)
            self._lancedb = lancedb.connect(str(self.lance_dir))
            bootstrap = self._bootstrap_row()
            self._schema = memory_schema(len(bootstrap["vector"]))
            # IMP-330: open the existing table; overwriting it on every broker lost
            # the rows of every earlier command (lancedb 0.33 list_tables() returns
            # a response object, so the old `name in list_tables()` was always False).
            self._table = None
            if self.table_name in lancedb_table_names(self._lancedb):
                self._table = self._lancedb.open_table(self.table_name)
            else:
                try:
                    self._table = self._lancedb.open_table(self.table_name)
                except Exception:
                    self._table = None
            if self._table is None:
                self._create_lance_table([bootstrap])
            elif not lance_schema_matches(self._table.schema, self._schema):
                # 0.53.0: an older table shape (comma-string trace_ids, a missing column,
                # another vector size) is rebuilt from the JSON chunks, the authority.
                self._create_lance_table([bootstrap, *self._lance_rows(self.data.get("chunks", []))])
            else:
                self._ensure_indexes(replace=False)
            self.backend = "lancedb-hybrid"
        except Exception as exc:
            self._lancedb = None
            self._table = None
            self.backend = "json-hybrid"
            self.lancedb_degraded_reason = f"{type(exc).__name__}: {exc}"

    def _bootstrap_row(self) -> dict[str, Any]:
        indexed_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        return {
            "project_id": self.project_id,
            "chunk_id": "__bootstrap__",
            "artifact_id": "__bootstrap__",
            "artifact_type": "bootstrap",
            "id": "__bootstrap__",
            "type": "bootstrap",
            "title": "bootstrap",
            "source_path": "",
            "file_path": "",
            "domain": "system",
            "trace_ids": [],
            "iteration": 1,
            "metadata": "{}",
            "source_hash": content_hash("bootstrap"),
            "chunking_version": CHUNKING_VERSION,
            "section_path": "",
            "line_start": 1,
            "line_end": 1,
            "language": "unknown",
            "confidence": "unknown",
            "sensitivity": "internal",
            "indexed_at": indexed_at,
            "summary": "bootstrap",
            "text": "bootstrap",
            "content": "bootstrap",
            "status": "inactive",
            "embedder": self.embedder_status.name,
            "embedding_version": self.embedder_status.version,
            "client_id": None,
            "source_id": None,
            "kind": None,
            "role": None,
            "change_id": None,
            "linked": False,
            "valid_from": indexed_at,
            "invalid_at": None,
            "superseded_by": None,
            "vector": self.embedder.embed("bootstrap"),
        }

    def _create_lance_table(self, rows: list[dict[str, Any]]) -> None:
        """Create (or overwrite) the table with the explicit schema, then build its indexes."""
        pa = _pyarrow()

        self._table = self._lancedb.create_table(
            self.table_name,
            data=pa.Table.from_pylist(rows, schema=self._schema),
            schema=self._schema,
            mode="overwrite",
        )
        self._lance_artifact_ids = None
        self._ensure_indexes(replace=True)

    def _degrade_lancedb(self, exc: Exception) -> None:
        self._table = None
        self.backend = "json-hybrid"
        self.lancedb_degraded_reason = f"{type(exc).__name__}: {exc}"

    def _ensure_indexes(self, replace: bool) -> None:
        """FTS on `text` plus the scalar indexes; created when missing, rebuilt on create.

        A failure degrades (it is noted in `lancedb_degraded_reason`), never raises.
        """
        if self._table is None:
            return
        existing: set[str] = set()
        if not replace:
            try:
                for index in self._table.list_indices():
                    existing.update(str(column) for column in getattr(index, "columns", []) or [])
            except Exception as exc:
                # Cannot tell which indexes exist: leave them as they are rather than
                # rebuilding every index on every connect. FTS is tried at query time
                # (a failure there degrades to the JSON scan).
                self.fts_ready = True
                self.lancedb_degraded_reason = f"list_indices unavailable, indexes left as they are: {type(exc).__name__}: {exc}"
                return
        if "text" in existing:
            self.fts_ready = True
        else:
            self._ensure_fts_index(replace=replace)
        for column, index_type in LANCE_SCALAR_INDEXES:
            if column in existing:
                continue
            try:
                self._table.create_scalar_index(column, index_type=index_type, replace=True)
            except Exception as exc:
                self.lancedb_degraded_reason = f"{index_type} index on {column} unavailable: {type(exc).__name__}: {exc}"

    def _ensure_fts_index(self, replace: bool = False) -> None:
        if self._table is None:
            return
        try:
            # Bilingual recipe: fold accents and lower-case, no stemming and no stop-word
            # list (both are per-language), no positions (see LANCE_FTS_OPTIONS).
            self._table.create_fts_index("text", replace=replace, **LANCE_FTS_OPTIONS)
            self.fts_ready = True
        except Exception as exc:
            message = str(exc).lower()
            if "already exists" in message or "already been created" in message:
                self.fts_ready = True
                return
            self.fts_ready = False
            self.lancedb_degraded_reason = f"FTS index unavailable: {type(exc).__name__}: {exc}"
        except BaseException as exc:
            if not is_lance_panic(exc):
                raise
            # A Rust panic: no FTS for now (retrieve uses the vector and JSON paths);
            # the next connect rebuilds it (`_ensure_indexes`).
            self.fts_ready = False
            self.lancedb_degraded_reason = f"FTS index unavailable (Rust panic caught): {type(exc).__name__}: {exc}"

    def index_artifact(
        self,
        artifact_id: str,
        artifact_type: str,
        source_path: Path,
        text: str,
        domain: str = "product",
        trace_ids: list[str] | None = None,
        title: str | None = None,
        iteration: int = 1,
        metadata: dict[str, Any] | None = None,
        skip_unchanged: bool = False,
        client_source: bool = False,
        client_id: str | None = None,
        provenance: dict[str, Any] | None = None,
    ) -> bool:
        """Index one artifact. `provenance` (H29a, spec §8): the source row's `source_id`, `kind`, `role` and
        `change_id`; every chunk carries all of `PROVENANCE_KEYS` (a Sentinel output: no source id nor kind)."""
        trace_ids = trace_ids or [artifact_id]
        metadata = dict(metadata or {})
        if Path(str(source_path)).suffix.lower() == ".json":
            # KB-02: a JSON artifact stays findable, chunked by the same rule as prose.
            metadata.setdefault("chunking_note", JSON_CHUNKING_NOTE)
        language = metadata.get("language", "unknown")
        confidence = metadata.get("confidence", "unknown")
        sensitivity = metadata.get("sensitivity", "internal")
        text = memory_text(self.project_id, text, client_source)
        source_hash = content_hash(text)
        relative = self._relative(source_path)
        if layout.is_under_sources(relative):
            # H29a (spec §8): a source file takes the domain of its row's kind, whoever indexes it (the CTX pass, or
            # /ingest and /sync indexing the file as a graph node, which keeps its node id and type).
            if provenance is None:
                provenance = source_provenance(self.project_id, relative, self._source_row(source_path))
            domain = context_kind_spec(provenance.get("kind"))[1]
        found = self._provenance(source_path, provenance)
        if skip_unchanged and self.artifact_is_current(artifact_id, source_hash) and self._same_labels(
                artifact_id, artifact_type, domain, found):
            return False
        indexed_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        previous = next((a for a in self.data["artifacts"] if a["artifact_id"] == artifact_id), None)
        # KB-08: `event_at` is when the content entered the workspace. Unchanged content
        # keeps its event time, its place in the indexing order and its validity start
        # (a `--full` reindex no longer renumbers); new content takes the source
        # registry's `registered_at` for the file, else now. `valid_from` = `event_at`.
        # A row indexed before `event_at` existed keeps its first indexing time.
        unchanged = previous is not None and previous.get("source_hash") == source_hash
        if unchanged and previous.get("event_at"):
            event_at = str(previous["event_at"])
            valid_from = str(previous.get("valid_from") or event_at)
        else:
            # A file changed in place keeps its row's `registered_at` until the registry
            # gives the new content a row of its own.
            event_at = (
                self._registered_at(source_path)
                or (str(previous.get("indexed_at") or "") if unchanged else "")
                or indexed_at
            )
            valid_from = event_at
        index_seq = (int(previous.get("index_seq", 0) or 0) if unchanged else 0) or self._next_index_seq()
        artifact = {
            "project_id": self.project_id,
            "artifact_id": artifact_id,
            "artifact_type": artifact_type,
            "id": artifact_id,
            "type": artifact_type,
            "title": title or source_path.stem,
            "source_path": str(source_path.as_posix()),
            "file_path": str(source_path.as_posix()),
            "domain": domain,
            "trace_ids": trace_ids,
            "iteration": iteration,
            "metadata": metadata,
            "embedder": self.embedder_status.name,
            "embedding_version": self.embedder_status.version,
            "chunking_version": CHUNKING_VERSION,
            "language": language,
            "confidence": confidence,
            "sensitivity": sensitivity,
            "source_hash": source_hash,
            "indexed_at": indexed_at,
            # 0.53.0 (D1): per-project base; the client scope is null until it is set.
            "scope": {"client_id": client_id},
            **found,
            # 0.53.0 (D2): validity window. Rows are marked, never deleted; while a row
            # is current `invalid_at` and `superseded_by` stay null.
            # KB-08: JSON-only (the Lance table has no column for it; nothing filters on it there).
            "event_at": event_at,
            "valid_from": valid_from,
            "invalid_at": None,
            "superseded_by": None,
            # IMP-295: the order of indexing, the same on every run (the wall-clock
            # second of `indexed_at` is not), so recency ranks deterministically.
            "index_seq": index_seq,
        }
        # 0.53.0 (D2): re-reading a marked file keeps its mark (and its `invalid_at`);
        # only `mark_sources` (from the source registry) brings a row back to current.
        status = "active"
        if previous is not None and str(previous.get("status") or "active") not in CURRENT_STATUSES:
            status = str(previous["status"])
            artifact.update(invalid_at=previous.get("invalid_at"), superseded_by=previous.get("superseded_by"))
            ended, started = _parse_utc(artifact["invalid_at"]), _parse_utc(valid_from)
            if ended is not None and started is not None and started > ended:
                artifact["valid_from"] = ended.isoformat()  # a window never ends before it starts
        artifact["status"] = status
        self.data["artifacts"] = [
            current for current in self.data["artifacts"] if current["artifact_id"] != artifact_id
        ]
        self.data["artifacts"].append(artifact)
        self.data["chunks"] = [
            chunk for chunk in self.data["chunks"] if chunk["artifact_id"] != artifact_id
        ]
        for index, chunk in enumerate(chunk_records(text)):
            chunk_text = chunk["text"]
            context_prefix = build_context_prefix(
                title=artifact["title"],
                artifact_type=artifact_type,
                domain=domain,
                iteration=iteration,
                section_path=chunk["section_path"],
                trace_ids=trace_ids,
            )
            context_text = contextualize_chunk_text(context_prefix, chunk_text)
            self.data["chunks"].append(
                {
                    **artifact,
                    "scope": dict(artifact["scope"]),
                    "chunk_id": f"{artifact_id}::chunk-{index + 1:03d}",
                    "section_path": chunk["section_path"],
                    "line_start": chunk["line_start"],
                    "line_end": chunk["line_end"],
                    "text": chunk_text,
                    "content": chunk_text,
                    "summary": chunk_text[:180],
                    "context_text": context_text,
                    "status": status,
                    "embedding": self.embedder.embed(context_text),
                }
            )
        self._save()
        self._upsert_lancedb_chunks(artifact_id)
        return True

    def _relative(self, value: object) -> str:
        return workspace_relative(self.project_id, value)

    def _same_labels(self, artifact_id: str, artifact_type: str, domain: str, found: dict[str, Any]) -> bool:
        """H29a: the stored artifact has this type, domain and provenance (a role declared later, or a row indexed
        before 0.55.0, re-indexes the unchanged file)."""
        artifact = next((a for a in self.data.get("artifacts", []) if a.get("artifact_id") == artifact_id), {})
        return (artifact.get("artifact_type") == artifact_type and artifact.get("domain") == domain
                and all(artifact.get(key) == value for key, value in found.items()))

    def _provenance(self, source_path: object, given: dict[str, Any] | None) -> dict[str, Any]:
        """H29a (spec §8): the `PROVENANCE_KEYS` of an artifact; the change comes from its path unless given."""
        if getattr(self, "_client_id", None) is None:
            self._client_id = project_client_id(self.project_id)
        found: dict[str, Any] = {"source_id": None, "kind": None, "role": None,
                                 "change_id": layout.change_for_path(self._relative(source_path)),
                                 "client_id": self._client_id, "linked": False}
        found.update({key: value for key, value in (given or {}).items() if key in PROVENANCE_KEYS})
        found["linked"] = bool(found["linked"])
        return found

    def _next_index_seq(self) -> int:
        return 1 + max((int(a.get("index_seq", 0) or 0) for a in self.data["artifacts"]), default=0)

    def _registered_at(self, source_path: object) -> str | None:
        """KB-08: the `registered_at` (UTC ISO) of the source registry row this file belongs to, if any.

        Reads the manifest through `source_rows_by_file` (the one registry -> file
        mapping), cached until the manifest file changes.
        """
        moment = _parse_utc((self._source_row(source_path) or {}).get("registered_at"))
        return moment.isoformat() if moment is not None else None

    def _source_row(self, source_path: object) -> dict[str, Any] | None:
        """The source registry row this file belongs to, if any (`source_rows_by_file`, the one registry -> file
        mapping), cached until the manifest file changes."""
        try:
            stat = source_manifest_path(self.project_id).stat()
        except OSError:
            return None
        state = (stat.st_mtime_ns, stat.st_size)
        cache = getattr(self, "_registry_cache", None)
        if cache is None or cache[0] != state:
            cache = (state, source_rows_by_file(self.project_id))
            self._registry_cache = cache
        return cache[1].get(memory_key(self.project_id, source_path))

    def _save(self) -> None:
        """IMP-301: persist with paths relative to the workspace (in memory they stay absolute)."""
        if self._defer_saves:
            self._save_pending = True
            return
        stored = with_memory_paths(self.data, self._relative)
        write_json(self.path, stored)
        write_json(self.manifest_path, {"project_id": self.project_id, "artifacts": stored["artifacts"]})
        self._save_pending = False
        self._disk_state = self._file_state()

    @contextmanager
    def deferred_saves(self, optimize: bool = False) -> Iterator[None]:
        """IMP-330: write the JSON index once at the end of a bulk pass, not per artifact.

        The index is rebuildable from the source files (/reindex), so a pass that
        stops half-way loses nothing a rerun does not restore. On LanceDB the outermost
        exit optimizes the table when the block wrote rows and either `optimize` was
        asked for (by any nested block) or the rows left outside the indexes reach
        `lance_optimize_threshold` (final review: optimize per block was the main
        LanceDB cost of a small /sync).
        """
        self._defer_saves += 1
        if optimize:
            self._optimize_forced = True
        try:
            yield
        finally:
            self._defer_saves -= 1
            if not self._defer_saves and self._save_pending:
                self._save()
            if not self._defer_saves:
                forced, self._optimize_forced = self._optimize_forced, False
                if self._lance_writes_pending and (forced or self._lance_optimize_due()):
                    self._optimize_lancedb()
                else:
                    self._lance_writes_pending = False
                    self._lance_rows_written = 0

    def artifact_is_current(self, artifact_id: str, source_hash: str) -> bool:
        for artifact in self.data.get("artifacts", []):
            if artifact.get("artifact_id") != artifact_id:
                continue
            return (
                artifact.get("source_hash") == source_hash
                and artifact.get("embedding_version") == self.embedder_status.version
                and artifact.get("chunking_version") == CHUNKING_VERSION
                # IMP-330 (M3): an artifact the LanceDB table lost is not current.
                and self._lancedb_has_artifact(artifact_id)
            )
        return False

    def _lancedb_has_artifact(self, artifact_id: str) -> bool:
        """True when the table holds rows for `artifact_id`, or when it cannot be told."""
        if self._table is None:
            return True
        if not any(chunk.get("artifact_id") == artifact_id for chunk in self.data.get("chunks", [])):
            return True  # nothing to embed, so nothing the table could have lost
        if self._lance_artifact_ids is None:
            try:
                rows = self._table.search().select(["artifact_id"]).limit(None).to_list()
                self._lance_artifact_ids = {str(row.get("artifact_id", "")) for row in rows}
            except Exception:
                return True
        return artifact_id in self._lance_artifact_ids

    def _lance_rows(self, chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """The LanceDB rows of these JSON chunks, one per chunk_id (the last one wins)."""
        dimensions = self._schema.field("vector").type.list_size if self._schema is not None else None
        by_id: dict[str, dict[str, Any]] = {}
        for chunk in chunks:
            vector = chunk.get("embedding") or []
            if not vector or (dimensions and len(vector) != dimensions):
                # A chunk embedded by another embedder: embed it again for this table.
                vector = self.embedder.embed(chunk.get("context_text") or chunk["text"])
            indexed_at = chunk.get("indexed_at", "")
            by_id[str(chunk["chunk_id"])] = {
                "project_id": chunk["project_id"],
                "chunk_id": chunk["chunk_id"],
                "artifact_id": chunk["artifact_id"],
                "artifact_type": chunk["artifact_type"],
                "id": chunk["id"],
                "type": chunk["type"],
                "title": chunk["title"],
                "source_path": self._relative(chunk["source_path"]),
                "file_path": self._relative(chunk["file_path"]),
                "domain": chunk["domain"],
                "trace_ids": [str(trace_id) for trace_id in chunk.get("trace_ids", []) or []],
                "iteration": int(chunk.get("iteration", 1)),
                "metadata": json.dumps(chunk.get("metadata", {}), ensure_ascii=False),
                "source_hash": chunk.get("source_hash", ""),
                "chunking_version": chunk.get("chunking_version", CHUNKING_VERSION),
                "section_path": chunk.get("section_path", ""),
                "line_start": int(chunk.get("line_start", 0)),
                "line_end": int(chunk.get("line_end", 0)),
                "language": chunk.get("language", "unknown"),
                "confidence": chunk.get("confidence", "unknown"),
                "sensitivity": chunk.get("sensitivity", "internal"),
                "indexed_at": indexed_at,
                "summary": chunk["summary"],
                # FTS indexes the `text` column: feed the contextualized text so the
                # situational prefix improves full-text recall. The cited content stays
                # in `content`; retrieve() returns rows from JSON, never this column.
                "text": chunk.get("context_text") or chunk["text"],
                "content": chunk["content"],
                "status": chunk["status"],
                "embedder": chunk.get("embedder", self.embedder_status.name),
                "embedding_version": chunk.get("embedding_version", self.embedder_status.version),
                # H29a (spec §8): the project's client; a row indexed before it falls back to the D1 scope.
                "client_id": chunk.get("client_id") or (chunk.get("scope") or {}).get("client_id"),
                "source_id": chunk.get("source_id"),
                "kind": chunk.get("kind"),
                "role": chunk.get("role"),
                "change_id": chunk.get("change_id"),
                "linked": bool(chunk.get("linked", False)),
                "valid_from": chunk.get("valid_from") or indexed_at,
                "invalid_at": chunk.get("invalid_at"),
                "superseded_by": chunk.get("superseded_by"),
                "vector": vector,
            }
        return list(by_id.values())

    def _lance_data(self, rows: list[dict[str, Any]]) -> Any:
        """Rows typed by the table schema (an all-null column must not be inferred as null)."""
        if self._schema is None:
            return rows
        pa = _pyarrow()

        return pa.Table.from_pylist(rows, schema=self._schema)

    def _upsert_lancedb_chunks(self, artifact_id: str) -> None:
        """Make the table rows of `artifact_id` match its JSON chunks in one merge_insert.

        Rows whose chunk_id is gone from JSON (an artifact re-indexed with fewer chunks)
        are deleted by source, scoped to this artifact; an artifact with no chunks left
        gets a scoped delete.
        """
        if self._table is None:
            return
        rows = self._lance_rows([chunk for chunk in self.data.get("chunks", []) if chunk.get("artifact_id") == artifact_id])
        scope = f"artifact_id = '{lancedb_literal(artifact_id)}' AND project_id = '{lancedb_literal(self.project_id)}'"
        try:
            if rows:
                (
                    self._table.merge_insert("chunk_id")
                    .when_matched_update_all()
                    .when_not_matched_insert_all()
                    .when_not_matched_by_source_delete(scope)
                    .execute(self._lance_data(rows))
                )
                if self._lance_artifact_ids is not None:
                    self._lance_artifact_ids.add(artifact_id)
            else:
                self._table.delete(scope)
                if self._lance_artifact_ids is not None:
                    self._lance_artifact_ids.discard(artifact_id)
            if self._defer_saves:
                self._lance_writes_pending = True
                self._lance_rows_written += max(len(rows), 1)
        except Exception as exc:
            self._degrade_lancedb(exc)

    def _lance_optimize_due(self) -> bool:
        """True when the rows outside the indexes reach `lance_optimize_threshold`.

        The FTS index statistics count the unindexed rows across commands (a run of
        small /sync passes adds up); without them, the rows this block wrote count.
        """
        if self._table is None:
            return False
        pending = self._lance_rows_written
        table_rows = 0
        try:
            table_rows = int(self._table.count_rows())
            for index in self._table.list_indices():
                if [str(column) for column in getattr(index, "columns", []) or []] == ["text"]:
                    stats = self._table.index_stats(index.name)
                    pending = max(pending, int(getattr(stats, "num_unindexed_rows", 0) or 0))
        except Exception:
            pass
        except BaseException as exc:  # a Rust panic in the stats read must not abort the pass
            if not is_lance_panic(exc):
                raise
            self.lancedb_degraded_reason = f"index stats (Rust panic caught): {type(exc).__name__}: {exc}"
        return pending >= lance_optimize_threshold(table_rows)

    def _guarded_lance_call(self, label: str, call: Callable[[], Any]) -> bool:
        """Run one Lance maintenance call; a failure or a Rust panic degrades, never raises.

        Final review I-1: pyo3's PanicException derives from BaseException, so a plain
        `except Exception` would let a panic abort /reindex or /sync after memory.json was
        saved. KeyboardInterrupt and SystemExit still propagate.
        """
        try:
            call()
            return True
        except Exception as exc:
            self.lancedb_degraded_reason = f"{label}: {type(exc).__name__}: {exc}"
        except BaseException as exc:
            if not is_lance_panic(exc):
                raise
            self.lancedb_degraded_reason = f"{label} (Rust panic caught): {type(exc).__name__}: {exc}"
        return False

    def _drop_fts_indexes(self) -> None:
        for index in self._table.list_indices():
            if [str(column) for column in getattr(index, "columns", []) or []] == ["text"]:
                self._table.drop_index(index.name)

    def _optimize_lancedb(self) -> None:
        """Compact the fragments and fold new rows into the indexes after a bulk pass.

        The FTS index is dropped first and rebuilt after: lance-index 7.0.0 (lancedb
        0.33) panics in `optimize()` while merging rows updated in place into the
        inverted index (`builder.rs:856 index out of bounds`, printed to stderr even when
        caught), with or without positions. A full FTS rebuild avoids that path; a run
        that stops in between gets the index back on the next connect (`_ensure_indexes`).
        The plain optimize() path is kept but disabled (LANCE_PLAIN_OPTIMIZE_VERSION).
        Each Lance call is guarded, Rust panics included: the JSON index is already
        saved and the bulk pass always completes.
        """
        self._lance_writes_pending = False
        self._lance_rows_written = 0
        if self._table is None:
            return
        if not lancedb_needs_fts_rebuild():
            self._guarded_lance_call("optimize unavailable", self._table.optimize)
            return
        # Workaround for a lance-index panic seen on lancedb 0.33 (lance-index 7.0.0).
        self._guarded_lance_call("FTS index not dropped before optimize", self._drop_fts_indexes)
        self._guarded_lance_call("optimize unavailable", self._table.optimize)
        self._ensure_fts_index(replace=True)

    def index_trace_edges(self, edges: list[dict[str, Any]]) -> None:
        if self.data.get("trace_edges") == edges and self.path.exists():
            return  # IMP-330: nothing changed, keep the file as it is
        self.data["trace_edges"] = edges
        self._save()

    def _from_retired(self, item: dict[str, Any], retired: set[str]) -> bool:
        return bool(retired) and memory_key(self.project_id, item.get("source_path") or item.get("file_path")) in retired

    def forget_sources(self, keys: set[str]) -> list[str]:
        """IMP-341: remove every artifact whose file is one of `keys`, from JSON and LanceDB.

        Only memory rows go: the file, its graph node and its source row stay.
        0.53.0 (D2): retired/superseded client sources no longer come here (they are
        marked by `mark_sources`); the remaining caller (change_backlog's rerun) drops
        derived rows that it regenerates right after.
        """
        removed = sorted(
            {str(artifact["artifact_id"]) for artifact in self.data.get("artifacts", []) if self._from_retired(artifact, keys)}
            | {str(chunk["artifact_id"]) for chunk in self.data.get("chunks", []) if self._from_retired(chunk, keys)}
        )
        if not removed:
            return []
        gone = set(removed)
        self.data["artifacts"] = [item for item in self.data.get("artifacts", []) if item.get("artifact_id") not in gone]
        self.data["chunks"] = [item for item in self.data.get("chunks", []) if item.get("artifact_id") not in gone]
        self._save()
        for artifact_id in removed:
            self._upsert_lancedb_chunks(artifact_id)  # no chunks left: deletes its rows
        return removed

    def mark_sources(self, statuses: dict[str, dict[str, Any]]) -> list[str]:
        """0.53.0 (D2): set status / `invalid_at` / `superseded_by` on the rows read from these files.

        `statuses` maps a `memory_key` to `{"status", "invalid_at", "superseded_by"}`
        (`source_status_marks`). Nothing is removed: a retired or superseded source keeps
        its rows, marked, and a source back to current is marked `active` with
        `invalid_at` cleared. `invalid_at` is the registry's event time when the mark
        carries one (every retire/supersede since 0.53.0); otherwise a row already
        carrying the mark keeps its `invalid_at`, and a new mark gets the time of
        marking. A current row stays as
        it is when the mark is `active` (a `contradicted` row is not reset). JSON first,
        then the LanceDB rows through the upsert. Returns the artifact ids it changed.
        """
        if not statuses:
            return []
        now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        changed: set[str] = set()
        keys: dict[object, str] = {}  # one path spelling per file, not per chunk
        for item in (*self.data.get("artifacts", []), *self.data.get("chunks", [])):
            path = item.get("source_path") or item.get("file_path")
            if path not in keys:
                keys[path] = memory_key(self.project_id, path)
            mark = statuses.get(keys[path])
            if mark is None:
                continue
            target = str(mark.get("status") or "active")
            current = str(item.get("status") or "active")
            if target == "active":
                if current in CURRENT_STATUSES and not item.get("invalid_at") and not item.get("superseded_by"):
                    continue
                update = {"status": "active", "invalid_at": None, "superseded_by": None}
            else:
                kept = item.get("invalid_at") if current == target else None
                update = {
                    "status": target,
                    "invalid_at": mark.get("invalid_at") or kept or now,
                    "superseded_by": mark.get("superseded_by") if target == "superseded" else None,
                }
            if all(item.get(field) == value for field, value in update.items()):
                continue
            item.update(update)
            changed.add(str(item.get("artifact_id")))
        if not changed:
            return []
        self._save()
        for artifact_id in sorted(changed):
            self._upsert_lancedb_chunks(artifact_id)
        return sorted(changed)

    def marked_artifact_ids(self, statuses: tuple[str, ...] = ("superseded", "retired")) -> list[str]:
        """The artifact ids with a row in one of these statuses (0.53.0: what /reindex reports)."""
        return sorted({str(c.get("artifact_id")) for c in self.data.get("chunks", []) if c.get("status") in statuses})

    def forget_artifacts(self, artifact_ids: set[str]) -> list[str]:
        """IMP-410: remove the artifacts with these ids, from JSON and LanceDB; returns the ids it removed.

        0.53.0 (D2) ruling: this is NOT how a client source leaves memory (that is
        `mark_sources`: rows are marked, never deleted). The callers (decision_memory's
        stale decision docs, change_backlog's rerun) drop Sentinel-derived rows that are
        being regenerated from the JSON authority right after, so a real removal is right.
        """
        gone = {str(i) for i in artifact_ids}
        removed = sorted(
            {str(a["artifact_id"]) for a in self.data.get("artifacts", []) if a.get("artifact_id") in gone}
            | {str(c["artifact_id"]) for c in self.data.get("chunks", []) if c.get("artifact_id") in gone}
        )
        if not removed:
            return []
        keep = set(removed)
        self.data["artifacts"] = [i for i in self.data.get("artifacts", []) if i.get("artifact_id") not in keep]
        self.data["chunks"] = [i for i in self.data.get("chunks", []) if i.get("artifact_id") not in keep]
        self._save()
        for artifact_id in removed:
            self._upsert_lancedb_chunks(artifact_id)
        return removed

    def retrieve(
        self,
        query: str,
        workflow: str,
        limit: int = 5,
        artifact_type: str | None = None,
        domain: str | None = None,
        trace_id: str | None = None,
        iteration_min: int = 1,
        status: str | None = None,
        language: str | None = None,
        sensitivity: str | None = None,
        section: str | None = None,
        max_chars: int | None = None,
        summary_only: bool = False,
        order: str = "relevance",
        recency_weight: float | None = None,
        as_of: str | None = None,
        include_history: bool = False,
        kind: str | None = None,
        change_id: str | None = None,
        client_id: str | None = None,
        include_kb: bool = False,
    ) -> list[dict[str, Any]]:
        # 0.53.0 (D2): by default only current rows (active, contradicted); an explicit
        # status, `include_history` or `as_of` reach the marked ones. One filter decides
        # for both backends; a retired source's legacy unmarked rows count as retired.
        self._require_known_change(change_id)
        filters = retrieve_filters(
            self.project_id,
            artifact_type=artifact_type,
            domain=domain,
            trace_id=trace_id,
            iteration_min=iteration_min,
            status=status,
            language=language,
            sensitivity=sensitivity,
            section=section,
            as_of=as_of,
            include_history=include_history,
            kind=kind,
            change_id=change_id,
            client_id=client_id,
            **legacy_mark_keys(self.project_id),
        )
        filters["include_kb"] = bool(include_kb)  # 0.57.0: KB pieces join only where the caller opts in
        lancedb_candidates = self._lancedb_candidates(query, limit=max(limit * 4, 20), filters=filters)
        query_tokens = set(tokenize(lexical_text(query)))  # R24: a query composed from a document quotes its paths too
        query_vector = text_vector(lexical_text(query))
        query_embedding = self.embedder.embed(query)
        # IMP-124: when LanceDB is active, the candidate set is generated by ANN
        # (vector) + FTS instead of an unconditional JSON full-scan, so the VDB
        # contributes recall and scale rather than only re-ranking. The JSON store
        # stays the SSoT for verbatim content/metadata and the fallback: if LanceDB
        # is absent, or returns nothing (empty table / mid-query degradation), or its
        # candidates don't resolve to known chunks (stale rows), we fall back to the
        # full scan so no SSoT chunk becomes unreachable.
        all_chunks = self.data.get("chunks", [])
        chunks_by_id = {chunk["chunk_id"]: chunk for chunk in all_chunks}
        candidate_chunks = all_chunks
        self.last_candidate_source = "json-fullscan"
        if self._table is not None and lancedb_candidates:
            ann_chunks = [chunks_by_id[cid] for cid in sorted(lancedb_candidates) if cid in chunks_by_id]
            # 0.53.0: a query that reaches marked rows (as_of, history, a non-current
            # status) has no status clause in the prefilter, so the candidates may all
            # fall outside its window; legacy unmarked rows of retired/superseded sources
            # pass the prefilter as current and are dropped only in Python. Fewer passing
            # candidates than `limit` in either case: scan JSON.
            reaches_marked = (
                filters["as_of_time"] is not None
                or filters["include_history"]
                or (filters["status"] is not None and filters["status"] not in CURRENT_STATUSES)
                or bool(filters["retired_keys"])
                or bool(filters["superseded_keys"])
            )
            if reaches_marked and sum(1 for chunk in ann_chunks if chunk_passes_filters(chunk, filters)) < limit:
                ann_chunks = []
            if ann_chunks:
                candidate_chunks = ann_chunks
                self.last_candidate_source = "lancedb-ann"
        scored = []
        for chunk in candidate_chunks:
            if not chunk_passes_filters(chunk, filters):
                continue
            # Score against the contextualized text (situational prefix + chunk) so the
            # prefix lifts lexical/FTS/semantic recall; the verbatim chunk text is still
            # what gets returned and cited (IMP-122).
            index_text = chunk.get("context_text") or chunk["text"]
            lexical_index = lexical_text(index_text)
            overlap = len(query_tokens.intersection(tokenize(lexical_index))) / max(len(query_tokens), 1)
            lexical = max(overlap, cosine(query_vector, text_vector(lexical_index)))
            lancedb_signal = lancedb_candidates.get(chunk["chunk_id"], {})
            vector = float(lancedb_signal.get("score", 0.0))
            local_embedding = 0.0
            if self.embedder_status.semantic and chunk.get("embedding_version") == self.embedder_status.version:
                local_embedding = embedding_cosine(query_embedding, chunk.get("embedding", []))
            workflow_boost = 0.05 if workflow.lower() in index_text.lower() else 0.0
            score = lexical + vector + local_embedding + workflow_boost
            if score > 0:
                row = {"score": round(score, 4), **chunk}
                row.pop("embedding", None)
                # The situational prefix is an indexing aid only; never expose it to the agent.
                row.pop("context_text", None)
                row["why_retrieved"] = why_retrieved(
                    lexical,
                    vector,
                    local_embedding,
                    workflow_boost,
                    artifact_type,
                    domain,
                    trace_id,
                    self.embedder_status.name,
                    lancedb_signal.get("vector_rank"),
                    lancedb_signal.get("fts_rank"),
                )
                # 0.53.0 (D2): every hit says where it stands in time.
                row["status"] = chunk_status(chunk, filters)
                row["valid_from"] = chunk.get("valid_from") or chunk.get("indexed_at")
                row["invalid_at"] = chunk.get("invalid_at")
                row["superseded_by"] = chunk.get("superseded_by")
                note = status_reason(chunk, row["status"])
                if note:
                    row["why_retrieved"] = f"{row['why_retrieved']}; {note}"
                if summary_only:
                    row["text"] = row["summary"]
                    row["content"] = row["summary"]
                row["read_plan"] = {
                    # IMP-308: context packs and backlog anchors cite it; repo-relative.
                    "source_path": workspace_citation(self.project_id, row.get("source_path", row.get("file_path", ""))),
                    "section_path": row.get("section_path", ""),
                    "line_start": int(row.get("line_start", 0) or 0),
                    "line_end": int(row.get("line_end", 0) or 0),
                }
                scored.append(row)
        # IMP-123: deterministic recency + domain-coverage re-score over the merged
        # shortlist before truncation, so fresh context wins lexical ties. Callers
        # that select context by pure relevance (e.g. the backlog execution-contract,
        # where "which surfaces are affected" must not be swayed by ingestion
        # freshness) pass recency_weight=0.0 to drop the wall-clock-derived recency
        # signal, which also makes that retrieval fully deterministic.
        rescored = apply_recency_coverage_rescore(
            scored,
            query_tokens,
            recency_weight=RECENCY_WEIGHT if recency_weight is None else recency_weight,
        )
        # IMP-126: optional recency-first ordering exposes the temporal dimension to
        # retrieval. Default "relevance" keeps the IMP-123 score ordering unchanged;
        # "recency" sorts the same shortlist newest-first (score breaks ties).
        if order == "recency":
            rescored = sorted(
                rescored,
                key=lambda row: (_recency_key(row), row["score"], row["chunk_id"]),
                reverse=True,
            )
        results = rescored[:limit]
        if max_chars is not None:
            results = apply_char_budget(results, max_chars)
        return results

    def _lancedb_candidates(
        self,
        query: str,
        limit: int,
        artifact_type: str | None = None,
        domain: str | None = None,
        iteration_min: int = 1,
        status: str | None = None,
        language: str | None = None,
        sensitivity: str | None = None,
        section: str | None = None,
        trace_id: str | None = None,
        filters: dict[str, Any] | None = None,
    ) -> dict[str, dict[str, float | int]]:
        """ANN + FTS candidates under the prefilter; `filters` (retrieve_filters) wins over the loose kwargs.

        Every candidate still goes through `chunk_passes_filters` in retrieve(): the
        `where` clause only narrows the search, never more than the Python filter.
        """
        if self._table is None:
            return {}
        if filters is None:
            filters = retrieve_filters(
                self.project_id, artifact_type=artifact_type, domain=domain, trace_id=trace_id,
                iteration_min=iteration_min, status=status, language=language, sensitivity=sensitivity, section=section,
            )
        where = lancedb_where(
            self.project_id,
            artifact_type=filters["artifact_type"],
            domain=filters["domain"],
            trace_id=filters["trace_id"],
            iteration_min=filters["iteration_min"],
            status=filters["status"],
            language=filters["language"],
            sensitivity=filters["sensitivity"],
            section=filters["section"],
            as_of=filters["as_of"],
            include_history=filters["include_history"],
            legacy_retired=bool(filters["retired_keys"]),
            legacy_superseded=bool(filters.get("superseded_keys")),
            kind=filters.get("kind"),
            change_id=filters.get("change_id"),
            client_id=filters.get("client_id"),
        )
        candidates: dict[str, dict[str, float | int]] = {}
        try:
            rows = self._table.search(self.embedder.embed(query)).where(where, prefilter=True).limit(limit).to_list()
            for rank, row in enumerate(rows, start=1):
                if row.get("project_id") != self.project_id or row.get("chunk_id") == "__bootstrap__":
                    continue
                chunk_id = row["chunk_id"]
                candidates.setdefault(chunk_id, {"score": 0.0})
                candidates[chunk_id]["vector_rank"] = rank
                candidates[chunk_id]["score"] = float(candidates[chunk_id]["score"]) + reciprocal_rank(rank)
        except Exception as exc:
            self.lancedb_degraded_reason = f"vector search unavailable: {type(exc).__name__}: {exc}"

        if self.fts_ready:
            try:
                rows = self._table.search(query, query_type="fts").where(where, prefilter=True).limit(limit).to_list()
                for rank, row in enumerate(rows, start=1):
                    if row.get("project_id") != self.project_id or row.get("chunk_id") == "__bootstrap__":
                        continue
                    chunk_id = row["chunk_id"]
                    candidates.setdefault(chunk_id, {"score": 0.0})
                    candidates[chunk_id]["fts_rank"] = rank
                    candidates[chunk_id]["score"] = float(candidates[chunk_id]["score"]) + reciprocal_rank(rank)
            except Exception as exc:
                self.lancedb_degraded_reason = f"FTS search unavailable: {type(exc).__name__}: {exc}"

        for payload in candidates.values():
            payload["score"] = round(float(payload.get("score", 0.0)) * 10, 6)
        return candidates

    def build_context_pack(
        self,
        query: str,
        workflow: str,
        limit: int = 5,
        artifact_type: str | None = None,
        domain: str | None = None,
        trace_id: str | None = None,
        iteration_min: int = 1,
        status: str | None = None,
        language: str | None = None,
        sensitivity: str | None = None,
        section: str | None = None,
        max_chars: int | None = None,
        summary_only: bool = False,
        order: str = "relevance",
        as_of: str | None = None,
        include_history: bool = False,
        kind: str | None = None,
        change_id: str | None = None,
        client_id: str | None = None,
        include_kb: bool = False,
    ) -> dict[str, Any]:
        results = self.retrieve(
            query,
            workflow,
            limit,
            artifact_type,
            domain,
            trace_id,
            iteration_min,
            status,
            language,
            sensitivity,
            section,
            max_chars,
            summary_only,
            order,
            as_of=as_of,
            include_history=include_history,
            kind=kind,
            change_id=change_id,
            client_id=client_id,
            include_kb=include_kb,
        )
        pack = {
            "project_id": self.project_id,
            "workflow": workflow,
            "query": query,
            "backend": self.backend,
            "backend_degradation_reason": self.lancedb_degraded_reason or None,
            "candidate_source": self.last_candidate_source,
            "embedder": {
                "name": self.embedder_status.name,
                "level": self.embedder_status.level,
                "version": self.embedder_status.version,
                "dimensions": self.embedder_status.dimensions,
            },
            "filters": {
                "artifact_type": artifact_type,
                "domain": domain,
                "trace_id": trace_id,
                "iteration_min": iteration_min,
                "status": status,
                "language": language,
                "sensitivity": sensitivity,
                "section": section,
                "max_chars": max_chars,
                "summary_only": summary_only,
                "order": order,
                "as_of": normalize_as_of(as_of),
                "include_history": include_history,
                # H29a (spec §8): only the scope filters asked for (a pack without them keeps its 0.54 shape).
                **{name: value for name, value in zip(("kind", "change_id", "client_id"),
                                                      normalize_scope_filters(kind, change_id, client_id)) if value},
            },
            "source_hashes": sorted({row.get("source_hash", "") for row in results if row.get("source_hash")}),
            "results": results,
        }
        safe_workflow = re.sub(r"[^A-Za-z0-9_-]+", "-", workflow).strip("-") or "context"
        pack_path = layout.artifact_path(workspace_path(self.project_id), "packs_dir") / f"{safe_workflow}.json"
        write_json(pack_path, pack)
        pack["path"] = str(pack_path.as_posix())
        return pack

    def _require_known_change(self, change_id: str | None) -> None:
        """B5: `--change CHG-nnn` names a change of the project; an unknown one is refused like every --change command."""
        normalized = (change_id or "").strip().upper()
        if normalized and _CHANGE_ID_RE.fullmatch(normalized):  # a malformed id keeps its own refusal below
            from .changes import get_change

            get_change(self.project_id, normalized)

    def build_change_timeline(
        self,
        limit: int | None = None,
        artifact_type: str | None = None,
        trace_id: str | None = None,
        include_history: bool = False,
        kind: str | None = None,
        change_id: str | None = None,
        client_id: str | None = None,
    ) -> dict[str, Any]:
        """IMP-126: read-only episodic timeline of "what changed and when".

        Derives a chronological view from the chunks already indexed for changes,
        their impact/metabolism trail, and interactions — newest first by the same
        deterministic recency key used by the re-score (iteration, then
        ``event_at``, then ``index_seq``; KB-08). It reuses ``iteration``/timestamps without persisting new
        state or duplicating the graph, and works identically in both backends
        because it reads the JSON source of truth. 0.53.0 (D2): current rows only,
        unless `include_history` (each event then carries its status).
        """
        self._require_known_change(change_id)
        episodic = {artifact_type} if artifact_type else EPISODIC_ARTIFACT_TYPES
        events_by_artifact: dict[str, dict[str, Any]] = {}
        filters = retrieve_filters(
            self.project_id, trace_id=trace_id, include_history=include_history,
            kind=kind, change_id=change_id, client_id=client_id,  # H29a (spec §8)
            **legacy_mark_keys(self.project_id),  # IMP-341 / 0.53.0
        )
        for chunk in self.data.get("chunks", []):
            if chunk.get("artifact_type") not in episodic or not chunk_passes_filters(chunk, filters):
                continue
            artifact_id = str(chunk.get("artifact_id", ""))
            # One event per artifact; the first chunk carries the heading/title.
            if artifact_id in events_by_artifact:
                continue
            events_by_artifact[artifact_id] = {
                "artifact_id": artifact_id,
                "artifact_type": chunk.get("artifact_type", ""),
                "title": chunk.get("title", ""),
                "indexed_at": chunk.get("indexed_at", ""),
                "event_at": chunk.get("event_at") or chunk.get("valid_from") or chunk.get("indexed_at", ""),
                "index_seq": int(chunk.get("index_seq", 0) or 0),
                "iteration": int(chunk.get("iteration", 1) or 1),
                "trace_ids": list(chunk.get("trace_ids", []) or []),
                "domain": chunk.get("domain", ""),
                "section_path": chunk.get("section_path", ""),
                "source_path": chunk.get("source_path", chunk.get("file_path", "")),
                "summary": chunk.get("summary", ""),
                "status": chunk_status(chunk, filters),
            }
        events = sorted(
            events_by_artifact.values(),
            key=lambda event: (_recency_key(event), event["artifact_id"]),
            reverse=True,
        )
        if limit is not None:
            events = events[:limit]
        return {
            "project_id": self.project_id,
            "backend": self.backend,
            "count": len(events),
            "events": events,
        }

    def build_focus_pack(
        self,
        workflow: str,
        query: str,
        *,
        limit: int = 5,
        max_chars: int = 1200,
        summary_chars: int = 240,
        global_budget_chars: int = 0,
        artifact_type: str | None = None,
        domain: str | None = None,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """IMP-127: emit a focused, pointer-only context pack for a high-volume flow.

        Brings the progressive-disclosure pattern (retrieve + ``summary_only`` +
        budget) to flows like ``/sync`` and discovery that historically read whole
        artifacts. The pack carries only summaries plus ``read_plan`` pointers (no
        verbatim body), respects a global character budget, and de-duplicates
        repeated chunks. It degrades gracefully: without LanceDB or a semantic
        model the underlying ``retrieve`` still returns lexical hits; if nothing is
        retrievable the pack is simply empty (no error).
        """
        results = self.retrieve(
            query,
            workflow,
            limit=limit,
            artifact_type=artifact_type,
            domain=domain,
            trace_id=trace_id,
            max_chars=max_chars,
            summary_only=True,
        )
        pointers = [
            {
                "artifact_id": row.get("artifact_id", "N/A"),
                "artifact_type": row.get("artifact_type", "artifact"),
                "domain": row.get("domain", "unknown"),
                "section_path": row.get("section_path", ""),
                "chunk_id": row.get("chunk_id", ""),
                "summary": str(row.get("summary", row.get("text", "")))[:summary_chars],
                "why_retrieved": row.get("why_retrieved", ""),
                "trace_ids": row.get("trace_ids", []),
                "read_plan": row.get("read_plan", {}),
            }
            for row in results
        ]
        sections = {"focus": {"results": pointers}}
        disclosure_budget = apply_pack_disclosure_budget(sections, global_budget_chars)
        pointers = sections["focus"]["results"]
        pack = {
            "project_id": self.project_id,
            "workflow": workflow,
            "query": query,
            "backend": self.backend,
            "candidate_source": self.last_candidate_source,
            "count": len(pointers),
            "disclosure_budget": disclosure_budget,
            "pointers": pointers,
        }
        safe_workflow = re.sub(r"[^A-Za-z0-9_-]+", "-", workflow).strip("-") or "context"
        # IMP-361: the callers pass `sync_focus` / `discovery_focus`; the file is `sync_focus.json`,
        # not `sync_focus_focus.json`. An older doubled-name pack is left as is (the only reader,
        # the retrieval gate in protocols.py, matches any `*_focus.json`).
        stem = safe_workflow if safe_workflow.endswith("_focus") else f"{safe_workflow}_focus"
        pack_path = layout.artifact_path(workspace_path(self.project_id), "packs_dir") / f"{stem}.json"
        write_json(pack_path, pack)
        pack["path"] = str(pack_path.as_posix())
        return pack


def apply_pack_disclosure_budget(sections: dict[str, Any], global_budget_chars: int = 0) -> dict[str, Any]:
    """IMP-127: progressive-disclosure budgeting across a multi-section pack.

    Two token-saving passes over the per-section ``results`` (processed in
    declaration order, so earlier sections win):

    1. **Cross-section dedup** — a chunk already shown in an earlier section is
       dropped from later sections ("no repite chunks entre secciones").
    2. **Global character ceiling** — once the cumulative summary length crosses
       ``global_budget_chars`` (when > 0), further chunks are dropped.

    To avoid starving coverage, each section always keeps at least its first
    (strongest) result even if it is a duplicate or over budget; only the
    *additional* repeats/overflow are trimmed. Mutates each section's ``results``
    in place, annotates per-section ``disclosure_deduped``/``disclosure_truncated``
    counts, and returns a budget summary for the pack.
    """
    seen_chunks: set[str] = set()
    used_chars = 0
    deduped_total = 0
    truncated_total = 0
    kept_total = 0
    for section in sections.values():
        kept: list[dict[str, Any]] = []
        section_deduped = 0
        section_truncated = 0
        for row in section.get("results", []):
            chunk_id = str(row.get("chunk_id") or "")
            summary_len = len(str(row.get("summary", "")))
            is_dup = bool(chunk_id) and chunk_id in seen_chunks
            over_budget = bool(global_budget_chars) and used_chars + summary_len > global_budget_chars
            # Keep at least one result per section that had evidence; trim the rest.
            if (is_dup or over_budget) and kept:
                if is_dup:
                    section_deduped += 1
                else:
                    section_truncated += 1
                continue
            if chunk_id:
                seen_chunks.add(chunk_id)
            used_chars += summary_len
            kept_total += 1
            kept.append(row)
        section["results"] = kept
        section["disclosure_deduped"] = section_deduped
        section["disclosure_truncated"] = section_truncated
        deduped_total += section_deduped
        truncated_total += section_truncated
    return {
        "global_budget_chars": global_budget_chars,
        "used_chars": used_chars,
        "kept_chunks": kept_total,
        "deduped_chunks": deduped_total,
        "truncated_chunks": truncated_total,
    }


def with_memory_paths(data: dict[str, Any], convert: Callable[[object], str]) -> dict[str, Any]:
    """A copy of the memory `data` with `convert` applied to each artifact and chunk path (IMP-301)."""

    def mapped(item: dict[str, Any]) -> dict[str, Any]:
        changes = {key: convert(item[key]) for key in MEMORY_PATH_KEYS if item.get(key)}
        return {**item, **changes} if changes else item

    return {
        **data,
        "artifacts": [mapped(item) for item in data.get("artifacts", [])],
        "chunks": [mapped(item) for item in data.get("chunks", [])],
    }


def reindex_workspace(project_id: str, full: bool = False, optimize: bool = False) -> dict[str, Any]:
    """Index every graph node, decision and context-folder file; mark retired/superseded rows.

    `optimize` (the explicit /reindex command) or `full` compacts the LanceDB table
    whatever was written; the implicit reindexes of other commands optimize only past
    `lance_optimize_threshold`.
    """
    from .core.state import migrate_paths
    from .core.graph import load_graph

    # IMP-301: rewrite the absolute paths a 0.9.0 (or moved) workspace still carries,
    # then read the graph with each path resolved against the current folder.
    migrate_paths(project_id)
    graph = load_graph(project_id)
    broker = ContextBroker(project_id)
    # 0.53.0 (D2): every file is indexed, then the rows of retired and superseded
    # sources are marked (never skipped nor removed), so `--full` from an empty
    # memory reproduces the marks and `--current` brings a source back.
    with broker.deferred_saves(optimize=optimize or full):
        indexed, skipped, duplicates = _reindex_nodes(broker, project_id, graph, full)
        from .decision_memory import index_change_decisions

        decisions = index_change_decisions(project_id, broker=broker, full=full)  # IMP-410
        indexed = [*indexed, *decisions["indexed"]]
        skipped = [*skipped, *decisions["skipped"]]
        # H29b R2 (R-7): the pieces ledger is refreshed here too; the table and the KB- documents are derived from it.
        # A failure of this derived index never fails /reindex.
        try:
            from .knowledge.refresh import refresh_kb

            refresh_kb(project_id, broker, force=True, full=full)
            from .protocols import record_missing_kb_lookups

            record_missing_kb_lookups(project_id)  # M5: /reindex records the lookups the gate asks for
        except Exception as exc:  # noqa: BLE001 - memory is retrieval, never authority
            print(f"sentinel warning: could not refresh the knowledge pieces ({exc}); run /reindex {project_id}.",
                  file=sys.stderr)
        broker.mark_sources(source_status_marks(project_id))
    return {
        "project_id": project_id,
        "indexed": indexed,
        "skipped": skipped,
        "count": len(indexed),
        "embedded_count": len(indexed),
        "skipped_count": len(skipped),
        # KB-07: context-folder files left out because a graph node or an earlier
        # file already indexes the same content (their CTX ids).
        "duplicates": duplicates,
        # Compatible keys (IMP-341): the ids of retired sources (marked, not served by
        # default) and every id marked non-current (retired or superseded).
        "retired_skipped": broker.marked_artifact_ids(("retired",)),
        "retired_removed": broker.marked_artifact_ids(),
        "full": full,
    }


# Node types that are never indexed by design (see /health): acceptance criteria live
# inside their story; a source synthesis repeats already-indexed raw sources (IMP-160).
NOT_INDEXED_NODE_TYPES = frozenset({"acceptance_criteria", "source_synthesis"})


def index_unindexed_nodes(project_id: str) -> list[str]:
    """IMP-369: index the graph nodes a command added without indexing them.

    /story-status (CHG, EV), /stakeholders --add (DISC) and other commands add a
    graph node and left it out of memory, so /health turned DIRTY ("CHG-007 is
    not indexed in memory.") until a manual /reindex. Postflight calls this after
    every mutating command. It reads the memory index first and builds a broker
    only when a node is missing, so a command that indexed its own nodes pays
    nothing.
    """
    from .core.graph import load_graph

    data = with_memory_paths(read_json(memory_path(project_id), {"chunks": [], "artifacts": [], "trace_edges": []}),
                             lambda value: workspace_absolute(project_id, value))
    indexed = {item.get("source_path") for item in data.get("artifacts", []) if isinstance(item, dict)}
    missing = [
        node for node in load_graph(project_id).get("nodes", [])
        if node.get("path") and node["path"] not in indexed and node.get("type") not in NOT_INDEXED_NODE_TYPES
        # Client sources are indexed only by /ingest, /sync and /reindex, so a
        # source brought back with /sources --current returns on the next /reindex.
        and node.get("type") not in CLIENT_SOURCE_NODE_TYPES
        and Path(node["path"]).is_file() and Path(node["path"]).suffix.lower() in INDEXABLE_SUFFIXES
    ]
    if not missing:
        return []
    broker = ContextBroker(project_id)
    done: list[str] = []
    with broker.deferred_saves():
        for node in missing:
            path = Path(node["path"])
            broker.index_artifact(
                node["id"],
                node.get("type", "artifact"),
                path,
                path.read_text(encoding="utf-8"),
                domain=node.get("domain", "product"),
                trace_ids=[node["id"]],
                client_source=node.get("type") in CLIENT_SOURCE_NODE_TYPES,
            )
            done.append(node["id"])
        broker.mark_sources(source_status_marks(project_id))  # 0.53.0 (D2)
    return done


def _reindex_nodes(
    broker: ContextBroker, project_id: str, graph: dict[str, Any], full: bool
) -> tuple[list[str], list[str], list[str]]:
    indexed: list[str] = []
    skipped: list[str] = []
    rows: dict[str, dict[str, Any]] | None = None
    base = workspace_path(project_id)
    for node in graph.get("nodes", []):
        path_value = node.get("path")
        if not path_value:
            continue
        # IMP-160: the per-source synthesis is composed of verbatim citations of
        # already-indexed raw sources; indexing it would duplicate that evidence
        # and let the derived document displace the real source in the retrieval
        # shortlist. Its graph node carries the lineage; memory skips it.
        if node.get("type") == "source_synthesis":
            continue
        path = Path(path_value)
        if not path.exists():
            continue
        if path.suffix.lower() in INDEXABLE_SUFFIXES:
            text = path.read_text(encoding="utf-8")
        else:
            # 0.58.0 (A2): a `.docx` source node (/sync's EVT) is read through its current row's valid extraction, so
            # it carries the row's provenance; with none it is left as it is
            if rows is None:
                rows = source_rows_by_file(project_id)
            extracted = _row_extraction(project_id, base, path, rows)
            if extracted is None:
                continue
            text = extracted
        changed = broker.index_artifact(
            node["id"],
            node.get("type", "artifact"),
            path,
            text,
            domain=node.get("domain", "product"),
            trace_ids=[node["id"]],
            skip_unchanged=not full,
            client_source=node.get("type") in CLIENT_SOURCE_NODE_TYPES,
        )
        if changed:
            indexed.append(node["id"])
        else:
            skipped.append(node["id"])
    context_result = index_context_folders(project_id, broker, full=full, mark=False)
    indexed.extend(context_result["indexed"])
    skipped.extend(context_result["skipped"])
    broker.index_trace_edges(graph.get("edges", []))
    return indexed, skipped, context_result["duplicates"]


# IMP-345: brokers shared inside shared_brokers(), one per memory index.
_SHARED_BROKERS: dict[str, ContextBroker] = {}
_SHARED_DEPTH = 0


@contextmanager
def shared_brokers() -> Iterator[None]:
    """IMP-345: inside this block, shared_broker() hands out one broker per project.

    Building a broker loads the embedder and opens LanceDB; /specs and /backlog
    used to build one per artifact or story. The shared broker rereads the
    JSON index when another broker wrote it meanwhile (refresh_if_changed()).
    """
    global _SHARED_DEPTH
    _SHARED_DEPTH += 1
    try:
        yield
    finally:
        _SHARED_DEPTH -= 1
        if not _SHARED_DEPTH:
            _SHARED_BROKERS.clear()


def shared_broker(project_id: str) -> ContextBroker:
    """IMP-345: the broker of the open shared_brokers() block, or a new one outside it."""
    if not _SHARED_DEPTH:
        return ContextBroker(project_id)
    key = str(memory_path(project_id).resolve())
    broker = _SHARED_BROKERS.get(key)
    if broker is None:
        broker = _SHARED_BROKERS[key] = ContextBroker(project_id)
    else:
        broker.refresh_if_changed()
    return broker


def init_lancedb(project_id: str) -> dict[str, str]:
    broker = ContextBroker(project_id)
    return {"project_id": project_id, "backend": broker.backend, "table": broker.table_name}


def ingest_file(file_path: Path, project_id: str, domain: str, item_type: str, iteration: int = 1) -> str:
    broker = ContextBroker(project_id)
    artifact_id = context_artifact_id(project_id, file_path)
    broker.index_artifact(
        artifact_id,
        item_type,
        file_path,
        file_path.read_text(encoding="utf-8"),
        domain=domain,
        trace_ids=[artifact_id],
        iteration=iteration,
    )
    return artifact_id


def hybrid_search(
    project_id: str,
    query: str,
    domains: list[str] | None = None,
    iteration_min: int = 1,
    limit: int = 12,
) -> list[dict[str, Any]]:
    broker = ContextBroker(project_id)
    if not domains:
        return broker.retrieve(query, "hybrid_search", limit=limit, iteration_min=iteration_min)
    results: list[dict[str, Any]] = []
    per_domain_limit = max(limit, 1)
    for domain in domains:
        results.extend(
            broker.retrieve(query, "hybrid_search", limit=per_domain_limit, domain=domain, iteration_min=iteration_min)
        )
    return sorted(results, key=lambda row: row["score"], reverse=True)[:limit]


def get_multi_domain_context(query: str, project_id: str, iteration_min: int = 1) -> dict[str, Any]:
    domains = ["business", "technical", "design", "quality", "product"]
    broker = shared_broker(project_id)  # IMP-345: one broker for the five lookups
    return {
        "project_id": project_id,
        "query": query,
        "iteration_min": iteration_min,
        "domains": {
            domain: broker.retrieve(
                query,
                "multi_domain_context",
                limit=4,
                domain=domain,
                iteration_min=iteration_min,
            )
            for domain in domains
        },
    }


def _source_trees(base: Path) -> list[Path]:
    """The folders that hold sources: `1_sources/` of the project and of each change (v2). The 0.5x layout (only
    `/migrate` reads it): the raw folder and the changes folder."""
    if layout.ACTIVE == "legacy":
        return layout.outermost([layout.sources_dir(base), layout.artifact_path(base, "changes_root")])
    trees = [layout.sources_dir(base)]
    for change in sorted((Path(base) / layout.DOORS[3]).glob("CHG-*")):
        if change.is_dir():
            trees.append(layout.sources_dir(base, change=change.name))
    return trees


def source_provenance(project_id: str, relative: str, row: dict[str, Any] | None) -> dict[str, Any]:
    """H29a (spec §8): `source_id`, `kind` and `role` of a file under `1_sources/`.

    The kind is the row's (the folder declared it when the row was registered; `/sources --kind` moves both); a file
    no row knows yet (dropped, not synced) takes the kind its folder declares. The role is the declared one (or the
    default role of a change's kind folder), `pedido` for the request `/ingest --change` registered, none for a
    Sentinel reading (harvest, cross) - as `source_registry.declared_role_files` says."""
    from .source_registry import is_harvested

    if row is None:
        return {"source_id": None, "kind": layout.kind_for_path(relative), "role": None}
    kind = str(row.get("kind") or "")
    if kind not in layout.kinds():
        kind = layout.kind_for_path(relative) or layout.UNSORTED
    events = row.get("events") or []
    change_request = bool(events) and isinstance(events[0], dict) and events[0].get("via") == "change_ingested"
    role = None if is_harvested(row) else (row.get("role") or ("pedido" if change_request else None))
    return {"source_id": row.get("id"), "kind": kind, "role": role}


def index_context_folders(
    project_id: str, broker: ContextBroker | None = None, full: bool = False, mark: bool = True
) -> dict[str, list[str]]:
    """Index the source files (`1_sources/` of the project and its changes) by their rows' kind; then (unless the
    caller marks once itself) mark retired/superseded sources (D2). The name is kept for its callers."""
    broker = broker or ContextBroker(project_id)
    with broker.deferred_saves():
        result = _index_context_folders(project_id, broker, full)
        if mark:
            broker.mark_sources(source_status_marks(project_id))
        return result


def _sentinel_output_paths(project_id: str, nodes: list[dict[str, Any]] | None = None) -> set[str]:
    """IMP-336: files in the context folders that Sentinel wrote itself (impact reports, digests…).

    Every other file there is client material (a raw or change copy, or a file the
    BA dropped in) and is indexed behind the injection shield. `nodes`: the graph
    nodes when the caller already read them.
    """
    if nodes is None:
        from .core.graph import load_graph

        nodes = load_graph(project_id).get("nodes", [])
    paths: set[str] = set()
    for node in nodes:
        if node.get("path") and node.get("type") not in CLIENT_SOURCE_NODE_TYPES:
            try:
                paths.add(str(Path(node["path"]).resolve()))
            except OSError:
                continue
    return paths


def _index_context_folders(project_id: str, broker: ContextBroker, full: bool) -> dict[str, list[str]]:
    """Index the source files as CTX artifacts, each file and each content once (KB-07).

    H29a (spec §8): every file under `1_sources/` (of the project and of each change) is indexed with the item type
    and domain of its source row's kind (`context_kind_spec`), never of its folder, and carries the row's
    `PROVENANCE_KEYS`. Change material has no domain of its own any more: its `change_id` is the filter. What is no
    row (Sentinel's outputs) is indexed through the graph, as before; `.sentinel/cache/` (unredacted originals) is
    never read. A non-text file (a `.docx`, project or linked) is indexed through its stored, redacted extraction,
    reached from its current row (0.58.0, A2: `_row_extraction`, `library.linked_text`), under the file's own path.

    A file that is a graph node already in memory is left to the node pass. A file whose stored (redacted, shielded)
    content equals an artifact a command indexed with its own id (a node, /sync's METABOLISM-LOG) or an earlier file
    of this pass is a copy of the same content: skipped and reported under `duplicates`. A CTX row such a file left
    from before is a derived index row, so it is dropped (`forget_artifacts`).
    """
    from .core.graph import load_graph

    base = workspace_path(project_id)
    indexed: list[str] = []
    skipped: list[str] = []
    duplicates: list[str] = []
    nodes = [node for node in load_graph(project_id).get("nodes", []) if node.get("path")]
    own_outputs = _sentinel_output_paths(project_id, nodes)
    node_by_key = {memory_key(project_id, node["path"]): str(node["id"]) for node in nodes}
    in_memory = {str(artifact.get("artifact_id")) for artifact in broker.data.get("artifacts", [])}
    # Seeded only with live rows indexed under their own id, never with this pass's CTX rows
    # (an old CTX row may name a file that is gone). A copy is only redundant next to a row
    # a default retrieve serves: a retired/superseded row (legacy marks included, as in
    # `chunk_status`) or a ghost row (its file deleted, or its path now another node's)
    # would leave the copy's content reachable only as non-current or broken.
    status_filters = retrieve_filters(project_id, **legacy_mark_keys(project_id))
    by_hash: dict[str, str] = {}
    for artifact in broker.data.get("artifacts", []):
        artifact_id = str(artifact.get("artifact_id") or "")
        if artifact_id.startswith("CTX-"):
            continue
        if not artifact.get("source_hash") or chunk_status(artifact, status_filters) not in CURRENT_STATUSES:
            continue
        path = artifact.get("source_path") or artifact.get("file_path")
        if not path or not Path(workspace_absolute(project_id, path)).is_file():
            continue
        owner = node_by_key.get(memory_key(project_id, path))
        if owner is not None and owner != artifact_id:
            continue
        by_hash.setdefault(str(artifact["source_hash"]), artifact_id)
    rows = source_rows_by_file(project_id)
    linked: dict[Path, dict[str, Any]] = {}
    texts: dict[Path, str] = {}  # 0.58.0 (A2): a non-text source is indexed through its stored extraction, keyed to its file
    for path, provenance, extracted in _linked_context_files(project_id, base):
        linked[path] = provenance
        if extracted is not None:
            texts[path] = extracted

    def context_files() -> Iterator[Path]:
        for tree in _source_trees(base):
            if tree.is_dir():
                for found in sorted(tree.rglob("*")):
                    if found.suffix.lower() in INDEXABLE_SUFFIXES and found.is_file():
                        yield found
                    elif found.is_file():
                        extracted = _row_extraction(project_id, base, found, rows)
                        if extracted is not None:
                            texts[found] = extracted
                            yield found
        yield from linked  # R-b (spec §6): the library files of the current linked rows, as their own sources

    for path in context_files():
        if path in linked:
            provenance = linked[path]
            artifact_id = linked_artifact_id(provenance["link_path"])
            provenance = {key: value for key, value in provenance.items() if key in PROVENANCE_KEYS}
        else:
            relative = path.relative_to(base).as_posix()
            provenance = source_provenance(project_id, relative, rows.get(memory_key(project_id, path)))
            artifact_id = context_artifact_id(project_id, path)
        artifact_type, domain = context_kind_spec(provenance["kind"])
        node_id = node_by_key.get(memory_key(project_id, path))
        if node_id and node_id != artifact_id and node_id in in_memory:
            duplicates.append(artifact_id)
            continue
        client_source = str(path.resolve()) not in own_outputs
        if path in texts:
            text = texts[path]
        else:
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue  # not UTF-8 text: never indexed (any file a person drops in `1_sources/` is read here)
        stored = memory_text(project_id, text, client_source)
        digest = content_hash(stored)
        first = by_hash.get(digest) if stored.strip() else None
        if first and first != artifact_id:
            duplicates.append(artifact_id)
            continue
        changed = broker.index_artifact(
            artifact_id,
            artifact_type,
            path,
            text,
            domain=domain,
            trace_ids=[artifact_id],
            skip_unchanged=not full,
            client_source=client_source,
            provenance=provenance,
        )
        by_hash.setdefault(digest, artifact_id)
        if changed:
            indexed.append(artifact_id)
        else:
            skipped.append(artifact_id)
    stale = set(duplicates) & in_memory
    if stale:
        broker.forget_artifacts(stale)
    return {"indexed": indexed, "skipped": skipped, "duplicates": duplicates}


def _row_extraction(project_id: str, base: Path, path: Path, rows: dict[str, dict[str, Any]]) -> str | None:
    """0.58.0 (A2): the text memory indexes for a non-text file of `1_sources/` (a `.docx`): the stored extraction of
    its CURRENT registry row (`secrets_scan.extraction_path(base, F-NN)`, reached from the row, never by walking
    `.sentinel/`), only while its `from_hash` is the file's hash. The artifact stays keyed to the file itself, so the
    row's retire/supersede marks and a deleted file (ghost) follow it. None: not such a file, no current row, no
    valid extraction (a hand edit, never registered), or an empty one. The extraction is the redacted text: the
    unredacted original (`.sentinel/cache/originals/`) is never read."""
    from .secrets_scan import extraction_backed, read_extraction

    if not extraction_backed(path):
        return None
    row = rows.get(memory_key(project_id, path))
    if row is None or str(row.get("validity") or "current") != "current" or not row.get("id"):
        return None
    text = read_extraction(base, str(row["id"]), path)
    return text if text and text.strip() else None


def _linked_context_files(project_id: str, base: Path) -> list[tuple[Path, dict[str, Any], str | None]]:
    """R-b (spec §6): the library files of the project's current linked rows that are still the pinned ones, each with
    its provenance (`linked: True`, the client of the link, the row's kind and role), its key (`link_path`) and, for a
    binary (`.docx`, 0.58.0 A2), the library extraction it is indexed through (`library.linked_text`; None for a text
    file, read by the caller). A file edited by hand is a candidate version, not indexed; a binary with no valid
    extraction is not indexed; a link to a file of another client never is."""
    from .evidence_scope import LINK_PINNED, link_state, linked_file, linked_rows
    from .library import linked_text
    from .secrets_scan import extraction_backed

    manifest = read_json(source_manifest_path(project_id), {})
    found: list[tuple[Path, dict[str, Any], str | None]] = []
    for row in linked_rows(manifest if isinstance(manifest, dict) else {}):
        path = linked_file(base, row)
        if path is None or link_state(base, row) != LINK_PINNED:
            continue
        extracted = None
        if extraction_backed(path):
            extracted = linked_text(base, row)
            if not extracted or not extracted.strip():
                continue
        elif path.suffix.lower() not in INDEXABLE_SUFFIXES:
            continue
        provenance = source_provenance(project_id, str(row["link"]["path"]), row)
        provenance.update(client_id=str(row["link"].get("client_id")), linked=True, link_path=str(row["link"]["path"]))
        found.append((path, provenance, extracted))
    return found


def linked_artifact_id(link_path: str) -> str:
    """The CTX id of a linked library file: its repo-relative key, not the machine path."""
    slug = re.sub(r"[^A-Za-z0-9]+", "-", str(link_path)).strip("-").upper()
    return f"CTX-{slug[:80]}"


def context_artifact_id(project_id: str, path: Path) -> str:
    base = workspace_path(project_id)
    try:
        relative = path.relative_to(base).as_posix()
    except ValueError:
        relative = path.as_posix()
    slug = re.sub(r"[^A-Za-z0-9]+", "-", relative).strip("-").upper()
    return f"CTX-{slug[:80]}"


def memory_text(project_id: str, text: str, client_source: bool = False) -> str:
    """The text memory stores for a file; its `content_hash` is the artifact's `source_hash`.

    IMP-285: memory never stores a secret, whatever path the text came from. IMP-336:
    client text read back from the workspace (a raw or change copy) gets the same
    injection shield /ingest and /sync apply, so a flagged line is never served by
    /retrieve. Idempotent on already-shielded text.
    """
    text = redact_for_memory(project_id, text)
    return shield_for_memory(text) if client_source else text


def content_hash(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def lancedb_table_names(db: Any) -> set[str]:
    """IMP-330: the table names of a LanceDB connection, whatever the lancedb version.

    lancedb >= 0.2x `list_tables()` returns a paginated response object (`.tables`,
    `.page_token`), so `name in db.list_tables()` is always False; older releases
    return a list, and the oldest only have `table_names()`.
    """
    if not hasattr(db, "list_tables"):
        return {str(name) for name in db.table_names()}
    names: set[str] = set()
    token = None
    for _ in range(1000):
        result = db.list_tables(page_token=token) if token else db.list_tables()
        tables = getattr(result, "tables", result)
        names.update(str(name) for name in (tables or []))
        token = getattr(result, "page_token", None)
        if not token:
            break
    return names


def _pyarrow() -> Any:
    """pyarrow ships with lancedb (the optional [memory] extra); only LanceDB paths call this."""
    try:
        import pyarrow  # type: ignore
    except ImportError as exc:  # pragma: no cover - lancedb always brings it
        raise RuntimeError(f"pyarrow unavailable: {exc}") from exc
    return pyarrow


def memory_schema(dimensions: int) -> Any:
    """0.53.0: the one definition of the `ba_memory` LanceDB table; a new column is one edit here.

    `trace_ids` is a list (LABEL_LIST index), `client_id` the project's client (H29a; the D1 scope before it),
    `source_id` / `kind` / `role` / `change_id` / `linked` where the chunk came from (H29a, spec §8),
    `valid_from` / `invalid_at` / `superseded_by` the D2 validity window (null while current).
    """
    pa = _pyarrow()

    text = pa.string()
    return pa.schema(
        [
            ("project_id", text),
            ("chunk_id", text),
            ("artifact_id", text),
            ("artifact_type", text),
            ("id", text),
            ("type", text),
            ("title", text),
            ("source_path", text),
            ("file_path", text),
            ("domain", text),
            ("trace_ids", pa.list_(text)),
            ("iteration", pa.int64()),
            ("metadata", text),
            ("source_hash", text),
            ("chunking_version", text),
            ("section_path", text),
            ("line_start", pa.int64()),
            ("line_end", pa.int64()),
            ("language", text),
            ("confidence", text),
            ("sensitivity", text),
            ("indexed_at", text),
            ("summary", text),
            ("text", text),
            ("content", text),
            ("status", text),
            ("embedder", text),
            ("embedding_version", text),
            ("client_id", text),
            ("source_id", text),
            ("kind", text),
            ("role", text),
            ("change_id", text),
            ("linked", pa.bool_()),
            ("valid_from", text),
            ("invalid_at", text),
            ("superseded_by", text),
            ("vector", pa.list_(pa.float32(), int(dimensions))),
        ]
    )


def lance_schema_matches(actual: Any, expected: Any) -> bool:
    """True when a table schema has exactly the expected columns and types.

    List types are compared by kind, value type and size, not by the name of their
    child field (lance may call it `item` or `element`). `string` and `large_string`,
    `list` and `large_list` (same value type) are the same: a lancedb that returns the
    large types must not rebuild the table on every connect.
    """
    pa = _pyarrow()

    def same(found: Any, wanted: Any) -> bool:
        if pa.types.is_fixed_size_list(wanted):
            return (
                pa.types.is_fixed_size_list(found)
                and found.list_size == wanted.list_size
                and same(found.value_type, wanted.value_type)
            )
        if pa.types.is_list(wanted) or pa.types.is_large_list(wanted):
            return (pa.types.is_list(found) or pa.types.is_large_list(found)) and same(found.value_type, wanted.value_type)
        if pa.types.is_string(wanted) or pa.types.is_large_string(wanted):
            return pa.types.is_string(found) or pa.types.is_large_string(found)
        return found == wanted

    if sorted(actual.names) != sorted(expected.names):
        return False
    return all(same(actual.field(field.name).type, field.type) for field in expected)


def lancedb_literal(value: str) -> str:
    return value.replace("'", "''")


def lancedb_where(
    project_id: str,
    artifact_type: str | None = None,
    domain: str | None = None,
    iteration_min: int = 1,
    status: str | None = None,
    language: str | None = None,
    sensitivity: str | None = None,
    section: str | None = None,
    trace_id: str | None = None,
    as_of: str | None = None,
    include_history: bool = False,
    legacy_retired: bool = False,
    legacy_superseded: bool = False,
    kind: str | None = None,
    change_id: str | None = None,
    client_id: str | None = None,
) -> str:
    """The LanceDB prefilter: an accelerator, never stricter than `chunk_passes_filters`.

    Status (0.53.0, D2): the default keeps the current rows, an explicit status keeps
    that one; history and `as_of` add no status clause (the Python filter decides).
    `legacy_retired` (unmarked rows of a retired source may exist) drops an explicit
    `retired` clause, since those rows still store a current status; `legacy_superseded`
    does the same for an explicit `superseded` clause.
    """
    clauses = [f"project_id = '{lancedb_literal(project_id)}'"]
    legacy = {"retired"} if legacy_retired else set()
    if legacy_superseded:
        legacy.add("superseded")
    if status:
        if status.lower() not in legacy:
            clauses.append(f"status = '{lancedb_literal(status.lower())}'")
    elif not include_history and not as_of:
        clauses.append("status IN (" + ", ".join(f"'{value}'" for value in CURRENT_STATUSES) + ")")
    clauses.append(f"iteration >= {int(iteration_min or 1)}")
    if artifact_type:
        clauses.append(f"artifact_type = '{lancedb_literal(artifact_type)}'")
    if domain:
        clauses.append(f"domain = '{lancedb_literal(domain)}'")
    if language:
        clauses.append(f"lower(language) = '{lancedb_literal(language.lower())}'")
    if sensitivity:
        clauses.append(f"lower(sensitivity) = '{lancedb_literal(sensitivity.lower())}'")
    if section:
        clauses.append(f"lower(section_path) LIKE '%{lancedb_literal(section.lower())}%'")
    if trace_id:
        # 0.53.0: `trace_ids` is a list column (LABEL_LIST index); same test as the JSON filter.
        clauses.append(f"array_has_any(trace_ids, ['{lancedb_literal(trace_id)}'])")
    for column, value in (("kind", kind), ("change_id", change_id), ("client_id", client_id)):  # H29a (spec §8)
        if value:
            clauses.append(f"{column} = '{lancedb_literal(value)}'")
    return " AND ".join(clauses)


def _parse_utc(value: object) -> datetime | None:
    """An ISO-8601 time (or a bare date, at 00:00) as an aware UTC datetime; None when empty or unreadable."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00").replace("z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def normalize_as_of(value: object) -> str | None:
    """`--as-of`: an ISO time in UTC; a bare date means the end of that day (`T23:59:59+00:00`)."""
    text = str(value or "").strip()
    if not text:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        text += "T23:59:59+00:00"
    moment = _parse_utc(text)
    if moment is None:
        raise ValueError(f"--as-of needs an ISO date or time (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS), got {value!r}")
    return moment.isoformat()


def retrieve_filters(
    project_id: str,
    artifact_type: str | None = None,
    domain: str | None = None,
    trace_id: str | None = None,
    iteration_min: int | None = 1,
    status: str | None = None,
    language: str | None = None,
    sensitivity: str | None = None,
    section: str | None = None,
    as_of: str | None = None,
    include_history: bool = False,
    retired_keys: set[str] | None = None,
    key: Callable[[object], str] | None = None,
    superseded_keys: set[str] | None = None,
    kind: str | None = None,
    change_id: str | None = None,
    client_id: str | None = None,
) -> dict[str, Any]:
    """0.53.0: the retrieve filters, one value read by `chunk_passes_filters` (and `lancedb_where`).

    `retired_keys` / `superseded_keys` are the files of retired / superseded sources
    (`legacy_mark_keys`): a row of one that still stores a current status (indexed
    before rows were marked, e.g. an upgraded workspace before /reindex) counts as
    retired / superseded.
    """
    normalized = normalize_as_of(as_of)
    kind, change_id, client_id = normalize_scope_filters(kind, change_id, client_id)
    if key is None:
        spelled: dict[object, str] = {}

        def key(value: object) -> str:  # one path spelling per file, not per chunk
            if value not in spelled:
                spelled[value] = memory_key(project_id, value)
            return spelled[value]

    return {
        "project_id": project_id,
        "artifact_type": artifact_type or None,
        "domain": domain or None,
        "trace_id": trace_id or None,
        "iteration_min": int(iteration_min or 1),
        "status": (status or "").strip().lower() or None,
        "language": (language or "").lower() or None,
        "sensitivity": (sensitivity or "").lower() or None,
        "section": (section or "").lower() or None,
        "as_of": normalized,
        "as_of_time": _parse_utc(normalized) if normalized else None,
        "include_history": bool(include_history),
        "retired_keys": set(retired_keys or ()),
        "superseded_keys": set(superseded_keys or ()),
        "key": key,
        "kind": kind,
        "change_id": change_id,
        "client_id": client_id,
    }


_CHANGE_ID_RE = re.compile(r"CHG-\d{3,}", re.IGNORECASE)


def normalize_scope_filters(
    kind: str | None, change_id: str | None, client_id: str | None
) -> tuple[str | None, str | None, str | None]:
    """H29a (spec §8): `--kind` one of the kind registry, `--change` a change id (any letter case), `--client` a name.

    Raises ValueError (the CLI refuses with the message) for a kind or change that cannot match a row."""
    kind = (kind or "").strip().casefold() or None
    if kind is not None and kind not in layout.kinds():
        raise ValueError(f"--kind {kind!r} is not a kind; kinds: {', '.join(layout.kinds())}")
    change_id = (change_id or "").strip() or None
    if change_id is not None:
        if not _CHANGE_ID_RE.fullmatch(change_id):
            raise ValueError(f"--change needs a change id (CHG-NNN), got {change_id!r}")
        change_id = change_id.upper()
    return kind, change_id, (client_id or "").strip() or None


def chunk_status(chunk: dict[str, Any], filters: dict[str, Any] | None = None) -> str:
    """The status a row is filtered and shown with.

    A legacy unmarked row (current status) of a retired source is `retired`, of a
    superseded source `superseded`.
    """
    status = str(chunk.get("status") or "active").lower()
    if not filters or status not in CURRENT_STATUSES:
        return status
    retired, superseded = filters.get("retired_keys"), filters.get("superseded_keys")
    if retired or superseded:
        key = filters["key"](chunk.get("source_path") or chunk.get("file_path"))
        if retired and key in retired:
            return "retired"
        if superseded and key in superseded:
            return "superseded"
    return status


def chunk_passes_filters(chunk: dict[str, Any], filters: dict[str, Any]) -> bool:
    """0.53.0: the ONE decision whether a memory row passes the retrieve filters.

    Used for the JSON full scan and for the LanceDB candidates alike (parity). Status
    (D2): an explicit status keeps only that one; otherwise `include_history` keeps
    every status, `as_of` keeps the rows valid at that time (`valid_from <= T` and
    `invalid_at` empty or later, any status), and the default keeps the current rows.
    """
    if filters["artifact_type"] and chunk.get("artifact_type") != filters["artifact_type"]:
        return False
    if (not filters["artifact_type"] and not filters["trace_id"] and not filters.get("include_kb")
            and str(chunk.get("artifact_type") or "").startswith(KB_ARTIFACT_PREFIX)):
        # H29b R2: a rendered knowledge piece restates a statement its sources already carry; served only to a query
        # that asks for it (an artifact type, or a trace id such as a piece id or an F-NN), never mixed into the
        # chunk ranking that specs, backlog and packs read.
        return False
    if filters["domain"] and chunk.get("domain") != filters["domain"]:
        return False
    if filters["trace_id"] and filters["trace_id"] not in (chunk.get("trace_ids") or []):
        return False
    for name in ("kind", "change_id", "client_id"):  # H29a (spec §8); a filter dict built before them has none
        if filters.get(name) and chunk.get(name) != filters[name]:
            return False
    if int(chunk.get("iteration", 1) or 1) < filters["iteration_min"]:
        return False
    if filters["language"] and str(chunk.get("language", "")).lower() != filters["language"]:
        return False
    if filters["sensitivity"] and str(chunk.get("sensitivity", "")).lower() != filters["sensitivity"]:
        return False
    if filters["section"] and filters["section"] not in str(chunk.get("section_path", "")).lower():
        return False
    status = chunk_status(chunk, filters)
    if filters["status"]:
        if status != filters["status"]:
            return False
    elif not filters["include_history"] and filters["as_of_time"] is None and status not in CURRENT_STATUSES:
        return False
    moment = filters["as_of_time"]
    if moment is not None:
        valid_from = _parse_utc(chunk.get("valid_from") or chunk.get("indexed_at"))
        if valid_from is not None and valid_from > moment:
            return False
        invalid_at = _parse_utc(chunk.get("invalid_at"))
        if invalid_at is not None and invalid_at <= moment:
            return False
    return True


def status_reason(chunk: dict[str, Any], status: str) -> str:
    """The `why_retrieved` note of a non-current hit: "superseded by F-13", "retired"."""
    if status == "superseded":
        newer = chunk.get("superseded_by")
        return f"superseded by {newer}" if newer else "superseded"
    return "" if status == "active" else status


def reciprocal_rank(rank: int, k: int = 60) -> float:
    return 1.0 / (k + rank)


def section_path_for_chunk(text: str) -> str:
    headings = [line.strip("# ").strip() for line in text.splitlines() if line.startswith("#")]
    return " > ".join(headings[-3:]) if headings else ""


def why_retrieved(
    lexical: float,
    vector: float,
    local_embedding: float,
    workflow_boost: float,
    artifact_type: str | None,
    domain: str | None,
    trace_id: str | None,
    embedder_name: str = "hash_embedding",
    vector_rank: float | int | None = None,
    fts_rank: float | int | None = None,
) -> str:
    reasons = []
    if lexical:
        reasons.append("lexical match")
    if vector:
        rank_bits = []
        if vector_rank:
            rank_bits.append(f"vector_rank={int(vector_rank)}")
        if fts_rank:
            rank_bits.append(f"fts_rank={int(fts_rank)}")
        suffix = f" ({', '.join(rank_bits)})" if rank_bits else ""
        reasons.append(f"LanceDB RRF match via {embedder_name}{suffix}")
    if local_embedding:
        reasons.append(f"local semantic embedding match ({embedder_name})")
    if workflow_boost:
        reasons.append("workflow hint")
    if artifact_type:
        reasons.append(f"artifact_type={artifact_type}")
    if domain:
        reasons.append(f"domain={domain}")
    if trace_id:
        reasons.append(f"trace_id={trace_id}")
    return "; ".join(reasons) or "retrieved by local ranking"


def _recency_key(chunk: dict[str, Any]) -> tuple[int, str, int]:
    """Deterministic recency ordering key: (iteration, event time, ``index_seq``).

    KB-08: the event time is ``event_at`` (when the content entered the workspace),
    else ``valid_from`` / ``indexed_at`` for rows indexed before it existed; all are
    UTC ISO-8601 strings, so lexical order matches chronology. ``index_seq`` (IMP-295:
    the order of indexing, identical across runs) breaks ties within one second."""
    event = str(chunk.get("event_at") or chunk.get("valid_from") or chunk.get("indexed_at") or "")
    return (int(chunk.get("iteration", 1) or 1), event, int(chunk.get("index_seq", 0) or 0))


def domain_coverage(chunk: dict[str, Any], query_tokens: set[str]) -> float:
    """Deterministic domain-coverage signal in [0, 1].

    Rewards a chunk whose ``domain`` the query explicitly references (the query
    "covers" that domain). Tokenization is consistent with ``retrieve`` and the
    check is purely local."""
    if not query_tokens:
        return 0.0
    domain_tokens = set(tokenize(str(chunk.get("domain", ""))))
    if domain_tokens and domain_tokens.issubset(query_tokens):
        return 1.0
    return 0.0


def apply_recency_coverage_rescore(
    rows: list[dict[str, Any]],
    query_tokens: set[str],
    recency_weight: float = RECENCY_WEIGHT,
    coverage_weight: float = COVERAGE_WEIGHT,
) -> list[dict[str, Any]]:
    """Second-stage deterministic re-score (IMP-123).

    Adds a bounded recency + domain-coverage bonus to each row's base score so
    fresh, on-domain context outranks stale context with equivalent vocabulary,
    then returns the rows sorted by the re-scored value. Recency is pool-relative:
    the newest chunk in the shortlist scores 1.0 and the oldest 0.0, so a single
    distinct recency yields no differentiation. Network-free; ties are broken by
    recency then ``chunk_id`` for fully deterministic ordering. When recency is
    disabled (``recency_weight == 0``), recency is dropped from both the bonus and
    the tie-break so ordering no longer depends on the wall-clock ``indexed_at`` at
    all — the caller has opted into pure relevance (e.g. execution-contract surface
    selection), and the result is fully deterministic for identical inputs."""
    if not rows:
        return rows
    recency_active = recency_weight != 0
    distinct_keys = sorted({_recency_key(row) for row in rows})
    span = len(distinct_keys) - 1
    recency_norm = {key: (index / span if span else 0.0) for index, key in enumerate(distinct_keys)}
    for row in rows:
        recency = recency_norm[_recency_key(row)] if recency_active else 0.0
        coverage = domain_coverage(row, query_tokens)
        bonus = recency_weight * recency + coverage_weight * coverage
        row["base_score"] = row["score"]
        row["recency_score"] = round(recency, 4)
        row["coverage_score"] = round(coverage, 4)
        row["score"] = round(row["score"] + bonus, 4)
        extra = []
        if recency > 0:
            extra.append(f"recency boost (iteration {int(row.get('iteration', 1) or 1)})")
        if coverage > 0:
            extra.append("domain coverage")
        if extra and row.get("why_retrieved"):
            row["why_retrieved"] = f"{row['why_retrieved']}; " + "; ".join(extra)
    return sorted(
        rows,
        key=lambda row: (
            row["score"],
            _recency_key(row) if recency_active else (0, "", 0),
            row["chunk_id"],
        ),
        reverse=True,
    )


def apply_char_budget(results: list[dict[str, Any]], max_chars: int) -> list[dict[str, Any]]:
    remaining = max(max_chars, 0)
    budgeted = []
    for row in results:
        if remaining <= 0:
            break
        text = row.get("text", "")
        if len(text) > remaining:
            row = dict(row)
            row["text"] = text[:remaining]
            row["content"] = row["text"]
        remaining -= len(row.get("text", ""))
        budgeted.append(row)
    return budgeted


def chunk_texts(text: str, max_chars: int = 900) -> list[str]:
    return [chunk["text"] for chunk in chunk_records(text, max_chars=max_chars)]


def build_context_prefix(
    *,
    title: str = "",
    artifact_type: str = "",
    domain: str = "",
    iteration: int = 1,
    section_path: str = "",
    trace_ids: list[str] | None = None,
) -> str:
    """Deterministic, local situational prefix for a chunk (Contextual Retrieval, IMP-122).

    The prefix names the document, type, section, domain, iteration, and any Requirement
    Units (RU-NNN) the chunk belongs to. It is used only to embed and full-text index the
    chunk; it never enters the cited content the agent reads, nor the read_plan anchors.
    No network and no model are involved — the metadata already exists from chunking.
    """
    parts: list[str] = []
    if title:
        parts.append(f"document: {title}")
    if artifact_type:
        parts.append(f"type: {artifact_type}")
    if section_path:
        parts.append(f"section: {section_path}")
    if domain:
        parts.append(f"domain: {domain}")
    parts.append(f"iteration: {iteration}")
    units: list[str] = []
    for trace_id in trace_ids or []:
        for match in RU_ID_RE.findall(str(trace_id)):
            if match not in units:
                units.append(match)
    for match in RU_ID_RE.findall(section_path or ""):
        if match not in units:
            units.append(match)
    if units:
        parts.append(f"units: {', '.join(sorted(units))}")
    return "[" + " | ".join(parts) + "]"


def contextualize_chunk_text(prefix: str, text: str) -> str:
    """Compose the indexing text from the situational prefix and the verbatim chunk text."""
    return f"{prefix}\n{text}" if prefix else text


def chunk_records(text: str, max_chars: int = 900, overlap_ratio: float = 0.12) -> list[dict[str, Any]]:
    """Structural chunks of at most `max_chars` (KB-02): headings open a chunk, blocks pack.

    A block longer than `max_chars` is split first (`split_long_block`), so a long
    paragraph, a big table or a pretty JSON never becomes one giant chunk. The prose
    overlap carried into the next chunk is dropped when it would not fit.
    """
    blocks = [piece for block in markdown_blocks(text) for piece in split_long_block(block, max_chars)]
    chunks: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []
    current_chars = 0
    heading_stack: list[str] = []
    overlap_chars = int(max_chars * overlap_ratio)

    def flush() -> None:
        nonlocal current, current_chars
        if not current:
            return
        chunk_text = "\n\n".join(block["text"] for block in current).strip()
        section_path = next((block.get("section_path", "") for block in reversed(current) if block.get("section_path")), "")
        chunks.append(
            {
                "text": chunk_text,
                "section_path": section_path or section_path_for_chunk(chunk_text),
                "line_start": min(block["line_start"] for block in current),
                "line_end": max(block["line_end"] for block in current),
            }
        )
        overlap = prose_overlap_block(current, overlap_chars)
        current = [overlap] if overlap else []
        current_chars = len(overlap["text"]) if overlap else 0

    for block in blocks:
        heading = markdown_heading(block["text"])
        if heading:
            level, title = heading
            heading_stack = heading_stack[: level - 1]
            heading_stack.append(title)
            if current:
                flush()
                current = []
                current_chars = 0

        block_section = " > ".join(heading_stack)
        block["section_path"] = block_section
        separator = 2 if current else 0
        if current and current_chars + separator + len(block["text"]) > max_chars:
            flush()
            if current and current_chars + 2 + len(block["text"]) > max_chars:
                current, current_chars = [], 0  # the overlap does not fit next to this block
        separator = 2 if current else 0
        current.append(block)
        current_chars += separator + len(block["text"])

    if current:
        flush()
    return chunks


def markdown_blocks(text: str) -> list[dict[str, Any]]:
    lines = text.splitlines()
    blocks: list[dict[str, Any]] = []
    index = 0
    while index < len(lines):
        while index < len(lines) and not lines[index].strip():
            index += 1
        if index >= len(lines):
            break
        start = index
        if is_table_line(lines[index]):
            while index < len(lines) and (is_table_line(lines[index]) or is_table_separator(lines[index])):
                index += 1
            kind = "table"
        else:
            index += 1
            while index < len(lines) and lines[index].strip() and not is_table_line(lines[index]):
                if markdown_heading(lines[index]):
                    break
                index += 1
            kind = "heading" if markdown_heading(lines[start]) else "prose"
        block_text = "\n".join(lines[start:index]).strip()
        if block_text:
            blocks.append({"text": block_text, "line_start": start + 1, "line_end": index, "kind": kind})
    return blocks


def split_long_block(block: dict[str, Any], max_chars: int) -> list[dict[str, Any]]:
    """KB-02: a block longer than `max_chars`, as pieces of at most `max_chars` on line boundaries.

    Each piece keeps its own `line_start`/`line_end` (a block's lines are consecutive
    workspace lines). A single line longer than `max_chars` is cut at whitespace when it
    can be, else by characters; its pieces all point at that line. A heading block's
    later pieces are prose; table pieces stay tables (cut between rows).

    Final review M-6: a later piece of a table starts with the table's header and
    separator lines again, so it keeps its column meaning. The repeated lines count
    toward `max_chars` but not toward the anchors: `line_start`/`line_end` bound the
    data rows of the piece. A header longer than half of `max_chars` is not repeated,
    nor is it put above a row it would push past `max_chars`.
    """
    if max_chars <= 0 or len(block["text"]) <= max_chars:
        return [block]
    pieces: list[dict[str, Any]] = []
    lines: list[str] = []
    first = 0
    all_lines = block["text"].split("\n")
    header: list[str] = []
    if block["kind"] == "table" and len(all_lines) > 2 and is_table_separator(all_lines[1]):
        header = all_lines[:2]
        if len("\n".join(header)) + 1 > max_chars // 2:
            header = []
    header_chars = len("\n".join(header)) + 1 if header else 0

    def kind() -> str:
        if block["kind"] == "heading":
            return "heading" if not pieces else "prose"
        return block["kind"]

    def emit(texts: list[str], start: int, end: int, repeat_header: bool = False) -> None:
        text = "\n".join(texts).strip()
        if text:
            if repeat_header:
                text = "\n".join(header) + "\n" + text
            pieces.append({"text": text, "line_start": start, "line_end": end, "kind": kind()})

    def budget(row: str) -> int:
        """Room this piece's rows have: a later table piece also carries the header."""
        if header and pieces and header_chars + len(row) <= max_chars:
            return max_chars - header_chars
        return max_chars

    piece_budget = max_chars
    for offset, line in enumerate(all_lines):
        number = block["line_start"] + offset
        if lines and len("\n".join(lines)) + 1 + len(line) > piece_budget:
            emit(lines, first, number - 1, repeat_header=piece_budget < max_chars)
            lines = []
        if len(line) > max_chars:
            for part in _split_line(line, max_chars):
                emit([part], number, number)
            continue
        if not lines:
            first = number
            piece_budget = budget(line)
        lines.append(line)
    if lines:
        emit(lines, first, block["line_start"] + block["text"].count("\n"), repeat_header=piece_budget < max_chars)
    return pieces or [block]


def _split_line(line: str, max_chars: int) -> list[str]:
    """One long line as parts of at most `max_chars`, cut at whitespace when there is one in the back half."""
    parts: list[str] = []
    rest = line.strip()
    while len(rest) > max_chars:
        cut = rest.rfind(" ", 0, max_chars + 1)
        if cut < max_chars // 2:
            cut = max_chars
        parts.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest:
        parts.append(rest)
    return [part for part in parts if part]


def markdown_heading(text: str) -> tuple[int, str] | None:
    first = text.splitlines()[0].strip() if text.strip() else ""
    match = re.match(r"^(#{1,6})\s+(.+)$", first)
    if not match:
        return None
    return len(match.group(1)), match.group(2).strip()


def is_table_line(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith("|") and stripped.endswith("|") and stripped.count("|") >= 2


def is_table_separator(line: str) -> bool:
    stripped = line.strip()
    return bool(re.match(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$", stripped))


def prose_overlap_block(blocks: list[dict[str, Any]], max_chars: int) -> dict[str, Any] | None:
    if max_chars <= 0:
        return None
    for block in reversed(blocks):
        if block.get("kind") != "prose":
            continue
        text = block["text"]
        line_start = block["line_start"]
        if len(text) > max_chars:
            carried = text[-max_chars:].lstrip()
            # Only the tail is carried: anchor it at the line where the carried text starts.
            line_start += text[: len(text) - len(carried)].count("\n")
            text = carried
        return {
            "text": text,
            "line_start": line_start,
            "line_end": block["line_end"],
            "kind": "overlap",
            "section_path": block.get("section_path", ""),
        }
    return None
