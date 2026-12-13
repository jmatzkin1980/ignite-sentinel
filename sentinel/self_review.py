from __future__ import annotations

from .errors import GateRefusal  # IMP-302: typed errors

import shutil
from pathlib import Path
from typing import Any

from .core import layout
from .gaps import count_gaps, merge_gaps_by_topic, parse_gap_rows, readiness_stage_after_gap_change, render_gaps
from .core.graph import add_edge, add_node, load_graph
from .decisions import load_decision_source, render_decision_register, validate_cited_decisions
from .discovery import validate_agent_gaps
from .memory import ContextBroker, reindex_workspace
from .payload_hygiene import archive_payload, sanitize_payload
from .sources import mark_source_processed
from .workspace import read_json, update_state, workspace_path
from .core.io import write_text
from .core.text import project_language, unique_path


def apply_self_review(project_id: str, source: Path) -> dict[str, object]:
    base = workspace_path(project_id)
    if not base.exists():
        raise GateRefusal(f"Workspace not found: {project_id}")
    if not specs_sources_exist(base):
        raise GateRefusal("Cannot self-review before /specs creates PRD/spec artifacts.")

    data = load_decision_source(source, label="self-review source")
    grounding_text = self_review_grounding_text(base)
    gaps = validate_agent_gaps(data, grounding_text, origin="self-review")
    from .agent_sweep import record_sweep

    record_sweep(base, "self-review", sanitize_payload(base, data), [gap["id"] for gap in gaps])  # IMP-271
    decisions = validate_self_review_decisions(data, grounding_text)
    # IMP-342: validated as written; stored and rendered redacted and neutralized
    gaps = sanitize_payload(base, gaps)
    decisions = sanitize_payload(base, decisions)

    gaps_path = layout.artifact_path(base, "gaps")
    if not gaps_path.exists():
        raise GateRefusal(f"Cannot self-review before /ingest creates {layout.rel('gaps')}.")
    existing = parse_gap_rows(gaps_path.read_text(encoding="utf-8"))
    real_existing = [gap for gap in existing if gap.get("id") != "NONE"]
    req_id = real_existing[0].get("parent", "REQ-001").strip("`") if real_existing else "REQ-001"


    topic_merge = merge_gaps_by_topic(real_existing, gaps)  # IMP-257: id, then topic
    merged_new: list[dict[str, str]] = topic_merge["added"]
    skipped: list[str] = topic_merge["skipped"]
    language = project_language(project_id)
    merged = topic_merge["gaps"]
    write_text(gaps_path, render_gaps(project_id, merged, req_id, language))

    review_dir = layout.artifact_path(base, "self_review_dir")
    review_dir.mkdir(parents=True, exist_ok=True)
    payloads = layout.artifact_path(base, "self_review_payload_dir")  # spec §3.4: the agent's payload, cache only
    payloads.mkdir(parents=True, exist_ok=True)
    stored_source = unique_path(payloads / f"{source.stem}.json")
    archive_payload(base, source, stored_source)
    report_path = review_dir / "self_review_report.md"
    register_path = review_dir / "decision_register.md"
    write_text(report_path, render_self_review_report(project_id, source.stem, merged_new, skipped, decisions))
    write_text(register_path, render_decision_register(project_id, decisions))

    graph_nodes = load_graph(project_id).get("nodes", [])
    review_id = add_node(
        project_id,
        "DEC",
        "self_review",
        report_path,
        f"Skeptical self-review: {source.stem}",
        status="pending",
        domain="product",
    )
    for node in graph_nodes:
        if node.get("type") in {"prd", "spec", "spec_unit"}:
            add_edge(project_id, node["id"], review_id, "reviewed_by")
        if node.get("type") == "gap_report":
            add_edge(project_id, review_id, node["id"], "raises")

    decision_ids: list[str] = []
    for decision in decisions:
        decision_id = add_node(
            project_id,
            "DEC",
            "hard_to_reverse_decision",
            register_path,
            decision["title"],
            status="pending_review",
            domain=decision["lens"],
        )
        decision_ids.append(decision_id)
        add_edge(project_id, review_id, decision_id, "records_decision")

    broker = ContextBroker(project_id)
    broker.index_artifact(review_id, "self_review", report_path, report_path.read_text(encoding="utf-8"), trace_ids=[review_id])
    broker.index_artifact(
        "SELF-REVIEW-DECISIONS",
        "decision_register",
        register_path,
        register_path.read_text(encoding="utf-8"),
        trace_ids=[review_id, *decision_ids],
    )
    reindex_workspace(project_id)
    mark_source_processed(project_id, source, "self_review_applied", review_id)
    mark_source_processed(project_id, report_path, "self_review_report", review_id)
    mark_source_processed(project_id, register_path, "self_review_decision_register", review_id)

    counts = count_gaps(merged)
    counts["self_review_origin"] = sum(1 for gap in merged if gap.get("origin") == "self-review")
    update_state(
        project_id,
        phase="self_reviewed",
        gap_counts=counts,
        readiness_stage=readiness_stage_after_gap_change(project_id, counts),
        last_self_review_id=review_id,
    )

    return {
        "project_id": project_id,
        "self_review_id": review_id,
        "path": str(gaps_path.as_posix()),
        "self_review_report": str(report_path.as_posix()),
        "decision_register": str(register_path.as_posix()),
        "merged": [gap["id"] for gap in merged_new],
        "skipped_duplicates": skipped,
        "decisions": decision_ids,
        "gap_counts": counts,
    }


