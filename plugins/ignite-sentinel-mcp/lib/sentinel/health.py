from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from .backlog.hooks import evaluate_backlog_privacy
from .gaps import blocking_severities, is_blocking, parse_gap_table
from .compilers.slicing import domain_context_snapshot
from .memory import ContextBroker, memory_key, read_memory_snapshot, retired_source_keys
from .assumptions import assumptions_projection
from .drift import derived_drift_warnings
from .protocols import evaluate_needs_context, hand_edited_artifacts, kept_hand_edits
from .core.graph import children_of, load_graph, parents_of
from .workspace import load_config, memory_path, read_json, state_path, update_state, workspace_path, write_json
from .core import layout
from .core.io import write_text
from .story_ids import find_story_path
from .core.markdown import parse_frontmatter, parse_table_rows
from .core.paths import is_absolute_path, workspace_relative

RELEASE_MEMORY_NOTE = "not opened in a release: the memory index is the project's (run /health without --release)"
CLIENT_EVIDENCE_DIRS = tuple(layout.rel(key) for key in ("sources_root", "changes_root"))
METRIC_RE = re.compile(r"(\d+(?:[.,]\d+)?\s?%|\$\s?\d+)", re.I)


def run_health(project_id: str) -> dict[str, object]:
    """`/health`: the one workspace-state result (IMP-448), the report, and the cache of `state["health"]` written from it."""
    from .core.text import project_language
    from .workspace_state import workspace_state, write_health_cache

    from .release_scope import active_release

    base = workspace_path(project_id)
    # IMP-448 (review M-2): a release mirror has no memory of its own and its memory checks are the project's: never open
    # the broker (LanceDB) there, read the JSON snapshot instead
    ws = workspace_state(project_id, read_only=active_release() is not None)
    collected = ws.collected
    broker, needs_context = collected["broker"], collected["needs_context_gate"]
    backend = broker.backend if broker is not None else None
    degraded = (broker.lancedb_degraded_reason or None) if broker is not None else RELEASE_MEMORY_NOTE
    verdict = ws.health
    shown = ws.as_json()
    findings, warnings = shown["findings"], shown["warnings"]
    pending = shown.get("pending", [])
    assumption_projection = assumptions_projection(project_id)
    report_path = layout.artifact_path(base, "health_report")
    write_text(report_path, render_health(project_id, verdict, findings, warnings, pending, project_language(project_id)))
    write_json(
        layout.artifact_path(base, "health_report_json"),
        {
            "verdict": verdict,
            "findings": findings,
            "warnings": warnings,
            **({"pending": pending} if pending else {}),
            "memory_backend": backend,
            "memory_backend_degradation_reason": degraded,
            "needs_context_gate": needs_context,
            "assumptions_projection": assumption_projection["summary"],
        },
    )
    write_health_cache(project_id, ws)
    return {
        "verdict": verdict,
        "findings": findings,
        "warnings": warnings,
        **({"pending": pending} if pending else {}),
        "remediated_by_backlog": collected["remediated_by_backlog"],
        "memory": str(memory_path(project_id)),
        "memory_backend": backend,
        "memory_backend_degradation_reason": degraded,
        "needs_context_gate": needs_context,
        "assumptions_projection": assumption_projection["summary"],
    }


