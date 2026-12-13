"""IMP-414 (H27 inc 5a) task 3: the control table of the consolidation, element by element.

The coverage of the extraction counts treatments, not whether a decision that touches an element was applied to its text.
This module crosses every element of the request with the closed decisions that link to it and says, for each one,
whether it is included as it stands, modified (its replacement text is confirmed), excluded (a discard) or pending.
Nothing here decides: it reads the extraction, the closed decisions and `extraction/consolidation.json`.
"""
from __future__ import annotations

import json
import re
from hashlib import sha256
from pathlib import Path
from typing import Any

from .core import layout
from .changes import change_language, get_change
from .core.io import write_json, write_text
from .core.paths import workspace_path
from .extraction.consolidation import (
    KEEPS_REQUEST, RETIRES, decisions_moved, governing_decisions, keeps_request, linked, load_consolidation, retires,
)
from .extraction.inventory import element_lines
from .extraction.lines import format_ranges

__all__ = [
    "KEEPS_REQUEST", "RETIRES", "keeps_request", "retires", "consolidation_control", "consolidation_sha",
    "write_consolidation_control", "control_dir", "losing_values", "stale_losing_stories",
]

STATUSES = ("incluido", "modificado", "excluido", "pendiente")
ENGLISH = {"incluido": "included", "modificado": "modified", "excluido": "excluded", "pendiente": "pending"}

_TEXT = {
    "unconfirmed": ("sin confirmar en la extracción", "not confirmed in the extraction"),
    "retired": ("{gap} lo saca del cambio: proponelo como descarte", "{gap} takes it out of the change: propose it as a discard"),
    "proposed": ("reemplazo sin confirmar", "replacement not confirmed"),
    "moved": ("la decisión {gaps} cambió: reconfirmá el reemplazo", "the decision {gaps} changed: confirm the replacement again"),
    "missing": ("falta reemplazo o --keep-text para {gaps}", "a replacement or --keep-text is missing for {gaps}"),
    "kept": ("se conserva el texto del pedido: {reason}", "the request text stays: {reason}"),
    "head": ("# Control de consolidación — {cid}", "# Consolidation control — {cid}"),
    "internal": ("> Interno: no forma parte del entregable.", "> Internal: not part of the deliverable."),
    "table": ("| Elemento | Estado | GAP | Reemplazo | Motivo |", "| Element | Status | GAP | Replacement | Reason |"),
    "to_do": ("## Para consolidar", "## To consolidate"),
    "decision": ("- Decisión: {gaps}", "- Decision: {gaps}"),
    "lines": ("- Líneas: {lines}", "- Lines: {lines}"),
    "text": ("- Texto:", "- Text:"),
}


def _t(code: str, language: str, **values: Any) -> str:
    spanish, english = _TEXT[code]
    return (spanish if language == "es" else english).format(**values)


def control_dir(project_id: str, change_id: str) -> Path:
    return layout.artifact_path(workspace_path(project_id), "discovery_dir", change=change_id)


def _confirmed(items: dict, element: dict) -> bool:
    item = items.get(element["id"]) or {}
    return item.get("status") == "confirmed" and item.get("element_sha") == element.get("sha")


def _sha_text(text: str) -> str:
    return sha256(str(text).encode("utf-8")).hexdigest()[:16]


