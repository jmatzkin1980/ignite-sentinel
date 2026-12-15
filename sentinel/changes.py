"""IMP-382: a change on an existing system (CHG-nnn) matures apart from the project.

A change opens with its own scope round (a subset of the lens checks, scoped to the
change work kind) and keeps its gaps under its own change folder (`layout.rel("gaps", change=...)`). The project's
requirement, gaps and artifacts are never touched by it.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .core import layout
from .core.graph import add_node
from .core.io import write_text
from .core.time import utc_now
from .errors import GateRefusal, InputError
from .gaps import change_elicitation_path, count_gaps, parse_gap_rows, render_gaps
from .injection import shield_source
from .core.words import display_role, localize_words
from .lens_registry import SURFACE_TYPES, load_lens_checks
from .sources import declare_source_role, in_sources, mark_source_processed, open_source_row, open_staged_row, source_key, stage_source
from .workspace import ensure_workspace, load_config, read_state, update_state, workspace_path

SCOPE_ROUND_IDS: tuple[str, ...] = ("GAP-OBJECTIVE", "GAP-USERS", "GAP-SCOPE", "GAP-PRODUCT-ASIS-TOBE")


def change_gaps_path(base: Path, change_id: str | None) -> Path:
    """The gaps file of a change; with no change, the project's own (H27 inc 6b)."""
    if change_id is None:
        return layout.artifact_path(base, "gaps")
    return layout.artifact_path(base, "gaps", change=change_id)


def list_changes(project_id: str) -> dict[str, dict]:
    return read_state(project_id).get("changes", {})


CHANGE_DELIVERABLES: tuple[str, ...] = ("brief", "gaps", "borde", "decisiones", "diagrams", "prototype", "prototype-manual",
                                        "prototype-trace", "release-guide")  # IMP-386: what /view and /export take with --change
CHANGE_ONLY_REFUSED: tuple[str, ...] = ("brief", "gaps", "borde", "decisiones")  # the 0.34 set: a project /view of the rest is not refused
REVIEW_DELIVERABLES: tuple[str, ...] = ("borde", "decisiones")  # IMP-412: review views of a change (only md; only with --change)
CHANGE_FORMATS: dict[str, tuple[str, ...]] = {"gaps": ("md", "interview", "faq"), "brief": ("md", "interview"),
                                              "borde": ("md",), "decisiones": ("md",), "diagrams": ("md",), "prototype": ("md",),
                                              "prototype-manual": ("md",), "prototype-trace": ("md",), "release-guide": ("md",)}


def check_change_deliverable(project_id: str, command: str, artifact: str, change_id: str, fmt: str | None = None) -> None:
    """`/view` and `/export` with --change: the change's own artifacts, and only of an open change.

    IMP-412: `fmt` (an export) must be one the artifact takes: the review views are Markdown only."""
    from .commands import EXPORT_ARTIFACTS

    taken = tuple(name for name in CHANGE_DELIVERABLES if command != "export" or name in EXPORT_ARTIFACTS)
    if artifact.lower() not in taken:  # B-17: the refusal lists what the command takes, and its next step is a command
        es = refusal_language(project_id, change_id) == "es"
        raise InputError(
            f"/{command} --change sólo admite {' o '.join(taken)}, no {artifact}: el resto es del proyecto (sin --change)." if es
            else f"/{command} --change only takes {' or '.join(taken)}, not {artifact}: the rest belongs to the project (without --change).",
            next_step=f"/{command} {project_id} --artifact {artifact}",
        )
    get_change(project_id, change_id)
    allowed = CHANGE_FORMATS.get(artifact.lower(), ())
    if fmt is not None and artifact.lower() in REVIEW_DELIVERABLES and fmt not in allowed:
        es = refusal_language(project_id, change_id) == "es"
        raise InputError(
            f"/{command} --artifact {artifact} --change sólo admite el formato {' o '.join(allowed)}, no {fmt}." if es
            else f"/{command} --artifact {artifact} --change only takes the format {' or '.join(allowed)}, not {fmt}.",
            next_step=f"/{command} {project_id} --artifact {artifact} --change {change_id}",
        )


def is_change_only(project_id: str) -> bool:
    """IMP-406: the workspace holds at least one change and no project requirements."""
    if layout.artifact_path(workspace_path(project_id), "requirements").exists():
        return False
    return bool(list_changes(project_id))


def open_change_ids(project_id: str) -> list[str]:
    """C2: the changes still open (a closed change is read-only and never the target a refusal or `/next` names)."""
    from .change_close import is_closed

    state = read_state(project_id)
    return sorted(cid for cid in list_changes(project_id) if not is_closed(state, cid))


def refuse_all_changes_closed(project_id: str, command: str, artifact: str | None = None) -> None:
    """C2: a change-only workspace whose every change is closed: say so and point to opening a new one (`/ingest --change`)."""
    if not list_changes(project_id) or open_change_ids(project_id):
        return
    what = artifact or "requirements"
    target = f"{project_id} sólo tiene cambios y todos están cerrados" if refusal_language(project_id) == "es" else \
        f"{project_id} only has changes and every one is closed"
    es = refusal_language(project_id) == "es"
    raise GateRefusal(
        f"{target} (de solo lectura): no hay {what} del proyecto para /{command}; abrí un cambio nuevo" if es
        else f"{target} (read-only): there is no project {what} for /{command}; open a new change",
        next_step=f"/ingest {project_id} --source PATH --change",
    )


def refuse_change_only_deliverable(project_id: str, command: str, artifact: str) -> None:
    """IMP-386: a workspace that only holds changes has no project brief or gaps to view or export."""
    if artifact.lower() in REVIEW_DELIVERABLES:  # IMP-412: a review view is always of one change
        raise InputError(f"/{command} --artifact {artifact} goes with --change CHG-NNN",
                         next_step=f"/{command} {project_id} --artifact {artifact} --change CHG-NNN")
    if artifact.lower() not in CHANGE_ONLY_REFUSED:
        return
    if not is_change_only(project_id):
        return
    refuse_all_changes_closed(project_id, command, artifact)
    open_changes = open_change_ids(project_id)
    if open_changes:
        es = refusal_language(project_id, open_changes[0]) == "es"
        raise GateRefusal(
            f"{project_id} sólo tiene cambios: no hay {artifact} del proyecto para /{command}" if es
            else f"{project_id} only has changes: there is no project {artifact} for /{command}",
            next_step=f"/{command} {project_id} --artifact {artifact} --change {open_changes[0]}",
        )


