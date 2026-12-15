from __future__ import annotations

from .errors import GateRefusal, InputError  # IMP-302: typed errors

import re
import shutil
from pathlib import Path

from . import rule_twins
from .change_requirements import known_change_ids, next_ears_index
from .coverage_question import (
    PREFIX as COVERAGE_PREFIX, apply_answers, coverage_note, flat_statement, move_conflicts, opened_since, recount, screen_overlap, screen_rows, snapshot,
)
from .ears import classify_ears
from .gaps import ASSUMED_CLOSURE, change_elicitation_path, CHANGE_CLOSURE_REASONS, PRE_DECIDED, gap_option_labels, option_markers, CLOSURE_CITES, CLOSURE_REASONS, DECISION_KIND, NON_GOAL_KIND, REOPEN_FALSE_PREMISE, brief_section_for_gap, count_gaps, parse_gap_responses, parse_gap_rows, prd_section_for_gap, readiness_stage_after_gap_change, render_gaps
from .knowledge.metabolism import metabolize_knowledge
from .memory import ContextBroker, reindex_workspace
from .secrets_scan import sanitize_text
from .source_conflicts import UNVALIDATED_SOURCE_NOTE, closing_block_note, unvalidated_trigger
from .sources import in_sources, mark_source_processed, open_source_row, open_staged_row, settle_answer_rerun, source_row, stage_in_place
from .core import layout
from .core.graph import add_edge, add_node, add_run_node, load_graph, save_graph
from .core.io import append_text, copy_file, write_text
from .core.markdown import split_table_row, table_cell
from .core.text import project_language, unique_path
from .ids import EVENT_PREFIX
from .workspace import read_json, read_state, state_path, update_state, utc_now, workspace_path
from .core.time import utc_now_ns

# IMP-250b: the note on a confirmed answer that came from an example file.
EXAMPLE_SOURCE_NOTE = "example-source: an example never closes a rule; confirm it from a governing source"
CONFIRMED_STATUSES = {"confirmado", "confirmed", "no aplica", "not applicable", "n/a", "na"}
# IMP-185: the out-of-scope/not-applicable subset of confirmed closures. A gap
# closed with one of these is a governed Non-Goal (scope exclusion), not a
# positive answer.
NOT_APPLICABLE_STATUSES = {"no aplica", "not applicable", "n/a", "na"}
PENDING_STATUSES = {"pendiente", "pending", "en revision", "en revisión", "to confirm", "tbd"}
VAGUE_ANSWERS = {"tbd", "n/a", "na", "?", "no se", "no sé", "no sabemos", "depende", "to be defined", "pendiente", "lo vemos", "veremos"}
DOMAIN_SOURCE_TOKENS = {
    "architecture", "arquitectura", "backend", "delivery", "design", "diseño",
    "engineering", "frontend", "platform", "quality", "qa", "security",
    "seguridad", "technology", "tecnologia", "tecnología", "tech",
}
INFERENCE_SOURCE_TOKENS = {"agent", "analysis", "analisis", "análisis", "inference", "inferencia", "sentinel"}
# IMP-408: who is an agent (never the decision owner) and what a decision without a named BA is called.
AGENT_OWNER_TOKENS = INFERENCE_SOURCE_TOKENS | {"claude", "codex", "asistente", "assistant"}
UNNAMED_BA = {"es": "BA (sin nombre)", "en": "BA (unnamed)"}
# IMP-408: fields that belong at the same level as `Estado de decisión`, never under it.
MISPLACED_LABELS = ("Borde", "Border", "Opción", "Opcion", "Option", "Delta", "Superficie", "Surface", "Afecta", "Affects",
                    "Motivo de cierre", "Closure reason", "Redactado por", "Drafted by")
EARS_ELIGIBLE_GAP_IDS = {"GAP-ACCEPTANCE", "GAP-BUSINESS-RULES", "GAP-PRD-FR-AC"}
EARS_ELIGIBLE_NOTE = "EARS-eligible, not normalized: confirmed prose answer needs BA-approved EARS rewrite"


def is_substantive_answer(answer: str) -> bool:
    """An answer is substantive when it carries usable content, not a deferral."""
    normalized = re.sub(r"\s+", " ", answer.strip().lower()).strip(".")
    if not normalized or normalized in VAGUE_ANSWERS:
        return False
    return len(normalized) >= 15


def is_ears_eligible_gap(gap_id: str) -> bool:
    return gap_id in EARS_ELIGIBLE_GAP_IDS


def saved_response_files(base: Path) -> list[str]:
    """IMP-320: the answer files /resolve-gaps kept, so a replaced requirement can re-apply them.

    D-31: only the project's answers. Sentinel's own reports (`*_gap_resolution_report.md`) and the responses a
    change keeps (`state.changes[*].responses`) share the folder but are not answers to re-apply to the project."""
    folder = layout.artifact_path(base, "answers_dir")
    if not folder.is_dir():
        return []
    changes = read_json(layout.artifact_path(base, "state"), {}).get("changes", {})
    of_changes = {str(item) for entry in changes.values() if isinstance(entry, dict) for item in entry.get("responses", [])}
    return sorted(path.as_posix() for path in folder.iterdir()
                  if path.is_file() and not path.name.endswith("_gap_resolution_report.md")
                  and path.relative_to(base).as_posix() not in of_changes)


UNKNOWN_GAP_ID = {
    "es": "{gap_id}: no está en gaps.md, así que su respuesta no se aplicó; revisa el id.",
    "en": "{gap_id}: not in gaps.md, so its answer was not applied; check the id.",
}
FEEDBACK_GAP_ID = {  # D-23: a GAP-FEEDBACK-nnn is opened by /implementation-feedback and answered there
    "es": "{gap_id}: es una pregunta de feedback de implementación: se responde con /implementation-feedback {project_id} --source FILE.",
    "en": "{gap_id}: this is an implementation-feedback question: answer it with /implementation-feedback {project_id} --source FILE.",
}


def unknown_gap_id_finding(project_id: str, gap_id: str, language: str) -> str:
    table = FEEDBACK_GAP_ID if gap_id.startswith("GAP-FEEDBACK-") else UNKNOWN_GAP_ID
    return table["es" if language == "es" else "en"].format(gap_id=gap_id, project_id=project_id)


def _stage_answers(project_id: str, base: Path, source: Path, text: str, redacted: int,
                   change_id: str | None) -> dict[str, object]:
    """Where an answers file is registered: in place under `1_sources/`, the file already registered for the same
    content, or one copy (redacted text when it had secrets) in the answers folder of the project or of the change."""
    from .sources import _inside, _registered_file, file_hash

    existing = _registered_file(project_id, source, change_id)
    if existing is not None:
        return {"target": existing, "in_place": False, "copied": False}
    if _inside(source, base):  # spec §3.5: answered inside the workspace (2_work/): a dated snapshot is the source
        target = snapshot_answers(project_id, source, change_id, text=text if redacted else None)
        return {"target": target, "in_place": False, "copied": True, "snapshot": True, "origin_hash": file_hash(source)}
    target = unique_path(layout.sources_dir(base, "answers", change_id) / f"{source.stem}.md")
    if redacted:
        write_text(target, text)
    else:
        copy_file(source, target)
    return {"target": target, "in_place": False, "copied": True, "origin_hash": file_hash(source)}


def snapshot_answers(project_id: str, source: Path, change_id: str | None, *, text: str | None = None) -> Path:
    """Spec §3.5: the BA answered in `2_work/` (gaps.md, the interview script): a dated copy goes to `1_sources/answers/`
    (the change's own with `change_id`) as `<YYYY-MM-DD>-<stem>.md` (a free name) and is the registered source; the
    working file itself is never a row. `text` is the redacted content when the answers carried secrets."""
    from datetime import datetime

    day = datetime.now().strftime("%Y-%m-%d")  # the BA's local date, the one they answered on
    folder = layout.sources_dir(workspace_path(project_id), "answers", change_id)
    target = unique_path(folder / f"{day}-{source.stem}.md")
    if text is None:
        copy_file(source, target)
    else:
        write_text(target, text)
    return target