def collect_health(project_id: str, read_only: bool = False) -> dict:
    """The /health findings and warnings, computed without writing anything.

    IMP-360: `remediated_by_backlog` is the subset of findings that /backlog
    itself clears by regenerating its own artifacts; the preflight lets /backlog
    run when nothing else keeps health DIRTY.
    """
    base = workspace_path(project_id)
    graph = load_graph(project_id)
    findings: list[str] = []
    warnings: list[str] = []

    for node in graph.get("nodes", []):
        if node["type"] == "user_story" and not parents_of(project_id, node["id"]):
            findings.append(f"{node['id']} has no parent trace.")
        if node["type"] == "acceptance_criteria" and not parents_of(project_id, node["id"]):
            findings.append(f"{node['id']} has no parent user story.")

    gaps_path = layout.artifact_path(base, "gaps")
    gaps_text = gaps_path.read_text(encoding="utf-8", errors="replace") if gaps_path.exists() else ""  # IMP-448 (M-1): a BA edit in cp1252
    if gaps_text and has_blocking_open_gap(gaps_text, blocking_severities(load_config(project_id))):
        findings.append("Blocking gaps remain open.")
    findings.extend(coverage_question_findings(project_id))  # 0.52.0 release review I-1

    # IMP-332: a raw source is immutable, so its unsourced metric is governed by
    # GAP-METRIC-SOURCE; once every such gap is closed the finding clears.
    # H29-01 (0.52.0): client evidence is `00_raw/` and `07_changes/` (a `/sync` copy, a client response, their reports):
    # both folders are exempt the same way, and a file of a retired source is never scanned.
    metrics_governed = metric_source_gaps_closed(gaps_text)
    retired_files = retired_source_keys(project_id)
    change_governed = change_metric_governed_files(project_id)  # 0.52.0 release review I-3
    for path in base.rglob("*.md"):
        parts = path.relative_to(base).parts
        if parts[0] == layout.rel("sentinel_dir") or (parts[0] in CLIENT_EVIDENCE_DIRS and metrics_governed):
            continue
        if path.relative_to(base).as_posix() in change_governed:
            continue
        if retired_files and memory_key(project_id, path) in retired_files:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")  # a stray non-UTF-8 file must not stop every command (IMP-448: each one computes this)
        if METRIC_RE.search(text) and not re.search(r"(source|fuente|baseline|measured|medido)", text, re.I):
            findings.append(f"Metric without explicit source detected in {path.name}.")

    # read_only (IMP-439, D-06 `/status`): only the JSON index is read; no broker, so LanceDB is not imported or opened.
    broker = None if read_only else ContextBroker(project_id)
    memory = read_memory_snapshot(project_id) if read_only else broker.data
    indexed_paths = {item["source_path"] for item in memory.get("artifacts", [])}
    # IMP-439 (D-02): a retired source is deliberately out of memory, and /reindex skips it
    # with this same notion, so health does not ask for the index of its files either.
    retired = retired_source_keys(project_id)
    # IMP-439 (final review I-1): the memory index is project-wide. A release runs in its mirror, which has none,
    # so every node would be "not indexed" and `/reindex` could not clear it: the project's own /health owns this check.
    from .release_scope import active_release

    in_release = active_release() is not None
    for node in graph.get("nodes", []):
        if in_release:
            break
        if retired and node.get("path") and memory_key(project_id, node["path"]) in retired:
            continue
        # source_synthesis is deliberately never indexed (IMP-160): it is verbatim
        # citations of already-indexed raw sources, so absence from memory is by design.
        if node.get("path") and node["path"] not in indexed_paths and node["type"] not in {"acceptance_criteria", "source_synthesis"}:
            findings.append(f"{node['id']} is not indexed in memory.")
    findings.extend(graph_path_findings(project_id, graph))

    node_types = {node.get("type") for node in graph.get("nodes", [])}
    if "raw_input" in node_types and "identity_seed_bank" not in node_types:
        findings.append("Raw input exists without identity seeds.")
    if "raw_input" in node_types and "discovery_log" not in node_types:
        findings.append("Raw input exists without discovery log.")
    if "raw_input" in node_types and "lens_review" not in node_types:
        findings.append("Raw input exists without multi-lens critical review.")
    for req in [node for node in graph.get("nodes", []) if node.get("type") == "requirement"]:
        if not children_of(project_id, req["id"]):
            findings.append(f"{req['id']} has no downstream trace.")
    for story in [node for node in graph.get("nodes", []) if node.get("type") == "user_story"]:
        if not any(parent.startswith("EPIC-") for parent in parents_of(project_id, story["id"])):
            findings.append(f"{story['id']} is not linked to an epic.")
    warnings.extend(domain_context_freshness_findings(project_id, base))
    warnings.extend(out_of_cli_edit_warnings(project_id, base))
    warnings.extend(derived_drift_warnings(project_id))
    findings.extend(backlog_lifecycle_findings(project_id))
    warnings.extend(story_lifecycle_warnings(project_id))  # IMP-441 (D-42, D-46)
    from .sources import candidate_version_notices

    warnings.extend(candidate_version_notices(project_id))  # SC-15 (spec §3.3): a hand-edited source, a candidate version
    from .layout_index import layout_warnings

    warnings.extend(layout_warnings(project_id, base))  # H29a (spec §7): unsorted sources, a Sentinel file in 1_sources/
    staleness = knowledge_staleness_findings(project_id)
    findings.extend(staleness)
    # IMP-360: findings /backlog itself clears by regenerating its own artifacts.
    remediated_by_backlog = staleness if backlog_remediates_staleness(project_id) else []
    # REL-061 (D-5 = A): a deleted story file is regenerated by /backlog (the story's status lives in state, not in the file)
    remediated_by_backlog = [*remediated_by_backlog, *missing_story_file_findings(project_id, base, graph)]
    suspicious = suspicious_trace_link_findings(project_id)
    findings.extend(suspicious)
    # IMP-369: the semantic-change review clears by regeneration too; when only the
    # backlog artifacts are left, /backlog is the step that clears it.
    pending_review = pending_suspicious_links(project_id) if suspicious else None
    if pending_review and all(rel in BACKLOG_OWNED_ARTIFACTS for rel in pending_review["pending"]):
        remediated_by_backlog = [*remediated_by_backlog, *suspicious]
    privacy = backlog_privacy_findings(project_id)
    findings.extend(privacy["findings"])
    warnings.extend(privacy["warnings"])
    findings.extend(implementation_feedback_findings(project_id))

    # IMP-127: portable soft "needs-context" gate. Soft by default (warning);
    # strict opt-in escalates to a finding. Trigger is indexed volume, not LanceDB.
    needs_context = evaluate_needs_context(project_id, len(memory.get("chunks", [])))
    if needs_context["message"]:
        if needs_context["strict"]:
            findings.append(needs_context["message"])
        else:
            warnings.append(needs_context["message"])
    if needs_context["kb_message"]:  # H29b R4: OPEN gaps opened without a KB lookup; soft unless `kb_strict`
        if needs_context["kb_strict"]:
            findings.append(needs_context["kb_message"])
        else:
            warnings.append(needs_context["kb_message"])

    return {
        "findings": findings,
        "warnings": warnings,
        "remediated_by_backlog": remediated_by_backlog,
        "knowledge_staleness": staleness,
        "suspicious_trace_links": suspicious,
        "broker": broker,
        "needs_context_gate": needs_context,
    }


def coverage_question_findings(project_id: str) -> list[str]:
    """0.52.0 release review I-1 (owner ruling): one finding per open replace-or-complement question that holds rules.

    While it is open, neither the re-answer nor the rules it revises is confirmed (`coverage_question.pending_rules`), so
    health is not CLEAN and the DIRTY gate stops `/backlog` from building stories from them. Answering A or B clears it."""
    from .coverage_question import pending_rules

    held: dict[str, list[str]] = {}
    for rule, question in pending_rules(project_id).items():
        held.setdefault(question, []).append(rule)
    return [f"Coverage question {question} is open: rules {', '.join(sorted(rules))} are pending its decision."
            for question, rules in sorted(held.items())]