def refuse_change_only_specs(project_id: str, command: str = "specs") -> None:
    """IMP-388/393: a workspace that only holds changes has no project requirements to derive specs or a backlog from."""
    if layout.artifact_path(workspace_path(project_id), "requirements").exists():
        return
    refuse_all_changes_closed(project_id, command, layout.rel("requirements"))
    open_changes = open_change_ids(project_id)
    if open_changes:
        es = refusal_language(project_id, open_changes[0]) == "es"
        raise GateRefusal(
            f"{project_id} sólo tiene cambios: no hay {layout.rel('requirements')} del proyecto para /{command}" if es
            else f"{project_id} only has changes: there is no project {layout.rel('requirements')} for /{command}",
            next_step=f"/{command} {project_id} --change {open_changes[0]}",
        )


def refusal_language(project_id: str, change_id: str | None = None) -> str:
    """The language of a refusal on a change path: the change in the command, else the first one, else the workspace's."""
    changes = list_changes(project_id)
    change = changes.get(change_id) if change_id else None
    if change is None and changes:
        change = changes[sorted(changes)[0]]
    if change:
        return change_language(project_id, change)
    from .core.text import project_language

    return project_language(project_id)  # IMP-439 (D-11): no change to read it from, the workspace speaks


def refuse_change_only_channel(project_id: str, command: str) -> None:
    """IMP-418: /annotate, /challenge and /scrutinize without --change in a workspace that only holds changes."""
    if not is_change_only(project_id):
        return
    first = sorted(list_changes(project_id))[0]
    es = refusal_language(project_id, first) == "es"
    file_word = "ARCHIVO" if es else "FILE"
    raise GateRefusal(
        f"{project_id} sólo tiene cambios: /{command} sin --change no tiene gaps del proyecto para revisar" if es
        else f"{project_id} only holds changes: /{command} without --change has no project gaps to review",
        next_step=f"/{command} {project_id} --source {file_word} --change {first}",
    )


def refuse_project_extraction(project_id: str, command: str, change_only: dict[str, object]) -> None:
    """IMP-420: `/extract` and `/cross` without `--change` work on the project's request, or refuse before writing.

    `change_only` maps each option that belongs to a change (flag -> value); a set one is refused. A workspace that only
    holds changes names its first change; a request that writes no element id (or a project past its brief) has nothing
    to extract element by element.
    """
    from .core.text import project_language

    given = [flag for flag, value in change_only.items() if value]
    if given:
        es = project_language(project_id) == "es"
        flag = given[0]
        raise InputError(
            f"{flag} es sólo del cambio: va con --change CHG-NNN" if es
            else f"{flag} belongs to a change: it goes with --change CHG-NNN",
            next_step=f"/{command} {project_id} {flag} ... --change CHG-NNN")
    if is_change_only(project_id):
        first = sorted(list_changes(project_id))[0]
        es = refusal_language(project_id, first) == "es"
        raise GateRefusal(
            f"{project_id} sólo tiene cambios: /{command} sin --change no tiene pedido del proyecto" if es
            else f"{project_id} only holds changes: /{command} without --change has no project request",
            next_step=f"/{command} {project_id} --change {first}")
    if not project_extraction_offered(project_id):
        es = project_language(project_id) == "es"
        raise GateRefusal(
            f"El pedido de {project_id} no tiene reglas, criterios, historias ni decisiones con id (RN-, CA-, HU-, PD-): "
            f"la extracción elemento por elemento no aplica; seguí con /next {project_id}" if es
            else f"The request of {project_id} has no rules, criteria, stories or decisions with an id (RN-, CA-, HU-, PD-): "
            f"element-by-element extraction does not apply; continue with /next {project_id}",
            next_step=f"/next {project_id}")


def get_change(project_id: str, change_id: str) -> dict:
    changes = list_changes(project_id)
    if change_id not in changes:
        known = ", ".join(sorted(changes))
        es = refusal_language(project_id, change_id) == "es"  # IMP-439 (D-11): the refusal speaks the workspace language
        if es:
            message = f"{change_id} no es un cambio abierto de {project_id}"
            step = f"Cambios conocidos: {known}." if known else f"Abrí uno con /ingest {project_id} --source NOTA --change."
        else:
            message = f"{change_id} is not an open change of {project_id}"
            step = f"Known changes: {known}." if known else f"Open one with /ingest {project_id} --source NOTE --change."
        raise GateRefusal(message, next_step=step)
    return changes[change_id]


@dataclass(frozen=True)
class Scope:
    """H27 inc 6b: what extraction and cross-reads read, a change or the project.

    `entry` has the shape of a change entry (sources, border, round, harvests, baseline_waived,
    new_surfaces, gap_counts); for the project it is built from the registry (see `resolve_scope`).
    """

    project_id: str
    change_id: str | None
    entry: dict
    language: str

    @property
    def is_project(self) -> bool:
        return self.change_id is None


def _project_rows(project_id: str) -> list[dict]:
    """Current rows of the registry that belong to no change (harvested rows apart)."""
    from .source_registry import is_harvested
    from .sources import load_source_manifest

    held = {str(i) for entry in list_changes(project_id).values() for i in entry.get("sources") or []}
    return [row for row in load_source_manifest(project_id).get("registry", [])
            if str(row.get("id")) not in held and row.get("validity", "current") == "current" and not is_harvested(row)]


def project_request_rows(project_id: str) -> list[dict]:
    """The current `pedido` rows outside every change."""
    from .source_registry import row_role

    return [row for row in _project_rows(project_id) if row_role(row) == "pedido"]


def _project_entry(project_id: str) -> dict:
    from .core.text import project_language
    from .harvest import load_harvest
    from .source_registry import row_role

    rows = _project_rows(project_id)
    sources = [str(r["id"]) for r in rows if row_role(r) in ("pedido", "diseno_nuevo", "linea_de_base")]
    in_changes = {str(i) for entry in list_changes(project_id).values() for i in entry.get("harvests") or []}
    harvest = load_harvest(workspace_path(project_id))
    ids = [str(i) for i in harvest.get("source_ids") or ([harvest["source_id"]] if harvest.get("source_id") else [])]
    harvests = [i for i in ids if i not in in_changes]
    has_baseline = any(row_role(r) == "linea_de_base" for r in rows)
    language = project_language(project_id)
    waived = None
    if not harvests and not has_baseline:
        waived = {"reason": "proyecto sin línea de base cargada" if language == "es" else "project without a loaded baseline"}
    return {"sources": sources, "border": [], "round": "project", "language": language, "harvests": harvests,
            "baseline_waived": waived, "new_surfaces": {},
            "gap_counts": read_state(project_id).get("gap_counts", {})}


_WRITTEN_ID = re.compile(r"^[A-Z]{1,3}-\d")  # RN-01, BR-1, R-1, CA-2, AC-2, HU-3, PD-4; never "Regla 3" or CRITERIA-1


