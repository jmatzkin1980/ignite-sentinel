"""Gap persistence: gaps.md rendering, gap rows and the gap response sections."""
from __future__ import annotations

import re
from pathlib import Path

from ..core import layout
from ..core.markdown import table_cell
from ..workspace import workspace_path
from .model import gap_kind, parse_gap_table
from .text import description_for_gap, example_response_for_gap, expected_format_for_gap, human_title_for_gap, lens_for_gap, question_for_gap, unblocks_for_gap, why_gap_matters


def parse_gap_rows(text: str) -> list[dict[str, str]]:
    return parse_gap_table(text)


def no_gaps_text(language: str) -> str:
    if language == "es":
        return """## No se detectaron gaps abiertos

El escaneo determinístico de discovery no detectó gaps bloqueantes ni de seguimiento. Si el cliente o los equipos de dominio tienen contexto adicional, agregarlo en `Notas adicionales` y devolverlo como input de cambio.
"""
    return """## No Open Gaps Detected

No blocking or follow-up gaps were detected by the deterministic discovery scan. If the client or domain teams have additional context, add it under `Additional Notes` and send it back as a change input.
"""


def source_consulted_text(language: str) -> str:
    return "Carpetas de contexto e input fuente." if language == "es" else "Context folders and source input."


def none_gap_row(language: str) -> str:
    if language == "es":
        return "| NONE | Todos | none | CLOSED | N/A | No se detectaron gaps bloqueantes por escaneo determinístico. | N/A | Input fuente. | N/A | checklist | N/A | N/A | N/A | N/A |"
    return "| NONE | All | none | CLOSED | N/A | No blocking gaps detected by deterministic scan. | N/A | Source input. | N/A | checklist | N/A | N/A | N/A | N/A |"


def gap_trace_row(gap: dict[str, str], req_id: str, language: str) -> str:
    cells = [
        gap["id"],
        gap.get("lens", lens_for_gap(gap["id"])),
        gap["severity"],
        gap.get("status", "OPEN"),
        f"`{req_id}`",
        description_for_gap(gap, language),
        gap.get("question") or question_for_gap(gap["id"], language),
        source_consulted_text(language),
        gap.get("evidence_mention") or "N/A",
        gap.get("origin", "checklist"),
        gap.get("resolution_note") or "N/A",
        gap.get("unit") or "N/A",
        gap_kind(gap),
        gap.get("closure_reason") or "N/A",
    ]
    # IMP-321: free text (an agent's question, a quote with a newline or a pipe) must not
    # end the row or open a new cell, or the gap is lost or its columns shift.
    return "| " + " | ".join(table_cell(cell) for cell in cells) + " |"


def gap_meanwhile_map(project_id: str) -> dict[str, dict[str, str]]:
    """IMP-257: the value to build with meanwhile, from an active assumption that closes the gap."""
    from ..brief_model import V2_GAP_ROUTES

    path = layout.artifact_path(workspace_path(project_id), "assumptions")
    if not path.exists():
        return {}
    from ..assumptions import assumption_rows

    found: dict[str, dict[str, str]] = {}
    for row in assumption_rows(path.read_text(encoding="utf-8")):
        gap_id = str(row.get("closes_gap", "")).strip("` ").upper()
        if gap_id and str(row.get("status", "")).upper() in {"ASSUMED", "INFERRED"} and gap_id not in found:
            place = V2_GAP_ROUTES.get(gap_id, "")
            found[gap_id] = {"assumption": row["id"], "statement": row["statement"], "where": f"brief v2 §{place}" if place else ""}
    return found


def meanwhile_markdown(gap: dict[str, str], language: str) -> str:
    meanwhile = gap.get("_meanwhile")
    if not isinstance(meanwhile, dict):
        return ""
    where = f" — {'aparece en' if language == 'es' else 'appears in'} {meanwhile['where']}" if meanwhile.get("where") else ""
    label = "Mientras tanto (inferido, a ratificar):" if language == "es" else "Meanwhile (inferred, to ratify):"
    return f"\n{label} {meanwhile['statement']} (`{meanwhile['assumption']}`){where}\n"


