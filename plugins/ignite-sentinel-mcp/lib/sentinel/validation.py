from __future__ import annotations

from pathlib import Path
import re

from .compilers.specs import spec_unit_snapshot, spec_unit_statement
from .core import layout
from .core.markdown import parse_frontmatter, parse_table_rows
from .core.text import project_language
from .decisions import register_gate_override
from .discovery.momtest import momtest_warning_line, scan_questions
from .ears import requirements_quality_report
from .gaps import parse_gap_table
from .handoff_contracts import load_handoff_contract_registry
from .citations import validate_structured_citations
from .ids import accepts_prefix
from .iso29148 import coverage_report as iso29148_coverage_report
from .maturity import brief_section_readiness, prd_section_readiness
from .core.graph import load_graph, parents_of
from .core.paths import is_absolute_path, workspace_relative
from .story_ids import find_story_path
from .workspace import read_json, state_path, workspace_path


def validate_project(project_id: str, override_source: Path | None = None) -> dict[str, object]:
    findings: list[str] = []
    base = workspace_path(project_id)
    if not base.exists():
        return {"verdict": "INVALID", "findings": [f"Workspace does not exist: {project_id}"]}
    if not state_path(project_id).exists():
        findings.append("Missing state.json.")
    config = layout.artifact_path(base, "config")
    if not config.exists():
        findings.append("Missing sentinel.config.yaml.")

    graph = load_graph(project_id)
    node_ids = set()
    for node in graph.get("nodes", []):
        node_id = node.get("id", "")
        node_type = node.get("type", "")
        # D-08, D-40, review I-3, IMP-451 (H28 2d): every event is EVT-nnn; one an earlier version numbered CHG-nnn stays valid
        if not accepts_prefix(node_id, node_type):
            findings.append(f"{node_id} prefix does not match type {node_type}.")
        if node_id in node_ids:
            findings.append(f"Duplicate node id: {node_id}.")
        node_ids.add(node_id)
        path_value = node.get("path")
        if path_value and not resolve_path(base, path_value).exists():
            findings.append(f"{node_id} points to missing artifact: {path_value}.")

    for edge in graph.get("edges", []):
        if edge.get("from") not in node_ids:
            findings.append(f"Edge source missing: {edge.get('from')}.")
        if edge.get("to") not in node_ids:
            findings.append(f"Edge target missing: {edge.get('to')}.")

    findings.extend(validate_semantic_artifacts(project_id, base, graph))
    # IMP-249: v2 artifacts cite {doc, section, id}; v1 artifacts carry no marker and are skipped.
    findings.extend(validate_structured_citations(base))
    # IMP-255: marks, report, forbidden values and residues of a v2 brief (v1 is skipped).
    from .brief_integrity import brief_v2_integrity_findings

    findings.extend(brief_v2_integrity_findings(base))
    # IMP-267b: /validate walks the releases of a confirmed series (none, nothing is added).
    from .release_series import series_validation_findings

    findings.extend(series_validation_findings(base))

    from .core.text import project_language

    language = project_language(project_id)
    semantic_quality, quality_warnings = semantic_quality_report(base, language)
    requirement_quality, requirement_warnings = requirement_quality_validation(base)
    cross_consistency = cross_artifact_consistency(project_id, base)
    consistency_warnings = [str(item["message"]) for item in cross_consistency.get("warnings", []) if isinstance(item, dict)]
    momtest_warnings = momtest_gap_warnings(base)
    iso29148_coverage = iso29148_standard_coverage(base)

    verdict = "VALID" if not findings else "INVALID"
    # IMP-439 (D-17): VALID says the artifacts are well formed; a blocker of `/health` is named beside it, not hidden by it
    # IMP-448: the blockers and the pending lines are read from the one result of the state (`workspace_state`), in the workspace language
    from .health import THEN_JOINER
    from .workspace_state import INITIALIZED, workspace_state

    ws = workspace_state(project_id)
    text_of = {line.key: line.text for line in (*ws.blockers, *ws.pending)}
    blockers = _with_steps(ws.fixes, text_of, THEN_JOINER[language], project_id)
    health_warnings = [VALIDATE_TEXT[language]["blocker"].format(finding=item["finding"], next_step=item["next_step"]) for item in blockers]
    # IMP-441 (D-32): a workspace that only has `/init` is VALID (nothing to be wrong), and says so beside the verdict
    nothing_warnings = [VALIDATE_TEXT[language]["nothing"].format(pid=project_id)] if any(line.code == INITIALIZED for line in ws.pending) else []
    # a transient line (a node not yet indexed) is a warning with its step, never a blocker
    pending_warnings = [VALIDATE_TEXT[language]["pending"].format(finding=item["finding"], next_step=item["next_step"])
                        for item in _with_steps([fix for fix in ws.pending_fixes if fix["kind"] != "ingest"], text_of, THEN_JOINER[language], project_id)]
    # H29a (spec §7): unsorted sources, a hand-edited source (hash drift) and a Sentinel file in 1_sources/: warnings, never blockers
    from .layout_index import layout_warnings
    from .sources import candidate_version_notices

    layout_notes = [*layout_warnings(project_id, base), *candidate_version_notices(project_id)]
    result = {
        "verdict": verdict,
        "health_blockers": blockers,
        "findings": findings,
        "semantic_quality": semantic_quality,
        "requirement_quality": requirement_quality,
        "cross_artifact_consistency": cross_consistency,
        "iso29148_coverage": iso29148_coverage,
        "warnings": [*nothing_warnings, *health_warnings, *pending_warnings, *layout_notes, *quality_warnings, *requirement_warnings, *consistency_warnings, *momtest_warnings],
    }
    if override_source:
        result["override"] = register_gate_override(
            project_id,
            "validate",
            override_source,
            verdict=verdict,
            findings=[*findings, *result["warnings"]],
        )
    return result