def validate_self_review_decisions(data: dict[str, Any], grounding_text: str) -> list[dict[str, str]]:
    return validate_cited_decisions(data, grounding_text, label="self-review")


def specs_sources_exist(base: Path) -> bool:
    return layout.artifact_path(base, "prd").exists() or layout.artifact_path(base, "specs").exists()


def self_review_grounding_text(base: Path) -> str:
    paths: list[Path] = []
    for key in ("brief", "prd", "specs"):
        path = layout.artifact_path(base, key)
        if path.exists():
            paths.append(path)
    units = layout.artifact_path(base, "units_dir")
    if units.exists():
        paths.extend(sorted(units.glob("*.md")))
    # the 0.5x packs folder held the context-request packs and the exports too; v2 keeps them in their own folders
    for context in layout.outermost(layout.artifact_path(base, key) for key in ("packs_dir", "requests_dir", "exports_dir")):
        if context.exists():
            paths.extend(sorted(context.glob("**/*.md")))
    chunks: list[str] = []
    for path in paths:
        try:
            chunks.append(path.read_text(encoding="utf-8"))
        except OSError:
            continue
    return "\n\n".join(chunks)


def render_self_review_report(
    project_id: str,
    label: str,
    merged: list[dict[str, str]],
    skipped: list[str],
    decisions: list[dict[str, str]],
) -> str:
    gap_rows = "\n".join(
        f"| `{gap['id']}` | {gap['lens']} | {gap['severity']} | {gap['question']} | {gap.get('evidence_mention', '')} |"
        for gap in merged
    ) or "| N/A | N/A | N/A | No new self-review gaps merged. | N/A |"
    decision_rows = "\n".join(
        f"| `{item['id']}` | {item['risk']} | {item['reversibility']} | {item['decision']} | {item['evidence']} |"
        for item in decisions
    ) or "| N/A | N/A | N/A | No hard-to-reverse decisions registered. | N/A |"
    supersession = "\n".join(
        f"- `{item['id']}` supersedes `{item['supersedes']}`"
        for item in decisions
        if item.get("supersedes")
    )
    supersession_block = f"\n\nSupersessions:\n\n{supersession}\n" if supersession else ""
    skipped_block = ", ".join(f"`{gap_id}`" for gap_id in skipped) or "None."
    return f"""# Skeptical Self-Review - {project_id}

Source: `{label}`. Origin: `self-review`.

This report records adversarial review findings over generated PRD/spec artifacts.
The runtime accepted only findings and decisions with verbatim local citations.
It does not rewrite PRD/specs automatically.

## Self-Review Gaps

| Gap ID | Lens | Severity | Question | Evidence Cited |
| --- | --- | --- | --- | --- |
{gap_rows}

Skipped duplicate gaps: {skipped_block}

## Hard-To-Reverse Decisions

| Decision ID | Risk | Reversibility | Decision | Evidence Cited |
| --- | --- | --- | --- | --- |
{decision_rows}{supersession_block}
"""
