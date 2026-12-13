from __future__ import annotations

from .core import layout
from .errors import GateRefusal  # IMP-302: typed errors

import re
from pathlib import Path

from .discovery import extract_functional_signals, extract_metric_signals, extract_personas, raw_input_text, split_evidence_sentences
from .brief_model import BRIEF_SECTION_HEADINGS, LENS_TITLES, LENSES, V2_READINESS_SECTIONS, display_title, load_brief_model, parse_brief, v2_section_title, v2_section_units, v2_unit_filled
from .core.markdown import parse_table_rows
from .agent_sweep import channel_dispositions
from .ears import requirements_quality_report
from .gaps import BRIEF_SECTION_FOR_GAP, PRD_SECTION_FOR_GAP, blocking_severities, brief_section_for_gap, count_gaps, is_blocking, parse_gap_answers, parse_gap_rows, parse_gap_table, parse_non_goals, readiness_stage_for_counts, render_non_goals_block
from .memory import shared_broker
from .core.graph import add_edge, add_node, nodes_by_type
from .workspace import load_config, read_json, state_path, update_state, workspace_path
from .core.io import write_text
from .core.text import project_language


# --- IMP-025: per-section brief readiness + soft /brief gate ------------------
#
# A quantified "definition of ready" for discovery: which narrative brief
# sections (1-6) are evidence-backed vs still pending, the overall coverage
# score, and — for each poor section — the gaps that feed it (inverse of the
# IMP-024 gap→section map). Exposed in /maturity and /status (via maturity_metrics)
# and used by the soft /brief gate.

# IMP-254: the lens keys, titles and pending marks live in brief_model, which
# reads both brief generations.
_BRIEF_TRACKED_SECTIONS = LENSES
_BRIEF_SECTION_TITLES = LENS_TITLES
_GAPS_FOR_BRIEF_SECTION: dict[str, list[str]] = {}
for _gap, _sec in BRIEF_SECTION_FOR_GAP.items():
    _GAPS_FOR_BRIEF_SECTION.setdefault(_sec, []).append(_gap)

_PRD_SECTION_RE = re.compile(r"^## (\d+)\.", re.M)
_PRD_TRACKED_SECTIONS = tuple(str(i) for i in range(1, 14))
_PRD_PENDING_MARKERS = (
    "[PENDING INPUT]",
    "GAP-PRD-",
    "GAP-METRIC-SOURCE",
    "GAP-TECH-",
    "GAP-DESIGN-",
    "GAP-QUALITY",
    "GAP-DELIVERY",
    "GAP-GOVERNANCE",
)
_PRD_SECTION_TITLES = {
    "1": "Executive Summary / Problem",
    "2": "Scope",
    "3": "Users And Personas",
    "4": "Functional Requirements",
    "5": "Non-Functional Requirements",
    "6": "Business Success Criteria (KPIs)",
    "7": "Jobs To Be Done",
    "8": "Dependency Map",
    "9": "Risks And Assumptions",
    "10": "MVP, Roadmap, And Rollout",
    "11": "Mandatory Constraints",
    "12": "Suggested Or Assigned Team",
    "13": "Glossary",
}
_GAPS_FOR_PRD_SECTION: dict[str, list[str]] = {}
for _gap, _sec in PRD_SECTION_FOR_GAP.items():
    _GAPS_FOR_PRD_SECTION.setdefault(_sec, []).append(_gap)


def known_gap_ids(project_id: str) -> set[str]:
    """IMP-435 (A-11): the ids `gaps.md` tracks; an answer under any other id is rejected, so none is named as a way to feed a section."""
    path = layout.artifact_path(workspace_path(project_id), "gaps")
    if not path.exists():
        return set()
    return {str(row.get("id", "")).strip("`") for row in parse_gap_rows(path.read_text(encoding="utf-8"))}


def _feeding(gaps: list[str], known: set[str] | None) -> list[str]:
    return sorted(gaps if known is None else (gap for gap in gaps if gap in known))


def _v2_schema_title(sec: str, language: str) -> str:
    """Final fix wave M-5: the title of a v2 section the brief lacks comes from the v2 schema (never the v1 heading), else `§N`."""
    from .brief_schema import load_brief_schema

    for section in load_brief_schema()["sections"]:
        if str(section.get("id")) == sec:
            titles = section.get("title") or {}
            return str(titles.get("es" if language == "es" else "en") or f"§{sec}")
    return f"§{sec}"


def _v2_brief_section_readiness(model, known_gaps: set[str] | None, language: str) -> dict[str, object]:
    """H29-12: the sections §1..§6 of a v2 brief, each with its own title and its filled subsections."""
    sections: dict[str, dict[str, object]] = {}
    poor: list[dict[str, object]] = []
    filled_total = units_total = populated = with_content = 0
    for sec in V2_READINESS_SECTIONS:
        units = v2_section_units(model, sec)
        pending = [sid for sid, body in units if not v2_unit_filled(body)]
        filled = len(units) - len(pending)
        status = "populated" if not pending else ("partial" if filled else "pending")
        title = v2_section_title(model, sec) or _v2_schema_title(sec, language)
        info: dict[str, object] = {
            "status": status,
            "title": title,
            "subsections_filled": filled,
            "subsections_total": len(units),
            "evidence_citations": model.citation_count("\n".join(body for _, body in units)),
            "pending_subsections": pending,
        }
        filled_total += filled
        units_total += len(units)
        with_content += 1 if filled else 0
        populated += 1 if status == "populated" else 0
        if pending:
            feeding = _feeding(_GAPS_FOR_BRIEF_SECTION.get(sec, []), known_gaps)
            info["feeding_gaps"] = feeding
            poor.append({"section": sec, "title": title, "pending_subsections": pending, "feeding_gaps": feeding})
        sections[sec] = info
    return {
        "coverage_score": round(filled_total / units_total, 3) if units_total else 0.0,
        "sections_populated": populated,  # fully filled: agrees with each section's `status`
        "sections_with_content": with_content,  # at least one subsection filled (what the brief-to-PRD check needs)
        "sections_total": len(V2_READINESS_SECTIONS),
        "sections": sections,
        "poor_sections": poor,
        "brief_version": 2,
    }