def resolve_gaps(project_id: str, source: Path, change_id: str | None = None) -> dict[str, object]:
    from .changes import without_border_block

    base = workspace_path(project_id)
    if not base.exists():
        raise GateRefusal(f"Workspace not found: {project_id}")
    if change_id:
        # IMP-382: a change keeps its own gaps; an unknown change is refused before anything is written.
        from .changes import change_gaps_path, get_change

        get_change(project_id, change_id)
        gaps_path = change_gaps_path(base, change_id)
        if not gaps_path.exists():
            raise GateRefusal(f"{change_id} has no gaps file yet.", next_step=f"Run /gaps {project_id} --change {change_id}.")
    else:
        gaps_path = layout.artifact_path(base, "gaps")
        if not gaps_path.exists():
            raise GateRefusal(f"Cannot resolve gaps before /ingest creates {layout.rel('gaps')}.")

    # IMP-322: utf-8-sig, so a file saved with a BOM keeps its first `### GAP-` answer.
    # IMP-323: read before anything is written, so an unreadable file leaves no copy behind.
    try:
        text = source.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise InputError(f"{source.name} is not UTF-8 text.", next_step="Save it as UTF-8 and run /resolve-gaps again.") from None
    baseline_errors: dict[str, str | None] = {}
    scope_border: list[dict[str, str]] | None = None
    if change_id:
        # IMP-382: validate the border before the first write; an invalid one rejects the whole file.
        # IMP-384: every by_baseline citation is checked first (a finding, never an exception), so the dry run
        # sees a GAP-SCOPE closed by by_baseline as closed and validates its border too.
        baseline_errors = _check_baseline_citations(base, project_id, change_id, text)
        from .changes import change_language

        scope_border = _validate_change_border(
            gaps_path, text, baseline_errors, change_language(project_id, get_change(project_id, change_id), text)
        )
    # IMP-336: the same redaction as /ingest and /sync before the answers are stored or parsed.
    # H29a (spec §3.2, §3.3): an answers file in `1_sources/` is registered in place (redacted there when it carries
    # secrets); one from outside is copied once into `1_sources/answers/`, the change's own with --change; one answered
    # in `2_work/` becomes a dated snapshot there (§3.5).
    if in_sources(project_id, source):
        staged = stage_in_place(project_id, source)
        sanitized = staged["sanitized"]
        if sanitized.redactions:
            text = str(staged["text"]).lstrip("\ufeff")
    else:
        sanitized = sanitize_text(base, source.name, text)
        if sanitized.redactions:
            text = sanitized.text
        staged = _stage_answers(project_id, base, source, text, sanitized.redactions, change_id)
    target = Path(staged["target"])
    source_id = open_staged_row(project_id, staged, source, "gap_resolved")  # IMP-250a
    responses = parse_gap_responses(text)
    _flag_baseline(responses, baseline_errors)
    delta_findings: list[dict[str, str]] = []
    affects_findings: list[dict[str, object]] = []
    surface_findings: list[dict[str, object]] = []
    change_lang = ""
    if change_id:
        from .changes import change_language

        change_lang = change_language(project_id, get_change(project_id, change_id), text)
        delta_findings = _flag_delta(responses, change_lang)
        affects_findings = _flag_affects(project_id, change_id, responses, change_lang)
        surface_findings = _flag_surface(project_id, change_id, responses, change_lang, scope_border)
    existing = parse_gap_rows(gaps_path.read_text(encoding="utf-8"))
    known_ids = {gap["id"] for gap in existing}
    unknown_gap_ids = sorted(gap_id for gap_id in responses if gap_id not in known_ids)
    req_id = change_id or (existing[0].get("parent", "REQ-001").strip("`") if existing else "REQ-001")

    # D-40 / IMP-451: the record of a /resolve-gaps is an event (EVT-nnn), with or without `--change`; only /ingest --change numbers CHG
    record_id = add_run_node(project_id, EVENT_PREFIX, "change", target, source.stem, status="pending", domain="product")
    # IMP-250b / IMP-251: an example, an own artifact (echo) or a source that declares
    # itself not validated never closes a rule; its confirmed answers stay ANSWERED.
    # IMP-382: the border's surface names ("Guardar borrador") are not a claim that the source is a draft.
    note_text = text
    if change_id:
        # IMP-412: the wording of a `supuesto` block ("a validar") is the assumption's own, not a claim about the file
        from .change_assumptions import without_assumption_blocks

        note_text = without_assumption_blocks(without_border_block(text))
    block_note = closing_block_note(source_row(project_id, source_id), note_text)
    bridge: dict[str, object] | None = None
    if change_id and block_note in (None, UNVALIDATED_SOURCE_NOTE):
        # IMP-412: a `supuesto` answer with a local quote becomes the change's assumption; the file never rejects it
        from .change_assumptions import prepare_response_assumptions

        bridge = prepare_response_assumptions(project_id, change_id, responses, existing, target.parent, change_lang)
    prior_answers = _pending_prior_answers(base, change_id) if change_id else None
    resolution_results = apply_gap_responses(existing, responses, can_close=block_note is None, block_note=block_note,
                                              language=change_lang or project_language(project_id), prior_answers=prior_answers)
    trigger = _unvalidated_trigger_in_file(text, note_text, block_note, change_lang or project_language(project_id))
    if trigger:
        resolution_results["findings"].insert(0, str(trigger.pop("finding")))
    # IMP-322: an answer under an id that is not in gaps.md used to vanish without a word.
    unknown_language = change_lang or project_language(project_id)
    resolution_results["findings"].extend(unknown_gap_id_finding(project_id, gap_id, unknown_language) for gap_id in unknown_gap_ids)
    resolution_results["findings"].extend(repeated_section_findings(responses))
    annotate_resolution_source_types(resolution_results, source)
    language = project_language(project_id)
    if change_id:
        language = change_lang
        write_text(gaps_path, render_gaps(project_id, resolution_results["gaps"], req_id, language, change_elicitation_path(gaps_path, change_id)))
    else:
        write_text(gaps_path, render_gaps(project_id, resolution_results["gaps"], req_id, language))

    # final fix wave (M-1): a coverage answer is applied BEFORE the report and the decisions, so one that clashes with another
    # stays open (moved out of `closed`) and gets neither a confirmed decision row nor a line of "closed" in the report
    coverage_before = snapshot(project_id)
    twins_before = len(rule_twins.retired_log(project_id))
    coverage_choices: list[dict] = []
    if not change_id:
        coverage_choices = apply_answers(project_id, resolution_results["closed"])
        move_conflicts(resolution_results, coverage_choices, project_id)

    report_path = unique_path(layout.artifact_path(base, "answer_report", name=f"{(target if staged.get('snapshot') else source).stem}_gap_resolution_report.md"))
    report_path.parent.mkdir(parents=True, exist_ok=True)  # v2: Sentinel's report goes to 2_work, never beside the answers
    write_text(report_path, render_resolution_report(project_id, record_id, resolution_results))
    report_id = add_node(project_id, "DEC", "gap_resolution_report", report_path, "Gap resolution report", status="active")
    add_edge(project_id, record_id, report_id, "produces")

    if change_id:
        # IMP-382: seeds, decisions, EARS and the knowledge metabolism come in a later increment;
        # the project's gap report node is not the change's.
        finished = _finish_change_resolution(
            project_id, source, change_id, record_id, source_id, target, text, report_path, report_id,
            resolution_results, unknown_gap_ids, responses, delta_findings, language, affects_findings,
            surface_findings, trigger, bridge,
        )
        return {**finished, "redaction": staged["redaction"]} if staged.get("redaction") else finished

    gap_report_ids = [node["id"] for node in load_graph(project_id).get("nodes", []) if node.get("type") == "gap_report"]
    for gap_report_id in gap_report_ids:
        add_edge(project_id, record_id, gap_report_id, "resolves")

    seed_ids = materialize_resolution_seeds(project_id, resolution_results["closed"], record_id)
    decision_ids = materialize_resolution_decisions(project_id, resolution_results["closed"], record_id)
    for node_id in seed_ids + decision_ids:
        add_edge(project_id, record_id, node_id, "confirms")

    # IMP-026: confirmed answers already written in EARS syntax are normalized
    # into requirements.md as testable statements. Prose answers stay as prose.
    # IMP-441 (D-43): an answer A/B to a coverage question is applied first, then new rows that cover less open a question
    same_rules: list[dict[str, str]] = []
    ears_ids = materialize_ears_requirements(project_id, resolution_results["closed"], record_id, same_rules)
    screen_overlap(project_id, project_language(project_id))  # H29-07: rules a coverage answer just freed are compared too
    coverage_opened = opened_since(project_id, coverage_before)
    twins_retired = rule_twins.retired_since(project_id, twins_before)
    if coverage_opened:
        recount(project_id, resolution_results)
    for node_id in ears_ids:
        add_edge(project_id, record_id, node_id, "normalizes")

    update_gap_report_node_status(project_id, resolution_results["counts"])

    broker = ContextBroker(project_id)
    # IMP-369: a file whose answers moved no gap (every id unknown, or every answer left
    # its gap where it was) changes nothing downstream; it must not mark the brief,
    # specs and backlog stale.
    before_status = {gap["id"]: str(gap.get("status", "")).upper() for gap in existing}
    moved = any(before_status.get(gap["id"]) != str(gap.get("status", "")).upper() for gap in resolution_results["gaps"])
    # Q3: the series' own gaps (GAP-SPLIT-*) are operational: answering them is recorded and moves nothing downstream,
    # and rebuilds no brief, because the series' guard compares the brief it was confirmed on
    closed_ids = [item["id"] for item in resolution_results["closed"]]
    series_only = (bool(closed_ids) and not resolution_results["answered"] and not resolution_results["partially_closed"]
                   and all(str(i).strip("`").startswith("GAP-SPLIT-") for i in closed_ids))
    moved = moved and not series_only
    metabolism = metabolize_knowledge(
        project_id,
        record_id,
        source_text=text,
        validated_gap_ids={item["id"] for item in resolution_results["closed"]},
        broker=broker,
        record_staleness=moved,
    )
    write_text(report_path, render_resolution_report(project_id, record_id, resolution_results, metabolism))
    broker.index_artifact(record_id, "change", target, text, trace_ids=[record_id], client_source=True)
    broker.index_artifact(report_id, "gap_resolution_report", report_path, report_path.read_text(encoding="utf-8"), trace_ids=[record_id, report_id])
    reindex_workspace(project_id)
    mark_source_processed(project_id, target, "gap_resolved", record_id, source_id=source_id)
    rerun_of = settle_answer_rerun(project_id, source_id)
    mark_source_processed(project_id, report_path, "gap_resolution_report", report_id)

    update_state(
        project_id,
        phase="gaps_resolved",
        last_gap_resolution_id=report_id,
        last_change_id=record_id,
        gap_counts=resolution_results["counts"],
        readiness_stage=readiness_stage_after_gap_change(project_id, resolution_results["counts"]),
    )
    append_gap_resolution_log(project_id, record_id, report_id, resolution_results)
    # IMP-253b: in a v2 project the answers rewrite their places in the brief now
    from .compilers.brief_v2 import rewrite_after_gap_close

    brief_path = layout.artifact_path(base, "brief")
    brief_before = brief_path.read_bytes() if brief_path.exists() else b""
    brief_v2 = None if series_only else rewrite_after_gap_close(project_id, closed_ids)
    if brief_v2 and brief_path.exists() and brief_path.read_bytes() != brief_before:
        mark_downstream_of_rewritten_brief(project_id, record_id)
    result = {
        "event_id": record_id,  # D-40: the id of this /resolve-gaps event (EVT-nnn); no change was opened
        "gap_resolution_report_id": report_id,
        "path": str(report_path.as_posix()),
        **({"redaction": staged["redaction"]} if staged.get("redaction") else {}),  # spec §3.3: redacted in place
        "closed": [item["id"] for item in resolution_results["closed"]],
        "answered": [item["id"] for item in resolution_results["answered"]],
        "partially_closed": [item["id"] for item in resolution_results["partially_closed"]],
        "open": [item["id"] for item in resolution_results["open"]],
        "gap_counts": resolution_results["counts"],
        "knowledge_metabolism": metabolism,
        "closure_findings": resolution_results["findings"],
        "unknown_gap_ids": unknown_gap_ids,
        "options": closed_options(resolution_results),
        "owners": gap_owners(resolution_results),
        "unvalidated_trigger": trigger,
        "rerun_of": rerun_of,
    }
    if brief_v2:
        result["brief_v2"] = brief_v2
    if coverage_opened:
        result["coverage_questions"] = coverage_opened
    if same_rules:  # H29-07: gap-answer rules word for word an extraction row in force are not written twice
        result["rules_already_decided"] = same_rules
    if coverage_choices:
        result["coverage"] = coverage_choices
    if twins_retired:  # final fix wave: an identical twin dropped earlier shares the fate of the rule an answer retired
        result["twins_retired"] = twins_retired
    return result