def change_elicitation_path(gaps_path: Path, change_id: str) -> Path:
    """Where the elicitation JSON of a change's ``gaps.md`` goes: beside it in the 0.5x layout, under
    ``.sentinel/state/changes/<id>/`` in v2 (the workspace is what precedes the change's ``gaps`` path)."""
    tail = layout.rel("gaps", change=change_id)
    posix = Path(gaps_path).as_posix()
    if posix.endswith(tail):
        head = posix[: -len(tail)].rstrip("/")
        return layout.artifact_path(Path(head) if head else Path("."), "gap_elicitation", change=change_id)
    return Path(gaps_path).with_name("gap_elicitation.json")


def write_gap_elicitation(project_id: str, gaps: list[dict[str, str]], language: str, path=None) -> None:
    """The side record behind the response sections: kind, closure, example, recommended, meanwhile."""
    from ..core.io import write_json

    records = {}
    for gap in gaps:
        options = candidate_options_for_gap(gap, language)
        records[gap["id"]] = {
            "kind": gap_kind(gap),
            "closure_reason": gap.get("closure_reason") or None,
            "example": example_response_for_gap(gap["id"], language),
            "recommended": {"label": options[0]["label"], "text": options[0]["text"], "inferred": True} if options else None,
            "meanwhile": gap.get("_meanwhile"),
        }
    write_json(path or layout.artifact_path(workspace_path(project_id), "gap_elicitation"), records)


