"""0.58.0 (owner ruling 5): ``/gaps PROJECT_ID --accept-kb GAP-ID --piece PIECE_ID --by WHO``.

A KB candidate never closes a gap on its own (R-9): the BA confirms it with this command, and only this command. At
accept time the live pieces ledger (``knowledge_pieces.json``) is read again: the piece must exist, be ``current`` and
``confirmed``, keep at least one citation with a source id ``F-NN`` and a quote whose source row is still in force, and
be one of the pieces recorded for that gap in the side file ``kb_candidates``. Any failed check refuses (exit 3) and
says which check failed and what to do; nothing is written.

On success the gap closes through the same plumbing the other closures use: the gap row turns ``CLOSED`` with closure
reason ``kb_accept`` and a note naming who accepted it, the piece and its citation (``F-NN:line «quote»``); the project
writes a decision row in ``decisions.md`` (``materialize_resolution_decisions``, the one /resolve-gaps writes), a
change indexes its decisions from its gap rows (as ``accept_prior_decision`` does). The side file keeps the acceptance
next to the lookup, and the BA-only interview page drops the gap (removed when nothing is left to confirm).

"Match" means the candidate recorded when the gap was looked up (``record_lookups``, once, when the gap opened): the KB
is never searched again at accept time. A gap that has its own closure path is refused with that path (``dedicated``):
the brief settings (``/brief``), a change's ``GAP-SCOPE`` (the border block), a late change ``GAP-CHG-*``
(``--disposition``), a conflict ``GAP-CHQ-*`` or coverage ``GAP-COV-*`` question and any question that offers options
(an option letter in ``/resolve-gaps``), and a ``PRE_DECIDED`` question (``--accept-prior``). ``record_lookups``
records no candidate for those gaps either.

The writes are all or nothing: every file the command touches is read first and, if any step after the first write
fails, written back as it was (removed if it did not exist), so a retry starts from the same state. Derived files an
opted-in brief v2 compile writes on the way (its compile report and inference ledger) are not restored: the next
``/brief`` regenerates them.
"""
from __future__ import annotations

import re
from typing import Any

from ..core import layout
from ..core.io import remove, write_bytes, write_json
from ..core.paths import workspace_path
from ..core.time import utc_now
from ..errors import GateRefusal, InputError
from . import candidates, pieces, search

KB_ACCEPT_ORIGIN = "kb_accept"
_SOURCE_ID = re.compile(r"^F-\d+$")

TEXT = {
    "es": {
        "by": "/gaps --accept-kb necesita --by NOMBRE: quién del equipo acepta la respuesta de la base de conocimiento.",
        "by_agent": "--by {by!r} no es una persona: la aceptación la firma el BA (un agente nunca es el dueño de una decisión).",
        "no_gaps": "No hay gaps para aceptar todavía ({rel}).",
        "unknown_gap": "{gap} no está en {rel}.",
        "closed": "{gap} ya está cerrado: no hay nada que aceptar.",
        "no_piece": "{piece} no existe en la base de conocimiento (knowledge_pieces.json).",
        "not_candidate": "{piece} no es candidata de {gap}: la búsqueda registrada al abrir el gap propuso {listed}.",
        "none_recorded": "ninguna",
        "status": "{piece} ya no está vigente (estado: {status}): una pieza {status} no cierra un gap.",
        "certainty": "{piece} no está confirmada (certeza: {certainty}): solo una pieza confirmada cierra un gap.",
        "citation": "{piece} perdió su cita: no queda una cita F-NN con texto literal de una fuente vigente.",
        "next_answer": "respondé {gap} con /resolve-gaps {project}{change}",
        "next_candidate": "/gaps {project} --accept-kb {gap} --piece {first} --by NOMBRE{change}",
        "note": "aceptado por {by} desde la base de conocimiento: {piece} {cite}",
        "decision": "[kb_accept] {piece} {cite}",
        "message": "{gap} cerrado: {by} aceptó {piece} ({cite})",
        "dedicated": "{gap} se cierra por su propio camino, no con una respuesta de la base de conocimiento: {why}.",
        "why_settings": "son los ajustes del brief, los decide el BA con /brief",
        "why_scope": "es el borde del cambio: se responde con el bloque Borde en /resolve-gaps",
        "why_disposition": "es un cambio tardío: se acepta o rechaza con --disposition",
        "why_options": "pide elegir una opción: se responde con la letra en /resolve-gaps",
        "why_prior": "ya tiene una decisión previa: se confirma con --accept-prior o se responde con /resolve-gaps",
    },
    "en": {
        "by": "/gaps --accept-kb needs --by NAME: who on the team accepts the knowledge base's answer.",
        "by_agent": "--by {by!r} is not a person: the BA signs the acceptance (an agent is never a decision's owner).",
        "no_gaps": "There are no gaps to accept yet ({rel}).",
        "unknown_gap": "{gap} is not in {rel}.",
        "closed": "{gap} is already closed: there is nothing to accept.",
        "no_piece": "{piece} does not exist in the knowledge base (knowledge_pieces.json).",
        "not_candidate": "{piece} is not a candidate of {gap}: the lookup recorded when the gap opened proposed {listed}.",
        "none_recorded": "none",
        "status": "{piece} is no longer in force (status: {status}): a {status} piece does not close a gap.",
        "certainty": "{piece} is not confirmed (certainty: {certainty}): only a confirmed piece closes a gap.",
        "citation": "{piece} lost its citation: no F-NN citation with verbatim text from a source in force is left.",
        "next_answer": "answer {gap} with /resolve-gaps {project}{change}",
        "next_candidate": "/gaps {project} --accept-kb {gap} --piece {first} --by NAME{change}",
        "note": "accepted by {by} from the knowledge base: {piece} {cite}",
        "decision": "[kb_accept] {piece} {cite}",
        "message": "{gap} closed: {by} accepted {piece} ({cite})",
        "dedicated": "{gap} closes through its own path, not with a knowledge-base answer: {why}.",
        "why_settings": "it holds the brief settings, which the BA decides with /brief",
        "why_scope": "it is the change's border: answer it with the Border block in /resolve-gaps",
        "why_disposition": "it is a late change: accept or reject it with --disposition",
        "why_options": "it asks to pick an option: answer it with the letter in /resolve-gaps",
        "why_prior": "an earlier decision already answers it: confirm it with --accept-prior or answer it with /resolve-gaps",
    },
}