def _gap_block(text: str, gap_id: str) -> str:
    pattern = re.compile(r"^###\s+(GAP-[A-Z0-9-]+).*?(?=^###\s+GAP-[A-Z0-9-]+|\Z)", re.M | re.S)
    return "\n".join(match.group(0) for match in pattern.finditer(text) if match.group(1) == gap_id)


def _flag_baseline(responses: dict[str, dict[str, str]], baseline_errors: dict[str, str | None]) -> None:
    for gap_id, error in baseline_errors.items():
        if gap_id in responses:
            responses[gap_id]["baseline_checked"] = True
            if error:
                responses[gap_id]["baseline_error"] = error


def _flag_delta(responses: dict[str, dict[str, str]], language: str) -> list[dict[str, str]]:
    """IMP-388: a confirmed EARS answer of a change needs a BA-declared Delta; without one it is not confirmed."""
    from .change_requirements import parse_delta, propose_delta

    findings: list[dict[str, str]] = []
    for gap_id, response in responses.items():
        if gap_id == "GAP-SCOPE":
            continue  # the border is exempt from Delta and from EARS rows
        answer = str(response.get("answer", "")).strip()
        if normalize_status(response.get("decision_status", "")) not in CONFIRMED_STATUSES or not is_substantive_answer(answer):
            continue
        statements = ears_statements(answer)
        if not statements or parse_delta(str(response.get("delta", ""))):
            continue
        proposed = propose_delta(statements[0][0])
        note = (f"falta un Delta válido (ADDED | MODIFIED | REMOVED | UNCHANGED); propuesta: {proposed}" if language == "es"
                else f"a valid Delta is missing (ADDED | MODIFIED | REMOVED | UNCHANGED); proposal: {proposed}")
        response["delta_error"] = note
        findings.append({"gap": gap_id, "proposed": proposed, "note": note})
    return findings


def _flag_affects(project_id: str, change_id: str, responses: dict[str, dict[str, str]], language: str) -> list[dict[str, object]]:
    """IMP-393: a confirmed MODIFIED/REMOVED EARS answer of a change names the stories it affects.

    Without stories in the backlog folder (a project not yet backlogged) the field is optional. With stories, a missing or
    unknown id keeps the answer unconfirmed; on ADDED/UNCHANGED the field is ignored with a note.
    """
    from .change_requirements import _AFFECTING_DELTAS, parse_affects, parse_delta, story_candidates, story_files

    from .core.markdown import parse_frontmatter

    known = {
        sid for sid, path in story_files(workspace_path(project_id)).items()
        if str(parse_frontmatter(path.read_text(encoding="utf-8")).get("change", "")).strip() != change_id
    }
    findings: list[dict[str, object]] = []
    for gap_id, response in responses.items():
        if gap_id == "GAP-SCOPE" or response.get("delta_error"):
            continue
        answer = str(response.get("answer", "")).strip()
        if normalize_status(response.get("decision_status", "")) not in CONFIRMED_STATUSES or not is_substantive_answer(answer):
            continue
        if not ears_statements(answer):
            continue
        delta = parse_delta(str(response.get("delta", "")))
        raw = str(response.get("affects", "")).strip()
        if delta not in _AFFECTING_DELTAS:
            if raw:
                note = (f"Afecta se ignora: el Delta es {delta}" if language == "es" else f"Affects is ignored: the Delta is {delta}")
                findings.append({"gap": gap_id, "candidates": [], "note": note})
            continue
        if not known:
            continue
        ids = parse_affects(raw)
        unknown = [item for item in (ids or []) if item not in known]
        if ids is not None and not unknown:
            continue
        candidates = story_candidates(project_id, change_id, str(response.get("evidence", "")))
        listed = ", ".join(candidates) or ("ninguna" if language == "es" else "none")
        if unknown:
            note = (f"Afecta nombra historias que no existen en {layout.rel('backlog_dir')}: {', '.join(unknown)}; candidatas: {listed}" if language == "es"
                    else f"Affects names stories missing from {layout.rel('backlog_dir')}: {', '.join(unknown)}; candidates: {listed}")
        else:
            note = (f"falta Afecta (historias US-nnn o `ninguna`) para un Delta {delta}; candidatas: {listed}" if language == "es"
                    else f"Affects is missing (US-nnn stories or `none`) for a {delta} Delta; candidates: {listed}")
        response["delta_error"] = note
        findings.append({"gap": gap_id, "candidates": candidates, "note": note})
    return findings


def _flag_surface(
    project_id: str,
    change_id: str,
    responses: dict[str, dict[str, str]],
    language: str,
    scope_border: list[dict[str, str]] | None = None,
) -> list[dict[str, object]]:
    """IMP-396: a confirmed EARS answer of a change (any Delta) names at least one valid surface of the confirmed border.

    The border is the one GAP-SCOPE closes with in this same file (`scope_border`), else the confirmed one.
    Without either (the scope round, GAP-SCOPE not closing) the check does not apply; GAP-SCOPE is exempt.
    """
    from .change_requirements import parse_surfaces, propose_surfaces
    from .changes import get_change

    change = get_change(project_id, change_id)
    if scope_border:
        border = scope_border
    else:
        border = change.get("border", []) or []
        if not change.get("border_confirmed_at") or not border:
            return []
    names = [str(item.get("name", "")) for item in border if item.get("name")]
    findings: list[dict[str, object]] = []
    for gap_id, response in responses.items():
        if gap_id == "GAP-SCOPE" or response.get("delta_error"):
            continue
        answer = str(response.get("answer", "")).strip()
        if normalize_status(response.get("decision_status", "")) not in CONFIRMED_STATUSES or not is_substantive_answer(answer):
            continue
        statements = ears_statements(answer)
        if not statements:
            continue
        valid, unknown = parse_surfaces(str(response.get("surface", "")), border)
        if valid and not unknown:
            continue
        proposed = propose_surfaces(" ".join(s for s, _ in statements), border)
        listed = "; ".join(names)
        if unknown:
            note = (f"Superficie nombra superficies que no están en el borde: {'; '.join(unknown)}; el borde: {listed}" if language == "es"
                    else f"Surface names surfaces missing from the border: {'; '.join(unknown)}; the border: {listed}")
        else:
            note = (f"falta Superficie (una o más del borde, separadas por `;`); propuesta: {'; '.join(proposed) or 'ninguna'}; el borde: {listed}"
                    if language == "es" else
                    f"Surface is missing (one or more of the border, separated by `;`); proposal: {'; '.join(proposed) or 'none'}; the border: {listed}")
        response["delta_error"] = note
        findings.append({"gap": gap_id, "proposed": proposed, "border": names, "note": note})
    return findings


def _validate_change_border(
    gaps_path: Path, text: str, baseline_errors: dict[str, str | None] | None = None, language: str = "es"
) -> list[dict[str, str]] | None:
    """IMP-382: a GAP-SCOPE answer that closes needs a valid border; checked before any write.

    Returns the border parsed from this file when GAP-SCOPE closes (IMP-396: the surface check of the same file uses it).
    """
    from .changes import parse_border

    existing = parse_gap_rows(gaps_path.read_text(encoding="utf-8"))
    dry_responses = parse_gap_responses(text)
    _flag_baseline(dry_responses, baseline_errors or {})
    dry = apply_gap_responses(existing, dry_responses)  # the same rules, writing nothing
    if any(gap["id"] == "GAP-SCOPE" for gap in dry["closed"]):
        return parse_border(_gap_block(text, "GAP-SCOPE"), "", language)
    return None


def _check_baseline_citations(base: Path, project_id: str, change_id: str, text: str) -> dict[str, str | None]:
    """IMP-384: gap id -> the finding of its by_baseline citation, or None when the citation holds."""
    from .changes import validate_baseline_citation

    errors: dict[str, str | None] = {}
    for gap_id, response in parse_gap_responses(text).items():
        if str(response.get("closure", "")).strip().strip("`").lower().replace(" ", "_") == "by_baseline":
            errors[gap_id] = validate_baseline_citation(base, project_id, change_id, str(response.get("evidence", "")))
    return errors