def graph_path_findings(project_id: str, graph: dict) -> list[str]:
    """IMP-301: every graph path lies inside the workspace and exists.

    Comparing the graph with memory is not enough: after a move both can carry
    the same stale path and agree.
    """
    findings: list[str] = []
    for node in graph.get("nodes", []):
        if not node.get("path"):
            continue
        stored = workspace_relative(project_id, node["path"])
        if is_absolute_path(stored):
            findings.append(f"{node['id']} points outside the workspace: {stored}. Move the file into the workspace and regenerate it.")
        elif not Path(node["path"]).exists():
            findings.append(f"{node['id']} points to a path that does not exist: {stored}.")
    return findings


def missing_story_file_findings(project_id: str, base: Path, graph: dict) -> list[str]:
    """REL-061: the `path_missing` findings of a story (or its criteria) whose file lies in the backlog folder: `/backlog`
    writes that file again, so it is one of the findings it clears by itself (`remediated_by_backlog`)."""
    folder = layout.artifact_path(base, "backlog_dir")
    story_ids = {node["id"] for node in graph.get("nodes", [])
                 if node.get("type") in {"user_story", "acceptance_criteria"} and node.get("path")
                 and Path(node["path"]).parent == folder}
    return [finding for finding in graph_path_findings(project_id, graph)
            if finding.split(" ", 1)[0] in story_ids and " points to a path that does not exist: " in finding]


def render_health(project_id: str, verdict: str, findings: list[str], warnings: list[str] | None = None,
                  pending: list[str] | None = None, language: str = "en") -> str:
    from .health_text import REPORT_TEXT

    text = REPORT_TEXT[language]
    rows = "\n".join(f"- {finding}" for finding in findings) or f"- {text['no_findings']}"
    warning_rows = "\n".join(f"- {warning}" for warning in (warnings or [])) or f"- {text['no_warnings']}"
    pending_block = "\n## " + text["pending"] + "\n\n" + "\n".join(f"- {line}" for line in pending) + "\n" if pending else ""
    return f"""# {text['title'].format(pid=project_id)}

- {text['verdict']}: `{verdict}`

## {text['findings']}

{rows}

## {text['warnings']}

{warning_rows}
{pending_block}"""


def out_of_cli_edit_warnings(project_id: str, base) -> list[str]:
    """IMP-147: warn when a governed artifact was edited outside the CLI.

    A mutating command is the only sanctioned writer of governed artifacts and
    snapshots their sha256 into `state.json#artifact_hashes` on postflight. Here
    we recompute the current hashes and compare: any file whose bytes differ
    from the last CLI-produced snapshot was edited by hand (or by a `Bash`
    write that bypassed the editor hooks of IMP-146). This is a persistent,
    cross-process/session check — unlike the in-memory optimistic-conflict
    snapshot of IMP-144, which only spans a single process. Purely
    deterministic hash comparison; it only warns, never blocks or reverts.
    """
    edited = hand_edited_artifacts(project_id)
    warnings = [
        f"Governed artifact edited outside the CLI: {rel}. "
        "Its bytes differ from the last command-produced version; revert the edit, or carry "
        "the change through the owning Sentinel command or /sync instead of hand-editing. "
        f"The next mutating command keeps a copy under {layout.rel('hand_edits_dir')}/ before it may change the file."
        for rel in edited
    ]
    # IMP-332: a hand edit a later command changed stays reported while its copy exists.
    warnings.extend(
        f"Hand edit of {rel} was changed by a later command; the edited text is kept at {copy}. "
        "Carry the change through the owning Sentinel command or /sync, then delete that copy to clear this warning."
        for rel, copy in kept_hand_edits(project_id)
    )
    return warnings


def domain_context_freshness_findings(project_id: str, base) -> list[str]:
    readiness_path = layout.artifact_path(base, "implementation_readiness")
    backlog_path = layout.artifact_path(base, "backlog_generation")
    snapshot = {}
    if readiness_path.exists():
        readiness_pack = read_json(readiness_path, {})
        snapshot = readiness_pack.get("generated_from", {}).get("domain_context_snapshot", {})
    elif backlog_path.exists():
        backlog_pack = read_json(backlog_path, {})
        snapshot = backlog_pack.get("domain_context_snapshot", {})
    if not snapshot:
        return []

    current = domain_context_snapshot(project_id)
    if current.get("aggregate_hash") == snapshot.get("aggregate_hash"):
        return []
    changed_domains = sorted(
        domain
        for domain, payload in current.get("domains", {}).items()
        if payload.get("aggregate_hash") != snapshot.get("domains", {}).get(domain, {}).get("aggregate_hash")
    )
    detail = f" Changed domains: {', '.join(changed_domains)}." if changed_domains else ""
    return [
        "Domain context changed after backlog generation; run /reindex and retrieve focused context before implementation handoff. Regenerate backlog only if the change materially affects story scope, sequencing, acceptance, or execution contracts." + detail
    ]


def _story_change(project_id: str, story_id: str) -> str:
    """The change a story belongs to (`change:` of its front matter), '' for a project story or a story without a file."""
    path = find_story_path(workspace_path(project_id), story_id)
    if path is None or not path.is_file():
        return ""
    return str(parse_frontmatter(path.read_text(encoding="utf-8", errors="replace")).get("change", "")).strip()


