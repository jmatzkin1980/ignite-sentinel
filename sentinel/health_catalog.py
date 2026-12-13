"""IMP-443 / IMP-448 (H28 axis 1): the one table of every health/readiness finding the runtime can produce, and how it counts.

`sentinel.workspace_state` reads this table at runtime: every line `health.collect_health` produces is classified here
(`blocks`, `warns`, `transient`) and the result says DIRTY if and only if a line blocks. Nothing else classifies a finding.

Reading the table:
- `cls`: `blocks` (health is DIRTY until it is fixed), `warns` (listed, never stops a command) or `transient`
  (a normal moment of a flow that the flow itself clears: listed as pending, never DIRTY).
- `scopes`: where it is computed or owned: `project`, `change` (a change's own unit, never the project gate) or
  `release` (also computed inside a release mirror: the table is the filter of the release scope).
- `verdict`: `own` when the readiness verdict of `/status` already says it with its own door (`blocking_gaps_open`,
  `derived_drifted_strict`), so the verdict does not repeat it as a health blocker.
- `pattern`: regex over the whole line with NAMED groups for the data (`id`, `file`, `path`, `stories`, `change`, `rest`, ...):
  `health_text` fills the Spanish templates with them; ids, paths and commands travel verbatim.
- Kinds: `finding` and `warning` come out of `collect_health`; `strict_warning` is a drift line that BLOCKS only under
  `drift_gate.strict` (`classify(..., strict=True)` picks it); `state` is a synthetic line with no producer text of its own.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

BLOCKS, WARNS, TRANSIENT = "blocks", "warns", "transient"
PROJECT, CHANGE, RELEASE = "project", "change", "release"
CLASSES = (BLOCKS, WARNS, TRANSIENT)
SCOPES = (PROJECT, CHANGE, RELEASE)


@dataclass(frozen=True)
class Entry:
    code: str
    kind: str  # finding | warning | strict_warning | state (a synthetic line: no producer pattern)
    pattern: str  # regex matched against the whole line, with named groups ("" for `state`)
    cls: str
    scopes: tuple[str, ...]
    site: str  # the call site in `collect_health` (or the state key) that produces it
    marker: str  # a literal of the producer text: a test finds it in `producer`
    producer: str  # module that holds the text
    fix: str = ""  # `health_fixes` kind for a finding ("" for a warning or state)
    verdict: str = ""  # "own": the readiness verdict already says it with its own door
    note: str = ""
    variants: int = 1  # distinct message texts under the same marker (the producer builds several variants)

    def match(self, line: str) -> re.Match[str] | None:
        return re.match(self.pattern, line, re.S) if self.pattern else None

    def matches(self, line: str) -> bool:
        return self.match(line) is not None

    def groups(self, line: str) -> dict[str, str]:
        """The named data of `line` (empty string for a group that did not take part)."""
        found = self.match(line)
        return {name: value or "" for name, value in found.groupdict().items()} if found else {}


def _e(code: str, kind: str, pattern: str, cls: str, scopes: tuple[str, ...], site: str, marker: str, producer: str = "health.py",
       *, fix: str = "", note: str = "", variants: int = 1, verdict: str = "") -> Entry:
    return Entry(code, kind, pattern, cls, scopes, site, marker, producer, fix, verdict, note, variants)


PR = (PROJECT, RELEASE)
_NEEDS_CONTEXT = r"^Project holds (?P<chunks>\d+) indexed chunks but no focus context pack (?P<rest>.+)$"
_KB_LOOKUP = r"^(?P<count>\d+) OPEN gap\(s\) opened without a knowledge-base lookup: (?P<ids>.+?)\. Run (?P<cmd>/reindex \S+) to record the lookup before asking the client\.$"
_PRIVACY = r"^Backlog privacy scan finding in (?P<path>.+):(?P<line>\d+) \((?P<kind>.+)\)\.$"
_DRIFTED = r"^Derived artifact `(?P<id>[^`]+)` may have DRIFTED: (?P<rest>.+)$"
# `site` keys: see `collect_sites` in the test. Constant text of an f-string, the function called, or the variable extended.
CATALOG: tuple[Entry, ...] = (
    # --- findings of the graph -------------------------------------------------------------------------------------
    _e("story_no_parent_trace", "finding", r"^(?P<id>\S+) has no parent trace\.$", BLOCKS, PR, "has no parent trace.", "has no parent trace.", fix="other"),
    _e("criteria_no_parent_story", "finding", r"^(?P<id>\S+) has no parent user story\.$", BLOCKS, PR, "has no parent user story.", "has no parent user story.", fix="other"),
    _e("blocking_gaps_open", "finding", r"^Blocking gaps remain open\.$", BLOCKS, PR, "Blocking gaps remain open.", "Blocking gaps remain open.", fix="gaps",
       verdict="own", note="`/next` names it earlier with its own key (`resolve_blocking`); the verdict has its own door for it."),
    _e("coverage_question_open", "finding", r"^Coverage question (?P<id>GAP-COV-\S+) is open: rules (?P<rules>.+) are pending its decision\.$", BLOCKS, PR,
       "coverage_question_findings", "is open: rules", fix="gaps",
       note="0.52.0 release review I-1: an open replace-or-complement question holds its rules; `/resolve-gaps` with Option A or B clears it."),
    _e("metric_without_source", "finding", r"^Metric without explicit source detected in (?P<file>.+)\.$", BLOCKS, PR, "Metric without explicit source detected in .",
       "Metric without explicit source detected in", fix="other"),
    _e("node_not_indexed", "finding", r"^(?P<id>\S+) is not indexed in memory\.$", TRANSIENT, (PROJECT,), "is not indexed in memory.", "is not indexed in memory.", fix="reindex",
       note="Never blocks: the flow indexes it (`/reindex`). Skipped in a release scope (a mirror has no index)."),
    _e("path_outside_workspace", "finding", r"^(?P<id>\S+) points outside the workspace: (?P<path>.+?)(?:\. Move the file into the workspace and regenerate it\.)?$",
       BLOCKS, PR, "graph_path_findings", "points outside the workspace:", fix="other"),
    _e("path_missing", "finding", r"^(?P<id>\S+) points to a path that does not exist: (?P<path>.+?)\.?$", BLOCKS, PR, "graph_path_findings",
       "points to a path that does not exist:", fix="other"),
    _e("raw_without_seeds", "finding", r"^Raw input exists without identity seeds\.$", BLOCKS, PR, "Raw input exists without identity seeds.",
       "Raw input exists without identity seeds.", fix="other"),
    _e("raw_without_log", "finding", r"^Raw input exists without discovery log\.$", BLOCKS, PR, "Raw input exists without discovery log.",
       "Raw input exists without discovery log.", fix="other"),
    _e("raw_without_lens_review", "finding", r"^Raw input exists without multi-lens critical review\.$", BLOCKS, PR,
       "Raw input exists without multi-lens critical review.", "Raw input exists without multi-lens critical review.", fix="other"),
    _e("requirement_no_downstream", "finding", r"^(?P<id>\S+) has no downstream trace\.$", BLOCKS, PR, "has no downstream trace.", "has no downstream trace.", fix="other"),
    _e("story_not_in_epic", "finding", r"^(?P<id>\S+) is not linked to an epic\.$", BLOCKS, PR, "is not linked to an epic.", "is not linked to an epic.", fix="other"),
    # --- findings of the lifecycle and of the knowledge ------------------------------------------------------------
    _e("project_stale_stories", "finding", r"^Backlog contains Stale stories after source changes: (?P<stories>.+)\.$", BLOCKS, PR, "backlog_lifecycle_findings",
       "Backlog contains Stale stories after source changes: ", fix="stale",
       note="Only the project's own stories (D-46); a change's Stale story is the warning `change_stale_stories`."),
    _e("knowledge_changed", "finding", r"^Knowledge changed after downstream artifacts were generated; (?P<rest>.+)$", BLOCKS, PR, "staleness",
       "Knowledge changed after downstream artifacts were generated;", fix="chain",
       note="`/backlog` clears it by itself when only its own artifacts are left (`remediated_by_backlog`)."),
    _e("semantic_change_review", "finding", r"^Semantic change may invalidate downstream trace links for (?P<change>[^;]+); (?P<rest>.+)$", BLOCKS, PR, "suspicious",
       "Semantic change may invalidate downstream trace links for", fix="chain|review", variants=3,
       note="The reviewed marker (`/trace --reviewed`) or an applied answer plus regeneration clears it. "
            "`health_fixes` says `review` when no knowledge staleness comes with it, `chain` otherwise; three texts (regenerated, legacy, pending)."),
    _e("backlog_privacy_blocked", "finding", _PRIVACY, BLOCKS, PR, "privacy", "Backlog privacy scan finding in", fix="other",
       note="Only when the scan mode is `block`."),
    _e("implementation_feedback_open", "finding", r"^Open implementation feedback blocks DoD for (?P<rest>.+)\.$", BLOCKS, PR, "implementation_feedback_findings",
       "Open implementation feedback blocks DoD for", fix="feedback", note="A release keeps its own (`implementation_feedback` is in RELEASE_STATE_KEYS)."),
    _e("needs_context_strict", "finding", _NEEDS_CONTEXT, BLOCKS, (PROJECT,), "needs_context['message']",
       "Project holds ", "protocols.py", fix="other", note="Only with `needs_context_gate.strict`; otherwise the warning `needs_context_soft`."),
    _e("kb_lookup_strict", "finding", _KB_LOOKUP, BLOCKS, (PROJECT,), "needs_context['kb_message']",
       "opened without a knowledge-base lookup", "protocols.py", fix="other",
       note="H29b R4. Only with `needs_context_gate.kb_strict`; otherwise the warning `kb_lookup_soft`. Needs >= 1 current piece."),
    # --- warnings (never stop a command) ---------------------------------------------------------------------------
    _e("domain_context_changed", "warning", r"^Domain context changed after backlog generation; (?P<rest>.+)$", WARNS, PR, "domain_context_freshness_findings",
       "Domain context changed after backlog generation;"),
    _e("hand_edit_outside_cli", "warning", r"^Governed artifact edited outside the CLI: (?P<path>.+?)\. Its bytes differ(?P<rest>.*)$", WARNS, PR, "out_of_cli_edit_warnings",
       "Governed artifact edited outside the CLI:"),
    _e("hand_edit_kept", "warning", r"^Hand edit of (?P<path>.+?) was changed by a later command; the edited text is kept at (?P<rest>.+?)\. Carry the change.*$", WARNS, PR,
       "out_of_cli_edit_warnings", "was changed by a later command;"),
    _e("derived_unverifiable", "warning", r"^Derived artifact `(?P<id>[^`]+)` cannot be verified: .+$", WARNS, PR, "derived_drift_warnings",
       "cannot be verified: no source fingerprint was recorded", "drift.py"),
    _e("derived_drifted", "warning", _DRIFTED, WARNS, PR, "derived_drift_warnings",
       "may have DRIFTED: its source(s) changed since", "drift.py"),
    # strict: `drift_gate.strict` turns the same drift lines into blockers of the verdict and refuses /specs and /backlog
    _e("derived_drifted_strict", "strict_warning", _DRIFTED, BLOCKS, PR, "derived_drift_warnings",
       "may have DRIFTED: its source(s) changed since", "drift.py", verdict="own",
       note="Only with `drift_gate.strict` (`classify(..., strict=True)`): it is a blocker of the result; the verdict has its own door for it."),
    # IMP-448 ruling: strict means all foundation drift blocks, as before 0.47.0; a derived artifact with no fingerprint is drift too
    _e("derived_unverifiable_strict", "strict_warning", r"^Derived artifact `(?P<id>[^`]+)` cannot be verified: .+$", BLOCKS, PR, "derived_drift_warnings",
       "cannot be verified: no source fingerprint was recorded", "drift.py", verdict="own",
       note="Only with `drift_gate.strict` (`classify(..., strict=True)`): an unverifiable derived artifact blocks as it did before 0.47.0."),
    _e("foundation_drift_strict", "strict_warning", r"^Foundation for (?P<command>/\w+) may be STALE: `(?P<id>[^`]+)` (?P<rest>.+)$", BLOCKS, PR,
       "foundation_drift_warnings", "may be STALE: `{derived}` was generated before its", "drift.py",
       note="Not produced by `collect_health`: the soft gate of `/specs` and `/backlog` returns it as `foundation_warnings`; "
            "with `drift_gate.strict` it refuses the command."),
    _e("story_replaced_in_progress", "warning",
       r"^(?P<id>\S+) (was replaced by \S+ while it is in progress|fue reemplazada por \S+ y está en curso): .+", WARNS, PR,
       "story_lifecycle_warnings", "was replaced by {new} while it is in progress",
       note="The producer writes es/en itself."),
    _e("change_stale_stories", "warning", r"^(?P<change>\S+) (has Stale stories|tiene historias Stale): (?P<stories>[^.]+)\..*$", WARNS, (CHANGE,),
       "story_lifecycle_warnings", "has Stale stories: {stories}. They do not block the project",
       note="A change's Stale story waits for its change (D-46). The producer writes es/en itself."),
    _e("source_candidate_version", "warning",
       r"^(?P<id>F-\d+) (has a candidate new version|tiene una posible versión nueva): (?P<path>.+?) (changed after|cambió después).*$",
       WARNS, PR, "candidate_version_notices", "has a candidate new version: {path} changed after", "sources.py",
       note="SC-15 (H29a spec §3.3): a registered file of 1_sources/ edited by hand; `/sync --source` registers it as a new "
            "version of its row. The producer writes es/en itself."),
    _e("source_link_missing", "warning",
       r"^(?P<id>F-\d+) \((?:linked to|vinculada a) (?P<lib>L-\d+)\) (?:has no library file|no tiene su archivo en la biblioteca): .*$",
       WARNS, PR, "candidate_version_notices", "has no library file", "sources.py",
       note="R-b: a linked row whose library file is gone; its evidence is dropped. The producer writes es/en itself."),
    _e("unsorted_sources", "warning",
       r"^(?P<n>\d+) (source\(s\) at the root of 1_sources/ have no kind|fuente\(s\) en la raíz de 1_sources/ sin kind): (?P<ids>.+?)\. .*$",
       WARNS, (PROJECT,), "layout_warnings", "source(s) at the root of 1_sources/ have no kind", "layout_index.py",
       note="H29a (spec §3.2.3): a file at the root of `1_sources/` is indexed but no cross-read or precedence reads it; "
            "`/sources --id F-NN --kind KIND` moves it. The producer writes es/en itself."),
    _e("sentinel_file_in_sources", "warning",
       r"^Sentinel (wrote a file under 1_sources/|escribió un archivo en 1_sources/): (?P<path>.+?)\. .*$",
       WARNS, (PROJECT,), "layout_warnings", "Sentinel wrote a file under 1_sources/", "layout_index.py",
       note="H29a (spec §12.12): `1_sources/` is only the user's. `/doctor` fails on it with SENTINEL_STRICT_LAYOUT=1. "
            "The producer writes es/en itself."),
    _e("backlog_privacy_warned", "warning", _PRIVACY, WARNS, PR, "privacy", "Backlog privacy scan finding in",
       note="Scan mode `warn`: the commands print it to stderr and go on."),
    _e("needs_context_soft", "warning", _NEEDS_CONTEXT, WARNS, (PROJECT,), "needs_context['message']",
       "Project holds ", "protocols.py"),
    _e("kb_lookup_soft", "warning", _KB_LOOKUP, WARNS, (PROJECT,), "needs_context['kb_message']",
       "opened without a knowledge-base lookup", "protocols.py"),
    # --- a synthetic line with no producer text: a flow that has not started -----------------------------------------
    Entry("initialized_dirty", "state", "", TRANSIENT, (PROJECT,), "state.phase", "Nothing has been ingested yet.", "health_text.py", "", "",
          "Phase `initialized`: nothing was ingested yet. `workspace_state` adds it to `pending` with the step `/ingest PID`; "
          "it is the same fact as the `nothing_generated_yet` warning of `/validate`."),
)

BY_CODE = {entry.code: entry for entry in CATALOG}


def classify(line: str, kind: str = "finding", *, strict: bool = False) -> Entry | None:
    """The entry that produces `line` (a `/health` finding or warning), or None: a finding nobody classified.

    With `strict` (`drift_gate.strict`) a warning that has a `strict_warning` twin is that twin: the same drift line, now a blocker.
    """
    if strict and kind == "warning":
        for entry in CATALOG:
            if entry.kind == "strict_warning" and entry.matches(line):
                return entry
    for entry in CATALOG:
        if entry.kind == kind and entry.matches(line):
            return entry
    return None