VALIDATE_TEXT = {
    "en": {
        "blocker": "/health lists a blocker: {finding} Next step: {next_step}.",
        "pending": "pending: {finding} Next step: {next_step}.",
        "nothing": "nothing_generated_yet: the workspace was just created and holds nothing to validate yet. "
                   "Next step: /ingest {pid} --source PATH.",
        "scaffolding": "{name} has no evidence-backed signals ({pending} pending markers): it is mostly scaffolding. "
                       "Resolve gaps and re-run /specs before downstream handoff.",
        "no_markers": "{name} carries no evidence markers (`Evidence:`); its claims cite the source with `[[...]]`.",
        "mixed": "{name} is partially evidence-backed (score {score}): {pending} pending markers remain.",
    },
    "es": {
        "blocker": "/health lista un bloqueo: {finding} Próximo paso: {next_step}.",
        "pending": "pendiente: {finding} Próximo paso: {next_step}.",
        "nothing": "nothing_generated_yet: el workspace recién se creó y todavía no hay nada que validar. "
                   "Próximo paso: /ingest {pid} --source PATH.",
        "scaffolding": "{name} no tiene señales con evidencia ({pending} marcas pendientes): es sobre todo andamio. "
                       "Resolvé los gaps y corré /specs de nuevo antes de entregarlo.",
        "no_markers": "{name} no lleva marcadores de evidencia (`Evidence:`); sus afirmaciones citan la fuente con `[[…]]`.",
        "mixed": "{name} tiene evidencia parcial (puntaje {score}): quedan {pending} marcas pendientes.",
    },
}


def _with_steps(fixes: tuple | list, text_of: dict[str, str], joiner: str, project_id: str) -> list[dict[str, str]]:
    """`{"finding", "next_step"}` per line of each fix: the line in the workspace language and the commands that clear it."""
    items: list[dict[str, str]] = []
    for fix in fixes:
        steps = [step if " " in step else f"{step} {project_id}" for step in fix["steps"]]
        for key in fix["findings"]:
            items.append({"finding": text_of.get(key, key), "next_step": joiner.join(dict.fromkeys(steps))})
    return items