def project_extraction_offered(project_id: str) -> bool:
    """Element-by-element extraction on the project is opt-in by evidence (IMP-420).

    Offered when the project already has an inventory or a cross-read; otherwise only for a brief v2 project that has
    no specs yet and whose request writes element ids (RN-, CA-, HU-, PD- style). Synthetic section elements
    (CRITERIA-1, DECISIONS-1) and loose mentions ("Regla 3") do not count; a project at specs or later keeps its step.
    """
    from .brief_schema import brief_settings
    from .crosses import CROSS_KINDS, cross_path
    from .extraction.inventory import inventory_path, parse_request_elements, row_text

    base = workspace_path(project_id)
    if inventory_path(base, None).exists() or any(cross_path(base, None, kind).exists() for kind in CROSS_KINDS):
        return True
    if int(brief_settings(project_id).get("brief_version", 1) or 1) != 2 or layout.artifact_path(base, "specs").exists():
        return False
    for row in project_request_rows(project_id):
        text = row_text(base, row)
        if text is not None and any(e["kind"] != "section" and _WRITTEN_ID.match(str(e["id"]))
                                    for e in parse_request_elements(text, str(row["id"]), "")):
            return True
    return False


def resolve_scope(project_id: str, change_id: str | None) -> Scope:
    """The entry of a change (an unknown id refuses like `get_change`), or the project's with `None`."""
    if change_id is not None:
        entry = get_change(project_id, change_id)
        return Scope(project_id, change_id, entry, change_language(project_id, entry))
    entry = _project_entry(project_id)
    return Scope(project_id, None, entry, str(entry["language"]))


def merge_change_gaps(project_id: str, change_id: str, gaps: list[dict], evidence_ids: list[str]) -> dict:
    """The change's gap sink (IMP-418): fold by topic, settle against earlier decisions, render, count.

    Shared by /harvest and the change's adversarial channels. Writes the change's `gaps.md` and its
    `gap_counts`; never the project's gaps, readiness stage or health.
    """
    from .gaps import merge_gaps_by_topic
    from .prior_decisions import apply_prior_decisions, candidate_from_gap

    change = get_change(project_id, change_id)
    language = change_language(project_id, change)
    path = change_gaps_path(workspace_path(project_id), change_id)
    existing = [g for g in parse_gap_rows(path.read_text(encoding="utf-8")) if g.get("id") != "NONE"] if path.exists() else []
    merged = merge_gaps_by_topic(existing, gaps)
    apply_prior_decisions(project_id, change_id, merged["added"],  # IMP-410
                          {g["id"]: candidate_from_gap(g, [str(i) for i in evidence_ids]) for g in merged["added"]})
    from .knowledge.candidates import candidate_map, record_lookups

    kb_found = candidate_map(record_lookups(project_id, merged["added"], change_id))  # H29b R4: ask the KB; the gaps stay open
    write_text(path, render_gaps(project_id, merged["gaps"], change_id, language, change_elicitation_path(path, change_id)))
    counts = count_gaps(merged["gaps"])
    changes = {key: dict(value) for key, value in list_changes(project_id).items()}
    changes[change_id]["gap_counts"] = counts
    update_state(project_id, changes=changes)
    result = {"opened": [g["id"] for g in merged["added"]], "skipped": list(merged["skipped"]),
              "gaps": merged["gaps"], "counts": counts}
    if kb_found:
        result["kb_candidates"] = kb_found
    return result


def reopen_change_gap(project_id: str, change_id: str, gap_id: str) -> bool:
    """Reopen a CLOSED gap of the change (status OPEN, empty resolution note) through the change's own sink.

    True when it was closed and is open now; a missing or already open gap is left alone."""
    change = get_change(project_id, change_id)
    path = change_gaps_path(workspace_path(project_id), change_id)
    if not path.exists():
        return False
    rows = [g for g in parse_gap_rows(path.read_text(encoding="utf-8")) if g.get("id") != "NONE"]
    current = next((r for r in rows if str(r.get("id", "")).strip("`") == gap_id), None)
    if current is None or str(current.get("status", "")).upper() != "CLOSED":
        return False
    current.update(status="OPEN", resolution_note="")
    write_text(path, render_gaps(project_id, rows, change_id, change_language(project_id, change),
                                 change_elicitation_path(path, change_id)))
    changes = {key: dict(value) for key, value in list_changes(project_id).items()}
    changes[change_id]["gap_counts"] = count_gaps(rows)
    update_state(project_id, changes=changes)
    return True


def _scope_gap() -> dict[str, str]:
    check = next(c for c in load_lens_checks() if c["id"] == "GAP-SCOPE")
    return {"id": check["id"], "lens": check["lens"], "severity": check["severity"], "description": check["description"]}


def change_language(project_id: str, change: dict, fallback_text: str = "") -> str:
    """The language the change's gaps are rendered in: fixed at ingest, never the project's."""
    from .discovery.intake import resolve_project_language

    stored = change.get("language")
    if stored:
        return str(stored)
    return resolve_project_language(load_config(project_id).get("project_language", "auto"), fallback_text)


