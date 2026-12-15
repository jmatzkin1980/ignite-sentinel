"""Counts-based "ready to build" verdict and the single next step (IMP-248).

`build_readiness_verdict` is the only place that decides, for a workspace:
- the gap counts (one counter, configured blocking severities);
- the verdict: READY / READY_WITH_WARNINGS / NOT_READY;
- what blocks it, what only warns, and which checks could not run;
- the gate matrix (gaps, brief, implementability, crystallization, drift, story DoR);
- the next step.

`/status`, `/dashboard` and MCP (through `/status`) read it; skills cite it. It
reads governed artifacts only and writes nothing. The maturity score is
published next to the verdict, never instead of it: the gates do not change.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .assumptions import assumptions_projection
from .commands import skill_for_command
from .core import layout
from . import health_catalog as catalog
from .core.state import nothing_ingested, read_state
from .core.text import placeholder_flags, project_language
from .story_ids import change_story_paths
from .core.words import display_kind, localize_words
from .coverage_question import (
    open_change_question_ids as open_change_coverage_questions, open_overlap_question_ids, open_question_ids as open_coverage_questions,
)
from .development_readiness import compute_development_readiness, compute_unit_implementability
from .source_registry import registry_warnings
from .sources import source_registry_summary
from .gaps import BLOCKING_GAP_STATUSES, blocking_severities, count_gaps, is_blocking, parse_gap_table
from .workspace import load_config, workspace_path
from .workspace_state import WorkspaceState, workspace_state

DRIFT_CODES = ("derived_unverifiable", "derived_unverifiable_strict", "derived_drifted", "derived_drifted_strict")
VERDICTS = ("READY", "READY_WITH_WARNINGS", "NOT_READY")
BRIEF_BLOCK_STAGES = {"BRIEF_BELOW_THRESHOLD", "SELF_CORRECTION_FAILED", "UNITS_NOT_IMPLEMENTABLE"}


def decide_verdict(blockers: list, warnings: list, partial: list | None = None) -> str:
    """The one rule: a blocker is NOT_READY, a warning or an unrun check READY_WITH_WARNINGS, else READY (project and change)."""
    if blockers:
        return "NOT_READY"
    if warnings or partial:
        return "READY_WITH_WARNINGS"
    return "READY"


def change_versions(project_id: str, change_id: str) -> list[dict[str, str]]:
    """H27 inc 6a: the new versions of the change's sources nobody confirmed, each with the command that confirms it."""
    from .changes import get_change
    from .source_registry import change_unconfirmed_versions
    from .sources import load_source_manifest

    change = get_change(project_id, change_id)
    found = change_unconfirmed_versions(load_source_manifest(project_id), change.get("sources") or [])
    return [{**item, "command": f"/sources {project_id} --id {item['version_of']} --superseded-by {item['id']}"}
            for item in found]


def version_sentence(project_id: str, item: dict[str, str], es: bool) -> str:
    """H27 inc 6a: the one sentence that names an unconfirmed version (`/next`, the verdict and `/status` share it)."""
    new, old = item["id"], item["version_of"]
    if es:
        return (f"Hay una versión nueva sin confirmar: {new} de {old}. Confirmá cuál rige: {item['command']} "
                f"(o /sources {project_id} --id {new} --current si conviven).")
    return (f"There is an unconfirmed new version: {new} of {old}. Confirm which one governs: {item['command']} "
            f"(or /sources {project_id} --id {new} --current if both stay).")


def build_change_verdict(project_id: str, change_id: str) -> dict[str, Any]:
    """IMP-406: the readiness verdict of one change, decided by the project's rule over the change's own gates."""
    from .change_escalation import escalation_warnings
    from .changes import change_language, deferred_gaps, get_change
    from .crosses.state import KIND_LABELS, cross_status
    from .extraction.coverage import extraction_coverage, legacy_confirmed_message, preserved_coverage
    from .extraction.verify import verification_gap_text, verification_needed
    from .change_coherence import coherence_ready, coherence_state
    from .prior_decisions import pre_decided_gaps

    change = get_change(project_id, change_id)
    es = change_language(project_id, change) == "es"
    lang = "es" if es else "en"
    blocking_open = int((change.get("gap_counts") or {}).get("blocking_open", 0) or 0)
    extraction = extraction_coverage(project_id, change_id)
    preserved = preserved_coverage(project_id, change_id)
    crosses = cross_status(project_id, change_id)
    deferred = deferred_gaps(project_id, change_id)
    build = [d["id"] for d in deferred if d["impact"] == "construccion"]
    operational = [d["id"] for d in deferred if d["impact"] == "operativo"]
    extraction_open = not extraction["complete"] or int(extraction.get("proposed", 0) or 0) > 0 or not preserved["complete"]

    blockers: list[str] = []
    warnings: list[str] = []
    if blocking_open:
        blockers.append(f"{blocking_open} pregunta(s) bloqueante(s) abierta(s)" if es else f"{blocking_open} blocking question(s) open")
    if extraction_open:
        blockers.append(f"la extracción no está completa ({extraction['text']})" if es
                        else f"the extraction is not complete ({extraction['text']})")
    if crosses["missing"]:
        labels = ", ".join(KIND_LABELS[lang][kind] for kind in crosses["missing"])
        blockers.append(f"faltan cruces: {labels}" if es else f"cross-reads missing: {labels}")
    coherence = coherence_state(project_id, change_id)["state"]  # does not render while nothing is recorded and the change is not ready
    if coherence in ("missing", "stale") and coherence_ready(project_id, change_id):  # before that, the crosses block
        blockers.append(("falta la coherencia entre lentes" if coherence == "missing" else "la coherencia entre lentes quedó vieja") if es
                        else ("the lens coherence is missing" if coherence == "missing" else "the lens coherence is stale"))
    if build:
        ids = ", ".join(build)
        blockers.append(f"{len(build)} pendiente(s) diferido(s) frenan la construcción: {ids}" if es
                        else f"{len(build)} deferred item(s) hold back the build: {ids}")
    if operational:
        ids = ", ".join(operational)
        warnings.append(f"{len(operational)} pendiente(s) diferido(s) operativo(s): {ids}" if es
                        else f"{len(operational)} operational deferred item(s): {ids}")
    brief_state = _brief_state(workspace_path(project_id), change_id, change)
    brief_missing, brief_stale = brief_state == "missing", bool(brief_state)
    has_rows = _has_unit_rows(project_id, change_id)
    if brief_stale:
        blockers.append(("el brief del cambio no está compilado" if brief_missing else "el brief del cambio quedó viejo") if es
                        else ("the change brief is not compiled" if brief_missing else "the change brief is stale")
                        )
    if not has_rows:
        blockers.append("el cambio no tiene filas EARS con Delta ADDED, MODIFIED o REMOVED" if es
                        else "the change has no EARS rows with Delta ADDED, MODIFIED or REMOVED")
    pre_decided = pre_decided_gaps(project_id, change_id)
    if pre_decided:
        ids = ", ".join(p["id"] for p in pre_decided)
        warnings.append(f"{len(pre_decided)} pregunta(s) ya decidida(s) a confirmar: {ids}" if es
                        else f"{len(pre_decided)} already-decided question(s) to confirm: {ids}")
    from .change_assumptions import open_change_assumptions

    assumed = open_change_assumptions(project_id, change_id)  # IMP-412: visible, never blocking
    if assumed:
        ids = ", ".join(row["id"] for row in assumed)
        warnings.append(f"{len(assumed)} supuesto(s) a validar: {ids}" if es
                        else f"{len(assumed)} assumption(s) to validate: {ids}")
    warnings.extend(str(w["message"]) for w in escalation_warnings(project_id, change_id) if not w.get("decided"))
    warnings.extend(version_sentence(project_id, v, es) for v in change_versions(project_id, change_id))
    need = verification_needed(project_id, change_id, int(extraction.get("total", 0) or 0))
    if need["needed"]:
        warnings.append(verification_gap_text(need, es))
    if extraction.get("legacy_ids"):
        warnings.append(legacy_confirmed_message(extraction["legacy_ids"], lang))
    gate_matrix = [
        {"gate": "gaps", "state": "OPEN" if blocking_open else "CLEAR", "blocks": bool(blocking_open)},
        {"gate": "extraction", "state": "INCOMPLETE" if extraction_open else "COMPLETE", "blocks": extraction_open},
        {"gate": "crosses", "state": "MISSING" if crosses["missing"] else "DONE", "blocks": bool(crosses["missing"])},
        {"gate": "coherence", "state": coherence.upper(), "blocks": coherence in ("missing", "stale")},
        {"gate": "deferred", "state": "BUILD" if build else ("OPERATIONAL" if operational else "NONE"), "blocks": bool(build)},
        {"gate": "brief", "state": "STALE" if brief_stale else "CURRENT", "blocks": brief_stale},
        {"gate": "requirements", "state": "PRESENT" if has_rows else "NONE", "blocks": not has_rows},
        {"gate": "verification", "state": "NOT_RUN" if need["last"] is None else ("DUE" if need["needed"] else "RUN"),
         "blocks": False},
    ]
    return {
        "change_id": change_id,
        "verdict": decide_verdict(blockers, warnings),
        "blockers": blockers,
        "warnings": warnings,
        "gate_matrix": gate_matrix,
        "deferred": {"construccion": len(build), "operativo": len(operational)},
    }


