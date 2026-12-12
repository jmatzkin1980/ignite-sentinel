from __future__ import annotations

from pathlib import Path
from typing import Any

from .core import layout
from .core.io import read_json, write_json, append_bytes, write_text
from .core.paths import (
    config_path,
    graph_path,
    memory_path,
    repo_root,
    source_manifest_path,
    state_path,
    workspace_path,
)
from .core.state import load_durable_state, read_state, update_state, write_state
from .core.time import utc_now

DEFAULT_DOMAINS = [
    "product",
    "business",
    "functional",
    "technical",
    "design",
    "quality",
    "delivery",
    "compliance",
]

# The folders `/init` creates, from the layout table (`layout.INIT_DIR_KEYS`); `ensure_workspace` reads
# `layout.init_dirs()` when it runs, this list is the same answer at import time.
WORKSPACE_DIRS = layout.init_dirs()


def _rule(key: str, tail: str = "/") -> str:
    """A .gitignore rule for the folder of layout ``key``."""
    return layout.rel(key) + tail


# IMP-361: release views land in `<packs>/<rN>/views/`.
_RELEASE_VIEWS_RULE = f"{layout.rel('packs_dir')}/r*/views/*.html"


def workspace_gitignore() -> str:
    """IMP-212: the .gitignore written into every workspace, from the layout table.

    A user who versions their project to collaborate over GitHub keeps
    reconstructible/regenerable paths out of git while the matured artifacts (the
    versionable source of truth) stay tracked. The user owns this file in their own
    repo; the public framework repo ignores workspaces/* wholesale instead (see the
    root .gitignore, two-audience note).
    """
    if layout.ACTIVE != "legacy":
        rules = "\n".join(layout.WORKSPACE_GITIGNORE_V2)
        return f"""# Per-workspace ignore rules (IMP-212). You own this in your own project repo.
# Your matured artifacts (discovery, gaps, brief, PRD, specs, backlog,
# traceability) ARE the versionable source of truth and stay tracked. The paths
# below stay OUT because they are reconstructible or regenerable, not evidence:
{rules}
"""
    return f"""# Per-workspace ignore rules (IMP-212). You own this in your own project repo.
# Your matured artifacts (discovery, gaps, brief, PRD, specs, backlog,
# traceability) ARE the versionable source of truth and stay tracked. The paths
# below stay OUT because they are reconstructible or regenerable, not evidence:
{_rule("memory_dir")}
{_rule("views_dir", "/*.html")}
{_rule("synthetic_dir")}
# IMP-241: workspace-local themes (brand palettes, fonts) never enter git.
{_rule("sentinel_dir")}
# IMP-361: release mirrors (a full workspace copy, raw sources included) and release views.
{_rule("series_work_dir")}
{_RELEASE_VIEWS_RULE}
"""


WORKSPACE_GITIGNORE = workspace_gitignore()


# IMP-26w (H16b gate): new projects compile the brief v2. A workspace created before
# this keeps no `brief_version` and stays on v1.
DEFAULT_BRIEF_VERSION = 2


def ensure_workspace(project_id: str, root: Path | None = None, brief_version: int | None = None) -> Path:
    base = workspace_path(project_id, root)
    for relative in layout.init_dirs():
        (base / relative).mkdir(parents=True, exist_ok=True)
    # IMP-331: a used workspace whose state.json is gone is refused, never re-created.
    created = load_durable_state(project_id, root) is None
    if created:
        write_state(  # IMP-300: durable state.json with schema_version, derived counts apart
            project_id,
            {
                "project_id": project_id,
                "layout_version": layout.LAYOUT_VERSION,  # H29a: a v2 workspace (absent = the 0.5x layout, /migrate)
                "phase": "initialized",
                "created_at": utc_now(),
                "updated_at": utc_now(),
                "artifacts": {},
                "project_language": "auto",
                "privacy_mode": "local-only",
                "readiness_stage": "DISCOVERY_RAW",
                "brief_settings": {"brief_version": int(brief_version or DEFAULT_BRIEF_VERSION)},
                "gap_counts": {},
                "metrics": {
                    "requirements": 0,
                    "gaps_open": 0,
                    "decisions_pending": 0,
                    "user_stories": 0,
                },
            },
            root,
        )
    if not graph_path(project_id, root).exists():
        write_json(graph_path(project_id, root), {"nodes": [], "edges": []})
    if not config_path(project_id, root).exists():
        write_text(config_path(project_id, root), default_config(project_id))
    gitignore_file = layout.artifact_path(base, "workspace_gitignore")
    if not gitignore_file.exists():
        write_text(gitignore_file, workspace_gitignore())
    elif layout.ACTIVE == "legacy":
        ensure_local_themes_ignored(gitignore_file)
        ensure_release_paths_ignored(gitignore_file)
    else:
        ensure_workspace_rules_ignored(gitignore_file)
    if not memory_path(project_id, root).exists():
        write_json(memory_path(project_id, root), {"chunks": [], "artifacts": [], "trace_edges": []})
    if not source_manifest_path(project_id, root).exists():
        write_json(source_manifest_path(project_id, root), {"sources": {}})
    if created and root is None:
        # IMP-448: a new workspace starts with the cache of the computed result (`initialized` is a pending line, not DIRTY).
        from .workspace_state import workspace_state, write_health_cache

        write_health_cache(project_id, workspace_state(project_id))
        _write_index_readme(project_id)  # H29a (spec §7): /init says where everything goes
    return base


