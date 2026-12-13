"""H29b R2: deterministic backfill of the pieces ledger from the structures Sentinel already governs.

Each extractor reads one governed structure and emits pieces; nothing is inferred and no agent is involved:

- closed gaps and the closed decisions of a change -> ``decision``;
- the prototype inventory -> ``screen`` / ``component`` / ``message``;
- the harvest (R-4) -> ``screen`` (B6), ``journey`` (B7), ``business_rule`` (B8), ``system_fact`` (B0-B5);
  HECHO is ``confirmed``, INFERIDO is ``inferred``, NO ENCONTRADO / FUERA DEL CODIGO / DIVERGENCIA state no fact;
- the glossary -> ``term``; the KLU units -> ``fact`` / ``assumption``;
- the confirmed extraction of the request (R-5) -> ``business_rule`` / ``acceptance_criterion`` /
  ``decision`` / ``requirement``.

Only governed state is read, never ``.sentinel/cache/**``. A piece whose every citation points to a retired
or superseded source row is emitted ``superseded`` (``source_retired`` / ``source_superseded``), not dropped.
``refresh_pieces`` merges the emission into the versioned ledger and saves it only when its bytes change.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..core import layout
from ..core.markdown import parse_table_rows
from ..core.paths import project_client, workspace_path
from ..core.time import utc_now
from . import pieces
from .pieces import canonical_key, make_piece, sha8

_FNN = re.compile(r"^F-\d+$")
_WORKSPACE_PREFIX = re.compile(r"^workspaces/[^/]+/projects/[^/]+/")
_DEAD = {"retired": "source_retired", "superseded": "source_superseded"}
_KLU_KEY_LINKS = ("seed", "decision", "assumption", "gap")
_EXTRACTION_KINDS = {"rule": "business_rule", "criterion": "acceptance_criterion", "decision": "decision",
                     "story": "requirement"}
_HARVEST_KIND = {"B6": "screen", "B7": "journey", "B8": "business_rule"}
_TITLE = 120


@dataclass
class _Ctx:
    project_id: str
    base: Path
    client: str
    rows: dict[str, dict[str, Any]]
    changes: dict[str, dict[str, Any]]
    events: dict[str, str] = field(default_factory=dict)

    def scope(self, change_id: str | None = None) -> dict[str, Any]:
        return {"project_id": self.project_id, "change_id": change_id, "client_id": self.client}

    def change_of_source(self, source_id: str) -> str | None:
        for change_id in sorted(self.changes):
            entry = self.changes[change_id]
            if source_id in (entry.get("sources") or []) or source_id in (entry.get("harvests") or []):
                return change_id
        return None


def _ctx(project_id: str) -> _Ctx:
    from ..changes import list_changes
    from ..sources import load_source_manifest

    rows = {str(row["id"]): row for row in load_source_manifest(project_id).get("registry", [])
            if isinstance(row, dict) and row.get("id")}
    events: dict[str, str] = {}
    for source_id in sorted(rows):
        for event in rows[source_id].get("events") or []:
            if event.get("event_id"):
                events.setdefault(str(event["event_id"]), source_id)
    return _Ctx(project_id, workspace_path(project_id), project_client(project_id), rows, dict(list_changes(project_id)), events)


def _squash(text: object) -> str:
    return " ".join(str(text or "").split())


def _title(text: object) -> str:
    text = _squash(text)
    return text if len(text) <= _TITLE else text[:_TITLE - 1].rstrip() + "…"


def _row_path(row: dict[str, Any] | None) -> str | None:
    if not row:
        return None
    candidates = (row.get("copies") or []) or (row.get("paths") or [])
    return _WORKSPACE_PREFIX.sub("", str(candidates[0]).replace("\\", "/")) if candidates else None


def _cite(ctx: _Ctx, source_id: object, quote: object, *, line: object = None, line_end: object = None,
          path: object = None, match: str = "exact") -> dict[str, Any]:
    from ..source_registry import row_role

    sid = str(source_id or "").strip()
    row = ctx.rows.get(sid) if _FNN.match(sid) else None
    first = int(line) if str(line or "").isdigit() else None
    last = int(line_end) if str(line_end or "").isdigit() else first
    return {"source_id": sid or None, "path": _WORKSPACE_PREFIX.sub("", str(path).replace("\\", "/")) if path else _row_path(row),
            "line_start": first, "line_end": last, "quote": _squash(quote), "match": match,
            "role": row_role(row) if row else None, "kind": row.get("kind") if row else None}


def _answer_sources(ctx: _Ctx, change_id: str) -> dict[str, str]:
    """gap id -> the F-NN of the response file whose answer governs it (later files correct earlier ones)."""
    from ..gaps import parse_gap_responses

    by_path = {}
    for source_id in sorted(ctx.rows):
        for raw in [*(ctx.rows[source_id].get("copies") or []), *(ctx.rows[source_id].get("paths") or [])]:
            by_path.setdefault(_WORKSPACE_PREFIX.sub("", str(raw).replace("\\", "/")), source_id)
    found: dict[str, str] = {}
    for rel in ctx.changes[change_id].get("responses", []) or []:
        path = Path(rel) if Path(rel).is_absolute() else ctx.base / rel
        source_id = by_path.get(_WORKSPACE_PREFIX.sub("", str(rel).replace("\\", "/")))
        try:
            parsed = parse_gap_responses(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        for gap_id, response in parsed.items():
            if source_id and str(response.get("answer", "")).strip():
                found[gap_id] = source_id
    return found


def _change_ids(ctx: _Ctx) -> list[str | None]:
    return [None, *sorted(ctx.changes)]


# --- decisions -------------------------------------------------------------------------------------


def _project_answers(ctx: _Ctx) -> dict[str, dict[str, str]]:
    """gap id -> the latest confirmed row of `decisions.md` (Decision, Decided by, event) for the project's closures."""
    path = layout.artifact_path(ctx.base, "decisions")
    if not path.exists():
        return {}
    answers: dict[str, dict[str, str]] = {}
    header: list[str] = []
    for cells in parse_table_rows(path.read_text(encoding="utf-8-sig"), skip_separator_rows=True, drop_decided_by=False):
        if cells and cells[0] == "Decision ID":
            header = cells
            continue
        row = {name: cells[i] for i, name in enumerate(header) if i < len(cells)}
        gap_id = row.get("Gap ID", "").strip("`")
        if cells and cells[0].startswith("AUTO-DEC-") and gap_id.startswith("GAP-") and row.get("Status", "").upper() == "CONFIRMED":
            answers[gap_id] = {"answer": row.get("Decision", ""), "decided_by": row.get("Decided by", ""),
                               "event": row.get("Source", "").strip("`")}
    return answers