def _language(project_id: str, change_id: str | None) -> str:
    if change_id:
        from ..changes import change_language, get_change

        return "es" if change_language(project_id, get_change(project_id, change_id)) == "es" else "en"
    from ..core.text import project_language

    return "es" if project_language(project_id) == "es" else "en"


def _check_by(by: str, text: dict[str, str]) -> str:
    from ..gap_resolution import AGENT_OWNER_TOKENS, _mentions_any

    name = " ".join(str(by or "").split())
    if not name:
        raise InputError(text["by"])
    if _mentions_any(name.lower(), AGENT_OWNER_TOKENS):
        raise InputError(text["by_agent"].format(by=name))
    return name


def dedicated_closure(gap: dict, change_id: str | None = None) -> str | None:
    """The reason key (``why_*``) when ``gap`` closes only through its own command, else None. Also used by
    ``candidates.record_lookups``: such a gap never gets a KB candidate."""
    from ..brief_schema import SETTINGS_GAP_ID
    from ..gaps import PRE_DECIDED
    from ..gaps.render import question_option_labels

    gap_id = str(gap.get("id") or "").strip().strip("`").upper()
    if gap_id == SETTINGS_GAP_ID:
        return "why_settings"
    if change_id and gap_id == "GAP-SCOPE":
        return "why_scope"
    if gap_id.startswith("GAP-CHG-"):
        return "why_disposition"
    if gap_id.startswith(("GAP-CHQ-", "GAP-COV-")) or question_option_labels(str(gap.get("question") or "")):
        return "why_options"
    if str(gap.get("status") or "").strip("`").upper() == PRE_DECIDED:
        return "why_prior"
    return None


def _dedicated_step(why: str, project_id: str, gap_id: str, change_id: str | None) -> str:
    flag = f" --change {change_id}" if change_id else ""
    if why == "why_settings":
        return f"/brief {project_id} --profile PROFILE --genesis GENESIS"
    if why == "why_disposition":
        return f"/gaps {project_id} --id {gap_id} --disposition accepted|rejected --reason TEXT"
    if why == "why_prior":
        return f"/gaps {project_id}{flag} --id {gap_id} --accept-prior"
    return f"/resolve-gaps {project_id} --source ANSWERS.md{flag}"


class _Snapshot:
    """The bytes of every file a command may write, to put back if a later step fails (None = it did not exist)."""

    def __init__(self, paths) -> None:
        self.saved = {}
        for path in paths:
            if path is not None and path not in self.saved:
                self.saved[path] = path.read_bytes() if path.is_file() else None

    def restore(self) -> None:
        for path, data in self.saved.items():
            if data is None:
                remove(path)
            else:
                write_bytes(path, data)


