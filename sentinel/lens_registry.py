"""Lens knowledge registry (IMP-033).

Single declarative, versionable source for the lens knowledge that used to be
hardcoded in ``discovery.py::detect_gaps()``. Each lens lives in
``sentinel/lenses/<lens>.json`` and the team (business, product, design,
quality, technology, compliance, delivery) can add or tune checks there without
touching Python. The deterministic checklist (``detect_gaps``), the
context-request render, and future agentic skills (IMP-021/022/023) all read
this same source, so they can never diverge.

Local-first: plain JSON, no third-party parser, no network.

Check schema (per entry in a lens file's ``checks`` array):
- id: stable GAP-* id.
- severity: critical | high | medium | low.
- description: English statement of what is missing.
- rule: how the check fires.
    - "absent_tokens": fires when NONE of ``tokens`` appear in the evidence.
    - "mention_without_counterpart": fires when a surface is mentioned
      (``triggers``) but its counterpart detail (``counterparts``) is absent;
      anchors the question to the detected mention.
    - "metric_without_source": fires when a quantitative metric is present but
      none of ``suppressors`` (source/baseline words) appear.
- heading_evidence (optional, absent_tokens): true lets a markdown heading naming a token count as evidence when it has a
  non-empty body (SC-05); a bare heading never does.
- evidence_patterns (optional, absent_tokens): regexes (case-insensitive) that count as evidence on their own, e.g. rule ids.
- evidence_scope: which text the rule reads — source | technical | design |
  quality | frontend | all.
- applies_to (optional): which work kinds the check serves, a subset of
  WORK_KINDS (project | change). Absent means both.
- surfaces (optional): border surface types (SURFACE_TYPES) the check is about.
  In a change, the check is dropped when its surfaces do not meet the change's
  border. Absent means it always applies.
- why (optional): the field experience that motivates the check (team notes).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .core.io import read_json, read_json_resource
from .resources import package_json_files

_DEFAULT_LENSES_DIR = Path(__file__).resolve().parent / "lenses"
_DEFAULT_SMELLS_DIR = Path(__file__).resolve().parent / "smells"
LENSES_DIR = _DEFAULT_LENSES_DIR
SMELLS_DIR = _DEFAULT_SMELLS_DIR

# Deterministic load order keeps gap emission stable. Lens files not listed
# here are appended alphabetically, so a brand-new lens still loads.
LENS_ORDER = ("business", "product", "quality", "technical", "compliance", "delivery", "design")

VALID_RULES = {
    "absent_tokens",
    "mention_without_counterpart",
    "mention_requires_counterpart",
    "metric_without_source",
    "hypothetical_without_event",
    "weak_word_smell",
}
VALID_SCOPES = {"source", "technical", "design", "quality", "frontend", "all"}
WORK_KINDS: tuple[str, ...] = ("project", "change")
SURFACE_TYPES: tuple[str, ...] = ("pantalla", "proceso", "endpoint", "dato", "rol", "integracion", "regla")

# IMP-346: the one lens normalizer (it had diverged between the knowledge ledger
# and the development-readiness matrix). Synonyms that are not lenses of their
# own map to the lens that owns them; "no lens" markers mean the product lens.
LENS_ALIASES = {"technology": "technical", "frontend": "technical", "backend": "technical"}
_NO_LENS = {"", "n/a", "-"}


def normalize_lens(value: object) -> str:
    """The canonical lens name for a free-text lens cell.

    Case and surrounding spaces are ignored; ``a/b`` keeps the first lens (callers
    that want every lens split the text first); ``""``, ``n/a`` and ``-`` mean
    ``product``; ``technology``, ``frontend`` and ``backend`` mean ``technical``.
    Any other name is returned lower-cased, so a new lens file still works.
    """
    text = str(value or "").strip().lower()
    if "/" in text and text not in _NO_LENS:
        text = text.split("/", 1)[0].strip()
    if text in _NO_LENS:
        return "product"
    return LENS_ALIASES.get(text, text)


def load_lens_checks(lenses_dir: Path | str | None = None) -> list[dict]:
    """Return the flat, ordered list of lens checks (each tagged with ``lens``)."""
    if lenses_dir is None and LENSES_DIR == _DEFAULT_LENSES_DIR:
        return _load_package_cached()
    directory = Path(lenses_dir) if lenses_dir is not None else LENSES_DIR
    return _load_path_cached(str(directory))


def load_smell_catalog(smells_dir: Path | str | None = None) -> dict[str, dict]:
    """Return requirements-smell catalogs keyed by catalog id."""
    if smells_dir is None and SMELLS_DIR == _DEFAULT_SMELLS_DIR:
        return _load_smell_package_cached()
    directory = Path(smells_dir) if smells_dir is not None else SMELLS_DIR
    return _load_smell_path_cached(str(directory))


@lru_cache(maxsize=8)
def _load_path_cached(directory: str) -> tuple:
    path = Path(directory)
    by_name = {f.stem: f for f in sorted(path.glob("*.json"))}
    return _load_ordered_lenses(by_name)


@lru_cache(maxsize=8)
def _load_smell_path_cached(directory: str) -> dict[str, dict]:
    catalogs: dict[str, dict] = {}
    for source in sorted(Path(directory).glob("*.json")):
        data = read_json(source, {})
        catalogs[data.get("id", source.stem)] = data
    return catalogs


@lru_cache(maxsize=1)
def _load_smell_package_cached() -> dict[str, dict]:
    catalogs: dict[str, dict] = {}
    for source in package_json_files("smells"):
        data = read_json_resource(source, {})
        catalogs[data.get("id", source.name.removesuffix(".json"))] = data
    return catalogs


@lru_cache(maxsize=1)
def _load_package_cached() -> tuple:
    by_name = {f.name.removesuffix(".json"): f for f in package_json_files("lenses")}
    return _load_ordered_lenses(by_name)


def _load_ordered_lenses(by_name: dict) -> tuple:
    ordered_names = [n for n in LENS_ORDER if n in by_name]
    ordered_names += [n for n in sorted(by_name) if n not in LENS_ORDER]
    checks: list[dict] = []
    for name in ordered_names:
        source = by_name[name]
        data = read_json(source, {}) if isinstance(source, Path) else read_json_resource(source, {})
        lens = data.get("lens", name)
        for raw in data.get("checks", []):
            entry = dict(raw)
            entry["lens"] = lens
            _validate_check_scope(entry)
            checks.append(entry)
    return tuple(checks)


def _validate_check_scope(check: dict) -> None:
    for key, valid in (("applies_to", WORK_KINDS), ("surfaces", SURFACE_TYPES)):
        values = check.get(key)
        if values is None:
            continue
        if not isinstance(values, list) or not values or not set(values) <= set(valid):
            raise ValueError(
                f"lens check {check.get('id', '?')}: {key} {values!r} is invalid; "
                f"valid values: {', '.join(valid)}"
            )


def check_applies(check: dict, work: str, border_types: frozenset[str] | None) -> bool:
    """Whether a lens check serves this work kind and, for a change, its border.

    ``border_types`` is None when the border is not known yet: surface filtering
    is skipped. A check without ``surfaces`` always applies.
    """
    if work not in check.get("applies_to", WORK_KINDS):
        return False
    surfaces = check.get("surfaces")
    if border_types is not None and surfaces and not set(surfaces) & border_types:
        return False
    return True


def lens_checks_for_lens(lens: str, lenses_dir: Path | str | None = None) -> list[dict]:
    """All checks belonging to a given lens (business/product/.../design)."""
    return [c for c in load_lens_checks(lenses_dir) if c.get("lens") == lens]


def known_lenses(lenses_dir: Path | str | None = None) -> set[str]:
    """Set of lens names declared in the lens knowledge base.

    Single source for validating lens names supplied by agentic input
    (IMP-021 ``/annotate``): an agent gap whose lens is not declared here is
    rejected, so the runtime stays the authority and lens identity (invariant
    #1) is never bypassed.
    """
    return {check["lens"] for check in load_lens_checks(lenses_dir)}


def clear_cache() -> None:
    _load_path_cached.cache_clear()
    _load_package_cached.cache_clear()
    _load_smell_path_cached.cache_clear()
    _load_smell_package_cached.cache_clear()
