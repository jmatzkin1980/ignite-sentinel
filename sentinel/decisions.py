from __future__ import annotations

from .errors import InputError  # IMP-302: typed errors

import json
import re
import shutil
from pathlib import Path
from typing import Any

from .core import layout
from .core.graph import add_edge, add_node
from .core.io import read_json as core_read_json, write_text
from .core.text import unique_path
from .discovery import AnnotationError
from .memory import ContextBroker, reindex_workspace
from .payload_hygiene import archive_payload, sanitize_payload
from .sources import mark_source_processed
from .workspace import read_json, state_path, update_state, utc_now, workspace_path

DECISION_RISKS = {"low", "med", "medium", "high"}
REVERSIBILITY_VALUES = {"easy", "moderate", "hard-to-reverse", "irreversible"}
_GROUNDING_KEYS = ("discovery_dir", "requirements_dir", "specs_dir", "backlog_dir", "quality_dir", "traceability_dir", "packs_dir")


def grounding_globs() -> tuple[str, ...]:
    """The Markdown a cited decision may quote: what Sentinel derived (not the raw sources, not the /sync buckets).

    The 0.5x folders hold the changes' artifacts too (the discovery folder holds `CHG-001/`...); in v2 those are the doors
    ``2_work`` and ``3_deliverables`` of the project and of each change, plus the packs cache."""
    if layout.ACTIVE == "legacy":
        return tuple(f"{layout.rel(key)}/**/*.md" for key in _GROUNDING_KEYS)
    doors = (layout.DOORS[1], layout.DOORS[2])
    return (*(f"{door}/**/*.md" for door in doors), *(f"{layout.DOORS[3]}/*/{door}/**/*.md" for door in doors),
            f"{layout.rel('packs_dir')}/**/*.md")


GROUNDING_GLOBS = grounding_globs()


def load_decision_source(source: Path, *, label: str) -> dict[str, Any]:
    try:
        data = core_read_json(source, {})
    except json.JSONDecodeError as exc:
        raise AnnotationError(f"Invalid JSON in {label}: {exc}") from exc
    if not isinstance(data, dict):
        raise AnnotationError(f"{label} must be a JSON object.")
    return data


def validate_cited_decisions(data: dict[str, Any], grounding_text: str, *, label: str) -> list[dict[str, str]]:
    raw = data.get("decisions", [])
    if raw is None:
        raw = []
    if not isinstance(raw, list):
        raise AnnotationError(f"{label} decisions must be a list.")
    decisions: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            raise AnnotationError(f"Each {label} decision must be an object.")
        decision_id = str(item.get("id", "")).strip().upper()
        if not re.match(r"^DEC-[A-Z0-9-]+$", decision_id):
            raise AnnotationError(f"{decision_id or '<missing>'}: decision id must start with DEC-.")
        title = str(item.get("title", "")).strip() or decision_id
        decision = str(item.get("decision", "")).strip()
        if not decision:
            raise AnnotationError(f"{decision_id}: decision text is required.")
        lens = str(item.get("lens", "product")).strip().lower() or "product"
        risk = str(item.get("risk", "")).strip().lower()
        if risk not in DECISION_RISKS:
            raise AnnotationError(f"{decision_id}: risk must be one of {', '.join(sorted(DECISION_RISKS))}.")
        reversibility = str(item.get("reversibility", "")).strip().lower()
        if reversibility not in REVERSIBILITY_VALUES:
            raise AnnotationError(
                f"{decision_id}: reversibility must be one of {', '.join(sorted(REVERSIBILITY_VALUES))}."
            )
        evidence = str(item.get("evidence", "")).strip()
        if not evidence:
            raise AnnotationError(f"{decision_id}: evidence is required.")
        if evidence not in grounding_text:
            raise AnnotationError(f"{decision_id}: evidence quote is not found verbatim in local workspace evidence.")
        consequence = str(item.get("consequence", "")).strip()
        consequences = parse_consequences(item, decision_id)
        considered_options = parse_considered_options(item, grounding_text, decision_id)
        supersedes = parse_supersedes(item, decision_id)
        decisions.append(
            {
                "id": decision_id,
                "title": title,
                "lens": lens,
                "risk": "med" if risk == "medium" else risk,
                "reversibility": reversibility,
                "decision": decision,
                "evidence": evidence,
                "consequence": consequence,
                "consequences": consequences,
                "considered_options": considered_options,
                "supersedes": supersedes,
            }
        )
    return decisions