def _stale_stories(project_id: str) -> dict[str, str]:
    """Stale stories nobody replaced, each with its change id ('' = project story), sorted by story id."""
    state = read_json(state_path(project_id), {})
    lifecycle = state.get("story_lifecycle", {})
    if not isinstance(lifecycle, dict):
        return {}
    # IMP-439 (D-15): a story a later answer replaced is Stale for good and says what replaced it: nothing to review
    return {story_id: _story_change(project_id, story_id) for story_id, item in sorted(lifecycle.items())
            if isinstance(item, dict) and item.get("status") == "Stale" and not item.get("replaced_by")
            and not item.get("retired_by")}  # IMP-450: retired by an answer, nothing to review either


def backlog_lifecycle_findings(project_id: str) -> list[str]:
    # IMP-441 (D-46): the project gate counts the project's own stories; a change's Stale story waits for its change
    stale = [story_id for story_id, change in _stale_stories(project_id).items() if not change]
    if not stale:
        return []
    return ["Backlog contains Stale stories after source changes: " + ", ".join(stale) + "."]


STORY_WARNING_TEXT = {
    "en": {
        "replaced": "{story} was replaced by {new} while it is in progress: finish it, or move it to Stale or Draft "
                    "(/story-status {pid} --story {story} --set Stale|Draft).",
        "change_stale": "{change} has Stale stories: {stories}. They do not block the project; regenerate the change "
                        "(/next {pid} --change {change}).",
    },
    "es": {
        "replaced": "{story} fue reemplazada por {new} y está en curso: terminala, o pasala a Stale o Draft "
                    "(/story-status {pid} --story {story} --set Stale|Draft).",
        "change_stale": "{change} tiene historias Stale: {stories}. No frenan al proyecto; regenerá el cambio "
                        "(/next {pid} --change {change}).",
    },
}
_REPLACEMENT_REVIEW_DONE = ("Done", "Stale", "Draft")


def replaced_in_progress_stories(project_id: str) -> dict[str, str]:
    """IMP-441 (D-42): stories under way whose unit a later answer replaced (`replacement_review`), with the story that replaced them.

    It lasts until the BA settles it: Done, Stale or Draft (a status change also rewrites the lifecycle entry).
    """
    lifecycle = read_json(state_path(project_id), {}).get("story_lifecycle", {})
    if not isinstance(lifecycle, dict):
        return {}
    return {story_id: str(item["replacement_review"]) for story_id, item in sorted(lifecycle.items())
            if isinstance(item, dict) and item.get("replacement_review") and item.get("status") not in _REPLACEMENT_REVIEW_DONE}


def story_lifecycle_warnings(project_id: str) -> list[str]:
    """IMP-441 (D-42, D-46): warnings (never findings: they do not stop a command) about replaced stories in progress and a change's Stale stories."""
    from .core.text import project_language

    text = STORY_WARNING_TEXT[project_language(project_id)]
    warnings = [text["replaced"].format(story=story, new=new, pid=project_id)
                for story, new in replaced_in_progress_stories(project_id).items()]
    by_change: dict[str, list[str]] = {}
    for story, change in _stale_stories(project_id).items():
        if change:
            by_change.setdefault(change, []).append(story)
    warnings.extend(text["change_stale"].format(change=change, stories=", ".join(stories), pid=project_id)
                    for change, stories in sorted(by_change.items()))
    return warnings


# IMP-360: the downstream artifacts only /backlog rewrites, and the command that
# rewrites each of the others (workspace-relative paths).
BACKLOG_OWNED_ARTIFACTS = (layout.rel("backlog_board"), layout.rel("implementation_readiness"))
STALE_ARTIFACT_OWNERS = {
    layout.rel("brief"): "/brief",
    layout.rel("prd"): "/specs",
    layout.rel("specs"): "/specs",
    **{rel: "/backlog" for rel in BACKLOG_OWNED_ARTIFACTS},
}


def pending_stale_artifacts(project_id: str) -> list[str]:
    """Workspace-relative downstream artifacts still stale after the last knowledge change.

    The prescribed remediation is regenerating the listed artifacts: one
    regenerated strictly after the knowledge change (mtime > recorded_at) is
    refreshed and stops counting as stale. Markers without recorded_at
    (pre-fix workspaces) keep the conservative always-stale behavior.
    """
    state = read_json(state_path(project_id), {})
    return _not_regenerated(project_id, state.get("knowledge_staleness", {}))


def _not_regenerated(project_id: str, payload: object) -> list[str]:
    """The `downstream_artifacts` of a marker not regenerated after its `recorded_at`."""
    if not isinstance(payload, dict):
        return []
    artifacts = [str(item) for item in payload.get("downstream_artifacts", []) if item]
    recorded_at = str(payload.get("recorded_at", ""))
    recorded_ns = payload.get("recorded_at_ns")  # I-1: sub-second stamp; older markers fall back to recorded_at
    pending = []
    for item in artifacts:
        path = Path(item)
        if recorded_at:
            if not path.exists():
                continue
            if isinstance(recorded_ns, int) and not isinstance(recorded_ns, bool):
                if path.stat().st_mtime_ns > recorded_ns:
                    continue
                pending.append(workspace_relative(project_id, item))
                continue
            mtime_iso = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat()
            if mtime_iso > recorded_at:
                continue
        pending.append(workspace_relative(project_id, item))
    return pending


def backlog_remediates_staleness(project_id: str) -> bool:
    """IMP-360: True when every stale downstream artifact is one only /backlog rewrites."""
    pending = pending_stale_artifacts(project_id)
    return bool(pending) and all(rel in BACKLOG_OWNED_ARTIFACTS for rel in pending)