def change_border_guide(language: str) -> str:
    """IMP-382: how to write the border under GAP-SCOPE; shown only when the parent is a change.

    No `### GAP-` heading here: this file can be answered in place, and an example section would count as an answer.
    """
    if language == "es":
        return """
Las respuestas no se escriben en este archivo: van en un archivo aparte (por ejemplo `input/respuestas/CHG-nnn-respuestas.md`) y se procesan con `/resolve-gaps P --source ARCHIVO --change CHG-nnn`.

Al responder GAP-SCOPE de un cambio, agregar debajo de la respuesta el borde: una línea `zona | tipo | nombre` por superficie.
Zonas: nuevo, adyacente, preservado. Tipos: pantalla, proceso, endpoint, dato, rol, integracion, regla.
Un cuarto campo opcional, `alias`, da un nombre corto para repetir en Superficie (hasta 40 caracteres, sin `;` ni `|`, sin tildes, único en el borde): `zona | tipo | nombre | alias`. Superficie acepta el nombre o el alias y guarda siempre el nombre.

    - Borde:
      - nuevo | pantalla | Botón "Guardar borrador" en el alta de proveedores
      - adyacente | endpoint | Envío actual del alta de proveedores
      - preservado | proceso | Envío completo del alta

Para cerrar un gap con lo que ya dice la línea de base, confirmar la respuesta y agregar el motivo con su cita (ruta bajo @SOURCES@/ y frase literal de al menos 20 caracteres):

    - Estado de decisión: confirmado
    - Evidencia o referencia: `@BASELINE@/sad-compras.md` "responde en menos de dos segundos"
    - Motivo de cierre: by_baseline

Sólo cierra una fuente cargada como línea de base (/sources … --load … --role linea_de_base).

Si la respuesta está en EARS ("Cuando …, el sistema debe …"), declarar qué hace con lo existente; sin esa línea la respuesta no se confirma:

    - Delta: ADDED | MODIFIED | REMOVED | UNCHANGED (sólo si la respuesta está en EARS)
    - Afecta: US-003, US-007 | ninguna (sólo si el Delta es MODIFIED o REMOVED y el proyecto ya tiene historias)
    - Superficie: Listado "Mis borradores"; Botón "Guardar borrador" en el alta de proveedores (una o más del borde, separadas por `;`; obligatoria en toda respuesta EARS de un cambio)
Si la pregunta da opciones (A), (B), (C), escribí la elegida en su propio campo y no copies las demás en la respuesta: `- Opción: B`. Una respuesta confirmada que nombra varias opciones no se cierra.
Si la respuesta la preparó un agente, decilo en `- Redactado por: agente` y dejá en `Owner / fuente` a quien decide; sin nombre, la respuesta queda en ANSWERED hasta que un responsable con nombre la firme.
Si nadie puede decidir ahora y el BA acepta avanzar con un supuesto: `- Estado de decisión: supuesto`, `- Valida: <dominio o persona>` y en `Evidencia o referencia` una cita literal entre comillas de una fuente local. La pregunta se cierra como supuesto a validar; no se usa «confirmado» con «a validar» en el texto.
""".replace("@SOURCES@", layout.rel("sources_root")).replace("@BASELINE@", layout.rel("raw_baseline"))
    return """
Answers are not written in this file: they go in a separate file (for example `input/respuestas/CHG-nnn-answers.md`) and are processed with `/resolve-gaps P --source FILE --change CHG-nnn`.

When answering GAP-SCOPE of a change, add the border below the answer: one `zone | type | name` line per surface.
Zones: new, adjacent, preserved. Types: screen, process, endpoint, data, role, integration, rule.
An optional fourth field, `alias`, gives a short name to repeat in Surface (up to 40 characters, no `;` or `|`, no accents, unique in the border): `zone | type | name | alias`. Surface accepts the name or the alias and always stores the name.

    - Border:
      - new | screen | "Save draft" button in the supplier registration
      - adjacent | endpoint | Current submission of the supplier registration
      - preserved | process | Full submission of the registration

To close a gap with what the baseline already says, confirm the answer and add the reason with its citation (a path under @SOURCES@/ and a literal quote of at least 20 characters):

    - Decision status: confirmed
    - Evidence or reference: `@BASELINE@/sad-purchasing.md` "responds in under two seconds"
    - Closure reason: by_baseline

It only closes from a source loaded as the baseline (/sources ... --load ... --role baseline).

If the answer is in EARS ("When ..., the system shall ..."), declare what it does to the existing system; without this line the answer is not confirmed:

    - Delta: ADDED | MODIFIED | REMOVED | UNCHANGED (only if the answer is in EARS)
    - Affects: US-003, US-007 | none (only if the Delta is MODIFIED or REMOVED and the project already has stories)
    - Surface: "Save draft" button in the supplier registration; Current submission of the supplier registration (one or more of the border, separated by `;`; required on every EARS answer of a change)
If the question gives options (A), (B), (C), write the chosen one in its own field and do not copy the others into the answer: `- Option: B`. A confirmed answer that names several options does not close.
If an agent prepared the answer, say so in `- Drafted by: agent` and leave whoever decides in `Owner / source`; unnamed, the answer stays ANSWERED until a named owner signs it.
If nobody can decide now and the BA accepts to go on with an assumption: `- Decision status: assumption`, `- Validates with: <domain or person>` and, in `Evidence or reference`, a literal quote in quotation marks from a local source. The question closes as an assumption to validate; do not use «confirmed» together with «to validate» in the text.
""".replace("@SOURCES@", layout.rel("sources_root")).replace("@BASELINE@", layout.rel("raw_baseline"))


def _prefilled(gap: dict, priors: dict[str, dict]) -> bool:
    entry = priors.get(gap.get("id", ""))
    return (bool(entry) and not entry.get("accepted_at") and not entry.get("overridden") and not entry.get("complemented")
            and str(gap.get("status", "OPEN")).strip("`").upper() in ("PRE_DECIDED", "OPEN"))