def build_readiness_verdict(project_id: str, release: str | None = None, *, health_state: WorkspaceState | None = None) -> dict[str, Any]:
    ws = health_state or workspace_state(project_id)  # IMP-448: the one result of the state; health and drift are read from it
    base = workspace_path(project_id)
    state = read_state(project_id, {})
    config = load_config(project_id)
    severities = blocking_severities(config)
    gaps_path = layout.artifact_path(base, "gaps")
    discovered = gaps_path.exists()
    gaps = parse_gap_table(gaps_path.read_text(encoding="utf-8")) if discovered else []
    counts = count_gaps(gaps, severities)
    blocking_open = sorted(str(g["id"]).strip("`") for g in gaps if is_blocking(g, severities, BLOCKING_GAP_STATUSES))

    blockers: list[str] = []
    warnings: list[str] = []
    partial: list[dict[str, str]] = []
    # IMP-398: a workspace that only holds changes has no project discovery to run; its changes answer for it.
    overview: list[dict[str, Any]] | None = None
    if state.get("changes") and (release if release is not None else _active_release()) is None:
        overview = changes_overview(project_id)
    change_only = overview is not None and not layout.artifact_path(base, "requirements").exists()
    if not discovered and not change_only:
        blockers.append(f"Discovery has not run: there is no {layout.rel('gaps')}.")
    if blocking_open:
        blockers.append(f"{len(blocking_open)} blocking gap(s) open: {', '.join(blocking_open)}.")

    if change_only and not discovered:
        # no project discovery to run: the changes' own steps answer for it, so this gate does not apply (and does not block)
        gaps_gate = {"gate": "gaps", "state": "NOT_APPLICABLE", "blocks": False}
    else:
        gaps_gate = {"gate": "gaps", "state": "BLOCKING_OPEN" if blocking_open else ("CLEAR" if discovered else "NOT_RUN"), "blocks": bool(blocking_open) or not discovered}
    gate_matrix = [gaps_gate]

    stage = str(state.get("readiness_stage", "DISCOVERY_RAW"))
    brief_exists = layout.artifact_path(base, "brief").exists()
    brief_state = stage if stage in BRIEF_BLOCK_STAGES else ("PASSED" if brief_exists else "NOT_RUN")
    gate_matrix.append({"gate": "brief_gate", "state": brief_state, "blocks": stage in BRIEF_BLOCK_STAGES})
    if stage in BRIEF_BLOCK_STAGES:
        blockers.append(f"/brief stopped the phase close: {stage}.")
    elif not brief_exists:
        partial.append({"check": "brief_gate", "reason": "No project brief yet; the brief gate has not run."})
    # IMP-325: the brief v2 states its own "Ready to build" line. A PM saw /status say
    # READY_WITH_WARNINGS while the brief said "Ready to build: no. 15 pending marks block";
    # both answer the same question, so the brief's "no" now blocks the verdict too.
    ready_to_build = brief_ready_to_build(base) if brief_exists else None
    if ready_to_build and ready_to_build["ready"] is False:
        blockers.append(f"The project brief says: {ready_to_build['line']} Close the gaps its pending marks name.")

    impl = compute_unit_implementability(project_id)
    impl_summary = impl.get("summary", {}) if isinstance(impl, dict) else {}
    impl_gate = impl_summary.get("gate", {}) if isinstance(impl_summary.get("gate"), dict) else {}
    impl_cfg = config.get("implementability_gate", {}) if isinstance(config.get("implementability_gate"), dict) else {}
    not_implementable = list(impl_summary.get("not_implementable", []))
    deferred = list(impl_summary.get("deferred_to_context", []))
    impl_blocks = bool(impl_cfg.get("strict", False)) and bool(not_implementable)
    gate_matrix.append({"gate": "implementability_gate", "state": str(impl_gate.get("state", "NOT_RUN")), "blocks": impl_blocks})
    if not impl_summary.get("units_total"):
        partial.append({"check": "implementability_gate", "reason": "No requirement units; implementability was not measured."})
    if not_implementable:
        (blockers if impl_blocks else warnings).append(f"Not implementable from discovery evidence: {', '.join(not_implementable)}.")
    if deferred:
        warnings.append(f"DEFERRED_TO_CONTEXT (reported, not blocking): {', '.join(deferred)}.")

    development = compute_development_readiness(project_id)
    dev_summary = development.get("summary", {}) if isinstance(development, dict) else {}
    crystallization = dev_summary.get("crystallization_gate", {}) if isinstance(dev_summary.get("crystallization_gate"), dict) else {}
    # IMP-439 (D-06): a workspace that only holds changes has no project knowledge or stories to grade; its changes answer
    gate_matrix.append({"gate": "crystallization_gate", "state": "NOT_APPLICABLE" if change_only else str(crystallization.get("state", "NOT_RUN")), "blocks": False})
    if not dev_summary.get("cells_total"):
        partial.append({"check": "crystallization_gate", "reason": "No knowledge units; development certainty was not measured."})
    elif change_only:
        pass  # IMP-439 (D-06): the project has no discovery of its own here; the changes answer for it
    elif crystallization and not crystallization.get("ready_for_development", False):
        warnings.append(f"Development certainty: {crystallization.get('state')}.")

    # IMP-448 (H28-08/09): the drift lines and the health blockers come from the one result; strict drift is one blocker
    # (its own gate row), every other blocker of health is one blocker per fix, and a transient line never blocks.
    drift_lines = [line for line in (*ws.blockers, *ws.warnings) if line.code in DRIFT_CODES]
    drift_blocks = any(line.cls == catalog.BLOCKS for line in drift_lines)
    gate_matrix.append({"gate": "drift", "state": "STALE" if drift_lines else "CLEAN", "blocks": drift_blocks})
    (blockers if drift_blocks else warnings).extend(line.text for line in drift_lines)
    # IMP-448 (review I-1): an unclassified line has no catalog entry; it is a plain health blocker and never crashes the verdict
    own = {line.key for line in ws.blockers if (entry := catalog.BY_CODE.get(line.code)) is not None and entry.verdict == "own"}
    health_blockers = [f"{fix['label']} {fix['fix']}" for fix in ws.fixes if not set(fix["findings"]) <= own]
    if health_blockers:
        blockers.extend(health_blockers)
        gate_matrix.append({"gate": "health", "state": "DIRTY", "blocks": True})

    # IMP-250a: an open F-NN row is a cross that never finished; an unconfirmed new
    # version waits for a person to say which one governs. Both warn, neither blocks.
    sources = source_registry_summary(project_id)
    source_findings = registry_warnings(sources)
    gate_matrix.append({"gate": "sources", "state": "OPEN" if source_findings else "CLEAN", "blocks": False})
    warnings.extend(source_findings)
    from .sources import unsupported_sources  # REL-061 (D3): files in 1_sources/ Sentinel cannot read: needs attention, never blocking

    prefix = "No se cargó" if project_language(project_id) == "es" else "Not loaded"
    warnings.extend(f"{prefix}: {item['path']}. {item['reason']} {item['next_step']}"
                    for item in unsupported_sources(base, project_language(project_id)))

    projection = assumptions_projection(project_id)
    risky = list((projection.get("summary") or {}).get("test_before_advancing_ids", []))
    if risky:
        warnings.append(f"Test before advancing (high risk, high uncertainty): {', '.join(risky)}.")

    stories = {} if change_only else _story_items(base, state)  # IMP-439 (D-06): the stories there are the changes' own
    failed_dor = sorted(sid for sid, item in stories.items() if item["verdict"] != "READY")
    gate_matrix.append({"gate": "story_dor", "state": ("FAILING" if failed_dor else "PASSED") if stories else ("NOT_APPLICABLE" if change_only else "NOT_RUN"), "blocks": False})
    if not stories and not change_only:
        partial.append({"check": "story_dor", "reason": "No backlog stories; Definition of Ready was not checked."})

    from .release_scope import active_main, active_release  # IMP-267b: the verdict knows the release it covers

    scoped = active_release()
    if release is None:
        release = scoped
    if scoped and release == scoped and active_main() is not None:
        from .release_guide import inherited_blockers  # IMP-269 [A38]: a hard dependency not closed blocks

        inherited = inherited_blockers(active_main(), scoped)
        blockers.extend(inherited)
        gate_matrix.append({"gate": "series_dependencies", "state": "WAITING" if inherited else "CLEAR", "blocks": bool(inherited)})
    elif release is not None and release != scoped:
        partial.append({"check": "release", "reason": f"Release {release} was named outside its scope; run the command with --release {release} for a verdict over that release's brief and backlog. This verdict covers the whole workspace."})

    if change_only and overview is not None:
        # IMP-402: `done` means the request is fully extracted (its coverage is in the change's step), so a done
        # change adds no warning; a pending one blocks with its step
        pending = [item for item in overview if item["next_step"]["key"] not in ("done", "close")]
        blockers[:0] = [_change_blocker(project_id, item) for item in pending]

    verdict = decide_verdict(blockers, warnings, partial)

    metrics_score = _maturity_score(project_id)
    result: dict[str, Any] = {
        "project_id": project_id,
        "release": release,
        "verdict": verdict,
        "blocking_open": blocking_open,
        "blockers": blockers,
        "warnings": warnings,
        "partial_coverage": partial,
        "counts": counts,
        "gate_matrix": gate_matrix,
        "by_item": {"workspace": {"verdict": verdict, "blocking_open": len(blocking_open)}, **stories},
        "maturity_score": metrics_score,
        "sources": sources,
        "ready_to_build": ready_to_build,
    }
    assumed_blocking = sorted(
        {str(row.get("closes_gap", "")).upper() for row in projection.get("assumptions", [])} & set(blocking_open)
    )
    result["next_step"] = next_step(project_id, state, result, has_stories=bool(stories), has_brief=brief_exists,
                                    assumed_blocking=assumed_blocking, health_state=ws)
    # IMP-396: only a workspace with changes grows the key (path A stays as it was), and never inside a
    # release scope: changes are project-level, a release verdict covers the release only.
    if overview is not None and release is None:
        result["changes"] = overview
        if result["changes"] and not layout.artifact_path(base, "requirements").exists():
            # a change-only workspace has no project to ingest or write a PRD for: the next step is the change's
            result["next_step"] = _first_change_step(result["changes"])
        elif not result["changes"] and state.get("changes") and not layout.artifact_path(base, "requirements").exists():
            result["next_step"] = _all_changes_closed_step(project_id)  # C2: no open change and no project: open a new change
    if (closed := _closed_release_step(project_id, release)) is not None:
        result["next_step"] = closed  # D-2 tail: a closed release has nothing left to derive
    return result


ALL_CLOSED_TEXT = {
    "en": ("Open a new change", "Every change of {pid} is closed (read-only) and the workspace has no project requirement. "
           "Open a new change with /ingest {pid} --source PATH --change."),
    "es": ("Abrir un cambio nuevo", "Todos los cambios de {pid} están cerrados (de solo lectura) y el workspace no tiene requerimiento de proyecto. "
           "Abrí un cambio nuevo con /ingest {pid} --source PATH --change."),
}
RELEASE_CLOSED_TEXT = {
    "en": ("Release {rid} is closed", "{rid} is closed ({date}): it is read-only; nothing to derive. Check the next release or open a change."),
    "es": ("{rid} está cerrada", "{rid} está cerrada ({date}): es de solo lectura; no hay nada que derivar. Mirá la release siguiente o abrí un cambio."),
}


def _all_changes_closed_step(project_id: str) -> dict[str, Any]:
    """C2: reuses the `ingest` key (the step is loading a new request); the command opens a change, never the closed one."""
    title, text = ALL_CLOSED_TEXT[project_language(project_id)]
    command = f"/ingest {project_id} --source PATH --change"
    return {"key": "ingest", "title": title, "text": text.format(pid=project_id), "command": command,
            "needs_input": placeholder_flags(command), "skill": skill_for_command(command)}


def _closed_release_step(project_id: str, release: str | None) -> dict[str, Any] | None:
    """D-2 tail: the scoped release is closed (the series partition's `closed` map, as `release_scope._refuse_closed_release`
    reads it): a terminal step pointing at `/status`, never `handoff`."""
    from .core.io import read_json
    from .release_scope import active_main
    from .series_scope import series_file

    if not release or active_main() is None:
        return None
    partition = read_json(series_file(Path(active_main()), "series_partition", None), None)
    closed = ((partition or {}).get("closed") or {}) if isinstance(partition, dict) else {}
    if release not in closed:
        return None
    title, text = RELEASE_CLOSED_TEXT[project_language(project_id)]
    command = f"/status {project_id} --release {release}"
    return {"key": "release_closed", "title": title.format(rid=release),
            "text": text.format(rid=release, date=str((closed[release] or {}).get("date", ""))), "command": command,
            "needs_input": [], "skill": skill_for_command(command)}


def _active_release() -> str | None:
    from .release_scope import active_release

    return active_release()


def _change_blocker(project_id: str, item: dict[str, Any]) -> str:
    """IMP-398: one blocker per pending change, in the change's language: its id, pending step and (lenses) blocking count."""
    from .changes import change_language, get_change

    step = item["next_step"]
    change = get_change(project_id, item["change_id"])
    n = int((change.get("gap_counts") or {}).get("blocking_open", 0) or 0)
    es = change_language(project_id, change) == "es"
    detail = f" ({n} bloqueante/s)" if es and step["key"] == "lenses" else (f" ({n} blocking)" if step["key"] == "lenses" else "")
    return f"{item['change_id']}: {step['key']}{detail}. {step['title']}."


_READY_LINE_PREFIXES = ("Ready to build:", "Listo para construir:")


def brief_ready_to_build(base: Path) -> dict[str, Any] | None:
    """IMP-325: the brief v2's own "Ready to build" line, or None when the brief has none (v1)."""
    path = layout.artifact_path(base, "brief")
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip().lstrip(">*- ").strip()
        for prefix in _READY_LINE_PREFIXES:
            if line.startswith(prefix):
                answer = line[len(prefix):].strip().lower()
                return {"ready": not answer.startswith("no"), "line": line}
    return None