def knowledge_staleness_findings(project_id: str) -> list[str]:
    state = read_json(state_path(project_id), {})
    payload = state.get("knowledge_staleness", {})
    if not isinstance(payload, dict):
        return []
    units = [str(item) for item in payload.get("impacted_knowledge_units", []) if item]
    if not pending_stale_artifacts(project_id):
        return []
    detail = f" Impacted knowledge units: {', '.join(units)}." if units else ""
    return [
        "Knowledge changed after downstream artifacts were generated; refresh affected brief/PRD/spec/backlog before implementation handoff."
        + detail
    ]


def pending_suspicious_links(project_id: str) -> dict | None:
    """IMP-369: the semantic-change review still pending, or None.

    A /sync whose note reads like a change of meaning ("now", "instead",
    "out of scope"...) flags the trace links of that change for BA review. Two
    things clear it: the BA records the review (`/trace --reviewed EVT-NNN`),
    or regenerates the downstream artifacts the change feeds (brief, PRD,
    specs, backlog) after it. Markers written before IMP-369 carry no
    `recorded_at`; only the review clears those.

    IMP-435 (A-01, Q1): regenerating alone no longer clears it: the documents are rebuilt from the same
    confirmed answers, so nothing of the change reached them. Only `/trace --reviewed EVT-NNN`, or an answer
    applied from that change followed by the regeneration, does. With everything regenerated and neither,
    it stays pending with an empty `pending` list.
    """
    for payload in semantic_markers(read_json(state_path(project_id), {})):
        found = _pending_of_marker(project_id, payload)
        if found is not None:
            return found
    return None


SEMANTIC_QUEUE_KEY = "suspicious_trace_links_queue"


def semantic_markers(state: dict) -> list[dict]:
    """D-37: the semantic-change markers of state.json, oldest first: the single `suspicious_trace_links` key
    (the whole marker of 0.43.0 workspaces) and then the later /sync markers queued behind it, so the id that
    /health and /view name does not depend on which /sync ran last."""
    head = state.get("suspicious_trace_links", {})
    queued = state.get(SEMANTIC_QUEUE_KEY, [])
    return [item for item in [head, *(queued if isinstance(queued, list) else [])] if isinstance(item, dict) and item]


def _pending_of_marker(project_id: str, payload: dict) -> dict | None:
    links = [item for item in payload.get("links", []) if isinstance(item, dict)]
    if not links or payload.get("reviewed"):
        return None
    if payload.get("recorded_at"):
        pending = _not_regenerated(project_id, payload)
        if not pending and _answer_applied_from(project_id, str(payload.get("change_id") or "")):
            return None
    else:
        pending = [rel for rel in STALE_ARTIFACT_OWNERS if (workspace_path(project_id) / rel).exists()]
    owners = {STALE_ARTIFACT_OWNERS.get(workspace_relative(project_id, str(item))) for item in payload.get("downstream_artifacts", [])}
    regenerated = [step for step in ("/brief", "/specs", "/backlog") if step in owners]  # IMP-441 (D-37): who cleared the mark
    return {"change_id": str(payload.get("change_id") or "latest change"), "links": links, "pending": pending,
            "legacy": not payload.get("recorded_at"), "regenerated": regenerated}


def _answer_applied_from(project_id: str, change_id: str) -> bool:
    """IMP-435 (A-01): a confirmed gap answer (`### GAP-...`) was applied from this change: its row names the change as source."""
    if not change_id:
        return False
    base = workspace_path(project_id)
    seeds = (layout.artifact_path(base, "identity_seeds"), layout.artifact_path(base, "decisions"))
    text = "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in seeds if path.exists())
    return any(len(row) >= 5 and row[1].strip("` ").startswith("GAP-") and row[2].upper() == "CONFIRMED"
               and row[4].strip("` ") == change_id for row in parse_table_rows(text, skip_separator_rows=True))


def review_suspicious_links(project_id: str, change_id: str, reason: str = "") -> dict:
    """IMP-369: `/trace --reviewed EVT-NNN` records that the BA reviewed a semantic change.

    The BA read the trace links the change flagged and decided nothing
    downstream has to change (or already changed it). The review is stored in
    state.json and on each flagged edge of the graph (`review_status:
    reviewed`); the /health finding clears. Only the change /health names can
    be reviewed.
    """
    from .core.graph import load_graph, save_graph
    from .errors import InputError
    from .workspace import utc_now

    change_id = change_id.strip().upper()
    state = read_json(state_path(project_id), {})
    markers = semantic_markers(state)
    # D-37: the one /health names (the oldest still pending); with none pending, the oldest not yet reviewed
    named = next((m for m in markers if _pending_of_marker(project_id, m) is not None), None)
    named = named or next((m for m in markers if m.get("links") and not m.get("reviewed")), None)
    payload = named or {}
    links = payload.get("links", [])
    current = str(payload.get("change_id", ""))
    if not links or payload.get("reviewed"):
        raise InputError(f"No semantic change is waiting for review (asked for {change_id}).",
                         next_step=f"Run /health {project_id} to see what keeps health DIRTY.")
    if change_id != current.upper():
        raise InputError(f"{change_id} is not the change waiting for review; /health names {current}.",
                         next_step=f"Run /trace {project_id} --reviewed {current}.")
    reviewed = {"at": utc_now(), "reason": reason.strip() or "BA reviewed the flagged trace links; nothing downstream changes."}
    graph = load_graph(project_id)
    edges = 0
    for edge in graph.get("edges", []):
        if edge.get("from") == current and edge.get("suspicious"):
            edge["review_status"] = "reviewed"
            edge["reviewed_at"] = reviewed["at"]
            edges += 1
    save_graph(project_id, graph)
    if state.get("suspicious_trace_links") == payload:
        update_state(project_id, suspicious_trace_links={**payload, "reviewed": reviewed})
    else:
        queue = [{**item, "reviewed": reviewed} if item == payload else item for item in state.get(SEMANTIC_QUEUE_KEY, [])]
        update_state(project_id, **{SEMANTIC_QUEUE_KEY: queue})
    return {"event_id": current, "reviewed_links": edges, **reviewed}


