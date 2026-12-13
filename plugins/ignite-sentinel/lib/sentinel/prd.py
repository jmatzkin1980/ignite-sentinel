from __future__ import annotations

from .errors import InputError  # IMP-302: typed errors

import json
import re
import shutil
from pathlib import Path
from typing import Any

from .core import layout
from .core.graph import add_edge, add_node, nodes_by_type
from .core.io import write_json, write_text
from .core.text import unique_path
from .memory import ContextBroker
from .payload_hygiene import archive_payload, sanitize_payload, shield_quote
from .workspace import read_json, state_path, update_state, workspace_path


class ComposeError(InputError):
    """Raised when a PRD composition draft has no valid blocks."""


PRD_SECTION_RE = re.compile(r"^## (\d+)\.", re.MULTILINE)
PENDING_MARKERS = ("[PENDING INPUT]", "GAP-PRD-", "GAP-METRIC-SOURCE")
COMPOSITION_VERBATIM_KEYS = ("citations",)
REASON_KEYS = ("reason",)  # IMP-342: runtime prose, redacted only (see payload_hygiene.shield_quote)


CHANGE_TEXT = {
    "es": {"no_prd": "{cid} todavía no tiene PRD para componer"},
    "en": {"no_prd": "{cid} has no PRD to compose yet"},
}


def apply_prd_composition(project_id: str, source: Path, change_id: str | None = None) -> dict[str, object]:
    """The project's composition, or (IMP-433) the one of a change onto the change's own PRD."""
    base = workspace_path(project_id)
    prd_path = layout.artifact_path(base, "prd", change=change_id)  # IMP-433: the project's PRD, or the change's
    if not prd_path.exists():
        if change_id:
            from .changes import change_language, get_change
            from .errors import GateRefusal

            language = "en" if change_language(project_id, get_change(project_id, change_id)) == "en" else "es"
            raise GateRefusal(CHANGE_TEXT[language]["no_prd"].format(cid=change_id),
                              next_step=f"/specs {project_id} --change {change_id}")
        raise ComposeError(f"Cannot compose PRD before /specs creates {layout.rel('prd')}.", gate=True)
    if not source.exists():
        raise ComposeError(f"Composition source not found: {source}")

    data = read_json(source, {})
    if not isinstance(data, dict):
        raise ComposeError("Composition source must be a JSON object with a non-empty blocks array.")
    prd_text = prd_path.read_text(encoding="utf-8")
    sections = prd_sections(prd_text)
    evidence_text = composition_evidence_text(base, change_id, project_id)
    accepted, rejected = validate_composition_blocks(data, sections, evidence_text)
    # IMP-342: validated as written, stored redacted and neutralized. Citations are
    # re-checked verbatim on every PRD regeneration, so they are only redacted here and
    # neutralized when `render_prd_compositions` prints them.
    accepted = sanitize_payload(base, accepted, verbatim_keys=COMPOSITION_VERBATIM_KEYS)
    rejected = sanitize_payload(base, rejected, verbatim_keys=REASON_KEYS)
    if not accepted:
        # IMP-323: refuse before touching the PRD, the payload archive, state or the graph; only
        # the report of why each block was refused is written, as the audit of the attempt.
        write_composition_report(project_id, accepted, rejected, source, change_id)
        raise ComposeError(
            "No PRD composition blocks were accepted: " + rejection_summary(rejected)
            + " Details in " + layout.rel("composition_report", change=change_id) + "."
        )

    # spec §3.4: the agent's payload is kept in the cache (no F-NN row); accepted_blocks.json is what later runs read
    payloads = layout.artifact_path(base, "compositions_payload_dir", change=change_id)
    payloads.mkdir(parents=True, exist_ok=True)
    archived = unique_path(payloads / source.name)
    archive_payload(base, source, archived)

    accepted_path = layout.artifact_path(base, "accepted_blocks", change=change_id)
    existing = read_json(accepted_path, [])
    existing_blocks = existing if isinstance(existing, list) else []
    merged_blocks = [*existing_blocks, *accepted]
    write_json(accepted_path, merged_blocks)
    report_path = write_composition_report(project_id, accepted, rejected, archived, change_id)

    if accepted:
        write_text(prd_path, render_prd_compositions(project_id, prd_text, change_id))

    composition_id = add_node(project_id, "PRD", "prd_composition", report_path, f"PRD composition from {source.name}", domain="product")
    if change_id:
        add_edge(project_id, change_id, composition_id, "composed_by")  # the PRD of a change has no node: the change id is its node
    else:
        prd_nodes = nodes_by_type(project_id, "prd")
        if prd_nodes:
            add_edge(project_id, prd_nodes[0]["id"], composition_id, "composed_by")
    ContextBroker(project_id).index_artifact(
        composition_id,
        "prd_composition",
        report_path,
        report_path.read_text(encoding="utf-8"),
        domain="product",
        trace_ids=[composition_id],
    )
    if change_id:
        changes = read_json(state_path(project_id), {}).get("changes", {})
        changes[change_id]["composition"] = {"count": len(merged_blocks), "last_id": composition_id, "last_source": str(archived.as_posix())}
        update_state(project_id, changes=changes)
    else:
        update_state(
            project_id,
            prd_composition_count=len(merged_blocks),
            last_prd_composition_id=composition_id,
            last_prd_composition_source=str(archived.as_posix()),
        )

    return {
        **({"change_id": change_id} if change_id else {}),
        "composition_id": composition_id,
        "accepted": [block["id"] for block in accepted],
        "rejected": rejected,
        "source": str(archived.as_posix()),
        "report": str(report_path.as_posix()),
        "prd": str(prd_path.as_posix()),
    }


