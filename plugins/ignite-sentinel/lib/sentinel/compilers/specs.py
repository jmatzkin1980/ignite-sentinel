"""Specs compiler and Spec Unit helpers."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..core import layout
from ..core.markdown import table_cell
from ..core.graph import add_edge, add_node
from ..core.markdown import frontmatter_list, parse_frontmatter, parse_table_rows
from ..decided_values import render_decided_values
from ..deltas import DeltaStatus, delta_marker
from ..memory import shared_broker
from ..workspace import read_json, state_path, update_state, workspace_path, write_json
from .prd import (
    EARS_REQUIREMENT_ID_RE, OUT_OF_FORCE_HEADING, SPECS_CONTEXT_PACK, SPECS_TRACE_TYPES, ears_trace_ids, graph_trace_ids,
    out_of_force_lines, render_ears_requirements_table, render_out_of_force_note, render_prd_section_context,
    requirements_source_ref,
)
from ..core.io import remove, write_text


def _change_unit_files(base: Path) -> list[Path]:
    """The unit files of every change of the workspace, in path order: each change resolves through `layout` with `change=`
    (the changes of its state, plus, in the 0.5x layout, any folder of a change not in the state: never a glob of a legacy shape)."""
    from ..change_requirements import known_change_ids

    ids = set(known_change_ids(base))
    if layout.ACTIVE == "legacy":
        ids |= {path.name for path in layout.artifact_path(base, "specs_dir").glob("CHG-*") if path.is_dir()}
    return sorted(path for cid in ids for path in layout.artifact_path(base, "units_dir", change=cid).glob("SPEC-U-*.md"))


def spec_unit_snapshot(base: Path) -> dict[str, dict[str, Any]]:
    units_dir = layout.artifact_path(base, "units_dir")
    if not units_dir.exists():
        return {}
    snapshot: dict[str, dict[str, Any]] = {}
    for path in sorted(units_dir.glob("SPEC-U-*.md")):
        text = path.read_text(encoding="utf-8")
        unit_id = path.stem
        snapshot[unit_id] = {
            "id": unit_id,
            "path": path,
            "text": text,
            "frontmatter": parse_frontmatter(text),
        }
    return snapshot


def read_spec_units(project_id: str) -> list[dict[str, Any]]:
    base = workspace_path(project_id)
    units_dir = layout.artifact_path(base, "units_dir")
    units: list[dict[str, Any]] = []
    for path in sorted(units_dir.glob("SPEC-U-*.md")) if units_dir.exists() else []:
        text = path.read_text(encoding="utf-8")
        frontmatter = parse_frontmatter(text)
        unit_id = str(frontmatter.get("id", path.stem)).strip()
        if not re.match(r"^SPEC-U-\d{3}$", unit_id):
            continue
        status = str(frontmatter.get("status", "")).strip().lower()
        if status and status not in {"evidence-backed", "confirmed", "ready"}:
            continue
        units.append(
            {
                "id": unit_id,
                "title": spec_unit_title(text, unit_id),
                "status": status or "evidence-backed",
                "path": path,
                "relative_path": path.relative_to(base).as_posix(),
                "trace_ids": [str(item) for item in frontmatter.get("trace_ids", []) if str(item).strip()],
                "ears": [str(item) for item in frontmatter.get("ears", []) if str(item).strip()],
                "sources": [str(item) for item in frontmatter.get("sources", []) if str(item).strip()],
                "statement": spec_unit_statement(text),
                "pattern": spec_unit_pattern(text),
                "replaced_by": str(frontmatter.get("replaced_by", "")).strip(),
                "retired_by": str(frontmatter.get("retired_by", "")).strip(),
                "pending_decision": str(frontmatter.get("pending_decision", "")).strip(),
            }
        )
    return units


_EARS_SOURCE_RE = re.compile(r"^`?(GAP-[A-Z0-9-]+)`?\s*/\s*`?([A-Z]+-\d+)`?$")


def project_backlog_exists(base: Path) -> bool:
    """The PROJECT backlog has stories: `US-*.md` that a change wrote (`change:` in the front matter) do not count."""
    for path in layout.artifact_path(base, "backlog_dir").glob("US-*.md"):
        try:
            if not str(parse_frontmatter(path.read_text(encoding="utf-8")).get("change", "")).strip():
                return True
        except OSError:
            continue
    return False


def replaced_ears_rows(rows: list[dict[str, Any]], stamped: set[str] | None = None, explicit: dict[str, str] | None = None,
                       asked: set[str] | None = None) -> dict[str, str]:
    """IMP-439 (D-15): which EARS row a later answer to the same question replaced: {old id: new id}.

    A question answered again after it was reopened adds rows under the same gap id and a newer record id. Which rows a new
    answer replaces is the BA's answer to a `GAP-COV-*` question, carried in `explicit` ({old id: new id}, matched by
    statement text): H29-02 (0.52.0, SC-02) asks for every re-answer of a gap with rules in force (fewer, the same count or
    more), so a new answer is never paired by position. LEGACY ONLY: a stamped record written before 0.52.0 with the SAME
    NUMBER OF RULES OR MORE than the one before still replaces that one's rows paired by position (the 0.43.0 behavior), so
    old workspaces keep what they decided; IMP-441 (D-43): with FEWER, it never pairs.

    Final review I-2: the decision is made at answer time. With `stamped` (the row ids recorded after the first project
    backlog), only a record whose rows are stamped replaces the one before it; unstamped rows (answers before the first
    backlog, workspaces of 0.42.0, a coverage question not answered A) never pair. `None` pairs every record.

    IMP-449 (H28-13): `asked` holds the rows a coverage question asked about (its `new` rows). A record made of them never
    pairs by position with the record before it, whatever its count: only the BA's answer (`explicit`) replaces.
    """
    by_gap: dict[str, dict[str, list[str]]] = {}
    for row in rows:
        found = _EARS_SOURCE_RE.match(str(row.get("source", "")).strip())
        if found:
            by_gap.setdefault(found.group(1), {}).setdefault(found.group(2), []).append(str(row.get("id", "")))
    replaced: dict[str, str] = {}
    for records in by_gap.values():
        groups = list(records.values())
        for older, newer in zip(groups, groups[1:]):
            if stamped is not None and not all(row_id in stamped for row_id in newer):
                continue
            if asked and any(row_id in asked for row_id in newer):
                continue  # the record answered a coverage question: never paired by position
            if len(newer) < len(older):
                continue  # covers less: asked (`GAP-COV-*`), never paired by position
            if explicit and all(row_id in explicit for row_id in older):
                continue  # early review M-2: every older rule was already replaced or retired by an answer
            for index, old_id in enumerate(older):
                replaced[old_id] = newer[index]
    known = {str(row.get("id", "")) for row in rows}
    replaced.update({old: new for old, new in (explicit or {}).items() if old in known and new in known})
    return replaced


def spec_unit_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip() or fallback
    return fallback


def spec_unit_statement(text: str) -> str:
    in_requirement = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            in_requirement = line in {"## Normalized Requirement", "## Requisito normalizado"}
            continue
        if not in_requirement or not line.startswith("|"):
            continue
        cells = parse_table_rows(line)[0]
        if len(cells) < 2 or cells[0] in {"EARS ID", "ID EARS", "---"}:
            continue
        return cells[1]
    return ""


def spec_unit_pattern(text: str) -> str:
    for line in text.splitlines():
        if line.startswith(("- Pattern:", "- Patrón:")):
            return line.split(":", 1)[1].strip().strip("`")
    return ""


def record_spec_unit_delta(
    project_id: str,
    previous_units: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    if not previous_units:
        return None
    base = workspace_path(project_id)
    current_snapshot = spec_unit_snapshot(base)
    all_ids = sorted(set(previous_units) | set(current_snapshot))
    entries: list[dict[str, Any]] = []
    for unit_id in all_ids:
        previous = previous_units.get(unit_id)
        current = current_snapshot.get(unit_id)
        if previous and not current:
            status = DeltaStatus.REMOVED.value
        elif current and not previous:
            status = DeltaStatus.ADDED.value
        elif previous and current and previous["text"] != current["text"]:
            status = DeltaStatus.MODIFIED.value
        else:
            status = DeltaStatus.UNCHANGED.value
        entries.append(spec_unit_delta_entry(unit_id, status, previous, current))
    changed = [entry for entry in entries if entry["status"] != DeltaStatus.UNCHANGED.value]
    path, delta_id = write_spec_unit_delta_report(project_id, entries, changed)
    update_implementation_readiness_stale_units(project_id, changed, path)
    update_state(
        project_id,
        stale_spec_units=changed,
        last_spec_unit_delta_id=delta_id,
        last_spec_unit_delta_path=str(path.as_posix()),
    )
    return {"path": path, "delta_id": delta_id, "entries": entries, "changed": changed}


def spec_unit_delta_entry(
    unit_id: str,
    status: str,
    previous: dict[str, Any] | None,
    current: dict[str, Any] | None,
) -> dict[str, Any]:
    previous_fm = previous.get("frontmatter", {}) if previous else {}
    current_fm = current.get("frontmatter", {}) if current else {}
    frontmatter_changes = changed_frontmatter_fields(previous_fm, current_fm)
    return {
        "unit_id": unit_id,
        "status": status,
        "path": spec_unit_relative_path(current or previous),
        "frontmatter_changes": frontmatter_changes,
        "previous_ears": previous_fm.get("ears", []) if previous_fm else [],
        "current_ears": current_fm.get("ears", []) if current_fm else [],
        "previous_sources": previous_fm.get("sources", []) if previous_fm else [],
        "current_sources": current_fm.get("sources", []) if current_fm else [],
    }


def changed_frontmatter_fields(previous: dict[str, Any], current: dict[str, Any]) -> list[str]:
    keys = sorted(set(previous) | set(current))
    return [key for key in keys if previous.get(key) != current.get(key)]


def spec_unit_relative_path(unit: dict[str, Any] | None) -> str:
    if not unit:
        return ""
    path = Path(str(unit.get("path", ""))).as_posix()
    # workspace-relative from the specs folder; v2: a change's unit keeps its `4_changes/<id>/` prefix
    markers = [layout.rel("specs_dir") + "/", *([layout.DOORS[3] + "/"] if layout.ACTIVE != "legacy" else [])]
    found = [index for marker in markers for index in [path.find(marker)] if index == 0 or (index > 0 and path[index - 1] == "/")]
    return path[min(found):] if found else path


def write_spec_unit_delta_report(
    project_id: str,
    entries: list[dict[str, Any]],
    changed: list[dict[str, Any]],
) -> tuple[Path, str]:
    base = workspace_path(project_id)
    out_dir = layout.artifact_path(base, "regeneration_dir")
    out_dir.mkdir(parents=True, exist_ok=True)
    state = read_json(state_path(project_id), {})
    change_id = state.get("last_change_id") or "N/A"
    existing = sorted(out_dir.glob("*.md"))
    path = out_dir / f"regen-{len(existing) + 1:03d}-spec-units-delta.md"

    def rows(items: list[dict[str, Any]]) -> str:
        if not items:
            return "| N/A | N/A | N/A | N/A | N/A | N/A |"
        rendered = []
        for item in items:
            rendered.append(
                "| {unit} | {status} | {frontmatter} | {ears} | {sources} | `{path}` |".format(
                    unit=f"`{item['unit_id']}`",
                    status=delta_marker(item["status"]),
                    frontmatter=", ".join(f"`{field}`" for field in item["frontmatter_changes"]) or "none",
                    ears=delta_value(item["previous_ears"], item["current_ears"]),
                    sources=delta_value(item["previous_sources"], item["current_sources"]),
                    path=item["path"],
                )
            )
        return "\n".join(rendered)

    write_text(path, f"""# Spec Unit Delta - {project_id}