def _finish_change_resolution(
    project_id: str,
    source: Path,
    change_id: str,
    record_id: str,
    source_id: str,
    target: Path,
    text: str,
    report_path: Path,
    report_id: str,
    resolution_results: dict[str, object],
    unknown_gap_ids: list[str],
    responses: dict[str, dict[str, str]] | None = None,
    delta_findings: list[dict[str, str]] | None = None,
    language: str = "es",
    affects_findings: list[dict[str, object]] | None = None,
    surface_findings: list[dict[str, object]] | None = None,
    trigger: dict[str, object] | None = None,
    bridge: dict[str, object] | None = None,
) -> dict[str, object]:
    """IMP-382: the change side of /resolve-gaps: its responses, its border, its lens round."""
    from .changes import confirm_border, get_change, parse_border, regenerate_change_gaps
    from .readiness_verdict import change_next_step  # IMP-408

    base = workspace_path(project_id)
    saved = target.relative_to(base).as_posix()
    changes = {key: dict(value) for key, value in read_state(project_id).get("changes", {}).items()}
    changes[change_id]["responses"] = [*changes[change_id].get("responses", []), saved]
    update_state(project_id, changes=changes)
    scope_closed = any(gap["id"] == "GAP-SCOPE" for gap in resolution_results["closed"])
    if scope_closed:
        confirm_border(project_id, change_id, parse_border(_gap_block(text, "GAP-SCOPE"), f"{saved}#GAP-SCOPE", language))
        regenerate_change_gaps(project_id, change_id)
    else:
        changes = {key: dict(value) for key, value in read_state(project_id).get("changes", {}).items()}
        changes[change_id]["gap_counts"] = resolution_results["counts"]
        update_state(project_id, changes=changes)
    # IMP-388: confirmed EARS answers with a declared Delta become the change's REQ-EARS rows.
    from .change_requirements import reconcile_change_ears

    # IMP-412: a question closed as an assumption registers its ASM; an assumption is not a decision, so it makes no EARS row
    assumed = [gap for gap in resolution_results["closed"]
               if gap.get("closure_reason") == ASSUMED_CLOSURE and (responses or {}).get(gap["id"], {}).get("assumption_id")]
    assumed_ids = {gap["id"] for gap in assumed}
    assumptions: list[str] = []
    if bridge and assumed_ids:
        from .change_assumptions import register_change_assumptions

        mine = [row for row in bridge["rows"] if row.get("closes_gap") in assumed_ids]
        register_change_assumptions(project_id, change_id, mine, bridge["meta"])
        assumptions = [row["id"] for row in mine]
    from .delegation import record_gap_delegations

    delegated = record_gap_delegations(  # IMP-412: a closed answer that says who confirmed it, on behalf of the BA
        project_id, change_id, resolution_results["closed"], responses or {}, saved)
    decisions = [gap for gap in resolution_results["closed"] if gap["id"] not in assumed_ids]
    from .coverage_question import apply_change_answers

    # IMP-441 (D-47): an answer A/B to a coverage question of the change is applied first; then an answer that covers fewer rows asks
    coverage_choices = apply_change_answers(project_id, change_id, decisions, language)
    reconciled = reconcile_change_ears(project_id, change_id, decisions, responses or {}, language, record_id, ask=True)
    change = get_change(project_id, change_id)
    from .prior_decisions import mark_overridden

    prior_marks = mark_overridden(project_id, change_id, decisions, language)
    prior_overridden = prior_marks["overridden"]
    # IMP-450 (H28-20), H29-05: the question an answer that differs from an earlier decision opened is listed with the others
    asked_questions = [*reconciled.get("questions", []), *[q for q in prior_marks.get("questions", []) if q not in reconciled.get("questions", [])]]
    from .prior_decisions import reconcile_priors

    prior_moves = reconcile_priors(project_id, change_id)  # a prior reopened or re-answered moves its dependents
    from .decision_conflicts import refresh_decision_conflicts, supersede_and_restore

    replaced, restored = supersede_and_restore(project_id, change_id, decisions)  # IMP-412: a GAP-CHQ answer picks the governing decision
    conflicts = refresh_decision_conflicts(project_id, change_id)  # IMP-412: closed decisions that clash go back to the BA
    change = get_change(project_id, change_id)

    broker = ContextBroker(project_id)
    write_text(report_path, render_resolution_report(project_id, record_id, resolution_results))
    broker.index_artifact(record_id, "change", target, text, trace_ids=[record_id], client_source=True)
    broker.index_artifact(report_id, "gap_resolution_report", report_path, report_path.read_text(encoding="utf-8"), trace_ids=[record_id, report_id])
    reindex_workspace(project_id)
    mark_source_processed(project_id, target, "gap_resolved", record_id, source_id=source_id)
    rerun_of = settle_answer_rerun(project_id, source_id)
    mark_source_processed(project_id, report_path, "gap_resolution_report", report_id)
    from .change_coherence import refresh_coherence

    refresh_coherence(project_id, change_id)  # IMP-410: the lens view follows the answers
    return {
        "change_id": change_id,
        "event_id": record_id,  # IMP-451: the answers of a change are an event (EVT-nnn)
        "round": change.get("round"),
        "border": change.get("border", []),
        "gap_resolution_report_id": report_id,
        "path": str(report_path.as_posix()),
        "closed": [item["id"] for item in resolution_results["closed"]],
        "answered": [item["id"] for item in resolution_results["answered"]],
        "partially_closed": [item["id"] for item in resolution_results["partially_closed"]],
        "open": [item["id"] for item in resolution_results["open"]],
        "gap_counts": change.get("gap_counts"),
        "closure_findings": resolution_results["findings"],
        "unknown_gap_ids": unknown_gap_ids,
        "options": closed_options(resolution_results),
        "owners": gap_owners(resolution_results),
        "unvalidated_trigger": trigger,
        "rerun_of": rerun_of,
        "delta_findings": delta_findings or [],
        "affects_findings": affects_findings or [],
        "surface_findings": surface_findings or [],
        "ears_rows": reconciled["added"],
        "delta_updated": reconciled["delta_updated"],
        "superseded_rows": reconciled["superseded"],
        "next_step": change_next_step(project_id, change_id),
        "pre_decided": [gap["id"] for gap in resolution_results["gaps"] if str(gap.get("status", "")).strip("`").upper() == PRE_DECIDED],
        "prior_overridden": prior_overridden,
        "decision_conflicts": conflicts["opened"],
        **({"coverage_questions": asked_questions} if asked_questions else {}),
        **({"coverage": coverage_choices} if coverage_choices else {}),
        # H29-05: the `Delta: MODIFIED` rows that reach no project rule (none, or several: never guessed), for the BA to see
        **({"modified_unlinked": prior_marks["modified_unlinked"]} if prior_marks.get("modified_unlinked") else {}),
        **({"superseded": replaced} if replaced else {}),
        **({"restored": restored} if restored else {}),
        **({"conflicts_retired": conflicts["retired"]} if conflicts["retired"] else {}),
        **({"assumed": [gap["id"] for gap in assumed], "assumptions": assumptions} if assumed else {}),
        **({"delegated": delegated} if delegated else {}),
        **({"prior_reopened": prior_moves["reopened"]} if prior_moves.get("reopened") else {}),
        **({"prior_changed": prior_moves["changed"]} if prior_moves.get("changed") else {}),
    }


def _pending_prior_answers(base: Path, change_id: str) -> dict[str, str]:
    """IMP-410: the earlier answer each still-unconfirmed prefilled question carries, to tell an untouched section from an edited one."""
    from .prior_decisions import load_priors

    return {gap_id: " ".join(str(entry.get("answer", "")).split()) for gap_id, entry in load_priors(base, change_id).items()
            if not entry.get("accepted_at") and not entry.get("overridden")}


def mark_downstream_of_rewritten_brief(project_id: str, change_id: str) -> None:
    """IMP-369: the answers rewrote the brief v2, so what was generated from it is stale.

    The brief itself is fresh (this command just compiled it), so it leaves the
    marker; the PRD, specs and backlog stay until regenerated. Without a marker
    (no knowledge unit moved) /backlog used to run on specs older than the brief
    with only a foundation warning; now it refuses with "Run /specs, then /backlog."
    """
    from .health import pending_stale_artifacts
    from .knowledge.metabolism import downstream_stale_artifacts

    base = workspace_path(project_id)
    brief = layout.artifact_path(base, "brief").as_posix()
    state = read_json(state_path(project_id), {})
    marker = state.get("knowledge_staleness", {})
    marker = marker if isinstance(marker, dict) else {}
    artifacts = [str(item) for item in marker.get("downstream_artifacts", []) if item]
    if artifacts and marker.get("recorded_at") and pending_stale_artifacts(project_id):
        kept = [item for item in artifacts if Path(item).as_posix() != brief]
        if kept != artifacts:
            update_state(project_id, knowledge_staleness={**marker, "downstream_artifacts": kept})
        return
    downstream = [item for item in downstream_stale_artifacts(base) if Path(item).as_posix() != brief]
    if downstream:
        update_state(project_id, knowledge_staleness={
            "change_id": change_id,
            "impacted_knowledge_units": [],
            "downstream_artifacts": downstream,
            "recorded_at": utc_now(),
            "recorded_at_ns": utc_now_ns(),
        })


def repeated_section_findings(responses: dict[str, dict[str, str]]) -> list[str]:
    """IMP-370: say when one gap was answered in several `### GAP-X` sections."""
    findings: list[str] = []
    for gap_id, response in responses.items():
        sections = response.get("sections")
        if not sections:
            continue
        if response.get("conflicting_status"):
            findings.append(
                f"{gap_id}: answered in {sections} sections with different decision statuses "
                f"({response.get('decision_status', '')}); the answers were merged and the gap does not close. "
                "Give one decision status for the whole answer."
            )
        else:
            findings.append(f"{gap_id}: answered in {sections} sections; the answers were merged into one.")
    return findings