def surviving_citation(project_id: str, row: dict[str, Any]) -> dict[str, Any] | None:
    """The first citation of ``row`` that still anchors it: a source id ``F-NN``, a quote, and a source row in force."""
    from ..sources import source_row

    for cite in row.get("citations") or []:
        source_id = str(cite.get("source_id") or "").strip()
        if not _SOURCE_ID.match(source_id) or not " ".join(str(cite.get("quote") or "").split()):
            continue
        registered = source_row(project_id, source_id)
        if registered is None or str(registered.get("validity") or "current") != "current":
            continue
        return cite
    return None


def citation_text(cite: dict[str, Any]) -> str:
    """``F-NN:a-b «quote»`` of one citation (the form ``search.snippet`` renders)."""
    return search.snippet({"citations": [cite]})


def accept_kb_candidate(project_id: str, gap_id: str, piece_id: str, by: str, change_id: str | None = None) -> dict[str, Any]:
    """Close ``gap_id`` with ``piece_id`` as its evidence, after the live checks; see the module docstring."""
    language = _language(project_id, change_id)
    text = TEXT[language]
    name = _check_by(by, text)
    gap_id = str(gap_id or "").strip().strip("`").upper()
    piece_id = str(piece_id or "").strip().strip("`")
    base = workspace_path(project_id)
    change_flag = f" --change {change_id}" if change_id else ""
    if change_id:
        from ..changes import change_gaps_path

        path = change_gaps_path(base, change_id)
        rel = path.relative_to(base).as_posix()
    else:
        path = layout.artifact_path(base, "gaps")
        rel = layout.rel("gaps")
    if not path.exists():
        raise GateRefusal(text["no_gaps"].format(rel=rel),
                          next_step=f"/gaps {project_id}{change_flag}" if change_id else f"/ingest {project_id}")
    from ..gaps import parse_gap_rows

    rows = [g for g in parse_gap_rows(path.read_text(encoding="utf-8-sig")) if g.get("id") != "NONE"]
    row = next((g for g in rows if str(g.get("id", "")).strip("`") == gap_id), None)
    answer_step = text["next_answer"].format(gap=gap_id, project=project_id, change=change_flag)
    if row is None:
        raise InputError(text["unknown_gap"].format(gap=gap_id, rel=rel), next_step=f"/status {project_id}{change_flag}")
    if str(row.get("status", "")).strip("`").upper() == "CLOSED":
        raise InputError(text["closed"].format(gap=gap_id), next_step=f"/status {project_id}{change_flag}")
    why = dedicated_closure(row, change_id)
    if why:
        raise InputError(text["dedicated"].format(gap=gap_id, why=text[why]),
                         next_step=_dedicated_step(why, project_id, gap_id, change_id))
    live = next((r for r in pieces.load_ledger(project_id).get("pieces", []) if r.get("piece_id") == piece_id), None)
    if live is None:
        raise InputError(text["no_piece"].format(piece=piece_id), next_step=answer_step)
    lookups = candidates.load_lookups(base, change_id)
    entry = lookups.get(gap_id) or {}
    recorded = [str(p) for p in entry.get("pieces") or []]
    if piece_id not in recorded:
        listed = ", ".join(recorded) if recorded else text["none_recorded"]
        step = text["next_candidate"].format(project=project_id, gap=gap_id, first=recorded[0], change=change_flag) if recorded else answer_step
        raise InputError(text["not_candidate"].format(piece=piece_id, gap=gap_id, listed=listed), next_step=step)
    if live.get("status") != "current":
        raise InputError(text["status"].format(piece=piece_id, status=live.get("status")), next_step=answer_step)
    if live.get("certainty") != "confirmed":
        raise InputError(text["certainty"].format(piece=piece_id, certainty=live.get("certainty")), next_step=answer_step)
    cite = surviving_citation(project_id, live)
    if cite is None:
        raise InputError(text["citation"].format(piece=piece_id), next_step=answer_step)

    shown = citation_text(cite)
    row["status"] = "CLOSED"
    row["closure_reason"] = KB_ACCEPT_ORIGIN
    row["resolution_note"] = text["note"].format(by=name, piece=piece_id, cite=shown)
    quote = " ".join(str(cite.get("quote") or "").split())
    acceptance = {"piece_id": piece_id, "by": name, "at": utc_now(), "answer": quote, "citation_text": shown, "citation": {
        k: cite.get(k) for k in ("source_id", "path", "line_start", "line_end", "quote")}}
    lookups[gap_id] = {**entry, "accepted": acceptance}

    from ..crosses.record import _save_change_gaps
    from ..export import _export_file

    side = candidates.candidates_path(base, change_id)
    touched = [path, layout.artifact_path(base, "state"), side, layout.artifact_path(base, "graph"),
               _export_file(base, "gaps-interview-ba.md", change_id)]
    if change_id:
        from ..decision_conflicts import superseded_path

        touched.append(superseded_path(base, change_id))
    else:
        touched += [layout.artifact_path(base, "decisions"), layout.artifact_path(base, "brief")]
    snapshot = _Snapshot(touched)
    result: dict[str, Any] = {"project_id": project_id, **({"change_id": change_id} if change_id else {}),
                              "action": "accept_kb", "gap_id": gap_id, "piece_id": piece_id, "by": name,
                              "citation": shown, "closure_reason": KB_ACCEPT_ORIGIN}
    try:
        _save_change_gaps(project_id, change_id, path, rows)
        if side is not None:
            write_json(side, lookups)
        if change_id:
            result.update(_finish_change(project_id, change_id))
        else:
            result.update(_finish_project(project_id, row, name, piece_id, shown, text))
        ba_page = refresh_ba_page(project_id, change_id)
    except BaseException:
        snapshot.restore()  # all or nothing: a retry starts from the state before this command
        raise
    if ba_page is not None:
        result["ba_page"] = ba_page
    result["message"] = text["message"].format(gap=gap_id, by=name, piece=piece_id, cite=shown)
    return result