- Project: `{project_id}`
- Triggering change: `{change_id}`
- Changed units: {len(changed)}
- Total units compared: {len(entries)}

## Changed Units

| Unit | Status | Frontmatter Changes | EARS Delta | Source Pointer Delta | Path |
| --- | --- | --- | --- | --- | --- |
{rows(changed)}

## Full Unit Status

| Unit | Status | Frontmatter Changes | EARS Delta | Source Pointer Delta | Path |
| --- | --- | --- | --- | --- | --- |
{rows(entries)}

Use this report to decide which backlog stories or implementation readiness entries need review after regenerating specs. Workspace artifacts remain the source of truth.
""")
    delta_id = add_node(project_id, "DEC", "regeneration_diff", path, "Spec unit regeneration delta", domain="product")
    if change_id != "N/A":
        add_edge(project_id, change_id, delta_id, "triggers_regeneration")
    shared_broker(project_id).index_artifact(
        delta_id,
        "regeneration_diff",
        path,
        path.read_text(encoding="utf-8"),
        domain="product",
        trace_ids=[delta_id] if change_id == "N/A" else [change_id, delta_id],
    )
    return path, delta_id


def delta_value(previous: Any, current: Any) -> str:
    previous_values = previous if isinstance(previous, list) else ([] if previous in (None, "") else [str(previous)])
    current_values = current if isinstance(current, list) else ([] if current in (None, "") else [str(current)])
    if previous_values == current_values:
        return ", ".join(f"`{item}`" for item in current_values) or "none"
    old = ", ".join(f"`{item}`" for item in previous_values) or "none"
    new = ", ".join(f"`{item}`" for item in current_values) or "none"
    return f"{old} -> {new}"


def update_implementation_readiness_stale_units(project_id: str, changed: list[dict[str, Any]], delta_path: Path) -> None:
    path = layout.artifact_path(workspace_path(project_id), "implementation_readiness")
    if not path.exists():
        return
    pack = read_json(path, {})
    if not isinstance(pack, dict):
        return
    pack["stale_spec_units"] = [
        {
            "unit_id": item["unit_id"],
            "status": item["status"],
            "path": item["path"],
            "delta_report": delta_path.relative_to(workspace_path(project_id)).as_posix(),
        }
        for item in changed
    ]
    write_json(path, pack)


def rules_out_of_force(project_id: str, rows: list[dict[str, Any]], reconcile: bool = True) -> dict[str, dict[str, str]]:
    """H29-04 (0.52.0, SC-07): {rule: why} of the EARS rows of `rows` an answer replaced or retired, read once per `/specs`.

    `why` is `{"pending": GAP-COV id, "question"}` (0.52.0 release review I-1: a rule an open replace-or-complement
    question holds, `coverage_question.pending_rules`: neither confirmed nor out of force for good), or
    `{"replaced_by": new rule, "question": GAP-COV id or ""}` (replaced: `replaced_ears_rows` with the stamped
    rows, the answers A and the asked rows; a legacy position pairing has no question) or `{"retired_by": GAP-COV id,
    "question", "cause", "cause_ref", "explicit"}` (retired with nothing in its place: `coverage_question.retired_rules`).
    Replaced wins over retired, as on the unit files. `write_spec_units` marks the units from it; specs.md, the PRD and
    requirements.md list the rules from it, so the four never disagree. `reconcile=False` (the backlog context) only reads:
    `reconcile_legacy_pairs` writes, and runs at `/specs` alone."""
    # owner decision 1 + review I-2: stamping (`ears_after_backlog`) starts after the first project backlog; H29-02: a new
    # re-answer is asked (`GAP-COV-*`) before and after it, and only legacy stamped records still pair by position
    from ..core.text import project_language
    from ..coverage_question import answered_rules, asked_rows, explicit_replacements, pending_rules, reconcile_legacy_pairs, retired_rules

    if reconcile:
        reconcile_legacy_pairs(project_id, rows, project_language(project_id))  # final review I-1: 0.43.0 paired by position
    stamped = {str(item) for item in read_json(state_path(project_id), {}).get("ears_after_backlog", [])}
    answered = answered_rules(project_id)
    explicit = explicit_replacements(project_id)
    known = {str(row.get("id", "")) for row in rows if isinstance(row, dict)}
    out: dict[str, dict[str, str]] = {}
    for old, new in replaced_ears_rows(rows, stamped, explicit, asked_rows(project_id)).items():
        question = answered[old]["question"] if answered.get(old, {}).get("by") == new else ""
        out[old] = {"replaced_by": new, "question": question}
    for rule, question in retired_rules(project_id).items():
        if rule in known and rule not in out:
            found = answered.get(rule, {})
            out[rule] = {"retired_by": question, "question": question, "cause": found.get("cause", ""),
                         "cause_ref": found.get("cause_ref", ""), "explicit": found.get("explicit", "")}
    for rule, question in pending_rules(project_id).items():  # release review I-1: held by an open question, not confirmed
        if rule in known and rule not in out:
            out[rule] = {"pending": question, "question": question}
    return out


def write_spec_units(project_id: str, context: dict[str, object], source_name: str) -> list[dict[str, object]]:
    base = workspace_path(project_id)
    units_dir = layout.artifact_path(base, "units_dir")
    units_dir.mkdir(parents=True, exist_ok=True)
    units = build_spec_units(context, source_name, _registry_ids(project_id, context, base))
    from ..core.text import project_language

    out = context.get("ears_out_of_force") if isinstance(context, dict) else None
    if not isinstance(out, dict):  # a caller that did not set it on the context (`/specs` does, before the PRD)
        out = rules_out_of_force(project_id, context.get("ears_requirements", []) if isinstance(context, dict) else [])
    replaced = {rule: why["replaced_by"] for rule, why in out.items() if why.get("replaced_by")}
    unit_of = {str(ears): str(unit["id"]) for unit in units for ears in unit.get("ears", [])}
    for unit in units:  # a rule answered again: the old unit points at the one that replaced it
        newer = next((unit_of[replaced[str(e)]] for e in unit.get("ears", []) if str(e) in replaced and replaced[str(e)] in unit_of), "")
        if newer and newer != unit["id"]:
            unit["replaced_by"] = newer
    retired = {rule: why["retired_by"] for rule, why in out.items() if why.get("retired_by")}
    for unit in units:  # IMP-450: a rule an answer A retired with no successor: the unit says which question retired it
        ears = [str(e) for e in unit.get("ears", [])]
        if ears and not unit.get("replaced_by") and all(e in retired for e in ears):
            unit["retired_by"] = retired[ears[0]]
    pending = {rule: why["pending"] for rule, why in out.items() if why.get("pending")}
    for unit in units:  # release review I-1: an open question holds the rule; no story is built from it until it is answered
        ears = [str(e) for e in unit.get("ears", [])]
        if ears and not unit.get("replaced_by") and not unit.get("retired_by") and all(e in pending for e in ears):
            unit["pending_decision"] = pending[ears[0]]
    active_paths: set[Path] = set()
    language = project_language(project_id)  # IMP-450 (final review M-4): in the project language, like a change unit
    for unit in units:
        path = units_dir / f"{unit['id']}.md"
        unit["path"] = path
        write_text(path, render_spec_unit(project_id, unit, language))
        active_paths.add(path)
    for stale in units_dir.glob("SPEC-U-*.md"):
        if stale not in active_paths:
            remove(stale)
    return units


def ensure_spec_unit_ids_seeded(project_id: str, base: Path) -> None:
    """Seed the SPEC-U family from the project units on disk, once, before any id is assigned."""
    from .. import id_registry

    if id_registry.family_seeded(project_id, "SPEC-U"):
        return
    existing = {
        str(ears): unit_id
        for unit_id, item in spec_unit_snapshot(base).items()
        for ears in item["frontmatter"].get("ears", [])
        if str(ears).strip()
    }
    # the change units too, so a lost or corrupt registry never re-issues a change's ids
    for path in _change_unit_files(base):
        front = parse_frontmatter(path.read_text(encoding="utf-8"))
        unit_id = str(front.get("id", path.stem)).strip() or path.stem
        for ears in front.get("ears", []):
            if str(ears).strip():
                existing.setdefault(str(ears), unit_id)
    id_registry.seed_family(project_id, "SPEC-U", existing)


def _registry_ids(project_id: str, context: dict[str, object], base: Path) -> dict[str, str] | None:
    """Stable SPEC-U ids per EARS row once the workspace has changes; None keeps positional ids."""
    from .. import id_registry

    if not id_registry.registry_active(project_id):
        return None
    ensure_spec_unit_ids_seeded(project_id, base)
    keys = []
    for row in context.get("ears_requirements", []) if isinstance(context, dict) else []:
        if isinstance(row, dict):
            ears_id = str(row.get("id", "")).strip()
            if EARS_REQUIREMENT_ID_RE.match(ears_id) and str(row.get("statement", "")).strip():
                keys.append(ears_id)
    return id_registry.assign_ids(project_id, "SPEC-U", keys)


def build_spec_units(context: dict[str, object], source_name: str, ids: dict[str, str] | None = None) -> list[dict[str, object]]:
    rows = context.get("ears_requirements", []) if isinstance(context, dict) else []
    if not isinstance(rows, list):
        return []
    units: list[dict[str, object]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        ears_id = str(row.get("id", "")).strip()
        statement = str(row.get("statement", "")).strip()
        if not EARS_REQUIREMENT_ID_RE.match(ears_id) or not statement:
            continue
        unit_id = ids[ears_id] if ids is not None else f"SPEC-U-{len(units) + 1:03d}"
        units.append(
            {
                "id": unit_id,
                "title": f"{unit_id} - {ears_id}",
                "status": "evidence-backed",
                "trace_ids": ["REQ-001", "PRD-001", "SPEC-001", ears_id],
                "ears": [ears_id],
                "sources": [
                    layout.rel("requirements") + "#normalized-requirements-ears",
                    requirements_source_ref(source_name),
                    layout.rel("prd") + "#4-functional-requirements",
                ],
                "pattern": str(row.get("pattern", "")).strip(),
                "statement": statement,
                "source": str(row.get("source", "")).strip(),
            }
        )
    return units


UNIT_LABELS = {
    "en": {
        "evidence": "Evidence Basis", "source": "Source", "anchor": "Anchor", "pointer": "Pointer",
        "no_source": "No source anchor was available.", "requirement": "Normalized Requirement",
        "ears_id": "EARS ID", "statement": "Statement", "no_ears": "No confirmed EARS row was available.",
        "execution": "Execution Pointer", "project": "Project", "pattern": "Pattern", "answer": "Source answer",
        "replaced": "Replaced by {unit}: a later answer to the same question changed this rule; do not build from this unit.",
        "retired": "Retired by {gap}: the answer to that question retired this rule with nothing in its place; do not build from this unit.",
        "pending": "Pending decision ({gap}): the question asks whether a re-answer replaces or complements this rule; do not build from this unit until it is answered.",
        "bounded": ("Use this unit as the bounded execution context for backlog slicing. Retrieve domain context only for "
                    "the surfaces, risks, and validation evidence needed by this statement."),
        "missing": ("Missing implementation detail remains a `GAP-*` or `[PENDING DOMAIN CONTEXT]`; do not infer "
                    "contracts, screens, data ownership, or rollout from this unit alone."),
    },
    "es": {
        "evidence": "Base de evidencia", "source": "Fuente", "anchor": "Ancla", "pointer": "Puntero",
        "no_source": "No había ancla de fuente.", "requirement": "Requisito normalizado",
        "ears_id": "ID EARS", "statement": "Enunciado", "no_ears": "No había fila EARS confirmada.",
        "execution": "Puntero de ejecución", "project": "Proyecto", "pattern": "Patrón", "answer": "Respuesta de origen",
        "replaced": "Reemplazada por {unit}: una respuesta posterior a la misma pregunta cambió esta regla; no construyas desde esta unidad.",
        "retired": "Retirada por {gap}: la respuesta a esa pregunta retiró esta regla sin nada en su lugar; no construyas desde esta unidad.",
        "pending": "Pendiente de decisión ({gap}): la pregunta pide decidir si una nueva respuesta reemplaza o complementa esta regla; no construyas desde esta unidad hasta responderla.",
        "bounded": ("Usá esta unidad como el contexto de ejecución acotado para cortar el backlog. Recuperá contexto de "
                    "dominio sólo para las superficies, riesgos y evidencia de validación que pide este enunciado."),
        "missing": ("El detalle de implementación que falte sigue siendo un `GAP-*` o `[PENDING DOMAIN CONTEXT]`; no "
                    "infieras contratos, pantallas, dueños de datos ni despliegue sólo desde esta unidad."),
    },
}


def render_spec_unit(project_id: str, unit: dict[str, object], language: str = "en") -> str:
    lab = UNIT_LABELS.get(language, UNIT_LABELS["en"])
    trace_ids = [str(item) for item in unit.get("trace_ids", []) if str(item).strip()]
    ears_ids = [str(item) for item in unit.get("ears", []) if str(item).strip()]
    sources = [str(item) for item in unit.get("sources", []) if str(item).strip()]
    source_rows = "\n".join(f"| `{source}` | {lab['pointer']} |" for source in sources)
    ears_rows = "\n".join(f"| `{ears_id}` | {table_cell(str(unit.get('statement', '')), 280)} |" for ears_id in ears_ids)
    change_lines = ""
    if unit.get("change"):
        change_lines = f"change: {unit['change']}\ndelta: {unit.get('delta', '')}\n"
        surfaces = [str(item) for item in unit.get("surfaces", []) if str(item).strip()]
        if surfaces:
            change_lines += f"surfaces:\n{frontmatter_list(surfaces)}\n"
    replaced_line = f"replaced_by: {unit['replaced_by']}\n" if unit.get("replaced_by") else ""
    replaced_body = f"- {lab['replaced'].format(unit=unit['replaced_by'])}\n" if unit.get("replaced_by") else ""
    if unit.get("retired_by"):  # IMP-450: retired with no successor
        replaced_line += f"retired_by: {unit['retired_by']}\n"
        replaced_body += f"- {lab['retired'].format(gap=unit['retired_by'])}\n"
    if unit.get("pending_decision"):  # release review I-1: an open GAP-COV question holds the rule
        replaced_line += f"pending_decision: {unit['pending_decision']}\n"
        replaced_body += f"- {lab['pending'].format(gap=unit['pending_decision'])}\n"
    return f"""---