def resolve_path(base: Path, path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    candidate = Path.cwd() / path
    if candidate.exists():
        return candidate
    return base / path


def _project_has_stories(project_id: str, base: Path, graph: dict) -> bool:
    """IMP-431: the project's own stories; the ones a change wrote are audited by `/quality --change`."""
    from .changes import list_changes
    from .compilers.change_backlog import _change_story_ids

    theirs = {sid for change_id in list_changes(project_id) for sid in _change_story_ids(base, change_id)}
    return any(node.get("type") == "user_story" and node.get("id") not in theirs for node in graph.get("nodes", []))


def _project_has_audit(project_id: str, base: Path, graph: dict) -> bool:
    """IMP-431: the audit of the project lives at `layout.rel("readiness_audit")`; the ones of a change (its change form) do not
    count. A node path is workspace-relative, or absolute from an older workspace: it is compared workspace-relative, for
    equality (a change audit also ends with the project's relative path in the v2 layout)."""
    audit = layout.rel("readiness_audit")

    def relative(path: str) -> str:
        text = workspace_relative(project_id, path)
        if is_absolute_path(text):
            try:
                return Path(text).relative_to(base).as_posix()
            except ValueError:
                return text
        return text

    return any(node.get("type") == "backlog_readiness_audit" and relative(str(node.get("path", ""))) == audit
               for node in graph.get("nodes", []))


def validate_semantic_artifacts(project_id: str, base: Path, graph: dict) -> list[str]:
    findings: list[str] = []
    node_types = {node.get("type") for node in graph.get("nodes", [])}
    if "raw_input" in node_types:
        for required in ("identity_seed_bank", "discovery_log", "lens_review", "knowledge_ledger", "gap_report", "requirement"):
            if required not in node_types:
                findings.append(f"Discovery artifact missing after raw input: {required}.")

    prd_path = layout.artifact_path(base, "prd")
    if prd_path.exists():
        prd_text = prd_path.read_text(encoding="utf-8")
        required_pairs = (
            ("Resumen Ejecutivo", "Executive Summary"),
            ("Alcance", "Scope"),
            ("No-Objetivos", "Non-Goals"),
            ("Usuarios y personas", "Users And Personas"),
            ("Requerimientos funcionales", "Functional Requirements"),
            ("Acceptance Criteria", "Acceptance Criteria"),
            ("Criterios de exito del negocio", "Business Success Criteria"),
            ("Mapa de dependencias", "Dependency Map"),
            ("Trazabilidad", "Traceability"),
        )
        # Case-insensitive: the Spanish compiler emits sentence-case headings
        # ("Resumen ejecutivo...") while these anchors are title-case.
        prd_text_fold = prd_text.casefold()
        for es_section, en_section in required_pairs:
            if es_section.casefold() not in prd_text_fold and en_section.casefold() not in prd_text_fold:
                findings.append(f"PRD missing section: {es_section}/{en_section}.")

    spec_path = layout.artifact_path(base, "specs")
    if spec_path.exists():
        spec_text = spec_path.read_text(encoding="utf-8")
        for section in ("Spec Contract", "Backlog-Relevant Contract", "Progressive Disclosure Context Map", "Retrieval Plan For Backlog Agents", "Backlog Seeds", "Traceability"):
            if section not in spec_text:
                findings.append(f"Spec missing section: {section}.")
        if not layout.artifact_path(base, "specs_generation").exists():
            findings.append("Specs exist without specs_generation context pack.")

    for story in [node for node in graph.get("nodes", []) if node.get("type") == "user_story"]:
        story_path = resolve_path(base, story.get("path", ""))
        if not story_path.exists():
            continue
        story_text = story_path.read_text(encoding="utf-8")
        for section in ("Acceptance Criteria", "Agent Execution Contract", "Retrieval Plan For Execution Agents", "Readiness Checklist"):
            if section not in story_text:
                findings.append(f"{story['id']} missing story readiness signal: {section}.")
        if not parents_of(project_id, story["id"]):
            findings.append(f"{story['id']} has no upstream parent.")

    if _project_has_stories(project_id, base, graph) and not _project_has_audit(project_id, base, graph):
        findings.append("Backlog exists without backlog_readiness_audit.")
    if "user_story" in node_types and not layout.artifact_path(base, "implementation_readiness").exists():
        findings.append("Backlog exists without implementation_readiness context pack.")
    gaps_path = layout.artifact_path(base, "gaps")
    if gaps_path.exists() and "CLOSED" in gaps_path.read_text(encoding="utf-8"):
        resolution_log = layout.artifact_path(base, "gap_resolution_log")
        if not resolution_log.exists():
            findings.append("Closed gaps exist without gap_resolution_log.md.")
    return findings


# artifact labels of the consistency checks (workspace-relative folders)
_UNITS_LABEL = layout.rel("units_dir") + "/"
_SPECS_LABEL = layout.rel("specs_dir") + "/"
_BACKLOG_LABEL = layout.rel("backlog_dir") + "/"


def _domain_packs_label() -> str:
    """The domain context folders of the sources (IMP-272): `0*_context` in 0.5x, the four kind folders in v2."""
    if layout.ACTIVE == "legacy":
        return layout.rel("sources_root") + "/0*_context/"
    from .deliverables import _DOMAIN_KEYS

    return f"{layout.rel('sources_root')}/{{{','.join(layout.folder_name(key) for key in _DOMAIN_KEYS)}}}/"

EVIDENCE_MARKERS = (
    "| P-E",
    "| FR-E",
    "| FR-",
    "_(source:",
    "_(fuente:",
    "(confirm baseline)",
    "Evidence that triggers the question:",
    "Evidencia que dispara la pregunta:",
)


def score_artifact_text(text: str, report: dict | None = None) -> dict[str, object]:
    """Deterministic semantic-quality score: evidence signals vs pending placeholders.

    This is a heuristic for visibility, not a gate. A low score means the
    artifact is mostly scaffolding and needs more discovery evidence.
    IMP-334: pending marks are counted by `pending_marks.count_pending_marks`, the
    counter `/export --final` uses (`report` is the brief v2 compile report, if any);
    `pending_markers` is the blocking count, `deferred_markers` the domain marks.
    """
    from .pending_marks import count_pending_marks

    marks = count_pending_marks(text, report)
    pending = marks.blocking
    evidence = sum(text.count(marker) for marker in EVIDENCE_MARKERS)
    total = marks.total + evidence
    score = round(evidence / total, 3) if total else 0.0
    if evidence and score >= 0.5:
        classification = "evidence-backed"
    elif evidence:
        classification = "mixed"
    else:
        classification = "scaffolding"
    return {
        "pending_markers": pending,
        "deferred_markers": marks.deferred,
        "evidence_signals": evidence,
        "score": score,
        "classification": classification,
    }


def semantic_quality_report(base: Path, language: str = "en") -> tuple[dict[str, dict[str, object]], list[str]]:
    """Score generated artifacts and emit non-blocking warnings for scaffolding (IMP-441: in the workspace language)."""
    text = VALIDATE_TEXT.get(language, VALIDATE_TEXT["en"])
    targets = {
        "project-brief.md": layout.artifact_path(base, "brief"),
        "prd.md": layout.artifact_path(base, "prd"),
        "specs.md": layout.artifact_path(base, "specs"),
    }
    report: dict[str, dict[str, object]] = {}
    warnings: list[str] = []
    for name, path in targets.items():
        if not path.exists():
            continue
        from .pending_marks import compile_report_for

        result = score_artifact_text(path.read_text(encoding="utf-8"), compile_report_for(path))
        report[name] = result
        if result["classification"] == "scaffolding":
            # IMP-441 (D-27): a closed brief has no pending marks and cites with [[...]]: "scaffolding" would contradict it
            key = "scaffolding" if result["pending_markers"] else "no_markers"
            warnings.append(text[key].format(name=name, pending=result["pending_markers"]))
        elif result["classification"] == "mixed":
            warnings.append(text["mixed"].format(name=name, score=result["score"], pending=result["pending_markers"]))
    return report, warnings


def momtest_gap_warnings(base: Path) -> list[str]:
    """IMP-180: non-blocking Mom-Test warnings over the questions in gaps.md.

    Reads the discovery gaps table and flags any elicited question phrased as a
    hypothetical/future opinion instead of asking about a concrete past event.
    Silent when ``gaps.md`` is absent.
    """
    path = layout.artifact_path(base, "gaps")
    if not path.exists():
        return []
    gaps = parse_gap_table(path.read_text(encoding="utf-8"))
    findings = scan_questions((gap.get("id", ""), gap.get("question", "")) for gap in gaps)
    return [momtest_warning_line(finding) for finding in findings]


def iso29148_standard_coverage(base: Path) -> dict[str, object]:
    """IMP-189: ISO 29148 requirement-quality coverage report.

    Joins the declared characteristics with the check catalog and runs the live
    verifiability rule over ``requirements.md`` when present. Auditability
    against the standard: honest about which characteristics are covered, which
    are an open heuristic gap, and which are declared out of scope with a reason.
    """
    requirements_path = layout.artifact_path(base, "requirements")
    requirements_text = requirements_path.read_text(encoding="utf-8") if requirements_path.exists() else ""
    return iso29148_coverage_report(requirements_text)


CLAIM_STOPWORDS = {
    "a",
    "al",
    "and",
    "ante",
    "as",
    "con",
    "de",
    "del",
    "dentro",
    "during",
    "el",
    "en",
    "for",
    "from",
    "la",
    "las",
    "los",
    "of",
    "para",
    "por",
    "que",
    "se",
    "the",
    "to",
    "un",
    "una",
    "y",
}
CLAIM_SKIP_PREFIXES = (
    "source:",
    "sources:",
    "fuente:",
    "fuentes:",
    "evidence:",
    "evidencia:",
    "trace:",
    "traza:",
)


def artifact_faithfulness_report(
    artifact_text: str,
    evidence_quotes: list[str] | list[dict[str, object]],
    *,
    artifact: str = "artifact",
) -> dict[str, object]:
    """Score atomic generated claims against local verbatim evidence quotes.

    This is an eval helper, not a runtime gate. It intentionally favors
    deterministic token coverage over semantic inference so unsupported claims
    remain visible in synthetic fixtures.
    """
    evidence_items = normalize_faithfulness_evidence(evidence_quotes)
    claims = extract_atomic_claims(artifact_text)
    evaluated = []
    for index, claim in enumerate(claims, start=1):
        support = best_claim_support(claim["text"], evidence_items)
        evaluated.append(
            {
                "id": f"CLM-{index:03d}",
                "artifact": artifact,
                "text": claim["text"],
                "supported": support["supported"],
                "support_source": support["source"],
                "support_quote": support["quote"],
                "token_coverage": support["token_coverage"],
                "reason": support["reason"],
            }
        )
    supported = sum(1 for claim in evaluated if claim["supported"])
    total = len(evaluated)
    return {
        "artifact": artifact,
        "claim_count": total,
        "supported_claim_count": supported,
        "unsupported_claim_count": total - supported,
        "score": round(supported / total, 3) if total else 1.0,
        "claims": evaluated,
    }


def normalize_faithfulness_evidence(evidence_quotes: list[str] | list[dict[str, object]]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for index, item in enumerate(evidence_quotes, start=1):
        if isinstance(item, dict):
            quote = str(item.get("quote", "")).strip()
            source = str(item.get("source", f"evidence:{index}")).strip()
        else:
            quote = str(item).strip()
            source = f"evidence:{index}"
        if quote:
            items.append({"source": source or f"evidence:{index}", "quote": quote})
    return items


def extract_atomic_claims(markdown_text: str) -> list[dict[str, str]]:
    claims: list[dict[str, str]] = []
    in_fence = False
    in_frontmatter = False
    for raw_line in markdown_text.splitlines():
        line = raw_line.strip()
        if line == "---" and not claims:
            in_frontmatter = not in_frontmatter
            continue
        if in_frontmatter:
            continue
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not line:
            continue
        if line.startswith("#") or re.fullmatch(r"\|?[\s:\-|]+\|?", line):
            continue
        line = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", line)
        cells = parse_table_rows(line) if line.startswith("|") and line.endswith("|") else []
        fragments = cells[0] if cells else [line]
        for fragment in fragments:
            for sentence in split_claim_fragments(fragment):
                if is_atomic_claim(sentence):
                    claims.append({"text": sentence})
    return claims


def split_claim_fragments(text: str) -> list[str]:
    cleaned = re.sub(r"`([^`]+)`", r"\1", text)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"[*_]{1,3}", "", cleaned)
    cleaned = cleaned.strip(" -|\t")
    parts = re.split(r"(?<=[.!?;])\s+|\s+[•]\s+", cleaned)
    return [part.strip(" .;:") for part in parts if part.strip(" .;:")]


def is_atomic_claim(text: str) -> bool:
    lowered = text.strip().lower()
    if any(lowered.startswith(prefix) for prefix in CLAIM_SKIP_PREFIXES):
        return False
    normalized = normalize_claim_text(text)
    if not normalized:
        return False
    if any(normalized.startswith(prefix.rstrip(":")) for prefix in CLAIM_SKIP_PREFIXES):
        return False
    tokens = claim_tokens(text)
    return len(tokens) >= 3


def best_claim_support(claim_text: str, evidence_items: list[dict[str, str]]) -> dict[str, object]:
    claim_normalized = normalize_claim_text(claim_text)
    claim_tokens_set = set(claim_tokens(claim_text))
    claim_numbers = set(re.findall(r"\d+(?:[.,]\d+)?", claim_text))
    best = {
        "supported": False,
        "source": None,
        "quote": None,
        "token_coverage": 0.0,
        "reason": "no_evidence",
    }
    for item in evidence_items:
        quote = item["quote"]
        quote_normalized = normalize_claim_text(quote)
        quote_tokens_set = set(claim_tokens(quote))
        if claim_normalized and claim_normalized in quote_normalized:
            return {
                "supported": True,
                "source": item["source"],
                "quote": quote,
                "token_coverage": 1.0,
                "reason": "exact_substring",
            }
        if not claim_tokens_set:
            continue
        coverage = len(claim_tokens_set & quote_tokens_set) / len(claim_tokens_set)
        numbers_match = not claim_numbers or claim_numbers <= set(re.findall(r"\d+(?:[.,]\d+)?", quote))
        if coverage > float(best["token_coverage"]):
            best = {
                "supported": coverage >= 0.78 and numbers_match,
                "source": item["source"],
                "quote": quote,
                "token_coverage": round(coverage, 3),
                "reason": "token_overlap" if numbers_match else "number_mismatch",
            }
    return best


def claim_tokens(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-z0-9]+", normalize_claim_text(text))
        if len(token) > 2 and token not in CLAIM_STOPWORDS
    ]