def brief_section_readiness(brief_text: str, known_gaps: set[str] | None = None, language: str = "en") -> dict[str, object]:
    """Classify the brief's narrative sections as populated/pending and score coverage.

    v1: the six lenses. v2: the sections §1-§6 of the brief with their own titles and filled subsections.
    With `known_gaps` (the ids in gaps.md) only those are named as feeding a section."""
    model = parse_brief(brief_text)
    if model.version == 2:
        return _v2_brief_section_readiness(model, known_gaps, language)
    sections: dict[str, dict[str, object]] = {}
    poor: list[dict[str, object]] = []
    populated = 0
    for sec in _BRIEF_TRACKED_SECTIONS:
        body = model.lens_body(sec)
        is_pending = model.is_pending(body)
        citations = model.citation_count(body)
        status = "pending" if is_pending else "populated"
        sections[sec] = {"status": status, "evidence_citations": citations}
        if is_pending:
            feeding = _feeding(_GAPS_FOR_BRIEF_SECTION.get(sec, []), known_gaps)
            sections[sec]["feeding_gaps"] = feeding
            poor.append({"section": sec, "title": _BRIEF_SECTION_TITLES[sec], "feeding_gaps": feeding})
        else:
            populated += 1
    coverage_score = round(populated / len(_BRIEF_TRACKED_SECTIONS), 3)
    readiness: dict[str, object] = {
        "coverage_score": coverage_score,
        "sections_populated": populated,
        "sections_total": len(_BRIEF_TRACKED_SECTIONS),
        "sections": sections,
        "poor_sections": poor,
    }
    return readiness


V2_PENDING_LIST_CAP = 8


def brief_gate_warnings(readiness: dict[str, object], language: str = "en") -> list[str]:
    """Human-readable warnings naming poor sections and the gaps that feed them."""
    warnings: list[str] = []
    v2 = readiness.get("brief_version") == 2
    for poor in readiness.get("poor_sections", []):  # type: ignore[union-attr]
        gaps = ", ".join(f"`{g}`" for g in poor["feeding_gaps"]) or ("contexto de dominio" if language == "es" else "domain context")
        if v2:
            info = readiness["sections"][poor["section"]]  # type: ignore[index]
            ids = list(poor["pending_subsections"])
            extra = len(ids) - V2_PENDING_LIST_CAP
            pending = ", ".join(ids[:V2_PENDING_LIST_CAP]) + ((f", +{extra} más" if language == "es" else f", +{extra} more") if extra > 0 else "")
            if language == "es":
                warnings.append(f"Sección {poor['section']} ({poor['title']}) tiene {info['subsections_filled']} de {info['subsections_total']} subsecciones completas (pendientes {pending}); alimentarla vía {gaps}.")
            else:
                warnings.append(f"Section {poor['section']} ({poor['title']}) has {info['subsections_filled']} of {info['subsections_total']} subsections filled (pending {pending}); feed it via {gaps}.")
        elif language == "es":
            warnings.append(f"Sección {poor['section']} ({display_title(poor['section'], 'es')}) sin evidencia suficiente; alimentarla vía {gaps}.")
        else:
            warnings.append(f"Section {poor['section']} ({display_title(poor['section'], 'en')}) lacks enough evidence; feed it via {gaps}.")
    return warnings


def implementability_gate_warnings(summary: dict[str, object], language: str = "en") -> list[str]:
    """Warnings naming the RUs that are not implementable yet (IMP-118).

    Soft by default: these explain which units carry non-inferable open gaps so
    the BA can chase the answers, without blocking the advance to specs.
    """
    warnings: list[str] = []
    not_implementable = summary.get("not_implementable", []) if isinstance(summary, dict) else []
    for unit_id in not_implementable:  # type: ignore[union-attr]
        if language == "es":
            warnings.append(
                f"Unidad `{unit_id}` no es implementable aún: tiene gaps no-inferibles "
                f"abiertos que solo el cliente puede responder antes de specs."
            )
        else:
            warnings.append(
                f"Unit `{unit_id}` is not implementable yet: it has open non-inferable "
                f"gaps only the client can answer before specs."
            )
    return warnings


def prd_section_readiness(prd_text: str, known_gaps: set[str] | None = None) -> dict[str, object]:
    """Classify numbered PRD sections as populated/pending and score coverage."""
    bodies: dict[str, list[str]] = {}
    current = None
    for line in prd_text.splitlines():
        match = _PRD_SECTION_RE.match(line)
        if match:
            current = match.group(1)
            bodies.setdefault(current, [])
        elif line.startswith("# ") and current is not None:
            current = None
        elif current is not None:
            bodies[current].append(line)
    sections: dict[str, dict[str, object]] = {}
    poor: list[dict[str, object]] = []
    populated = 0
    for sec in _PRD_TRACKED_SECTIONS:
        body = "\n".join(bodies.get(sec, []))
        is_pending = (not body.strip()) or any(marker in body for marker in _PRD_PENDING_MARKERS)
        citations = count_prd_evidence_citations(body)
        status = "pending" if is_pending else "populated"
        sections[sec] = {"status": status, "evidence_citations": citations}
        if is_pending:
            feeding = _feeding(_GAPS_FOR_PRD_SECTION.get(sec, []), known_gaps)
            sections[sec]["feeding_gaps"] = feeding
            poor.append({"section": sec, "title": _PRD_SECTION_TITLES[sec], "feeding_gaps": feeding})
        else:
            populated += 1
    coverage_score = round(populated / len(_PRD_TRACKED_SECTIONS), 3)
    return {
        "coverage_score": coverage_score,
        "sections_populated": populated,
        "sections_total": len(_PRD_TRACKED_SECTIONS),
        "sections": sections,
        "poor_sections": poor,
    }


def count_prd_evidence_citations(body: str) -> int:
    citation_patterns = (
        r"`REQ-[A-Z0-9-]+`",
        r"`REQ-\d+`",
        r"`(?:CHG|EVT)-\d+`",  # D-40: a project event is cited like a change
        r"`DEC-\d+`",
        r"`GAP-[A-Z0-9-]+`",
        r"`SPEC-[A-Z0-9-]+`",
        "`" + re.escape(layout.rel("sources_root")) + "/`",
        r"`identity_seeds\.md`",
        "`" + re.escape(layout.rel("requirements_dir")) + "/[^`]+`",
        r"\(source: `[^`]+`\)",
        r"\(fuente: `[^`]+`\)",
    )
    return sum(len(re.findall(pattern, body)) for pattern in citation_patterns)


def prd_gate_warnings(readiness: dict[str, object], language: str = "en") -> list[str]:
    """Human-readable warnings naming poor PRD sections and feeding gaps."""
    warnings: list[str] = []
    for poor in readiness.get("poor_sections", []):  # type: ignore[union-attr]
        gaps = ", ".join(f"`{g}`" for g in poor["feeding_gaps"]) or ("contexto de dominio" if language == "es" else "domain context")
        if language == "es":
            warnings.append(f"Sección PRD {poor['section']} ({poor['title']}) bajo umbral; alimentarla vía {gaps}.")
        else:
            warnings.append(f"PRD section {poor['section']} ({poor['title']}) is below threshold; feed it via {gaps}.")
    return warnings


# --- IMP-028: maturation-cycle telemetry --------------------------------------
#
# Visibility into where maturation stalls: how many /resolve-gaps rounds ran, how
# closed gaps split by provenance (checklist vs agent vs challenge), and how long
# the oldest blocking gap has survived (in resolve rounds). All fields are optional
# and additive — existing workspaces are unaffected.