def from_decisions(project_id: str, ctx: _Ctx | None = None) -> list[dict[str, Any]]:
    """Closed project gaps and the closed decisions of every change, one ``decision`` each."""
    from ..crosses.record import RETIRE_NOTE
    from ..decision_conflicts import CONFLICT_RETIRED_CLOSURE
    from ..decision_memory import closed_decisions
    from ..gaps import ASSUMED_CLOSURE, SUPERSEDED_CLOSURE, parse_gap_rows

    ctx = ctx or _ctx(project_id)
    out: list[dict[str, Any]] = []
    gaps_path = layout.artifact_path(ctx.base, "gaps")
    answers = _project_answers(ctx)
    retired_notes = set(RETIRE_NOTE.values())
    skipped = {ASSUMED_CLOSURE, SUPERSEDED_CLOSURE, CONFLICT_RETIRED_CLOSURE}
    for row in parse_gap_rows(gaps_path.read_text(encoding="utf-8-sig")) if gaps_path.exists() else []:
        gap_id = str(row.get("id", "")).strip().strip("`")
        if gap_id in ("", "NONE") or gap_id.startswith("GAP-COV-"):
            continue
        if str(row.get("status", "")).strip("`").strip().upper() != "CLOSED":
            continue
        if str(row.get("resolution_note", "")).strip() in retired_notes or \
                str(row.get("closure_reason", "")).strip("`").strip().lower() in skipped:
            continue
        decided = answers.get(gap_id)
        if not decided or not decided["answer"]:
            continue  # closed without a recorded answer: nothing states the decision
        question = _squash(row.get("question"))
        source_id = ctx.events.get(decided["event"], "")
        cites = [_cite(ctx, source_id, decided["answer"], match="normalized")] if source_id else []
        out.append(make_piece(
            kind="decision", key=gap_id, title=question or gap_id, narrative=f"{question} — {decided['answer']}",
            citations=cites, certainty="confirmed", scope=ctx.scope(),
            attrs={"question": question, "answer": decided["answer"], "decided_by": decided["decided_by"] or None},
            links=[{"rel": "answers", "target": gap_id}], entity_keys=[gap_id]))
    for change_id in sorted(ctx.changes):
        answered_in = _answer_sources(ctx, change_id)
        for item in closed_decisions(project_id, change_id):
            answer = _squash(item.get("answer"))
            if not answer:
                continue
            cites = [_cite(ctx, c.get("source_id"), c.get("quote"), line=c.get("line")) for c in item.get("citations", [])
                     if c.get("quote")]
            if not cites and item["id"] in answered_in:  # no verbatim quote: the answer file itself backs the decision
                cites = [_cite(ctx, answered_in[item["id"]], answer, match="normalized")]
            question = _squash(item.get("question"))
            out.append(make_piece(
                kind="decision", key=f"{change_id}.{item['id']}", title=question or item["id"],
                narrative=f"{question} — {answer}", citations=cites, certainty="confirmed", scope=ctx.scope(change_id),
                attrs={"question": question, "answer": answer, "option": item.get("option") or None,
                       "decided_by": item.get("owner") or None},
                links=[{"rel": "answers", "target": item["id"]}], entity_keys=[item["id"]]))
    return out