def normalize_claim_text(text: str) -> str:
    normalized = str(text).lower()
    normalized = re.sub(r"`([^`]+)`", r"\1", normalized)
    normalized = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", normalized)
    normalized = re.sub(r"[^a-z0-9áéíóúñü]+", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def requirement_quality_validation(base: Path) -> tuple[dict[str, object], list[str]]:
    path = layout.artifact_path(base, "requirements")
    if not path.exists():
        return {"score": 0.0, "statement_count": 0, "classifications": {}, "statements": [], "warnings": []}, []
    from .compilers.specs import strip_out_of_force_section

    report = requirements_quality_report(strip_out_of_force_section(path.read_text(encoding="utf-8")))  # release review m-6
    warnings = [
        (
            f"{item['statement_id']} requirement-quality warning {item['signal_id']}: "
            f"{item['message']} Fragment: \"{item['fragment']}\""
        )
        for item in report.get("warnings", [])
        if isinstance(item, dict)
    ]
    return report, warnings


EARS_ID_RE = re.compile(r"\bREQ-EARS-\d{3}\b")
FR_EXTRACT_ID_RE = re.compile(r"\bFR-E\d{2,3}\b")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.M)


def cross_artifact_consistency(project_id: str, base: Path | None = None) -> dict[str, object]:
    """Report non-blocking consistency warnings across brief, PRD, specs, and units."""
    base = base or workspace_path(project_id)
    warnings: list[dict[str, str]] = []
    checks: list[dict[str, object]] = []

    check_brief_prd_continuity(project_id, base, checks, warnings)
    check_ears_specs_continuity(project_id, base, checks, warnings)
    check_fr_specs_continuity(project_id, base, checks, warnings)
    check_spec_unit_pointers(project_id, base, checks, warnings)
    check_expected_evidence_contract(project_id, base, checks, warnings)
    check_spec_unit_story_handoff_fidelity(project_id, base, checks, warnings)
    check_build_item_story_coverage(project_id, base, checks, warnings)
    check_handoff_contracts(project_id, base, checks, warnings)
    check_no_synthetic_citation(project_id, base, checks, warnings)
    check_brief_v2_cross_checks(project_id, base, checks, warnings)
    check_domain_packs(project_id, base, checks, warnings)

    return {
        "verdict": "WARN" if warnings else "CLEAN",
        "warnings_count": len(warnings),
        "warnings": warnings,
        "checks": checks,
    }


