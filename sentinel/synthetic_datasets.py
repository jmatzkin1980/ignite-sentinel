"""IMP-196: synthetic handoff datasets — non-governed, disposable, never cited.

Single source of truth for the synthetic-dataset contract:

- **Where** they live (the `synthetic_dir` of the layout inside a workspace — a derived
  area, deliberately *outside* the SSoT lifecycle tree the negative guard scans).
- **How** they are marked (`SYNTHETIC — not evidence`).
- The **negative-guard predicate** (`references_synthetic`) that keeps them out of every
  citation/traceability channel.

Synthetic datasets are realistic test data (CSV/JSON/SQL) generated from specs/stories to
seed a developer handoff. Because they are *invented by design*, they are not governed
evidence: they are git-ignored, disposable, live outside the SSoT and traceability, and must
never be cited as a source. This module is pure stdlib so it stays within the local-first
purity guard (IMP-103); generation itself belongs to the `sentinel-handoff-datasets` skill.
"""
from __future__ import annotations

from pathlib import Path

from .core import layout

# Relative to a workspace root (`layout` key `synthetic_dir`). Never a governed lifecycle dir, so no evidence scan
# reaches it. Import-time, like the other layout-derived constants (ruling R18: the layout flips in source).
SYNTHETIC_RELATIVE_DIR = layout.rel("synthetic_dir")

# Every synthetic file (and its manifest) must carry this verbatim marker so a reader can
# never mistake generated data for cited evidence.
SYNTHETIC_MARKER = "SYNTHETIC — not evidence"

# Governed lifecycle dirs whose artifacts may cite evidence. The negative guard scans these;
# the synthetic area is intentionally absent. Each folder is the root of its layer (the 0.5x layout has one per
# layer; H29a has the sources, the work, the deliverable folders and the folder of the changes).
_GOVERNED_KEYS = ("sources_root", "discovery_dir", "requirements_dir", "specs_dir", "backlog_dir", "quality_dir",
                  "traceability_dir", "changes_root")
GOVERNED_LIFECYCLE_DIRS = tuple(dict.fromkeys(
    [layout.rel(key) for key in _GOVERNED_KEYS] + ([] if layout.ACTIVE == "legacy" else [layout.DOORS[3]])))


def synthetic_dir(base: Path) -> Path:
    """Absolute path of the synthetic-dataset area under a workspace ``base``."""
    return layout.artifact_path(base, "synthetic_dir")


def references_synthetic(text_or_pointer: str) -> bool:
    """True when a citation pointer or artifact body references the synthetic area.

    Normalizes path separators so a Windows or POSIX pointer both resolve. This is the
    single predicate behind the negative guard: any governed artifact that points at
    the synthetic area (``SYNTHETIC_RELATIVE_DIR``) is citing non-evidence and must be flagged.
    """
    if not text_or_pointer:
        return False
    normalized = str(text_or_pointer).replace("\\", "/").lower()
    return SYNTHETIC_RELATIVE_DIR.lower() in normalized