_TBD_IN_ANSWER = re.compile(r"(?<![\w-])(TBD|TBC|a definir|por definir|to be defined)(?![\w-])", re.I)


def normalize_option(raw: str) -> str:
    """IMP-408: `(b)`, `B - text` and `b` all read as the letter `B`."""
    match = re.match(r"^\s*\(?([A-Za-z])\)?(?=\W|$)", raw)
    return match.group(1).upper() if match else raw.strip()


def option_choice(gap_id: str, response: dict[str, str], labels: list[str], language: str) -> tuple[str, str | None]:
    """IMP-408: the option a confirmed answer chose and the note when it cannot close.

    The `Option:` field wins over the markers in the answer; without it, one marker
    is the choice and several are refused. A gap without options ignores the field.
    """
    es = language == "es"
    raw = str(response.get("option", "")).strip()
    listed = ", ".join(labels)
    if not labels:
        if raw:
            return "", "Opción se ignora: la pregunta no tiene opciones" if es else "Option is ignored: the question has no options"
        return "", None
    if raw:
        chosen = normalize_option(raw)
        others = [x for x in dict.fromkeys(re.findall(r"(?<![\w])([A-Z])(?![\w])", raw)) if x in labels and x != chosen]
        if chosen in labels and others:
            joined = ", ".join([chosen, *others])
            note = (f"`Opción: {raw}` nombra varias opciones ({joined}); elegí una sola en `Opción:` (una de {listed})" if es
                    else f"`Option: {raw}` names several options ({joined}); choose a single one in `Option:` (one of {listed})")
            return "", note
        if chosen in labels:
            return chosen, None
        note = (f"`Opción: {raw}` no es una de las opciones ({listed}); elegí una en `Opción:`" if es
                else f"`Option: {raw}` is not one of the options ({listed}); choose one in `Option:`")
        return "", note
    named = [letter for letter in option_markers(str(response.get("answer", ""))) if letter in labels]
    if len(named) > 1:
        joined = ", ".join(named)
        note = (f"la respuesta confirmada nombra varias opciones ({joined}); elegí una opción en `Opción:` (una de {listed})" if es
                else f"the confirmed answer names several options ({joined}); choose one option in `Option:` (one of {listed})")
        return "", note
    return (named[0] if named else ""), None


def _unvalidated_trigger_in_file(text: str, note_text: str, block_note: str | None, language: str) -> dict[str, object] | None:
    """IMP-408: which line of the file made it count as not validated, with the finding that says how to fix it."""
    if block_note != UNVALIDATED_SOURCE_NOTE:
        return None
    trigger = unvalidated_trigger(note_text)
    if trigger is None:
        return None
    wanted = str(trigger["text"])
    line = next((n for n, raw in enumerate(text.splitlines(), start=1) if raw.lstrip("\ufeff").strip() == wanted), int(trigger["line"]))
    term = str(trigger["term"])
    if language == "es":
        finding = (f"el archivo se declara no validado por la línea {line} («{wanted[:80]}», palabra «{term}»): sus respuestas confirmadas quedan ANSWERED. "
                   "Si ya está validado, cambiá esa línea y volvé a correr /resolve-gaps; si no, que lo ratifique el BA.")
    else:
        finding = (f"the file declares itself not validated by line {line} («{wanted[:80]}», word «{term}»): its confirmed answers stay ANSWERED. "
                   "If it is already validated, change that line and run /resolve-gaps again; if not, the BA must ratify it.")
    return {"line": line, "text": wanted, "term": term, "finding": finding}


def gap_owners(result: dict[str, object]) -> dict[str, dict[str, str]]:
    """IMP-408: who decided and who drafted, for the gaps whose answer says an agent drafted it."""
    owners: dict[str, dict[str, str]] = {}
    for key in ("closed", "answered", "partially_closed"):
        for gap in result[key]:  # type: ignore[union-attr]
            if gap.get("drafted_by"):
                owners[gap["id"]] = {"decided_by": gap.get("decided_by", ""), "drafted_by": gap["drafted_by"]}
    return owners


def misplaced_field(decision_status: str) -> str | None:
    """IMP-408: a field written as a sub-line of `Estado de decisión` (the status then reads as several lines)."""
    segments = [part.strip() for part in str(decision_status or "").split("; ")]
    if not segments or normalize_status(segments[0]) not in CONFIRMED_STATUSES | PENDING_STATUSES:
        return None
    for segment in segments[1:]:
        for label in MISPLACED_LABELS:
            if re.match(rf"{re.escape(label)}\s*:", segment, re.I):
                return label
    return None


def misplaced_note(label: str, language: str) -> str:
    if label in ("Borde", "Border"):
        return ("el bloque Borde va debajo de Respuesta, no de Estado de decisión: movelo (con sus líneas) debajo de `- Respuesta:` y volvé a correr /resolve-gaps"
                if language == "es" else
                "the `Borde:` block (the border) goes under Answer, not under Decision status: move it (with its lines) under `- Answer:` and run /resolve-gaps again")
    return (f"el campo {label} va al mismo nivel que los demás campos, no debajo de Estado de decisión" if language == "es"
            else f"the {label} field goes at the same level as the other fields, not under Decision status")


def closed_options(result: dict[str, object]) -> dict[str, str]:
    return {gap["id"]: gap["option"] for gap in result["closed"] if gap.get("option")}  # type: ignore[index,union-attr]


_EXAMPLE_EVIDENCE = re.compile(r"\b(example|ejemplo|sample data|datos de ejemplo|current practice|pr[aá]ctica actual)\b", re.I)


def closure_for(gap_id: str, response: dict[str, str], decision: str) -> tuple[str, list[str]]:
    """IMP-257: the closure reason of a confirmed answer and the findings about its citation."""

    raw = str(response.get("closure", "")).strip().strip("`").lower().replace(" ", "_")
    findings: list[str] = []
    if raw in CHANGE_CLOSURE_REASONS:
        # IMP-384: the change path checked the citation before this runs; apply_gap_responses gates it
        return raw, findings
    if raw and raw not in CLOSURE_REASONS and raw != REOPEN_FALSE_PREMISE:
        findings.append(f"{gap_id}: unknown closure reason {raw!r}; use one of {', '.join(CLOSURE_REASONS)}.")
        raw = ""
    reason = raw or ("by_removal" if decision in NOT_APPLICABLE_STATUSES else "answered")
    evidence = str(response.get("evidence", "")).strip()
    if reason != REOPEN_FALSE_PREMISE and not evidence:
        findings.append(f"{gap_id}: closed without a citation; fill 'Evidence or reference'.")
    needed = CLOSURE_CITES.get(reason)
    if needed and needed not in evidence.upper():
        findings.append(f"{gap_id}: closure '{reason}' must cite a {needed}* id.")
    return reason, findings


def closure_blocker(response: dict[str, str], reason: str) -> bool:
    """REL-061 D-3: an unknown closure reason, or by_decision without a DEC-* id, never closes the gap."""

    raw = str(response.get("closure", "")).strip().strip("`").lower().replace(" ", "_")
    if raw and raw not in CLOSURE_REASONS and raw not in CHANGE_CLOSURE_REASONS and raw != REOPEN_FALSE_PREMISE:
        return True
    return reason == "by_decision" and "DEC-" not in str(response.get("evidence", "")).upper()


