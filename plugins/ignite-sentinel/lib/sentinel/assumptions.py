from __future__ import annotations

from .core import layout
from .errors import InputError  # IMP-302: typed errors

import json
import shutil
from pathlib import Path
from typing import Any

from .gaps import brief_section_for_gap, count_gaps, parse_gap_rows, readiness_stage_after_gap_change, render_gaps
from .lens_registry import known_lenses
from .risk_category_registry import known_risk_categories
from .memory import shared_broker
from .core.graph import add_edge, add_node, load_graph
from .core.io import read_json as core_read_json, write_text
from .payload_hygiene import archive_payload, sanitize_payload
from .core.markdown import parse_table_rows
from .core.text import unique_path
from .workspace import read_json, read_state, state_path, update_state, workspace_path, write_json


class AssumptionError(InputError):
    """Raised when a governed assumption source cannot be accepted."""


RISK_LEVELS = {"low", "med", "medium", "high"}
UNCERTAINTY_LEVELS = {"low", "med", "medium", "high"}

# Priority signal that flags an assumption as risky enough to test before advancing.
# It is the trigger for IMP-182 cheapest-test candidates.
TEST_BEFORE_ADVANCING = "test before advancing"


def normalize_level(value: object, *, default: str = "med") -> str:
    level = str(value or default).strip().lower()
    if level == "medium":
        return "med"
    return level


def assumption_priority_signal(risk: str, uncertainty: str) -> str:
    if risk == "high" and uncertainty == "high":
        return "test before advancing"
    if risk == "high" or uncertainty == "high":
        return "watch closely"
    return "monitor"