def ingest_change(project_id: str, source: Path) -> dict:
    # Imported here: the discovery package imports this module's caller chain.
    from .discovery.detection import detect_gaps
    from .discovery.intake import load_domain_context, resolve_project_language

    ensure_workspace(project_id)
    base = workspace_path(project_id)
    # H29a (spec §5): the change's request lives in its own folder, `4_changes/CHG-NNN/1_sources/request/`. The id the
    # graph gives the change node next is the folder it is copied into (a request dropped in `1_sources/` stays put).
    from .core.graph import load_graph
    from .ids import CHANGE_PREFIX, next_id

    planned = next_id(CHANGE_PREFIX, [str(node.get("id", "")) for node in load_graph(project_id).get("nodes", [])])
    # A second --change with the same file would overwrite the open change's answers, border and gaps. Refuse before writing.
    in_place_key = source_key(source) if in_sources(project_id, source) else None
    for open_id, entry in list_changes(project_id).items():
        if (entry.get("origin") == source.name
                or (in_place_key and entry.get("source") == source.resolve().relative_to(base.resolve()).as_posix())):
            from .core.text import project_language

            es = project_language(project_id) == "es"  # H29a-A9: the refusal speaks the workspace language
            raise GateRefusal(
                f"{source.name} ya está abierto como {open_id} en {project_id}" if es
                else f"{source.name} is already open as {open_id} in {project_id}",
                next_step=(f"Seguí ese cambio con /gaps {project_id} --change {open_id}; para un cambio nuevo usá otro archivo." if es
                           else f"Follow that change with /gaps {project_id} --change {open_id}; for a new change use another file."),
            )
    if in_place_key is not None:
        # review 10a (minor 7): a request dropped in a change's folder belongs to that change (spec §5); a folder that is
        # not the id this change takes would leave the change's request in another change's folder: refused, nothing written
        from .core.text import project_language

        folder_change = layout.change_for_path(source.resolve().relative_to(base.resolve()).as_posix())
        es = project_language(project_id) == "es"
        if folder_change is not None and folder_change != planned:
            raise GateRefusal(
                f"{source.name} está en la carpeta de {folder_change}, pero este cambio será {planned}" if es
                else f"{source.name} sits in the folder of {folder_change}, but this change will be {planned}",
                next_step=(f"Mové el archivo a {layout.rel('raw_change_request', change=planned, name=source.name)} "
                           f"(o pasalo desde afuera) y corré /ingest {project_id} --source PATH --change de nuevo."
                           if es else
                           f"Move it to {layout.rel('raw_change_request', change=planned, name=source.name)} (or pass it "
                           f"from outside) and run /ingest {project_id} --source PATH --change again."),
            )
    staged = stage_source(project_id, source, "request", planned)
    raw_target = Path(staged["target"])
    own_source = raw_target.resolve().relative_to(base.resolve()).as_posix()
    source_id = open_staged_row(project_id, staged, source, "change_ingested")
    declare_source_role(project_id, source_id, "pedido")  # IMP-400: the note is the request
    config = load_config(project_id)
    text, _injection_ids = shield_source(base, source.name, staged["text"])
    language = resolve_project_language(config.get("project_language", "auto"), text)
    context = load_domain_context(base)
    mark_source_processed(project_id, raw_target, "change_ingested", source_id=source_id)
    change_id = add_node(project_id, "CHG", "change", raw_target, source.stem, status="open", domain="product")  # = planned
    # IMP-406: the request is indexed now, so /health does not flag the change as missing from memory.
    from .memory import ContextBroker

    ContextBroker(project_id).index_artifact(change_id, "change", raw_target, text, domain="product",
                                             trace_ids=[change_id], client_source=True)

    found = {g["id"]: g for g in detect_gaps(text, context, work="change")}
    # GAP-SCOPE carries the border: it is always asked, whether or not its token check fires.
    found.setdefault("GAP-SCOPE", _scope_gap())
    gaps = [found[gap_id] for gap_id in SCOPE_ROUND_IDS if gap_id in found]
    # 0.52.0 release review I-3: a figure with no source in the request is asked in the change's own gaps.md (the project
    # check of the lens checklist); once it is closed, /health no longer scans the request (`change_metric_governed_files`)
    gaps += [gap for gap in detect_gaps(text, context) if gap["id"] == "GAP-METRIC-SOURCE"]
    gaps_path = change_gaps_path(base, change_id)
    write_text(gaps_path, render_gaps(project_id, gaps, change_id, language, change_elicitation_path(gaps_path, change_id)))

    changes = dict(list_changes(project_id))
    changes[change_id] = {
        "source": own_source,
        "origin": source.name,
        "language": language,
        "opened_at": utc_now(),
        "round": "scope",
        "border": [],
        "border_confirmed_at": None,
        "responses": [],
        "gap_counts": count_gaps(gaps),
        "sources": [source_id],
    }
    update_state(project_id, changes=changes)
    from .source_versions import check_change_versions

    from .readiness_verdict import change_next_step  # IMP-408

    check_change_versions(project_id, change_id)  # IMP-400: a request that cites another version of a loaded source
    return {
        "project_id": project_id,
        "change_id": change_id,
        "gaps_path": str(gaps_path.as_posix()),
        "gap_counts": list_changes(project_id)[change_id]["gap_counts"],
        "round": "scope",
        "next_step": change_next_step(project_id, change_id),
    }


BORDER_ZONES: tuple[str, ...] = ("nuevo", "adyacente", "preservado")
_BORDER_TYPE_ALIASES = {
    "integración": "integracion",
    # IMP-439 (owner decision 2): an English workspace writes the border in English; `Borde:` and Spanish keep working
    "screen": "pantalla", "process": "proceso", "data": "dato", "role": "rol", "integration": "integracion", "rule": "regla",
}
_BORDER_ZONE_ALIASES = {"new": "nuevo", "adjacent": "adyacente", "preserved": "preservado"}
_BORDER_FIELD = re.compile(r"^([ 	]*)-[ 	]*(?:Borde|Border)[ 	]*:[ 	]*(.*)$", re.I | re.M)


BORDER_ZONES_EN = tuple(en for en in _BORDER_ZONE_ALIASES)
SURFACE_TYPES_EN = ("screen", "process", "endpoint", "data", "role", "integration", "rule")

ALIAS_MAX = 40


def _alias_error(alias: str, name: str, problem: str, language: str) -> InputError:
    es = language == "es"
    return InputError(
        (f"El alias «{alias}» de la superficie «{name}» {problem}." if es
         else f"The alias «{alias}» of the surface «{name}» {problem}."),
        next_step=("Corregí el alias (corto, sin `;` ni `|`, sin tildes, único) y volvé a correr /resolve-gaps con el mismo archivo." if es
                   else "Fix the alias (short, no `;` or `|`, no accents, unique) and run /resolve-gaps again with the same file."),
    )


def _check_alias(alias: str, name: str, language: str) -> str:
    """IMP-398: a short alias: no `;` or `|`, at most 40 characters, no accents (uniqueness is checked over the whole border)."""
    es = language == "es"
    problem = None
    if not alias:
        problem = "está vacío" if es else "is empty"
    elif ";" in alias or "|" in alias:
        problem = "no puede llevar `;` ni `|`" if es else "cannot contain `;` or `|`"
    elif len(alias) > ALIAS_MAX:
        problem = f"tiene más de {ALIAS_MAX} caracteres" if es else f"is longer than {ALIAS_MAX} characters"
    elif unicodedata.normalize("NFD", alias) != alias:
        problem = "no puede llevar tildes" if es else "cannot contain accents"
    if problem:
        raise _alias_error(alias, name, problem, language)
    return alias


def _check_alias_collisions(border: list[dict[str, str]], language: str) -> None:
    """IMP-398: with the same fold `Superficie` uses, no alias may equal another surface's alias or name (its own name is fine)."""
    from .change_requirements import _fold_name

    for i, item in enumerate(border):
        alias = item.get("alias")
        if not alias:
            continue
        key = _fold_name(alias)
        for j, other in enumerate(border):
            if i == j:
                continue
            if key in (_fold_name(other["name"]), _fold_name(other.get("alias", "")) if other.get("alias") else None):
                raise _alias_error(alias, item["name"], (
                    "ya lo usa otra superficie del borde" if language == "es" else "is already used by another border surface"), language)