def maturation_telemetry(project_id: str) -> dict[str, object]:
    base = workspace_path(project_id)
    gaps_path = layout.artifact_path(base, "gaps")
    gaps = parse_gap_rows(gaps_path.read_text(encoding="utf-8")) if gaps_path.exists() else []
    blocking = blocking_severities(load_config(project_id))
    log_path = layout.artifact_path(base, "gap_resolution_log")
    iterations = 0
    closed_by_response_source = {"client": 0, "domain": 0, "inference": 0}
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if not line.startswith("| ") or ("CHG-" not in line and "EVT-" not in line):  # D-40: 0.44.0 logs an event
                continue
            iterations += 1
            cells = parse_table_rows(line)[0]
            if len(cells) >= 9:
                closed_by_response_source["client"] += parse_int(cells[6])
                closed_by_response_source["domain"] += parse_int(cells[7])
                closed_by_response_source["inference"] += parse_int(cells[8])
    closed_by_origin: dict[str, int] = {}
    closed_total = 0
    open_blocking = 0
    ears_eligible_not_normalized: list[str] = []
    for gap in gaps:
        status = str(gap.get("status", "OPEN")).upper()
        origin = str(gap.get("origin", "checklist")).strip() or "checklist"
        if status == "CLOSED":
            closed_total += 1
            closed_by_origin[origin] = closed_by_origin.get(origin, 0) + 1
            if "EARS-eligible" in str(gap.get("resolution_note", "")):
                ears_eligible_not_normalized.append(gap["id"])
        elif is_blocking(gap, blocking):  # IMP-248: configured severities
            open_blocking += 1
    closed_by_origin_pct = {
        origin: round(count / closed_total, 3) for origin, count in closed_by_origin.items()
    } if closed_total else {}
    response_source_total = sum(closed_by_response_source.values())
    closed_by_response_source_pct = {
        source: round(count / response_source_total, 3)
        for source, count in closed_by_response_source.items()
        if count
    } if response_source_total else {}
    reopened_ids = reopened_gap_ids_from_sync_reports(base)
    return {
        "resolve_iterations": iterations,
        "closed_total": closed_total,
        "closed_by_origin": closed_by_origin,
        "closed_by_origin_pct": closed_by_origin_pct,
        "closed_by_response_source": closed_by_response_source,
        "closed_by_response_source_pct": closed_by_response_source_pct,
        "reopened_by_sync_total": len(reopened_ids),
        "reopened_by_sync_gap_ids": reopened_ids,
        "ears_eligible_not_normalized_total": len(ears_eligible_not_normalized),
        "ears_eligible_not_normalized_gap_ids": sorted(set(ears_eligible_not_normalized)),
        "open_blocking_gaps": open_blocking,
        # IMP-271 / F7: BA disposition and false-alarm rate per agentic channel.
        "agent_channel_dispositions": channel_dispositions(base, gaps),
        # Age proxy: a still-open blocking gap has survived every resolve round.
        "oldest_blocking_age_rounds": iterations if open_blocking else 0,
    }