# --- prototype -------------------------------------------------------------------------------------


def from_prototype(project_id: str, ctx: _Ctx | None = None) -> list[dict[str, Any]]:
    """Screens and their elements from the prototype inventory of the project and of every change."""
    from ..prototype import PrototypeError, load_inventory

    ctx = ctx or _ctx(project_id)
    out: list[dict[str, Any]] = []
    for change_id in _change_ids(ctx):
        try:
            inventory = load_inventory(project_id, change_id)
        except PrototypeError:
            continue
        for proto in inventory.get("prototypes", []):
            source_id = str(proto.get("source") or "")
            path = proto.get("path")
            for screen in proto.get("screens", []):
                screen_key = f"{source_id}.{screen['id']}"
                screen_id = f"screen:{screen_key}"
                label = screen.get("title") or screen.get("key") or screen["id"]
                out.append(make_piece(
                    kind="screen", key=screen_key, title=label, narrative=label, certainty="confirmed",
                    scope=ctx.scope(change_id), attrs={"key": screen.get("key")}, entity_keys=[canonical_key(label)],
                    citations=[_cite(ctx, source_id, label, line=screen.get("line"), path=path)]))
                for element in screen.get("elements", []):
                    text = element.get("text") or ""
                    if not text:
                        continue
                    is_message = element.get("kind") == "message"
                    kind = "message" if is_message else "component"
                    attrs = {"screen_ref": screen_id, **({"text": text} if is_message else {"kind": element.get("kind")})}
                    out.append(make_piece(
                        kind=kind, key=f"{source_id}.{element['id']}", title=text, narrative=text, certainty="confirmed",
                        scope=ctx.scope(change_id), attrs=attrs, links=[{"rel": "part_of", "target": screen_id}],
                        citations=[_cite(ctx, source_id, text, line=element.get("line"), path=path)]))
    return out