def render_gaps(project_id: str, gaps: list[dict[str, str]], req_id: str, language: str = "en", elicitation_path=None) -> str:
    if str(req_id).startswith("CHG-") and workspace_path(project_id).exists():
        # IMP-410: a change's question that an earlier decision already answers shows it, prefilled; the project path never reads this file
        from ..prior_decisions import load_priors

        priors = load_priors(workspace_path(project_id), str(req_id))
        gaps = [{**gap, "_prior": priors[gap["id"]], "_project_id": project_id} if _prefilled(gap, priors) else gap for gap in gaps]
    if workspace_path(project_id).exists():
        meanwhile = gap_meanwhile_map(project_id)
        gaps = [{**gap, "_meanwhile": meanwhile[gap["id"]]} if gap.get("id") in meanwhile else gap for gap in gaps]
        write_gap_elicitation(project_id, gaps, language, elicitation_path)
    response_sections = "\n\n".join(render_gap_response_section(gap, req_id, language) for gap in gaps)
    if not response_sections:
        response_sections = no_gaps_text(language)

    rows = "\n".join(gap_trace_row(gap, req_id, language) for gap in gaps)
    if not rows:
        rows = none_gap_row(language)
    border_guide = change_border_guide(language) if str(req_id).startswith("CHG-") else ""
    if language == "es":
        return f"""# Gaps de Discovery - {project_id}

Versión del documento: `1.0`
Proyecto: `{project_id}`
Requerimiento padre: `{req_id}`
Audiencia: stakeholders del cliente, Producto, Tecnología, Diseño, Calidad y Delivery.
Propósito: recopilar información faltante o ambigua para madurar el requerimiento y poder generar project brief, PRD, specs, backlog, criterios de aceptación y tests.

## Cómo responder

Por favor responder directamente debajo de cada gap. Una respuesta breve sirve si es precisa. Si la respuesta corresponde a otro equipo, indicar el owner y cualquier información parcial disponible.

Formato sugerido de respuesta:

- Respuesta:
- Owner / fuente:
- Evidencia o referencia:
- Estado de decisión: confirmado / pendiente / no aplica
{border_guide}
## Secciones para respuesta del cliente

{response_sections}

## Notas adicionales

Agregar cualquier nuevo requerimiento, restricción, decisión, screenshot, diagrama o ejemplo que no haya quedado cubierto arriba.

## Tabla de trazabilidad del framework

Esta tabla se mantiene para trazabilidad y procesamiento automático de Sentinel.

| Gap ID | Lente | Severidad | Estado | Padre | Descripción | Pregunta para cliente/dominio | Fuente consultada | Disparador detectado | Origen | Nota de resolución | Unidad | Clase | Cierre |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
{rows}

## Trazabilidad de resolución

| Gap ID | Fuente de resolución | Seed promovida | Artefactos impactados |
| --- | --- | --- | --- |
| TBD | TBD | TBD | TBD |
"""
    return f"""# Discovery Gaps - {project_id}

Document version: `1.0`
Project: `{project_id}`
Parent requirement: `{req_id}`
Audience: Client stakeholders, Product, Technology, Design, Quality, and Delivery.
Purpose: collect missing or ambiguous information so the requirement can mature into a project brief, PRD, specs, backlog, acceptance criteria, and tests.

## How To Respond

Please answer directly under each gap. A short answer is fine if it is precise. If a question belongs to another team, name the owner and add any known partial answer.

Suggested response format:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status: confirmed / pending / not applicable
{border_guide}
## Client Response Sections

{response_sections}

## Additional Notes

Add any new requirement, constraint, decision, screenshot, diagram, or example that was not covered above.

## Framework Trace Table

This table is kept for Sentinel traceability and automated processing.

| Gap ID | Lens | Severity | Status | Parent | Description | Question For Client/Domain | Source Consulted | Detected Trigger | Origin | Resolution Note | Unit | Kind | Closure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
{rows}

## Resolution Trace

| Gap ID | Resolution Source | Promoted Seed | Impacted Artifacts |
| --- | --- | --- | --- |
| TBD | TBD | TBD | TBD |
"""


# IMP-404: the gaps a cross-read opens carry their own question with its options.
CROSS_GAP_PREFIXES = ("GAP-DIS-", "GAP-SRD-", "GAP-SED-", "GAP-CON-")


