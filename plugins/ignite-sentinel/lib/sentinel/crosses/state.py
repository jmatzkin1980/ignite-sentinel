"""IMP-404 task 3: where each cross-read of a change stands, its summary, fingerprint and report."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ..changes import _squash, change_language, resolve_scope
from ..core import layout
from ..core.io import read_json, write_text
from ..harvest import load_harvest
from ..source_registry import row_role
from ..sources import load_source_manifest
from ..workspace import workspace_path
from . import CROSS_KINDS, cross_path, crosses_dir
from .claims import TAG_NAMES, cross_sources

HARVEST_KINDS = ("fact", "inferred", "not_found", "out_of_code", "divergence")
HARVEST_NAMES = {
    "es": {"fact": "HECHO", "inferred": "INFERIDO", "not_found": "NO ENCONTRADO",
           "out_of_code": "FUERA DEL CÓDIGO", "divergence": "DIVERGENCIA"},
    "en": {"fact": "FACT", "inferred": "INFERRED", "not_found": "NOT FOUND",
           "out_of_code": "OUT OF CODE", "divergence": "DIVERGENCE"},
}
# H27 inc 7a: `codigo` = the code was read (complete); `documental` and `mixta` are partial
PARTIAL_NOT_FOUND = {"es": "no encontrado en una línea de base parcial: confirmar",
                     "en": "not found in a partial baseline: confirm"}
KIND_LABELS = {
    "es": {"linea_de_base": "línea de base", "diseno": "diseño nuevo", "contradicciones": "contradicciones internas"},
    "en": {"linea_de_base": "baseline", "diseno": "new design", "contradicciones": "internal contradictions"},
}
STATE_LABELS = {
    "es": {"done": "hecho", "waived": "descartado", "missing": "falta", "stale": "desactualizado",
           "no_aplica": "no aplica"},
    "en": {"done": "done", "waived": "waived", "missing": "missing", "stale": "stale",
           "no_aplica": "not applicable"},
}


def _empty(state: str) -> dict[str, Any]:
    return {"state": state, "source_id": None, "counts": {}, "gaps": [], "reason": None, "stale_sources": [], "new_sources": [],
            "claims_hash": ""}


def _load(base: Path, change_id: str, kind: str) -> dict | None:
    data = read_json(cross_path(base, change_id, kind), None)
    return data if isinstance(data, dict) else None


def _late_baseline(project_id: str, change: dict) -> list[str]:
    """H27 inc 6a: current baseline sources of the change that came after its last harvest.

    A change without `harvest_basis` (made before 0.33) reads as before: nothing is late.
    """
    basis = change.get("harvest_basis")
    if not isinstance(basis, list):
        return []
    seen = {str(i) for i in basis}
    mine = {str(i) for i in change.get("sources") or []}
    rows = load_source_manifest(project_id).get("registry", [])
    return [str(r["id"]) for r in rows if str(r.get("id")) in mine and str(r["id"]) not in seen
            and r.get("validity", "current") == "current" and row_role(r) == "linea_de_base"]


def _entry_reliability(project_id: str, entry: dict) -> str:
    mine = {str(i) for i in entry.get("sources") or []}
    seen = {str(r.get("reliability")) for r in load_source_manifest(project_id).get("registry", [])
            if str(r.get("id")) in mine and r.get("validity", "current") == "current" and row_role(r) == "linea_de_base"}
    return next((value for value in ("documental", "mixta") if value in seen), "codigo")


def baseline_reliability(project_id: str, change_id: str | None) -> str:
    """H27 inc 7a: `documental`, `mixta` or `codigo` (the default) for the baseline sources current in the view.

    The view is as partial as its least reliable current `linea_de_base` row; a row with no
    `reliability` (every workspace of 0.34) reads as `codigo`.
    """
    return _entry_reliability(project_id, resolve_scope(project_id, change_id).entry)


def is_partial_baseline(project_id: str, change_id: str | None) -> bool:
    return baseline_reliability(project_id, change_id) != "codigo"


def _baseline_state(project_id: str, base: Path, change: dict, record: dict | None) -> dict[str, Any]:
    state = _baseline_state_of(project_id, base, change, record)
    state["reliability"] = _entry_reliability(project_id, change)
    return state


def _baseline_state_of(project_id: str, base: Path, change: dict, record: dict | None) -> dict[str, Any]:
    harvests = [str(i) for i in change.get("harvests") or []]
    if harvests:
        counts = {kind: 0 for kind in HARVEST_KINDS}
        for entry in load_harvest(base).get("entries", []):
            if isinstance(entry, dict) and str(entry.get("source_id")) in harvests and entry.get("kind") in counts:
                counts[entry["kind"]] += 1
        late = _late_baseline(project_id, change)
        return {"state": "stale" if late else "done", "source_ids": harvests,
                "counts": {k: n for k, n in counts.items() if n}, "reason": None,
                "stale_sources": [], "new_sources": late}
    if record and record.get("status") == "waived":
        return {"state": "waived", "source_ids": [], "counts": {}, "reason": str(record.get("reason") or "")}
    waiver = change.get("baseline_waived")
    if waiver:
        return {"state": "waived", "source_ids": [], "counts": {}, "reason": str((waiver or {}).get("reason") or "")}
    return {"state": "missing", "source_ids": [], "counts": {}, "reason": None}


def cross_status(project_id: str, change_id: str) -> dict[str, Any]:
    change = resolve_scope(project_id, change_id).entry
    base = workspace_path(project_id)
    language = change_language(project_id, change)
    current = {
        str(row.get("id")) for row in load_source_manifest(project_id).get("registry", [])
        if row.get("validity", "current") == "current"
    }
    kinds: dict[str, dict[str, Any]] = {
        "linea_de_base": _baseline_state(project_id, base, change, _load(base, change_id, "linea_de_base"))
    }
    sources = cross_sources(project_id, change_id)
    for kind in ("diseno", "contradicciones"):
        record = _load(base, change_id, kind)
        if record is None:
            # no prototype loaded and nothing recorded: there is no design to cross the request with
            kinds[kind] = _empty("no_aplica" if kind == "diseno" and not sources["diseno"] else "missing")
            continue
        basis = record.get("basis") if isinstance(record.get("basis"), dict) else None
        added = [] if basis is None else [
            i for side in ("pedido", "diseno") for i in sources[side] if i not in [str(b) for b in basis.get(side) or []]]
        if record.get("status") == "waived":
            kinds[kind] = {**_empty("stale" if added else "waived"), "reason": str(record.get("reason") or ""),
                           "new_sources": added, "claims_hash": str(record.get("claims_hash") or "")}
        else:
            cited = [str(c.get("source_id")) for claim in record.get("claims", []) for c in claim.get("citations", [])]
            stale = list(dict.fromkeys(i for i in cited if i not in current))
            delta = record.get("pending_delta") if isinstance(record.get("pending_delta"), dict) else None
            kinds[kind] = {
                "state": "stale" if stale or added or delta else "done", "source_id": record.get("source_id"),
                "counts": dict(record.get("counts") or {}), "gaps": list(record.get("gaps") or []),
                "reason": None, "stale_sources": stale, "new_sources": added,
                "claims_hash": str(record.get("claims_hash") or ""),
                **({"delta": dict(delta)} if delta else {}),
            }
    missing = [kind for kind in CROSS_KINDS if kinds[kind]["state"] in ("missing", "stale")]
    status: dict[str, Any] = {
        "kinds": kinds, "missing": missing, "complete": not missing,
        "design_sources": list(cross_sources(project_id, change_id)["diseno"]),
    }
    status["text"] = cross_summary(status, language)
    return status


def cross_summary(status: dict[str, Any], language: str) -> str:
    lang = "es" if language == "es" else "en"
    parts: list[str] = []
    for kind in CROSS_KINDS:
        info = status["kinds"][kind]
        text = f"{KIND_LABELS[lang][kind]}: {STATE_LABELS[lang][info['state']]}"
        counts = info.get("counts") or {}
        if counts:
            names = HARVEST_NAMES[lang] if kind == "linea_de_base" else TAG_NAMES[lang]
            if kind == "linea_de_base" and info.get("reliability", "codigo") != "codigo":
                names = {**names, "not_found": PARTIAL_NOT_FOUND[lang]}  # H27 inc 7a: a partial baseline asks, it does not assert
            order = HARVEST_KINDS if kind == "linea_de_base" else tuple(TAG_NAMES[lang])
            text += " (" + ", ".join(f"{names[tag]} {counts[tag]}" for tag in order if counts.get(tag)) + ")"
        elif info["state"] == "waived":
            text += f" ({'motivo' if lang == 'es' else 'reason'}: {info.get('reason') or '-'})"
        parts.append(text)
    return "; ".join(parts)


def crosses_fingerprint(project_id: str, change_id: str) -> str:
    """12 hex of what the cross-reads decided; empty when the change has none (an older change keeps its brief)."""
    change = resolve_scope(project_id, change_id).entry
    base = workspace_path(project_id)
    surfaces = change.get("new_surfaces") or {}
    has_file = any(cross_path(base, change_id, kind).exists() for kind in CROSS_KINDS)
    if not has_file and not change.get("harvests") and not surfaces:
        return ""
    status = cross_status(project_id, change_id)
    kinds = {}
    for kind in CROSS_KINDS:
        info = status["kinds"][kind]
        kinds[kind] = [info["state"], info["counts"],
                       info["source_ids"] if kind == "linea_de_base" else info.get("claims_hash") or info["source_id"]]
    decisions = {
        str(key): [str(v.get("decision", "")), str(v.get("type", "")), str(v.get("name", "")), str(v.get("reason", ""))]
        for key, v in surfaces.items() if isinstance(v, dict)
    }
    payload = json.dumps({"kinds": kinds, "new_surfaces": decisions}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def _cite_text(cite: dict, lang: str, origins: dict[str, str] | None = None) -> str:
    side = "Pedido" if lang == "es" else "Request"
    if cite["side"] == "diseno":
        side = "Diseño" if lang == "es" else "Design"
    where = f":{cite['line']}" if cite["side"] == "pedido" and cite.get("line") else ""
    opening, closing = ("«", "»") if lang == "es" else ("“", "”")
    origin = (origins or {}).get(str(cite["source_id"]))  # H27 inc 7a: a derived source shows where it comes from
    derived = (f" (derivado de {origin})" if lang == "es" else f" (derived from {origin})") if origin else ""
    return f"{side} {cite['source_id']}{where}{derived} {opening}{_squash(cite['quote'])}{closing}"


def write_cross_report(project_id: str, change_id: str | None) -> Path:
    change = resolve_scope(project_id, change_id).entry
    lang = "es" if change_language(project_id, change) == "es" else "en"
    base = workspace_path(project_id)
    status = cross_status(project_id, change_id)
    what = change_id or project_id
    title = f"# Cruces del pedido — {what}" if lang == "es" else f"# Cross-reads of the request — {what}"
    lines = [title, "", status["text"], ""]
    origins = {sid: str(row["derived_from"]) for sid, row in cross_sources(project_id, change_id)["diseno"].items()
               if row.get("derived_from")}
    for kind in CROSS_KINDS:
        info = status["kinds"][kind]
        lines += [f"## {KIND_LABELS[lang][kind]}", "",
                  f"{'Estado' if lang == 'es' else 'State'}: {STATE_LABELS[lang][info['state']]}"]
        if info["state"] == "waived":
            lines.append(f"{'Motivo' if lang == 'es' else 'Reason'}: {info.get('reason') or '-'}")
        if kind == "linea_de_base":
            if info.get("source_ids"):
                lines.append(f"Harvests: {', '.join(info['source_ids'])}")
            lines.append("")
            continue
        if info["stale_sources"]:
            note = "Fuentes citadas que ya no están vigentes" if lang == "es" else "Cited sources no longer current"
            lines.append(f"{note}: {', '.join(info['stale_sources'])}")
        if info.get("new_sources"):
            note = "Fuentes vigentes que el cruce no leyó" if lang == "es" else "Current sources the cross-read did not read"
            lines.append(f"{note}: {', '.join(info['new_sources'])}")
        record = _load(base, change_id, kind)
        if record and record.get("status") == "done":
            lines.append("")
            names = TAG_NAMES[lang]
            for claim in record.get("claims", []):
                cites = "; ".join(_cite_text(c, lang, origins) for c in claim.get("citations", []))
                arrow = f" → {claim['gap']}" if claim.get("gap") else ""
                tail = f" — {cites}{arrow}" if cites or arrow else ""
                lines.append(f"- [{names[claim['tag']]}] {_squash(claim['text'])}{tail}")
        if record and record.get("status") in ("done", "waived"):
            retired = list(record.get("retired_gaps") or [])
            if retired:
                lead = ("Preguntas retiradas porque esta entrega ya no trae su afirmación: "
                        if lang == "es" else
                        "Questions withdrawn because this delivery no longer carries their claim: ")
                lines += ["", lead + ", ".join(retired)]
            replaced = list(record.get("replaced_gaps") or [])
            if replaced:
                lead = ("Preguntas de afirmaciones reemplazadas (siguen cerradas con su respuesta): "
                        if lang == "es" else
                        "Questions of replaced claims (kept closed with their answer): ")
                lines += ["", lead + ", ".join(replaced)]
        lines.append("")
    from .surfaces import new_surface_candidates

    candidates = new_surface_candidates(project_id, change_id) if change_id else []  # new surfaces are the change's
    if candidates:
        partial = any(item["partial"] for item in candidates)
        head = "## Candidatas a superficie nueva (del harvest)" if lang == "es" else "## New surface candidates (from the harvest)"
        if partial:
            head = head[:-1] + (", línea de base parcial)" if lang == "es" else ", partial baseline)")
        lines += [head, ""]
        for item in candidates:
            if item["decision"] == "accepted":
                verdict = (f"aceptada como {item['type']} «{item['name']}»" if lang == "es"
                           else f"accepted as {item['type']} «{item['name']}»")
            elif item["decision"] == "declined":
                verdict = f"{'descartada' if lang == 'es' else 'declined'}: {item['reason']}"
            else:
                verdict = "pendiente" if lang == "es" else "pending"
            confirm = f" [{PARTIAL_NOT_FOUND[lang]}]" if item["partial"] else ""  # the label travels with each copied line
            lines.append(f"- {item['id']} «{item['text']}»{confirm} ({item['source_id']}:{item['line']}): {verdict}")
        lines.append("")
    path = layout.artifact_path(base, "crosses_report_change", change=change_id) if change_id else layout.artifact_path(base, "crosses_report")
    write_text(path, "\n".join(lines).rstrip() + "\n")
    return path