def parse_border(response_block: str, cite: str, language: str = "es") -> list[dict[str, str]]:
    """The structured border in a confirmed answer to GAP-SCOPE: one `zona | tipo | nombre` line per surface.

    The border comes only from what the BA wrote; an invalid line rejects the whole block.
    """
    es = language == "es"
    match = _BORDER_FIELD.search(response_block)
    if not match:
        raise InputError(
            ("La respuesta a GAP-SCOPE no trae el bloque `Borde:` "
             f"(una línea `zona | tipo | nombre` por superficie; zonas: {', '.join(BORDER_ZONES)}; tipos: {', '.join(SURFACE_TYPES)})." if es
             else "The answer to GAP-SCOPE has no `Border:` block "
             f"(one `zone | type | name` line per surface; zones: {', '.join(BORDER_ZONES_EN)}; types: {', '.join(SURFACE_TYPES_EN)})."),
            next_step=("Agregá `- Borde:` debajo de la respuesta de GAP-SCOPE y volvé a correr /resolve-gaps." if es
                       else "Add `- Border:` under the GAP-SCOPE answer and run /resolve-gaps again."),
        )
    indent = len(match.group(1).expandtabs(4))
    lines = [match.group(2).strip()] if match.group(2).strip() else []
    for line in response_block[match.end():].splitlines()[1:]:
        if not line.strip() or len(line) - len(line.lstrip(" 	")) <= indent:
            break
        lines.append(line.strip())
    border: list[dict[str, str]] = []
    fix_line = ("Corregí la línea y volvé a correr /resolve-gaps con el mismo archivo." if es
                else "Fix the line and run /resolve-gaps again with the same file.")
    for raw in lines:
        text = raw.lstrip("-*").strip()
        parts = [part.strip() for part in text.split("|", 3)]
        if len(parts) not in (3, 4) or not all(parts[:3]):
            raise InputError(
                (f"Línea de borde inválida: «{text}». El formato es `zona | tipo | nombre [| alias]` (alias opcional) "
                 f"(zonas válidas: {', '.join(BORDER_ZONES)}; tipos válidos: {', '.join(SURFACE_TYPES)})." if es
                 else f"Invalid border line: «{text}». The format is `zone | type | name [| alias]` (alias optional) "
                 f"(valid zones: {', '.join(BORDER_ZONES_EN)}; valid types: {', '.join(SURFACE_TYPES_EN)})."),
                next_step=fix_line,
            )
        zone, kind, name = parts[0].lower(), parts[1].lower(), parts[2]
        zone = _BORDER_ZONE_ALIASES.get(zone, zone)
        kind = _BORDER_TYPE_ALIASES.get(kind, kind)
        if zone not in BORDER_ZONES:
            raise InputError(
                (f"Zona de borde inválida «{parts[0]}» en la línea «{text}». Zonas válidas: {', '.join(BORDER_ZONES)}." if es
                 else f"Invalid border zone «{parts[0]}» in the line «{text}». Valid zones: {', '.join(BORDER_ZONES_EN)}."),
                next_step=fix_line,
            )
        if kind not in SURFACE_TYPES:
            raise InputError(
                (f"Tipo de borde inválido «{parts[1]}» en la línea «{text}». "
                 f"Tipos válidos: {', '.join(SURFACE_TYPES)} (integración se acepta con tilde)." if es
                 else f"Invalid border type «{parts[1]}» in the line «{text}». Valid types: {', '.join(SURFACE_TYPES_EN)}."),
                next_step=fix_line,
            )
        if ";" in name:
            raise InputError(
                (f"El nombre de superficie «{name}» no puede llevar `;` (separa las superficies en Superficie)." if language == "es"
                 else f"The surface name «{name}» cannot contain `;` (it separates surfaces in Surface)."),
                next_step=("Sacá el `;` del nombre y volvé a correr /resolve-gaps con el mismo archivo." if language == "es"
                           else "Remove the `;` from the name and run /resolve-gaps again with the same file."),
            )
        item = {"zone": zone, "type": kind, "name": name, "cite": cite}
        if len(parts) == 4:
            item["alias"] = _check_alias(parts[3], name, language)
        border.append(item)
    _check_alias_collisions(border, language)
    if not border:
        raise InputError(
            ("El bloque `Borde:` de GAP-SCOPE no tiene ninguna línea "
             f"(`zona | tipo | nombre`; zonas: {', '.join(BORDER_ZONES)}; tipos: {', '.join(SURFACE_TYPES)})." if es
             else "The `Border:` block of GAP-SCOPE has no line "
             f"(`zone | type | name`; zones: {', '.join(BORDER_ZONES_EN)}; types: {', '.join(SURFACE_TYPES_EN)})."),
            next_step=("Agregá al menos una superficie y volvé a correr /resolve-gaps." if es
                       else "Add at least one surface and run /resolve-gaps again."),
        )
    return border


def without_border_block(text: str) -> str:
    """The answer text minus its `Borde:` blocks: surface names are not claims about the source's validity."""
    kept: list[str] = []
    indent: int | None = None
    for line in text.splitlines():
        field = _BORDER_FIELD.match(line)
        if field:
            indent = len(field.group(1).expandtabs(4))
            continue
        if indent is not None:
            if line.strip() and len(line) - len(line.lstrip(" 	")) > indent:
                continue
            indent = None
        kept.append(line)
    return "\n".join(kept)


def confirm_border(project_id: str, change_id: str, border: list[dict[str, str]]) -> None:
    """Fix the confirmed border on the change and open its lens round."""
    get_change(project_id, change_id)
    changes = {key: dict(value) for key, value in list_changes(project_id).items()}
    # IMP-404: a surface the BA accepted from a cross-read survives a re-confirmed border.
    from .change_requirements import _fold_name

    taken = {_fold_name(n) for item in border for n in (item.get("name"), item.get("alias")) if n}
    kept = [dict(item) for item in changes[change_id].get("border") or []
            if item.get("origin") == "cross" and _fold_name(item.get("name", "")) not in taken]
    changes[change_id].update({"border": [*border, *kept], "border_confirmed_at": utc_now(), "round": "lenses"})
    update_state(project_id, changes=changes)


def border_types(change: dict) -> frozenset[str]:
    """The surface types the BA confirmed (or proposed) in the change's border."""
    return frozenset(str(item.get("type")) for item in change.get("border", []) if item.get("type"))


def _read_evidence(base: Path, change: dict) -> str:
    parts = []
    for rel in [change["source"], *change.get("responses", [])]:
        path = Path(rel)
        path = path if path.is_absolute() else base / path
        parts.append(path.read_text(encoding="utf-8"))
    return "\n\n".join(parts)


def _lens_evidence(base: Path, change: dict) -> str:
    """The change note plus only the answer text of each response file.

    The form labels ("Owner / fuente", "Evidencia o referencia", ...) are not content: read as
    evidence they would suppress checks that look for an owner, a source or a decision.
    """
    from .gaps import parse_gap_responses

    parts = []
    for i, rel in enumerate([change["source"], *change.get("responses", [])]):
        path = Path(rel)
        path = path if path.is_absolute() else base / path
        text = path.read_text(encoding="utf-8")
        if i:
            text = "\n".join(r.get("answer", "") for r in parse_gap_responses(text).values())
        parts.append(text)
    return "\n\n".join(parts)


_ACCEPTANCE_HEADINGS = ("criterios de aceptacion", "acceptance criteria")