# SC-16b: a coverage gap stores its evidence as `old ids // new ids`; it renders its own line, never "The input mentions ...".
COVERAGE_GAP_PREFIX = "GAP-COV-"


def coverage_evidence_note(gap: dict[str, str], language: str = "en") -> str:
    parts = str(gap.get("evidence_mention", "")).split("//", 1)
    old, new = (part.strip().strip("`") for part in (parts + [""])[:2])
    if not old and not new:
        return ""
    none = "ninguna" if language == "es" else "none"
    if language == "es":
        return f"Reglas vigentes: {old or none}. Respuesta o fila nueva: {new or none}."
    return f"Rules in force: {old or none}. New answer or row: {new or none}."


def evidence_note_for_gap(gap: dict[str, str], language: str = "en") -> str:
    mention = str(gap.get("evidence_mention", "")).strip()
    if str(gap.get("id", "")).startswith(COVERAGE_GAP_PREFIX):
        return coverage_evidence_note(gap, language)
    if not mention or str(gap.get("id", "")).startswith(CROSS_GAP_PREFIXES):
        return ""
    if language == "es":
        notes = {
            "GAP-DESIGN-FLOW": f'El input menciona "{mention}" pero no describe el journey, la navegación ni el flujo de interacción alrededor.',
            "GAP-DESIGN-STATES": f'El input menciona "{mention}" pero no describe los estados de carga, vacío, error y recuperación.',
            "GAP-DESIGN-PROTOTYPE-INPUT": f'El input menciona "{mention}" pero no indica qué debe prototipar o validar Diseño.',
            "GAP-FRONTEND-SURFACE": f'El input menciona "{mention}" pero no detalla validaciones, roles, copy ni binding de datos de esa superficie.',
            "GAP-BACKEND-SURFACE": f'El input menciona "{mention}" pero no describe contratos, persistencia ni comportamiento ante fallas.',
            "GAP-TECH-DEEP-DIVE-INPUT": f'El input menciona "{mention}" pero no aporta arquitectura, repositorios ni source of truth para profundizar.',
            "GAP-METRIC-SOURCE": f'La métrica "{mention}" aparece sin fuente, baseline ni método de medición.',
            "GAP-METRIC-DEFINITION": f'El input menciona "{mention}" pero no define la métrica: falta fórmula/unidad, fuente o umbral.',
            "GAP-AUTH-MODEL": f'El input menciona "{mention}" pero no describe el método de autenticación, el modelo de permisos ni el catálogo de roles.',
        }
        return notes.get(gap["id"], f'El input menciona "{mention}" pero no describe la información faltante de este gap.')
    notes = {
        "GAP-DESIGN-FLOW": f'The input mentions "{mention}" but does not describe the journey, navigation, or interaction flow around it.',
        "GAP-DESIGN-STATES": f'The input mentions "{mention}" but does not describe loading, empty, error, and recovery states.',
        "GAP-DESIGN-PROTOTYPE-INPUT": f'The input mentions "{mention}" but does not state what Design must prototype or validate.',
        "GAP-FRONTEND-SURFACE": f'The input mentions "{mention}" but does not detail validations, roles, copy, or data binding for that surface.',
        "GAP-BACKEND-SURFACE": f'The input mentions "{mention}" but does not describe contracts, persistence, or failure behavior.',
        "GAP-TECH-DEEP-DIVE-INPUT": f'The input mentions "{mention}" but provides no architecture, repository, or source-of-truth input to deepen it.',
        "GAP-METRIC-SOURCE": f'The metric "{mention}" appears without a source, baseline, or measurement method.',
        "GAP-METRIC-DEFINITION": f'The input mentions "{mention}" but does not define the metric: missing formula/unit, source, or threshold.',
        "GAP-AUTH-MODEL": f'The input mentions "{mention}" but does not describe the auth method, permission model, or role catalog.',
    }
    return notes.get(gap["id"], f'The input mentions "{mention}" but does not describe the missing information for this gap.')