def _write_index_readme(project_id: str) -> None:
    from .layout_index import refresh_indexes

    refresh_indexes(project_id)


# The source folders the memory indexes as context (0.5x config; H29a replaces it with the kind table).
_CONTEXT_FOLDER_KEYS = ("raw_client_requirement", "raw_business_context", "raw_technology_context",
                        "raw_design_context", "raw_quality_context", "raw_interactions")


def default_config(project_id: str) -> str:
    domains = "\n".join(f"  - {domain}" for domain in DEFAULT_DOMAINS)
    # H29a (B5): the kind table of 1_sources/ replaces `memory.context_folders`; only the 0.5x config lists them.
    context_folders = ("\n  context_folders:" + "".join(f"\n    - {layout.rel(key)}" for key in _CONTEXT_FOLDER_KEYS)
                       if layout.ACTIVE == "legacy" else "")
    return f"""project_id: {project_id}
version: 0.1.0
project_language: auto
privacy_mode: local-only
domains:
{domains}
maturity:
  blocking_gap_severities:
    - critical
    - high
  required_domains:
    - product
    - functional
    - quality
gap_resolution:
  auto_close_rule: confirmed_structured
backlog_gate:
  threshold: 1.0
  strict: false
privacy_scan:
  mode: warn
memory:
  provider: lancedb-hybrid
  lancedb_optional: true
  fallback: json-hybrid
  embedding: local-hash{context_folders}
"""


# the folder that holds the workspace-local themes: `.sentinel/` in the 0.5x layout
LOCAL_THEMES_IGNORE_RULE = layout.rel("themes_dir").rsplit("/", 1)[0] + "/"


def ensure_local_themes_ignored(gitignore_file: Path) -> bool:
    """IMP-241: append the local-themes rule to a pre-existing workspace .gitignore.

    Append-only and idempotent: existing rules are never rewritten. Returns True when
    the rule was added.
    """
    raw = gitignore_file.read_bytes()
    if local_themes_rule_present(raw):
        return False
    _append_ignore_block(
        gitignore_file, raw, "# IMP-241: workspace-local themes (brand palettes, fonts) never enter git.", [LOCAL_THEMES_IGNORE_RULE]
    )
    return True


def _append_ignore_block(gitignore_file: Path, raw: bytes, comment: str, rules: list[str]) -> None:
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    prefix = b"" if not raw or raw.endswith(b"\n") else newline
    lines = [comment, *rules]
    block = prefix + b"".join(line.encode("ascii") + newline for line in lines)
    append_bytes(gitignore_file, block, root=gitignore_file.parent)  # append-only: existing bytes are never rewritten


def _folder_rule_variants(folder: str) -> set[str]:
    """The common spellings of a .gitignore rule that excludes ``folder``."""
    return {f"{lead}{folder}{tail}" for lead in ("", "/") for tail in ("", "/", "/*", "/**")}


# IMP-361: the release mirror holds a full copy of the workspace per release (raw sources included)
# and release views land in the packs folder's `<rN>/views/`; neither is evidence.
_SERIES_RULE = _rule("series_work_dir")
_PACKS = layout.rel("packs_dir")
RELEASE_IGNORE_RULES = (_SERIES_RULE, _RELEASE_VIEWS_RULE)
_RELEASE_RULE_VARIANTS = {
    _SERIES_RULE: _folder_rule_variants(layout.rel("series_work_dir")),
    _RELEASE_VIEWS_RULE: {f"{lead}{_PACKS}/{release}/views/{tail}" for lead in ("", "/") for release in ("r*", "*")
                          for tail in ("*.html", "") if release == "r*" or tail},
}