def apply_gap_responses(
    gaps: list[dict[str, str]],
    responses: dict[str, dict[str, str]],
    can_close: bool = True,
    block_note: str | None = None,
    language: str = "en",
    prior_answers: dict[str, str] | None = None,
) -> dict[str, object]:
    findings: list[str] = []
    closed: list[dict[str, str]] = []
    answered: list[dict[str, str]] = []
    partially_closed: list[dict[str, str]] = []
    open_gaps: list[dict[str, str]] = []
    updated: list[dict[str, str]] = []
    for gap in gaps:
        gap = dict(gap)
        response = responses.get(gap["id"], {})
        if response.get("assumption_skip"):
            # IMP-412: a `supuesto` block that meets an assumption already decided, or a closed question, moves nothing
            findings.append(f"{gap['id']}: {response['assumption_skip']}")
            if str(gap.get("status", "")).strip("`").upper() == "OPEN":
                open_gaps.append(gap)
            updated.append(gap)
            continue
        if (response and str(gap.get("status", "")).strip("`").upper() == "CLOSED"
                and str(gap.get("closure_reason") or "").strip("`").strip().lower() == "superseded"):
            # IMP-412: a replaced decision is only changed by answering the GAP-CHQ that replaced it, never by a rerun
            chq = re.search(r"GAP-CHQ-[0-9A-F]+", str(gap.get("resolution_note", "")))
            by = chq.group(0) if chq else "GAP-CHQ"
            findings.append(f"{gap['id']} fue reemplazada por {by} — no se aplica" if language == "es"
                            else f"{gap['id']} was replaced by {by} — not applied")
            updated.append(gap)
            continue
        answer = response.get("answer", "").strip()
        decision = normalize_status(response.get("decision_status", ""))
        gap["answer"] = answer
        gap["owner"] = response.get("owner", "")
        gap["evidence"] = response.get("evidence", "")
        gap["decision_status"] = response.get("decision_status", "")
        drafted_by = str(response.get("drafted_by", "")).strip()
        unnamed = UNNAMED_BA[language if language in UNNAMED_BA else "en"]
        if drafted_by:
            # IMP-408: an agent may draft; only a named person decides
            owner_name = gap["owner"].strip()
            named = bool(owner_name) and not _mentions_any(owner_name.lower(), AGENT_OWNER_TOKENS)
            gap["drafted_by"] = drafted_by
            gap["decided_by"] = owner_name if named else unnamed
        substantive = is_substantive_answer(answer)
        if response.get("assumption_error"):
            # IMP-412: a `supuesto` without a literal local quote is not an assumption yet
            note = str(response["assumption_error"])
            findings.append(f"{gap['id']}: {note}")
            gap["status"] = "ANSWERED"
            gap["resolution_note"] = note
            answered.append(gap)
            updated.append(gap)
            continue
        if response.get("assumption_id") and substantive:
            # IMP-412: closed as an assumption to validate (not a decision); it closes even when the file is not validated
            gap["status"] = "CLOSED"
            gap["closure_reason"] = ASSUMED_CLOSURE
            gap["resolution_note"] = str(response.get("assumption_note", ""))
            closed.append(gap)
            updated.append(gap)
            continue
        confirmed = bool(answer) and decision in CONFIRMED_STATUSES and substantive
        reason, closure_findings = closure_for(gap["id"], response, decision) if confirmed or response.get("closure") else ("", [])
        if str(response.get("closure", "")).strip().lower().replace(" ", "_") == "reopened_false_premise":
            # IMP-257: the premise of an earlier closure was false; the gap reopens and keeps that closure on record
            previous = f"{gap.get('closure_reason') or 'closed'}: {gap.get('resolution_note') or ''}".strip(": ")
            gap["status"] = "OPEN"
            gap["closure_reason"] = "reopened_false_premise"
            gap["resolution_note"] = f"reopened (false premise); previous closure kept: {previous}"
            open_gaps.append(gap)
            updated.append(gap)
            continue
        if confirmed:
            choice, option_note = option_choice(gap["id"], response, gap_option_labels(gap), language)
            if option_note and gap_option_labels(gap):
                # IMP-408: a confirmed answer that names several options, or an unknown one, is not confirmed yet
                findings.append(f"{gap['id']}: {option_note}")
                gap["status"] = "ANSWERED"
                gap["resolution_note"] = option_note
                answered.append(gap)
                updated.append(gap)
                continue
            if option_note:
                findings.append(f"{gap['id']}: {option_note}")
            letters = ("A", "B", "C") if gap["id"].startswith(COVERAGE_PREFIX) and "C" in gap_option_labels(gap) else ("A", "B")
            if gap["id"].startswith(("GAP-CHQ-", COVERAGE_PREFIX)) and choice not in letters:
                # IMP-412: which decision governs is the whole answer; without a valid option the clash stays open
                # IMP-441: the same for a coverage question (does the new answer replace or complement)
                # H29-07: an overlap question also offers C (two different rules, keep both)
                note = (coverage_note(language, letters) if gap["id"].startswith(COVERAGE_PREFIX) else
                        "elegí cuál rige con «Opción: A» u «Opción: B»" if language == "es"
                        else "say which one governs with \"Option: A\" or \"Option: B\"")
                findings.append(f"{gap['id']}: {note}")
                gap["status"] = "ANSWERED"
                gap["resolution_note"] = note
                answered.append(gap)
                updated.append(gap)
                continue
            gap["option"] = choice
        if confirmed and _EXAMPLE_EVIDENCE.search(gap["evidence"]):
            # example data or the current practice never closes a gap
            gap["status"] = "ANSWERED"
            gap["resolution_note"] = EXAMPLE_SOURCE_NOTE
            answered.append(gap)
            updated.append(gap)
            continue
        if confirmed and _TBD_IN_ANSWER.search(answer):
            gap["status"] = "PARTIALLY_CLOSED"
            gap["resolution_note"] = "confirmed-tbd: the confirmed answer still says TBD; ask for the value"
            partially_closed.append(gap)
            updated.append(gap)
            continue
        if confirmed and reason == "resolved_by_inference":
            # an inference never makes a gap ready: it stays visible until someone ratifies it
            findings.extend(closure_findings)
            gap["status"] = "PARTIALLY_CLOSED"
            gap["closure_reason"] = reason
            gap["resolution_note"] = f"resolved-by-inference: {gap['evidence']}; ratify to close"
            partially_closed.append(gap)
            updated.append(gap)
            continue
        if confirmed and can_close and closure_blocker(response, reason):
            # REL-061 D-3: same path as an ambiguous decision status: partial, with the finding; the rest of the file applies
            findings.extend(closure_findings)
            gap["status"] = "PARTIALLY_CLOSED"
            if reason == "by_decision":
                gap["closure_reason"] = reason
            gap["resolution_note"] = ("el motivo de cierre no es válido: usá uno del vocabulario, o `by_decision` citando un DEC-*" if language == "es"
                                      else "closure reason not valid: use one from the vocabulary, or `by_decision` citing a DEC-* id")
            partially_closed.append(gap)
            updated.append(gap)
            continue
        if confirmed and response.get("delta_error"):
            # IMP-388: an EARS answer of a change without a declared Delta is not confirmed yet
            note = str(response["delta_error"])
            findings.append(f"{gap['id']}: {note}")
            gap["status"] = "ANSWERED"
            gap["resolution_note"] = note
            answered.append(gap)
            updated.append(gap)
            continue
        if confirmed and reason == "by_baseline":
            # IMP-384: nothing closes by itself; a confirmed answer AND a validated citation, on a change only
            if not response.get("baseline_checked"):
                note = ("by_baseline sólo vale en un cambio (--change)" if language == "es"
                        else "by_baseline only applies within a change (--change)")
            else:
                note = str(response.get("baseline_error") or "")
            if note:
                findings.append(f"{gap['id']}: {note}")
                gap["status"] = "ANSWERED"
                gap["resolution_note"] = note
                answered.append(gap)
                updated.append(gap)
                continue
        if confirmed and can_close and not (drafted_by and gap["decided_by"] == unnamed):
            findings.extend(closure_findings)
            gap["closure_reason"] = reason
        if answer and decision in CONFIRMED_STATUSES and substantive and not can_close:
            gap["status"] = "ANSWERED"
            gap["resolution_note"] = block_note or EXAMPLE_SOURCE_NOTE
            answered.append(gap)
        elif answer and decision in CONFIRMED_STATUSES and substantive and drafted_by and gap["decided_by"] == unnamed:
            # REL-061 D-4: an agent draft nobody signed is not a decision yet: it stays ANSWERED until a named owner
            note = (f"lo redactó {drafted_by} y nadie lo firmó como decisión: nombrá a quien decide en `Owner / fuente:` y volvé a correr /resolve-gaps"
                    if language == "es" else
                    f"drafted by {drafted_by} and nobody signed it as a decision: name who decides in `Owner / source:` and run /resolve-gaps again")
            findings.append(f"{gap['id']}: {note}")
            gap["status"] = "ANSWERED"
            gap["resolution_note"] = note
            answered.append(gap)
        elif answer and decision in CONFIRMED_STATUSES and substantive:
            gap["status"] = "CLOSED"
            if is_ears_eligible_gap(gap["id"]) and not classify_ears(answer):
                gap["resolution_note"] = EARS_ELIGIBLE_NOTE
            closed.append(gap)
        elif answer and decision in CONFIRMED_STATUSES:
            # Confirmed but the answer itself is vague/deferred: do not close silently.
            gap["status"] = "PARTIALLY_CLOSED"
            gap["resolution_note"] = "confirmed-but-vague: answer lacks usable content; ask for specifics"
            partially_closed.append(gap)
        elif answer and decision in PENDING_STATUSES and substantive:
            # Clear answer awaiting confirmation: visible as ANSWERED, still blocking if severe.
            gap["status"] = "ANSWERED"
            gap["resolution_note"] = "awaiting-confirmation: substantive answer, decision still pending"
            answered.append(gap)
        elif (answer and not decision and str(gap.get("status", "")).strip("`").upper() == PRE_DECIDED
              and " ".join(answer.split()) == (prior_answers or {}).get(gap["id"])):
            # IMP-410: an untouched prefilled section decides nothing: it stays pending, and says how to confirm
            findings.append(
                f"{gap['id']}: sigue pendiente de tu confirmación: «Estado de decisión: confirmado» o /gaps --change --id {gap['id']} --accept-prior; "
                "si cambió, escribí la respuesta nueva" if language == "es" else
                f"{gap['id']}: still waiting for your confirmation: \"Decision status: confirmed\" or /gaps --change --id {gap['id']} --accept-prior; "
                "if it changed, write the new answer")
            gap["answer"] = ""
            open_gaps.append(gap)
        elif answer:
            gap["status"] = "PARTIALLY_CLOSED"
            label = misplaced_field(response.get("decision_status", ""))
            if label:
                gap["resolution_note"] = misplaced_note(label, language)
                findings.append(f"{gap['id']}: {gap['resolution_note']}")
            else:
                gap["resolution_note"] = "ambiguous: answer present but no recognizable decision status"
            partially_closed.append(gap)
        else:
            gap["status"] = gap.get("status", "OPEN")
            open_gaps.append(gap)
        updated.append(gap)
    return {
        "gaps": updated,
        "closed": closed,
        "answered": answered,
        "partially_closed": partially_closed,
        "open": [gap for gap in updated if gap.get("status") == "OPEN"],
        "counts": count_gaps(updated),
        "findings": findings,
    }


def annotate_resolution_source_types(result: dict[str, object], source: Path) -> None:
    for key in ("closed", "answered", "partially_closed"):
        for gap in result.get(key, []):  # type: ignore[union-attr]
            if isinstance(gap, dict):
                gap["resolution_source_type"] = classify_resolution_source(
                    gap.get("owner", ""),
                    gap.get("evidence", ""),
                    source,
                )