def candidate_options_for_gap(gap: dict[str, str], language: str = "en") -> list[dict[str, str]]:
    """Return cited, non-selected answer candidates for gaps with local evidence."""
    if gap.get("status", "OPEN") == "CLOSED" or str(gap.get("id", "")).startswith(CROSS_GAP_PREFIXES + (COVERAGE_GAP_PREFIX,)):
        return []
    mention = str(gap.get("evidence_mention", "")).strip()
    if not mention or mention.upper() == "N/A":
        return []
    gap_id = gap["id"]
    title = human_title_for_gap(gap_id, language)
    if language == "es":
        if gap_id == "GAP-METRIC-SOURCE":
            texts = [
                f"Confirmar que `{mention}` es la meta de exito y aportar fuente, baseline, owner y metodo de medicion.",
                f"Tratar `{mention}` como objetivo direccional hasta confirmar fuente/baseline, indicando que evidencia falta.",
            ]
        elif gap_id in {"GAP-DESIGN-STATES", "GAP-FRONTEND-SURFACE"}:
            texts = [
                f"Aplicar el detalle faltante de `{title}` a la superficie mencionada `{mention}`.",
                f"Declarar que `{mention}` queda fuera del alcance MVP y nombrar la alternativa o diferimiento.",
            ]
        else:
            texts = [
                f"Confirmar que `{mention}` esta dentro del alcance y responder el detalle faltante de `{title}`.",
                f"Confirmar que `{mention}` es solo contexto, fuera de alcance o pendiente, y explicitar el limite.",
            ]
        return [{"label": chr(65 + idx), "text": text, "citation": mention} for idx, text in enumerate(texts)]
    if gap_id == "GAP-METRIC-SOURCE":
        texts = [
            f"Confirm `{mention}` is the success target and provide source, baseline, owner, and measurement method.",
            f"Treat `{mention}` as a directional target until source/baseline are confirmed, naming the missing evidence.",
        ]
    elif gap_id in {"GAP-DESIGN-STATES", "GAP-FRONTEND-SURFACE"}:
        texts = [
            f"Apply the missing `{title}` detail to the mentioned surface `{mention}`.",
            f"Declare `{mention}` out of MVP scope and name the alternative or deferral.",
        ]
    else:
        texts = [
            f"Confirm `{mention}` is in scope and answer the missing `{title}` detail.",
            f"Confirm `{mention}` is context-only, out of scope, or pending, and state the boundary.",
        ]
    return [{"label": chr(65 + idx), "text": text, "citation": mention} for idx, text in enumerate(texts)]


def candidate_options_markdown(gap: dict[str, str], language: str = "en") -> str:
    options = candidate_options_for_gap(gap, language)
    if not options:
        return ""
    if language == "es":
        lines = ["Opciones candidatas citadas (no seleccionadas):"]
        for index, option in enumerate(options):
            mark = " (recomendada: inferida, no se aplica sola)" if index == 0 else ""
            lines.append(f"- Opcion {option['label']}{mark}: {option['text']} Cita local: `{option['citation']}`.")
        lines.append("Estas opciones no cierran el gap; el BA/owner debe confirmar una respuesta.")
        return "\n".join(lines)
    lines = ["Cited candidate options (not selected):"]
    for index, option in enumerate(options):
        mark = " (recommended: inferred, never applied by itself)" if index == 0 else ""
        lines.append(f"- Option {option['label']}{mark}: {option['text']} Local citation: `{option['citation']}`.")
    lines.append("These options do not close the gap; the BA/owner must confirm an answer.")
    return "\n".join(lines)


# SC-13: "Option B" and "Option: B" (also "Opción B" / "Opción: B") name the same letter.
OPTION_MARKER = re.compile(r"\(([A-Z])\)|\bOpci[oó]n:?\s+([A-Z])\b|\bOption:?\s+([A-Z])\b")