def regeneration_steps(pending: list[str], project_id: str | None = None) -> list[str]:
    """IMP-360/369: the commands that regenerate `pending` artifacts, in order, ending with /backlog.

    IMP-435 (A-13.3): without specs there is nothing to regenerate in a chain: `/specs` compiles the brief it needs, and
    `/brief` then `/backlog` would not reach the specs `/backlog` waits for."""
    steps = list(dict.fromkeys(STALE_ARTIFACT_OWNERS.get(rel, "/backlog") for rel in pending))
    if project_id and not layout.artifact_path(workspace_path(project_id), "specs").exists():
        return ["/specs", "/backlog"]
    order = ["/brief", "/specs"]
    return [step for step in order if step in steps] + ["/backlog"]


def suspicious_trace_link_findings(project_id: str) -> list[str]:
    pending = pending_suspicious_links(project_id)
    if pending is None:
        return []
    change_id = pending["change_id"]
    targets = ", ".join(str(item.get("to")) for item in pending["links"][:8] if item.get("to"))
    suffix = f" Targets: {targets}." if targets else ""
    chain = ", then ".join(regeneration_steps(pending["pending"], project_id))
    if not pending["pending"] and not pending.get("legacy"):
        return [
            f"Semantic change may invalidate downstream trace links for {change_id}; BA review required before "
            f"implementation handoff.{suffix} {', '.join(pending['regenerated']) or '/specs, /backlog'} regenerated the "
            f"documents without applying the change, so the mark stays. "
            f"Apply it as an answer (### GAP-...) and regenerate, or record the review with "
            f"/trace {project_id} --reviewed {change_id}."
        ]
    if pending.get("legacy"):
        return [
            f"Semantic change may invalidate downstream trace links for {change_id}; BA review required before "
            f"implementation handoff.{suffix} Review the targets, then record the review with "
            f"/trace {project_id} --reviewed {change_id}."
        ]
    return [
        f"Semantic change may invalidate downstream trace links for {change_id}; BA review required before implementation handoff."
        + suffix
        + f" Review the targets, then run {chain}; or, if nothing downstream has to change, record the review with "
        f"/trace {project_id} --reviewed {change_id}."
    ]


def backlog_privacy_findings(project_id: str) -> dict[str, list[str]]:
    result = evaluate_backlog_privacy(project_id)
    messages = [
        f"Backlog privacy scan finding in {item['path']}:{item['line']} ({item['pattern']})."
        for item in result["findings"]
    ]
    if result["verdict"] == "BLOCKED":
        return {"findings": messages, "warnings": []}
    return {"findings": [], "warnings": messages}


def implementation_feedback_findings(project_id: str) -> list[str]:
    state = read_json(state_path(project_id), {})
    payload = state.get("implementation_feedback", {})
    open_by_story = payload.get("open_by_story", {}) if isinstance(payload, dict) else {}
    if not isinstance(open_by_story, dict) or not open_by_story:
        return []
    return [
        "Open implementation feedback blocks DoD for "
        + ", ".join(f"{story} ({len(ids)})" for story, ids in sorted(open_by_story.items()))
        + "."
    ]


_NOT_INDEXED_RE = re.compile(r"^(\S+) is not indexed in memory\.$")
_STALE_STORIES_PREFIX = "Backlog contains Stale stories after source changes: "
_COVERAGE_RE = re.compile(r"^Coverage question (?P<id>GAP-COV-\S+) is open: ")
# the two drift lines of `drift.derived_drift_warnings` (blockers only under drift_gate.strict)
_DRIFT_RE = re.compile(r"^Derived artifact `(?P<id>[^`]+)` (may have DRIFTED|cannot be verified): ")


FIX_TEXT = {
    "en": {
        "reindex": "Run /reindex {pid}.",
        "late_one": "Decide the late change: run {steps}.",
        "late_many": "Decide the late changes: run {steps}.",
        "coverage": "Answer {question} (Option: A replaces, Option: B complements): run /resolve-gaps {pid} --source ANSWERS.",
        "feedback": "Record the decision on each finding with /implementation-feedback {pid} --source FILE (same id, status resolved).",
        "stale": "Review each story against the change, then move it back: run {steps}.",
        "other": "Fix it with the command that owns that artifact (never by hand); /health {pid} lists it.",
        "drift": "Run /{artifact} {pid}: drift_gate.strict blocks until it is regenerated from its changed source.",
        "knowledge": "Knowledge changed after {stale} {verb} generated.",
        "was": "was", "were": "were",
        "semantic": "Semantic change {change} may invalidate downstream trace links",
        "targets": " (targets: {targets}).",
        "review_first": "Review the targets, then ",
        "or_record": " If nothing downstream has to change, record the review instead with /trace {pid} --reviewed {change}.",
        "record_only": "Review the targets, then record the review with /trace {pid} --reviewed {change}",
        "or_apply": "; or apply the change as an answer (### GAP-...) and regenerate.",
        "run": "Run {steps}.",
        "then": ", then ",
    },
    "es": {
        "reindex": "Corré /reindex {pid}.",
        "late_one": "Decidí el cambio tardío: corré {steps}.",
        "late_many": "Decidí los cambios tardíos: corré {steps}.",
        "coverage": "Respondé {question} (Opción: A reemplaza, Opción: B complementa): corré /resolve-gaps {pid} --source ANSWERS.",
        "feedback": "Registrá la decisión sobre cada hallazgo con /implementation-feedback {pid} --source FILE (mismo id, estado resolved).",
        "stale": "Revisá cada historia contra el cambio y devolvela a Draft: corré {steps}.",
        "other": "Arreglalo con el comando dueño de ese artefacto (nunca a mano); /health {pid} lo lista.",
        "drift": "Corré /{artifact} {pid}: drift_gate.strict bloquea hasta que se regenere desde su fuente cambiada.",
        "knowledge": "El conocimiento cambió después de generar {stale}.",
        "was": "", "were": "",
        "semantic": "El cambio semántico {change} puede invalidar vínculos de trazabilidad aguas abajo",
        "targets": " (destinos: {targets}).",
        "review_first": "Revisá los destinos y después ",
        "or_record": " Si nada aguas abajo tiene que cambiar, registrá la revisión con /trace {pid} --reviewed {change}.",
        "record_only": "Revisá los destinos y registrá la revisión con /trace {pid} --reviewed {change}",
        "or_apply": "; o aplicá el cambio como respuesta (### GAP-...) y regenerá.",
        "run": "Corré {steps}.",
        "then": ", luego ",
    },
}