def load_assumption_source(source: Path) -> dict[str, Any]:
    if not source.exists():
        raise AssumptionError(f"Assumption source not found: {source}")
    try:
        data = core_read_json(source, {})
    except json.JSONDecodeError as exc:
        raise AssumptionError(f"Assumption source is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise AssumptionError("Assumption source must be a JSON object.")
    return data


def assumption_grounding_text(base: Path, exclude: Path | tuple[Path, ...] | None = None) -> str:
    """The local evidence an assumption can quote; `exclude` leaves out files (or folders) so a register cannot cite itself."""
    from .change_requirements import known_change_ids
    from .evidence_scope import linked_evidence_texts, non_evidence

    skipped = (exclude,) if isinstance(exclude, Path) else tuple(exclude or ())
    never = non_evidence(base)  # R31/R36: cross-reads, their report and the gap registers are never what an assumption quotes

    roots = [
        layout.artifact_path(base, "sources_root"),
        layout.artifact_path(base, "discovery_dir"),
        layout.artifact_path(base, "requirements_dir"),
        layout.artifact_path(base, "changes_root"),
    ]
    for change_id in known_change_ids(base):  # v2 keeps a change's folders apart from the project's
        roots += [layout.sources_dir(base, change=change_id), layout.artifact_path(base, "discovery_dir", change=change_id),
                  layout.artifact_path(base, "requirements_dir", change=change_id)]
    roots = layout.outermost(roots)
    chunks: list[str] = []
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if skipped and any(path == gone or gone in path.parents for gone in skipped):
                continue
            if never.covers(path):
                continue
            if path.is_file() and path.suffix.lower() in {".md", ".txt", ".json"}:
                chunks.append(path.read_text(encoding="utf-8", errors="ignore"))
    # R-b (spec §6): the library files this project linked, still the pinned ones (a .docx: its library extraction, A2)
    chunks += linked_evidence_texts(base)
    return "\n\n".join(chunks)


def normalize_for_match(text: str) -> str:
    return " ".join(text.split()).lower()


def validate_assumptions(data: dict[str, Any], grounding_text: str) -> list[dict[str, str]]:
    items = data.get("assumptions")
    if not isinstance(items, list) or not items:
        raise AssumptionError("Assumption source must contain a non-empty assumptions array.")
    valid_lenses = known_lenses()
    haystack = normalize_for_match(grounding_text)
    validated: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, raw in enumerate(items, start=1):
        if not isinstance(raw, dict):
            raise AssumptionError(f"ASSUMPTION-{index:03d}: item must be an object.")
        assumption_id = str(raw.get("id") or f"ASM-{index:03d}").strip().upper()
        if not assumption_id.startswith("ASM-"):
            raise AssumptionError(f"{assumption_id}: id must start with ASM-.")
        if assumption_id in seen:
            raise AssumptionError(f"{assumption_id}: duplicate assumption id in source.")
        seen.add(assumption_id)
        lens = str(raw.get("lens", "")).strip().lower()
        if lens == "technology":
            lens = "technical"
        if lens not in valid_lenses:
            raise AssumptionError(
                f"{assumption_id}: lens '{raw.get('lens')}' is not declared "
                f"({', '.join(sorted(valid_lenses))})."
            )
        statement = str(raw.get("statement", "")).strip()
        if not statement:
            raise AssumptionError(f"{assumption_id}: statement is required.")
        owner = str(raw.get("owner", "")).strip()
        if not owner:
            raise AssumptionError(f"{assumption_id}: owner is required and must be human-owned.")
        risk = normalize_level(raw.get("risk"), default="")
        if risk not in {"low", "med", "high"}:
            raise AssumptionError(f"{assumption_id}: risk must be low, med, or high.")
        uncertainty = normalize_level(raw.get("uncertainty"), default="med")
        if uncertainty not in {"low", "med", "high"}:
            raise AssumptionError(f"{assumption_id}: uncertainty must be low, med, or high.")
        justification = str(raw.get("justification", raw.get("evidence", ""))).strip()
        if not justification:
            raise AssumptionError(f"{assumption_id}: justification/evidence quote is required.")
        if normalize_for_match(justification) not in haystack:
            raise AssumptionError(
                f"{assumption_id}: justification quote is not found verbatim in local evidence. "
                "Assumptions need a cited basis; otherwise keep the gap open."
            )
        closes_gap = str(raw.get("closes_gap", "")).strip().upper()
        if closes_gap and not closes_gap.startswith("GAP-"):
            raise AssumptionError(f"{assumption_id}: closes_gap must be a GAP-* id when present.")
        risk_category = str(raw.get("risk_category", "")).strip().lower()
        if risk_category:
            valid_risk_categories = known_risk_categories()
            if risk_category not in valid_risk_categories:
                raise AssumptionError(
                    f"{assumption_id}: risk_category '{raw.get('risk_category')}' is not declared "
                    f"({', '.join(sorted(valid_risk_categories))})."
                )
        validated.append(
            {
                "id": assumption_id,
                "lens": lens,
                "statement": statement,
                "owner": owner,
                "risk": risk,
                "uncertainty": uncertainty,
                "priority_signal": assumption_priority_signal(risk, uncertainty),
                "justification": justification,
                "closes_gap": closes_gap,
                "risk_category": risk_category,
                "status": "ASSUMED",
            }
        )
    return validated


def assumption_rows(text: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or "---" in stripped:
            continue
        cells = parse_table_rows(stripped)[0]
        if len(cells) < 8 or not cells[0].startswith("ASM-"):
            continue
        if len(cells) >= 10:
            uncertainty = normalize_level(cells[5])
            priority_signal = cells[6]
            justification = cells[7]
            closes_gap = cells[8]
            status = cells[9]
        else:
            uncertainty = "med"
            priority_signal = assumption_priority_signal(normalize_level(cells[4]), uncertainty)
            justification = cells[5]
            closes_gap = cells[6]
            status = cells[7]
        risk = normalize_level(cells[4])
        risk_category = cells[10].strip().lower() if len(cells) >= 11 else ""
        if risk_category in {"-", "n/a"}:
            risk_category = ""
        rows.append(
            {
                "id": cells[0],
                "lens": cells[1],
                "statement": cells[2].replace("\\|", "|"),
                "owner": cells[3],
                "risk": risk,
                "uncertainty": uncertainty,
                "priority_signal": priority_signal,
                "justification": justification.replace("\\|", "|"),
                "closes_gap": "" if closes_gap in {"-", "N/A"} else closes_gap,
                "status": status,
                "risk_category": risk_category,
            }
        )
    return rows


def load_assumptions(project_id: str, path: Path | None = None) -> list[dict[str, str]]:
    path = path or layout.artifact_path(workspace_path(project_id), "assumptions")
    if not path.exists():
        return []
    return assumption_rows(path.read_text(encoding="utf-8"))


def assumption_projection_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    projected: list[dict[str, str]] = []
    for row in rows:
        if row.get("status", "").upper() != "ASSUMED":
            continue
        risk = normalize_level(row.get("risk"))
        uncertainty = normalize_level(row.get("uncertainty"))
        projected.append(
            {
                "id": row.get("id", ""),
                "statement": row.get("statement", ""),
                "risk": risk,
                "uncertainty": uncertainty,
                "priority_signal": assumption_priority_signal(risk, uncertainty),
                "owner": row.get("owner", ""),
                "closes_gap": row.get("closes_gap", ""),
                "status": row.get("status", ""),
                "basis_quote": row.get("justification", ""),
            }
        )
    order = {"high": 0, "med": 1, "low": 2}
    return sorted(
        projected,
        key=lambda row: (
            order.get(row.get("risk", "med"), 1),
            order.get(row.get("uncertainty", "med"), 1),
            row.get("id", ""),
        ),
    )


def _cheapest_test_texts(risk_category: str, language: str) -> list[str]:
    """Bilingual cheapest-test prompts, shaped by Cagan risk category (IMP-181/182)."""
    if language == "es":
        by_category = {
            "value": "Correr una entrevista corta de problema con el owner o un usuario real para confirmar la necesidad citada antes de comprometer alcance.",
            "usability": "Probar un prototipo de baja fidelidad del flujo citado con unos pocos usuarios objetivo antes de construirlo.",
            "viability": "Confirmar la restriccion de negocio citada (costo, pricing o respaldo del stakeholder) con el stakeholder dueno.",
            "feasibility": "Correr un spike tecnico acotado a la capacidad citada para confirmar que es construible.",
        }
        first = by_category.get(
            risk_category,
            "Confirmar la base citada directamente con el owner o la fuente antes de avanzar.",
        )
        second = "Buscar evidencia local que corrobore la base citada (fuentes, contexto de dominio, interacciones)."
        return [first, second]
    by_category = {
        "value": "Run a short problem interview with the owner or a real user to confirm the cited need before committing scope.",
        "usability": "Test a low-fidelity prototype of the cited flow with a few target users before building it.",
        "viability": "Confirm the cited business constraint (cost, pricing, or stakeholder buy-in) with the owning stakeholder.",
        "feasibility": "Run a timeboxed technical spike limited to the cited capability to confirm it is buildable.",
    }
    first = by_category.get(
        risk_category,
        "Confirm the cited basis directly with the owner or source before advancing.",
    )
    second = "Look for corroborating local evidence for the cited basis (sources, domain context, interactions)."
    return [first, second]


def candidate_experiments_for_assumption(
    assumption: dict[str, str], language: str = "en"
) -> list[dict[str, str]]:
    """Return cited, non-selected cheapest-test candidates for a prioritized assumption.

    Mirror of ``candidate_options_for_gap`` (IMP-113) for assumptions (IMP-182): only
    assumptions whose ``priority_signal`` is ``test before advancing`` and that carry a
    local cited basis get candidates. No basis => silence (never invents experiments).
    This never mutates the assumption; its status only moves through the existing
    channels (gap response, /sync, BA decision).
    """
    if str(assumption.get("status", "ASSUMED")).upper() != "ASSUMED":
        return []
    risk = normalize_level(assumption.get("risk"))
    uncertainty = normalize_level(assumption.get("uncertainty"))
    signal = assumption.get("priority_signal") or assumption_priority_signal(risk, uncertainty)
    if str(signal).strip().lower() != TEST_BEFORE_ADVANCING:
        return []
    basis = str(assumption.get("justification") or assumption.get("basis_quote") or "").strip()
    if not basis or basis.upper() == "N/A":
        return []
    risk_category = str(assumption.get("risk_category", "")).strip().lower()
    texts = _cheapest_test_texts(risk_category, language)
    return [
        {"label": chr(65 + idx), "text": text, "citation": basis}
        for idx, text in enumerate(texts)
    ]


def candidate_experiments_markdown(assumption: dict[str, str], language: str = "en") -> str:
    experiments = candidate_experiments_for_assumption(assumption, language)
    if not experiments:
        return ""
    assumption_id = assumption.get("id", "ASM-???")
    if language == "es":
        lines = [f"- {assumption_id}: candidatos de validacion barata citados (no seleccionados):"]
        for exp in experiments:
            lines.append(f"  - Opcion {exp['label']}: {exp['text']} Cita local: `{exp['citation']}`.")
        return "\n".join(lines)
    lines = [f"- {assumption_id}: cited cheapest-validation candidates (not selected):"]
    for exp in experiments:
        lines.append(f"  - Option {exp['label']}: {exp['text']} Local citation: `{exp['citation']}`.")
    return "\n".join(lines)


def cheapest_test_candidates(
    rows: list[dict[str, str]], language: str = "en"
) -> dict[str, list[dict[str, str]]]:
    """Map assumption id -> cited cheapest-test candidates for prioritized assumptions."""
    result: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        experiments = candidate_experiments_for_assumption(row, language)
        if experiments:
            result[row["id"]] = experiments
    return result


def render_cheapest_tests_section(rows: list[dict[str, str]], language: str = "en") -> str:
    blocks = [
        block
        for block in (candidate_experiments_markdown(row, language) for row in rows)
        if block
    ]
    if not blocks:
        return ""
    if language == "es":
        heading = "## Candidatos de validacion barata"
        intro = (
            "Para cada supuesto priorizado (`test before advancing`) con base citada, "
            "candidatos de la prueba mas barata para validarlo. No cambian el estado del "
            "supuesto: la ASM solo se mueve por respuesta de gap, /sync o decision del BA."
        )
    else:
        heading = "## Cheapest validation candidates"
        intro = (
            "For each prioritized assumption (`test before advancing`) with a cited basis, "
            "candidate cheapest tests to validate it. These never change the assumption's "
            "status: an ASM only moves through a gap response, /sync, or a BA decision."
        )
    return f"{heading}\n\n{intro}\n\n" + "\n".join(blocks)


def assumptions_projection(project_id: str) -> dict[str, Any]:
    rows = load_assumptions(project_id)
    assumptions = assumption_projection_rows(rows)
    high_risk = [row["id"] for row in assumptions if row.get("risk", "").lower() == "high"]
    test_before_advancing = [
        row["id"]
        for row in assumptions
        if row.get("risk") == "high" and row.get("uncertainty") == "high"
    ]
    cheapest = cheapest_test_candidates(rows)
    return {
        "project_id": project_id,
        "source": layout.rel("assumptions"),
        "source_of_truth": layout.rel("assumptions"),
        "artifact": layout.rel("assumptions_projection"),
        "assumptions": assumptions,
        "cheapest_test_candidates": cheapest,
        "summary": {
            "total_assumptions": len(rows),
            "assumed": len(assumptions),
            "high_risk_assumed": len(high_risk),
            "high_risk_assumption_ids": high_risk,
            "test_before_advancing": len(test_before_advancing),
            "test_before_advancing_ids": test_before_advancing,
            "cheapest_test_candidate_ids": sorted(cheapest),
        },
    }


def persist_assumptions_projection(project_id: str) -> Path:
    path = layout.artifact_path(workspace_path(project_id), "assumptions_projection")
    write_json(path, assumptions_projection(project_id))
    return path


def persist_assumptions(project_id: str, rows: list[dict[str, str]]) -> Path:
    path = layout.artifact_path(workspace_path(project_id), "assumptions")
    write_text(path, render_assumptions(project_id, rows))
    return path


def update_assumption_statuses(
    project_id: str,
    *,
    validated_gap_ids: set[str] | None = None,
    invalidated_assumption_ids: set[str] | None = None,
    evidence: str = "",
    source_id: str = "",
) -> dict[str, Any]:
    """Move governed assumptions when BA-owned evidence confirms or invalidates them."""
    rows = load_assumptions(project_id)
    if not rows:
        return {"validated": [], "invalidated": [], "path": None, "summary": summarize_assumptions([])}
    validated_gap_ids = {gap_id.upper() for gap_id in (validated_gap_ids or set())}
    invalidated_assumption_ids = {assumption_id.upper() for assumption_id in (invalidated_assumption_ids or set())}
    validated: list[str] = []
    invalidated: list[str] = []
    for row in rows:
        assumption_id = row.get("id", "").upper()
        closes_gap = row.get("closes_gap", "").upper()
        if assumption_id in invalidated_assumption_ids:
            if row.get("status") != "INVALIDATED":
                invalidated.append(assumption_id)
            row["status"] = "INVALIDATED"
        elif closes_gap and closes_gap in validated_gap_ids and row.get("status") == "ASSUMED":
            validated.append(assumption_id)
            row["status"] = "VALIDATED"
    path = persist_assumptions(project_id, rows) if validated or invalidated else layout.artifact_path(workspace_path(project_id), "assumptions")
    summary = summarize_assumptions(rows)
    update_state(project_id, assumption_summary=summary)
    reopened = reopen_gaps_for_invalidated(project_id, rows, set(invalidated)) if invalidated else []
    return {
        "validated": validated,
        "invalidated": invalidated,
        "reopened_gaps": reopened,
        "path": str(path.as_posix()),
        "summary": summary,
    }


def reopen_gaps_for_invalidated(project_id: str, rows: list[dict[str, str]], invalidated: set[str]) -> list[str]:
    """IMP-257: a gap an invalidated assumption held up opens again, keeping its previous closure on record."""
    from .core.io import write_text

    gaps_path = layout.artifact_path(workspace_path(project_id), "gaps")
    if not gaps_path.exists():
        return []
    held = {row.get("closes_gap", "").upper(): row["id"].upper() for row in rows
            if row["id"].upper() in invalidated and row.get("closes_gap")}
    gaps = [gap for gap in parse_gap_rows(gaps_path.read_text(encoding="utf-8")) if gap.get("id") != "NONE"]
    reopened: list[str] = []
    for gap in gaps:
        if str(gap.get("status", "")).upper() not in {"CLOSED", "PARTIALLY_CLOSED"}:
            continue
        note = gap.get("resolution_note", "") or ""
        cause = held.get(gap["id"].upper()) or next((asm for asm in invalidated if asm in note.upper()), None)
        if not cause:
            continue
        previous = f"{gap.get('closure_reason') or gap.get('status', '').lower()}: {note}".strip(": ")
        gap.update(status="OPEN", resolution_note=f"reopened: {cause} invalidated; previous closure kept: {previous}")
        gap.pop("closure_reason", None)
        reopened.append(gap["id"])
    if reopened:
        state = read_state(project_id, {})
        language = state.get("project_language") if state.get("project_language") in {"es", "en"} else "en"
        req_id = gaps[0].get("parent", "REQ-001").strip("`") if gaps else "REQ-001"
        write_text(gaps_path, render_gaps(project_id, gaps, req_id, language))
        counts = count_gaps(gaps)
        update_state(project_id, gap_counts=counts, readiness_stage=readiness_stage_after_gap_change(project_id, counts))
    return reopened


def _format_assumption_row(row: dict[str, str], *, include_category: bool) -> str:
    risk = normalize_level(row["risk"])
    uncertainty = normalize_level(row.get("uncertainty"))
    line = "| {id} | {lens} | {statement} | {owner} | {risk} | {uncertainty} | {priority_signal} | {justification} | {closes_gap} | {status} |".format(
        id=row["id"],
        lens=row["lens"],
        statement=escape_table(row["statement"]),
        owner=escape_table(row["owner"]),
        risk=risk,
        uncertainty=uncertainty,
        priority_signal=assumption_priority_signal(risk, uncertainty),
        justification=escape_table(row["justification"]),
        closes_gap=row.get("closes_gap") or "-",
        status=row.get("status", "ASSUMED"),
    )
    if not include_category:
        return line
    return f"{line[:-1]}| {row.get('risk_category') or '-'} |"


def _assumption_table(rows: list[dict[str, str]], *, include_category: bool) -> str:
    header = "| Assumption ID | Lens | Statement | Owner | Risk | Uncertainty | Priority Signal | Justification / Evidence | Closes Gap | Status |"
    separator = "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"
    if include_category:
        header = f"{header[:-1]}| Risk Category |"
        separator = f"{separator[:-1]}| --- |"
    body = "\n".join(_format_assumption_row(row, include_category=include_category) for row in rows) or (
        "| N/A | N/A | No assumptions registered. | N/A | N/A | N/A | N/A | N/A | N/A | N/A |"
        + (" N/A |" if include_category else "")
    )
    return f"{header}\n{separator}\n{body}"


def render_assumptions(project_id: str, rows: list[dict[str, str]]) -> str:
    intro = f"""# Assumptions - {project_id}

Governed assumptions are explicit BA-owned decisions used when a gap cannot be
confirmed yet but the team chooses to proceed with visible risk. They do not
turn uncertainty into confirmed scope. Each row has human owner, importance
(`risk`), uncertainty, local cited basis, and optional provisional gap link.
`high` risk plus `high` uncertainty is a non-blocking "test before advancing"
signal for BA prioritization.

"""
    tests_section = render_cheapest_tests_section(rows)
    tests_block = f"\n\n{tests_section}" if tests_section else ""

    if not any(row.get("risk_category") for row in rows):
        return intro + _assumption_table(rows, include_category=False) + tests_block + "\n"

    from .risk_category_registry import RISK_CATEGORY_ORDER, risk_category_label

    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(row.get("risk_category") or "", []).append(row)
    ordered_categories = [category for category in RISK_CATEGORY_ORDER if category in grouped]
    ordered_categories += [
        category for category in sorted(grouped) if category and category not in ordered_categories
    ]
    if "" in grouped:
        ordered_categories.append("")

    sections = [
        "Grouped by Cagan risk category (`risk_category`); rows without one are listed under Uncategorized.",
    ]
    for category in ordered_categories:
        label = risk_category_label(category) if category else "Uncategorized"
        sections.append(f"## {label}\n\n{_assumption_table(grouped[category], include_category=True)}")
    return intro + "\n\n".join(sections) + tests_block + "\n"


def summarize_assumptions(rows: list[dict[str, str]]) -> dict[str, Any]:
    by_risk = {"low": 0, "med": 0, "high": 0}
    by_uncertainty = {"low": 0, "med": 0, "high": 0}
    high_risk_blocking: list[str] = []
    test_before_advancing: list[str] = []
    by_lens: dict[str, int] = {}
    by_status: dict[str, int] = {}
    by_risk_category: dict[str, int] = {}
    for row in rows:
        risk = normalize_level(row.get("risk"))
        uncertainty = normalize_level(row.get("uncertainty"))
        by_risk[risk] = by_risk.get(risk, 0) + 1
        by_uncertainty[uncertainty] = by_uncertainty.get(uncertainty, 0) + 1
        by_lens[row.get("lens", "product")] = by_lens.get(row.get("lens", "product"), 0) + 1
        status = row.get("status", "ASSUMED").upper()
        by_status[status] = by_status.get(status, 0) + 1
        risk_category = row.get("risk_category") or "uncategorized"
        by_risk_category[risk_category] = by_risk_category.get(risk_category, 0) + 1
        if risk == "high" and row.get("closes_gap"):
            high_risk_blocking.append(row["closes_gap"])
        if risk == "high" and uncertainty == "high":
            test_before_advancing.append(row["id"])
    return {
        "total": len(rows),
        "by_risk": by_risk,
        "by_uncertainty": by_uncertainty,
        "by_lens": by_lens,
        "by_status": by_status,
        "by_risk_category": by_risk_category,
        "high_risk_gap_ids": sorted(set(high_risk_blocking)),
        "test_before_advancing_ids": sorted(set(test_before_advancing)),
    }


def assumptions_by_brief_section(project_id: str) -> dict[str, list[dict[str, str]]]:

    by_section: dict[str, list[dict[str, str]]] = {}
    for row in load_assumptions(project_id):
        section = brief_section_for_gap(row.get("closes_gap", ""))
        by_section.setdefault(section, []).append(row)
    return by_section


def render_assumption_bullets(rows: list[dict[str, str]], language: str = "en") -> str:
    if not rows:
        return ""
    label = "supuesto gobernado" if language == "es" else "governed assumption"
    return "\n".join(
        "- {statement} _({label}: `{id}`, owner: {owner}, risk: {risk}, basis: \"{justification}\")_".format(
            statement=row["statement"],
            label=label,
            id=row["id"],
            owner=row["owner"],
            risk=row["risk"],
            justification=row["justification"],
        )
        for row in rows
    )


def render_prd_assumption_rows(project_id: str) -> str:
    rows = load_assumptions(project_id)
    if not rows:
        return ""
    return "\n".join(
        f"| `{row['id']}` | {escape_table(row['statement'])} | {row['risk']} | {escape_table(row['owner'])} | {escape_table(row['justification'])} | `{row.get('closes_gap') or 'N/A'}` | {row.get('status', 'ASSUMED')} |"
        for row in rows
    )


# D-34: an assumption of the project cannot close a question that is already closed
_CLOSED_TARGET_TEXT = {
    "es": "{asm}: closes_gap {gap} ya está CERRADO; un supuesto no puede cerrarlo de nuevo.",
    "en": "{asm}: closes_gap {gap} is already CLOSED; an assumption cannot close it again.",
}
_CLOSED_TARGET_STEP = {  # B1: /gaps --disposition is refused on checklist gaps; /resolve-gaps reopens any gap
    "es": "dejá el supuesto sin closes_gap o reabrí el gap con /resolve-gaps {project} --source RESPUESTAS "
          "(una sección ### {gap} con `Closure reason: reopened_false_premise`)",
    "en": "leave the assumption without closes_gap or reopen the gap with /resolve-gaps {project} --source ANSWERS "
          "(a ### {gap} section with `Closure reason: reopened_false_premise`)",
}


def _refuse_closed_gap_targets(project_id: str, rows: list[dict[str, Any]], gaps_path: Path) -> None:
    closed = {str(g.get("id", "")).strip("`").upper() for g in parse_gap_rows(gaps_path.read_text(encoding="utf-8"))
              if str(g.get("status", "")).strip("`").upper() == "CLOSED"}
    for row in rows:
        gap = str(row.get("closes_gap") or "").upper()
        if gap and gap in closed:
            from .core.text import project_language

            language = project_language(project_id)
            raise AssumptionError(
                _CLOSED_TARGET_TEXT[language].format(asm=row["id"], gap=gap),
                next_step=_CLOSED_TARGET_STEP[language].format(project=project_id, gap=gap))


def apply_assumptions(project_id: str, source: Path) -> dict[str, Any]:
    base = workspace_path(project_id)
    if not base.exists():
        raise AssumptionError(f"Workspace not found: {project_id}")
    gaps_path = layout.artifact_path(base, "gaps")
    if not gaps_path.exists():
        raise AssumptionError(f"Cannot register assumptions before /ingest creates {layout.rel('gaps')}.", gate=True)
    data = load_assumption_source(source)
    # IMP-342: validated as written; stored and rendered redacted and neutralized
    rows = sanitize_payload(base, validate_assumptions(data, assumption_grounding_text(base)))
    assumption_path = layout.artifact_path(base, "assumptions")
    existing = load_assumptions(project_id)
    existing_ids = {row["id"] for row in existing}
    accepted = [row for row in rows if row["id"] not in existing_ids]
    _refuse_closed_gap_targets(project_id, accepted, gaps_path)
    skipped = [row["id"] for row in rows if row["id"] in existing_ids]
    merged = existing + accepted
    write_text(assumption_path, render_assumptions(project_id, merged))

    source_dir = layout.artifact_path(base, "assumptions_payload_dir")
    source_dir.mkdir(parents=True, exist_ok=True)
    archived = unique_path(source_dir / f"{source.stem}.json")
    archive_payload(base, source, archived)

    assumption_id = add_node(
        project_id,
        "DISC",
        "assumption_register",
        assumption_path,
        "Governed assumptions register",
        domain="product",
    )
    graph_nodes = load_graph(project_id).get("nodes", [])
    for gap_node in [node for node in graph_nodes if node.get("type") == "gap_report"]:
        add_edge(project_id, assumption_id, gap_node["id"], "provisionally_addresses")
    for raw_node in [node for node in graph_nodes if node.get("type") == "raw_input"]:
        add_edge(project_id, raw_node["id"], assumption_id, "basis_for_assumption")

    broker = shared_broker(project_id)
    broker.index_artifact(
        assumption_id,
        "assumption_register",
        assumption_path,
        assumption_path.read_text(encoding="utf-8"),
        trace_ids=[assumption_id],
    )
    summary = summarize_assumptions(merged)
    projection_path = persist_assumptions_projection(project_id)
    state = read_json(state_path(project_id), {})
    updates = {
        "last_assumption_id": assumption_id,
        "assumption_summary": summary,
        "last_assumption_source": str(archived.as_posix()),
    }
    artifacts = dict(state.get("artifacts", {}))
    artifacts["assumptions"] = str(assumption_path.as_posix())
    artifacts["assumptions_projection"] = str(projection_path.as_posix())
    updates["artifacts"] = artifacts
    update_state(project_id, **updates)
    from .discovery import refresh_knowledge_ledger

    ledger = refresh_knowledge_ledger(project_id, broker)
    update_state(project_id, knowledge_ledger_summary=ledger["payload"].get("summary", {}))
    return {
        "project_id": project_id,
        "assumption_id": assumption_id,
        "path": str(assumption_path.as_posix()),
        "knowledge_state": str(ledger["md_path"].as_posix()),
        "accepted": [row["id"] for row in accepted],
        "skipped_duplicates": skipped,
        "assumption_summary": summary,
    }


def escape_table(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()
