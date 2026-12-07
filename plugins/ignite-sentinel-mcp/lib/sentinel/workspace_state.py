"""IMP-448 (H28 axis 1): the ONE result of the state of a workspace.

It composes what already exists and classifies nothing on its own: `health.collect_health` produces the findings and warnings, the
table of `health_catalog` says what each one is (`blocks`, `warns`, `transient`) and in which scope it counts, `health.health_fixes`
says which command clears each blocker, and `health_text` writes every line in the language of the workspace.

`health` is `DIRTY` if and only if a line blocks. A transient line (a node not yet indexed, a workspace that was just created) is
`pending`: shown everywhere with its step, never DIRTY. A line the table does not know counts as a blocker (code `unclassified`).
`state["health"]` is a cache written from this result by `write_health_cache` (the only writer) and never read to decide.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import health_catalog as catalog
from .core.state import nothing_ingested
from .core.text import project_language
from .health import collect_health, health_fixes
from .health_text import PENDING_TEXT, render_line
from .workspace import load_config, read_json, state_path, update_state

UNCLASSIFIED, INITIALIZED = "unclassified", "initialized_dirty"
_KIND_OF = {"finding": "finding", "warning": "warning"}
_STRICT_DRIFT = frozenset({"derived_drifted_strict", "derived_unverifiable_strict"})


@dataclass(frozen=True)
class StateLine:
    """A finding or warning already classified."""

    key: str  # the canonical English line `collect_health` emits (stable to compare, input of `health_fixes`)
    text: str  # the line in the language of the workspace
    code: str
    kind: str  # finding | warning
    cls: str  # blocks | warns | transient
    scope: str  # the scope the result was computed for


@dataclass(frozen=True)
class WorkspaceState:
    project_id: str
    scope: str  # project | change | release
    language: str
    release: str | None
    change_id: str | None
    health: str  # "DIRTY" if and only if there are blockers
    blockers: tuple[StateLine, ...]
    pending: tuple[StateLine, ...]
    warnings: tuple[StateLine, ...]
    change_lines: tuple[StateLine, ...]  # scope == change: the change-scope lines of that change
    fixes: tuple[dict, ...]  # health_fixes over the blockers, in order (label and fix in the language)
    pending_fixes: tuple[dict, ...]  # the fixes of the pending lines (/reindex, /ingest)
    only_backlog: bool  # every blocker is one `/backlog` clears by itself
    refresh_pending: bool  # knowledge or a semantic change wait for regeneration
    collected: dict  # the raw `collect_health` result (health_fixes and the /health report read it)

    def as_json(self) -> dict:
        """`health`, `findings` (= the blockers), `warnings`, and `pending` only when there is something pending."""
        result: dict = {"health": self.health, "findings": [line.text for line in self.blockers],
                        "warnings": [line.text for line in self.warnings]}
        if self.pending:
            result["pending"] = [line.text for line in self.pending]
        return result


def drift_strict(config: dict) -> bool:
    """`drift_gate.strict`: the same read the readiness verdict makes of the config."""
    gate = config.get("drift_gate", {}) if isinstance(config.get("drift_gate"), dict) else {}
    return bool(gate.get("strict", False))


def _line(key: str, kind: str, entry: catalog.Entry | None, language: str, scope: str) -> StateLine:
    if entry is None:  # fail safe: a line nobody classified blocks
        return StateLine(key, render_line(UNCLASSIFIED, key, language), UNCLASSIFIED, kind, catalog.BLOCKS, scope)
    return StateLine(key, render_line(entry.code, key, language), entry.code, kind, entry.cls, scope)


def _in_scope(entry: catalog.Entry | None, scope: str) -> bool:
    """The table is the filter: a release scope keeps what the table says a release owns; project and change keep everything."""
    if entry is None or scope != catalog.RELEASE:
        return True
    return catalog.RELEASE in entry.scopes


def _fixes(project_id: str, collected: dict, keys: list[str]) -> tuple[dict, ...]:
    if not keys:
        return ()
    return tuple(health_fixes(project_id, {**collected, "findings": keys}))


def workspace_state(project_id: str, *, scope: str | None = None, change_id: str | None = None,
                    release: str | None = None, read_only: bool = True) -> WorkspaceState:
    """The state of `project_id` for `scope` (`project`, `change` or `release`; None: `release` inside a release mirror, else `project`).

    `read_only=True` reads the JSON index only (never opens LanceDB); `/health` passes False for its report.
    """
    from .release_scope import active_release

    release = release or active_release()
    scope = scope or (catalog.RELEASE if release else catalog.PROJECT)
    language = project_language(project_id)
    collected = collect_health(project_id, read_only=read_only)
    strict = drift_strict(load_config(project_id))
    blockers: list[StateLine] = []
    pending: list[StateLine] = []
    warnings: list[StateLine] = []
    for kind, lines in (("finding", collected["findings"]), ("warning", collected["warnings"])):
        for key in lines:
            entry = catalog.classify(key, kind, strict=strict)
            if not _in_scope(entry, scope):
                continue
            line = _line(key, kind, entry, language, scope)
            {catalog.BLOCKS: blockers, catalog.TRANSIENT: pending, catalog.WARNS: warnings}[line.cls].append(line)
    pending_fixes = list(_fixes(project_id, collected, [line.key for line in pending]))
    if scope != catalog.RELEASE and nothing_ingested(project_id, read_json(state_path(project_id), {})):
        pid = project_id
        key = PENDING_TEXT["en"]["initialized"].format(pid=pid)
        text = PENDING_TEXT[language]["initialized"].format(pid=pid)
        pending.append(StateLine(key, text, INITIALIZED, "state", catalog.TRANSIENT, scope))
        pending_fixes.append({"kind": "ingest", "findings": [key], "label": text, "fix": PENDING_TEXT[language]["initialized_fix"].format(pid=pid),
                              "steps": [f"/ingest {pid} --source PATH"]})
    block_keys = [line.key for line in blockers]
    # IMP-448 (review I-2): under drift_gate.strict the drift of `backlog` blocks too, and /backlog clears it by regenerating
    # (the same rule as `knowledge_changed`)
    remediated = set(collected.get("remediated_by_backlog", [])) | {
        line.key for line in blockers
        if line.code in _STRICT_DRIFT and catalog.BY_CODE[line.code].groups(line.key).get("id") == "backlog"
    }
    chain = set(collected.get("knowledge_staleness", [])) | set(collected.get("suspicious_trace_links", []))
    change_lines = tuple(
        line for line in warnings
        if scope == catalog.CHANGE and catalog.CHANGE in catalog.BY_CODE[line.code].scopes
        and (not change_id or catalog.BY_CODE[line.code].groups(line.key).get("change") == change_id)
    )
    return WorkspaceState(
        project_id=project_id, scope=scope, language=language, release=release, change_id=change_id,
        health="DIRTY" if blockers else "CLEAN", blockers=tuple(blockers), pending=tuple(pending), warnings=tuple(warnings),
        change_lines=change_lines, fixes=_fixes(project_id, collected, block_keys), pending_fixes=tuple(pending_fixes),
        only_backlog=bool(block_keys) and all(key in remediated for key in block_keys),
        refresh_pending=any(key in chain for key in block_keys), collected=collected,
    )


def write_health_cache(project_id: str, ws: WorkspaceState) -> None:
    """The only writer of `state["health"]` (CLEAN/DIRTY): a cache of this result, never read to decide."""
    update_state(project_id, health=ws.health)