def _build(project_id: str, change_id: str) -> tuple[dict, dict[str, dict]]:
    """The control and, per pending element that needs a replacement, `{"gaps", "lines"}` for the worksheet."""
    from .extraction.coverage import extraction_view

    change = get_change(project_id, change_id)
    language = "es" if change_language(project_id, change) == "es" else "en"
    view = extraction_view(project_id, change_id)
    empty = {"rows": [], "counts": {k: 0 for k in STATUSES}, "pending": [], "unconfirmed": [], "state": view["state"]}
    if view["state"] == "missing":
        return empty, {}
    store = load_consolidation(workspace_path(project_id), change_id)
    decisions = governing_decisions(project_id, change_id)
    rows: list[dict] = []
    needs: dict[str, dict] = {}
    unconfirmed: list[str] = []
    shas: dict[str, str] = {}
    for element in view["elements"]:
        element_id = str(element["id"])
        row = {"element": element_id, "status": "pendiente", "gaps": [], "replacement": "", "reason": ""}
        rows.append(row)
        item = view["items"].get(element_id) or {}
        mine = [d for d in decisions if linked(d, element)]
        if not _confirmed(view["items"], element):
            row["reason"] = _t("unconfirmed", language)
            continue
        retiring = [d["id"] for d in mine if retires(d)]
        if item.get("treatment") == "descarte":
            row.update(status="excluido", gaps=retiring, reason=str(item.get("reason") or ""))
            continue
        if retiring:
            row.update(gaps=retiring, reason=_t("retired", language, gap=retiring[0]))
            continue
        changing = [str(d["id"]) for d in mine if not keeps_request(d, element) and not retires(d)]
        row["gaps"] = changing
        replacement = store["replacements"].get(element_id) or {}
        current = replacement.get("element_sha") == element.get("sha")
        if current and replacement.get("status") == "proposed":
            row["reason"] = _t("proposed", language)
            row["replacement"] = str(replacement.get("id") or f"REP-{element_id}")
            unconfirmed.append(element_id)
            continue
        moved = decisions_moved(replacement, {str(d["id"]): d for d in decisions}) if current else []
        if current and replacement.get("status") == "confirmed" and moved:
            row["reason"] = _t("moved", language, gaps=", ".join(moved))
            row["replacement"] = str(replacement.get("id") or f"REP-{element_id}")
            unconfirmed.append(element_id)
            continue
        covered = set(replacement.get("decisions") or []) if current and replacement.get("status") == "confirmed" else set()
        kept = {g: v for g, v in (store["kept"].get(element_id) or {}).items() if isinstance(v, dict)}
        missing = [g for g in changing if g not in covered and g not in kept]
        if missing:
            row["reason"] = _t("missing", language, gaps=", ".join(missing))
            needs[element_id] = {"gaps": changing, "lines": format_ranges([element_lines(element)])}
            continue
        if covered & set(changing):
            row.update(status="modificado", replacement=str(replacement.get("id") or f"REP-{element_id}"))
            shas[element_id] = _sha_text(
                f"{replacement.get('text', '')}|{json.dumps(replacement.get('decision_shas') or {}, sort_keys=True)}")
        else:
            row["status"] = "incluido"
            if changing:
                first = next(g for g in changing if g in kept)
                row["reason"] = _t("kept", language, reason=str(kept[first].get("reason") or ""))
    counts = {k: sum(1 for r in rows if r["status"] == k) for k in STATUSES}
    pending = [r["element"] for r in rows if r["status"] == "pendiente"]
    return {"rows": rows, "counts": counts, "pending": pending, "unconfirmed": unconfirmed, "state": view["state"],
            "_shas": shas}, needs


def consolidation_control(project_id: str, change_id: str) -> dict:
    """Per element of the request: `incluido`, `modificado`, `excluido` or `pendiente` (read, never written)."""
    result, _needs = _build(project_id, change_id)
    result.pop("_shas", None)
    return result


def consolidation_sha(project_id: str, change_id: str) -> str:
    """16 hex that move when an element changes status, its decisions or the text of its replacement."""
    result, _needs = _build(project_id, change_id)
    shas = result.get("_shas", {})
    payload = [(r["element"], r["status"], r["gaps"], shas.get(r["element"], "")) for r in result["rows"]]
    return sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]


# --- IMP-439 (D-01): where a value a decision overruled still stands in what was derived -----------------------------

# Round quantities of the Compras vocabulary, written in words: value -> (English, Spanish). Without a number in the text
# (a paraphrase such as "a high amount") there is nothing to detect: that is the documented limit.
_UNIT_WORDS = {1: ("one", "un"), 2: ("two", "dos"), 3: ("three", "tres"), 4: ("four", "cuatro"), 5: ("five", "cinco"),
               6: ("six", "seis"), 7: ("seven", "siete"), 8: ("eight", "ocho"), 9: ("nine", "nueve"), 10: ("ten", "diez")}
_THOUSAND_WORDS = {10: ("ten", "diez"), 20: ("twenty", "veinte"), 25: ("twenty[- ]five", "veinticinco"), 50: ("fifty", "cincuenta"),
                   100: ("(?:one|a) hundred", "cien"), 200: ("two hundred", "doscientos"), 500: ("five hundred", "quinientos")}
_NUMBER = re.compile(r"\d{1,3}(?:[.,]\d{3})+|\d+")
_DELIVERED = re.compile(r"(?:delivered in|entregado en) r\d+", re.I)