def _request_states_acceptance(base: Path, change: dict) -> bool:
    """IMP-402 (change path only): the request itemizes its acceptance criteria.

    The lens checks read sentences and skip headings, so a request whose criteria sit under a
    "Criterios de aceptación" heading, or carry CA-/AC- ids, would still be asked for them."""
    from .extraction.inventory import _heading_keyword, parse_request_elements

    path = Path(change["source"])
    path = path if path.is_absolute() else base / path
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    for element in parse_request_elements(text, "", ""):
        if element["kind"] != "criterion":
            continue
        if element["id"].startswith(("CA-", "AC-")) or _heading_keyword(element["section"]).startswith(_ACCEPTANCE_HEADINGS):
            return True
    return False


GAP_IMPACTS = ("construccion", "operativo")


def deferred_gaps(project_id: str, change_id: str) -> list[dict]:
    """IMP-406: the change's open questions that do not block, each with the class the BA gave it (build by default; a coverage question operational)."""
    from .coverage_question import PREFIX  # IMP-441 (D-47): an open coverage question is named, never blocking (operational unless classed)
    from .gaps import BLOCKING_GAP_STATUSES, blocking_severities

    change = get_change(project_id, change_id)
    path = change_gaps_path(workspace_path(project_id), change_id)
    rows = parse_gap_rows(path.read_text(encoding="utf-8-sig")) if path.exists() else []
    severities = blocking_severities(load_config(project_id))
    classed = change.get("gap_impact") or {}
    found = []
    for row in rows:
        if row.get("id") == "NONE":
            continue
        status = str(row.get("status", "OPEN")).strip("`").upper()
        severity = str(row.get("severity", "")).strip("`").lower()
        if status not in BLOCKING_GAP_STATUSES or severity in severities:
            continue
        mark = classed.get(row["id"]) or {}
        found.append({"id": row["id"], "lens": row.get("lens", ""), "severity": severity,
                      "impact": mark.get("impact", "operativo" if str(row["id"]).strip("`").startswith(PREFIX) else "construccion"),
                      "reason": mark.get("reason", ""),
                      "classed": bool(mark)})
    return found


def set_gap_impact(project_id: str, change_id: str, gap_id: str, impact: str, reason: str) -> dict:
    """IMP-406: class an open, non-blocking question of the change as a build or an operational deferred item."""
    from .gaps import BLOCKING_GAP_STATUSES, blocking_severities
    from .readiness_verdict import build_change_verdict

    change = get_change(project_id, change_id)
    es = change_language(project_id, change) == "es"
    if impact not in GAP_IMPACTS:
        raise InputError(f"--impact es {' o '.join(GAP_IMPACTS)}" if es else f"--impact is {' or '.join(GAP_IMPACTS)}")
    if not reason.strip():
        raise InputError("--impact necesita --reason con el porqué" if es else "--impact needs --reason with the why")
    path = change_gaps_path(workspace_path(project_id), change_id)
    rows = parse_gap_rows(path.read_text(encoding="utf-8-sig")) if path.exists() else []
    row = next((r for r in rows if r.get("id") == gap_id), None)
    if row is None:
        raise InputError(f"{gap_id} no es una pregunta de {change_id}" if es else f"{gap_id} is not a question of {change_id}")
    status = str(row.get("status", "OPEN")).strip("`").upper()
    if status not in BLOCKING_GAP_STATUSES:
        raise InputError(
            f"{gap_id} ya está cerrada: la clase sólo aplica a pendientes abiertos" if es
            else f"{gap_id} is already closed: the class only applies to open deferred items")
    if str(row.get("severity", "")).strip("`").lower() in blocking_severities(load_config(project_id)):
        raise InputError(
            f"{gap_id} es bloqueante: se responde, no se difiere" if es
            else f"{gap_id} is blocking: it is answered, not deferred")
    changes = {key: dict(value) for key, value in list_changes(project_id).items()}
    marks = dict(changes[change_id].get("gap_impact") or {})
    marks[gap_id] = {"impact": impact, "reason": reason.strip(), "at": utc_now()}
    changes[change_id]["gap_impact"] = marks
    update_state(project_id, changes=changes)
    return {
        "project_id": project_id, "change_id": change_id, "action": "impact", "gap_id": gap_id,
        "impact": impact, "reason": reason.strip(), "verdict": build_change_verdict(project_id, change_id),
        "message": (f"{change_id}: {gap_id} queda como pendiente {impact}: {reason.strip()}" if es
                    else f"{change_id}: {gap_id} is now a {impact} deferred item: {reason.strip()}"),
    }


def regenerate_change_gaps(project_id: str, change_id: str, prune: bool = False) -> dict:
    """Re-render the change's gaps.md; in the lens round add the checks not yet there, once.

    `prune` also drops the unanswered lens checks of a surface type the border no longer has."""
    from .discovery.detection import detect_gaps
    from .discovery.intake import load_domain_context

    change = get_change(project_id, change_id)
    base = workspace_path(project_id)
    gaps_path = change_gaps_path(base, change_id)
    existing = parse_gap_rows(gaps_path.read_text(encoding="utf-8")) if gaps_path.exists() else []
    evidence = _read_evidence(base, change)
    language = change_language(project_id, change, evidence)
    rows = list(existing)
    if change.get("round") == "lenses":
        have = {row["id"] for row in existing}
        found = detect_gaps(_lens_evidence(base, change), load_domain_context(base), work="change", border_types=border_types(change))
        if _request_states_acceptance(base, change):
            found = [g for g in found if g["id"] != "GAP-ACCEPTANCE"]
        fresh = [g for g in found if g["id"] not in SCOPE_ROUND_IDS and g["id"] not in have]
        if fresh:  # IMP-410: a check the change already decided is not asked again
            from .extraction.inventory import pedido_rows
            from .prior_decisions import apply_prior_decisions, candidate_from_gap

            sources = [str(r["id"]) for r in pedido_rows(project_id, change_id)]
            apply_prior_decisions(project_id, change_id, fresh, {g["id"]: candidate_from_gap(g, sources) for g in fresh})
        rows += fresh
        if prune:
            context = load_domain_context(base)
            every = {g["id"] for g in detect_gaps(_lens_evidence(base, change), context, work="change", border_types=None)}
            moot = every - {g["id"] for g in found}
            rows = [r for r in rows if not (
                r["id"] in moot and str(r.get("origin", "")).strip("`") != "cross"
                and str(r.get("status", "OPEN")).strip("`").upper() == "OPEN")]
    write_text(gaps_path, render_gaps(project_id, rows, change_id, language, change_elicitation_path(gaps_path, change_id)))
    counts = count_gaps(rows)
    changes = {key: dict(value) for key, value in list_changes(project_id).items()}
    changes[change_id]["gap_counts"] = counts
    update_state(project_id, changes=changes)
    return {
        "project_id": project_id,
        "change_id": change_id,
        "path": str(gaps_path.as_posix()),
        "gap_counts": counts,
        "round": change.get("round"),
    }