def _finish_project(project_id: str, row: dict, by: str, piece_id: str, shown: str, text: dict[str, str]) -> dict[str, Any]:
    """The project's decision row (the one /resolve-gaps writes) under a new EVT, its graph edges and the brief v2."""
    from ..core.graph import add_edge, add_run_node, load_graph
    from ..gap_resolution import mark_downstream_of_rewritten_brief, materialize_resolution_decisions
    from ..ids import EVENT_PREFIX
    from ..memory import reindex_workspace
    from ..workspace import read_state

    gap_id = str(row["id"]).strip("`")
    # an event node of its own type on the decision log (never `change`: memory treats that type as client material)
    decisions_path = layout.artifact_path(workspace_path(project_id), "decisions")
    event_id = add_run_node(project_id, EVENT_PREFIX, "gap_acceptance", decisions_path, f"KB acceptance {gap_id}",
                            status="applied")
    closed = [{"id": gap_id, "answer": text["decision"].format(piece=piece_id, cite=shown), "decided_by": by,
               "decision_status": "confirmed", "lens": str(row.get("lens") or "product").strip("`")}]
    decision_ids = materialize_resolution_decisions(project_id, closed, event_id)
    for node_id in decision_ids:
        add_edge(project_id, event_id, node_id, "confirms")
    for node in load_graph(project_id).get("nodes", []):
        if node.get("type") == "gap_report":
            add_edge(project_id, event_id, node["id"], "resolves")  # as /resolve-gaps links its event to the gap report
    reindex_workspace(project_id)
    from ..compilers.brief_v2 import rewrite_after_gap_close

    brief_path = layout.artifact_path(workspace_path(project_id), "brief")
    before = brief_path.read_bytes() if brief_path.exists() else b""
    brief_v2 = rewrite_after_gap_close(project_id, [gap_id])
    if brief_v2 and brief_path.exists() and brief_path.read_bytes() != before:
        mark_downstream_of_rewritten_brief(project_id, event_id)
    out: dict[str, Any] = {"event_id": event_id, "decision_ids": decision_ids,
                           "gap_counts": read_state(project_id).get("gap_counts")}
    if brief_v2:
        out["brief_v2"] = brief_v2
    return out


def _finish_change(project_id: str, change_id: str) -> dict[str, Any]:
    """A change's decisions are its closed gap rows: index them and re-check conflicts (as ``accept_prior_decision``)."""
    from .. import decision_conflicts
    from ..changes import get_change
    from ..decision_memory import index_change_decisions
    from ..readiness_verdict import change_next_step

    index_change_decisions(project_id, change_id)
    conflicts = decision_conflicts.refresh_decision_conflicts(project_id, change_id)
    return {
        **({"decision_conflicts": conflicts["opened"]} if conflicts["opened"] else {}),
        **({"conflicts_retired": conflicts["retired"]} if conflicts["retired"] else {}),
        "gap_counts": get_change(project_id, change_id).get("gap_counts"),
        "next_step": change_next_step(project_id, change_id),
    }


def refresh_ba_page(project_id: str, change_id: str | None = None) -> str | None:
    """Rewrite an existing BA-only page (``gaps-interview-ba.md``) so an accepted gap leaves it; removed when empty.
    A page that was never exported is not created here (``/export --format interview`` writes it)."""
    from ..export import _export_file, write_kb_confirmation

    target = _export_file(workspace_path(project_id), "gaps-interview-ba.md", change_id)
    if not target.exists():
        return None
    written = write_kb_confirmation(project_id, change_id)
    return str(written.as_posix()) if written is not None else "removed"