def health_fixes(project_id: str, collected: dict | None = None) -> list[dict]:
    """IMP-369: each /health finding with the command that clears it, in the order to run them.

    One classification for the DIRTY gate of /backlog, /quality and
    /refine-backlog and for /next, so both name the same concrete next command.
    Each entry: `findings` (the /health lines it covers), `fix` (one sentence
    the BA reads) and `steps` (the commands, in order). The regeneration chain
    comes last and always ends with /backlog: it is what the DIRTY gate waits for.
    """
    from .core.text import project_language

    collected = collected or collect_health(project_id)
    findings = list(collected["findings"])
    pid = project_id
    text = FIX_TEXT[project_language(project_id)]  # IMP-441 (D-37): the sentences speak the workspace language
    joiner = text["then"]
    entries: dict[str, dict] = {}

    def add(key: str, rank: int, finding: str, fix: str, steps: list[str]) -> None:
        entry = entries.setdefault(key, {"kind": key.split("-")[0], "rank": rank, "findings": [], "fix": fix, "steps": steps})
        entry["findings"].append(finding)

    chain_findings = set(collected.get("knowledge_staleness", [])) | set(collected.get("suspicious_trace_links", []))
    pending: list[str] = []
    for finding in findings:
        if finding in chain_findings:
            continue
        if _NOT_INDEXED_RE.match(finding):
            add("reindex", 0, finding, text["reindex"].format(pid=pid), [f"/reindex {pid}"])
        elif finding == "Blocking gaps remain open.":
            changes = _open_change_gaps(project_id)
            if changes:
                steps = [f"/gaps {pid} --id {gap} --disposition accepted|rejected" for gap in changes]
                add("gaps", 1, finding, text["late_many" if len(changes) > 1 else "late_one"].format(steps=joiner.join(steps)), steps)
            else:
                fix, steps = blocking_gap_fix(project_id)
                add("gaps", 1, finding, fix, steps)
        elif (coverage := _COVERAGE_RE.match(finding)):  # release review I-1: answered with /resolve-gaps, Option A or B
            add("gaps-coverage", 1, finding, text["coverage"].format(pid=pid, question=coverage.group("id")),
                [f"/resolve-gaps {pid} --source ANSWERS"])
        elif finding.startswith("Open implementation feedback blocks DoD"):
            add("feedback", 2, finding, text["feedback"].format(pid=pid), [f"/implementation-feedback {pid} --source FILE"])
        elif finding.startswith(_STALE_STORIES_PREFIX):
            stories = [s.strip() for s in finding[len(_STALE_STORIES_PREFIX):].rstrip(".").split(",") if s.strip()]
            steps = [f"/story-status {pid} --story {story} --set Draft" for story in stories]
            add("stale", 3, finding, text["stale"].format(steps=joiner.join(steps)), steps)
        elif (drift := _DRIFT_RE.match(finding)):
            # IMP-448 (review I-2): under drift_gate.strict a drift line blocks; regenerating the artifact clears it, /health never does
            artifact = drift.group("id")
            add(f"drift-{artifact}", 4, finding, text["drift"].format(artifact=artifact, pid=pid), [f"/{artifact}"])
        else:
            add(f"other-{len(entries)}", 4, finding, text["other"].format(pid=pid), [f"/health {pid}"])
    knowledge = [f for f in findings if f in set(collected.get("knowledge_staleness", []))]
    suspicious = [f for f in findings if f in set(collected.get("suspicious_trace_links", []))]
    if knowledge:
        pending += pending_stale_artifacts(project_id)
    review = pending_suspicious_links(project_id) if suspicious else None
    if review:
        pending += review["pending"]
    from .health_text import line_text

    language = project_language(project_id)
    for entry in entries.values():
        entry["label"] = " ".join(line_text(finding, language) for finding in entry["findings"])
    if knowledge or suspicious:
        pending = list(dict.fromkeys(pending))
        steps = regeneration_steps(pending, project_id)
        fix = text["run"].format(steps=joiner.join(steps))
        labels = []
        if knowledge:
            stale = ", ".join(rel.rsplit("/", 1)[-1] for rel in pending_stale_artifacts(project_id))
            verb = text["was"] if len(pending_stale_artifacts(project_id)) == 1 else text["were"]
            labels.append(text["knowledge"].format(stale=stale, verb=verb).replace("  ", " "))
        if review:
            targets = ", ".join(str(item.get("to")) for item in review["links"][:8] if item.get("to"))
            labels.append(text["semantic"].format(change=review["change_id"])
                          + (text["targets"].format(targets=targets) if targets else "."))
            fix = (text["review_first"] + fix[0].lower() + fix[1:]
                   + text["or_record"].format(pid=pid, change=review["change_id"]))
            if (review.get("legacy") or not review["pending"]) and not knowledge:
                # recorded before IMP-369 (regeneration cannot be dated against it), or regenerated without applying anything
                steps = [f"/trace {pid} --reviewed {review['change_id']}"]
                fix = (text["record_only"].format(pid=pid, change=review["change_id"])
                       + ("." if review.get("legacy") else text["or_apply"]))
        entries["chain"] = {"kind": "review" if review and not knowledge else "chain", "rank": 5,
                            "findings": knowledge + suspicious, "label": " ".join(labels), "fix": fix,
                            "steps": steps, "pending": pending, "review": review}
    return [{k: v for k, v in entry.items() if k != "rank"}
            for entry in sorted(entries.values(), key=lambda e: e["rank"])]