def ensure_workspace_rules_ignored(gitignore_file: Path) -> bool:
    """H29a (spec §2 rule 4): append the missing rules of ``WORKSPACE_GITIGNORE`` to a pre-existing workspace
    .gitignore. Append-only and idempotent like the 0.5x helpers below; the user's own lines are never touched.
    Returns True when something was added."""
    raw = gitignore_file.read_bytes()
    lines = {line.strip().lstrip(chr(0xFEFF)) for line in raw.decode("utf-8", errors="replace").splitlines()}
    missing = [rule for rule in layout.WORKSPACE_GITIGNORE_V2
               if not (_folder_rule_variants(rule.rstrip("/")) | {rule, "/" + rule}) & lines]
    if not missing:
        return False
    _append_ignore_block(gitignore_file, raw, "# H29a: reconstructible or regenerable paths stay out of git.", missing)
    return True


def ensure_release_paths_ignored(gitignore_file: Path) -> bool:
    """IMP-361: append the release-mirror and release-view rules to a pre-existing workspace .gitignore.

    Same contract as ``ensure_local_themes_ignored``: append-only, idempotent, only the
    missing rules are added. Returns True when something was added. v2 (H29a): the mirrors live under
    ``.sentinel/cache/``, so the workspace rules of the spec are the policy (``ensure_workspace_rules_ignored``).
    """
    if layout.ACTIVE != "legacy":
        return ensure_workspace_rules_ignored(gitignore_file)
    raw = gitignore_file.read_bytes()
    lines = {line.strip().lstrip(chr(0xFEFF)) for line in raw.decode("utf-8", errors="replace").splitlines()}
    missing = [rule for rule in RELEASE_IGNORE_RULES if not (_RELEASE_RULE_VARIANTS[rule] & lines)]
    if not missing:
        return False
    _append_ignore_block(
        gitignore_file, raw, "# IMP-361: release mirrors (a full workspace copy, raw sources included) and release views.", missing
    )
    return True


def local_themes_rule_present(raw: bytes) -> bool:
    """True when a .gitignore already excludes .sentinel/ in any common spelling."""
    text = raw.decode("utf-8", errors="replace").lstrip("\ufeff")
    variants = _folder_rule_variants(LOCAL_THEMES_IGNORE_RULE.rstrip("/"))
    return any(line.strip().lstrip("\ufeff") in variants for line in text.splitlines())


def load_config(project_id: str, root: Path | None = None) -> dict[str, Any]:
    path = config_path(project_id, root)
    if not path.exists():
        return {
            "project_id": project_id,
            "project_language": "auto",
            "privacy_mode": "local-only",
            "domains": DEFAULT_DOMAINS,
            "maturity": {
                "blocking_gap_severities": ["critical", "high"],
                "required_domains": ["product", "functional", "quality"],
            },
            "gap_resolution": {"auto_close_rule": "confirmed_structured"},
            "backlog_gate": {"threshold": "1.0", "strict": False},
            "privacy_scan": {"mode": "warn"},
            "memory": {"provider": "lancedb-hybrid", "fallback": "json-hybrid", "embedding": "local-hash"},
        }
    return parse_simple_yaml(path.read_text(encoding="utf-8"))


def parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse the small YAML subset emitted by default_config without external deps."""
    data: dict[str, Any] = {}
    current_section: str | None = None
    current_key: str | None = None
    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.strip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if indent == 0 and line.endswith(":"):
            current_section = line[:-1]
            data[current_section] = []
            current_key = None
        elif indent == 0 and ":" in line:
            key, value = line.split(":", 1)
            data[key.strip()] = coerce_scalar(value.strip())
            current_section = None
            current_key = None
        elif indent == 2 and line.startswith("- ") and current_section:
            if not isinstance(data.get(current_section), list):
                data[current_section] = []
            data[current_section].append(coerce_scalar(line[2:].strip()))
        elif indent == 2 and current_section and ":" in line:
            if not isinstance(data.get(current_section), dict):
                data[current_section] = {}
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            data[current_section][key] = [] if value == "" else coerce_scalar(value)
            current_key = key
        elif indent == 4 and line.startswith("- ") and current_section and current_key:
            section = data.setdefault(current_section, {})
            section.setdefault(current_key, [])
            section[current_key].append(coerce_scalar(line[2:].strip()))
    return data


def coerce_scalar(value: str) -> Any:
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    return value