def check_domain_packs(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    """IMP-272: delivered domain context files carry `when_to_read` and one owner per fact."""
    from .deliverables import domain_pack_warnings

    issues = domain_pack_warnings(base)
    checks.append({"id": "domain_packs", "status": "WARN" if issues else "PASS", "layer": "domain packs",
                   "artifact": _domain_packs_label(), "issues": len(issues)})
    for issue in issues:
        add_consistency_warning(warnings, "domain_packs", "domain packs", _domain_packs_label(), issue,
                                f"python -m sentinel /context-request {project_id} --domain <domain>")


def check_brief_v2_cross_checks(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    """IMP-260: the brief v2 contract's exit checks across catalogs and sections (v1 is skipped)."""
    from .cross_checks import run_cross_checks

    brief_path = layout.artifact_path(base, "brief")
    if not brief_path.exists():
        return
    for result in run_cross_checks(brief_path.read_text(encoding="utf-8")):
        checks.append({"id": f"brief_v2:{result['id']}", "status": result["status"], "layer": "brief v2",
                       "artifact": layout.rel("brief"), "issues": len(result["issues"])})
        for issue in result["issues"]:
            add_consistency_warning(warnings, f"brief_v2:{result['id']}", "brief v2", layout.rel("brief"),
                                    issue, f"python -m sentinel /gaps {project_id} --top 5")


def check_brief_prd_continuity(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    brief_path = layout.artifact_path(base, "brief")
    prd_path = layout.artifact_path(base, "prd")
    if not brief_path.exists() or not prd_path.exists():
        checks.append({"id": "brief_to_prd", "status": "SKIP", "layer": "brief->prd", "artifact": layout.rel("prd")})
        return

    brief = brief_section_readiness(brief_path.read_text(encoding="utf-8"), language=project_language(project_id))
    prd = prd_section_readiness(prd_path.read_text(encoding="utf-8"))
    mappings = {
        "1": ("1", "6"),
        "2": ("3",),
        "3": ("2", "4", "7"),
        "4": ("9", "12"),
        "5": ("5", "8"),
        "6": ("10", "11", "13"),
    }
    issues = 0
    brief_sections = brief.get("sections", {})
    prd_sections = prd.get("sections", {})
    for brief_section, prd_targets in mappings.items():
        if not isinstance(brief_sections, dict) or not isinstance(prd_sections, dict):
            continue
        source = brief_sections.get(brief_section, {})
        # H29-12: a v2 section with some filled subsections ("partial") is not empty
        if not isinstance(source, dict) or source.get("status") not in ("populated", "partial"):
            continue
        populated_targets = [
            target
            for target in prd_targets
            if isinstance(prd_sections.get(target), dict) and prd_sections[target].get("status") == "populated"
        ]
        if populated_targets:
            continue
        issues += 1
        add_consistency_warning(
            warnings,
            "brief_to_prd",
            "brief->prd",
            layout.rel("prd"),
            f"Brief section {brief_section} is populated but mapped PRD sections {', '.join(prd_targets)} still look pending.",
            f"python -m sentinel /specs {project_id}",
        )
    checks.append({"id": "brief_to_prd", "status": "WARN" if issues else "PASS", "layer": "brief->prd", "artifact": layout.rel("prd"), "issues": issues})


def check_ears_specs_continuity(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    requirements_path = layout.artifact_path(base, "requirements")
    specs_path = layout.artifact_path(base, "specs")
    unit_paths = sorted(layout.artifact_path(base, "units_dir").glob("SPEC-U-*.md"))
    ears_ids = ids_in_file(requirements_path, EARS_ID_RE)
    if not ears_ids:
        checks.append({"id": "ears_to_specs", "status": "SKIP", "layer": "requirements->specs", "artifact": layout.rel("requirements")})
        return
    specs_ids = ids_in_file(specs_path, EARS_ID_RE)
    unit_ids = set()
    for path in unit_paths:
        unit_ids.update(ids_in_file(path, EARS_ID_RE))
    missing_specs = sorted(ears_ids - specs_ids)
    missing_units = sorted(ears_ids - unit_ids)
    for ears_id in missing_specs:
        add_consistency_warning(
            warnings,
            "ears_to_specs_index",
            "requirements->specs",
            layout.rel("specs"),
            f"{ears_id} is confirmed in requirements but is not cited in specs.md.",
            f"python -m sentinel /specs {project_id}",
        )
    for ears_id in missing_units:
        add_consistency_warning(
            warnings,
            "ears_to_spec_unit",
            "requirements->spec_unit",
            _UNITS_LABEL,
            f"{ears_id} is confirmed in requirements but has no SPEC-U unit.",
            f"python -m sentinel /specs {project_id}",
        )
    checks.append(
        {
            "id": "ears_to_specs",
            "status": "WARN" if missing_specs or missing_units else "PASS",
            "layer": "requirements->specs",
            "artifact": _SPECS_LABEL,
            "requirements": len(ears_ids),
            "missing_specs": missing_specs,
            "missing_units": missing_units,
        }
    )


def check_fr_specs_continuity(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    prd_path = layout.artifact_path(base, "prd")
    fr_ids = ids_in_file(prd_path, FR_EXTRACT_ID_RE)
    if not fr_ids:
        checks.append({"id": "fr_to_specs", "status": "SKIP", "layer": "prd->specs", "artifact": layout.rel("prd")})
        return
    missing = [] if unit_texts_exist(base) else sorted(fr_ids)
    for fr_id in missing:
        add_consistency_warning(
            warnings,
            "fr_to_spec_unit",
            "prd->spec_unit",
            _UNITS_LABEL,
            f"{fr_id} appears in the PRD but is not referenced by any spec unit.",
            f"python -m sentinel /specs {project_id}",
        )
    checks.append({"id": "fr_to_specs", "status": "WARN" if missing else "PASS", "layer": "prd->specs", "artifact": _UNITS_LABEL, "functional_extracts": len(fr_ids), "missing_units": missing})


def check_spec_unit_pointers(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    requirements_ears = ids_in_file(layout.artifact_path(base, "requirements"), EARS_ID_RE)
    unit_paths = sorted(layout.artifact_path(base, "units_dir").glob("SPEC-U-*.md"))
    issues = 0
    for path in unit_paths:
        text = read_text(path)
        unit_id = path.stem
        unit_ears = set(EARS_ID_RE.findall(text))
        orphan_ears = sorted(unit_ears - requirements_ears)
        for ears_id in orphan_ears:
            issues += 1
            add_consistency_warning(
                warnings,
                "orphan_spec_unit_ears",
                "spec_unit->requirements",
                relative_to_workspace(base, path),
                f"{unit_id} cites {ears_id}, but that EARS ID is absent from requirements.md.",
                f"python -m sentinel /specs {project_id}",
            )
        sources = parse_frontmatter(text).get("sources", [])
        if not isinstance(sources, list):
            sources = []
        for pointer in [str(value) for value in sources]:
            if pointer.startswith("[PENDING"):
                continue
            if not pointer_resolves(base, pointer):
                issues += 1
                add_consistency_warning(
                    warnings,
                    "dangling_spec_unit_pointer",
                    "spec_unit->source",
                    relative_to_workspace(base, path),
                    f"{unit_id} has a dangling source pointer: {pointer}.",
                    f"python -m sentinel /specs {project_id}",
                )
    checks.append({"id": "spec_unit_pointers", "status": "WARN" if issues else "PASS", "layer": "spec_unit->source", "artifact": _UNITS_LABEL, "units": len(unit_paths), "issues": issues})


_CLIENT_MARKERS = (layout.rel("sources_root"), layout.rel("requirements_dir"), "client", "requirements.md", "workshop")
EXPECTED_EVIDENCE_SOURCE_MARKERS = {
    "client": _CLIENT_MARKERS,
    "customer": _CLIENT_MARKERS,
    "business": _CLIENT_MARKERS,
    "business_rule": _CLIENT_MARKERS,
    "quality": ("quality", layout.rel("quality_dir")),
    "design": ("design", "prototype", "ux"),
    "technology": ("technology", "technical", "architecture", "backend", "frontend", "sad"),
    "technical": ("technology", "technical", "architecture", "backend", "frontend", "sad"),
    "prd": (layout.rel("prd"), "prd"),
    "spec": (layout.rel("specs_dir"), "spec"),
    "assumption": ("assumption", "assumptions"),
    "decision": ("decision", "decisions"),
}


def check_expected_evidence_contract(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    unit_paths = sorted(layout.artifact_path(base, "units_dir").glob("SPEC-U-*.md"))
    declared = 0
    issues = 0
    for path in unit_paths:
        frontmatter = parse_frontmatter(read_text(path))
        expected = frontmatter.get("expected_evidence")
        if not isinstance(expected, dict):
            continue
        kind = str(expected.get("kind", "")).strip()
        rationale = str(expected.get("rationale", "")).strip()
        if not kind:
            continue
        declared += 1
        sources = frontmatter.get("sources", [])
        if not isinstance(sources, list):
            sources = []
        if expected_evidence_matches_sources(kind, [str(source) for source in sources]):
            continue
        issues += 1
        detail = f" Rationale: {rationale}" if rationale else ""
        add_consistency_warning(
            warnings,
            "expected_evidence_mismatch",
            "spec_unit->source",
            relative_to_workspace(base, path),
            f"{path.stem} expects `{kind}` evidence, but its cited sources do not match that expectation.{detail}",
            f"python -m sentinel /specs {project_id}",
        )
    checks.append(
        {
            "id": "expected_evidence_contract",
            "status": "SKIP" if declared == 0 else ("WARN" if issues else "PASS"),
            "layer": "spec_unit->source",
            "artifact": _UNITS_LABEL,
            "declared": declared,
            "issues": issues,
        }
    )


def expected_evidence_matches_sources(kind: str, sources: list[str]) -> bool:
    normalized_kind = re.sub(r"[^a-z0-9]+", "_", kind.lower()).strip("_")
    markers = EXPECTED_EVIDENCE_SOURCE_MARKERS.get(normalized_kind)
    if markers is None:
        return True
    evidence_text = "\n".join(sources).lower()
    return any(marker in evidence_text for marker in markers)


def check_spec_unit_story_handoff_fidelity(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    readiness_path = layout.artifact_path(base, "implementation_readiness")
    if not readiness_path.exists():
        checks.append({"id": "spec_unit_story_handoff", "status": "SKIP", "layer": "spec_unit->story", "artifact": _BACKLOG_LABEL})
        return
    readiness = read_json(readiness_path, {})
    stories = readiness.get("stories", []) if isinstance(readiness, dict) else []
    if not isinstance(stories, list) or not stories:
        checks.append({"id": "spec_unit_story_handoff", "status": "SKIP", "layer": "spec_unit->story", "artifact": _BACKLOG_LABEL})
        return
    units = {
        str(unit_id).strip(): spec_unit_statement(str(data.get("text", "")))
        for unit_id, data in spec_unit_snapshot(base).items()
        if isinstance(data, dict)
    }
    issues = 0
    checked = 0
    for item in stories:
        if not isinstance(item, dict):
            continue
        story_id = str(item.get("story_id", "")).strip()
        source_unit = str(item.get("source_unit", "")).strip()
        if not story_id or not source_unit or source_unit not in units:
            continue
        statement = str(units[source_unit]).strip()
        if not statement:
            continue
        story_path = find_story_path(base, story_id)
        if story_path is None or not story_path.exists():
            continue
        checked += 1
        acceptance = story_acceptance_criteria(read_text(story_path))
        statement_key = normalize_handoff_text(statement)
        if any(statement_key in normalize_handoff_text(str(row.get("criterion", ""))) for row in acceptance):
            continue
        issues += 1
        snippet = statement if len(statement) <= 96 else statement[:93] + "..."
        add_consistency_warning(
            warnings,
            "spec_unit_story_handoff",
            "spec_unit->story",
            relative_to_workspace(base, story_path),
            f"{story_id} does not preserve the confirmed {source_unit} statement inside story acceptance criteria: {snippet}",
            f"python -m sentinel /backlog {project_id}",
        )
    checks.append(
        {
            "id": "spec_unit_story_handoff",
            "status": "SKIP" if checked == 0 else ("WARN" if issues else "PASS"),
            "layer": "spec_unit->story",
            "artifact": _BACKLOG_LABEL,
            "stories": checked,
            "issues": issues,
        }
    )


# IMP-344: words that say nothing about which capability a line is about
_COVERAGE_STOPWORDS = {
    "scope", "alcance", "shall", "system", "sistema", "debe", "debera", "when", "cuando", "while", "mientras",
    "where", "donde", "that", "this", "with", "from", "into", "will", "must", "should", "each", "every", "cada",
    "todo", "todos", "toda", "todas", "para", "desde", "hasta", "sobre", "entre", "como", "they", "their", "there",
    "only", "solo", "also", "tambien", "available", "disponible", "disponibles", "user", "users", "usuario", "usuarios",
}


def _coverage_words(text: str) -> set[str]:
    import unicodedata

    folded = "".join(ch for ch in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(ch))
    words = set()
    for word in re.findall(r"[a-z0-9]{4,}", folded):
        word = word[:-1] if len(word) > 4 and word.endswith("s") else word
        if word not in _COVERAGE_STOPWORDS:
            words.add(word)
    return words


def uncovered_build_items(items: list[tuple[str, str]], statements: list[str]) -> list[tuple[str, str]]:
    """IMP-344: the build items no story statement shares at least two content words with
    (all of them when the item has fewer than two). An item with no content word is not judged."""
    story_words = [_coverage_words(statement) for statement in statements]
    uncovered = []
    for item_id, text in items:
        words = _coverage_words(text)
        if not words:
            continue
        needed = min(2, len(words))
        if not any(len(words & found) >= needed for found in story_words):
            uncovered.append((item_id, text))
    return uncovered


def check_build_item_story_coverage(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    """IMP-344: every `C-NN` build item of the brief v2 §9.1 has a value story that names it."""
    from .cross_checks import build_items

    brief_path = layout.artifact_path(base, "brief")
    readiness = read_json(layout.artifact_path(base, "implementation_readiness"), {})
    stories = readiness.get("stories", []) if isinstance(readiness, dict) else []
    items = build_items(brief_path.read_text(encoding="utf-8")) if brief_path.exists() else []
    if not items or not isinstance(stories, list) or not stories:
        checks.append({"id": "build_items_to_stories", "status": "SKIP", "layer": "brief->stories", "artifact": _BACKLOG_LABEL})
        return
    units = {
        str(unit_id).strip(): spec_unit_statement(str(data.get("text", "")))
        for unit_id, data in spec_unit_snapshot(base).items()
        if isinstance(data, dict)
    }
    statements = [units[unit] for unit in (str(s.get("source_unit", "")).strip() for s in stories if isinstance(s, dict))
                  if unit in units and units[unit]]
    uncovered = uncovered_build_items(items, statements)
    for item_id, text in uncovered:
        snippet = text if len(text) <= 96 else text[:93] + "..."
        add_consistency_warning(
            warnings,
            "build_items_to_stories",
            "brief->stories",
            _BACKLOG_LABEL,
            f"Build item {item_id} of brief 9.1 has no story: {snippet} Only confirmed answers written in EARS become stories.",
            f"python -m sentinel /resolve-gaps {project_id} --source <answers.md>",
        )
    checks.append({"id": "build_items_to_stories", "status": "WARN" if uncovered else "PASS", "layer": "brief->stories",
                   "artifact": _BACKLOG_LABEL, "build_items": len(items), "stories": len(statements), "issues": len(uncovered)})


def check_handoff_contracts(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    registry = load_handoff_contract_registry()
    contracts = registry.get("contracts", []) if isinstance(registry, dict) else []
    if not isinstance(contracts, list) or not contracts:
        checks.append({"id": "handoff_contracts", "status": "SKIP", "layer": "handoff_contract", "artifact": ""})
        return

    for contract in contracts:
        if not isinstance(contract, dict):
            continue
        contract_id = str(contract.get("id", "")).strip()
        edge = str(contract.get("edge", "")).strip()
        existing_check = str(contract.get("existing_check", "")).strip()
        required_fields = contract.get("required_fields", [])
        if not contract_id or not edge:
            continue
        if existing_check:
            checks.append(
                {
                    "id": f"handoff_contract:{contract_id}",
                    "status": "REFERENCED",
                    "layer": edge,
                    "artifact": str(contract.get("artifact", "")),
                    "existing_check": existing_check,
                    "issues": 0,
                }
            )
            continue
        if not isinstance(required_fields, list) or not required_fields:
            checks.append(
                {
                    "id": f"handoff_contract:{contract_id}",
                    "status": "SKIP",
                    "layer": edge,
                    "artifact": str(contract.get("artifact", "")),
                    "issues": 0,
                }
            )
            continue

        artifact = str(contract.get("artifact", "")).strip()
        artifact_path = base / artifact
        if not artifact or not artifact_path.exists():
            checks.append(
                {
                    "id": f"handoff_contract:{contract_id}",
                    "status": "SKIP",
                    "layer": edge,
                    "artifact": artifact,
                    "declared_fields": len(required_fields),
                    "issues": 0,
                }
            )
            continue
        text = normalize_handoff_text(read_text(artifact_path))
        missing = [
            field
            for field in required_fields
            if isinstance(field, dict) and not handoff_contract_field_present(text, field)
        ]
        for field in missing:
            field_id = str(field.get("id", "")).strip()
            add_consistency_warning(
                warnings,
                "handoff_contract",
                edge,
                artifact,
                f"{contract_id} declares `{field_id}` for {edge}, but {artifact} does not expose that field.",
                f"python -m sentinel /brief {project_id}",
            )
        checks.append(
            {
                "id": f"handoff_contract:{contract_id}",
                "status": "WARN" if missing else "PASS",
                "layer": edge,
                "artifact": artifact,
                "contract_id": contract_id,
                "declared_fields": len(required_fields),
                "missing_fields": [str(field.get("id", "")).strip() for field in missing],
                "issues": len(missing),
            }
        )


def handoff_contract_field_present(normalized_text: str, field: dict[str, object]) -> bool:
    markers = field.get("markers", [])
    if not isinstance(markers, list):
        return False
    return any(normalize_handoff_text(str(marker)) in normalized_text for marker in markers if str(marker).strip())


def ids_in_file(path: Path, pattern: re.Pattern[str]) -> set[str]:
    return set(pattern.findall(read_text(path)))


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def unit_texts_exist(base: Path) -> bool:
    return any(layout.artifact_path(base, "units_dir").glob("SPEC-U-*.md"))


def story_acceptance_criteria(text: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        if not line.startswith("| AC-"):
            continue
        cells = parse_table_rows(line, strip_code_ticks=False)[0]
        if len(cells) >= 3:
            rows.append({"id": cells[0], "classification": cells[1], "criterion": cells[2]})
    return rows


def normalize_handoff_text(text: str) -> str:
    normalized = str(text).replace("`", " ").lower()
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip()


def pointer_resolves(base: Path, pointer: str) -> bool:
    file_part, _, anchor = pointer.partition("#")
    target = base / file_part
    if not target.exists() or not target.is_file():
        return False
    if not anchor:
        return True
    text = target.read_text(encoding="utf-8")
    if anchor == "normalized-requirements-ears":
        return "Normalized Requirements (EARS)" in text
    if anchor and anchor[0].isdigit():
        section = anchor.split("-", 1)[0]
        return bool(re.search(rf"^##\s+{re.escape(section)}\.", text, re.M))
    return anchor in markdown_heading_anchors(text)


def markdown_heading_anchors(text: str) -> set[str]:
    anchors: set[str] = set()
    for match in HEADING_RE.finditer(text):
        title = re.sub(r"`([^`]+)`", r"\1", match.group(2)).strip().lower()
        title = re.sub(r"[^a-z0-9\s-]", "", title)
        title = re.sub(r"\s+", "-", title).strip("-")
        if title:
            anchors.add(title)
    return anchors


def check_no_synthetic_citation(
    project_id: str,
    base: Path,
    checks: list[dict[str, object]],
    warnings: list[dict[str, str]],
) -> None:
    """IMP-196 negative guard: no governed artifact may cite a synthetic dataset.

    Synthetic handoff datasets (``layout.rel("synthetic_dir")``) are invented test data,
    not evidence: they are git-ignored, disposable, and outside the SSoT. This guard scans
    the governed lifecycle dirs (``synthetic_datasets.GOVERNED_LIFECYCLE_DIRS``) and flags any artifact that
    references the synthetic area, so no citation/traceability channel can point at it.
    """
    from .synthetic_datasets import (
        GOVERNED_LIFECYCLE_DIRS,
        SYNTHETIC_RELATIVE_DIR,
        in_synthetic_area,
        references_synthetic,
    )

    scanned = 0
    issues = 0
    for dirname in GOVERNED_LIFECYCLE_DIRS:
        directory = base / dirname
        if not directory.exists():
            continue
        for path in sorted(directory.rglob("*.md")):
            if in_synthetic_area(relative_to_workspace(base, path)):
                continue
            scanned += 1
            if references_synthetic(read_text(path)):
                issues += 1
                add_consistency_warning(
                    warnings,
                    "synthetic_citation",
                    "citation->synthetic",
                    relative_to_workspace(base, path),
                    (
                        f"{relative_to_workspace(base, path)} references the synthetic dataset "
                        f"area ({SYNTHETIC_RELATIVE_DIR}); synthetic data is not evidence and "
                        "must never be cited or traced."
                    ),
                    "Remove the reference and ground the artifact on governed evidence.",
                )
    checks.append(
        {
            "id": "no_synthetic_citation",
            "status": "WARN" if issues else "PASS",
            "layer": "citation->synthetic",
            "artifact": "",
            "scanned": scanned,
            "issues": issues,
        }
    )


def add_consistency_warning(
    warnings: list[dict[str, str]],
    check_id: str,
    layer: str,
    artifact: str,
    message: str,
    suggested_command: str,
) -> None:
    warnings.append(
        {
            "check": check_id,
            "layer": layer,
            "artifact": artifact,
            "message": message,
            "suggested_command": suggested_command,
        }
    )


def relative_to_workspace(base: Path, path: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return path.as_posix()