def _mentions_any(text: str, tokens: set[str]) -> bool:
    # A token must start a word ("UX Designer" -> design, "QA lead" -> qa), never
    # sit inside one ("Aqua", "Fintech"). Underscores and hyphens separate words.
    return any(re.search(rf"(?<![^\W_]){re.escape(token)}", text) for token in tokens)


def classify_resolution_source(owner: str, evidence: str = "", source: Path | None = None) -> str:
    # Only the answer file's own name counts, never the folder it lives in: a
    # random temp dir such as /tmp/tmpqa3k_x9z must not turn a client into QA.
    text = f"{owner} {evidence} {source.stem if source else ''}".lower()
    if _mentions_any(text, INFERENCE_SOURCE_TOKENS):
        return "inference"
    if _mentions_any(text, DOMAIN_SOURCE_TOKENS):
        return "domain"
    return "client"


def closed_resolution_source_counts(result: dict[str, object]) -> dict[str, int]:
    counts = {"client": 0, "domain": 0, "inference": 0}
    for gap in result.get("closed", []):  # type: ignore[union-attr]
        if not isinstance(gap, dict):
            continue
        source_type = str(gap.get("resolution_source_type", "client"))
        if source_type not in counts:
            source_type = "client"
        counts[source_type] += 1
    return counts