id: {unit['id']}
status: {unit['status']}
{replaced_line}{change_lines}trace_ids:
{frontmatter_list(trace_ids)}
ears:
{frontmatter_list(ears_ids)}
sources:
{frontmatter_list(sources)}
---

# {unit['title']}

## {lab['evidence']}

| {lab['source']} | {lab['anchor']} |
| --- | --- |
{source_rows or "| `[PENDING INPUT]` | " + lab['no_source'] + " |"}

## {lab['requirement']}

| {lab['ears_id']} | {lab['statement']} |
| --- | --- |
{ears_rows or "| `[PENDING INPUT]` | " + lab['no_ears'] + " |"}

## {lab['execution']}

- {lab['project']}: `{project_id}`
- {lab['pattern']}: `{unit.get('pattern', 'unknown')}`
- {lab['answer']}: {unit.get('source', f"`{layout.rel('requirements')}`")}
{replaced_body}- {lab['bounded']}
- {lab['missing']}
"""


def unit_mark(unit: dict[str, object]) -> str:
    """H29-04: the prefix the spec-units index gives a unit an answer replaced or retired, or an open question holds
    (release review I-1); '' for a unit in force."""
    if unit.get("replaced_by"):
        return f"**Replaced by `{unit['replaced_by']}`; do not build from this unit.** "
    if unit.get("retired_by"):
        return f"**Retired by `{unit['retired_by']}`; do not build from this unit.** "
    if unit.get("pending_decision"):  # release review I-1
        return f"**Pending decision (`{unit['pending_decision']}`); do not build from this unit until it is answered.** "
    return ""


def render_spec_units_index(spec_units: list[dict[str, object]] | None) -> str:
    if not spec_units:
        return "`[PENDING INPUT]` - no evidence-backed spec units exist yet. Confirm EARS rows or source-backed functional statements before treating specs as decomposed."
    rows = []
    for unit in spec_units:
        ears = ", ".join(f"`{item}`" for item in unit.get("ears", [])) or "`N/A`"
        path = Path(str(unit.get("path", ""))).as_posix()
        marker = layout.rel("specs_dir") + "/"
        if marker in path:
            path = path[path.index(marker) :]
        rows.append(f"| `{unit['id']}` | {unit_mark(unit)}{table_cell(str(unit.get('statement', '')), 180)} | {ears} | `{path}` |")
    return "| Unit ID | Execution Slice | EARS Trace | File |\n| --- | --- | --- | --- |\n" + "\n".join(rows)


def render_backlog_seed_rows(spec_units: list[dict[str, object]] | None) -> str:
    if not spec_units:
        return "| `[PENDING INPUT]` | No evidence-backed unit exists yet. Resolve functional/acceptance evidence before deriving backlog items. | Follow-up | `GAP-PRD-FR-AC` |"
    rows = []
    for unit in spec_units:
        if unit_mark(unit):  # H29-04: a replaced or retired unit seeds nothing
            continue
        ears = ", ".join(f"`{item}`" for item in unit.get("ears", [])) or "`N/A`"
        rows.append(
            f"| `{unit['id']}` | Slice the behavior described by this unit into the smallest meaningful value story. | User Story Candidate | {ears} |"
        )
    # M-5: every unit is out of force: say so, not "no unit exists yet"
    return "\n".join(rows) or "| `N/A` | Every spec unit is retired, replaced or pending a decision; nothing to seed. | Follow-up | `N/A` |"


def render_specs(project_id: str, req_text: str, context: dict[str, object], source_name: str, spec_units: list[dict[str, object]] | None = None) -> str:
    ears_block = render_ears_requirements_table(context)
    ears_ids = ears_trace_ids(context)
    ears_trace = ", ".join(f"`{item}`" for item in ears_ids) or "`N/A`"
    unit_index = render_spec_units_index(spec_units)
    out_of_force = render_out_of_force_note(context, "en", "##")  # H29-04: specs.md is in English; a section of its own
    out_of_force = f"\n{out_of_force}" if out_of_force else ""
    # H29-08: the values a confirmed decision settled; specs.md is in English, and nothing is written when there is none
    decided = context.get("decided_values", []) if isinstance(context, dict) else []
    decided_block = "\n".join(render_decided_values(decided if isinstance(decided, list) else [], "en", "##"))
    decided_block = f"\n{decided_block}" if decided_block else ""
    return f"""# Specs - {project_id}