# --- IMP-384: closing a change gap by citing the baseline --------------------------------------

_CITE_PATH = re.compile(r"`([^`]+)`")
_CITE_QUOTE = re.compile(r'"([^"]*)"|\u201c([^\u201d]*)\u201d')
MIN_BASELINE_QUOTE = 20


def _squash(text: str) -> str:
    return " ".join(text.split())


def _resolved_keys(row: dict) -> set[Path]:
    found: set[Path] = set()
    for key in list(row.get("paths") or []) + list(row.get("copies") or []):
        try:
            found.add(Path(str(key)).resolve())
        except (OSError, ValueError):
            continue
    return found


def _baseline_row_finding(project_id: str, change_id: str, rel: str, target: Path, es: bool) -> str | None:
    """IMP-400: only a registered source with the baseline role proves that something already exists."""
    from .source_registry import is_harvested, row_role
    from .sources import load_source_manifest

    def msg(spanish: str, english: str) -> str:
        return spanish if es else localize_words(english, "en")  # H29-10

    manifest = load_source_manifest(project_id)
    rows = [row for row in manifest.get("registry", []) if target in _resolved_keys(row)]
    if not rows:
        return msg(
            f"by_baseline: `{rel}` no está registrada como fuente. Registrala con /sources {project_id} --load {rel} --role linea_de_base --change {change_id}",
            f"by_baseline: `{rel}` is not registered as a source. Register it with /sources {project_id} --load {rel} --role linea_de_base --change {change_id}",
        )
    current = [row for row in rows if row.get("validity", "current") == "current"]
    usable = current or rows
    # Prefer a row that is a baseline; otherwise report the first row's problem.
    row = next((r for r in usable if row_role(r) == "linea_de_base"), usable[0])
    role = row_role(row)
    sid = row.get("id", "")
    if role is None:
        harvested = is_harvested(row)
        if harvested:
            return msg(
                f"by_baseline: `{rel}` es la lectura de Sentinel (harvest), no la línea de base: citá el documento que la respalda.",
                f"by_baseline: `{rel}` is Sentinel's reading (harvest), not the baseline: cite the document that backs it.",
            )
    if role is None:
        return msg(
            f"by_baseline: `{rel}` ({sid}) no está registrada como línea de base (tipo {row.get('kind')}). Registrala con /sources {project_id} --load {rel} --role linea_de_base --change {change_id}",
            f"by_baseline: `{rel}` ({sid}) is not registered as the baseline (kind {row.get('kind')}). Register it with /sources {project_id} --load {rel} --role linea_de_base --change {change_id}",
        )
    if role != "linea_de_base":
        return msg(
            f"by_baseline: `{rel}` ({sid}) está registrada como {role}: sólo la línea de base prueba que algo ya existe.",
            f"by_baseline: `{rel}` ({sid}) is registered as {display_role(role, 'en')}: only the baseline proves that something already exists.",
        )
    validity = row.get("validity", "current")
    if validity != "current":
        newer = row.get("superseded_by") or row.get("replacement")
        if newer:
            return msg(
                f"by_baseline: `{rel}` ({sid}) fue reemplazada por {newer}: citá la vigente.",
                f"by_baseline: `{rel}` ({sid}) was replaced by {newer}: cite the current one.",
            )
        if validity == "retired":
            return msg(
                f"by_baseline: `{rel}` ({sid}) fue retirada: citá la vigente.",
                f"by_baseline: `{rel}` ({sid}) was retired: cite the current one.",
            )
        return msg(
            f"by_baseline: `{rel}` ({sid}) no está vigente ({validity}): citá la vigente.",
            f"by_baseline: `{rel}` ({sid}) is not current ({validity}): cite the current one.",
        )
    return None


def _baseline_target(project_id: str, base: Path, rel: str) -> Path | None:
    """The file a by_baseline citation names (ruling R1): a path under `1_sources/` of the project or of a change, or a
    0.5x raw-sources path written before `/migrate` that is the alias of a registered row (its current file)."""
    from .source_registry import row_for_path
    from .sources import load_source_manifest

    try:
        target = (base / rel).resolve()
        relative = target.relative_to(base.resolve()).as_posix()
    except (OSError, ValueError):
        return None
    if (not layout.is_library_key(rel) and layout.is_under_sources(relative)
            and relative.rstrip("/") not in ("", layout.rel("sources_root"))):
        return target
    row = row_for_path(load_source_manifest(project_id), rel, records=False)  # R1: never an outside original
    if row is not None and row.get("link"):
        # R-b (spec §6): a citation of the library key names the project's linked row; its file is read only while
        # it is the pinned one (a hand-edited library file is a candidate version: the citation finds no target)
        from .evidence_scope import LINK_PINNED, link_state, linked_file

        found = linked_file(base, row) if link_state(base, row) == LINK_PINNED else None
        return found.resolve() if found is not None else None
    for key in (row or {}).get("paths") or []:
        found = (Path(key) if Path(key).is_absolute() else Path.cwd() / key).resolve()
        try:
            inside = layout.is_under_sources(found.relative_to(base.resolve()).as_posix())
        except ValueError:
            inside = False
        if inside and found.is_file():
            return found
    return None


