"""IMP-448 (H28 axis 1, 1d): the texts of the one workspace-state result, in the language of the workspace.

`collect_health` writes its lines in English (the canonical `key`: stable to compare and to feed `health_fixes`). A screen shows
`render_line(code, key, language)`: for `en` the canonical line byte for byte, for `es` the template of the code filled with the
NAMED groups of the pattern of `health_catalog` (`id`, `file`, `path`, `stories`, `change`, `rest`, ...). Ids, paths and commands are
data and travel verbatim; the phrase is translated. A few templates also parse their `rest` (the variants of a message) with the
small regexes below. The sentences `FIX_TEXT["es"]` already has (knowledge, semantic change) are reused, not rewritten.
Voice: voseo, like the rest of the guide.
"""
from __future__ import annotations

import re

from .core import layout
from .health_catalog import BY_CODE, classify

# the codes the producer already writes in the workspace language: the line is shown as it is
_AS_PRODUCED = "{key}"

LINE_TEXT: dict[str, dict[str, str]] = {
    "es": {
        # findings
        "story_no_parent_trace": "{id} no tiene traza padre.",
        "criteria_no_parent_story": "{id} no tiene historia de usuario padre.",
        "blocking_gaps_open": "Siguen abiertos gaps bloqueantes.",
        "metric_without_source": "Se detectó una métrica sin fuente explícita en {file}.",
        "coverage_question_open": "La pregunta de cobertura {id} está abierta: las reglas {rules} esperan su decisión.",
        "node_not_indexed": "{id} no está indexado en la memoria.",
        "path_outside_workspace": "{id} apunta fuera del workspace: {path}. Mové el archivo dentro del workspace y regeneralo.",
        "path_missing": "{id} apunta a una ruta que no existe: {path}.",
        "raw_without_seeds": "Hay entrada cruda sin semillas de identidad.",
        "raw_without_log": "Hay entrada cruda sin registro de discovery.",
        "raw_without_lens_review": "Hay entrada cruda sin revisión crítica multi-lente.",
        "requirement_no_downstream": "{id} no tiene traza aguas abajo.",
        "story_not_in_epic": "{id} no está vinculada a una épica.",
        "project_stale_stories": "El backlog contiene historias Stale tras cambios en las fuentes: {stories}.",
        "knowledge_changed": "El conocimiento cambió después de generar los artefactos aguas abajo; actualizá brief/PRD/specs/backlog "
                             "antes de la entrega a implementación.{units}",
        "semantic_change_review": "{semantic}; se requiere revisión de la BA antes de la entrega a implementación.{targets}{tail}",
        "backlog_privacy_blocked": "Hallazgo del escaneo de privacidad del backlog en {path}:{line} ({kind}).",
        "implementation_feedback_open": "El feedback de implementación abierto bloquea el DoD de {rest}.",
        "needs_context_strict": "El proyecto tiene {chunks} fragmentos indexados pero ningún paquete de contexto de foco {pack}; consultá la "
                                "recuperación enfocada en lugar de leer artefactos completos.{tail}",
        "kb_lookup_strict": "{count} gap(s) OPEN se abrieron sin consulta a la base de conocimiento: {ids_es}. "
                            "Corré {cmd} para registrar la consulta antes de preguntarle al cliente.",
        # warnings
        "domain_context_changed": "El contexto de dominio cambió después de generar el backlog; corré /reindex y recuperá contexto enfocado "
                                  "antes de la entrega a implementación. Regenerá el backlog sólo si el cambio afecta materialmente el alcance, "
                                  "la secuencia, la aceptación o los contratos de ejecución de las historias.{domains}",
        "hand_edit_outside_cli": "Artefacto gobernado editado fuera del CLI: {path}. Sus bytes difieren de la última versión producida por un "
                                 "comando; revertí la edición, o llevá el cambio por el comando dueño de Sentinel o por /sync en vez de "
                                 "editar a mano.{keep}",
        "hand_edit_kept": "La edición manual de {path} fue cambiada por un comando posterior; el texto editado se conserva en {rest}. "
                          "Llevá el cambio por el comando dueño de Sentinel o por /sync y después borrá esa copia para limpiar este aviso.",
        "derived_unverifiable": "No se puede verificar el artefacto derivado `{id}`: no se registró una huella de sus fuentes al generarlo. "
                                "Regeneralo con /{id} por el CLI para registrarla.",
        "derived_unverifiable_strict": "No se puede verificar el artefacto derivado `{id}`: no se registró una huella de sus fuentes al generarlo. "
                                       "Regeneralo con /{id} por el CLI para registrarla.",
        "derived_drifted": "El artefacto derivado `{id}` puede haberse DESALINEADO: sus fuentes cambiaron desde la generación: {sources}. "
                           "Reconciliá regenerando /{id} por el CLI una vez revisado el cambio, o confirmá que no es material. "
                           "No se reescribió nada.",
        "derived_drifted_strict": "El artefacto derivado `{id}` puede haberse DESALINEADO: sus fuentes cambiaron desde la generación: {sources}. "
                                  "Reconciliá regenerando /{id} por el CLI una vez revisado el cambio, o confirmá que no es material. "
                                  "No se reescribió nada.",
        "foundation_drift_strict": "La base de {command} puede estar DESACTUALIZADA: `{id}` se generó antes de que cambiaran sus fuentes "
                                   "{sources}. Regenerá /{id} por el CLI antes de apoyarte en {command}, o confirmá que el cambio no es material.",
        "story_replaced_in_progress": _AS_PRODUCED,
        "change_stale_stories": _AS_PRODUCED,
        "source_candidate_version": _AS_PRODUCED,
        "source_link_missing": _AS_PRODUCED,
        "unsorted_sources": _AS_PRODUCED,
        "sentinel_file_in_sources": _AS_PRODUCED,
        "backlog_privacy_warned": "Hallazgo del escaneo de privacidad del backlog en {path}:{line} ({kind}).",
        "needs_context_soft": "El proyecto tiene {chunks} fragmentos indexados pero ningún paquete de contexto de foco {pack}; consultá la "
                              "recuperación enfocada en lugar de leer artefactos completos.{tail}",
        "kb_lookup_soft": "{count} gap(s) OPEN se abrieron sin consulta a la base de conocimiento: {ids_es}. "
                            "Corré {cmd} para registrar la consulta antes de preguntarle al cliente.",
        # the two synthetic lines
        "initialized_dirty": "Todavía no se ingestó nada. Corré /ingest {pid} --source PATH.",
        "unclassified": "Hallazgo sin clasificar: {key}",
    },
}