## Spec Contract

- Purpose: provide an agent-friendly execution contract for backlog generation.
- Human PRD: `{layout.rel('prd')}`
- Mature source: `{requirements_source_ref(source_name)}`
- Trace anchors: `REQ-001`, `PRD-001`, `SPEC-001`
- Context pack: `{SPECS_CONTEXT_PACK}`
- Rule: agents must retrieve focused context before expanding backlog slices. Do not reread the whole workspace unless the retrieval pack is insufficient.
- Unit rule: execution detail lives in `{layout.rel('units_dir', name='SPEC-U-NNN.md')}`; this file is the index and handoff contract.

## Requirement Snapshot

The mature requirement remains authoritative in `{requirements_source_ref(source_name)}`. This spec keeps only the execution signals agents need before progressive disclosure.

{bounded_text(req_text, 2200, at_line=True)}

## Backlog-Relevant Contract

| Contract Item | Rule |
| --- | --- |
| Source hierarchy | Workspace files win over memory. PRD/specs summarize, they do not replace source evidence. |
| Traceability | Every epic/story/AC must cite `REQ-001`, `PRD-001`, `SPEC-001`, and at least one FR/JTBD/rule where applicable. When confirmed EARS rows exist, cite the relevant `REQ-EARS-*` IDs too. |
| Missing evidence | Keep `[PENDING INPUT]` or create/follow a `GAP-*`; do not invent. |
| Story size | `Small` means the smallest independently meaningful, testable, useful slice. Do not split into micro-stories that no longer produce value or reduce a named risk. |
| Cross-cutting enablers | Enablers may live in a separate epic only when they are implementation work built in advance to support confirmed functionality across stories, epics, FRs, or implementation surfaces. They must reduce concrete risk/dependency and have objective acceptance evidence. |
| Preconditions | Generic access, environment availability, broad infrastructure readiness, or vague setup are preconditions/external tasks unless tied to confirmed project functionality and implementation evidence. |
| Privacy | Do not include sensitive client data, credentials, URLs, account IDs, or raw payloads in backlog artifacts. |