def parse_consequences(item: dict[str, Any], decision_id: str) -> list[str]:
    """ADR-grade trade-offs (IMP-188). Optional; a decision with no stated
    trade-off is an ADR anti-pattern, but the field stays optional so existing
    DEC-* payloads need no migration. Not citation-bound: consequences are
    forward-looking predictions of the decision, not claims about local evidence.
    """
    raw = item.get("consequences")
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise AnnotationError(f"{decision_id}: consequences must be a list of trade-off strings.")
    result: list[str] = []
    for entry in raw:
        text = str(entry).strip()
        if text:
            result.append(text)
    return result


def parse_considered_options(item: dict[str, Any], grounding_text: str, decision_id: str) -> list[dict[str, str]]:
    """Alternatives that were on the table (IMP-188). Optional, but every option
    must carry a verbatim local citation (cita-o-silencio, molde IMP-113): the
    point is to record options grounded in real evidence so nobody relitigates
    them in a later "time-travel" debate.
    """
    raw = item.get("considered_options")
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise AnnotationError(f"{decision_id}: considered_options must be a list of cited options.")
    options: list[dict[str, str]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise AnnotationError(
                f"{decision_id}: each considered option must be an object with 'option' and verbatim 'evidence'."
            )
        option = str(entry.get("option", "")).strip()
        if not option:
            raise AnnotationError(f"{decision_id}: each considered option needs an 'option' label.")
        evidence = str(entry.get("evidence", "")).strip()
        if not evidence:
            raise AnnotationError(
                f"{decision_id}: considered option '{option}' needs a verbatim evidence quote (options must be cited)."
            )
        if evidence not in grounding_text:
            raise AnnotationError(
                f"{decision_id}: considered option '{option}' evidence quote is not found verbatim in local workspace evidence."
            )
        options.append({"option": option, "evidence": evidence})
    return options


def parse_supersedes(item: dict[str, Any], decision_id: str) -> str:
    """Supersession pointer (IMP-188). A decision is immutable: it is never
    edited in place. When it changes, a new DEC-* is emitted that supersedes the
    prior one (coherente con invalidar-no-borrar, IMP-153). The prior decision's
    archived source and graph node stay intact; only this back-reference is added.
    """
    value = str(item.get("supersedes", "")).strip().upper()
    if not value:
        return ""
    if not re.match(r"^DEC-[A-Z0-9-]+$", value):
        raise AnnotationError(f"{decision_id}: supersedes must reference a DEC-* id.")
    if value == decision_id:
        raise AnnotationError(f"{decision_id}: a decision cannot supersede itself.")
    return value


def workspace_grounding_text(base: Path) -> str:
    from .crosses import reading_dirs

    readings = reading_dirs(base)  # spec §3.4: a cross-read is a Sentinel reading, never what a decision quotes (R31)
    paths: list[Path] = []
    seen: set[str] = set()
    for pattern in grounding_globs():
        for path in sorted(base.glob(pattern)):
            if not path.is_file() or any(folder in path.parents for folder in readings):
                continue
            key = str(path.resolve()).lower()
            if key in seen:
                continue
            seen.add(key)
            paths.append(path)
    chunks: list[str] = []
    for path in paths:
        try:
            chunks.append(path.read_text(encoding="utf-8"))
        except OSError:
            continue
    return "\n\n".join(chunks)


def render_supersession_line(item: dict[str, Any]) -> str:
    value = item.get("supersedes")
    return f"\n- Supersedes: `{value}`" if value else ""


def render_considered_options_block(item: dict[str, Any]) -> str:
    options = item.get("considered_options") or []
    if not options:
        return ""
    lines = "\n".join(f"- **{opt['option']}** - cited: {opt['evidence']}" for opt in options)
    return f"""

Considered options:

{lines}"""


def render_consequences_block(item: dict[str, Any]) -> str:
    consequences = item.get("consequences") or []
    if consequences:
        lines = "\n".join(f"- {text}" for text in consequences)
        return f"""

Consequences (trade-offs):

{lines}"""
    legacy = item.get("consequence")
    return f"""

Consequence:

{legacy or 'TBD'}"""


def render_decision_register(project_id: str, decisions: list[dict[str, str]]) -> str:
    blocks = []
    for item in decisions:
        blocks.append(
            f"""## {item['id']} - {item['title']}

- Lens: `{item['lens']}`
- Risk: `{item['risk']}`
- Reversibility: `{item['reversibility']}`
- Status: `pending_review`{render_supersession_line(item)}
- Evidence: {item['evidence']}{render_considered_options_block(item)}

Decision:

{item['decision']}{render_consequences_block(item)}
"""
        )
    body = "\n".join(blocks) or "_No hard-to-reverse decisions registered._\n"
    return f"""# Hard-To-Reverse Decision Register - {project_id}

This register is generated by `/self-review`. It records decisions that deserve BA/Product review before downstream agents treat them as stable execution facts. Decisions are immutable: a superseded decision keeps its original entry and archived source; a new `DEC-*` records the supersession.

{body}
"""


def register_gate_override(
    project_id: str,
    gate: str,
    source: Path,
    *,
    verdict: str,
    findings: list[str],
    change_id: str | None = None,
) -> dict[str, object]:
    """`change_id` (IMP-431): the override belongs to that change (`/quality --change`), not to the project."""
    base = workspace_path(project_id)
    if verdict in {"PASS", "VALID"} and not findings:
        raise InputError(f"/{gate} has no failing or warning gate state to override.")
    data = load_decision_source(source, label=f"{gate} override source")
    decisions = validate_cited_decisions(data, workspace_grounding_text(base), label=f"{gate} override")
    if not decisions:
        raise AnnotationError(f"{gate} override source must declare at least one decision.")
    # IMP-342: validated as written; stored and rendered redacted and neutralized
    decisions = sanitize_payload(base, decisions)

    override_dir = layout.artifact_path(base, "gate_overrides_dir")
    override_dir.mkdir(parents=True, exist_ok=True)
    scope = f"{gate}-{change_id}" if change_id else gate
    stored_source = unique_path(override_dir / f"{scope}-{source.stem}.json")
    archive_payload(base, source, stored_source)
    report_path = unique_path(override_dir / f"{scope}-override-report.md")
    timestamp = utc_now()

    write_text(report_path, render_gate_override_report(project_id, gate, source.stem, verdict, findings, decisions, timestamp, change_id))

    state = read_json(state_path(project_id), {})
    existing_entries = state.get("gate_override_decisions", [])
    register_entries = list(existing_entries) if isinstance(existing_entries, list) else []
    new_entries = [
        {
            "gate": gate,
            "verdict": verdict,
            "recorded_at": timestamp,
            "source": stored_source.relative_to(base).as_posix(),
            "findings": [str(item) for item in findings],
            **({"change": change_id} if change_id else {}),
            **decision,
        }
        for decision in decisions
    ]
    register_entries.extend(new_entries)

    register_path = override_dir / "decision_register.md"
    write_text(register_path, render_gate_override_register(project_id, register_entries))

    report_id = add_node(
        project_id,
        "DEC",
        "gate_override_report",
        report_path,
        f"{gate} override rationale: {source.stem}",
        status="accepted",
        domain="governance",
    )
    decision_ids: list[str] = []
    for decision in decisions:
        decision_id = add_node(
            project_id,
            "DEC",
            "hard_to_reverse_decision",
            register_path,
            decision["title"],
            status="accepted",
            domain=decision["lens"],
        )
        decision_ids.append(decision_id)
        add_edge(project_id, report_id, decision_id, "records_decision")

    broker = ContextBroker(project_id)
    broker.index_artifact(
        report_id,
        "gate_override_report",
        report_path,
        report_path.read_text(encoding="utf-8"),
        domain="governance",
        trace_ids=[report_id, *decision_ids],
    )
    broker.index_artifact(
        "GATE-OVERRIDE-DECISIONS",
        "decision_register",
        register_path,
        register_path.read_text(encoding="utf-8"),
        domain="governance",
        trace_ids=[report_id, *decision_ids],
    )
    reindex_workspace(project_id)
    mark_source_processed(project_id, source, "gate_override_applied", report_id)
    mark_source_processed(project_id, report_path, "gate_override_report", report_id)
    mark_source_processed(project_id, register_path, "gate_override_decision_register", report_id)
    update_state(project_id, gate_override_decisions=register_entries, last_gate_override_id=report_id)
    return {
        "gate": gate,
        **({"change_id": change_id} if change_id else {}),
        "verdict": verdict,
        "recorded_at": timestamp,
        "report": str(report_path.as_posix()),
        "decision_register": str(register_path.as_posix()),
        "stored_source": str(stored_source.as_posix()),
        "decisions": [item["id"] for item in decisions],
        "decision_node_ids": decision_ids,
        "findings": [str(item) for item in findings],
    }


def render_gate_override_report(
    project_id: str,
    gate: str,
    label: str,
    verdict: str,
    findings: list[str],
    decisions: list[dict[str, str]],
    timestamp: str,
    change_id: str | None = None,
) -> str:
    change_line = f"- Change: `{change_id}`" + chr(10) if change_id else ""
    findings_block = "\n".join(f"- {item}" for item in findings) or "- No explicit gate findings were captured."
    decision_rows = "\n".join(
        f"| `{item['id']}` | {item['risk']} | {item['reversibility']} | {item['decision']} | {item['evidence']} |"
        for item in decisions
    )
    return f"""# Gate Override Report - {project_id}

- Gate: `/{gate}`
{change_line}- Recorded at: `{timestamp}`
- Source: `{label}`
- Underlying verdict: `{verdict}`

This report records a cited human rationale for proceeding despite the gate result. It does not rewrite the underlying gate verdict.

## Gate Findings Snapshot

{findings_block}

## Override Decisions

| Decision ID | Risk | Reversibility | Decision | Evidence Cited |
| --- | --- | --- | --- | --- |
{decision_rows}
"""


def render_change_suffix(item: dict[str, Any]) -> str:
    return f" (change `{item['change']}`)" if item.get("change") else ""


def render_gate_override_register(project_id: str, entries: list[dict[str, Any]]) -> str:
    blocks: list[str] = []
    for item in entries:
        findings = "\n".join(f"  - {value}" for value in item.get("findings", [])) or "  - No findings recorded."
        blocks.append(
            f"""## {item['id']} - {item['title']}

- Gate: `/{item.get('gate', 'unknown')}`{render_change_suffix(item)}
- Recorded at: `{item.get('recorded_at', 'unknown')}`
- Underlying verdict: `{item.get('verdict', 'unknown')}`
- Lens: `{item.get('lens', 'product')}`
- Risk: `{item.get('risk', 'med')}`
- Reversibility: `{item.get('reversibility', 'moderate')}`{render_supersession_line(item)}
- Evidence: {item.get('evidence', '')}
- Source: `{item.get('source', '')}`{render_considered_options_block(item)}

Decision:

{item.get('decision', '')}{render_consequences_block(item)}

Findings snapshot:
{findings}
"""
        )
    body = "\n".join(blocks) or "_No gate overrides recorded._\n"
    return f"""# Gate Override Decision Register - {project_id}

This register records cited human rationales used to proceed despite a gate verdict. The underlying gate verdicts stay visible; this artifact only records the human override rationale.

{body}
"""