# the line `workspace_state` builds when the workspace was just created (code `initialized_dirty`) and its fix sentence
PENDING_TEXT: dict[str, dict[str, str]] = {
    "en": {"initialized": "Nothing has been ingested yet. Run /ingest {pid} --source PATH.",
           "initialized_fix": "Run /ingest {pid} --source PATH."},
    "es": {"initialized": "Todavía no se ingestó nada. Corré /ingest {pid} --source PATH.",
           "initialized_fix": "Corré /ingest {pid} --source PATH."},
}

# the refusal of `/backlog`, `/quality` and `/refine-backlog` while health is DIRTY: head and connectors
GATE_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "head": "Cannot run /{command} while project health is DIRTY",
        "recompute": "{head}. Run /health to recompute project health, then run /{command} again.",
        "in_order": "{head}. Do these in order:\n",
        "again": "Run /{command} again.",
        "then_again": " Then run /{command} again.",
        "run": "Run {chain}.",
        "then": ", then ",
    },
    "es": {
        "head": "No se puede correr /{command} mientras la salud del proyecto está DIRTY",
        "recompute": "{head}. Corré /health para recalcular la salud del proyecto y después corré /{command} de nuevo.",
        "in_order": "{head}. Hacé esto en orden:\n",
        "again": "Corré /{command} de nuevo.",
        "then_again": " Después corré /{command} de nuevo.",
        "run": "Corré {chain}.",
        "then": ", luego ",
    },
}

# titles and fillers of `health_report.md`
REPORT_TEXT: dict[str, dict[str, str]] = {
    "en": {"title": "Health Report - {pid}", "verdict": "Verdict", "findings": "Findings", "warnings": "Warnings", "pending": "Pending",
           "no_findings": "No findings.", "no_warnings": "No warnings.", "no_pending": "Nothing pending."},
    "es": {"title": "Informe de salud - {pid}", "verdict": "Veredicto", "findings": "Hallazgos", "warnings": "Avisos", "pending": "Pendientes",
           "no_findings": "Sin hallazgos.", "no_warnings": "Sin avisos.", "no_pending": "Nada pendiente."},
}