def question_option_labels(question: str) -> list[str]:
    """IMP-408: the letters a question offers as `(A)`, `(B)`, ... in order, without repeats."""
    labels: list[str] = []
    for letter in re.findall(r"\(([A-Z])\)", question or ""):
        if letter not in labels:
            labels.append(letter)
    return labels


def gap_option_labels(gap: dict[str, str]) -> list[str]:
    return question_option_labels(gap.get("question", "")) or [o["label"] for o in candidate_options_for_gap(gap)]


def option_markers(text: str) -> list[str]:
    """IMP-408: the option letters an answer names, in order, without repeats."""
    letters: list[str] = []
    for match in OPTION_MARKER.finditer(text or ""):
        letter = next(group for group in match.groups() if group)
        if letter not in letters:
            letters.append(letter)
    return letters


def render_gap_response_section(gap: dict[str, str], req_id: str, language: str = "en") -> str:
    gap_id = gap["id"]
    lens = gap.get("lens", lens_for_gap(gap_id))
    evidence_note = evidence_note_for_gap(gap, language)
    evidence_label = "Evidencia que dispara la pregunta:" if language == "es" else "Evidence that triggers the question:"
    evidence_block = f"\n{evidence_label}\n{evidence_note}\n" if evidence_note else ""
    candidate_options = candidate_options_markdown(gap, language)
    candidate_block = f"\n{candidate_options}\n" if candidate_options else ""
    candidate_block += meanwhile_markdown(gap, language)
    has_options = bool(question_option_labels(gap.get("question", "")))
    prior = gap.get("_prior")
    prior_block = ""
    answer_text = evidence_text = option_text = ""
    if prior:
        from ..prior_decisions import prefill_lines

        lines = prefill_lines(prior, gap_id, str(gap.get("_project_id", "")), req_id, language)
        prior_block = "\n".join(lines) + "\n\n"
        answer_text = f" {' '.join(str(prior.get('answer', '')).split())}"
        evidence_text = f" {prior.get('prior', '')}"
        option_text = f" {prior['option']}" if prior.get("option") and has_options else ""
    option_line = (f"\n- Opción:{option_text}" if language == "es" else f"\n- Option:{option_text}") if has_options else ""
    if language == "es":
        return f"""### {gap_id} - {human_title_for_gap(gap_id, language)}

- Lente: `{lens}`
- Severidad: `{gap['severity']}`
- Estado: `{gap.get('status', 'OPEN')}`
- Requerimiento relacionado: `{req_id}`

Descripción breve:
{description_for_gap(gap, language)}
{evidence_block}
Por qué importa (riesgo si queda abierto):
{why_gap_matters(gap_id, language)}

Qué desbloquea esta respuesta:
{unblocks_for_gap(gap_id, language)}

Pregunta:
{gap.get('question') or question_for_gap(gap_id, language)}

Formato de respuesta esperado:
{expected_format_for_gap(gap_id, language)}

Ejemplo de respuesta útil:
{example_response_for_gap(gap_id, language)}
{candidate_block}

{prior_block}Respuesta del cliente / dominio:

- Respuesta:{answer_text}{option_line}
- Owner / fuente:
- Evidencia o referencia:{evidence_text}
- Estado de decisión:
- Motivo de cierre:
"""
    return f"""### {gap_id} - {human_title_for_gap(gap_id)}

- Lens: `{lens}`
- Severity: `{gap['severity']}`
- Status: `{gap.get('status', 'OPEN')}`
- Related requirement: `{req_id}`

Brief description:
{gap['description']}
{evidence_block}
Why it matters (risk if left open):
{why_gap_matters(gap_id)}

What answering this unblocks:
{unblocks_for_gap(gap_id)}

Question:
{gap.get('question') or question_for_gap(gap_id)}

Expected response format:
{expected_format_for_gap(gap_id)}

Example of a useful answer:
{example_response_for_gap(gap_id)}
{candidate_block}

{prior_block}Client / domain response:

- Answer:{answer_text}{option_line}
- Owner / source:
- Evidence or reference:{evidence_text}
- Decision status:
- Closure reason:
"""