def _story_items(base: Path, state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    gates = state.get("story_gates", {}) if isinstance(state.get("story_gates"), dict) else {}
    items: dict[str, dict[str, Any]] = {}
    for path in sorted(layout.artifact_path(base, "backlog_dir").glob("US-*.md")):
        story_id = path.stem
        gate = gates.get(story_id, {}) if isinstance(gates.get(story_id), dict) else {}
        dor = gate.get("dor", {}) if isinstance(gate.get("dor"), dict) else {}
        missing = list(dor.get("missing", [])) if dor else ["Definition of Ready not evaluated"]
        items[story_id] = {"verdict": "READY" if dor.get("passed") else "NOT_READY", "missing": missing}
    return items


def _maturity_score(project_id: str) -> float:
    from .maturity import maturity_metrics

    score = maturity_metrics(project_id, include_development_readiness=False).get("maturity_score", 0.0)
    return float(score) if isinstance(score, (int, float)) else 0.0


NEXT_STEPS: dict[str, tuple[str, str, str]] = {
    # key: (title, text, command)
    "ingest": ("Load the initial requirement", "Run /ingest PROJECT_ID --source PATH.", "/ingest {pid} --source PATH"),
    # IMP-311: the brief v2 needs its profile and genesis confirmed once; the values are a proposal.
    "brief_settings": ("Confirm the brief settings",
                       "This project compiles the brief v2. Confirm its profile and genesis once with /brief; "
                       "the suggested values come from the raw input, so check them first.",
                       "/brief {pid} --profile {profiles} --genesis {genesis}"),
    "resolve_blocking": ("Waiting for client answers", "Send the client the interview script (/export --artifact gaps --format interview) and run /resolve-gaps when answers return.", "/resolve-gaps {pid} --source PATH"),
    # IMP-420: the project's cross-reads and element-by-element extraction, offered only with evidence.
    "crosses": ("Register the cross-reads of the request",
                "Cross the request with itself and with the prototype, quoting each side verbatim, and register it. Missing: {missing}.",
                "/cross {pid} --kind {kind} --claims PATH"),
    "extract_inventory": ("Inventory the request",
                          "The request has rules, criteria and stories with an id: inventory it element by element.",
                          "/extract {pid}"),
    "extract_proposals": ("Propose the extraction",
                          "Write one cited proposal per pending element of the worksheet and record it.",
                          "/extract {pid} --proposals PATH"),
    "extract_confirm": ("Confirm the extraction",
                        "Confirm the proposals; a flagged one is confirmed one by one.",
                        "/extract {pid} --confirm all"),
    "extract_orphans": ("Take out what left the request",
                        "Some EARS rows cite an element no longer in the request: take each one out with its reason.",
                        "/extract {pid} --reject-item {first_orphan} --reason \"...\""),
    "extract_verify": ("Verify a sample of the extraction",
                       "Re-read a sample of the confirmed elements against the request.",
                       "/extract {pid} --verify"),
    "fix_brief": ("Fix what stopped the brief", "Resolve what /brief reported (threshold, self-correction or implementability) and run /brief again.", "/brief {pid}"),
    "specs": ("Prepare PRD and specs", "Run /specs PROJECT_ID.", "/specs {pid}"),
    "fix_specs": ("Raise the specs above the threshold", "Close the gaps the specs readiness reported and run /specs again.", "/specs {pid}"),
    "backlog": ("Prepare the backlog", "Run /backlog PROJECT_ID.", "/backlog {pid}"),
    "quality": ("Check the backlog", "Run /quality PROJECT_ID and fix the stories that fail Definition of Ready.", "/quality {pid}"),
    "resolve_gaps": ("Resolve pending gaps",
                     "No blocking gap is open. Close the remaining ones if you can, or move on: run /brief, then /specs.",
                     "/resolve-gaps {pid} --source PATH"),
    # IMP-441 (D-43) + H29-02: a new answer revises rules already in force; it never blocks and nothing earlier is replaced
    "coverage_question": ("Answer the coverage question",
                          "A new answer revises rules already in force. Say whether it replaces or complements them "
                          "({ids}): write `Option: A` (replaces what it covers) or `Option: B` (complements) under that gap "
                          "in an answers file and run /resolve-gaps. Until then nothing earlier is marked replaced.",
                          "/resolve-gaps {pid} --source PATH"),
    # H29-07: a gap-answer rule and an extraction row look like the same rule; both are held pending until the BA decides
    "overlap_question": ("Answer the overlap question",
                         "A rule answered as a gap and a row extracted from the request look like the same rule ({ids}). Write "
                         "`Option: A` (one rule, keep the gap answer's wording), `Option: B` (one rule, keep the extraction "
                         "row's wording) or `Option: C` (two different rules, keep both) under each question in an answers "
                         "file and run /resolve-gaps. Until then both rules are held pending and build no story.",
                         "/resolve-gaps {pid} --source PATH"),
    "brief": ("Generate the Project Brief", "Run /brief PROJECT_ID.", "/brief {pid}"),
    # H29a (spec §3.2.3): an unsorted source (root of 1_sources/) is indexed but out of cross-reads and precedence
    "unsorted_source": ("Give an unsorted source its kind",
                        "{id} sits at the root of 1_sources/ (unsorted): it is indexed, but no cross-read or precedence "
                        "rule reads it. Say what it is with /sources --id {id} --kind KIND; the file moves into that folder.",
                        "/sources {pid} --id {id} --kind KIND"),
    # H29a (spec §7): a registered source edited by hand is confirmed as a new version of its row, or reverted.
    "hand_edit": ("Confirm or revert a hand-edited source",
                  "{id} ({path}) changed after it was registered. Confirm the edit as a new version of {id} with "
                  "/sync {pid} --source {path}, or restore the file; until then nothing reads the edit.",
                  "/sync {pid} --source {path}"),
    # IMP-325: the steps /next never gave.
    "brief_missing": ("Regenerate the project brief",
                      "The project brief is missing although the project is past it; regenerate it before going on.",
                      "/brief {pid}"),
    "health": ("Fix what makes the project unhealthy",
               "Health is DIRTY, so /backlog and /quality refuse. Run /health to see why, fix it with the owning "
               "command (never by hand), then continue.",
               "/health {pid}"),
    "handoff": ("Validate and hand off",
                "The backlog and its quality check are done. Run /validate, export what you hand off with /export, "
                "and track each story with /story-status.",
                "/validate {pid}"),
}

# H29a-A9: the steps below were English-only in a Spanish project; `(title, text)` per key, same placeholders as `NEXT_STEPS`
NEXT_STEPS_ES: dict[str, tuple[str, str]] = {
    "ingest": ("Cargar el requerimiento inicial", "Corré /ingest PROJECT_ID --source PATH."),
    "brief_settings": ("Confirmar los ajustes del brief",
                       "Este proyecto compila el brief v2. Confirmá una vez su perfil y su génesis con /brief; los valores "
                       "sugeridos salen del pedido, así que revisalos primero."),
    "resolve_blocking": ("Esperando las respuestas del cliente",
                         "Mandale al cliente el guion de entrevista (/export --artifact gaps --format interview) y corré "
                         "/resolve-gaps cuando vuelvan las respuestas."),
    "crosses": ("Registrar los cruces del pedido",
                "Cruzá el pedido consigo mismo y con el prototipo, citando cada lado textualmente, y registralo. Falta: {missing}."),
    "extract_inventory": ("Inventariar el pedido",
                          "El pedido tiene reglas, criterios e historias con id: inventarialo elemento por elemento."),
    "extract_proposals": ("Proponer la extracción",
                          "Escribí una propuesta citada por cada elemento pendiente de la hoja de trabajo y registrala."),
    "extract_confirm": ("Confirmar la extracción",
                        "Confirmá las propuestas; una marcada se confirma de a una."),
    "extract_orphans": ("Sacar lo que salió del pedido",
                        "Algunas filas EARS citan un elemento que ya no está en el pedido: sacá cada una con su motivo."),
    "extract_verify": ("Verificar una muestra de la extracción",
                       "Volvé a leer una muestra de los elementos confirmados contra el pedido."),
    "fix_brief": ("Arreglar lo que frenó el brief",
                  "Resolvé lo que reportó /brief (umbral, autocorrección o implementabilidad) y corré /brief de nuevo."),
    "specs": ("Preparar el PRD y las specs", "Corré /specs PROJECT_ID."),
    "fix_specs": ("Subir las specs por encima del umbral",
                  "Cerrá los gaps que reportó la preparación de las specs y corré /specs de nuevo."),
    "backlog": ("Preparar el backlog", "Corré /backlog PROJECT_ID."),
    "quality": ("Revisar el backlog",
                "Corré /quality PROJECT_ID y arreglá las historias que no pasan la Definition of Ready."),
    "resolve_gaps": ("Resolver los gaps pendientes",
                     "No hay ningún gap bloqueante abierto. Cerrá los que queden si podés, o seguí: corré /brief y después /specs."),
    "brief": ("Generar el Project Brief", "Corré /brief PROJECT_ID."),
    "brief_missing": ("Regenerar el project brief",
                      "Falta el project brief aunque el proyecto ya pasó por él; regeneralo antes de seguir."),
    "handoff": ("Validar y entregar",
                "El backlog y su chequeo de calidad están hechos. Corré /validate, exportá lo que entregás con /export "
                "y seguí cada historia con /story-status."),
}
SPECS_WITH_OPEN_GAPS_ES = (
    " No hay ningún gap bloqueante abierto: /specs no espera a los demás gaps. Cerralos con /resolve-gaps cuando lleguen "
    "las respuestas, o dejalos marcados como pendientes."
)
ASSUMED_BLOCKING_NOTE_ES = (
    " Hay un supuesto registrado para {ids}: mantiene el trabajo visible pero nunca desbloquea. Para seguir sin el "
    "cliente, confirmá la respuesta a tu nombre con /resolve-gaps (Decision status: confirmed, Owner / source: vos)."
)
CHANGE_CONFIRMATION_STEP_ES = (
    "Confirmar un cambio tardío",
    "Un cambio tardío espera tu decisión: {ids}. Leé cada uno en gaps.md (se citan la nota y el ítem que cambia), "
    "después aceptalo para aplicar el cambio o rechazalo si fue una falsa alarma.",
)
VERSION_TITLE = {"en": "Confirm a new version of a source", "es": "Confirmar una versión nueva de una fuente"}


SPECS_WITH_OPEN_GAPS = (
    " No blocking gap is open: /specs does not wait for the other gaps. Close them with /resolve-gaps whenever the "
    "answers arrive, or leave them marked as pending."
)
ASSUMED_BLOCKING_NOTE = (
    " An assumption is registered for {ids}: it keeps the work visible but never unblocks. To move on without "
    "the client, confirm the answer in your own name with /resolve-gaps (Decision status: confirmed, Owner / "
    "source: you)."
)
CHANGE_CONFIRMATION_STEP = (
    "Confirm a late change",
    "A late change waits for your decision: {ids}. Read each one in gaps.md (the note and the item it "
    "changes are both quoted), then accept it to apply the change or reject it as a false alarm.",
    "/gaps {pid} --id {gap} --disposition accepted|rejected",
)
COVERAGE_TEXT = {
    "en": (NEXT_STEPS["coverage_question"][0], NEXT_STEPS["coverage_question"][1]),
    "es": ("Responder la pregunta de cobertura",
           "Una respuesta nueva revisa reglas ya vigentes. Decí si las reemplaza o las complementa ({ids}): escribí "
           "`Opción: A` (reemplaza lo que cubre) u `Opción: B` (complementa) bajo ese gap en un archivo de respuestas y "
           "corré /resolve-gaps. Hasta entonces nada de lo anterior se marca reemplazado."),
}
OVERLAP_TEXT = {
    "en": (NEXT_STEPS["overlap_question"][0], NEXT_STEPS["overlap_question"][1]),
    "es": ("Responder la pregunta de solapamiento",
           "Una regla respondida como gap y una fila extraída del pedido parecen la misma regla ({ids}). Escribí "
           "`Opción: A` (una sola regla, rige la redacción del gap), `Opción: B` (una sola regla, rige la de la fila "
           "extraída) u `Opción: C` (dos reglas distintas, se conservan las dos) bajo cada pregunta en un archivo de "
           "respuestas y corré /resolve-gaps. Hasta entonces las dos reglas quedan pendientes y no arman historias."),
}
UNSORTED_TEXT = {
    "en": (NEXT_STEPS["unsorted_source"][0], NEXT_STEPS["unsorted_source"][1]),
    "es": ("Darle su kind a una fuente sin clasificar",
           "{id} está en la raíz de 1_sources/ (sin clasificar): se indexa, pero ningún cruce ni regla de precedencia la "
           "lee. Decí qué es con /sources --id {id} --kind KIND; el archivo se mueve a esa carpeta."),
}


HAND_EDIT_TEXT = {
    "en": (NEXT_STEPS["hand_edit"][0], NEXT_STEPS["hand_edit"][1]),
    "es": ("Confirmar o revertir una fuente editada a mano",
           "{id} ({path}) cambió después de registrarse. Confirmá la edición como versión nueva de {id} con "
           "/sync {pid} --source {path}, o restaurá el archivo; hasta entonces nada lee la edición."),
}


LINKED_EDIT_TEXT = {
    "en": (NEXT_STEPS["hand_edit"][0],
           "{id} (linked to {library_id}) stands on the library file {path}, which changed after it was pinned. Nothing "
           "reads the edit; restore the file, or register it in the library as a new version with "
           "/library {client} --version {library_id} {path}."),
    "es": ("Confirmar o revertir una fuente editada a mano",
           "{id} (vinculada a {library_id}) se apoya en el archivo de la biblioteca {path}, que cambió después de fijarse. "
           "Nada lee la edición; restaurá el archivo, o registralo en la biblioteca como versión nueva con "
           "/library {client} --version {library_id} {path}."),
}
LINKED_MISSING_TEXT = {
    "en": ("Restore a missing library file",
           "{id} (linked to {library_id}) stands on the library file {path}, which is missing: its evidence is dropped. "
           "Restore the file in the library."),
    "es": ("Restaurar un archivo de la biblioteca que falta",
           "{id} (vinculada a {library_id}) se apoya en el archivo de la biblioteca {path}, que no está: su evidencia "
           "quedó fuera. Restaurá el archivo en la biblioteca."),
}


def first_hand_edited_source(project_id: str) -> dict[str, Any] | None:
    """The first registered source of `1_sources/` whose bytes no longer match its row (spec §7), or None. A linked row
    carries `linked`, `library_id` and `client`: the library owns its file, so the way out is `/library`, never `/sync`.
    A linked row whose library file is gone follows (`missing`)."""
    from .sources import hand_edited_sources, missing_linked_sources
    from .workspace import workspace_path

    found = (hand_edited_sources(project_id) or missing_linked_sources(project_id))
    if not found:
        return None
    item = found[0]
    result: dict[str, Any] = {"id": str(item["source_id"]), "path": str(item["path"])}
    if item.get("linked"):
        result.update(linked=True, missing=bool(item.get("missing")), library_id=str(item.get("library_id")),
                      client=workspace_path(project_id).parent.parent.name)
    return result


def first_unconfirmed_version(project_id: str) -> dict[str, str] | None:
    """H29a-A7: the first current row of the project that is a candidate new version of another (`pending_version_of`:
    the same path with new content, or a library version), with the command that confirms it. The change's own rows are
    asked by `/next --change` (`change_versions`); both share `registry_summary` and `version_sentence`."""
    from .source_registry import PROJECT_SCOPE, find_row, in_scope, registry_summary
    from .sources import load_source_manifest

    manifest = load_source_manifest(project_id)
    for item in registry_summary(manifest)["unconfirmed_versions"]:
        row = find_row(manifest, str(item["id"]))
        if row is not None and row.get("validity", "current") == "current" and in_scope(row, PROJECT_SCOPE):
            return {"id": str(item["id"]), "version_of": str(item["version_of"]),
                    "command": f"/sources {project_id} --id {item['version_of']} --superseded-by {item['id']}"}
    return None


def first_unsorted_source(project_id: str) -> str | None:
    """The first current F-NN row of kind `unsorted` whose file is still at the root of `1_sources/` (spec §3.2.3)."""
    from .sources import load_source_manifest

    for row in load_source_manifest(project_id).get("registry", []):
        if row.get("kind") == layout.UNSORTED and row.get("validity", "current") == "current":
            for key in row.get("paths") or []:
                path = Path(key) if Path(key).is_absolute() else Path.cwd() / key
                if path.is_file() and layout.kind_for_path(str(key)) == layout.UNSORTED:
                    return str(row["id"])
    return None


POST_BRIEF_STAGES = {"READY_FOR_SPECS", "SPECS_BELOW_THRESHOLD", "READY_FOR_BACKLOG"}


PROJECT_SCOPE_KEYS = ("crosses", "extract_inventory", "extract_proposals", "extract_confirm", "extract_orphans", "extract_verify")


def _project_scope_key(project_id: str, has_brief: bool) -> str | None:
    """IMP-420: the project's cross-reads and extraction, in the order of `_change_step_key`; None when none is offered.

    Offered only with evidence (`project_extraction_offered`): a project whose request has no element with an id, or
    sees none of it (a compiled brief does not close the offer: /resolve-gaps compiles it as soon as blocking gaps close).
    """
    from .changes import project_extraction_offered

    if not project_extraction_offered(project_id):
        return None
    from .crosses.state import cross_status

    if cross_status(project_id, None)["missing"]:
        return "crosses"
    from .extraction.coverage import extraction_coverage

    cover = extraction_coverage(project_id, None)
    if cover["state"] in ("missing", "stale"):
        return "extract_inventory"
    if cover["pending"] > 0:
        return "extract_proposals"
    if cover["proposed"] > 0:
        return "extract_confirm"
    if cover.get("orphans"):
        return "extract_orphans"
    from .extraction.verify import verification_needed

    if verification_needed(project_id, None, cover["total"])["needed"]:
        return "extract_verify"
    if has_brief and _project_brief_stale(workspace_path(project_id)):
        return "brief"
    return None


def _project_brief_stale(base: Path) -> bool:
    """The compiled project brief recorded an extraction that no longer matches (a brief without a report is left alone)."""
    from .core.io import read_json
    from .extraction.coverage import extraction_fingerprint

    report = read_json(layout.artifact_path(base, "brief_compile_report"), None)
    if not isinstance(report, dict):
        return False
    return str(report.get("extraction_fingerprint", "") or "") != extraction_fingerprint(base, None)


def _project_scope_context(project_id: str, key: str) -> dict[str, str]:
    """The values the project's scope steps fill in: `{missing}`, `{kind}`, the orphan to take out, and a command variant."""
    from .extraction.coverage import extraction_coverage

    context = {"missing": "", "kind": "", "first_orphan": "ID", "command": ""}
    if key == "crosses":
        from .crosses.state import cross_status

        missing = cross_status(project_id, None)["missing"]
        context["missing"] = ", ".join(missing)
        context["kind"] = missing[0]
        if missing[0] == "linea_de_base":
            context["command"] = "/harvest {pid} --source PATH"
    elif key == "extract_confirm":
        cover = extraction_coverage(project_id, None)
        if cover["proposed"] == cover["flagged"]:
            first = (cover.get("flagged_ids") or ["ID"])[0]
            context["command"] = ("/extract {pid} --proposals PATH" if cover.get("partial_ids")
                                  else "/extract {pid} --confirm-item " + first)
    elif key == "extract_orphans":
        orphans = extraction_coverage(project_id, None).get("orphans", [])
        context["first_orphan"] = orphans[0]["id"] if orphans else "ID"
    elif key == "extract_verify":
        from .extraction.verify import verification_needed

        if verification_needed(project_id, None, extraction_coverage(project_id, None)["total"])["open"]:
            context["command"] = "/extract {pid} --verify-result PATH"
    return context


def next_step(
    project_id: str,
    state: dict[str, Any],
    verdict: dict[str, Any],
    *,
    has_stories: bool,
    has_brief: bool,
    assumed_blocking: list[str] | None = None,
    health_state: WorkspaceState | None = None,
) -> dict[str, Any]:
    """The one next-step decision, derived from the verdict and the stage; `pending` (the transient lines) only when there are some."""
    ws = health_state or workspace_state(project_id)
    step: dict[str, Any] = _decide_step(project_id, state, verdict, ws, has_stories=has_stories, has_brief=has_brief,
                                        assumed_blocking=assumed_blocking)
    if ws.pending:
        step["pending"] = [line.text for line in ws.pending]
    return step


def _only_coverage_blocks(ws: WorkspaceState) -> bool:
    """0.52.0 release review I-1: every blocker is an open coverage question (`coverage_question_open`): `/next` names the
    question with its own key, as before it blocked health."""
    return bool(ws.blockers) and not ws.refresh_pending and all(line.code == "coverage_question_open" for line in ws.blockers)


def _decide_step(project_id: str, state: dict[str, Any], verdict: dict[str, Any], ws: WorkspaceState, *, has_stories: bool,
                 has_brief: bool, assumed_blocking: list[str] | None) -> dict[str, Any]:
    counts = verdict["counts"]
    stage = str(state.get("readiness_stage", "DISCOVERY_RAW"))
    # IMP-448: `/next` and `/status` read the same result: DIRTY if and only if a line blocks (a transient line never does).
    dirty = ws.health == "DIRTY"
    settings: dict[str, Any] | None = None
    unsorted_id: str | None = None
    hand_edit: dict[str, Any] | None = None
    if nothing_ingested(project_id, state):
        key = "ingest"
    elif (unsorted_id := first_unsorted_source(project_id)):
        key = "unsorted_source"  # H29a (spec §3.2.3): a file waiting at the root of 1_sources/ is given a kind first
    elif (hand_edit := first_hand_edited_source(project_id)) is not None:
        key = "hand_edit"  # H29a (spec §7): after the unsorted files, before the pipeline step
    elif (version := first_unconfirmed_version(project_id)) is not None:
        key = "hand_edit"  # H29a-A7: a candidate new version of a source (`pending_version_of`) waits for its confirmation
        hand_edit = {"version": version}
    elif (settings := unconfirmed_brief_settings(project_id)) is not None:
        key = "brief_settings"
    elif (overlap_ids := open_overlap_question_ids(project_id)):
        key = "overlap_question"  # H29-07: its own door, before the blocking gaps it would otherwise hide behind
    elif verdict["blocking_open"]:
        key = "resolve_blocking"
    elif (scope_key := _project_scope_key(project_id, has_brief)):
        key = scope_key
    elif stage in BRIEF_BLOCK_STAGES:
        key = "fix_brief"
    elif stage in POST_BRIEF_STAGES and not has_brief:
        key = "brief_missing"  # IMP-325: a deleted brief used to be ignored past /brief
    elif (dirty or ws.refresh_pending) and ws.fixes and not _only_coverage_blocks(ws):
        # IMP-369: the same classification as the DIRTY gate of /backlog, so /next names the
        # concrete command ("Run /specs, then /backlog.") instead of "fix what is unhealthy".
        return health_fix_step(project_id, list(ws.fixes), only_backlog=ws.only_backlog)
    elif (coverage_ids := open_coverage_questions(project_id)):
        key = "coverage_question"  # IMP-441 (D-43): named, never blocking
    elif stage == "READY_FOR_SPECS":
        key = "specs"
    elif stage == "SPECS_BELOW_THRESHOLD":
        key = "fix_specs"
    elif stage == "READY_FOR_BACKLOG":
        # IMP-325: /quality never moves the stage, so /next repeated /quality forever, and a
        # DIRTY project was sent to /backlog or /quality, which refuse it.
        if dirty:
            key = "health"
        elif has_stories and state.get("phase") == "quality_completed":
            key = "handoff"
        else:
            key = "quality" if has_stories else "backlog"
    elif has_brief:
        # IMP-435 (A-03): no blocking gap and the brief is compiled: /specs does not wait for the other gaps.
        key = "specs"
    elif counts.get("open") or counts.get("answered") or counts.get("partially_closed"):
        key = "resolve_gaps"
    else:
        key = "brief"
    title, text, command = NEXT_STEPS[key]
    if project_language(project_id) == "es" and key in NEXT_STEPS_ES:
        title, text = NEXT_STEPS_ES[key]
    if key == "coverage_question":
        title, text = COVERAGE_TEXT[project_language(project_id)]
        text = text.format(ids=", ".join(coverage_ids))
    if key == "overlap_question":
        title, text = OVERLAP_TEXT[project_language(project_id)]
        text = text.format(ids=", ".join(overlap_ids))
    if key == "unsorted_source":
        title, text = UNSORTED_TEXT[project_language(project_id)]
        text = text.format(id=unsorted_id)
        command = command.replace("{id}", str(unsorted_id))
    if key == "hand_edit" and hand_edit is not None and hand_edit.get("version"):
        version = hand_edit["version"]
        title = VERSION_TITLE[project_language(project_id)]
        text = version_sentence(project_id, version, project_language(project_id) == "es")
        command = version["command"]
    elif key == "hand_edit" and hand_edit is not None:
        title, text = HAND_EDIT_TEXT[project_language(project_id)]
        if hand_edit.get("linked"):
            title, text = (LINKED_MISSING_TEXT if hand_edit.get("missing") else LINKED_EDIT_TEXT)[project_language(project_id)]
            text = text.format(id=hand_edit["id"], path=hand_edit["path"], library_id=hand_edit["library_id"],
                               client=hand_edit["client"])
            command = (f"/sources {project_id}" if hand_edit.get("missing") else
                       f"/library {hand_edit['client']} --version {hand_edit['library_id']} {hand_edit['path']}")
        else:
            text = text.format(id=hand_edit["id"], path=hand_edit["path"], pid=project_id)
            command = command.replace("{path}", hand_edit["path"])
    if key == "health":  # IMP-441 (D-25): es/en, and true: with no finding to name, /backlog and /quality still refuse
        title, text = HEALTH_TEXT[project_language(project_id)]["plain"]
    if key == "specs" and (counts.get("open") or counts.get("answered") or counts.get("partially_closed")):
        text += SPECS_WITH_OPEN_GAPS_ES if project_language(project_id) == "es" else SPECS_WITH_OPEN_GAPS
    changes = [gap_id for gap_id in verdict.get("blocking_open", []) if str(gap_id).startswith("GAP-CHG-")]
    if key == "resolve_blocking" and changes:
        # IMP-337: a late change waits for the BA, not for the client.
        title, text, command = CHANGE_CONFIRMATION_STEP
        if project_language(project_id) == "es":
            title, text = CHANGE_CONFIRMATION_STEP_ES
        text = text.format(ids=", ".join(changes))
        command = command.replace("{gap}", changes[0])
    if key == "resolve_blocking" and assumed_blocking:
        text += (ASSUMED_BLOCKING_NOTE_ES if project_language(project_id) == "es" else ASSUMED_BLOCKING_NOTE).format(
            ids=", ".join(assumed_blocking))
    proposal = settings or {}
    scope: dict[str, str] = {}
    if key in PROJECT_SCOPE_KEYS:
        scope = _project_scope_context(project_id, key)
        text = text.format(**scope)
        command = scope["command"] or command
    command = command.format(pid=project_id, profiles=",".join(proposal.get("profiles", ["UI"])),
                             genesis=proposal.get("genesis", "greenfield"), kind=scope.get("kind", ""),
                             first_orphan=scope.get("first_orphan", "ID"))
    command = release_scoped_command(command)
    text = text.replace("PROJECT_ID", project_id)  # IMP-435 (A-36): the real id, never the placeholder
    text = release_scoped_text(text, project_id)  # C4: the sentence names the same `--release rN` as the command
    if (notice := (state.get("prose_notice") or {}).get("notice")) and key != "ingest":
        text += " " + str(notice)  # IMP-435 (A-01): what the last note changed nothing of, said again where the BA looks
    language = project_language(project_id)
    text, command = localize_words(text, language), localize_words(command, language)  # H29-10
    return {"key": key, "title": title, "text": text, "command": command, "needs_input": placeholder_flags(command), "skill": skill_for_command(command)}


CHANGE_TEXT = {
    "es": {
        "scope": ("Cerrar el borde del cambio",
                  "Respondé GAP-SCOPE con el borde del cambio (una línea por superficie: zona | tipo | nombre) y corré /resolve-gaps."),
        "baseline": ("Registrar la línea de base",
                     "{cid} no tiene ninguna fuente de lo construido registrada. Cargá el relevamiento, el SAD o el manual con "
                     "/sources {pid} --load ARCHIVO --role linea_de_base --change {cid}. Si el cambio no tiene línea de base, "
                     "decilo con /sources {pid} --change {cid} --no-baseline --reason \"…\""),
        "lenses": ("Cerrar las preguntas bloqueantes del cambio",
                   "{cid} tiene {n} gap(s) bloqueante(s) abierto(s): respondelos en un archivo de respuestas "
                   "(no en gaps.md, que lo genera Sentinel) y corré /resolve-gaps --change {cid}."),
        # IMP-441 (D-47): la respuesta del cambio cubre menos filas que la anterior; no bloquea y nada anterior se reemplaza
        "coverage_question": (COVERAGE_TEXT["es"][0], COVERAGE_TEXT["es"][1].replace("/resolve-gaps", "/resolve-gaps --change {cid}")),
        "brief": ("Compilar el brief del cambio", "Corré /brief --change {cid}: todavía no hay {path}."),
        "brief_stale": ("Recompilar el brief del cambio",
                        "Recompilá el brief del cambio ({cid}): cambió el estado de los gaps. Corré /brief --change {cid}."),
        "crosses": ("Registrar los cruces del pedido",
                    "Faltan {n} cruce(s) de {cid}: {missing}. El agente escribe cada cruce con citas literales y Sentinel las valida y abre las "
                    "preguntas que salgan; si un cruce no aplica, descartalo con /cross {pid} --change {cid} --kind TIPO --skip --reason \"…\"; "
                    "si lo leíste y no hay nada, registralo con una sola afirmación «- [SIN HALLAZGOS] qué leíste». "
                    "La extracción viene después, corregida con lo que salga de los cruces."),
        "cross_new_surfaces": ("Decidir las superficies nuevas",
                               "El harvest de {cid} no encontró en lo construido {n} cosa(s): {items}. Si hay que construirla en este cambio, "
                               "aceptala como superficie nuevo del borde con /cross {pid} --change {cid} --accept-new ID --type TIPO --name NOMBRE; "
                               "si no, descartala con /cross {pid} --change {cid} --decline-new ID --reason \"…\"."),
        "coherence_view": ("Prepará la coherencia entre lentes",
                           "Los cruces de {cid} están completos. Corré /self-review {pid} --crosses --change {cid}: arma la vista por lentes del pedido "
                           "({coherence_view}) y corre los chequeos deterministas de coherencia."),
        "coherence": ("Revisá la coherencia entre lentes",
                      "Leé {coherence_view} y buscá, regla por regla de semantic_crosses.json, conflictos y contrapartes faltantes "
                      "entre alcance, negocio, producto, diseño y técnica (por ejemplo, una pantalla sin endpoint). Registralos con "
                      "/self-review {pid} --crosses --change {cid} --source ARCHIVO, o con {{\"crosses\": []}} si no hay; para no hacerla, "
                      "--skip --reason \"…\". Chequeos deterministas: {checks}."),
        "extract_inventory": ("Inventariar el pedido",
                              "Corré /extract {pid} --change {cid}: Sentinel lista cada regla, criterio, historia, decisión y sección del pedido de {cid}; "
                              "ese inventario es el denominador de la cobertura."),
        "extract_inventory_stale": ("Reinventariar el pedido",
                                    "El pedido de {cid} cambió desde el inventario: corré /extract {pid} --change {cid}. "
                                    "Los elementos que no cambiaron conservan su propuesta; los que cambiaron quedan para volver a proponer."),
        "extract_unreadable": ("Cargar una copia legible del pedido",
                               "Sentinel no pudo leer {unreadable} (pedido de {cid}): sin su texto no hay inventario ni cobertura de esa parte. "
                               "Cargá una copia legible (Markdown o texto) con /sources {pid} --load ARCHIVO --role pedido --change {cid}, "
                               "marcá la ilegible como superada (/sources {pid} --id {first_unreadable} --superseded-by F-NN --reason \"…\") "
                               "y corré /extract {pid} --change {cid}."),
        "extract_proposals": ("Proponer el tratamiento de cada elemento",
                              "{pending} de {total} elementos del pedido de {cid} no tienen propuesta. Copiá "
                              "`{proposals_template}` fuera de {requirements_root}, completá por elemento "
                              "requisito (EARS con Delta y Superficie por enunciado), sección o descarte, con una cita literal, y corré "
                              "/extract {pid} --change {cid} --proposals ARCHIVO."),
        "extract_confirm": ("Confirmar la extracción",
                            "{proposed} propuesta(s) de {cid} esperan la confirmación del BA, {flagged} marcada(s). Revisá "
                            "`{extraction_review}`; confirmá por sección con /extract {pid} --change {cid} "
                            "--confirm SECCION, o todo lo no marcado con --confirm all. Lo marcado se confirma uno por uno con "
                            "--confirm-item ID o se rechaza con --reject-item ID --reason TEXTO."),
        "extract_confirm_flagged": ("Confirmar una por una lo marcado",
                                    "Las {proposed} propuesta(s) que quedan en {cid} están marcadas ({items}) y --confirm no las toma en bloque. "
                                    "Revisá `{extraction_review}` y confirmá cada una con /extract {pid} --change {cid} "
                                    "--confirm-item ID, o rechazala con --reject-item ID --reason TEXTO."),
        "extract_partial": ("Completar las lecturas parciales",
                            "{n} propuesta(s) de {cid} no cubren todo su elemento o declaran lectura parcial ({items}): leé cada uno "
                            "completo y volvé a proponerlo con Líneas que cubran lo que falta (el detalle está en "
                            "`{extraction_review}`); --confirm-item no las toma."),
        "extract_orphans": ("Sacar los elementos huérfanos",
                            "Estos elementos ya no están en el pedido de {cid} pero sus filas EARS siguen en pie: {orphans}. "
                            "Sacá cada uno con /extract {pid} --change {cid} --reject-item ID --reason \"…\": sus filas quedan reemplazadas."),
        "preserved": ("Cubrir lo preservado",
                      "Estas superficies preservadas de {cid} no tienen ninguna fila UNCHANGED: {names}. Cada una necesita al menos un "
                      "requisito UNCHANGED, que pasa a ser un criterio pass-to-pass: proponelo en la extracción o respondelo en una "
                      "pregunta con Delta UNCHANGED y Superficie."),
        "preserved_answer": ("Cubrir lo preservado",
                             "Estas superficies preservadas de {cid} no tienen ninguna fila UNCHANGED: {names}. El pedido no trae elementos "
                             "que citar, así que respondé una pregunta EARS del cambio ({ids}) con un requisito Delta UNCHANGED y su "
                             "Superficie, y corré /resolve-gaps {pid} --source ARCHIVO --change {cid}."),
        "preserved_source": ("Cubrir lo preservado",
                             "Estas superficies preservadas de {cid} no tienen ninguna fila UNCHANGED: {names}. El pedido no trae "
                             "elementos que citar y no queda ninguna pregunta EARS abierta: cargá una nota que diga qué se preserva con "
                             "/sources {pid} --load ARCHIVO --role pedido --change {cid}, corré /extract {pid} --change {cid} y "
                             "proponé un requisito UNCHANGED con su Superficie."),
        "requirements": ("Responder los requisitos del cambio",
                         "{cid} no tiene filas EARS con Delta ADDED, MODIFIED o REMOVED: respondé {ids} en EARS con Delta y Superficie y corré /resolve-gaps "
                         "o proponé los requisitos desde la extracción (/extract {pid} --change {cid} --proposals ARCHIVO)."),
        "requirements_none": ("Proponer los requisitos del cambio",
                              "{cid} no tiene filas EARS con Delta ADDED, MODIFIED o REMOVED. Proponelas desde la extracción "
                              "(Tratamiento: requisito) con /extract {pid} --change {cid} --proposals ARCHIVO."),
        "extract_verify": ("Verificar una muestra de lo confirmado",
                           "{cid} tiene {total} elementos, {confirmed} confirmados, y ninguna verificación cubre las últimas "
                           "confirmaciones. Corré /extract {pid} --change {cid} --verify (muestra de {sample}), releé cada elemento "
                           "contra el pedido y registrá las respuestas con --verify-result. No frena el veredicto; sí avisa."),
        "extract_verify_result": ("Registrar la verificación abierta",
                                  "Hay una muestra de verificación abierta en {cid}: releé cada elemento contra el pedido y "
                                  "registrá las respuestas con /extract {pid} --change {cid} --verify-result ARCHIVO "
                                  "(`- ID: igual` o `- ID: difiere — qué falta`)."),
        "export_not_ready": ("Resolver los pendientes antes de sellar el brief",
                             "El veredicto de {cid} es NOT_READY ({blockers}), y /export --final no sella un brief que lo "
                             "contradice. Cada pendiente abierto que no frena se responde (/resolve-gaps) o se clasifica con "
                             "/gaps {pid} --change {cid} --id GAP --impact operativo --reason \"…\" (construccion "
                             "en lugar de operativo si frena; los operativos no frenan). Sin --final, /export deja un borrador."),
        "consolidate": ("Consolidar el brief",
                        "{n} elemento(s) de {cid} sin consolidar: la planilla está en {consolidation_control}"),
        "consolidate_confirm": ("Confirmar los reemplazos",
                                "{n} reemplazo(s) de {cid} esperan confirmación, uno por uno"),
        "export_final": ("Exportar el brief final",
                         "El brief de {cid} está compilado y cierra Discovery: exportalo como entregable con "
                         "/export {pid} --artifact brief --change {cid} --final. Sale en formato project brief v2 con su sello "
                         "(veredicto {verdict}, cobertura {coverage}, {deferred} pendiente(s) diferido(s)). Después siguen las specs."),
        "specs": ("Preparar las specs del cambio", "Corré /specs --change {cid}: faltan o no están al día con sus filas EARS."),
        "backlog": ("Preparar el backlog del cambio", "Corré /backlog --change {cid}: falta o está atrasado respecto de las specs."),
        "series_closed_units": ("Mover lo que llegó a una release cerrada",
                                "Estas unidades de {cid} llegaron a una release ya cerrada y nadie las construye: {units}. "
                                "Movelas a la release abierta {rid_to} con el comando de abajo (una por vez)."),
        "series_closed_units_none": ("Proponer una release nueva para lo que llegó tarde",
                                     "Estas unidades de {cid} llegaron a una release ya cerrada y no queda ninguna abierta: {units}. "
                                     "Proponé una release nueva con el comando de abajo (/split --propose con la propuesta nueva) y "
                                     "confirmala con --confirm."),
        "quality": ("Auditar la calidad de las historias del cambio",
                    "Corré /quality --change {cid}: las historias del cambio no tienen una auditoría vigente."),
        "validate": ("Validar el cambio", "Corré /validate --change {cid}: hay hallazgos por corregir."),
        "done": ("Cambio al día: pedido cubierto",
                 "Las piezas de {cid} están al día. La extracción cubre {coverage} y cada superficie preservada tiene su fila UNCHANGED."),
        "close": ("Cerrar el cambio",
                  "Las piezas de {cid} están al día. La extracción cubre {coverage} y cada superficie preservada tiene su fila UNCHANGED. Cerralo con /change --close {cid} --by NOMBRE: sella el brief, escribe el registro de "
                  "cierre en CHANGE.md y pasa las historias al backlog del proyecto; después {cid} queda de solo lectura."),
        "closed": ("Cambio cerrado el {date}", "{cid} se cerró el {date} y es de solo lectura: no hay un paso siguiente."),
    },
    "en": {
        "scope": ("Close the change border",
                  "Answer GAP-SCOPE with the change border (one line per surface: zone | type | name) and run /resolve-gaps."),
        "baseline": ("Register the baseline",
                     "{cid} has no source of what is built registered. Load the survey, the SAD or the manual with "
                     "/sources {pid} --load FILE --role linea_de_base --change {cid}. If the change has no baseline, "
                     "say so with /sources {pid} --change {cid} --no-baseline --reason \"…\""),
        "coverage_question": (COVERAGE_TEXT["en"][0], COVERAGE_TEXT["en"][1].replace("/resolve-gaps", "/resolve-gaps --change {cid}")),
        "lenses": ("Close the change's blocking questions",
                   "{cid} has {n} blocking gap(s) open: answer them in a responses file "
                   "(not in gaps.md, which Sentinel generates) and run /resolve-gaps --change {cid}."),
        "brief": ("Compile the change brief", "Run /brief --change {cid}: there is no {path} yet."),
        "brief_stale": ("Recompile the change brief",
                        "Recompile the change brief ({cid}): the state of the gaps changed. Run /brief --change {cid}."),
        "crosses": ("Record the cross-reads of the request",
                    "{n} cross-read(s) of {cid} are missing: {missing}. The agent writes each cross-read with verbatim quotes and Sentinel "
                    "validates them and opens the questions that come out; if a cross-read does not apply, waive it with "
                    "/cross {pid} --change {cid} --kind KIND --skip --reason \"…\"; if you read it and found nothing, record it with a single "
                    "claim «- [NOTHING FOUND] what you read». The extraction comes after, corrected with what the "
                    "cross-reads bring."),
        "cross_new_surfaces": ("Decide the new surfaces",
                               "The harvest of {cid} found {n} thing(s) not in what is built: {items}. If it has to be built in this change, "
                               "accept it as a new surface of the border with /cross {pid} --change {cid} --accept-new ID --type TYPE --name NAME; "
                               "otherwise decline it with /cross {pid} --change {cid} --decline-new ID --reason \"…\"."),
        "coherence_view": ("Prepare the lens coherence",
                           "The cross-reads of {cid} are complete. Run /self-review {pid} --crosses --change {cid}: it builds the lens view of the request "
                           "({coherence_view}) and runs the deterministic coherence checks."),
        "coherence": ("Review the coherence between lenses",
                      "Read {coherence_view} and look, rule by rule of semantic_crosses.json, for conflicts and missing counterparts "
                      "between scope, business, product, design and technical (for example, a screen without an endpoint). Record them with "
                      "/self-review {pid} --crosses --change {cid} --source FILE, or with {{\"crosses\": []}} if there are none; to skip it, "
                      "--skip --reason \"…\". Deterministic checks: {checks}."),
        "extract_inventory": ("Inventory the request",
                              "Run /extract {pid} --change {cid}: Sentinel lists each rule, criterion, story, decision and section of the request of {cid}; "
                              "that inventory is the denominator of the coverage."),
        "extract_inventory_stale": ("Re-inventory the request",
                                    "The request of {cid} changed since the inventory: run /extract {pid} --change {cid}. "
                                    "Elements that did not change keep their proposal; the ones that changed are left to propose again."),
        "extract_unreadable": ("Load a readable copy of the request",
                               "Sentinel could not read {unreadable} (request of {cid}): without its text that part has no inventory and no coverage. "
                               "Load a readable copy (Markdown or text) with /sources {pid} --load FILE --role pedido --change {cid}, "
                               "mark the unreadable one as superseded (/sources {pid} --id {first_unreadable} --superseded-by F-NN --reason \"…\") "
                               "and run /extract {pid} --change {cid}."),
        "extract_proposals": ("Propose the treatment of each element",
                              "{pending} of {total} request elements of {cid} have no proposal. Copy "
                              "`{proposals_template}` outside {requirements_root}, fill in per element "
                              "requirement (EARS with Delta and Surface per statement), section or discard, with a verbatim quote, and run "
                              "/extract {pid} --change {cid} --proposals FILE."),
        "extract_confirm": ("Confirm the extraction",
                            "{proposed} proposal(s) of {cid} await the BA's confirmation, {flagged} flagged. Review "
                            "`{extraction_review}`; confirm by section with /extract {pid} --change {cid} "
                            "--confirm SECTION, or everything not flagged with --confirm all. Flagged ones are confirmed one by one with "
                            "--confirm-item ID or rejected with --reject-item ID --reason TEXT."),
        "extract_confirm_flagged": ("Confirm the flagged ones one by one",
                                    "The {proposed} proposal(s) left in {cid} are flagged ({items}) and --confirm does not take them in bulk. "
                                    "Review `{extraction_review}` and confirm each one with /extract {pid} --change {cid} "
                                    "--confirm-item ID, or reject it with --reject-item ID --reason TEXT."),
        "extract_partial": ("Complete the partial readings",
                            "{n} proposal(s) of {cid} do not cover their whole element or declare a partial reading ({items}): read "
                            "each one in full and propose it again with Lines covering what is missing (the detail is in "
                            "`{extraction_review}`); --confirm-item does not take them."),
        "extract_orphans": ("Take out the orphan elements",
                            "These elements are no longer in the request of {cid} but their EARS rows still stand: {orphans}. "
                            "Take each one out with /extract {pid} --change {cid} --reject-item ID --reason \"…\": its rows are superseded."),
        "preserved": ("Cover what is preserved",
                      "These preserved surfaces of {cid} have no UNCHANGED row: {names}. Each needs at least one UNCHANGED "
                      "requirement, which becomes a pass-to-pass criterion: propose it in the extraction or answer it in a "
                      "question with Delta UNCHANGED and Surface."),
        "preserved_answer": ("Cover what is preserved",
                             "These preserved surfaces of {cid} have no UNCHANGED row: {names}. The request brings no elements to "
                             "quote, so answer an EARS question of the change ({ids}) with a Delta UNCHANGED requirement and its "
                             "Surface, and run /resolve-gaps {pid} --source FILE --change {cid}."),
        "preserved_source": ("Cover what is preserved",
                             "These preserved surfaces of {cid} have no UNCHANGED row: {names}. The request brings no elements to "
                             "quote and no EARS question is left open: load a note saying what is preserved with "
                             "/sources {pid} --load FILE --role pedido --change {cid}, run /extract {pid} --change {cid} and "
                             "propose an UNCHANGED requirement with its Surface."),
        "requirements": ("Answer the change requirements",
                         "{cid} has no EARS rows with Delta ADDED, MODIFIED or REMOVED: answer {ids} in EARS with Delta and Superficie and run /resolve-gaps "
                         "or propose the requirements from the extraction (/extract {pid} --change {cid} --proposals FILE)."),
        "requirements_none": ("Propose the change requirements",
                              "{cid} has no EARS rows with Delta ADDED, MODIFIED or REMOVED. Propose them from the extraction "
                              "(Treatment: requirement) with /extract {pid} --change {cid} --proposals FILE."),
        "extract_verify": ("Verify a sample of what is confirmed",
                           "{cid} has {total} elements, {confirmed} confirmed, and no verification covers the latest "
                           "confirmations. Run /extract {pid} --change {cid} --verify (a sample of {sample}), read each element "
                           "against the request and record the answers with --verify-result. It does not block the verdict; it warns."),
        "extract_verify_result": ("Record the open verification",
                                  "There is an open verification sample in {cid}: read each element against the request and "
                                  "record the answers with /extract {pid} --change {cid} --verify-result FILE "
                                  "(`- ID: same` or `- ID: differs — what is missing`)."),
        "export_not_ready": ("Resolve the open items before sealing the brief",
                             "The verdict of {cid} is NOT_READY ({blockers}), and /export --final does not seal a brief that "
                             "contradicts it. Answer each open non-blocking item (/resolve-gaps) or class it with "
                             "/gaps {pid} --change {cid} --id GAP --impact operativo --reason \"…\" (construction "
                             "instead of operational if it blocks; operational ones do not block). Without --final, /export leaves a draft."),
        "consolidate": ("Consolidate the brief",
                        "{n} element(s) of {cid} not consolidated: the worksheet is {consolidation_control}"),
        "consolidate_confirm": ("Confirm the replacements",
                                "{n} replacement(s) of {cid} wait for confirmation, one by one"),
        "export_final": ("Export the final brief",
                         "The brief of {cid} is compiled and closes Discovery: export it as a deliverable with "
                         "/export {pid} --artifact brief --change {cid} --final. It comes out in project brief v2 format with its seal "
                         "(verdict {verdict}, coverage {coverage}, {deferred} deferred item(s)). The specs follow."),
        "specs": ("Prepare the change specs", "Run /specs --change {cid}: they are missing or not current with its EARS rows."),
        "backlog": ("Prepare the change backlog", "Run /backlog --change {cid}: it is missing or behind the specs."),
        "series_closed_units": ("Move what landed on a closed release",
                                "These units of {cid} landed on a release that is already closed and nobody builds them: {units}. "
                                "Move them to the open release {rid_to} with the command below (one at a time)."),
        "series_closed_units_none": ("Propose a new release for what landed late",
                                     "These units of {cid} landed on a release that is already closed and none is left open: {units}. "
                                     "Propose a new release with the command below (/split --propose with the new proposal) and "
                                     "confirm it with --confirm."),
        "quality": ("Check the change stories",
                    "Run /quality --change {cid}: the change stories have no current audit."),
        "validate": ("Validate the change", "Run /validate --change {cid}: there are findings to fix."),
        "done": ("Change up to date: request covered",
                 "The pieces of {cid} are up to date. The extraction covers {coverage} and each preserved surface has its UNCHANGED row."),
        "close": ("Close the change",
                  "The pieces of {cid} are up to date. The extraction covers {coverage} and each preserved surface has its UNCHANGED row. Close it with /change --close {cid} --by NAME: it seals the brief, writes the "
                  "close record into CHANGE.md and moves the stories into the project backlog; after that {cid} is read-only."),
        "closed": ("Change closed on {date}", "{cid} was closed on {date} and is read-only: there is no next step."),
    },
}
CHANGE_COMMANDS = {
    "scope": "/resolve-gaps {pid} --source PATH --change {cid}",
    "baseline": "/sources {pid} --load PATH --role linea_de_base --change {cid}",
    "lenses": "/resolve-gaps {pid} --source PATH --change {cid}",
    "crosses": "{cross_command}",
    "cross_new_surfaces": "/cross {pid} --change {cid} --accept-new {first_candidate} --type {type_word} --name {name_word}",
    "coherence_view": "/self-review {pid} --crosses --change {cid}",
    "coherence": "/self-review {pid} --crosses --change {cid} --source PATH",
    "extract_inventory": "/extract {pid} --change {cid}",
    "extract_unreadable": "/sources {pid} --load PATH --role pedido --change {cid}",
    "extract_proposals": "/extract {pid} --change {cid} --proposals PATH",
    "extract_confirm": "/extract {pid} --change {cid} --confirm all",
    "extract_confirm_flagged": "/extract {pid} --change {cid} --confirm-item {first_flagged}",
    "extract_partial": "/extract {pid} --change {cid} --proposals PATH",
    "extract_orphans": "/extract {pid} --change {cid} --reject-item {first_orphan} --reason \"...\"",
    "preserved": "/extract {pid} --change {cid} --proposals PATH",
    "preserved_answer": "/resolve-gaps {pid} --source PATH --change {cid}",
    "preserved_source": "/sources {pid} --load PATH --role pedido --change {cid}",
    "brief": "/brief {pid} --change {cid}",
    "requirements": "/resolve-gaps {pid} --source PATH --change {cid}",
    "coverage_question": "/resolve-gaps {pid} --source PATH --change {cid}",
    "consolidate": "/extract {pid} --change {cid} --consolidate PATH",
    "consolidate_confirm": "/extract {pid} --change {cid} --confirm-replacement {first_replacement}",
    "export_final": "/export {pid} --artifact brief --change {cid} --final",
    "export_not_ready": "/gaps {pid} --change {cid} --id {first_deferred} --impact operativo --reason \"...\"",
    "extract_verify": "/extract {pid} --change {cid} --verify",
    "extract_verify_result": "/extract {pid} --change {cid} --verify-result PATH",
    "specs": "/specs {pid} --change {cid}",
    "backlog": "/backlog {pid} --change {cid}",
    "series_closed_units": "/split {pid} --change {cid} --move --unit {unit} --from {rid_from} --to {rid_to} "
                           "--reason TEXT --ba NAME --tech NAME",
    "series_closed_units_none": "/split {pid} --change {cid} --propose --source PROPOSAL.json",
    "quality": "/quality {pid} --change {cid}",
    "validate": "/validate {pid} --change {cid}",
    "done": "",
    "close": "/change {pid} --close {cid} --by \"...\"",
    "closed": "",
}


def _change_step_key(project_id: str, change_id: str, change: dict[str, Any]) -> str:
    """IMP-396: the first step of the change's sequence that is still pending (`specs` also covers the PRD of the change, written by `/specs --change`)."""
    prep = _change_prep_key(project_id, change_id, change)
    if prep not in ("scope", "baseline", "lenses") and open_change_coverage_questions(project_id, change_id):
        return "coverage_question"  # IMP-441 (D-47): named, never blocking; before the steps it would otherwise hide behind
    return prep or _change_build_key(project_id, change_id, change)


def _change_prep_key(project_id: str, change_id: str, change: dict[str, Any]) -> str:
    """The steps before the specs (scope to the final export): the key of the first pending one, "" when none is."""
    base = workspace_path(project_id)
    if change.get("round") == "scope":
        return "scope"
    if not change.get("baseline_waived") and not _has_baseline(project_id):
        return "baseline"
    if int((change.get("gap_counts") or {}).get("blocking_open", 0) or 0) > 0:
        return "lenses"
    from .crosses.state import cross_status
    from .crosses.surfaces import new_surface_candidates

    if cross_status(project_id, change_id)["missing"]:
        return "crosses"
    if any(c["decision"] is None for c in new_surface_candidates(project_id, change_id)):
        return "cross_new_surfaces"
    from .change_coherence import coherence_state

    if coherence_state(project_id, change_id)["state"] in ("missing", "stale"):
        return "coherence"
    from .extraction.coverage import extraction_coverage, preserved_coverage

    cover = extraction_coverage(project_id, change_id)
    if cover["state"] in ("missing", "stale"):
        return "extract_inventory"
    if cover.get("unreadable"):
        return "extract_unreadable"
    if cover["pending"] > 0:
        return "extract_proposals"
    if cover["proposed"] > 0:
        return "extract_confirm"
    if cover.get("orphans"):
        return "extract_orphans"
    if preserved_coverage(project_id, change_id)["missing"]:
        return "preserved"
    from .extraction.verify import verification_needed

    if verification_needed(project_id, change_id, cover["total"])["needed"]:
        return "extract_verify"
    if _brief_state(base, change_id, change):
        return "brief"
    if not _has_unit_rows(project_id, change_id):
        return "requirements"
    from .consolidation_control import consolidation_control

    control = consolidation_control(project_id, change_id)  # IMP-414: every element resolved before the final export
    if control["unconfirmed"]:
        return "consolidate_confirm"
    if control["pending"]:
        return "consolidate"
    if not _final_export_current(base, change_id, change):
        return "export_final"
    return ""


def _change_build_key(project_id: str, change_id: str, change: dict[str, Any]) -> str:
    """The steps from the specs on. A change with a confirmed series (7d) walks it release by release: `series_step`."""
    from .change_validation import validate_change
    from .compilers.change_backlog import read_change_units, specs_currency
    from .change_release import series_step

    base = workspace_path(project_id)
    walking = series_step(project_id, change_id, change)
    if walking is not None:
        if walking["key"]:
            return walking["key"]
        if _change_quality_old(project_id, change_id, change):  # IMP-431: once every release closed, before the validation
            return "quality"
        return "validate" if validate_change(project_id, change_id)["verdict"] != "VALID" else "done"
    if (not change.get("specs") or not layout.artifact_path(base, "specs", change=change_id).is_file()
            or specs_currency(project_id, change_id) != "current"):
        return "specs"
    if not change.get("backlog") or _backlog_behind(
            base, change_id, read_change_units(project_id, change_id), list(change["backlog"].get("dropped_units") or [])):
        return "backlog"
    if _change_quality_old(project_id, change_id, change):
        return "quality"
    if validate_change(project_id, change_id)["verdict"] != "VALID":
        return "validate"
    return "done"


def _change_quality_old(project_id: str, change_id: str, change: dict[str, Any]) -> bool:
    """IMP-431: the change has stories and its audit is missing or was made on other story files (any verdict is current)."""
    from .compilers.change_backlog import _change_story_ids, change_backlog_digest

    if not _change_story_ids(workspace_path(project_id), change_id):
        return False
    audit = change.get("quality")
    return not audit or audit.get("backlog_digest") != change_backlog_digest(project_id, change_id)


def _brief_state(base: Path, change_id: str, change: dict[str, Any]) -> str:
    """"missing" (not compiled), "stale" (compiled, and something moved since) or "" (current): the step and the verdict read it."""
    if not layout.artifact_path(base, "brief", change=change_id).is_file():
        return "missing"
    return "stale" if _brief_stale(base, change_id, change) else ""


def _has_unit_rows(project_id: str, change_id: str) -> bool:
    """The change has EARS rows with a Delta that makes units (ADDED, MODIFIED or REMOVED)."""
    from .change_requirements import load_change_ears, parse_delta
    from .compilers.change_specs import UNIT_DELTAS

    return any(parse_delta(row["delta"]) in UNIT_DELTAS for row in load_change_ears(project_id, change_id))


def _final_export_current(base: Path, change_id: str, change: dict[str, Any]) -> bool:
    """IMP-406: the change's final export exists and was made from the brief and the seal as they stand (hashes, no dates)."""
    from .compilers.change_deliverable import brief_sha, seal_sha

    recorded = change.get("final_export")
    if not isinstance(recorded, dict) or not recorded.get("brief_sha"):
        return False
    if str(recorded["brief_sha"]) != brief_sha(base, change_id):
        return False
    if recorded.get("consolidation_sha"):  # IMP-414: a final export of 0.30 has none and stays as it was
        from .consolidation_control import consolidation_sha

        if str(recorded["consolidation_sha"]) != consolidation_sha(base.name, change_id):
            return False
    # the seal says more than the brief: its verdict, coverage and deferred classes (the project id is the folder name)
    return str(recorded.get("seal_sha", "")) == seal_sha(base.name, change_id)


def _has_baseline(project_id: str) -> bool:
    """IMP-400: some current registered row of the workspace plays the baseline role (the baseline belongs to the system)."""
    from .source_registry import row_role
    from .sources import load_source_manifest

    return any(r.get("validity", "current") == "current" and row_role(r) == "linea_de_base"
               for r in load_source_manifest(project_id).get("registry", []))


def _open_ears_gaps(base: Path, change_id: str) -> list[str]:
    """IMP-398: the open gaps of the change where EARS requirements can be answered (only ones that exist)."""
    from .changes import change_gaps_path
    from .gap_resolution import EARS_ELIGIBLE_GAP_IDS
    from .gaps import parse_gap_rows

    path = change_gaps_path(base, change_id)
    if not path.exists():
        return []
    rows = parse_gap_rows(path.read_text(encoding="utf-8"))
    return [row["id"] for row in rows
            if row["id"] in EARS_ELIGIBLE_GAP_IDS and str(row.get("status", "OPEN")).strip("`").upper() != "CLOSED"]


def _brief_stale(base: Path, change_id: str, change: dict[str, Any]) -> bool:
    """IMP-396: the compiled brief's report no longer matches the change's blocking gaps (or has no report)."""
    from .core.io import read_json

    report = read_json(layout.artifact_path(base, "change_brief_report", change=change_id), None)
    if not isinstance(report, dict):
        return True
    try:
        recorded = int(report.get("blocking_open", 0) or 0)
    except (TypeError, ValueError):
        return True
    if recorded != int((change.get("gap_counts") or {}).get("blocking_open", 0) or 0):
        return True
    # IMP-402: something was confirmed, corrected or taken out of the extraction since the brief was compiled.
    from .extraction.coverage import extraction_fingerprint

    if str(report.get("extraction_fingerprint", "") or "") != extraction_fingerprint(base, change_id):
        return True
    # IMP-404: a cross-read was done, waived or decided (a new surface) since the brief was compiled.
    from .crosses.state import crosses_fingerprint

    if str(report.get("crosses_fingerprint", "") or "") != crosses_fingerprint(base.name, change_id):
        return True
    # IMP-412: an assumption was registered, validated or invalidated since (a report without the key had none)
    from .change_assumptions import open_change_assumptions

    return list(report.get("assumptions_open") or []) != [row["id"] for row in open_change_assumptions(base.name, change_id)]


def _backlog_behind(base: Path, change_id: str, units: list[dict[str, Any]], dropped_units: list[str]) -> bool:
    """The units the change's stories came from differ from the current units of its specs.

    Units `/backlog --change` deliberately dropped (a REMOVED row over only not-implemented stories) have no story and are not counted;
    a dropped unit no longer in the specs is ignored."""
    from .core.markdown import parse_frontmatter

    sources: set[str] = set()
    for path in change_story_paths(base, change_id):
        try:
            front = parse_frontmatter(path.read_text(encoding="utf-8"))
        except OSError:
            continue
        grouped = front.get("source_units")  # IMP-416; a story of 0.31 has only the scalar `source_unit`
        if isinstance(grouped, list) and grouped:
            sources.update(str(unit).strip() for unit in grouped)
        else:
            single = front.get("source_unit", "")
            if isinstance(single, str):  # an enabler's empty `source_unit:` parses as []
                sources.add(single.strip())
    sources.discard("")  # IMP-416: an enabler has no unit
    if not layout.artifact_path(base, "slice_plan_md", change=change_id).is_file():
        return True  # IMP-416: the change's own slice plan is part of its backlog
    return sources != {unit["id"] for unit in units} - set(dropped_units)


CROSS_MISSING = {
    "es": {"linea_de_base": "línea de base", "diseno": "diseño nuevo", "contradicciones": "contradicciones internas del pedido",
           "no_design": " — ya no hay un prototipo vigente: si no aplica, descartalo con /cross {pid} --change {cid} --kind diseno --skip --reason \"…\"",
           "stale": " — las fuentes citadas cambiaron: {sources}",
           "new": " — fuentes vigentes que el cruce no leyó: {sources}",
           "delta": " — releer sólo: {what}", "claims": "afirmaciones {items}", "elements": "elementos {items}",
           "source": "la fuente nueva {items}"},
    "en": {"linea_de_base": "baseline", "diseno": "new design", "contradicciones": "internal contradictions of the request",
           "no_design": " — there is no current prototype any more: if it does not apply, waive it with /cross {pid} --change {cid} --kind design --skip --reason \"…\"",
           "stale": " — the cited sources changed: {sources}",
           "new": " — current sources the cross-read did not read: {sources}",
           "delta": " — re-read only: {what}", "claims": "claims {items}", "elements": "elements {items}",
           "source": "the new source {items}"},
}


def _cross_step_context(project_id: str, change_id: str, language: str) -> dict[str, str]:
    """The `{missing}` list and the first command of the `crosses` step."""
    from .crosses.state import cross_status

    labels = CROSS_MISSING["es" if language == "es" else "en"]
    status = cross_status(project_id, change_id)
    pid, cid = project_id, change_id
    file_word = "ARCHIVO" if language == "es" else "FILE"  # IMP-439 (D-11)
    word = {kind: display_kind(kind, language) for kind in ("diseno", "contradicciones")}  # H29-10: the workspace's own word
    commands = {
        "linea_de_base": f"/harvest {pid} --source {file_word} --change {cid}",
        "diseno": f"/cross {pid} --change {cid} --kind {word['diseno']} --claims {file_word}",
        "contradicciones": f"/cross {pid} --change {cid} --kind {word['contradicciones']} --claims {file_word}",
    }
    parts: list[str] = []
    first = ""
    for kind in status["missing"]:
        info = status["kinds"][kind]
        delta = info.get("delta") if kind != "linea_de_base" else None
        command = commands[kind] + (" --delta" if delta else "")
        part = f"{labels[kind]} ({command})"
        no_design = kind == "diseno" and not status["design_sources"]
        if no_design:
            part += labels["no_design"].format(pid=pid, cid=cid)
        if info["state"] == "stale":
            if info["stale_sources"]:
                part += labels["stale"].format(sources=", ".join(info["stale_sources"]))
            if info.get("new_sources"):
                part += labels["new"].format(sources=", ".join(info["new_sources"]))
        if delta:
            what = []
            if delta.get("touched"):
                what.append(labels["claims"].format(items=", ".join(str(n) for n in delta["touched"])))
            if delta.get("elements"):
                what.append(labels["elements"].format(items=", ".join(delta["elements"])))
            if delta.get("design"):
                what.append(labels["source"].format(items=delta["design"]))
            if what:
                part += labels["delta"].format(what="; ".join(what))
        parts.append(part)
        if not first:
            first = (f"/cross {pid} --change {cid} --kind {word['diseno']} --skip --reason \"…\"" if no_design
                     else command.replace(file_word, "PATH"))
    return {"missing": "; ".join(parts), "n_missing": str(len(parts)), "cross_command": first}


def change_next_step(project_id: str, change_id: str) -> dict[str, Any]:
    """IMP-396: the next step of one change, in the change's language."""
    from .changes import change_language, get_change
    from .extraction.coverage import extraction_coverage, preserved_coverage

    change = get_change(project_id, change_id)
    texts = CHANGE_TEXT.get(change_language(project_id, change), CHANGE_TEXT["es"])
    if str(change.get("status", "")).lower() == "closed":  # R-b: a closed change has no step; never the empty `done`
        title, text = texts["closed"]
        date = str(change.get("closed_at", ""))[:10]
        return {"change_id": change_id, "key": "closed", "title": title.format(date=date),
                "text": text.format(cid=change_id, date=date), "command": "", "needs_input": [], "skill": skill_for_command("")}
    key = _change_step_key(project_id, change_id, change)
    base = workspace_path(project_id)
    stale = key == "brief" and layout.artifact_path(base, "brief", change=change_id).is_file()
    ears_gaps = _open_ears_gaps(base, change_id) if key in ("requirements", "preserved") else []
    text_key = "brief_stale" if stale else key
    coherence = None
    if key == "coherence":
        from .change_coherence import coherence_state

        coherence = coherence_state(project_id, change_id)
        if not coherence["view_current"]:
            text_key = "coherence_view"
    if key == "requirements" and not ears_gaps:
        text_key = "requirements_none"
    cover = extraction_coverage(project_id, change_id)
    if key == "extract_inventory" and cover["state"] == "stale":
        text_key = "extract_inventory_stale"
    partial = cover.get("partial_ids", [])
    if key == "extract_confirm" and cover["proposed"] == cover["flagged"]:
        text_key = "extract_confirm_flagged"  # `--confirm all` would hold every one of them again
        if partial:
            text_key = "extract_partial"
    if key == "preserved" and cover["total"] == 0:
        # nothing in the request to quote: the UNCHANGED row comes from an answer, or from a note loaded as a source
        text_key = "preserved_answer" if ears_gaps else "preserved_source"
    if key == "done":  # R-b: the change is complete: the step is its close (a series release to close keeps `done`)
        from .change_release import series_step

        walking = series_step(project_id, change_id, change)
        if walking is None or walking["key"] != "done":
            key = text_key = "close"
    title, text = texts[text_key]
    orphans = cover.get("orphans", []) if key == "extract_orphans" else []
    ctx = {
        "cid": change_id, "pid": project_id,
        "ids": ", ".join(ears_gaps),
        "n": int((change.get("gap_counts") or {}).get("blocking_open", 0) or 0),
        "path": layout.rel("brief", change=change_id),
        "coherence_view": layout.rel("coherence_view", change=change_id),
        "consolidation_control": layout.rel("consolidation_control_md", change=change_id),
        "proposals_template": layout.rel("extraction_proposals_template", change=change_id),
        "extraction_review": layout.rel("extraction_review", change=change_id),
        "requirements_root": layout.rel("requirements_dir"),
        "total": cover["total"], "pending": cover["pending"], "proposed": cover["proposed"],
        "flagged": cover["flagged"], "coverage": cover["text"],
        "names": ", ".join(preserved_coverage(project_id, change_id)["missing"]) if key == "preserved" else "",
        "unreadable": ", ".join(cover.get("unreadable", [])), "first_unreadable": (cover.get("unreadable") or ["F-NN"])[0],
        "items": ", ".join(cover.get("flagged_ids", [])), "first_flagged": (cover.get("flagged_ids") or ["ID"])[0],
        "orphans": "; ".join(f"{o['id']} ({', '.join(o['rows'])})" for o in orphans),
        "first_orphan": orphans[0]["id"] if orphans else "ID",
    }
    ctx["first_replacement"] = "ID"
    ctx.update(units="", unit="SPEC-U-NNN", rid_from="rA", rid_to="rB")
    if key == "series_closed_units":
        from .change_release import series_step

        walking = series_step(project_id, change_id, change) or {}
        late = walking.get("units") or {}
        if not walking.get("release"):  # Q4: every release is closed, nowhere to move it to: a new release is proposed
            text_key = "series_closed_units_none"
            title, text = texts[text_key]
        rid_from = next(iter(late), "rA")
        ctx.update(units="; ".join(f"{unit} ({rid})" for rid, found in late.items() for unit in found),
                   unit=(late.get(rid_from) or ["SPEC-U-NNN"])[0], rid_from=rid_from, rid_to=walking.get("release", "rB"))
    if key in ("consolidate", "consolidate_confirm"):
        from .consolidation_control import consolidation_control

        control = consolidation_control(project_id, change_id)
        ctx["n"] = len(control["unconfirmed" if key == "consolidate_confirm" else "pending"])
        ctx["first_replacement"] = (control["unconfirmed"] or ["ID"])[0]
    ctx["verdict"] = ctx["deferred"] = ctx["blockers"] = ctx["confirmed"] = ctx["sample"] = ""
    ctx["first_deferred"] = "GAP-ID"
    if key == "export_final":
        found = build_change_verdict(project_id, change_id)
        ctx["verdict"] = found["verdict"]
        ctx["deferred"] = str(sum(found["deferred"].values()))
        if found["verdict"] == "NOT_READY":
            # a seal that says NOT_READY contradicts "final": the open items are answered or classed first
            from .changes import deferred_gaps

            text_key = "export_not_ready"
            title, text = texts[text_key]
            held = deferred_gaps(project_id, change_id)
            first = next((d for d in held if not d["classed"]), None) or next(
                (d for d in held if d["impact"] == "construccion"), None)
            ctx["first_deferred"] = first["id"] if first else "GAP-ID"
            ctx["blockers"] = "; ".join(found["blockers"])
    if key == "extract_verify":
        from .extraction.verify import verification_needed

        need = verification_needed(project_id, change_id, cover["total"])
        ctx["confirmed"], ctx["sample"] = str(need["confirmed"]), str(need["sample"])
        if need["open"]:
            text_key = "extract_verify_result"
            title, text = texts[text_key]
    if text_key == "extract_partial":
        ctx["n"] = len(partial)
        ctx["items"] = ", ".join(p["id"] for p in partial)
    if text_key == "preserved_answer":
        ctx["ids"] = ", ".join(ears_gaps)
    if key == "coverage_question":
        ctx["ids"] = ", ".join(open_change_coverage_questions(project_id, change_id))
    ctx["missing"] = ctx["cross_command"] = ""
    ctx["first_candidate"] = "ID"
    ctx["checks"] = ""
    if coherence is not None:
        warn, passed = coherence["checks"]["warn"], coherence["checks"]["pass"]
        ctx["checks"] = (f"{warn} advertencia(s), {passed} sin observaciones" if change_language(project_id, change) == "es"
                         else f"{warn} warning(s), {passed} clean")
    language = change_language(project_id, change)
    # IMP-439 (D-11): the placeholders of a command speak the change language
    ctx["type_word"], ctx["name_word"] = ("TIPO", "NOMBRE") if language == "es" else ("TYPE", "NAME")
    if key == "crosses":
        found = _cross_step_context(project_id, change_id, language)
        ctx.update(missing=found["missing"], cross_command=found["cross_command"], n=int(found["n_missing"]))
    partial_asked = False
    if key == "cross_new_surfaces":
        from .crosses.surfaces import new_surface_candidates

        pending = [c for c in new_surface_candidates(project_id, change_id) if c["decision"] is None]
        shown = "; ".join(f"{c['id']} «{c['text']}»" for c in pending[:5])
        if len(pending) > 5:
            shown += f"; {'y' if language == 'es' else 'and'} {len(pending) - 5} {'más' if language == 'es' else 'more'}"
        ctx.update(n=len(pending), items=shown, first_candidate=pending[0]["id"])
        partial_asked = any(c["partial"] for c in pending)  # H27 inc 7a: a partial baseline asks, it does not assert
    command_key = text_key if text_key in (
        "extract_confirm_flagged", "extract_partial", "preserved_answer", "preserved_source",
        "export_not_ready", "extract_verify_result", "coherence_view", "series_closed_units_none") else key
    command_key = "extract_proposals" if text_key == "requirements_none" else command_key
    text = text.format(**ctx)
    if key == "cross_new_surfaces" and partial_asked:
        from .crosses.state import PARTIAL_NOT_FOUND

        label = PARTIAL_NOT_FOUND["es" if language == "es" else "en"]
        text = (text.replace(f"no encontró en lo construido {ctx['n']}", f"registró ({label}) {ctx['n']}")
                if language == "es" else
                text.replace(f"found {ctx['n']} thing(s) not in what is built", f"recorded ({label}) {ctx['n']} thing(s)"))
    if text_key == "extract_proposals":
        text += _batch_sentence(project_id, change_id, language)
    versions = change_versions(project_id, change_id)
    for item in versions:
        text += " " + version_sentence(project_id, item, language == "es")
    command = CHANGE_COMMANDS[command_key].format(**ctx)
    if key in ("specs", "backlog", "done"):
        from .change_release import series_step

        walking = series_step(project_id, change_id, change)
        if walking is not None and walking["key"] == key:  # H27 inc 7d: the step names the release
            command, title, text = _series_step_texts(project_id, change_id, key, walking, language, command, title, text)
    if key == "validate":
        from .change_validation import decided_value_next_step

        # D-01: an overruled value still in the derived files is not fixed by /validate again: name the finding's own next step
        decided_next = decided_value_next_step(project_id, change_id)
        if decided_next:
            command, text = CHANGE_COMMANDS["extract_proposals"].format(**ctx), decided_next
    language = change_language(project_id, change)
    text, command = localize_words(text, language), localize_words(command, language)  # H29-10
    step = {"change_id": change_id, "key": key, "title": title, "text": text,
            "command": command, "needs_input": placeholder_flags(command), "skill": skill_for_command(command)}
    if versions:
        step["versions"] = versions
    from .prior_decisions import pre_decided_gaps  # IMP-410

    pre_decided = pre_decided_gaps(project_id, change_id)
    if pre_decided:
        step["pre_decided"] = pre_decided
    return step


SERIES_TEXT = {
    "es": {
        "specs": "Corré /specs {pid} --change {cid} --release {rid}: la serie de {cid} se deriva release por release y {rid} {why}.",
        "specs_new": "todavía no tiene sus unidades",
        "specs_old": "tiene unidades viejas (cambió la serie o el cambio)",
        "specs_closed": "se derivó antes de que cerrara {closed}: lo que entregó {closed} tiene que pasar a preservado antes de cerrar {rid}",
        "backlog": "Corré /backlog {pid} --change {cid} --release {rid}: {rid} {why}.",
        "backlog_new": "todavía no tiene sus historias",
        "backlog_old": "tiene historias que no son las de sus unidades",
        "done": "{rid} está derivada ({done}/{total} historias Done). Cuando todas estén Done, cerrala con /split {pid} --change {cid} --close {rid} "
                "--evidence ARCHIVO --ba NOMBRE --tech NOMBRE: lo que entregó pasa a preservado en las releases siguientes.",
    },
    "en": {
        "specs": "Run /specs {pid} --change {cid} --release {rid}: the series of {cid} is derived release by release and {rid} {why}.",
        "specs_new": "does not have its units yet",
        "specs_old": "has old units (the series or the change moved)",
        "specs_closed": "was derived before {closed} closed: what {closed} delivered must become preserved behavior before {rid} closes",
        "backlog": "Run /backlog {pid} --change {cid} --release {rid}: {rid} {why}.",
        "backlog_new": "does not have its stories yet",
        "backlog_old": "has stories that are not those of its units",
        "done": "{rid} is derived ({done}/{total} stories Done). When all of them are Done, close it with /split {pid} --change {cid} --close {rid} "
                "--evidence FILE --ba NAME --tech NAME: what it delivered becomes preserved behavior in the next releases.",
    },
}


def _series_step_texts(project_id: str, change_id: str, key: str, walking: dict[str, Any], language: str,
                       command: str, title: str, text: str) -> tuple[str, str, str]:
    """H27 inc 7d: the command and the sentence of a step of the series name the release (the keys and their titles do not change)."""
    texts = SERIES_TEXT["es" if language == "es" else "en"]
    rid = walking["release"]
    ctx = {"pid": project_id, "cid": change_id, "rid": rid, "done": walking.get("done", 0), "total": walking.get("total", 0),
           "why": texts.get(f"{key}_{walking.get('why', 'new')}", "").format(
               closed=", ".join(walking.get("closed_since") or []), rid=rid)}
    if key == "done":
        # M5: while a story is not Done the close is bound to fail: it stays in the sentence, not as the command
        close = f"/split {project_id} --change {change_id} --close {rid}" if ctx["done"] >= ctx["total"] else ""
        return close, ("Cerrar " if language == "es" else "Close ") + rid, texts["done"].format(**ctx)
    return f"{command} --release {rid}", title, texts[key].format(**ctx)


def _batch_sentence(project_id: str, change_id: str, language: str) -> str:
    """IMP-406: the batch of the reading plan to read next (empty when every batch has its proposals)."""
    from .extraction.reading_plan import reading_plan_status

    status = reading_plan_status(project_id, change_id)
    batch = status["next_batch"]
    if not batch:
        return ""
    ids = batch["elements"]
    plan = layout.rel("extraction_reading_plan_md", change=change_id)
    if language == "es":
        return (f" Seguí con el lote {batch['number']} de {status['total']} de `{plan}` ({len(ids)} elementos: "
                f"{ids[0]} … {ids[-1]}); leé cada elemento completo y declará en Líneas el rango que leíste.")
    return (f" Continue with batch {batch['number']} of {status['total']} of `{plan}` ({len(ids)} elements: "
            f"{ids[0]} … {ids[-1]}); read each element in full and declare in Lines the range you read.")


def changes_overview(project_id: str) -> list[dict[str, Any]]:
    """IMP-396: per change, its next step and its escalation warnings."""
    from .change_escalation import escalation_warnings
    from .changes import list_changes

    return [
        {"change_id": change_id, "next_step": change_next_step(project_id, change_id),
         "warnings": escalation_warnings(project_id, change_id)}
        for change_id, entry in sorted(list_changes(project_id).items())
        if str(entry.get("status", "")).lower() != "closed"  # R-b: the project lists the open changes
    ]


def _first_change_step(overview: list[dict[str, Any]]) -> dict[str, str]:
    """The first change with a pending step (or the first change when all are done).

    Its `change_id` is exposed at top level only in a change-only workspace, where this replaces the project step."""
    pending = [item["next_step"] for item in overview if item["next_step"]["key"] not in ("done", "close")]
    closing = [item["next_step"] for item in overview if item["next_step"]["key"] == "close"]
    step = dict((pending or closing or [overview[0]["next_step"]])[0])
    step.pop("pre_decided", None)  # IMP-410: that list belongs to the change's own /next and /status
    return step


def release_scoped_command(command: str) -> str:
    """IMP-370: inside a release scope, a suggested release command keeps `--release rN`.

    `/next --release r1` used to suggest `/validate ACME_CLAIMS`, which runs over the
    whole workspace. Commands that take no `--release` (/resolve-gaps, /gaps...) stay as they are.
    """
    from .commands import RELEASE_COMMANDS
    from .release_scope import active_release

    release = active_release()
    if not release or "--release" in command:
        return command
    verb = command.split(" ", 1)[0].lstrip("/")
    return f"{command} --release {release}" if verb in RELEASE_COMMANDS else command


def release_scoped_text(text: str, project_id: str) -> str:
    """C4: inside a release scope, every `/verb PROJECT` of a sentence that `release_scoped_command` scopes keeps `--release rN`."""
    import re

    from .commands import RELEASE_COMMANDS
    from .release_scope import active_release

    release = active_release()
    if not release:
        return text
    verbs = "|".join(re.escape(verb) for verb in sorted(RELEASE_COMMANDS))
    return re.sub(rf"(?<![\w/])/({verbs}) {re.escape(project_id)}(?! --release)(?! --change)(?!\w)", rf"\g<0> --release {release}", text)


HEALTH_FIX_TITLES = {
    "en": {
        "reindex": "Index what the last commands recorded",
        "gaps": "Close the blocking questions",
        "feedback": "Settle the open implementation feedback",
        "stale": "Review the Stale stories",
        "chain": "Regenerate what the change made stale",
        "review": "Review the semantic change",
        "drift": "Regenerate what drifted from its source",
        "other": "Fix what makes the project unhealthy",
    },
    "es": {
        "reindex": "Indexar lo que registraron los últimos comandos",
        "gaps": "Cerrar las preguntas bloqueantes",
        "feedback": "Resolver el feedback de implementación abierto",
        "stale": "Revisar las historias Stale",
        "chain": "Regenerar lo que el cambio dejó desactualizado",
        "review": "Revisar el cambio semántico",
        "drift": "Regenerar lo que se desvió de su fuente",
        "other": "Arreglar lo que deja el proyecto con problemas",
    },
}
# IMP-441 (D-25): `/backlog` runs when every finding is one it clears itself (`remediated_by_backlog`); `/quality` and
# `/refine-backlog` always wait. Without any finding to name, health is DIRTY by another command's criteria and all refuse.
HEALTH_TEXT = {
    "en": {
        "only_backlog": "Health is DIRTY, but only with what /backlog clears itself: /backlog runs now; /quality and "
                        "/refine-backlog wait until it finishes. ",
        "refuse": "Health is DIRTY, so /backlog, /quality and /refine-backlog refuse until this is done. ",
        "plain": ("Fix what makes the project unhealthy",
                  "Health is DIRTY, so /backlog and /quality refuse. Run /health to see why, fix it with the owning "
                  "command (never by hand), then continue."),
    },
    "es": {
        "only_backlog": "La salud está DIRTY, pero sólo por lo que /backlog limpia solo: /backlog corre ahora; /quality y "
                        "/refine-backlog esperan a que termine. ",
        "refuse": "La salud está DIRTY, así que /backlog, /quality y /refine-backlog se niegan hasta resolverlo. ",
        "plain": ("Arreglar lo que deja el proyecto con problemas",
                  "La salud está DIRTY, así que /backlog y /quality se niegan. Corré /health para ver por qué, arreglalo "
                  "con el comando dueño (nunca a mano) y seguí."),
    },
}


def health_fix_step(project_id: str, fixes: list[dict[str, Any]], collected: dict[str, Any] | None = None, *,
                    only_backlog: bool | None = None) -> dict[str, str]:
    """IMP-369: the next step while health is DIRTY: each fix in order, the first command to run."""
    first = fixes[0]
    command = first["steps"][0]
    if " " not in command:  # the regeneration chain names bare commands (/brief, /specs, /backlog)
        command = f"{command} {project_id}"
    steps = " ".join(f"{number}. {fix['label']} {fix['fix']}" for number, fix in enumerate(fixes, start=1))
    language = project_language(project_id)
    if only_backlog is None:  # a caller with no result of the state (`/health` explains with the raw collect)
        if collected is None:
            from .health import collect_health

            collected = collect_health(project_id, read_only=True)
        findings = collected["findings"]
        only_backlog = bool(findings) and all(finding in collected["remediated_by_backlog"] for finding in findings)
    frame = HEALTH_TEXT[language]["only_backlog" if only_backlog else "refuse"]
    if only_backlog and not command.startswith("/backlog"):  # D-5 tail: only /backlog remains: it regenerates past the DIRTY gate
        command = f"/backlog {project_id}"
    command = release_scoped_command(command)  # C4: the health fix keeps `--release rN` as every other step
    text = release_scoped_text(frame + (steps if len(fixes) > 1 else f"{first['label']} {first['fix']}"), project_id)
    titles = HEALTH_FIX_TITLES[language]
    text, command = localize_words(text, language), localize_words(command, language)  # H29-10
    return {"key": "health", "title": titles.get(first["kind"], titles["other"]),
            "text": text, "command": command, "needs_input": placeholder_flags(command), "skill": skill_for_command(command)}


def unconfirmed_brief_settings(project_id: str) -> dict[str, Any] | None:
    """IMP-311: the proposed settings when the project is on brief v2 and has not confirmed them; else None."""
    from .brief_schema import brief_settings, settings_status

    if int(brief_settings(project_id).get("brief_version", 1) or 1) != 2:
        return None
    status = settings_status(project_id)
    return None if status["confirmed"] else status["proposal"]