## Spec Units

{unit_index}

## Confirmed EARS Requirements

These rows are parsed from `{layout.rel('requirements')}` and remain source-of-truth there. Specs and backlog cite their `REQ-EARS-*` IDs so testable statements survive downstream handoff.

{ears_block or f"`[PENDING INPUT]` - no confirmed EARS statements are present in `{layout.rel('requirements')}`."}
{out_of_force}{decided_block}
## Progressive Disclosure Context Map

{render_prd_section_context(context, graph_trace_ids(project_id, SPECS_TRACE_TYPES))}

## Retrieval Plan For Backlog Agents

| Need | Suggested `/retrieve` Query | Filters | Use In Backlog |
| --- | --- | --- | --- |
| Epic value and MVP | `business outcome scope mvp kpi users` | `--workflow backlog --domain business --summary-only` | Epic outcome and priority |
| FR and AC slicing | `functional requirements acceptance criteria given when then business rules` | `--workflow backlog --domain product` | Story boundaries and ACs |
| Technical dependencies | `architecture integrations dependencies data ownership contracts failure behavior` | `--workflow backlog --domain technical` | Backend/technical stories and blockers |
| UX stories | `journey screens states validations copy accessibility unchanged behavior` | `--workflow backlog --domain design` | Frontend stories and UX acceptance |
| Quality coverage | `acceptance testability edge cases regression test data evidence` | `--workflow backlog --domain quality` | ACs, TC seeds, readiness audit |
| Open gaps | `pending input prd gaps dependencies roadmap nfr kpi` | `--workflow backlog --artifact-type gap_report` | Blockers, spikes, follow-up stories |
| Enabler boundary | `SAD architecture as-is to-be frontend backend prototype auth data integration audit observability enabler precondition` | `--workflow backlog --summary-only` | Decide whether a cross-cutting enabler epic is valid |