THEN_JOINER = {"en": ", then ", "es": ", luego "}


def open_blocking_gaps(project_id: str) -> list[str]:
    """The ids of the blocking gaps still open in gaps.md, in the order the file lists them."""
    path = layout.artifact_path(workspace_path(project_id), "gaps")
    if not path.exists():
        return []
    blocking = blocking_severities(load_config(project_id))
    return [str(gap.get("id", "")).strip("`") for gap in parse_gap_table(path.read_text(encoding="utf-8", errors="replace"), include_legacy=True)
            if is_blocking(gap, blocking)]


def blocking_gap_fix(project_id: str) -> tuple[str, list[str]]:
    """IMP-435 (A-13): what closes each blocking gap: the brief settings are confirmed with /brief, the rest are the client's answers."""
    from .brief_schema import SETTINGS_GAP_ID, brief_settings_proposal

    from .core.text import project_language

    es = project_language(project_id) == "es"  # IMP-435 (M-2)
    pid = project_id
    ids = open_blocking_gaps(project_id)
    steps: list[str] = []
    parts: list[str] = []
    if SETTINGS_GAP_ID in ids:
        proposal = brief_settings_proposal(project_id)
        steps.append(f"/brief {pid} --profile {','.join(proposal['profiles'])} --genesis {proposal['genesis']}")
        parts.append(f"Confirmá los ajustes del brief ({SETTINGS_GAP_ID}): corré {steps[-1]}." if es
                     else f"Confirm the brief settings ({SETTINGS_GAP_ID}): run {steps[-1]}.")
    rest = [gap for gap in ids if gap != SETTINGS_GAP_ID]
    if rest or not steps:
        steps.append(f"/resolve-gaps {pid} --source ANSWERS")
        if es:
            parts.append((f"Cerrá {', '.join(rest)} " if rest else "Cerralos ")
                         + f"con las respuestas del cliente: corré /resolve-gaps {pid} --source ANSWERS.")
        else:
            parts.append((f"Close {', '.join(rest)} " if rest else "Close them ")
                         + f"with the client's answers: run /resolve-gaps {pid} --source ANSWERS.")
    return " ".join(parts), steps


def _open_change_gaps(project_id: str) -> list[str]:
    """Open GAP-CHG-* rows (IMP-337): late changes that wait for the BA, not the client."""
    path = layout.artifact_path(workspace_path(project_id), "gaps")
    if not path.exists():
        return []
    return sorted(
        str(gap.get("id", "")).strip("`") for gap in parse_gap_table(path.read_text(encoding="utf-8", errors="replace"), include_legacy=True)
        if str(gap.get("id", "")).strip("`").startswith("GAP-CHG-") and str(gap.get("status", "")).strip("`").upper() != "CLOSED"
    )


def change_metric_governed_files(project_id: str) -> set[str]:
    """0.52.0 release review I-3: the request files (workspace-relative) of the changes whose own `GAP-METRIC-SOURCE*` gaps
    are all CLOSED. `/ingest --change` asks the metric gap in the change's gaps.md, so the change's answer governs the
    figure of its own request, as the project's metric gaps govern the client evidence folders (`CLIENT_EVIDENCE_DIRS`)."""
    from .changes import change_gaps_path, list_changes

    base = workspace_path(project_id)
    governed: set[str] = set()
    for change_id, entry in list_changes(project_id).items():
        source = str((entry or {}).get("source", "")).strip()
        path = change_gaps_path(base, change_id)
        if source and path.is_file() and metric_source_gaps_closed(path.read_text(encoding="utf-8", errors="replace")):
            governed.add(source)
    return governed


def metric_source_gaps_closed(gaps_text: str) -> bool:
    """IMP-332: True when gaps.md tracks GAP-METRIC-SOURCE and every such gap is CLOSED."""
    metric_gaps = [
        gap for gap in parse_gap_table(gaps_text, include_legacy=True)
        if str(gap.get("id", "")).strip("`").startswith("GAP-METRIC-SOURCE")
    ]
    return bool(metric_gaps) and all(str(gap.get("status", "")).strip("`").upper() == "CLOSED" for gap in metric_gaps)


def has_blocking_open_gap(text: str, severities: set[str] | None = None) -> bool:
    blocking = severities or blocking_severities({})
    for gap in parse_gap_table(text, include_legacy=True):
        if is_blocking(gap, blocking):
            return True
    return False