def parse_int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def reopened_gap_ids_from_sync_reports(base: Path) -> list[str]:
    ids: list[str] = []
    for path in sorted(layout.artifact_path(base, "sync_reports_dir").rglob("*_impact_report.md")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        # IMP-370 renamed the section; reports written before keep the old heading.
        section = re.split(r"^## (?:Closed Gaps Detected Again|Reopened Closed Gaps)\s*$", text, maxsplit=1, flags=re.M)
        if len(section) < 2:
            continue
        body = section[1].split("\n## ", 1)[0]
        for match in re.finditer(r"`(GAP-[A-Z0-9-]+)`", body):
            ids.append(match.group(1))
    return sorted(set(ids))


def maturity_metrics(
    project_id: str,
    persist_development_readiness: bool = False,
    include_development_readiness: bool = True,
) -> dict[str, object]:
    """Quantified maturity: gap closure by severity plus evidence scores of generated artifacts."""
    from .pending_marks import compile_report_for
    from .validation import score_artifact_text

    base = workspace_path(project_id)
    gaps_path = layout.artifact_path(base, "gaps")
    gaps = parse_gap_rows(gaps_path.read_text(encoding="utf-8")) if gaps_path.exists() else []
    open_by_severity: dict[str, int] = {}
    closed = 0
    for gap in gaps:
        status = str(gap.get("status", "OPEN")).upper()
        severity = str(gap.get("severity", "unknown")).lower()
        if status == "CLOSED":
            closed += 1
        else:
            open_by_severity[severity] = open_by_severity.get(severity, 0) + 1
    total = len(gaps)
    gap_closure_rate = round(closed / total, 3) if total else 1.0

    artifact_scores: dict[str, float] = {}
    targets = {
        "project-brief.md": layout.artifact_path(base, "brief"),
        "prd.md": layout.artifact_path(base, "prd"),
        "specs.md": layout.artifact_path(base, "specs"),
    }
    for name, path in targets.items():
        if path.exists():
            report = compile_report_for(path)  # IMP-334: the same count /validate and /export use
            artifact_scores[name] = float(score_artifact_text(path.read_text(encoding="utf-8"), report)["score"])
    evidence_score = round(sum(artifact_scores.values()) / len(artifact_scores), 3) if artifact_scores else None
    requirements_path = layout.artifact_path(base, "requirements")
    from .compilers.specs import strip_out_of_force_section

    requirement_quality = (
        requirements_quality_report(strip_out_of_force_section(requirements_path.read_text(encoding="utf-8")))  # release review m-6
        if requirements_path.exists()
        else {"score": 0.0, "statement_count": 0, "classifications": {}, "statements": [], "warnings": []}
    )

    if evidence_score is None:
        # IMP-435 (A-36): a project with no gaps.md has discovered nothing yet; "every gap closed" is not maturity
        maturity_score = gap_closure_rate if gaps_path.exists() else 0.0
    else:
        maturity_score = round((gap_closure_rate + evidence_score) / 2, 3)
    metrics: dict[str, object] = {
        "gap_total": total,
        "gaps_closed": closed,
        "gap_closure_rate": gap_closure_rate,
        "open_gaps_by_severity": open_by_severity,
        "artifact_evidence_scores": artifact_scores,
        "evidence_score": evidence_score,
        "requirement_quality": requirement_quality,
        "requirement_quality_score": requirement_quality["score"],
        "maturity_score": maturity_score,
    }
    # IMP-025: per-section brief readiness once a brief exists.
    brief_path = layout.artifact_path(base, "brief")
    if brief_path.exists():
        metrics["brief_section_readiness"] = brief_section_readiness(brief_path.read_text(encoding="utf-8"), known_gap_ids(project_id), project_language(project_id))
    prd_path = layout.artifact_path(base, "prd")
    if prd_path.exists():
        metrics["prd_section_readiness"] = prd_section_readiness(prd_path.read_text(encoding="utf-8"), known_gap_ids(project_id))
    # IMP-028: maturation-cycle telemetry.
    metrics["maturation_telemetry"] = maturation_telemetry(project_id)
    assumptions_path = layout.artifact_path(base, "assumptions")
    if assumptions_path.exists():
        from .assumptions import assumption_rows, summarize_assumptions

        metrics["assumptions"] = summarize_assumptions(assumption_rows(assumptions_path.read_text(encoding="utf-8")))
    if not include_development_readiness:  # IMP-248: the verdict computes it once itself
        return metrics
    from .development_readiness import compute_development_readiness

    metrics["development_readiness"] = compute_development_readiness(
        project_id,
        persist=persist_development_readiness,
    )
    # IMP-118: surface the per-RU implementability summary at top level so
    # /maturity and /status report which units are implementable, deferred to
    # domain context, or not implementable, without breaking maturity_score.
    development_readiness = metrics["development_readiness"]
    if isinstance(development_readiness, dict):
        unit_impl = development_readiness.get("unit_implementability", {})
        if isinstance(unit_impl, dict):
            metrics["unit_implementability"] = unit_impl.get("summary", {})
    return metrics


def open_brief_settings_gap(project_id: str) -> bool:
    """IMP-311: open GAP-BRIEF-PROFILE when the project is on brief v2 with unconfirmed settings.

    Returns True when the gap is (or stays) open. The v2 compiler opens the same gap,
    but only when it runs; without this, `/maturity` decided READY first and a
    provisional brief was compiled in the v1 layout.
    """
    from .brief_schema import brief_settings, settings_status
    from .compilers.brief_v2 import _set_profile_gap
    from .release_scope import active_release

    if active_release() or int(brief_settings(project_id).get("brief_version", 1) or 1) != 2:
        return False
    status = settings_status(project_id)
    if status["confirmed"]:
        return False
    state = read_json(state_path(project_id), {})
    language = state.get("project_language") if state.get("project_language") in {"es", "en"} else "en"
    _set_profile_gap(project_id, status["gap"], language)
    return True


def evaluate(project_id: str) -> dict[str, object]:
    base = workspace_path(project_id)
    gaps_path = layout.artifact_path(base, "gaps")
    requirements_path = layout.artifact_path(base, "requirements")
    gaps_text = gaps_path.read_text(encoding="utf-8") if gaps_path.exists() else ""
    req_text = requirements_path.read_text(encoding="utf-8") if requirements_path.exists() else ""
    config = load_config(project_id)
    if req_text and open_brief_settings_gap(project_id):
        # IMP-311: decide on the gap the brief v2 opens, not after compiling a provisional brief
        gaps_text = gaps_path.read_text(encoding="utf-8") if gaps_path.exists() else ""
    blocking = blocking_severities(config)
    blocking_gaps = parse_blocking_gaps(gaps_text, blocking)
    readiness = "READY_FOR_SPECS" if not blocking_gaps and req_text else "BLOCKED"
    project_brief = None
    if readiness == "READY_FOR_SPECS":
        project_brief = materialize_project_brief(project_id, req_text, gaps_text)
    report_path = layout.artifact_path(base, "maturity_report")
    write_text(report_path, render_report(project_id, readiness, blocking_gaps, project_brief))
    shared_broker(project_id).index_artifact(
        "MATURITY-001",
        "maturity_report",
        report_path,
        report_path.read_text(encoding="utf-8"),
        trace_ids=["MATURITY-001"],
    )
    metrics = maturity_metrics(project_id, persist_development_readiness=True)
    from .core.state import nothing_ingested, read_state

    current_state = read_state(project_id, {})
    previous = current_state.get("maturity_metrics") or {}  # IMP-300: derived half
    if isinstance(previous, dict) and "maturity_score" in previous:
        metrics["trend_vs_previous_run"] = round(
            float(metrics["maturity_score"]) - float(previous["maturity_score"]), 3
        )
    if nothing_ingested(project_id, current_state):
        update_state(project_id, maturity_metrics=metrics)  # H29-11: the phase stays `initialized` before /ingest
    else:
        update_state(project_id, phase="maturity_evaluated", maturity_metrics=metrics)
    return {
        "readiness": readiness,
        "blocking_gaps": blocking_gaps,
        "metrics": metrics,
        "report": str(report_path),
        "project_brief": str(project_brief) if project_brief else None,
    }


def refuse_change_only_brief(project_id: str) -> None:
    """IMP-386: a workspace that only holds changes has no project brief to compile."""
    if layout.artifact_path(workspace_path(project_id), "requirements").exists():
        return
    from .changes import list_changes

    open_changes = sorted(list_changes(project_id))
    if open_changes:
        from .changes import refusal_language

        es = refusal_language(project_id, open_changes[0]) == "es"
        raise GateRefusal(
            f"{project_id} sólo tiene cambios: no hay {layout.rel('requirements')} del proyecto" if es
            else f"{project_id} only has changes: there is no project {layout.rel('requirements')}",
            next_step=f"/brief {project_id} --change {open_changes[0]}",
        )


def refuse_change_only_maturity(project_id: str) -> None:
    """IMP-431: a workspace that only holds changes has no project brief to measure; refuse before /maturity writes anything."""
    from .changes import is_change_only, list_changes, refusal_language

    if not is_change_only(project_id):
        return
    first = sorted(list_changes(project_id))[0]
    es = refusal_language(project_id, first) == "es"
    raise GateRefusal(
        f"{project_id} sólo tiene cambios: /maturity mide el brief del proyecto, que no existe. "
        f"La preparación de un cambio se ve con /next {project_id} --change {first}" if es
        else f"{project_id} only has changes: /maturity measures the project brief, which does not exist. "
        f"A change's readiness is shown by /next {project_id} --change {first}",
        next_step=f"/status {project_id} --change {first}",
    )


def generate_project_brief(project_id: str) -> dict[str, object]:
    base = workspace_path(project_id)
    gaps_path = layout.artifact_path(base, "gaps")
    requirements_path = layout.artifact_path(base, "requirements")
    # The CLI calls this before writing any brief settings; repeated here for direct callers.
    refuse_change_only_brief(project_id)
    if not requirements_path.exists():
        raise GateRefusal("Cannot generate project brief before /ingest creates requirements.md.")
    req_text = requirements_path.read_text(encoding="utf-8")
    gaps_text = gaps_path.read_text(encoding="utf-8") if gaps_path.exists() else ""
    brief_path = materialize_project_brief(project_id, req_text, gaps_text)
    # IMP-025: soft readiness gate. Default warns; opt-in strict mode blocks the
    # advance to READY_FOR_SPECS when section coverage is below threshold.
    config = load_config(project_id)
    gate = config.get("brief_gate", {}) if isinstance(config.get("brief_gate", {}), dict) else {}
    threshold = float(gate.get("threshold", 0.5))
    strict = bool(gate.get("strict", False))
    language = project_language(project_id)
    brief_text = brief_path.read_text(encoding="utf-8")
    readiness = brief_section_readiness(brief_text, known_gap_ids(project_id), language)
    below = float(readiness["coverage_score"]) < threshold
    warnings = brief_gate_warnings(readiness, language) if below else []
    # IMP-118: soft governing gate on per-RU implementability. By default it
    # only warns which units are not implementable (non-inferable open gaps);
    # opt-in strict mode blocks the advance to READY_FOR_SPECS, mirroring
    # brief_gate. Discoverable (deferred-to-context) units never block.
    from .development_readiness import compute_unit_implementability

    impl_gate_cfg = config.get("implementability_gate", {})
    impl_gate_cfg = impl_gate_cfg if isinstance(impl_gate_cfg, dict) else {}
    impl_strict = bool(impl_gate_cfg.get("strict", False))
    impl = compute_unit_implementability(project_id)
    impl_summary = impl.get("summary", {}) if isinstance(impl, dict) else {}
    not_implementable = list(impl_summary.get("not_implementable", []))
    impl_warnings = implementability_gate_warnings(impl_summary, language) if not_implementable else []
    warnings = warnings + impl_warnings
    # IMP-26w: compiling can open gaps (GAP-BRIEF-PROFILE, the v2 umbrellas); count what is there now
    if gaps_path.exists():
        gaps_text = gaps_path.read_text(encoding="utf-8")
    gap_counts = count_gaps(parse_gap_rows(gaps_text))
    readiness_stage = readiness_stage_for_counts(gap_counts)
    has_blocking_gaps = bool(gap_counts.get("blocking_open", 0))
    # IMP-145: Specification Self-Correction. Before the brief phase closes,
    # re-read each confirmed criterion (closed-gap answer, verbatim) and confirm
    # the compiled brief actually carries it. A discrepancy aborts the close and
    # asks for BA intervention; the check never rewrites criterion or artifact.
    discovery = layout.artifact_path(base, "discovery_dir")
    ssc_answers = parse_gap_answers(
        read_optional(discovery / "identity_seeds.md") + "\n" + read_optional(discovery / "decisions.md")
    )
    ssc_findings = spec_self_correction_findings(brief_text, ssc_answers)
    result = {
        "project_id": project_id,
        "project_brief": str(brief_path),
        "path": str(brief_path),
        "brief_section_readiness": readiness,
        "warnings": warnings,
        "brief_gate": {"threshold": threshold, "strict": strict, "below_threshold": below},
        "implementability": impl_summary,
        "implementability_gate": {"strict": impl_strict, "not_implementable_units": not_implementable},
        "self_correction": {"findings": ssc_findings, "criteria_checked": len(ssc_answers)},
    }
    if ssc_findings and not has_blocking_gaps:
        # Only the actual phase close (the advance to READY_FOR_SPECS) is
        # guarded; while blocking gaps keep the phase open, findings are
        # reported but the normal blocked stage is preserved.
        update_state(project_id, phase="brief_self_correction_failed", readiness_stage="SELF_CORRECTION_FAILED")
        result["blocked"] = True
        return result
    if strict and below:
        update_state(project_id, phase="brief_below_threshold", readiness_stage="BRIEF_BELOW_THRESHOLD")
        result["blocked"] = True
        return result
    if impl_strict and not_implementable:
        update_state(project_id, phase="units_not_implementable", readiness_stage="UNITS_NOT_IMPLEMENTABLE")
        result["blocked"] = True
        return result
    update_state(
        project_id,
        phase="brief_completed",
        readiness_stage=readiness_stage if has_blocking_gaps else "READY_FOR_SPECS",
        gap_counts=gap_counts,
    )
    result["blocked"] = False
    return result


def spec_self_correction_findings(brief_text: str, gap_answers: dict[str, dict[str, str]]) -> list[str]:
    """IMP-145 Specification Self-Correction at the brief phase close.

    Re-reads each confirmed criterion (a closed gap's verbatim answer) that is
    routed to a brief narrative section and confirms the compiled brief carries
    both the gap id and the verbatim statement. Answers whose gap has no brief
    section route are consumed by other artifacts and are out of scope. Any
    discrepancy is a hard faithfulness failure: the brief silently dropped
    confirmed scope, so the phase close must abort instead of self-adjusting.
    """

    if parse_brief(brief_text).version == 2:  # IMP-253b: in-place rewrite, checked per place
        from .compilers.brief_v2 import v2_self_correction_findings

        return v2_self_correction_findings(brief_text, gap_answers)
    findings: list[str] = []
    normalized_brief = " ".join(brief_text.split())
    for gap_id, payload in gap_answers.items():
        if brief_section_for_gap(gap_id) is None:
            continue
        statement = " ".join(str(payload.get("statement", "")).split())
        if not statement:
            continue
        if gap_id not in brief_text or statement not in normalized_brief:
            findings.append(
                f"Self-correction: confirmed answer for `{gap_id}` is not carried by the brief "
                f'(criterion: "{statement[:160]}").'
            )
    return findings


def parse_blocking_gaps(text: str, blocking_severities: set[str]) -> list[str]:
    severities = {str(severity).strip().lower() for severity in blocking_severities}
    return [
        str(gap.get("id", "")).strip("`")
        for gap in parse_gap_table(text, include_legacy=True)
        if is_blocking(gap, severities)
    ]


def materialize_project_brief(project_id: str, req_text: str, gaps_text: str) -> Path:
    base = workspace_path(project_id)
    discovery = layout.artifact_path(base, "discovery_dir")
    brief_path = layout.artifact_path(base, "brief")
    seeds_text = read_optional(discovery / "identity_seeds.md")
    decisions_text = read_optional(discovery / "decisions.md")
    lens_review_text = read_optional(discovery / "lens_review.md")
    assumptions_text = read_optional(discovery / "assumptions.md")
    # IMP-024: compile sections 1-6 from real evidence (raw client input plus
    # confirmed answers of closed gaps) instead of leaving template TBDs.
    raw_text = raw_input_text(base)
    gap_answers = parse_gap_answers(seeds_text + "\n" + decisions_text)
    state = read_json(state_path(project_id), {})
    language = state.get("project_language") if state.get("project_language") in {"es", "en"} else "en"
    # IMP-253a: `/brief --brief-version 2` opts the project into the v2 compiler.
    # Without a confirmed profile and genesis it opens GAP-BRIEF-PROFILE and the
    # v1 path goes on. IMP-254: the v1 compiler never overwrites a v2 brief.
    from .compilers.brief_v2 import compile_v2_if_opted_in

    compiled_v2 = compile_v2_if_opted_in(project_id, language)
    existing_model = load_brief_model(brief_path)
    if not compiled_v2 and (existing_model is None or existing_model.version != 2):
        write_text(brief_path, render_project_brief(
                project_id, req_text, gaps_text, seeds_text, decisions_text, lens_review_text,
                raw_text=raw_text, gap_answers=gap_answers, language=language,
                assumptions_text=assumptions_text,
            ))

    existing = nodes_by_type(project_id, "project_brief")
    if existing:
        brief_id = existing[0]["id"]
    else:
        brief_id = add_node(project_id, "REQ", "project_brief", brief_path, "Mature project brief", domain="product")
        for req in nodes_by_type(project_id, "requirement"):
            add_edge(project_id, req["id"], brief_id, "crystallizes")
        for seed in nodes_by_type(project_id, "identity_seed_bank"):
            add_edge(project_id, seed["id"], brief_id, "grounds")
        for review in nodes_by_type(project_id, "lens_review"):
            add_edge(project_id, review["id"], brief_id, "informs")

    shared_broker(project_id).index_artifact(
        brief_id,
        "project_brief",
        brief_path,
        brief_path.read_text(encoding="utf-8"),
        trace_ids=[brief_id],
    )
    state = read_json(state_path(project_id), {})
    artifacts = dict(state.get("artifacts", {}))
    artifacts["project_brief"] = str(brief_path.as_posix())
    update_state(project_id, artifacts=artifacts)
    return brief_path


def read_optional(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


# --- IMP-024: brief compiler helpers ------------------------------------------
#
# The brief's narrative sections (1-6) are compiled from real evidence with a
# citation, never left as generic TBD. Evidence sources, in priority order:
# confirmed answers of closed gaps (routed by brief_section_for_gap), then the
# raw client input (objective, actors, scope, as-is/to-be, metric signals). A
# section with no anchor evidence renders an explicit [PENDING INPUT] pointing to
# the gap that tracks it (sections 4-6 at discovery time). No invented text: a
# claim is either backed by a quoted evidence sentence + path, or it is pending.

PENDING_INPUT = "[PENDING INPUT]"

_OBJECTIVE_CUES = ("the goal", "goal is", "objetivo", "objective", "aim to", "purpose", "so that", "in order to")
_ASIS_CUES = ("today", "currently", "right now", "hoy", "actualmente", "proceso actual", "by hand", "a mano", "manual")
_OUT_SCOPE_CUES = ("out of scope", "out-of-scope", "fuera de alcance")
_IN_SCOPE_CUES = ("in scope", "scope:", "scope is", "alcance")


def _first_sentence_with(sentences: list[str], cues: tuple[str, ...]) -> str:
    for sentence in sentences:
        lowered = sentence.lower()
        if any(cue in lowered for cue in cues):
            return sentence
    return ""


def _sources_folder() -> str:
    return layout.rel("sources_root")


def _cite(sentence: str, language: str) -> str:
    label = "fuente" if language == "es" else "source"
    return f'"{sentence}" _({label}: `{_sources_folder()}/`)_'


def _initiative_name(raw_text: str) -> str:
    prefixes = ("client request:", "pedido del cliente:", "client req:", "requerimiento:")
    for line in raw_text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            name = line.lstrip("# ").strip()
            low = name.lower()
            for pre in prefixes:
                if low.startswith(pre):
                    return name[len(pre):].strip()
            return name
    return ""


def _gap_answer_block(gap_answers: dict[str, dict[str, str]], section: str, language: str) -> str:
    """Render confirmed gap answers routed to a brief section, or '' if none."""
    lines = []
    for gap_id, payload in gap_answers.items():
        if brief_section_for_gap(gap_id) == section:
            src = payload.get("source", "")
            tag = f" _(`{gap_id}` / `{src}`)_" if src else f" _(`{gap_id}`)_"
            lines.append(f"- {payload['statement']}{tag}")
    return "\n".join(lines)


def _assumption_block(project_id: str, section: str, language: str) -> str:
    from .assumptions import assumptions_by_brief_section, render_assumption_bullets

    return render_assumption_bullets(assumptions_by_brief_section(project_id).get(section, []), language)


def _pending(section_gap: str, language: str) -> str:
    if language == "es":
        return f"- {PENDING_INPUT}: sin evidencia en el input; se rastrea en `{section_gap}`. Aportar en el context pack del dominio."
    return f"- {PENDING_INPUT}: no evidence in client input yet; tracked by `{section_gap}`. Provide via the domain context pack."


def compile_brief_sections(
    raw_text: str,
    gap_answers: dict[str, dict[str, str]],
    req_text: str,
    language: str,
    project_id: str = "",
) -> dict[str, str]:
    """Compile narrative sections 1-6 from evidence. Returns rendered blocks."""
    es = language == "es"
    sentences = split_evidence_sentences(raw_text)
    name = _initiative_name(raw_text)
    objective = _first_sentence_with(sentences, _OBJECTIVE_CUES)
    personas = extract_personas(raw_text)
    functionals = extract_functional_signals(raw_text)
    metrics = extract_metric_signals(raw_text)
    asis = _first_sentence_with(sentences, _ASIS_CUES)
    in_scope = ""
    out_scope = ""
    for sentence in sentences:
        low = sentence.lower()
        if not out_scope and any(c in low for c in _OUT_SCOPE_CUES):
            out_scope = sentence
        elif not in_scope and any(c in low for c in _IN_SCOPE_CUES):
            in_scope = sentence

    blocks: dict[str, str] = {}

    # --- Section 1: Identidad y Valor ---
    name_line = (
        (f"Iniciativa: {name}" if es else f"Initiative: {name}") + f" _({'fuente' if es else 'source'}: `{_sources_folder()}/`)_"
        if name else (f"Iniciativa: {primary_requirement(req_text)}" if es else f"Initiative: {primary_requirement(req_text)}")
    )
    pain_line = primary_requirement(req_text)
    s1_answers = _gap_answer_block(gap_answers, "1", language)
    if objective:
        outcome_line = (f"- Resultado esperado: {_cite(objective, language)}" if es
                        else f"- Expected outcome: {_cite(objective, language)}")
    elif s1_answers:
        outcome_line = s1_answers
    else:
        outcome_line = _pending("GAP-OBJECTIVE", language)
    if metrics:
        m = metrics[0]
        metric_line = (f"- Métrica: `{m['metric']}` — {_cite(m['evidence'], language)}" if es
                       else f"- Metric: `{m['metric']}` — {_cite(m['evidence'], language)}")
    else:
        metric_line = ("- Métrica: aún no cuantificada; baseline, fuente y target se rastrean en `GAP-METRIC-SOURCE`."
                       if es else
                       "- Metric: not yet quantified; baseline, source, and target tracked by `GAP-METRIC-SOURCE`.")
    blocks["1"] = f"{name_line}\n\n{('Dolor principal' if es else 'Main pain')}:\n{pain_line}\n\n{('Resultado y métricas' if es else 'Outcome and metrics')}:\n{outcome_line}\n{metric_line}"

    # --- Section 2: Lente de Negocio: Actores y Necesidades ---
    s2_answers = _gap_answer_block(gap_answers, "2", language)
    if personas:
        actor_lines = "\n".join(f"- {p['evidence']} _({'fuente' if es else 'source'}: `{_sources_folder()}/`)_" for p in personas)
    elif s2_answers:
        actor_lines = s2_answers
    else:
        actor_lines = _pending("GAP-USERS", language)
    blocks["2"] = actor_lines

    # --- Section 3: Lente de Producto: Proceso y Journey ---
    s3_answers = _gap_answer_block(gap_answers, "3", language)
    if asis:
        asis_line = (f"- Situación actual (as-is): {_cite(asis, language)}" if es
                     else f"- Current state (as-is): {_cite(asis, language)}")
    else:
        asis_line = ("- Situación actual (as-is): no descrita en el input; se rastrea en `GAP-PRODUCT-ASIS-TOBE`."
                     if es else
                     "- Current state (as-is): not described in client input; tracked by `GAP-PRODUCT-ASIS-TOBE`.")
    if functionals:
        tobe_line = (("- Proceso objetivo (to-be):\n" if es else "- Target process (to-be):\n")
                     + "\n".join(f"  - {f['statement']} _({'fuente' if es else 'source'}: `{_sources_folder()}/`)_" for f in functionals[:3]))
    elif s3_answers:
        tobe_line = s3_answers
    else:
        tobe_line = ("- Proceso objetivo (to-be): se rastrea en `GAP-PRODUCT-ASIS-TOBE`." if es
                     else "- Target process (to-be): tracked by `GAP-PRODUCT-ASIS-TOBE`.")
    scope_in = (f"- In scope: {_cite(in_scope, language)}" if in_scope
                else ("- In scope: se rastrea en `GAP-SCOPE`." if es else "- In scope: tracked by `GAP-SCOPE`."))
    scope_out = (f"- Out of scope: {_cite(out_scope, language)}" if out_scope
                 else ("- Out of scope: se rastrea en `GAP-SCOPE`." if es else "- Out of scope: tracked by `GAP-SCOPE`."))
    blocks["3"] = f"{asis_line}\n{tobe_line}\n{scope_in}\n{scope_out}"

    # IMP-145: a confirmed closed-gap answer is stronger evidence than a signal
    # heuristically extracted from raw input, so sections 1-3 must always carry
    # their routed answers. Raw-derived narrative stays; missing answer bullets
    # are appended instead of being silently replaced by extraction output.
    for section in ("1", "2", "3"):
        answers_block = _gap_answer_block(gap_answers, section, language)
        if not answers_block:
            continue
        missing = [line for line in answers_block.splitlines() if line not in blocks[section]]
        if missing:
            blocks[section] = blocks[section] + "\n" + "\n".join(missing)

    # --- Sections 4-6: populated only from confirmed gap answers; else PENDING ---
    blocks["4"] = _gap_answer_block(gap_answers, "4", language) or (project_id and _assumption_block(project_id, "4", language)) or _pending("GAP-DESIGN-FLOW", language)
    blocks["5"] = _gap_answer_block(gap_answers, "5", language) or (project_id and _assumption_block(project_id, "5", language)) or _pending("GAP-TECH-DATA-SOURCE", language)
    blocks["6"] = _gap_answer_block(gap_answers, "6", language) or (project_id and _assumption_block(project_id, "6", language)) or _pending("GAP-GOVERNANCE-CONSTRAINTS", language)
    return blocks


_BRIEF_SUBHEADINGS = {
    "es": {"non_goals": "No-Objetivos (Non-Goals)", "seeds": "Seeds Confirmadas o Pendientes", "decisions": "Decisiones",
           "assumptions": "Supuestos Gobernados", "coverage": "Cobertura Multi-Lente", "inferences": "Inferencias Controladas"},
    "en": {"non_goals": "Non-Goals", "seeds": "Confirmed or Pending Seeds", "decisions": "Decisions",
           "assumptions": "Governed Assumptions", "coverage": "Multi-Lens Coverage", "inferences": "Controlled Inferences"},
}


def render_project_brief(
    project_id: str,
    req_text: str,
    gaps_text: str,
    seeds_text: str,
    decisions_text: str,
    lens_review_text: str,
    raw_text: str = "",
    gap_answers: dict[str, dict[str, str]] | None = None,
    language: str = "en",
    assumptions_text: str = "",
) -> str:
    open_gaps = summarize_open_gaps(gaps_text)
    seeds = summarize_table_artifact(seeds_text, "Seed ID", max_rows=10)
    decisions = summarize_table_artifact(decisions_text, "Decision ID", max_rows=8)
    coverage = summarize_table_artifact(lens_review_text, "Lens", max_rows=6)
    sec = compile_brief_sections(raw_text, gap_answers or {}, req_text, language, project_id=project_id)
    assumptions = summarize_table_artifact(assumptions_text, "Assumption ID", max_rows=8)
    non_goals = render_non_goals_block(parse_non_goals(decisions_text), language)
    h = BRIEF_SECTION_HEADINGS["en" if language == "en" else "es"]
    sub = _BRIEF_SUBHEADINGS["en" if language == "en" else "es"]
    return f"""# Project Brief - {project_id}

This brief is the mature discovery output. It reflects iterated requirement evidence and is the source handoff for PRD, specs, backlog, acceptance criteria, and tests.

Depth principle: the brief should be complete enough to guide domain work without becoming the domain deliverable itself. Design, Technology, and Quality may deepen the analysis later in dedicated context packs.

## 1. {h['1']}

{sec['1']}

## 2. {h['2']}

{sec['2']}

## 3. {h['3']}

{sec['3']}

### {sub['non_goals']}

{non_goals}

## 4. {h['4']}

{sec['4']}

Sweet spot: identify affected journeys, screens, decisions, states, and UX constraints; detailed prototypes and final interaction specs belong in the design context pack.

## 5. {h['5']}

{sec['5']}

Data and contract depth: include key entities, critical fields, and contract direction only when needed; exhaustive dictionaries, schemas, and sequence diagrams belong in the technology context pack.

## 6. {h['6']}

{sec['6']}

Auditability and traceability expectations: all downstream artifacts must cite this brief and raw evidence.

## 7. {h['7']}

### {sub['seeds']}

{seeds}

### {sub['decisions']}

{decisions}

### {sub['assumptions']}

{assumptions}

### {sub['coverage']}

{coverage}

### {sub['inferences']}

- Any inference must name the source signal and the risk if wrong.
- Inferences cannot close critical or high gaps without client/domain confirmation.

## 8. {h['8']}

{open_gaps}

## 9. {h['9']}

- PRD can expand this brief only from confirmed seeds, decisions, context folders, and traceable source material.
- Specs must preserve system boundaries, data ownership, UX states, NFRs, and acceptance strategy.
- Backlog must be dev-ready, testable, vertically sliced, and linked to requirement, brief, PRD, acceptance criteria, tests, and changes.
- Backlog slicing must not split below the value boundary. A small story must remain meaningful, testable, and useful by itself.
- Cross-cutting enablers are implementation work, frontend/backend/architecture, that must be built in advance to support confirmed functionality across stories, epics, FRs, or implementation surfaces.
- A valid enabler names the capability boundary it supports, why it must be built earlier, which risk/dependency it reduces, and what objective evidence proves completion.
- Generic setup, environment availability, broad infrastructure hardening, or statements such as "make an internal tool accessible" are operational preconditions or external tasks unless tied to confirmed project functionality and implementation evidence.

### Backlog Readiness Signals

| Signal | Expected Evidence | If Missing |
| --- | --- | --- |
| First value slice | The smallest observable increment that validates user/business value. | Open `GAP-BACKLOG-SLICING-READINESS`. |
| Slice boundaries | Paths, variants, rule deferral, and the point where smaller splits stop producing value. | Open `GAP-BACKLOG-SLICING-READINESS`. |
| Cross-cutting enablers | Frontend/backend/architecture work from SAD, as-is/to-be architecture, design prototypes, or specs that must be built in advance to support confirmed functionality. | Open `GAP-BACKLOG-ENABLERS`. |
| Preconditions vs backlog | Operational setup that must exist but should not become a loose backlog item. | Keep as dependency/precondition, not a user story. |

## 10. PRD Coverage Readiness

| PRD Section | Required Discovery Signal | Evidence Source | If Missing |
| --- | --- | --- | --- |
| Personas | Primary/secondary personas, goals, pains, proficiency, usage frequency, impacted teams. | `{layout.rel('identity_seeds')}`, `{layout.rel('raw_business_context')}/` | Open `GAP-PRD-PERSONA-DETAIL`. |
| Functional Requirements | Source-backed FRs, priority, and acceptance criteria per FR. | `{layout.rel('requirements')}`, `{layout.rel('lens_review')}`, quality context | Open `GAP-PRD-FR-AC`. |
| NFRs and KPIs | Security, privacy, reliability, auditability, compatibility, targets, measurement method, timeframe. | `{layout.rel('raw_quality_context')}/`, governance notes, decisions | Open `GAP-PRD-NFR-KPI`. |
| JTBD Traceability | Core, secondary, emotional/social jobs mapped to FRs. | `{layout.rel('discovery_log')}`, `identity_seeds.md` | Keep traceability gap visible. |
| Execution Plan | Dependencies, owners, MVP, nice-to-haves, roadmap, rollout constraints. | `{layout.rel('raw_business_context')}/`, `{layout.rel('domain_updates_dir')}/` | Open `GAP-PRD-DEPENDENCIES-ROADMAP`. |
| Governance | Mandatory constraints, glossary, pending inputs, decisions, assumptions, audit trail. | `{layout.rel('decisions')}`, `gaps.md`, context folders | Open `GAP-PRD-GLOSSARY-GOVERNANCE`. |

PRD generation must retrieve focused context for each row instead of rereading the full workspace. Any section that lacks enough evidence should be explicit as `[PENDING INPUT]`, not invented.

## 11. Domain Context Pack Requests

| Domain | Minimum Brief Signal | Expected Deepening Outside This Brief |
| --- | --- | --- |
| Design | Affected users, journeys, screens, states, copy constraints, and visual evidence references. | User flows, prototypes, accessibility notes, interaction specs, and visual QA criteria. |
| Technology | Systems, endpoint/event inventory, create/modify/reuse decision, ownership, source of truth, constraints, and risks. | Architecture diagrams, sequence diagrams, contracts, schemas, data dictionaries, deployment concerns, and NFR implementation detail. |
| Frontend | Affected surfaces, roles, states, validations, copy, analytics, and compatibility constraints. | Component mapping, API binding detail, state management, error handling implementation, and UI test plan. |
| Backend | Capabilities, integrations, rules, persistence/source-of-truth needs, security, observability, and failure behavior. | Service design, database/schema changes, API contracts, orchestration detail, and integration test strategy. |
| Quality | Acceptance strategy, critical paths, edge cases, risk areas, test data needs, and trace expectations. | Test cases, automation approach, regression suite, coverage map, and evidence requirements. |
"""


def primary_requirement(req_text: str) -> str:
    for line in req_text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and not stripped.startswith("- Source:") and not stripped.startswith("- Status:"):
            return stripped
    return "TBD from source requirement."


def summarize_open_gaps(gaps_text: str) -> str:
    rows = []
    for line in gaps_text.splitlines():
        parsed_rows = parse_table_rows(line, strip_code_ticks=False)
        cells = parsed_rows[0] if parsed_rows else []
        if not cells or not cells[0].startswith("GAP-"):
            continue
        if len(cells) >= 6 and cells[3].upper() in {"OPEN", "PARTIALLY_CLOSED", "ANSWERED"}:
            rows.append(f"- `{cells[0]}` ({cells[1]}, {cells[2]}): {cells[5]}")
    return "\n".join(rows) if rows else "- No open blocking gaps detected at maturity evaluation time."


def summarize_table_artifact(text: str, first_header: str, max_rows: int) -> str:
    rows = []
    capture = False
    for line in text.splitlines():
        if line.startswith("|") and first_header in line:
            capture = True
            rows.append(line)
            continue
        if capture and line.startswith("| ---"):
            rows.append(line)
            continue
        if capture and line.startswith("|"):
            rows.append(line)
            if len(rows) >= max_rows + 2:
                break
        elif capture and rows:
            break
    return "\n".join(rows) if rows else "- No structured evidence found yet."


def render_report(project_id: str, readiness: str, blocking_gaps: list[str], project_brief: Path | None) -> str:
    gaps = ", ".join(f"`{gap}`" for gap in blocking_gaps) or "None"
    from .core.paths import workspace_citation

    brief_line = f"- Project brief: `{workspace_citation(project_id, project_brief)}`" if project_brief else "- Project brief: not generated while maturity is blocked."
    return f"""# Requirement Maturity Report - {project_id}

- Readiness: `{readiness}`
- Blocking gaps: {gaps}
{brief_line}

## Domain Readiness

| Domain | Status |
| --- | --- |
| product | {'READY' if readiness != 'BLOCKED' else 'BLOCKED'} |
| functional | {'READY' if readiness != 'BLOCKED' else 'BLOCKED'} |
| quality | {'READY' if readiness != 'BLOCKED' else 'BLOCKED'} |

## Verdict

{'The requirement can move into specs and backlog generation.' if readiness != 'BLOCKED' else 'Resolve blocking gaps before generating specs or backlog.'}
"""