# --- harvest ---------------------------------------------------------------------------------------


def from_harvest(project_id: str, ctx: _Ctx | None = None) -> list[dict[str, Any]]:
    """R-4: HECHO and INFERIDO entries; NO ENCONTRADO, FUERA DEL CODIGO and DIVERGENCIA state no fact."""
    from ..harvest import BLOCK_PLACES, load_harvest

    ctx = ctx or _ctx(project_id)
    record = load_harvest(ctx.base)
    out: list[dict[str, Any]] = []
    for entry in record.get("entries", []) or []:
        certainty = {"fact": "confirmed", "inferred": "inferred"}.get(str(entry.get("kind")))
        text = _squash(entry.get("text"))
        if certainty is None or not text:
            continue
        block = str(entry.get("block") or "")
        kind = _HARVEST_KIND.get(block, "system_fact")
        source_id = str(entry.get("source_id") or record.get("source_id") or "")
        attrs = {"block": block, "ref": entry.get("ref") or None, "brief_place": BLOCK_PLACES.get(block)} \
            if kind == "system_fact" else {}
        out.append(make_piece(
            kind=kind, key=f"{block}.{canonical_key(text)[:48].strip('_')}", title=_title(text), narrative=text,
            certainty=certainty, scope=ctx.scope(ctx.change_of_source(source_id) if source_id else None), attrs=attrs,
            citations=[_cite(ctx, source_id, text, line=entry.get("line"))]))
    return out


# --- glossary / KLU --------------------------------------------------------------------------------


def from_glossary(project_id: str, ctx: _Ctx | None = None) -> list[dict[str, Any]]:
    from ..glossary import load_glossary

    ctx = ctx or _ctx(project_id)
    out: list[dict[str, Any]] = []
    for entry in load_glossary(project_id):
        name = _squash(entry.get("term"))
        definition = _squash(entry.get("definition"))
        key = canonical_key(name)
        if not key or not definition:
            continue
        source_id = str(entry.get("source") or "")
        out.append(make_piece(
            kind="term", key=key, title=name, narrative=definition, scope=ctx.scope(),
            certainty="inferred" if entry.get("inferred") else "confirmed",
            attrs={"canonical": entry.get("canonical") or None, "not_confuse": entry.get("not_confuse") or None},
            entity_keys=[key], citations=[_cite(ctx, source_id, definition)] if source_id else []))
    return out


def from_klu(project_id: str, ctx: _Ctx | None = None) -> list[dict[str, Any]]:
    """Current KLU units: CONFIRMED / INFERRED -> ``fact``, ASSUMED -> ``assumption``; OPEN is not a statement."""
    from ..core.io import read_json

    ctx = ctx or _ctx(project_id)
    data = read_json(layout.artifact_path(ctx.base, "knowledge_state_json"), {}) or {}
    out: list[dict[str, Any]] = []
    for unit in data.get("units", []) if isinstance(data, dict) else []:
        status = str(unit.get("status") or "").upper()
        statement = _squash(unit.get("statement"))
        if status not in ("CONFIRMED", "INFERRED", "ASSUMED") or not statement or unit.get("invalid_at") is not None:
            continue
        links = [link for link in unit.get("links", []) or [] if isinstance(link, dict)]
        anchor = next((str(link["target"]) for link in links if link.get("type") in _KLU_KEY_LINKS and link.get("target")), "")
        evidence = unit.get("evidence") or {}
        trace = str(evidence.get("trace_id") or "")
        cites = [_cite(ctx, trace if _FNN.match(trace) else None, evidence["quote"])] if evidence.get("quote") else []
        out.append(make_piece(
            kind="assumption" if status == "ASSUMED" else "fact", key=anchor or sha8(statement), title=_title(statement),
            narrative=statement, certainty="confirmed" if status == "CONFIRMED" else "inferred", scope=ctx.scope(),
            attrs={"klu_status": status}, klu_id=str(unit.get("id") or "") or None, citations=cites,
            links=[{"rel": "derived_from", "target": str(unit.get("id"))}] if unit.get("id") else []))
    return out