def _baseline_text(project_id: str, base: Path, rel: str, target: Path) -> str | None:
    """The text a by_baseline quote is checked against: the file's UTF-8 text; a linked library `.docx` its library
    extraction (`library.linked_text`, 0.58.0 A2: only while it matches the binary). None when it cannot be read."""
    from .secrets_scan import extraction_backed

    if extraction_backed(target):
        from .library import linked_text
        from .source_registry import row_for_path
        from .sources import load_source_manifest

        row = row_for_path(load_source_manifest(project_id), rel, records=False)
        return linked_text(base, row) if row is not None and row.get("link") else None
    try:
        return target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def validate_baseline_citation(base: Path, project_id: str, change_id: str, evidence: str) -> str | None:
    """None when the evidence cites a baseline file and quotes it literally; else the finding, in the change's language.

    The baseline is what sits under the raw-sources folder; the notes of any change are not baseline. Nothing outside
    the workspace is read, and an unreadable file is a finding, never an exception.
    """
    changes = list_changes(project_id)
    change = changes.get(change_id)
    es = change_language(project_id, change) == "es" if change else True
    raw_folder = layout.rel("sources_root")

    def msg(spanish: str, english: str) -> str:
        return spanish if es else english

    path_match = _CITE_PATH.search(evidence or "")
    quote_match = _CITE_QUOTE.search(evidence or "")
    if not path_match or not quote_match:
        return msg(
            f"by_baseline pide en la evidencia una ruta bajo {raw_folder}/ entre acentos graves y una frase literal entre comillas.",
            f"by_baseline needs, in the evidence, a path under {raw_folder}/ in backticks and a literal quote in quotation marks.",
        )
    rel = path_match.group(1).strip()
    quote = _squash(quote_match.group(1) if quote_match.group(1) is not None else quote_match.group(2))
    target = _baseline_target(project_id, base, rel)
    if target is None:
        from .source_registry import ambiguity_message, rows_for_path
        from .sources import load_source_manifest

        candidates = rows_for_path(load_source_manifest(project_id), rel, records=False)
        if len(candidates) > 1:  # R47: a bare name several registered files end with names none of them
            return "by_baseline: " + ambiguity_message(rel, candidates, "es" if es else "en")
        return msg(
            f"by_baseline: la ruta {rel!r} no está bajo {raw_folder}/ del workspace (del proyecto o de un cambio).",
            f"by_baseline: the path {rel!r} is not under the workspace {raw_folder}/ (of the project or of a change).",
        )
    notes = set()
    for entry in changes.values():
        try:
            notes.add((base / str(entry.get("source", ""))).resolve())
        except (OSError, ValueError):
            continue
    if target in notes:
        return msg(
            f"by_baseline: {rel!r} es la nota de un cambio, no la línea de base.",
            f"by_baseline: {rel!r} is the note of a change, not the baseline.",
        )
    row_finding = _baseline_row_finding(project_id, change_id, rel, target, es)
    if row_finding:
        return row_finding
    if len(quote) < MIN_BASELINE_QUOTE:
        return msg(
            f"by_baseline: la frase citada tiene menos de {MIN_BASELINE_QUOTE} caracteres.",
            f"by_baseline: the quoted text is shorter than {MIN_BASELINE_QUOTE} characters.",
        )
    content = _baseline_text(project_id, base, rel, target)
    if content is None:
        return msg(
            f"by_baseline: {rel!r} no se puede leer como texto UTF-8.",
            f"by_baseline: {rel!r} cannot be read as UTF-8 text.",
        )
    if "\x00" in content:
        return msg(f"by_baseline: {rel!r} es binario, no texto.", f"by_baseline: {rel!r} is binary, not text.")
    if quote not in _squash(content):
        return msg(
            f"by_baseline: la frase no aparece literal en {rel!r} (se compara sin diferencias de espacios, respetando mayúsculas).",
            f"by_baseline: the quote is not literal (verbatim) in {rel!r} (compared with whitespace collapsed, case kept).",
        )
    return None


# --- IMP-410: confirming a question an earlier decision already answers ------------------------

def accept_prior_decision(project_id: str, change_id: str, gap_id: str) -> dict:
    """`/gaps --change --id --accept-prior`: the question closes with what was already decided, and says so."""
    from .crosses.record import _save_change_gaps
    from .decision_memory import index_change_decisions
    from .prior_decisions import load_priors, save_priors
    from .readiness_verdict import change_next_step

    change = get_change(project_id, change_id)
    es = change_language(project_id, change) == "es"
    base = workspace_path(project_id)
    path = change_gaps_path(base, change_id)
    rows = [g for g in parse_gap_rows(path.read_text(encoding="utf-8-sig")) if g.get("id") != "NONE"] if path.exists() else []
    row = next((g for g in rows if g.get("id") == gap_id), None)
    priors = load_priors(base, change_id)
    entry = priors.get(gap_id)
    if row is None or not entry:
        raise InputError(f"{gap_id} no tiene una decisión previa para aceptar" if es else f"{gap_id} has no earlier decision to accept")
    if str(row.get("status", "")).strip("`").upper() == "CLOSED":
        raise InputError(f"{gap_id} ya está cerrada" if es else f"{gap_id} is already closed")
    if entry.get("match") != "linked":
        raise InputError(
            f"{gap_id}: la sugerencia de memoria o el pedido a Diseño no se aceptan solos: respondela con /resolve-gaps" if es
            else f"{gap_id}: a memory suggestion or a request to Design is not accepted as is: answer it with /resolve-gaps")
    from .prior_decisions import live_prior_answer, prior_note

    if entry.get("option_unmapped"):
        raise InputError(
            f"{gap_id}: la letra de la decisión previa ya no apunta a la misma frase (las citas cambiaron): "
            f"respondela con /resolve-gaps {project_id} --change {change_id}" if es
            else f"{gap_id}: the earlier decision's option letter no longer points at the same statement "
            f"(the quotes changed): answer it with /resolve-gaps {project_id} --change {change_id}")

    answer = live_prior_answer(project_id, change_id, entry)
    if answer is None:
        raise InputError(
            f"{gap_id}: la decisión previa ya no está vigente (se reabrió o se retiró): respondela de nuevo" if es
            else f"{gap_id}: the earlier decision no longer stands (reopened or withdrawn): answer it again")
    warnings: list[str] = []
    if " ".join(answer.split()) != " ".join(str(entry.get("answer", "")).split()):
        entry = {**entry, "answer": answer, "changed": True}
        warnings.append(f"la decisión previa cambió: se cierra con la respuesta vigente de {entry.get('prior')}" if es
                        else f"the earlier decision changed: it closes with the current answer of {entry.get('prior')}")
    from .compilers.change_brief import _answers

    if gap_id in _answers(base, change):
        warnings.append("ya hay una respuesta escrita para esta pregunta: el brief toma esa y no la decisión previa" if es
                        else "an answer file already exists for this question: the brief takes it, not the earlier decision")
    prior = str(entry.get("prior", ""))
    row["status"] = "CLOSED"
    row["resolution_note"] = f"confirmado por el BA: rige lo decidido en {prior}" if es else f"confirmed by the BA: what {prior} decided governs"
    priors[gap_id] = {**entry, "accepted_at": utc_now()}
    save_priors(base, change_id, priors)  # first: the render reads it to drop the prefill
    _save_change_gaps(project_id, change_id, path, rows)
    index_change_decisions(project_id, change_id)
    from . import decision_conflicts

    conflicts = decision_conflicts.refresh_decision_conflicts(project_id, change_id)  # IMP-414
    return {
        "project_id": project_id, "change_id": change_id, "action": "accept_prior", "gap_id": gap_id, "prior": prior,
        "match": entry.get("match"), "basis": entry.get("basis"), "option": entry.get("option", ""),
        **({"warnings": warnings} if warnings else {}),
        **({"decision_conflicts": conflicts["opened"]} if conflicts["opened"] else {}),
        **({"conflicts_retired": conflicts["retired"]} if conflicts["retired"] else {}),
        "gap_counts": get_change(project_id, change_id).get("gap_counts"),
        "next_step": change_next_step(project_id, change_id),
        "message": f"{change_id}: {gap_id} cerrada con lo decidido en {prior}" if es else f"{change_id}: {gap_id} closed with what {prior} decided",
    }
