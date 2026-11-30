"""IMP-443 (H28 inc 1a): one table of every health/readiness finding the runtime can produce, and how each surface reads it.

Today "how is the project" is computed in several places with similar but not equal rules (`current_health` for `/status`,
`_blocking_health_findings` for `/next`, `health_blockers` for `/validate`, `_health_findings_pending` for the DIRTY gate of
`/backlog`, `/quality` and `/refine-backlog`, the release mirror, the dashboard). This module only NAMES what each of them does with each
finding; it changes no behavior and nothing in the runtime imports it. Increment 1b makes the readers share one result
and reads the `cls` column from here.

Reused pieces (nothing is recomputed here): the producers are `health.collect_health` and the helpers it calls; the
`fix` column is the `kind` that `health.health_fixes` already gives each line; the language of the texts is the
`FIX_TEXT` / `STORY_WARNING_TEXT` of `health.py` (the finding lines themselves are English today; D-28 limit, 1d).

Reading the table:
- `cls`: `blocks` (health is DIRTY until it is fixed), `warns` (listed, never stops a command) or `transient`
  (a normal moment of a flow that the flow itself clears: it should not count as a project problem).
- `scopes`: where it is computed or owned: `project`, `change` (a change's own unit, never the project gate) or
  `release` (also computed inside a release mirror).
- `reads`: what each surface does with it TODAY: `blocks` (counts it as DIRTY / refuses), `ignores`, `names` (lists
  it without changing a verdict) or `stored` (only counts after something wrote DIRTY in state.json). `stored` means:
  after `/health` ran (or a command wrote DIRTY on its own criteria) and nothing since reset it. Writers of DIRTY:
  intake, gap_resolution, maturity, sync, sync_analysis, self_review, generation (strict specs gate), the discovery
  channels and implementation_feedback; writers of CLEAN: the same commands plus `health_after_generation` after `/specs`
  and `/backlog`; `protocols.reconcile_health` restores DIRTY only when the last `health_report.json` said DIRTY.
- `verdict` is the readiness verdict of `/status` (`build_readiness_verdict`): it never reads a health finding, so it is
  `ignores` everywhere except the strict drift gate. It is a surface of its own, not part of `disagreements()` per line.
- Kinds: `finding` and `warning` come out of `collect_health`; `strict_warning` is a drift line that BLOCKS only under
  `drift_gate.strict` (`generation.enforce_foundation_drift_gate`, the verdict's blockers); `state` has no line.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

BLOCKS, WARNS, TRANSIENT = "blocks", "warns", "transient"
PROJECT, CHANGE, RELEASE = "project", "change", "release"
CLASSES = (BLOCKS, WARNS, TRANSIENT)
SCOPES = (PROJECT, CHANGE, RELEASE)
# `/status`, `/next`, `/validate`, `/health`, the DIRTY gate of `/backlog` + `/quality` + `/refine-backlog` (protocols.py).
# The dashboard builds its model from `project_status()` (`current_health`), so it follows `/status`; MCP calls the same CLI
# commands; the release mirror keeps its own `health` (RELEASE_STATE_KEYS): none of the three adds a column.
LINE_SURFACES = ("status", "next", "validate", "health", "guard")
SURFACES = (*LINE_SURFACES, "verdict")

_FINDING_READS = {"status": "blocks", "next": "blocks", "validate": "names", "health": "blocks", "guard": "stored", "verdict": "ignores"}
_WARNING_READS = {"status": "ignores", "next": "ignores", "validate": "ignores", "health": "names", "guard": "ignores", "verdict": "ignores"}


@dataclass(frozen=True)
class Entry:
    code: str
    kind: str  # finding | warning | strict_warning | state (no line: a verdict kept in state.json)
    pattern: str  # regex matched against the whole line ("" for `state`)
    cls: str
    scopes: tuple[str, ...]
    site: str  # the call site in `collect_health` (or the state key) that produces it
    marker: str  # a literal of the producer text: a test finds it in `producer`
    producer: str  # module that holds the text
    fix: str = ""  # `health_fixes` kind for a finding ("" for a warning or state)
    reads: dict[str, str] = field(default_factory=dict)
    note: str = ""
    variants: int = 1  # distinct message texts under the same marker (the producer builds several variants)

    def matches(self, line: str) -> bool:
        return bool(self.pattern) and re.match(self.pattern, line, re.S) is not None


def _e(code: str, kind: str, pattern: str, cls: str, scopes: tuple[str, ...], site: str, marker: str, producer: str = "health.py",
       *, fix: str = "", note: str = "", variants: int = 1, **reads: str) -> Entry:
    base = _FINDING_READS if kind == "finding" else _WARNING_READS
    return Entry(code, kind, pattern, cls, scopes, site, marker, producer, fix, {**base, **reads}, note, variants)


PR = (PROJECT, RELEASE)
# `site` keys: see `collect_sites` in the test. Constant text of an f-string, the function called, or the variable extended.
CATALOG: tuple[Entry, ...] = (
    # --- findings of the graph -------------------------------------------------------------------------------------
    _e("story_no_parent_trace", "finding", r"^\S+ has no parent trace\.$", BLOCKS, PR, "has no parent trace.", "has no parent trace.", fix="other"),
    _e("criteria_no_parent_story", "finding", r"^\S+ has no parent user story\.$", BLOCKS, PR, "has no parent user story.", "has no parent user story.", fix="other"),
    _e("blocking_gaps_open", "finding", r"^Blocking gaps remain open\.$", BLOCKS, PR, "Blocking gaps remain open.", "Blocking gaps remain open.", fix="gaps",
       note="`/next` names it earlier with its own key (`resolve_blocking`), before any health step. `/backlog` refuses it live through "
            "the maturity gate (`blocked_refusal`); `/quality` and `/refine-backlog` only through a stored DIRTY."),
    _e("metric_without_source", "finding", r"^Metric without explicit source detected in .+\.$", BLOCKS, PR, "Metric without explicit source detected in .",
       "Metric without explicit source detected in", fix="other"),
    _e("node_not_indexed", "finding", r"^\S+ is not indexed in memory\.$", TRANSIENT, (PROJECT,), "is not indexed in memory.", "is not indexed in memory.", fix="reindex",
       next="stored",
       note="Skipped inside a release mirror (it has no index). The flow indexes it; `/next` treats it as transient (D-41) until `/health` "
            "stores DIRTY for it: then `/next` and the gate block on it (`/reindex`); `/status` counts it at once (M-2)."),
    _e("path_outside_workspace", "finding", r"^\S+ points outside the workspace: .+", BLOCKS, PR, "graph_path_findings", "points outside the workspace:", fix="other"),
    _e("path_missing", "finding", r"^\S+ points to a path that does not exist: .+", BLOCKS, PR, "graph_path_findings", "points to a path that does not exist:", fix="other"),
    _e("raw_without_seeds", "finding", r"^Raw input exists without identity seeds\.$", BLOCKS, PR, "Raw input exists without identity seeds.",
       "Raw input exists without identity seeds.", fix="other"),
    _e("raw_without_log", "finding", r"^Raw input exists without discovery log\.$", BLOCKS, PR, "Raw input exists without discovery log.",
       "Raw input exists without discovery log.", fix="other"),
    _e("raw_without_lens_review", "finding", r"^Raw input exists without multi-lens critical review\.$", BLOCKS, PR,
       "Raw input exists without multi-lens critical review.", "Raw input exists without multi-lens critical review.", fix="other"),
    _e("requirement_no_downstream", "finding", r"^\S+ has no downstream trace\.$", BLOCKS, PR, "has no downstream trace.", "has no downstream trace.", fix="other"),
    _e("story_not_in_epic", "finding", r"^\S+ is not linked to an epic\.$", BLOCKS, PR, "is not linked to an epic.", "is not linked to an epic.", fix="other"),
    # --- findings of the lifecycle and of the knowledge ------------------------------------------------------------
    _e("project_stale_stories", "finding", r"^Backlog contains Stale stories after source changes: .+\.$", BLOCKS, PR, "backlog_lifecycle_findings",
       "Backlog contains Stale stories after source changes: ", fix="stale", guard="blocks",
       note="Only the project's own stories (D-46); a change's Stale story is the warning `change_stale_stories`. The gate computes it live."),
    _e("knowledge_changed", "finding", r"^Knowledge changed after downstream artifacts were generated; .+", BLOCKS, PR, "staleness",
       "Knowledge changed after downstream artifacts were generated;", fix="chain", guard="blocks",
       note="The gate reads the staleness marker itself (`downstream_refresh_pending`). `/backlog` clears it by itself when only its own artifacts are left."),
    _e("semantic_change_review", "finding", r"^Semantic change may invalidate downstream trace links for .+", BLOCKS, PR, "suspicious",
       "Semantic change may invalidate downstream trace links for", fix="chain|review", guard="blocks", variants=3,
       note="Same live read as `knowledge_changed`; the reviewed marker (`/trace --reviewed`) or an applied answer plus regeneration clears it. "
            "`health_fixes` says `review` when no knowledge staleness comes with it, `chain` otherwise; three texts (regenerated, legacy, pending)."),
    _e("backlog_privacy_blocked", "finding", r"^Backlog privacy scan finding in .+:\d+ \(.+\)\.$", BLOCKS, PR, "privacy", "Backlog privacy scan finding in", fix="other", guard="blocks",
       note="Only when the scan mode is `block`; `/backlog`, `/quality`, `/refine-backlog`, `/story-status` refuse through `assert_backlog_privacy_clean`."),
    _e("implementation_feedback_open", "finding", r"^Open implementation feedback blocks DoD for .+\.$", BLOCKS, PR, "implementation_feedback_findings",
       "Open implementation feedback blocks DoD for", fix="feedback", note="A release keeps its own (`implementation_feedback` is in RELEASE_STATE_KEYS)."),
    _e("needs_context_strict", "finding", r"^Project holds \d+ indexed chunks but no focus context pack .+", BLOCKS, (PROJECT,), "needs_context['message']",
       "Project holds ", "protocols.py", fix="other", note="Only with `needs_context_gate.strict`; otherwise the warning `needs_context_soft`."),
    # --- warnings (never stop a command) ---------------------------------------------------------------------------
    _e("domain_context_changed", "warning", r"^Domain context changed after backlog generation; .+", WARNS, PR, "domain_context_freshness_findings",
       "Domain context changed after backlog generation;"),
    _e("hand_edit_outside_cli", "warning", r"^Governed artifact edited outside the CLI: .+", WARNS, PR, "out_of_cli_edit_warnings",
       "Governed artifact edited outside the CLI:"),
    _e("hand_edit_kept", "warning", r"^Hand edit of .+ was changed by a later command; .+", WARNS, PR, "out_of_cli_edit_warnings",
       "was changed by a later command;"),
    _e("derived_unverifiable", "warning", r"^Derived artifact `.+` cannot be verified: .+", WARNS, PR, "derived_drift_warnings",
       "cannot be verified: no source fingerprint was recorded", "drift.py"),
    _e("derived_drifted", "warning", r"^Derived artifact `.+` may have DRIFTED: .+", WARNS, PR, "derived_drift_warnings",
       "may have DRIFTED: its source(s) changed since", "drift.py"),
    # strict: `drift_gate.strict` turns the same drift lines into blockers of the verdict and refuses /specs and /backlog
    _e("derived_drifted_strict", "strict_warning", r"^Derived artifact `.+` may have DRIFTED: .+", BLOCKS, PR, "derived_drift_warnings",
       "may have DRIFTED: its source(s) changed since", "drift.py", verdict="blocks", guard="blocks",
       note="Only with `drift_gate.strict`: `build_readiness_verdict` moves it to `blockers` and `/specs`, `/backlog` refuse "
            "(`generation.enforce_foundation_drift_gate`). `/status` health and `/health` still list it as a warning."),
    _e("foundation_drift_strict", "strict_warning", r"^Foundation for /\w+ may be STALE: .+", BLOCKS, PR, "foundation_drift_warnings",
       "may be STALE: `{derived}` was generated before its", "drift.py", guard="blocks",
       note="Not produced by `collect_health`: the soft gate of `/specs` and `/backlog` returns it as `foundation_warnings`; "
            "with `drift_gate.strict` it refuses the command."),
    _e("story_replaced_in_progress", "warning", r"^\S+ (was replaced by \S+ while it is in progress|fue reemplazada por \S+ y está en curso): .+", WARNS, PR,
       "story_lifecycle_warnings", "was replaced by {new} while it is in progress", status="names",
       note="`/status` also shows it under `warnings` (trigger `story_replaced_in_progress`). es/en."),
    _e("change_stale_stories", "warning", r"^\S+ (has Stale stories|tiene historias Stale): .+", WARNS, (CHANGE,), "story_lifecycle_warnings",
       "has Stale stories: {stories}. They do not block the project",
       note="A change's Stale story waits for its change (D-46). es/en."),
    _e("backlog_privacy_warned", "warning", r"^Backlog privacy scan finding in .+:\d+ \(.+\)\.$", WARNS, PR, "privacy", "Backlog privacy scan finding in",
       guard="names", note="Scan mode `warn`: the commands print it to stderr and go on."),
    _e("needs_context_soft", "warning", r"^Project holds \d+ indexed chunks but no focus context pack .+", WARNS, (PROJECT,), "needs_context['message']",
       "Project holds ", "protocols.py"),
    # --- verdicts kept in state.json with no finding line ----------------------------------------------------------
    Entry("initialized_dirty", "state", "", TRANSIENT, (PROJECT,), "state.health", "\"health\": \"DIRTY\"", "workspace.py", "",
          {"status": "blocks", "next": "ignores", "validate": "ignores", "health": "ignores", "guard": "stored", "verdict": "ignores"},
          "DIRTY that `/init` leaves; `current_health` keeps it while phase is `initialized`. `/next` says `/ingest`; `/health` computes CLEAN."),
    Entry("stored_dirty_without_finding", "state", "", TRANSIENT, (PROJECT,), "state.health", "health=\"DIRTY\"", "gap_resolution.py", "",
          {"status": "ignores", "next": "stored", "validate": "ignores", "health": "ignores", "guard": "stored", "verdict": "ignores"},
          "A command sets `health` on its own criteria (intake, gap resolution, maturity, sync, sync_analysis, self_review, generation, channels, feedback) and no finding backs it. "
          "`/status` computes CLEAN; `/next` names the health step at READY_FOR_BACKLOG; the gate refuses with 'Run /health'."),
)

BY_CODE = {entry.code: entry for entry in CATALOG}


def classify(line: str, kind: str = "finding") -> Entry | None:
    """The entry that produces `line` (a `/health` finding or warning), or None: a finding nobody classified."""
    for entry in CATALOG:
        if entry.kind == kind and entry.matches(line):
            return entry
    return None


def disagreements() -> list[tuple[str, dict[str, str]]]:
    """Entries whose surfaces treat the same line differently: one ignores it, or one only sees it once state.json says DIRTY.

    `names` (`/validate` lists it as a blocker) counts as seeing it. Warnings are excluded: no surface counts them.
    """
    found = []
    for entry in CATALOG:
        if entry.kind in {"warning", "strict_warning"}:
            continue
        seen = {"blocks" if entry.reads[surface] == "names" else entry.reads[surface] for surface in LINE_SURFACES}
        if len(seen) > 1:
            found.append((entry.code, entry.reads))
    return found