# --- extraction ------------------------------------------------------------------------------------


def from_extraction(project_id: str, ctx: _Ctx | None = None) -> list[dict[str, Any]]:
    """Confirmed ``requisito`` proposals whose element is still the one they were confirmed against."""
    from ..extraction.inventory import element_lines, load_inventory
    from ..extraction.proposals import load_proposals

    ctx = ctx or _ctx(project_id)
    out: list[dict[str, Any]] = []
    for change_id in _change_ids(ctx):
        inventory = load_inventory(ctx.base, change_id)  # type: ignore[arg-type]
        if not inventory:
            continue
        items = load_proposals(ctx.base, change_id).get("items", {})  # type: ignore[arg-type]
        for element in inventory.get("elements", []):
            kind = _EXTRACTION_KINDS.get(str(element.get("kind")))
            item = items.get(element.get("id")) or {}
            if kind is None or item.get("status") != "confirmed" or item.get("treatment") != "requisito":
                continue
            if item.get("element_sha") != element.get("sha"):
                continue  # the request moved after the BA confirmed it: the proposal no longer describes it
            text = _squash(item.get("quote")) or _squash(element.get("excerpt"))
            if not text:
                continue
            first, last = element_lines(element)
            out.append(make_piece(
                kind=kind, key=f"{change_id or 'project'}.{element['id']}", title=_title(text), narrative=text,
                certainty="confirmed", scope=ctx.scope(change_id), attrs={"element_id": element["id"]},
                entity_keys=[element["id"]],
                citations=[_cite(ctx, element.get("source_id"), text, line=first, line_end=last, path=element.get("path"),
                                 match="exact" if item.get("quote") else "normalized")]))
    return out


# --- everything ------------------------------------------------------------------------------------

EXTRACTORS = (from_decisions, from_prototype, from_harvest, from_glossary, from_klu, from_extraction)


def _apply_source_validity(ctx: _Ctx, found: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A piece none of whose citations rests on a live source row is ``superseded`` (``source_retired`` first)."""
    for piece in found:
        cited = [ctx.rows.get(str(c.get("source_id"))) if c.get("source_id") else None for c in piece["citations"]]
        if not cited or any(row is None or row.get("validity") not in _DEAD for row in cited):
            continue
        reasons = {_DEAD[row["validity"]] for row in cited if row}
        piece["status"] = "superseded"
        piece["status_reason"] = "source_retired" if "source_retired" in reasons else "source_superseded"
    return found


def extract_all(project_id: str) -> list[dict[str, Any]]:
    """Every piece the governed structures state, sorted; source validity applied."""
    ctx = _ctx(project_id)
    found = [piece for extractor in EXTRACTORS for piece in extractor(project_id, ctx)]
    found = _apply_source_validity(ctx, found)
    return sorted(found, key=lambda p: (p["piece_id"], p["fingerprint"]))


def refresh_pieces(project_id: str, *, now: str | None = None) -> dict[str, Any]:
    """Merge the backfill into the pieces ledger and save it when its bytes change (idempotent)."""
    emitted = extract_all(project_id)
    previous = pieces.load_ledger(project_id)
    path = layout.artifact_path(workspace_path(project_id), "kb_pieces_json")
    if not emitted and not previous["pieces"]:
        return {"changed": False, "total": 0, "by_kind": {}, "path": path.as_posix()}
    payload = pieces.merge_pieces(previous, emitted, now or utc_now())
    changed = pieces.save_ledger(project_id, payload)
    return {"changed": changed, "total": payload["summary"]["total"], "by_kind": payload["summary"]["by_kind"],
            "path": path.as_posix()}