def rejection_summary(rejected: list[dict[str, str]], limit: int = 5) -> str:
    """IMP-323: why each item was refused, for the error itself (nothing else is written)."""
    parts = [f"{item.get('id', '?')}: {item.get('reason', '')}" for item in rejected[:limit]]
    more = f"; and {len(rejected) - limit} more" if len(rejected) > limit else ""
    return "; ".join(parts) + more + "." if parts else "nothing to apply."


def validate_composition_blocks(
    data: dict[str, Any],
    sections: dict[str, str],
    evidence_text: str,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    blocks = data.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        raise ComposeError("Composition source must contain a non-empty blocks array.")
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    for index, block in enumerate(blocks, start=1):
        if not isinstance(block, dict):
            rejected.append({"id": f"COMP-{index:03d}", "section": "?", "reason": "block must be an object"})
            continue
        section = str(block.get("section", "")).strip()
        block_id = str(block.get("id") or f"COMP-{index:03d}")
        reason = validate_block_shape(block, section, sections, evidence_text)
        if reason:
            rejected.append({"id": block_id, "section": section or "?", "reason": reason})
            continue
        paragraphs = []
        for paragraph in block["paragraphs"]:
            paragraphs.append(
                {
                    "text": str(paragraph["text"]).strip(),
                    "citations": [str(item).strip() for item in paragraph["citations"]],
                }
            )
        accepted.append({"id": block_id, "section": section, "origin": "agent", "paragraphs": paragraphs})
    return accepted, rejected


def validate_block_shape(block: Any, section: str, sections: dict[str, str], evidence_text: str) -> str:
    if not isinstance(block, dict):
        return "block must be an object"
    if section not in sections:
        return f"section {section or '?'} does not exist in prd.md"
    if any(marker in sections[section] for marker in PENDING_MARKERS):
        return f"section {section} still contains pending input; resolve the feeding gap before composing narrative"
    paragraphs = block.get("paragraphs")
    if not isinstance(paragraphs, list) or not paragraphs:
        return "block must contain non-empty paragraphs"
    for paragraph in paragraphs:
        if not isinstance(paragraph, dict):
            return "paragraph must be an object"
        text = str(paragraph.get("text", "")).strip()
        citations = paragraph.get("citations")
        if not text:
            return "paragraph text is required"
        if any(marker in text for marker in PENDING_MARKERS):
            return "paragraph cannot narrate pending input"
        if not isinstance(citations, list) or not citations:
            return "paragraph citations must be a non-empty array"
        for citation in citations:
            quote = str(citation).strip()
            if not quote:
                return "empty citation"
            if quote not in evidence_text:
                return f"citation not found verbatim in source of truth: {shield_quote(quote)}"
    return ""


def render_prd_compositions(project_id: str, prd_text: str, change_id: str | None = None) -> str:
    prd_text = strip_agent_compositions(prd_text)
    base = workspace_path(project_id)
    accepted_path = layout.artifact_path(base, "accepted_blocks", change=change_id)
    blocks = read_json(accepted_path, [])
    if not isinstance(blocks, list) or not blocks:
        return prd_text
    evidence_text = composition_evidence_text(base, change_id, project_id)
    sections = prd_sections(prd_text)
    valid: list[dict[str, Any]] = []
    discarded: list[dict[str, str]] = []
    for block in blocks:
        section = str(block.get("section", "")).strip()
        reason = validate_block_shape(block, section, sections, evidence_text)
        if reason:
            discarded.append({"id": str(block.get("id", "?")), "section": section or "?", "reason": reason})
        else:
            valid.append(block)
    write_composition_regeneration_report(project_id, valid, sanitize_payload(base, discarded, verbatim_keys=REASON_KEYS), change_id)
    if not valid:
        return prd_text
    by_section: dict[str, list[dict[str, Any]]] = {}
    for block in sanitize_payload(base, valid):  # IMP-342: what is printed is fully sanitized
        by_section.setdefault(str(block["section"]), []).append(block)
    return insert_composition_blocks(prd_text, by_section)


def strip_agent_compositions(prd_text: str) -> str:
    lines = prd_text.splitlines()
    output: list[str] = []
    skipping = False
    for line in lines:
        if line == "### Agent Composition":
            skipping = True
            continue
        if skipping and line.startswith("## "):
            skipping = False
        if not skipping:
            output.append(line)
    return "\n".join(output).rstrip() + "\n"


def insert_composition_blocks(prd_text: str, by_section: dict[str, list[dict[str, Any]]]) -> str:
    lines = prd_text.splitlines()
    output: list[str] = []
    current_section = ""
    inserted: set[str] = set()
    for line in lines:
        match = PRD_SECTION_RE.match(line)
        if match:
            current_section = match.group(1)
        output.append(line)
        if match and current_section in by_section and current_section not in inserted:
            output.append("")
            output.append("### Agent Composition")
            output.append("")
            output.append("_Origin: agent. Validated by `/compose` against local source-of-truth citations._")
            output.append("")
            for block in by_section[current_section]:
                output.append(f"#### {block['id']}")
                output.append("")
                for paragraph in block["paragraphs"]:
                    citations = "; ".join(f"`{quote}`" for quote in paragraph["citations"])
                    output.append(f"{paragraph['text']} _Citations: {citations}_")
                    output.append("")
            inserted.add(current_section)
    return "\n".join(output).rstrip() + "\n"


def prd_sections(prd_text: str) -> dict[str, str]:
    matches = list(PRD_SECTION_RE.finditer(prd_text))
    sections: dict[str, str] = {}
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(prd_text)
        sections[match.group(1)] = prd_text[start:end]
    return sections


def composition_evidence_text(base: Path, change_id: str | None = None, project_id: str | None = None) -> str:
    if change_id:
        # IMP-433: what a block of the change may quote: its grounding text, its specs and its units; never the project raw.
        from .compilers.change_backlog import change_unit_texts
        from .discovery.change_scope import change_grounding_text

        project_id = project_id or base.name
        parts = [change_grounding_text(project_id, change_id)]
        specs = layout.artifact_path(base, "specs", change=change_id)
        if specs.is_file():
            parts.append(specs.read_text(encoding="utf-8", errors="ignore"))
        parts += list(change_unit_texts(project_id, change_id).values())
        return "\n\n".join(parts)
    roots = layout.outermost(layout.artifact_path(base, key) for key in (
        "sources_root", "discovery_dir", "requirements_dir", "changes_root"))
    parts: list[str] = []
    from .evidence_scope import linked_evidence_files, non_evidence

    own = agent_output_roots(base)  # v2: the reports of rejected quotes sit in 2_work, next to the evidence
    skip = non_evidence(base)  # R31/R36: cross-reads, their report and the gap registers are never evidence
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if (path.is_file() and path.suffix.lower() in {".md", ".txt", ".json"} and not any(r in path.parents for r in own)
                    and not skip.covers(path)):
                parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    parts += [path.read_text(encoding="utf-8", errors="ignore") for path in linked_evidence_files(base)
              if path.suffix.lower() in {".md", ".txt", ".json"}]  # R-b (spec §6): this project's pinned library files
    return "\n\n".join(parts)


def agent_output_roots(base: Path) -> list[Path]:
    """Sentinel's own agent-channel outputs (reports of rejected quotes included), which an evidence walk must never read.

    In the 0.5x layout they sit outside the walked folders (compositions, self-review) or are walked as before (feedback,
    refinements), so nothing changes there; in v2 `2_work` holds them next to the evidence, so they are excluded."""
    from .crosses import reading_dirs

    if layout.ACTIVE == "legacy":
        return []
    # spec §3.4: the registered cross-reads (2_work/crosses/) are Sentinel readings, never evidence (R31)
    return [*(layout.artifact_path(base, key) for key in ("compositions_dir", "self_review_dir", "feedback_dir", "refinements_dir")),
            *reading_dirs(base)]


def write_composition_report(project_id: str, accepted: list[dict[str, Any]], rejected: list[dict[str, str]], source: Path, change_id: str | None = None) -> Path:
    path = layout.artifact_path(workspace_path(project_id), "composition_report", change=change_id)
    title = f"{project_id} / {change_id}" if change_id else project_id
    accepted_rows = "\n".join(f"| {block['id']} | {block['section']} | agent |" for block in accepted) or "| N/A | N/A | N/A |"
    rejected_rows = "\n".join(f"| {item['id']} | {item['section']} | {item['reason']} |" for item in rejected) or "| N/A | N/A | N/A |"
    write_text(path, f"""# PRD Composition Report - {title}

Source: `{source.as_posix()}`

## Accepted Blocks

| Block | PRD Section | Origin |
| --- | --- | --- |
{accepted_rows}

## Rejected Blocks

| Block | PRD Section | Reason |
| --- | --- | --- |
{rejected_rows}
""")
    return path


def write_composition_regeneration_report(project_id: str, valid: list[dict[str, Any]], discarded: list[dict[str, str]], change_id: str | None = None) -> Path:
    path = layout.artifact_path(workspace_path(project_id), "composition_regeneration_report", change=change_id)
    title = f"{project_id} / {change_id}" if change_id else project_id
    valid_rows = "\n".join(f"| {block['id']} | {block['section']} | kept |" for block in valid) or "| N/A | N/A | N/A |"
    discarded_rows = "\n".join(f"| {item['id']} | {item['section']} | {item['reason']} |" for item in discarded) or "| N/A | N/A | N/A |"
    write_text(path, f"""# PRD Composition Regeneration Report - {title}

## Kept Blocks

| Block | PRD Section | Status |
| --- | --- | --- |
{valid_rows}

## Discarded Blocks

| Block | PRD Section | Reason |
| --- | --- | --- |
{discarded_rows}
""")
    return path