def _spoken_forms(token: str) -> list[str]:
    """Regexes for the same quantity written in words (es and en), for the round quantities of the table."""
    if not _NUMBER.fullmatch(token):
        return []
    value = int(re.sub(r"\D", "", token))
    forms: list[str] = []
    if value % 1_000_000 == 0 and (value // 1_000_000) in _UNIT_WORDS:
        n = value // 1_000_000
        english, spanish = _UNIT_WORDS[n]
        forms += [rf"(?:{english}|{n}) million", rf"(?:{spanish}|{n}) mill(?:ón|on|ones)"]
    elif value % 1000 == 0 and (value // 1000) in _THOUSAND_WORDS:
        n = value // 1000
        english, spanish = _THOUSAND_WORDS[n]
        forms += [rf"(?:{english}|{n}) thousand", rf"(?:{spanish}|{n}) mil"]
    return forms


def _holds(token: str, text: str) -> bool:
    from .extraction.consolidation import _has_token

    return _has_token(token, text) or any(re.search(rf"(?<!\w){form}(?!\w)", text, re.I) for form in _spoken_forms(token))


def _derived_files(project_id: str, change_id: str) -> list[Path]:
    """The files written from the extraction rows and the brief: EARS rows, specs and PRD, stories, test cases."""
    from .story_ids import change_item_path, change_story_paths

    base = workspace_path(project_id)
    found: list[Path] = [layout.artifact_path(base, "requirements", change=change_id), change_item_path(base, change_id, f"EPIC-{change_id}")]
    from .core.io import read_json

    partition = read_json(layout.artifact_path(base, "series_partition", change=change_id), None)
    releases = [str(r) for r in (partition.get("releases") or [])] if isinstance(partition, dict) else []
    keys = ("specs_dir", "backlog_dir", "quality_dir")
    folders = [layout.artifact_path(base, key, change=change_id) for key in keys]
    folders += [layout.artifact_path(base, key, change=change_id, release=rid) for rid in releases for key in keys]
    for folder in layout.outermost(folders):  # v2: a release's folders sit beside the change's, not inside them
        found += sorted(folder.rglob("*.md")) if folder.is_dir() else []
    found += change_story_paths(base, change_id)  # the folder walk above already holds them while the change is open
    return [p for p in dict.fromkeys(found) if p.is_file()]


def _decided_value(decision: dict) -> str:
    from .extraction.consolidation import _significant_tokens

    wins = [str(decision.get("answer") or ""), *(str(c.get("quote") or "") for c in decision.get("citations") or []
                                                if c.get("side") != "pedido")]
    for text in wins:
        found = _significant_tokens(text)
        if found:
            return found[0]
    return ""


def losing_values(project_id: str, change_id: str) -> list[dict]:
    """The one producer: per element whose replacement is confirmed, the figure its decision gave up that a derived file still says.

    Each item is `{element, elements, decision, value, decided_value, derived_in, review}`; one per decision and figure (`element` joins `elements`). `derived_in` are the files to regenerate;
    `review` are the ones that cannot be regenerated: a closed release, a story already Done or under way, and the lines that
    only quote what a closed release delivered. The figure is found by its digits and by its words (es/en, round quantities).
    A figure that an element kept as written still holds is not a loser.
    """
    from .backlog.status import story_lifecycle_state
    from .core.io import read_json
    from .extraction.consolidation import _losing_tokens
    from .extraction.inventory import load_inventory
    from .extraction.proposals import _element_text_cached

    result, _needs = _build(project_id, change_id)
    modified = [r for r in result["rows"] if r["status"] == "modificado"]
    if not modified:
        return []
    base = workspace_path(project_id)
    elements = list((load_inventory(base, change_id) or {}).get("elements", []))
    by_id = {str(e["id"]): e for e in elements}
    cache: dict[str, list[str] | None] = {}
    kept_text = " ".join(_element_text_cached(base, by_id[r["element"]], cache) or ""
                         for r in result["rows"] if r["status"] == "incluido" and r["element"] in by_id)
    decisions = {str(d["id"]): d for d in governing_decisions(project_id, change_id)}
    partition = read_json(layout.artifact_path(base, "series_partition", change=change_id), None)
    closed = set((partition.get("closed") or {}) if isinstance(partition, dict) else {})
    lifecycle = story_lifecycle_state(project_id)
    rows_path = layout.artifact_path(base, "requirements", change=change_id)
    files = []
    for path in _derived_files(project_id, change_id):
        if path == rows_path:  # only the current rows: the table of superseded ones keeps the old statements on purpose
            from .change_requirements import load_change_ears

            files.append((path, "\n".join(str(r["statement"]) for r in load_change_ears(project_id, change_id))))
        else:
            files.append((path, path.read_text(encoding="utf-8", errors="replace")))
    out: list[dict] = []
    for row in modified:
        element = by_id.get(row["element"])
        for gap in row["gaps"]:
            decision = decisions.get(gap)
            if element is None or decision is None:
                continue
            tokens = _losing_tokens(decision, [element]) or (
                _losing_tokens(decision, elements) if row["element"] in (decision.get("holders") or []) else [])
            for token in tokens:
                if _holds(token, kept_text):
                    continue
                derived, review = [], []
                for path, text in files:
                    if not _holds(token, text):
                        continue
                    relative = path.relative_to(base).as_posix()
                    live = "\n".join(line for line in text.splitlines() if not _DELIVERED.search(line))
                    release = layout.release_of(relative, change_id)
                    started = path.name.startswith("US-") and lifecycle.get(path.stem, {}).get("status") in (
                        "Done", "In Progress", "In Review")
                    if (release and release in closed) or started or not _holds(token, live):
                        review.append(relative)
                    else:
                        derived.append(relative)
                if not (derived or review):
                    continue
                same = next((i for i in out if i["decision"] == gap and i["value"] == token), None)
                if same is not None:  # one decision, one figure: the elements it touched share the files that carry it
                    same["elements"].append(row["element"])
                    same["element"] = ", ".join(same["elements"])
                    continue
                out.append({"element": row["element"], "elements": [row["element"]], "decision": gap, "value": token,
                            "decided_value": _decided_value(decision), "derived_in": derived, "review": review})
    return out


def stale_losing_stories(project_id: str, change_id: str) -> list[str]:
    """Mark Stale (same mechanism as a changed spec unit) the not-started stories that still carry a figure a decision gave up.

    A story already Done or under way is never staled here: `losing_values` lists it under `review`. Returns the ids marked.
    """
    from .backlog.hooks import mark_stories_stale
    from .backlog.status import story_lifecycle_state

    from .story_ids import change_backlog_dir

    lifecycle = story_lifecycle_state(project_id)
    base = workspace_path(project_id)
    folders = {layout.rel("backlog_dir"), change_backlog_dir(base, change_id).relative_to(base).as_posix()}  # the change's own folder while open
    ids: list[str] = []
    for item in losing_values(project_id, change_id):
        for relative in item["derived_in"]:
            stem = Path(relative).stem
            if Path(relative).parent.as_posix() in folders and stem.startswith("US-") \
                    and lifecycle.get(stem, {}).get("status", "Draft") in ("Draft", "Ready", "Blocked"):
                ids.append(stem)
    if not ids:
        return []
    return mark_stories_stale(project_id, list(dict.fromkeys(ids)), "a decision overruled a value the story still carries", change_id)


def _cell(value: str) -> str:
    return " ".join(str(value).replace("|", "/").split())


def write_consolidation_control(project_id: str, change_id: str) -> Path:
    """the change's consolidation_control.md (internal worksheet) and its `.json`; returns the `.md` path."""
    change = get_change(project_id, change_id)
    language = "es" if change_language(project_id, change) == "es" else "en"
    result, needs = _build(project_id, change_id)
    result.pop("_shas", None)
    lines = [_t("head", language, cid=change_id), "", _t("internal", language), "", _t("table", language),
             "|---|---|---|---|---|"]
    for row in result["rows"]:
        status = row["status"] if language == "es" else ENGLISH[row["status"]]
        lines.append(f"| {row['element']} | {status} | {_cell(', '.join(row['gaps']))} | {_cell(row['replacement'])} "
                     f"| {_cell(row['reason'])} |")
    if needs:
        lines += ["", _t("to_do", language), ""]
        for element_id, need in needs.items():
            lines += [f"### {element_id}", _t("decision", language, gaps=", ".join(need["gaps"])),
                      _t("lines", language, lines=need["lines"]), _t("text", language), ""]
    base = workspace_path(project_id)
    path = layout.artifact_path(base, "consolidation_control_md", change=change_id)
    write_text(path, "\n".join(lines).rstrip("\n") + "\n")
    write_json(layout.artifact_path(base, "consolidation_control_json", change=change_id), result)
    return path