## Backlog Seeds

Backlog seeds are derived from evidence-backed spec units. If no unit exists, backlog agents must work from pending inputs and focused retrieval rather than fixed placeholder stories.

| Source Unit | Candidate Item | Type | Trace |
| --- | --- | --- | --- |
{render_backlog_seed_rows(spec_units)}

## Decision And Assumption Trail

| Source | Type | Statement | Risk If Wrong |
| --- | --- | --- | --- |
| Sentinel invariant | Rule | Any detail not present in seeds, source input, spec units, or domain context remains pending confirmation. | Downstream backlog may require rework after `/sync`. |
| PRD readiness | Rule | PRD-generated FR/JTBD/NFR structure must be checked against evidence before slicing. | Stories may need refinement if PRD readiness gaps remain. |

## Traceability

- Parent requirement: `REQ-001`
- EARS requirements: {ears_trace}
- Parent PRD: `PRD-001`
- Spec units: {", ".join(f"`{unit['id']}`" for unit in (spec_units or [])) or "`[PENDING INPUT]`"}
- Mature brief: `{layout.rel('brief')}` when present
- Context pack: `{SPECS_CONTEXT_PACK}`
- Downstream artifacts: epics, user stories, acceptance criteria, tests, and traceability matrix.
"""


_OUT_OF_FORCE_SECTIONS = {f"## {heading}" for heading in OUT_OF_FORCE_HEADING.values()}
_EARS_HEADING = "## Normalized Requirements (EARS)"


def strip_out_of_force_section(text: str) -> str:
    """`requirements.md` without its "Retired or replaced EARS rules" section (either language), as it was before /specs."""
    lines = text.split("\n")
    start = next((n for n, line in enumerate(lines) if line.strip() in _OUT_OF_FORCE_SECTIONS), None)
    if start is None:
        return text
    end = next((n for n in range(start + 1, len(lines)) if lines[n].startswith("## ")), len(lines))
    return "\n".join(lines[:start] + lines[end:])


def refresh_out_of_force_section(project_id: str, out_of_force: dict[str, dict[str, str]]) -> bool:
    """H29-04: regenerate the section of the project `requirements.md` that names the rules an answer took out of force.

    The EARS table stays the source of truth and is never rewritten: the section is a list (which
    `generation.parse_ears_requirements` never reads as rows) placed right BEFORE "## Normalized Requirements (EARS)", so
    the rows `/resolve-gaps` and `/sync` append at the end of the file stay inside the table. Run by `/specs` before it
    records the drift baseline of requirements.md, so the change is never seen as drift or a hand edit. Removed when no
    rule is out of force; returns whether the file changed."""
    from ..core.text import project_language

    path = layout.artifact_path(workspace_path(project_id), "requirements")
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    parts = strip_out_of_force_section(text).split("\n")
    language = project_language(project_id)
    lines = out_of_force_lines(out_of_force, language)
    if lines and _EARS_HEADING in parts:
        intro = ("Estas filas siguen en la tabla EARS de abajo (fuente de verdad) pero ya no están vigentes. Sección "
                 "regenerada por `/specs`." if language == "es" else
                 "These rows stay in the EARS table below (the source of truth) but are no longer in force. Section "
                 "regenerated by `/specs`.")
        at = parts.index(_EARS_HEADING)
        parts[at:at] = [f"## {OUT_OF_FORCE_HEADING.get(language, OUT_OF_FORCE_HEADING['en'])}", "", intro, "", *lines, ""]
    updated = "\n".join(parts)
    if updated == text:
        return False
    write_text(path, updated)
    return True


def bounded_text(text: str, limit: int, at_line: bool = False) -> str:
    """`text` up to `limit` characters. IMP-435 (B-08): `at_line` cuts at the last line boundary before the limit, so
    the snapshot never ends in the middle of a line or a word (a single line longer than the limit is cut at a word)."""
    cleaned = text.strip()
    if len(cleaned) <= limit:
        return cleaned
    head = cleaned[:limit]
    if at_line:
        boundary = cleaned.rfind("\n", 0, limit + 1)
        if boundary >= limit // 2:  # M-7: a short first line and a very long second one must not shrink the snapshot to a few characters
            head = cleaned[:boundary]
        elif " " in head:
            head = head.rsplit(" ", 1)[0]
    return head.rstrip() + "\n\n[TRUNCATED IN GENERATED ARTIFACT - retrieve focused source context if needed]"