def _find(pattern: str, text: str, default: str = "") -> str:
    found = re.search(pattern, text, re.S)
    return found.group(1) if found else default


def _semantic(groups: dict[str, str]) -> dict[str, str]:
    from .health import FIX_TEXT

    rest = groups["rest"]
    change = groups["change"]
    targets = _find(r"Targets: ([^.]+)\.", rest)
    trace = _find(r"(/trace \S+ --reviewed .+?)\.$", rest)
    chain = _find(r"then run (.+?); or,", rest)
    regenerated = _find(r"handoff\.(?: Targets: [^.]+\.)? (.+?) regenerated the documents", rest)
    if regenerated:
        tail = (f" Se regeneraron los documentos ({regenerated}) sin aplicar el cambio, así que la marca sigue. "
                f"Aplicalo como respuesta (### GAP-...) y regenerá, o registrá la revisión con {trace}.")
    elif chain:
        tail = (f" Revisá los destinos y después corré {chain}; o, si nada aguas abajo tiene que cambiar, "
                f"registrá la revisión con {trace}.")
    else:
        tail = f" Revisá los destinos y registrá la revisión con {trace}." if trace else ""
    return {"semantic": FIX_TEXT["es"]["semantic"].format(change=change), "targets": f" Destinos: {targets}." if targets else "", "tail": tail}


def _needs_context(groups: dict[str, str]) -> dict[str, str]:
    rest = groups["rest"]
    retrieve = _find(r"(/retrieve .+?)\.$", rest)
    tail = f" /ingest y /sync escriben uno; corré {retrieve}." if retrieve and "/ingest and /sync write one" in rest else ""
    return {"pack": _find(r"^(\(.+?\))", rest, f"({layout.rel('packs_dir')}/*_focus.json)"), "tail": tail}


def _extras(code: str, groups: dict[str, str], key: str) -> dict[str, str]:
    """What a template needs beyond the named groups: the variants of a message, parsed from its `rest`."""
    rest = groups.get("rest", "")
    if code == "knowledge_changed":
        units = _find(r"Impacted knowledge units: (.+)\.$", rest)
        return {"units": f" Unidades de conocimiento afectadas: {units}." if units else ""}
    if code == "semantic_change_review":
        return _semantic(groups)
    if code in {"kb_lookup_strict", "kb_lookup_soft"}:
        return {"ids_es": re.sub(r", \+(\d+) more$", r", +\1 más", groups["ids"])}
    if code in {"needs_context_strict", "needs_context_soft"}:
        return _needs_context(groups)
    if code == "domain_context_changed":
        domains = _find(r"Changed domains: (.+)\.$", rest)
        return {"domains": f" Dominios cambiados: {domains}." if domains else ""}
    if code == "hand_edit_outside_cli":
        copy_dir = _find(r"copy under (\S+)/ before", rest)
        return {"keep": f" El próximo comando que modifique archivos guarda una copia en {copy_dir}/ antes de poder cambiarlo." if copy_dir else ""}
    if code in {"derived_drifted", "derived_drifted_strict"}:
        return {"sources": _find(r"changed since generation: (.+?)\. Reconcile", rest) or rest}
    if code == "foundation_drift_strict":
        return {"sources": _find(r"source\(s\) changed (\(.+?\))\.", rest) or rest}
    if code == "initialized_dirty":
        return {"pid": _find(r"/ingest (\S+)", key)}
    return {}


def render_line(code: str, key: str, language: str) -> str:
    """The line `key` (canonical English, as `collect_health` writes it) in `language`.

    `en` is the canonical line itself. `es` fills the template of `code` with the named groups of the pattern of the table (data
    verbatim); a line the pattern does not match (or a code without a template) stays as it is: it is shown, never lost.
    """
    if language != "es" or code not in LINE_TEXT["es"]:
        return key
    entry = BY_CODE.get(code)
    groups = entry.groups(key) if entry is not None and entry.pattern else {}
    if entry is not None and entry.pattern and not groups and entry.match(key) is None:
        return key
    return LINE_TEXT["es"][code].format(key=key, **{**groups, **_extras(code, groups, key)})


def line_text(line: str, language: str) -> str:
    """`line` (a finding or a warning of `collect_health`, strict drift included) in `language`; unknown lines stay as they are."""
    for kind in ("finding", "warning", "strict_warning"):
        entry = classify(line, kind)
        if entry is not None:
            return render_line(entry.code, line, language)
    return line