def normalize_status(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def materialize_resolution_seeds(project_id: str, closed: list[dict[str, str]], change_id: str) -> list[str]:
    if not closed:
        return []
    path = layout.artifact_path(workspace_path(project_id), "identity_seeds")
    if not path.exists():
        write_text(path, "# Identity Seeds\n\n")
    rows = [
        "\n## Gap Resolution Seeds\n\n",
        "| Seed ID | Gap ID | Status | Statement | Source | Brief Section | PRD Section |\n",
        "| --- | --- | --- | --- | --- | --- | --- |\n",
    ]
    for index, gap in enumerate(closed, start=1):
        brief_section = brief_section_for_gap(gap["id"]) or "-"
        prd_section = prd_section_for_gap(gap["id"]) or "-"
        rows.append(
            f"| AUTO-SEED-{change_id}-{index:03d} | `{gap['id']}` | CONFIRMED | {gap['answer']} | `{change_id}` | {brief_section} | {prd_section} |\n"
        )
    append_text(path, "".join(rows))
    seed_ids = []
    for gap in closed:
        seed_id = add_node(project_id, "SEED", "identity_seed", path, f"Confirmed answer for {gap['id']}", status="confirmed", domain=gap.get("lens", "product"))
        seed_ids.append(seed_id)
    return seed_ids


DECISIONS_SECTION = "## Gap Resolution Decisions"
DECISIONS_HEADER = "| Decision ID | Gap ID | Status | Decision | Decided by | Source | Kind |"
LEGACY_DECISIONS_HEADER = "| Decision ID | Gap ID | Status | Decision | Source | Kind |"


def _upgrade_decisions_tables(text: str) -> str:
    """H29-08: a `decisions.md` written before the `Decided by` column gets the column, empty, in every table it has."""
    lines = text.split("\n")
    upgrading = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped == LEGACY_DECISIONS_HEADER:
            lines[index], upgrading = DECISIONS_HEADER, True
        elif not stripped.startswith("|"):
            upgrading = False
        elif upgrading and stripped.startswith("| ---"):
            lines[index] = "| --- | --- | --- | --- | --- | --- | --- |"
        elif upgrading and stripped.startswith("| AUTO-DEC-"):
            if len(split_table_row(stripped, strip_code_ticks=False)) == 6:
                # the empty cell goes after the 4th cell separator of the raw line: the other bytes stay as they were
                end = [m.end() for m in re.finditer(r"(?<!\\)\|", line)][4]
                lines[index] = line[:end] + " |" + line[end:]
    return "\n".join(lines)


def materialize_resolution_decisions(project_id: str, closed: list[dict[str, str]], change_id: str) -> list[str]:
    decisions = [gap for gap in closed if normalize_status(gap.get("decision_status", "")) in CONFIRMED_STATUSES]
    if not decisions:
        return []
    path = layout.artifact_path(workspace_path(project_id), "decisions")
    if not path.exists():
        write_text(path, "# Decision Log\n\n")
    rows = []
    for index, gap in enumerate(decisions, start=1):
        kind = NON_GOAL_KIND if normalize_status(gap.get("decision_status", "")) in NOT_APPLICABLE_STATUSES else DECISION_KIND
        decided_by = table_cell(str(gap.get("decided_by") or gap.get("owner") or "").strip())  # H29-08: who decided, from `Owner / source:`
        rows.append(f"| AUTO-DEC-{change_id}-{index:03d} | `{gap['id']}` | CONFIRMED | {table_cell(gap['answer'])} | {decided_by} | `{change_id}` | {kind} |\n")
    text = _upgrade_decisions_tables(path.read_text(encoding="utf-8"))
    if DECISIONS_SECTION not in text:  # H29-08: the section and its header are written once; later rows join the table
        text = text.rstrip("\n") + f"\n\n{DECISIONS_SECTION}\n\n{DECISIONS_HEADER}\n| --- | --- | --- | --- | --- | --- | --- |\n"
    write_text(path, text.rstrip("\n") + "\n" + "".join(rows))
    decision_ids = []
    for gap in decisions:
        decision_id = add_node(project_id, "DEC", "decision", path, f"Confirmed decision for {gap['id']}", status="confirmed", domain=gap.get("lens", "product"))
        decision_ids.append(decision_id)
    return decision_ids


def _count_existing_ears(text: str) -> int:
    from .compilers.specs import strip_out_of_force_section

    # H29-04: the "Retired or replaced EARS rules" section names rows of the table again; it never counts twice
    return len(re.findall(r"REQ-EARS-\d+", strip_out_of_force_section(text)))


_EARS_SENTENCE_BREAK = re.compile(
    r"(?<=[.;!?])\s+(?=(?:when|while|if|where|the|cuando|mientras|si|donde|el|la|los|las)\b)", re.I
)


def ears_statements(answer: str) -> list[tuple[str, str]]:
    """IMP-370: the EARS statements in one answer, each with its pattern.

    An answer may hold several "When ..., the system shall ..." sentences (or one
    per indented bullet, joined with "; "). When two or more sentences are EARS each
    becomes its own statement, and a non-EARS sentence stays attached to the EARS
    sentence before it (or the first one) so nothing written is dropped. With fewer
    than two, the whole answer is one statement, as before.
    """
    answer = answer.strip()
    pieces = [piece.strip() for piece in _EARS_SENTENCE_BREAK.split(answer) if piece.strip()]
    patterns = [classify_ears(piece.rstrip(";").strip()) for piece in pieces]
    if sum(1 for pattern in patterns if pattern) < 2:
        whole = classify_ears(answer)
        return [(answer, whole)] if whole else []
    statements: list[list[str]] = []
    leading: list[str] = []
    for piece, pattern in zip(pieces, patterns):
        text = piece.rstrip(";").strip()
        if pattern:
            statements.append([text, pattern])
        elif statements:
            statements[-1][0] = f"{statements[-1][0]} {text}"
        else:
            leading.append(text)
    if leading:
        statements[0][0] = f"{statements[0][0]} {' '.join(leading)}"
    return [(text, pattern) for text, pattern in statements]


def materialize_ears_requirements(project_id: str, closed: list[dict[str, str]], change_id: str,
                                  already_decided: list[dict[str, str]] | None = None) -> list[str]:
    """Normalize confirmed EARS-shaped answers into requirements.md (IMP-026).

    Only answers already written in valid EARS syntax are accumulated; prose
    answers stay as seeds/decisions. The agent proposes; the runtime validates
    structure (never invents). Returns the traceability node ids created.
    """
    candidates: list[tuple[dict[str, str], str, str]] = []
    prose: list[dict[str, str]] = []  # IMP-450 (2c, H28-19): EARS-eligible gaps answered again with no rule at all
    for gap in closed:
        answer = (gap.get("answer") or "").strip()
        found = ears_statements(answer)
        candidates.extend((gap, statement, pattern) for statement, pattern in found)
        if not found and is_ears_eligible_gap(str(gap.get("id", "")).strip("`")):
            prose.append(gap)
    if not candidates and not prose:
        return []
    path = layout.artifact_path(workspace_path(project_id), "requirements")
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    if candidates:  # H29-07: a rule word for word an extraction row in force is the same rule: not written twice
        from .coverage_question import already_extracted
        from .generation import parse_ears_requirements

        # before the identical re-answer check, so a re-answer that adds only a rule the extraction already holds is a repeat
        candidates, same = already_extracted(project_id, candidates, parse_ears_requirements(text) if "REQ-EARS-" in text else [],
                                              change_id)
        if same and already_decided is not None:
            already_decided.extend(same)
    candidates = _drop_identical_reanswers(project_id, text, candidates, change_id)
    if not candidates:
        _screen_prose_reanswers(project_id, text, prose, change_id)
        return []
    start_index = _count_existing_ears(text)
    base = workspace_path(project_id)
    if (any(layout.artifact_path(base, "requirements", change=cid).is_file() for cid in known_change_ids(base))
            or "`EXT:" in text or layout.artifact_path(base, "retired_ears").is_file()):
        # IMP-388 / IMP-420: a change or the project extraction already took ids; never reuse one.
        start_index = max(start_index, next_ears_index(base) - 1)
    lines: list[str] = []
    if "## Normalized Requirements (EARS)" not in text:
        lines.append("\n## Normalized Requirements (EARS)\n")
        lines.append(
            "Testable statements normalized from confirmed functional answers (IMP-026). "
            "Specs and backlog cite these by `REQ-EARS-*`; prose answers stay as seeds/decisions/gaps.\n"
        )
        lines.append("| ID | Pattern | Statement | Source |")
        lines.append("| --- | --- | --- | --- |")
    node_ids: list[str] = []
    for offset, (gap, answer, pattern) in enumerate(candidates, start=1):
        req_id = f"REQ-EARS-{start_index + offset:03d}"
        lines.append(f"| {req_id} | {pattern} | {answer} | `{gap['id']}` / `{change_id}` |")
        node_ids.append(
            add_node(
                project_id, "REQ", "ears_requirement", path,
                f"{req_id} ({pattern}) from {gap['id']}",
                status="confirmed", domain=gap.get("lens", "product"),
            )
        )
    append_text(path, "\n".join(lines) + "\n")
    from .compilers.specs import project_backlog_exists
    from .generation import parse_ears_requirements

    new_ids = [f"REQ-EARS-{start_index + offset:03d}" for offset in range(1, len(candidates) + 1)]
    # IMP-441 (D-43) + H29-02 (0.52.0, SC-02): an answer to a question that already has rules in force is asked, not paired,
    # before and after the first backlog: its rows are held (never stamped), so they replace nothing until `/resolve-gaps`
    # carries the answer (A or B). An identical repeat was dropped above (`_drop_identical_reanswers`).
    per_gap: dict[str, dict[str, object]] = {}
    for index, (gap, statement, _pattern) in enumerate(candidates):
        info = per_gap.setdefault(str(gap["id"]), {"lens": gap.get("lens", ""), "new": []})
        info["new"].append({"id": new_ids[index], "statement": statement})  # type: ignore[union-attr]
    rows = parse_ears_requirements(text)
    per_gap.update(_prose_per_gap(project_id, rows, prose, change_id))
    held = screen_rows(project_id, rows, per_gap, change_id, project_language(project_id))
    if screen_overlap(project_id, project_language(project_id)):  # H29-07 (SC-04): a rule like an extraction row asks, held pending
        from .coverage_question import pending_rules

        held |= {rule for rule in new_ids if rule in pending_rules(project_id)}
    # review I-2: only an answer that arrives once the project has its first backlog is stamped (legacy positional pairing)
    if project_backlog_exists(workspace_path(project_id)):
        stamped = [str(item) for item in read_state(project_id, {}).get("ears_after_backlog", [])]
        update_state(project_id, ears_after_backlog=[*stamped, *[i for i in new_ids if i not in held]])
    return node_ids


def _drop_identical_reanswers(project_id: str, text: str, candidates: list[tuple[dict[str, str], str, str]],
                              record_id: str) -> list[tuple[dict[str, str], str, str]]:
    """IMP-450 (final review C-1): a gap answered again with exactly the rules already in force changes nothing.

    `/ingest --replace` keeps the decided rules, so re-applying a saved answer used to write them again under new ids (and the
    first `/backlog` after it replaced every story by an identical one). When the statements of a gap's candidates are the
    same set (normalized text) as its rules in force (`rules_in_force`), none of them is written; any difference (a rule more,
    a rule less, a word changed) keeps the answer as it is, and the usual screening applies."""
    from .coverage_question import rules_in_force
    from .generation import parse_ears_requirements

    by_gap: dict[str, list[str]] = {}
    for gap, statement, _pattern in candidates:
        by_gap.setdefault(str(gap["id"]).strip("`"), []).append(flat_statement(statement))
    rows = parse_ears_requirements(text) if "REQ-EARS-" in text else []
    if not rows:
        return candidates
    same: set[str] = set()
    for gap_id, statements in by_gap.items():
        in_force = [flat_statement(item["statement"]) for group in rules_in_force(project_id, gap_id, rows, record_id) for item in group]
        if in_force and sorted(statements) == sorted(in_force):
            same.add(gap_id)
    return [c for c in candidates if str(c[0]["id"]).strip("`") not in same] if same else candidates


def _prose_per_gap(project_id: str, rows: list[dict[str, str]], prose: list[dict[str, str]], record_id: str) -> dict[str, dict[str, object]]:
    """IMP-450 (2c, H28-19): `screen_rows`'s `per_gap` entries (`new: []`) for EARS-eligible gaps answered again in prose.

    A prose re-answer covers none of the rules in force: `needs_question` asks when there are any (none: nothing opens). Review
    Focus 3: a gap whose open omission question (`KIND_DOCUMENT`) already names every rule in force is left out, since that
    question already asks retire-or-keep for exactly those rules (it is not refreshed and no second question opens). Final
    review C-2: a gap whose rules question (`KIND_RULES`) is still open is left out too: that question holds the client's
    pending rule, and a prose answer has no rule to stand in for it (refreshing would turn the pending rule into a draft that A
    or B retires without the question ever naming it). The open question keeps asking about what it named."""
    from .coverage_question import KIND_DOCUMENT, KIND_RULES, open_question_naming, questions, rules_in_force

    found = questions(project_id)
    per_gap: dict[str, dict[str, object]] = {}
    for gap in prose:
        gap_id = str(gap["id"]).strip("`")
        if any(e.get("kind") == KIND_RULES and e.get("status") == "open" and e.get("key") == gap_id for e in found.values()):
            continue
        in_force = {str(item["id"]) for group in rules_in_force(project_id, gap_id, rows, record_id) for item in group}
        asked = bool(open_question_naming(project_id, gap_id, in_force, frozenset({KIND_DOCUMENT})))
        if in_force and not asked:
            per_gap.setdefault(gap_id, {"lens": gap.get("lens", ""), "new": []})
    return per_gap


def _screen_prose_reanswers(project_id: str, text: str, prose: list[dict[str, str]], record_id: str) -> None:
    """IMP-450 (2c, H28-19): the answer brought no EARS rule at all; its prose re-answers are screened.

    H29-02 (0.52.0): before the first backlog too. Nothing is written to requirements.md and nothing is stamped;
    `screen_rows` opens the question (or nothing)."""
    from .generation import parse_ears_requirements

    if not prose:
        return
    rows = parse_ears_requirements(text)
    per_gap = _prose_per_gap(project_id, rows, prose, record_id)
    if per_gap:
        screen_rows(project_id, rows, per_gap, record_id, project_language(project_id))


def update_gap_report_node_status(project_id: str, counts: dict[str, int]) -> None:
    graph = load_graph(project_id)
    status = "closed" if not counts.get("open", 0) and not counts.get("partially_closed", 0) else "open"
    for node in graph.get("nodes", []):
        if node.get("type") == "gap_report":
            node["status"] = status
    save_graph(project_id, graph)


def render_resolution_report(
    project_id: str,
    change_id: str,
    result: dict[str, object],
    knowledge_metabolism: dict[str, object] | None = None,
) -> str:
    closed = result["closed"]
    answered = result.get("answered", [])
    partial = result["partially_closed"]
    open_gaps = result["open"]
    knowledge_metabolism = knowledge_metabolism or {}
    unit_rows = "\n".join(
        f"- `{unit_id}`" for unit_id in knowledge_metabolism.get("impacted_knowledge_units", [])
    ) or "- None."
    validated_rows = "\n".join(
        f"- `{item}`" for item in knowledge_metabolism.get("validated_assumptions", [])
    ) or "- None."
    stale_rows = "\n".join(
        f"- `{item}`" for item in knowledge_metabolism.get("downstream_stale_artifacts", [])
    ) or "- None."
    # IMP-322: the findings (a closure without a citation, an unknown gap id) were only
    # in the command's JSON; the stored report is what the BA reads later.
    findings_rows = "\n".join(f"- {item}" for item in result.get("findings", [])) or "- None."
    return f"""# Gap Resolution Report - {project_id}

- Change: `{change_id}`
- Generated at: {utc_now()}

## Closed Gaps

{render_resolution_rows(closed)}

## Answered (Awaiting Confirmation)

{render_resolution_rows(answered)}

## Partially Closed Gaps

{render_resolution_rows(partial)}

## Still Open

{render_resolution_rows(open_gaps)}

## Findings

{findings_rows}

## Knowledge Ledger Metabolism

- Knowledge state: `{knowledge_metabolism.get("knowledge_state", "N/A")}`
- Development readiness: `{knowledge_metabolism.get("development_readiness", "N/A")}`

Impacted knowledge units:

{unit_rows}

Validated assumptions:

{validated_rows}

Downstream stale artifacts:

{stale_rows}
"""


def render_resolution_rows(gaps: object) -> str:
    if not gaps:
        return "- None."
    return "\n".join(
        f"- `{gap['id']}`: {gap.get('answer') or gap.get('description', '')}"
        + (f" _[{gap['resolution_note']}]_" if gap.get("resolution_note") else "")
        + (f" _(source: {gap['resolution_source_type']})_" if gap.get("resolution_source_type") else "")
        + (f" _(option {gap['option']})_" if gap.get("option") else "")
        + (f" _(decided by: {gap.get('decided_by', '')}; drafted by: {gap['drafted_by']})_" if gap.get("drafted_by") else "")
        for gap in gaps
    )  # type: ignore[index]


def append_gap_resolution_log(project_id: str, event_id: str, report_id: str, result: dict[str, object]) -> Path:
    path = layout.artifact_path(workspace_path(project_id), "gap_resolution_log")
    if not path.exists():
        write_text(path, f"""# Gap Resolution Log - {project_id}

| Timestamp | Event ID | Report ID | Closed | Partial | Open | Client Closed | Domain Closed | Inference Closed |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
""")
    source_counts = closed_resolution_source_counts(result)
    append_text(
        path,
        f"| {utc_now()} | `{event_id}` | `{report_id}` | {len(result['closed'])} | {len(result['partially_closed'])} | {len(result['open'])} | {source_counts['client']} | {source_counts['domain']} | {source_counts['inference']} |\n",
    )
    return path
