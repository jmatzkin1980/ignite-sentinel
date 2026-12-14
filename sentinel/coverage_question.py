"""IMP-441 (0.44.0, D-43): when something new covers LESS than what was decided, Sentinel asks; it never pairs by position.

Binding rule (Jose, 2026-11-29): a re-answer that covers fewer rules than the previous one opens a question
`GAP-COV-<sha8>` ("does the new answer replace or complement the earlier one?"). H29-02 (0.52.0, SC-02): any re-answer of
a gap with rules in force asks (fewer, the same count or more), before and after the first backlog, unless it repeats them
word for word (`needs_question`). Until it is answered nothing earlier is
marked replaced. `Option: A` replaces the rules the new answer repeats or adjusts (matched by statement text) and keeps
the others in force; `Option: B` adds the new rules and replaces nothing. The question never blocks: `/next` names it
(key `coverage_question`) and `/health` stays CLEAN. A flipped answer (A to B, B to A) undoes what the other one did.

What is reused, not rebuilt: the gap row of `decision_conflicts.conflict_gap` (deterministic id, severity, `(A) ... (B) ...`
question, `evidence_mention`, `origin`), `gaps.open_project_gap` (the helper extracted from `open_split_gap`), the `Option:`
machinery of `/resolve-gaps` (`option_choice`, `closed_options`; a `GAP-COV-` without a valid letter stays ANSWERED, like a
`GAP-CHQ-`) and the reversible pattern of `supersede_and_restore` (what the answer did is recorded so the opposite answer
undoes it).

Scope-agnostic API (Task 9b reuses it for a change): the "pure core" below takes plain data and returns plain data, with no
reference to the project; only "project sink" touches state.json, gaps.md and `ears_after_backlog`. A change passes its own
sink (its change gaps, its own store of questions) to the same `coverage_gap`, `new_entry`, `choose` and `match_by_text`:

- items are `{"id": ..., "statement": ...}` (a rule row, an EARS row of a change);
- `coverage_gap(kind, key, old, new, language, lens)` is the row to open; `kind` is a closed case id (`rules` today);
- `new_entry(...)` is what the sink stores under the row's id; `choose(entry, "A"|"B")` returns the entry with the effect
  of the answer (`replaces`: old id to new id, `kept`: old ids that stay in force).
"""
from __future__ import annotations

import hashlib
import re
from typing import Any

from .core import layout

PREFIX = "GAP-COV-"
KIND_RULES = "rules"
KIND_DOCUMENT = "document_rules"  # IMP-450 (2b): a replacing document or a new version of a source left out rules in force
KIND_OVERLAP = "overlap"  # H29-07 (0.54.0, SC-04): a gap-answer rule and an extraction row that look like the same rule
RULE_KINDS = frozenset({KIND_RULES, KIND_DOCUMENT, KIND_OVERLAP})
SURVIVING_PREFIXES = (PREFIX, "GAP-SPLIT-")  # rows `open_project_gap` opens: no detection produces them again
STATE_KEY = "coverage_questions"
MATCH_THRESHOLD = 0.5  # share of words two statements must have in common to be the same rule, repeated or adjusted
RETIRE_QUOTE_MIN = 20  # a quoted text names a rule only when it is at least this long and fits exactly one rule

_WORD = re.compile(r"[\w]+", re.UNICODE)
_REMOVED_MARK = re.compile(r"\bdelta\s*:\s*`?removed`?", re.IGNORECASE)
_QUOTED = re.compile(r"«([^»]+)»|\"([^\"]+)\"|“([^”]+)”")

# --- pure core -----------------------------------------------------------------------------------------------------


def coverage_gap_id(kind: str, key: str, old: list[dict[str, str]], new: list[dict[str, str]]) -> str:
    digest = hashlib.sha256("|".join([kind, key, ",".join(i["id"] for i in old), ",".join(i["id"] for i in new)]).encode())
    return f"{PREFIX}{digest.hexdigest()[:8].upper()}"


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if len(w) > 1}


def _similarity(a: str, b: str) -> float:
    first, second = _words(a), _words(b)
    return len(first & second) / len(first | second) if first and second else 0.0


def match_by_text(old: list[dict[str, str]], new: list[dict[str, str]]) -> tuple[dict[str, str], list[dict[str, str]]]:
    """`(replaces, uncovered)`: each new item takes at most one old item it repeats or adjusts (by statement text).

    One to one, best match first, ties by the order of the ids; never by position. The old items no new one matches are
    `uncovered`: they stay in force."""
    scored = sorted(
        ((_similarity(o["statement"], n["statement"]), oi, ni) for oi, o in enumerate(old) for ni, n in enumerate(new)),
        key=lambda item: (-item[0], item[1], item[2]),
    )
    replaces: dict[str, str] = {}
    used_old: set[int] = set()
    used_new: set[int] = set()
    for score, oi, ni in scored:
        if score < MATCH_THRESHOLD or oi in used_old or ni in used_new:
            continue
        used_old.add(oi)
        used_new.add(ni)
        replaces[old[oi]["id"]] = new[ni]["id"]
    return replaces, [o for index, o in enumerate(old) if index not in used_old]


def either_form(language: str) -> str:
    """SC-13: closing sentence of a coverage question; the letter is read with or without the colon."""
    if language == "es":
        return " Respondé con la letra: «Opción B» y «Opción: B» valen igual."
    return ' Answer with the letter: "Option B" and "Option: B" both work.'


def _cite(item: dict[str, str]) -> str:
    return f"{item['id']} «{item['statement'][:160]}»"


def coverage_gap(kind: str, key: str, old: list[dict[str, str]], new: list[dict[str, str]], language: str, lens: str = "product",
                 drafts: list[dict[str, str]] | None = None) -> dict[str, str]:
    """The question as a gap row (the shape of `conflict_gap`): the rules in force and what the new answer leaves out.

    H29-02 fix round 2: `drafts` (the pending earlier answers a P3 refresh set aside) are named too, by id and text: answer A
    retires them (`draft_retirements`), answer B keeps them in force. Nothing is retired that the question does not name."""
    replaces, uncovered = match_by_text(old, new)
    covered = [f"{o['id']} -> {replaces[o['id']]}" for o in old if o["id"] in replaces]
    old_ids = ", ".join(o["id"] for o in old)
    new_ids = ", ".join(n["id"] for n in new)
    left_out = "; ".join(_cite(o) for o in uncovered) or ("ninguna" if language == "es" else "none")
    kept = ", ".join(o["id"] for o in uncovered) or ("ninguna" if language == "es" else "none")
    shown = ", ".join(covered) or ("ninguna" if language == "es" else "none")
    if not new:
        if language == "es":
            description = (f"{key} se respondió de nuevo sin ninguna regla EARS y las reglas vigentes son {len(old)} ({old_ids}). "
                           f"No cubre: {left_out}. Mientras no respondas, nada de lo anterior se marca reemplazado.")
            question = (f"¿La nueva respuesta reemplaza o complementa la anterior? Opciones: (A) reemplaza: todas las reglas anteriores ({old_ids}) "
                        "se marcan reemplazadas; (B) complementa: las reglas anteriores siguen vigentes.")
        else:
            description = (f"{key} was answered again with no EARS rule at all and the rules in force are {len(old)} ({old_ids}). "
                           f"It does not cover: {left_out}. Until you answer, nothing earlier is marked replaced.")
            question = (f"Does the new answer replace or complement the earlier one? Options: (A) it replaces: every earlier rule ({old_ids}) "
                        "is marked replaced; (B) it complements: the earlier rules stay in force.")
    elif language == "es":
        description = (f"{key} se respondió de nuevo con {len(new)} regla(s) ({new_ids}) y las reglas vigentes son {len(old)} ({old_ids}). "
                       f"La nueva repite o ajusta: {shown}. No cubre: {left_out}. Mientras no respondas, nada de lo anterior se marca reemplazado.")
        question = (f"¿La nueva respuesta reemplaza o complementa la anterior? Opciones: (A) reemplaza lo que cubre ({shown}) y lo que no cubre "
                    f"sigue vigente ({kept}); (B) complementa: las reglas nuevas se suman y no se reemplaza nada.")
        if drafts:
            pending = ", ".join(d["id"] for d in drafts)
            description += (f" Respuestas pendientes anteriores, a las que la más nueva reemplaza: "
                            f"{'; '.join(_cite(d) for d in drafts)}.")
            question = question.replace("; (B)", f", y además retira las respuestas pendientes anteriores {pending} (las reemplaza la "
                                                  "respuesta más nueva); (B)", 1)
            question += f" Las respuestas pendientes anteriores ({pending}) también siguen vigentes."
    else:
        description = (f"{key} was answered again with {len(new)} rule(s) ({new_ids}) and the rules in force are {len(old)} ({old_ids}). "
                       f"The new one repeats or adjusts: {shown}. It does not cover: {left_out}. Until you answer, nothing earlier is marked replaced.")
        question = (f"Does the new answer replace or complement the earlier one? Options: (A) it replaces what it covers ({shown}) and what it "
                    f"does not cover stays in force ({kept}); (B) it complements: the new rules are added and nothing is replaced.")
        if drafts:
            pending = ", ".join(d["id"] for d in drafts)
            description += f" Earlier pending answers the newest one stands in for: {'; '.join(_cite(d) for d in drafts)}."
            question = question.replace("; (B)", f", and it also retires the earlier pending answers {pending} (each replaced by the "
                                                  "newest answer); (B)", 1)
            question += f" The earlier pending answers ({pending}) stay in force too."
    return {
        "id": coverage_gap_id(kind, key, old, new), "lens": lens or "product", "severity": "medium", "status": "OPEN",
        "description": description, "question": question + either_form(language), "evidence_mention": f"{old_ids} // {new_ids}",
        "origin": "coverage", "resolution_note": "",
    }


def overlap_gap(key: str, old: dict[str, str], new: dict[str, str], element: str, language: str, lens: str = "product",
                restored: bool = False) -> dict[str, str]:
    """H29-07 (0.54.0, SC-04): the question when a gap-answer rule and an extraction row look like the same rule.

    `old` is the rule of the gap answer `key`, `new` the row extracted from the request element `element` (one each: the pair is
    found by text, `match_by_text`, and decided by the BA, never by the score). A keeps the gap answer's wording, B the
    extraction row's, C keeps both as two different rules. High severity: it blocks `/specs` and `/backlog` like any blocking gap;
    the id depends on the two rules only, never on the language."""
    old_id, new_id = old["id"], new["id"]
    if restored:  # final fix wave: a decision written back after the rule standing for it was replaced, next to the rule that replaced it
        return _restored_gap(key, old, new, language, lens)
    if language == "es":
        description = (f"{old_id} (respuesta a {key}) y {new_id} (fila extraída de {element}) parecen la misma regla. "
                       f"{_cite(old)}; {_cite(new)}. Mientras no respondas, las dos reglas quedan pendientes y ninguna arma historias.")
        question = (f"¿{old_id} (respuesta del gap) y {new_id} (fila extraída de {element}) son la misma regla? Opciones: (A) una sola regla, "
                    f"rige la redacción de {old_id} ({new_id} queda reemplazada); (B) una sola regla, rige la redacción de {new_id} "
                    f"({element}; {old_id} queda reemplazada); (C) dos reglas distintas, se conservan las dos.")
    else:
        description = (f"{old_id} (the answer to {key}) and {new_id} (the row extracted from {element}) look like the same rule. "
                       f"{_cite(old)}; {_cite(new)}. Until you answer, both rules are held pending and neither builds a story.")
        question = (f"Are {old_id} (gap answer) and {new_id} (the extraction row {element}) the same rule? Options: (A) one rule, keep "
                    f"{old_id}'s wording ({new_id} is replaced); (B) one rule, keep {new_id}'s wording ({element}; {old_id} is "
                    f"replaced); (C) two different rules, keep both.")
    return {
        "id": coverage_gap_id(KIND_OVERLAP, key, [old], [new]), "lens": lens or "product", "severity": "high", "status": "OPEN",
        "description": description, "question": question + either_form(language), "evidence_mention": f"{old_id} // {new_id}",
        "origin": "coverage", "resolution_note": "",
    }


def _restored_gap(key: str, old: dict[str, str], new: dict[str, str], language: str, lens: str) -> dict[str, str]:
    old_id, new_id = old["id"], new["id"]
    if language == "es":
        description = (f"{old_id} se escribió de nuevo: decía lo mismo, palabra por palabra, que la regla que tu respuesta reemplazó, y no debe "
                       f"perderse. Ahora convive con {new_id}, que la reemplazó. {_cite(old)}; {_cite(new)}. Mientras no respondas, las dos "
                       f"reglas quedan pendientes y ninguna arma historias.")
        question = (f"¿{old_id} (decisión reescrita) y {new_id} (la regla que reemplazó a su gemela) son la misma regla? Opciones: (A) una sola "
                    f"regla, rige la redacción de {old_id} ({new_id} queda reemplazada); (B) una sola regla, rige la redacción de {new_id} "
                    f"({old_id} queda reemplazada); (C) dos reglas distintas, se conservan las dos.")
    else:
        description = (f"{old_id} was written back: it said the same, word for word, as the rule your answer replaced, and must not be lost. "
                       f"It now sits next to {new_id}, which replaced that rule. {_cite(old)}; {_cite(new)}. Until you answer, both rules "
                       f"are held pending and neither builds a story.")
        question = (f"Are {old_id} (the decision written back) and {new_id} (the rule that replaced its twin) the same rule? Options: (A) one "
                    f"rule, keep {old_id}'s wording ({new_id} is replaced); (B) one rule, keep {new_id}'s wording ({old_id} is replaced); "
                    f"(C) two different rules, keep both.")
    return {
        "id": coverage_gap_id(KIND_OVERLAP, key, [old], [new]), "lens": lens or "product", "severity": "high", "status": "OPEN",
        "description": description, "question": question + either_form(language), "evidence_mention": f"{old_id} // {new_id}",
        "origin": "coverage", "resolution_note": "",
    }


def new_entry(kind: str, key: str, old: list[dict[str, str]], new: list[dict[str, str]]) -> dict[str, Any]:
    """What the sink stores for an open question, so the answer can be applied (and undone) later."""
    return {"kind": kind, "key": key, "old": old, "new": new, "status": "open", "option": "", "replaces": {}, "kept": []}


def choose(entry: dict[str, Any], option: str) -> dict[str, Any]:
    """The entry after answer `A` (replace what the new one covers) or `B` (complement, replace nothing)."""
    option = option.strip().upper()
    if entry.get("kind") == KIND_OVERLAP:
        return _choose_overlap(entry, option)
    if option not in ("A", "B"):
        return entry
    retires = draft_retirements(entry)
    if option == "A":
        if not entry["new"]:  # the new answer has no rule at all: replacing means retiring every old one
            return {**entry, "status": "closed", "option": "A", "replaces": {o["id"]: "" for o in entry["old"]}, "kept": [],
                    **retires}
        replaces, uncovered = match_by_text(entry["old"], entry["new"])
        return {**entry, "status": "closed", "option": "A", "replaces": replaces, "kept": [o["id"] for o in uncovered], **retires}
    # H29-02 fix round 1: B keeps everything, the drafts too (a flip from A drops the retirements A recorded)
    kept = {key: value for key, value in entry.items() if key != "retires"}
    return {**kept, "status": "closed", "option": "B", "replaces": {}, "kept": [o["id"] for o in entry["old"]]}


def _choose_overlap(entry: dict[str, Any], option: str) -> dict[str, Any]:
    """H29-07: the answer to an overlap question. `old` is the gap-answer rule, `new` the extraction row (one each).

    A: one rule, the gap answer's wording stays and the extraction row is replaced by it; B: one rule, the extraction row's
    wording stays and the gap rule is replaced by it; C: two different rules, both stay in force."""
    if option not in ("A", "B", "C") or len(entry.get("old", [])) != 1 or len(entry.get("new", [])) != 1:
        return entry
    gap_rule, extraction = entry["old"][0]["id"], entry["new"][0]["id"]
    replaces = {"A": {extraction: gap_rule}, "B": {gap_rule: extraction}, "C": {}}[option]
    kept = {"A": [gap_rule], "B": [extraction], "C": [gap_rule, extraction]}[option]
    return {**entry, "status": "closed", "option": option, "replaces": replaces, "kept": kept}


def draft_retirements(entry: dict[str, Any]) -> dict[str, dict[str, str]]:
    """IMP-449 (early review I-2): the drafts a P3 refresh set aside, retired by A; kept by B: `{"retires": {draft: new}}`.

    H29-02 fix round 1 (owner ruling): B means "keep everything", so a BA who answers one rule at a time and then picks B
    loses nothing; only `choose(entry, "A")` carries these retirements.

    A draft is the undecided answer the newest one stands in for; it never takes part in the A match. Each draft points at
    the newest rule it repeats or adjusts (by statement text), or at nothing (`""`) when the newest answer dropped it.
    Empty (no key at all) when the question was never refreshed, so a 0.44.0 entry keeps its shape."""
    drafts = [d for d in entry.get("drafts", []) if isinstance(d, dict) and "id" in d]
    if not drafts:
        return {}
    matched, _ = match_by_text(drafts, entry["new"])
    return {"retires": {str(d["id"]): matched.get(d["id"], "") for d in drafts}}


def in_force_rows(rows: list[dict[str, Any]], gap_id: str, exclude_record: str, *, stamped: set[str], explicit: dict[str, str],
                  asked: set[str], held: set[str]) -> list[list[dict[str, str]]]:
    """IMP-449 (H28-13): the EARS rows of `gap_id` still in force, grouped by record in order of arrival, without `exclude_record`.

    In force = not replaced (`replaced_ears_rows` with `stamped`, `explicit` and `asked`, plus a rule answer A retired with no
    new rule) and not `held` (the new rows of a question still open). A record left with no row is dropped."""
    from .compilers.specs import _EARS_SOURCE_RE, replaced_ears_rows

    gone = set(replaced_ears_rows(rows, stamped, explicit, asked)) | set(explicit) | held
    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        found = _EARS_SOURCE_RE.match(str(row.get("source", "")).strip())
        if found and found.group(1) == gap_id and found.group(2) != exclude_record and str(row["id"]) not in gone:
            groups.setdefault(found.group(2), []).append({"id": str(row["id"]), "statement": str(row.get("statement", ""))})
    return [group for group in groups.values() if group]


def flat_statement(text: str) -> str:
    """A rule statement compared as text: whitespace collapsed, lower case, no trailing period (an identical repeat)."""
    return " ".join(str(text).split()).lower().rstrip(".;")


def needs_question(in_force: list[list[dict[str, str]]], new: list[dict[str, str]]) -> bool:
    """H29-02 (0.52.0, SC-02): ask whenever rules are in force and the new answer is not an identical repeat of them.

    Fewer rules, the same count or more: a re-answer is never paired by position, so the BA says whether it replaces (A, by
    text: `match_by_text`) or complements (B). An identical repeat (the same statements, normalized) changes nothing; with no
    rule in force there is nothing to ask. Replaces P1 (2026-11-30: more than one record or fewer rules) and the 0.44.0 rule
    (same or more paired by position)."""
    old = [item for group in in_force for item in group]
    if not old:
        return False
    return sorted(flat_statement(i["statement"]) for i in new) != sorted(flat_statement(o["statement"]) for o in old)


def removal_targets(text: str, rules: list[dict[str, str]]) -> set[str]:
    """0.52.0 release review I-2 (owner rule): the ids of `rules` that a `Delta: REMOVED` row (its statement) or a prose
    `Delta: REMOVED` answer (its text) names; pure.

    `Delta: REMOVED` skips the "replace or complement?" question only for the earlier rules it names: by id (whole id,
    `REQ-EARS-001` never matches `REQ-EARS-0011`) or by quoting the rule's text (the same statement, normalized, or a text
    of at least `RETIRE_QUOTE_MIN` characters that contains, or is contained in, exactly one rule's statement). A REMOVED
    row that names nothing is compared like any other row (`needs_question`), so it asks."""
    found = {str(r["id"]) for r in rules if re.search(rf"(?<![\w-]){re.escape(str(r['id']))}(?![\w-])", str(text))}
    quote = flat_statement(text)
    same = [str(r["id"]) for r in rules if flat_statement(r.get("statement", "")) == quote]
    if same:
        return found | set(same)
    if len(quote) >= RETIRE_QUOTE_MIN:
        fits = [str(r["id"]) for r in rules
                if (stated := flat_statement(r.get("statement", ""))) and (quote in stated or stated in quote)]
        if len(fits) == 1:
            found.add(fits[0])
    return found


def split_removals(rules: list[dict[str, str]], removed: list[str]) -> tuple[list[dict[str, str]], set[str], set[int]]:
    """0.52.0 release review I-2: `(rules left to compare, ids the REMOVED texts name, indexes of the texts that name one)`.

    `removed` are the statements of the `Delta: REMOVED` rows (or the text of a prose REMOVED answer). A text that names an
    earlier rule takes that rule out of the comparison and is not compared itself; the rest is compared with
    `needs_question` as usual."""
    named: set[str] = set()
    linked: set[int] = set()
    for index, text in enumerate(removed):
        targets = removal_targets(text, rules)
        if targets:
            named |= targets
            linked.add(index)
    return [r for r in rules if str(r["id"]) not in named], named, linked


def coverage_note(language: str, letters: tuple[str, ...] = ("A", "B")) -> str:
    """The finding for a `GAP-COV-` confirmed without a valid letter (the rule of `GAP-CHQ-`: it stays ANSWERED)."""
    if "C" in letters:  # H29-07: an overlap question
        if language == "es":
            return ("elegí «Opción: A» (una regla, rige la redacción del gap), «Opción: B» (una regla, rige la de la extracción) "
                    "u «Opción: C» (dos reglas distintas, se conservan las dos)")
        return ("say \"Option: A\" (one rule, the gap answer's wording), \"Option: B\" (one rule, the extraction row's wording) "
                "or \"Option: C\" (two different rules, keep both)")
    if language == "es":
        return "elegí «Opción: A» (reemplaza lo que cubre) o «Opción: B» (complementa)"
    return "say \"Option: A\" (it replaces what it covers) or \"Option: B\" (it complements)"


def omission_gap(key: str, old: list[dict[str, str]], cause: str, cause_ref: str, language: str, lens: str = "product") -> dict[str, str]:
    """IMP-450 (2b): the question when a document left out every rule in force of `key` (the shape of `coverage_gap`).

    `cause` is `replaced_document` (`/ingest --replace`: `cause_ref` is the new file) or `superseded_source`
    (`/sources --superseded-by`: `cause_ref` is the new source id). The id is `coverage_gap_id(KIND_DOCUMENT, key, old, [])`:
    it depends on the key and the rules, never on the cause or the language. `choose(entry, "A")` with `new == []` retires
    every rule; B keeps them all."""
    old_ids = ", ".join(o["id"] for o in old)
    cited = "; ".join(_cite(o) for o in old)
    if language == "es":
        what = (f"{cause_ref} es la versión nueva de la fuente y ya no responde {key}" if cause == "superseded_source"
                else f"{cause_ref} reemplaza el documento y ya no menciona lo que decidió {key}")
        description = (f"{what}: las reglas vigentes son {len(old)} ({old_ids}). Deja afuera: {cited}. "
                       "Mientras no respondas, nada de lo anterior se marca reemplazado.")
        question = (f"¿El documento nuevo reemplaza o complementa lo decidido? Opciones: (A) reemplaza: las reglas que ya no menciona "
                    f"se retiran ({old_ids}); (B) complementa: siguen vigentes.")
    else:
        what = (f"{cause_ref} is the new version of the source and no longer answers {key}" if cause == "superseded_source"
                else f"{cause_ref} replaces the document and no longer mentions what {key} decided")
        description = (f"{what}: the rules in force are {len(old)} ({old_ids}). It leaves out: {cited}. "
                       "Until you answer, nothing earlier is marked replaced.")
        question = (f"Does the new document replace or complement what was decided? Options: (A) it replaces: the rules it no longer "
                    f"mentions are retired ({old_ids}); (B) it complements: they stay in force.")
    return {
        "id": coverage_gap_id(KIND_DOCUMENT, key, old, []), "lens": lens or "product", "severity": "medium", "status": "OPEN",
        "description": description, "question": question + either_form(language), "evidence_mention": f"{old_ids} // ",
        "origin": "coverage", "resolution_note": "",
    }


def _flat_lower(text: str) -> str:
    return " ".join(str(text).split()).lower().rstrip(".")


def explicit_retirements(text: str, rules: list[dict[str, str]]) -> set[str]:
    """IMP-450 (P2, 2026-12-04): the ids of `rules` that `text` retires explicitly; pure.

    A rule is retired only on a line that carries the marker `Delta: REMOVED` (the closed vocabulary the changes use) AND,
    on that same line, the rule's id (whole id, `REQ-EARS-001` never matches `REQ-EARS-0011`) or a quoted text («...»,
    "...") of at least `RETIRE_QUOTE_MIN` characters that fits exactly one rule's statement. A phrase like "no longer
    applies" without the marker retires nothing, and an id or quote that names no rule of `rules` is ignored: never inferred."""
    by_id = {str(r["id"]): r for r in rules}
    retired: set[str] = set()
    for line in str(text).splitlines():
        if not _REMOVED_MARK.search(line):
            continue
        for rule_id in by_id:
            if re.search(rf"(?<![\w-]){re.escape(rule_id)}(?![\w-])", line):
                retired.add(rule_id)
        for found in _QUOTED.finditer(line):
            quote = _flat_lower(next(g for g in found.groups() if g is not None))
            if len(quote) < RETIRE_QUOTE_MIN:
                continue
            fits = [rule_id for rule_id, rule in by_id.items() if quote in _flat_lower(rule.get("statement", ""))]
            if len(fits) == 1:
                retired.add(fits[0])
    return retired


def _question_rule_ids(row: dict[str, str]) -> set[str]:
    """The rule ids a `GAP-COV-` row names in its evidence (`old ids // new ids`, as `coverage_gap` and `omission_gap` write it)."""
    evidence = str(row.get("evidence_mention", ""))
    if "//" not in evidence:
        return set()
    return {part.strip().strip("`") for side in evidence.split("//") for part in side.split(",") if part.strip().strip("`")}


def carry_question_rows(previous: list[dict[str, str]], current: list[dict[str, str]], retired: set[str], language: str) -> list[dict[str, str]]:
    """IMP-450 (I-3 of 0.44.0): the rows of a regenerated gaps.md that keep the questions no detection produces again.

    `current` (the new detection, without its `NONE` row when something is carried) plus every row of `previous` whose id
    starts with `SURVIVING_PREFIXES`, with its status and answer. A `GAP-COV-` row whose rules (the old and new ids of its
    evidence) are all in `retired` is carried CLOSED with a "retired" note. Pure: the input rows are not changed."""
    carried: list[dict[str, str]] = []
    for row in previous:
        gap_id = str(row.get("id", "")).strip("`")
        if not gap_id.startswith(SURVIVING_PREFIXES):
            continue
        row = dict(row)
        ids = _question_rule_ids(row) if gap_id.startswith(PREFIX) else set()
        if ids and ids <= set(retired) and str(row.get("status", "")).strip("`").upper() != "CLOSED":
            row.update(status="CLOSED", resolution_note=("retirada: el documento nuevo retira explícitamente sus reglas" if language == "es"
                                                         else "retired: the new document explicitly retires its rules"))
        carried.append(row)
    if not carried:
        return [dict(row) for row in current]
    taken = {str(row["id"]).strip("`") for row in carried}
    kept = [dict(row) for row in current if str(row.get("id", "")).strip("`") not in taken | {"NONE"}]
    return [*kept, *carried]


def rules_by_record(rows: list[dict[str, Any]], records: set[str]) -> dict[str, list[dict[str, str]]]:
    """IMP-450 (2b): {gap id: [EARS rows whose Source record is in `records`]}, in order (the grouping of `_record_groups`)."""
    from .compilers.specs import _EARS_SOURCE_RE

    found: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        match = _EARS_SOURCE_RE.match(str(row.get("source", "")).strip())
        if match and match.group(2) in records:
            found.setdefault(match.group(1), []).append({"id": str(row["id"]), "statement": str(row.get("statement", ""))})
    return found


# --- project sink --------------------------------------------------------------------------------------------------


def questions(project_id: str) -> dict[str, dict[str, Any]]:
    from .workspace import read_state

    stored = read_state(project_id, {}).get(STATE_KEY, {})
    return {str(k): v for k, v in stored.items() if isinstance(v, dict)} if isinstance(stored, dict) else {}


def snapshot(project_id: str) -> dict[str, Any]:
    """The `new` rows of every stored question (what `opened_since` compares)."""
    return {gap_id: entry.get("new") for gap_id, entry in questions(project_id).items()}


def opened_since(project_id: str, before: dict[str, Any]) -> list[str]:
    """The questions opened since `before`, and (0.52.0, final review M-5) the open ones a re-answer refreshed (`_refresh_open`
    gave them newer rows): `/resolve-gaps` and `/sync` list both, as the change side does."""
    return sorted(gap_id for gap_id, entry in questions(project_id).items()
                  if gap_id not in before or (entry.get("status") == "open" and entry.get("new") != before[gap_id]))


def previous_record_rows(rows: list[dict[str, str]], gap_id: str, record_id: str) -> list[dict[str, str]]:
    """The EARS rows of the latest earlier record that answered `gap_id` (the unit `replaced_ears_rows` compares)."""
    from .compilers.specs import _EARS_SOURCE_RE

    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        found = _EARS_SOURCE_RE.match(str(row.get("source", "")).strip())
        if found and found.group(1) == gap_id and found.group(2) != record_id:
            groups.setdefault(found.group(2), []).append({"id": str(row["id"]), "statement": str(row["statement"])})
    return list(groups.values())[-1] if groups else []


def open_question_naming(project_id: str, gap_id: str, rule_ids: set[str], kinds: frozenset[str] = RULE_KINDS) -> str:
    """IMP-450 (final review I-1): the open retire-or-keep question (of `kinds`, with no new rule: a prose re-answer or an
    omission) of `gap_id` that already names every rule in `rule_ids`, or ''. A second question about the same rules is never
    opened: whichever order the prose re-answer and the new version of a source arrive in, the BA answers one question. A
    question about a re-answer WITH rules asks something else (which rules the new ones replace) and is not reused."""
    for question_id, entry in questions(project_id).items():
        if entry.get("kind") not in kinds or entry.get("status") != "open" or entry.get("key") != gap_id or entry.get("new"):
            continue
        named = {str(i["id"]) for i in entry.get("old", []) if isinstance(i, dict) and "id" in i}
        if rule_ids and set(rule_ids) <= named:
            return question_id
    return ""


def asked_rows(project_id: str) -> set[str]:
    """IMP-449: the ids of the `new` rows (and the refresh `drafts`) of every rules question, in any state: never paired by position."""
    return {str(item["id"]) for entry in questions(project_id).values() if entry.get("kind") in RULE_KINDS
            for item in [*entry.get("new", []), *entry.get("drafts", [])] if isinstance(item, dict) and "id" in item}


def _open_rules(found: dict[str, dict[str, Any]], gap_id: str | None = None, *, refreshable: bool = False) -> list[str]:
    """The open rules questions (of `gap_id`). `refreshable` leaves out a legacy question (early review M-4): its `old` rows
    are the ones `/backlog` may restore (`legacy_old_rows`), so a re-answer never adds a draft to it."""
    return [i for i, e in found.items() if e.get("kind") == KIND_RULES and e.get("status") == "open"
            and (gap_id is None or e.get("key") == gap_id) and not (refreshable and e.get("legacy"))]


def pending_rules(project_id: str) -> dict[str, str]:
    """0.52.0 release review I-1 (owner ruling): {rule: GAP-COV id} of the rules an open replace-or-complement question holds.

    Its `old` rows (the rules in force the re-answer revises), its `new` rows (the re-answer) and its `drafts`: none of them
    is confirmed until the BA answers A or B. `/specs` lists them as "Pending decision (GAP-COV-x)" in specs.md, the PRD and
    the epics, marks their units `pending_decision`, and `/health` names the question (`coverage_question_findings`), so the
    DIRTY gate stops `/backlog` from building stories from them. A rule two open questions hold takes the first id."""
    found = questions(project_id)
    held: dict[str, str] = {}
    for gap_id in sorted(_open_rules(found)):
        entry = found[gap_id]
        for item in [*entry.get("old", []), *entry.get("new", []), *entry.get("drafts", [])]:
            if isinstance(item, dict) and "id" in item:
                held.setdefault(str(item["id"]), gap_id)
    for gap_id in sorted(i for i, e in found.items() if e.get("kind") == KIND_OVERLAP and e.get("status") == "open"):
        for item in [*found[gap_id].get("old", []), *found[gap_id].get("new", [])]:  # H29-07: both rules of an open overlap pair
            if isinstance(item, dict) and "id" in item:
                held.setdefault(str(item["id"]), gap_id)
    return held


def rules_in_force(project_id: str, gap_id: str, rows: list[dict[str, Any]], exclude_record: str) -> list[list[dict[str, str]]]:
    """IMP-449 (H28-13): `in_force_rows` with the project's state (stamped rows, answers A, asked rows, open questions)."""
    from .workspace import read_state

    found = questions(project_id)
    held = {str(item["id"]) for i in _open_rules(found) for item in [*found[i].get("new", []), *found[i].get("drafts", [])]}
    return in_force_rows(rows, gap_id, exclude_record, stamped={str(x) for x in read_state(project_id, {}).get("ears_after_backlog", [])},
                         explicit=explicit_replacements(project_id), asked=asked_rows(project_id), held=held)


def screen_rows(project_id: str, rows_before: list[dict[str, str]], per_gap: dict[str, dict[str, Any]], record_id: str,
                language: str) -> set[str]:
    """Open a question for each gap the new rows do not simply follow; return the new ids to hold back.

    IMP-449 (H28-13): the new rows are compared with EVERY rule in force of the question (`rules_in_force`: the latest answer
    plus the rules a coverage answer kept), not only with the previous record. H29-02 (0.52.0): the question opens whenever
    rules are in force and the new answer is not an identical repeat (`needs_question`), before and after the first project
    backlog; nothing is paired by position. P3: a gap answered again while its question is open refreshes that question
    (`_refresh_open`) instead of opening a second one. The rows held back are not stamped (`ears_after_backlog`): they
    replace nothing until the answer says so."""
    from .gaps import open_project_gap

    held: set[str] = set()
    found = questions(project_id)
    for gap_id, info in per_gap.items():
        new = info["new"]
        if _open_rules(found, gap_id, refreshable=True):
            if not new:  # final review C-2: a prose answer has no rule to stand in for the pending one: nothing to refresh
                continue
            _refresh_open(project_id, found, gap_id, new, language, str(info.get("lens", "")))
            held.update(item["id"] for item in new)
            continue
        in_force = rules_in_force(project_id, gap_id, rows_before, record_id)
        if not needs_question(in_force, new):
            continue
        old = [item for group in in_force for item in group]
        row = coverage_gap(KIND_RULES, gap_id, old, new, language, str(info.get("lens", "")))
        held.update(item["id"] for item in new)
        found.setdefault(row["id"], new_entry(KIND_RULES, gap_id, old, new))
        open_project_gap(project_id, row, language)
    _save(project_id, found)
    for gap_id, info in per_gap.items():  # final review M-2: an omission question the new rules cover has nothing left to ask
        release_project_moot(project_id, covered_omissions(project_id, gap_id, info["new"]), "covered", language)
    return held


_EXT_SOURCE = re.compile(r"^`?EXT:([^`\s/]+)`?")
_SPECULATIVE_TAIL = re.compile(r"/\s*`?a_confirmar`?\s*$")  # IMP-412: the request left the element to confirm


def _rules_by_origin(project_id: str, rows: list[dict[str, Any]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """H29-07: `(gap-answer rules, extraction rows)` of `rows` still in force (not replaced, retired or held by a question).

    A gap-answer rule has the source `GAP-X / EVT-n`; an extraction row `EXT:<element> / <cite>`."""
    from .compilers.specs import _EARS_SOURCE_RE, rules_out_of_force

    out = rules_out_of_force(project_id, rows, reconcile=False)
    overlaps = {i for i, e in questions(project_id).items() if e.get("kind") == KIND_OVERLAP}
    out = {rule: why for rule, why in out.items() if not (why.get("pending") and why["pending"] in overlaps)}  # pairs ask on their own
    from_gap: list[dict[str, str]] = []
    from_extraction: list[dict[str, str]] = []
    for row in rows:
        rule_id = str(row.get("id", ""))
        if rule_id in out or not str(row.get("statement", "")).strip():
            continue
        item = {"id": rule_id, "statement": str(row.get("statement", ""))}
        source = str(row.get("source", "")).strip()
        by_gap, by_element = _EARS_SOURCE_RE.match(source), _EXT_SOURCE.match(source)
        if by_gap:
            from_gap.append({**item, "gap": by_gap.group(1)})
        elif by_element:
            from_extraction.append({**item, "element": by_element.group(1), "speculative": bool(_SPECULATIVE_TAIL.search(source))})
    return from_gap, from_extraction


def _requirement_rows(project_id: str) -> list[dict[str, Any]]:
    from .core.paths import workspace_path
    from .generation import parse_ears_requirements

    path = layout.artifact_path(workspace_path(project_id), "requirements")
    return parse_ears_requirements(path.read_text(encoding="utf-8")) if path.exists() else []


def already_extracted(project_id: str, candidates: list[tuple[dict[str, str], str, str]],
                      rows: list[dict[str, Any]] | None = None, record_id: str = "") -> tuple[list[tuple[dict[str, str], str, str]], list[dict[str, str]]]:
    """H29-07: the gap-answer candidates `(gap, statement, pattern)` minus those word for word (normalized) an extraction row in
    force: the same rule is not written twice. Returns `(kept, [{"rule": extraction row id, "gap": gap id}])`.

    Final fix wave: the dropped answer is remembered (`rule_twins`) and written back if the surviving row leaves the table or
    goes out of force. A row the request left to confirm (`a_confirmar`) never stands for a confirmed answer: the answer is written."""
    from . import rule_twins

    _gap_rules, extracted = _rules_by_origin(project_id, rows if rows is not None else _requirement_rows(project_id))
    by_text = {flat_statement(r["statement"]): r["id"] for r in extracted if not r.get("speculative")}
    kept, decided = [], []
    for gap, statement, pattern in candidates:
        same = by_text.get(flat_statement(statement))
        if same:
            gap_id = str(gap["id"]).strip("`")
            decided.append({"rule": same, "gap": gap_id})
            rule_twins.record(project_id, {"kind": rule_twins.GAP_TWIN, "survivor": same, "gap": gap_id, "record": record_id,
                                           "statement": statement, "pattern": pattern})
        else:
            kept.append((gap, statement, pattern))
    return kept, decided


def already_answered(project_id: str, statements: list[dict[str, Any]], element: str, cite: str = "",
                     speculative: bool = False) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """H29-07: the extraction `statements` (dicts with `text`) of `element` minus those word for word (normalized) a gap-answer rule
    in force: the same rule is not written twice. Returns `(kept, [{"element": ..., "rule": gap-answer rule id}])`.

    Final fix wave: the dropped statement is remembered (`rule_twins`) for write-back when the gap rule leaves force. An
    extraction the request left to confirm (`speculative`) is never dropped: it is written and the overlap screen asks."""
    from . import rule_twins

    if speculative:
        return list(statements), []
    answered, _extracted = _rules_by_origin(project_id, _requirement_rows(project_id))
    by_text = {flat_statement(r["statement"]): r["id"] for r in answered}
    kept, decided = [], []
    for entry in statements:
        same = by_text.get(flat_statement(entry["text"]))
        if same:
            decided.append({"element": element, "rule": same})
            rule_twins.record(project_id, {"kind": rule_twins.EXTRACTION_TWIN, "survivor": same, "element": element,
                                           "statement": entry["text"], "cite": cite})
        else:
            kept.append(entry)
    return kept, decided


def screen_overlap(project_id: str, language: str) -> list[str]:
    """H29-07 (0.54.0, SC-04): open one `GAP-COV-*` question (`kind: overlap`) per gap-answer rule and extraction row that look
    like the same rule; returns the ids opened.

    Text similarity only FINDS the candidate (`match_by_text`, one to one, best first, never by position); the BA decides with
    A, B or C. A rule already in a pair (any state) is never paired again, so running this twice opens nothing new. Both
    rules of an open pair are held pending (`pending_rules`). A rule out of force, held by another question or word for word
    the same as the other (the same rule: nothing to ask) is left alone. An open pair whose rule left the table (a rejected
    or corrected extraction row) closes as moot."""
    from .gaps import open_project_gap

    from . import rule_twins

    written_back = rule_twins.restore(project_id)  # final fix wave: a twin whose survivor left the table or went out of force comes back first
    replacers = {str(v["by"]) for v in answered_rules(project_id).values() if v["by"]}
    stale = [i for i, e in questions(project_id).items() if e.get("kind") == KIND_OVERLAP and e.get("status") == "open" and e.get("restored")
             and str(next((n.get("id") for n in e.get("new", []) if isinstance(n, dict)), "")) not in replacers]
    if stale:  # review I-1: an answer was undone, so its survivor is back in force and the restored question asks about nothing
        release_project_moot(project_id, stale, "survivor_back", language)
    rows = _requirement_rows(project_id)
    found = questions(project_id)
    known = {str(r.get("id", "")) for r in rows}
    gone = [i for i, e in found.items() if e.get("kind") == KIND_OVERLAP and e.get("status") == "open"
            and any(str(item.get("id")) not in known for item in [*e.get("old", []), *e.get("new", [])])]
    from_gap, from_extraction = _rules_by_origin(project_id, rows)
    opened: list[str] = []
    absorbed: set[str] = set()
    # owner rule: every pair above the threshold is asked (no silent keep-both for a second similar row), each with its own
    # deterministic id; a pair already asked (any state) is skipped, so a re-run opens nothing
    pairs = sorted(((old, new) for old in from_gap for new in from_extraction
                    if _similarity(old["statement"], new["statement"]) >= MATCH_THRESHOLD),
                   key=lambda pair: (pair[0]["id"], pair[1]["id"]))
    for old, new in pairs:
        pair_old, pair_new = {"id": old["id"], "statement": old["statement"]}, {"id": new["id"], "statement": new["statement"]}
        row = overlap_gap(old["gap"], pair_old, pair_new, new["element"], language)
        if flat_statement(old["statement"]) == flat_statement(new["statement"]) and not new.get("speculative"):
            # the same rule: nothing to ask (a row the request left to confirm is asked even then). Review I-1: but two rows of
            # it in force are never left side by side: the newer is taken out as a twin of the older, like at write time
            if found.get(row["id"], {}).get("status") not in (None, "moot") or old["id"] in absorbed or new["id"] in absorbed:
                continue  # the BA already decided this very pair (C), or a row of it is gone
            by_id = {str(r.get("id", "")): r for r in rows}
            older, newer = sorted((old["id"], new["id"]), key=lambda rid: int(re.sub(r"\D", "", rid) or 0))
            if rule_twins.absorb(project_id, by_id[older], by_id[newer]):
                absorbed.add(newer)
            continue
        if found.get(row["id"], {}).get("status") not in (None, "moot"):
            continue
        found[row["id"]] = {**new_entry(KIND_OVERLAP, old["gap"], [pair_old], [pair_new]), "element": new["element"]}
        opened.append(row["id"])
    by_id = {str(r.get("id", "")): r for r in _requirement_rows(project_id)}
    for item in written_back:  # a twin written back after its survivor was replaced is asked against the rule that replaced it
        twin, replacer = by_id.get(item["twin"]), by_id.get(item["replacer"])
        if not twin or not replacer or not str(twin.get("statement", "")).strip():
            continue
        pair_old, pair_new = ({"id": str(r["id"]), "statement": str(r["statement"])} for r in (twin, replacer))
        row = overlap_gap(item["key"], pair_old, pair_new, "", language, restored=True)
        if found.get(row["id"], {}).get("status") not in (None, "moot"):
            continue
        found[row["id"]] = {**new_entry(KIND_OVERLAP, item["key"], [pair_old], [pair_new]), "element": "", "restored": True}
        opened.append(row["id"])
    _save(project_id, found)
    for gap_id in opened:
        open_project_gap(project_id, overlap_gap(found[gap_id]["key"], found[gap_id]["old"][0], found[gap_id]["new"][0],
                                                 found[gap_id]["element"], language, restored=bool(found[gap_id].get("restored"))), language)
    if gone:
        release_project_moot(project_id, gone, "row_gone", language)
    return opened


def _refresh_open(project_id: str, found: dict[str, dict[str, Any]], gap_id: str, new: list[dict[str, str]], language: str,
                  lens: str) -> None:
    """P3: the open question of `gap_id` now asks about the newest answer; the pending answer it held becomes a draft.

    Early review I-2 (option a): the draft was never decided and the newest answer stands in for it, so it is taken out of
    the match (A pairs the newest rules with the rules in force they revise, never with a near copy of themselves). It is
    not dropped in silence either: its ids stay in the entry (`drafts`), are never paired by position (`asked_rows`) and are
    retired by A; kept by B (`draft_retirements`). Same id, its row in gaps.md rewritten (the change side's
    `refresh_pending` pattern)."""
    from .core.io import write_text
    from .gaps import parse_gap_rows, render_gaps
    from .series_scope import series_scope

    path = series_scope(project_id).gaps_path
    rows = [r for r in parse_gap_rows(path.read_text(encoding="utf-8")) if r.get("id") != "NONE"] if path.exists() else []
    for gap in _open_rules(found, gap_id, refreshable=True):
        entry = found[gap]
        fresh_ids = {str(item["id"]) for item in new}
        seen = {str(item["id"]) for item in entry.get("drafts", [])} | fresh_ids
        drafts = [*entry.get("drafts", []), *[item for item in entry["new"] if str(item["id"]) not in seen]]
        found[gap] = {**entry, "new": new, "drafts": [d for d in drafts if str(d["id"]) not in fresh_ids]}
        rewrite_row(rows, gap, coverage_gap(KIND_RULES, gap_id, entry["old"], new, language, lens, found[gap]["drafts"]))
    if rows:
        req_id = rows[0].get("parent", "REQ-001").strip("`")
        write_text(path, render_gaps(project_id, rows, req_id, language))


def rewrite_row(rows: list[dict[str, Any]], gap_id: str, fresh: dict[str, str]) -> bool:
    """The row `gap_id` of a gaps table takes the text of a re-rendered question (`coverage_gap`); its id, status and lens
    stay. The one place a refreshed question's row is rewritten, project side (`_refresh_open`) and change side
    (`refresh_change_row`). True when the row was there."""
    for row in rows:
        if str(row.get("id", "")).strip("`") == gap_id:
            row.update(description=fresh["description"], question=fresh["question"], evidence_mention=fresh["evidence_mention"])
            return True
    return False


def _save(project_id: str, found: dict[str, dict[str, Any]]) -> None:
    from .workspace import update_state

    if found != questions(project_id):
        update_state(project_id, **{STATE_KEY: found})


def open_omission(project_id: str, key: str, old: list[dict[str, str]], cause: str, cause_ref: str, language: str, lens: str = "",
                  elements: list[str] | None = None) -> str:
    """IMP-450 (2b): open the project's question "a document left out the rules in force of `key`"; returns its id.

    Stores `new_entry(KIND_DOCUMENT, key, old, [])` (plus `cause` and `cause_ref`) in `coverage_questions` and opens the row
    with `open_project_gap`. Idempotent by id: a question already stored (open or answered) is neither reset nor reopened.
    `elements` (final review M-2): the labels of the Requirement Units the document left out, so a later replace that has them
    again releases the question (`release_project_moot`); a moot question is asked again when they go missing again."""
    from .gaps import open_project_gap

    row = omission_gap(key, old, cause, cause_ref, language, lens)
    found = questions(project_id)
    if row["id"] in found and found[row["id"]].get("status") != "moot":  # final review M-2: a moot one asks again
        return row["id"]
    found[row["id"]] = {**new_entry(KIND_DOCUMENT, key, old, []), "cause": cause, "cause_ref": cause_ref,
                        **({"elements": list(elements)} if elements else {})}
    _save(project_id, found)
    open_project_gap(project_id, row, language)
    return row["id"]


MOOT_NOTE = {"es": "ya no hace falta: {why}", "en": "no longer needed: {why}"}
MOOT_WHY = {
    "element_back": {"es": "el documento vuelve a mencionar lo que decidieron sus reglas",
                     "en": "the document mentions again what its rules decided"},
    "covered": {"es": "la respuesta nueva cubre las reglas anteriores", "en": "the new answer covers the earlier rules"},
    "survivor_back": {"es": "la regla que la reemplazaba volvió a estar vigente junto a la original",
                      "en": "the rule it was asked against no longer replaces its twin: the original is back in force"},
    "row_gone": {"es": "una de las dos reglas ya no está en los requisitos", "en": "one of the two rules is no longer in the requirements"},
}


def release_project_moot(project_id: str, moot: list[str], why: str, language: str) -> list[str]:
    """IMP-450 (final review M-2): open omission questions with nothing left to ask close as `moot` (state) and CLOSED with the
    note of `release_moot` (gaps.md): the element came back, or the gap was answered again with rules that cover them.
    Answered questions are never touched. Returns the ids closed."""
    from .core.io import write_text
    from .gaps import count_gaps, parse_gap_rows, readiness_stage_after_gap_change, render_gaps
    from .series_scope import series_scope
    from .workspace import update_state

    found = questions(project_id)
    closing = [i for i in moot if found.get(i, {}).get("status") == "open"]
    if not closing:
        return []
    for gap_id in closing:
        found[gap_id] = {**found[gap_id], "status": "moot"}
    _save(project_id, found)
    path = series_scope(project_id).gaps_path
    if path.exists():
        rows = [r for r in parse_gap_rows(path.read_text(encoding="utf-8")) if r.get("id") != "NONE"]
        note = MOOT_NOTE["es" if language == "es" else "en"].format(why=MOOT_WHY[why]["es" if language == "es" else "en"])
        for row in rows:
            if str(row.get("id", "")).strip("`") in closing and str(row.get("status", "")).strip("`").upper() != "CLOSED":
                row.update(status="CLOSED", resolution_note=note)
        req_id = rows[0].get("parent", "REQ-001").strip("`") if rows else "REQ-001"
        write_text(path, render_gaps(project_id, rows, req_id, language))
        counts = count_gaps(rows)
        update_state(project_id, gap_counts=counts, readiness_stage=readiness_stage_after_gap_change(project_id, counts))
    return closing


def covered_omissions(project_id: str, gap_id: str, new: list[dict[str, str]]) -> list[str]:
    """IMP-450 (final review M-2): the open omission questions (`KIND_DOCUMENT`) of `gap_id` whose every rule the new rows
    repeat or adjust (`match_by_text`, nothing uncovered): the new answer settled them."""
    if not new:
        return []
    return [i for i, e in questions(project_id).items() if e.get("kind") == KIND_DOCUMENT and e.get("status") == "open"
            and e.get("key") == gap_id and not e.get("explicit") and e.get("old") and not match_by_text(e["old"], new)[1]]


def retire_explicitly(project_id: str, key: str, rules: list[dict[str, str]], cause: str, cause_ref: str) -> str:
    """IMP-450 (P2): the rules of `key` a document retires explicitly (`explicit_retirements`), applied without asking.

    Recorded as a `KIND_DOCUMENT` entry already closed with A (`choose`: `replaces {rule: ""}`), so `explicit_replacements`,
    `rules_in_force` and `/specs` see them retired with no parallel path. No gaps.md row: nothing is asked. Same id as the
    question `open_omission` would open for the same rules; idempotent."""
    gap_id = coverage_gap_id(KIND_DOCUMENT, key, rules, [])
    found = questions(project_id)
    if found.get(gap_id, {}).get("option") == "A":
        return gap_id
    found[gap_id] = {**choose(new_entry(KIND_DOCUMENT, key, rules, []), "A"), "cause": cause, "cause_ref": cause_ref, "explicit": True}
    _save(project_id, found)
    return gap_id


def close_retired(project_id: str, retired: set[str]) -> list[str]:
    """IMP-450: the open questions (`RULE_KINDS`) whose rules (old and new) are all in `retired` close as `retired` in state.

    The state side of `carry_question_rows`, which closes their gaps.md rows; returns the ids closed."""
    found = questions(project_id)
    closed = [gap_id for gap_id, entry in found.items() if entry.get("kind") in RULE_KINDS and entry.get("status") == "open"
              and (ids := {str(i["id"]) for i in [*entry.get("old", []), *entry.get("new", [])] if isinstance(i, dict) and "id" in i})
              and ids <= set(retired)]
    for gap_id in closed:
        found[gap_id] = {**found[gap_id], "status": "retired"}
    _save(project_id, found)
    return closed


def _overlap_conflicts(found: dict[str, dict[str, Any]], gap_id: str, replaces: dict[str, str]) -> list[str]:
    """Final fix wave M-1: the other overlap questions (answered A or B) that `replaces` would clash with, by id.

    One rule can sit in several pairs. Two answers clash when a rule is replaced twice (two B on the same gap rule) or when a
    rule one answer replaces is the survivor, or a replaced rule, of another (A on one pair with B on another): the chain could
    leave a pair with no rule in force. The later answer is the one that stays open."""
    if not replaces:
        return []
    keys, values = set(replaces), set(replaces.values())
    clash: list[str] = []
    for other_id, other in found.items():
        if other_id == gap_id or other.get("kind") != KIND_OVERLAP or other.get("option") not in ("A", "B"):
            continue
        other_keys, other_values = set(other.get("replaces") or {}), set((other.get("replaces") or {}).values())
        if keys & (other_keys | other_values) or values & other_keys:
            clash.append(other_id)
    return sorted(clash)


def _conflict_note(option: str, clash: list[str], language: str, previous: str = "") -> str:
    ids = ", ".join(clash)
    if language == "es":
        base = (f"la opción {option} choca con la respuesta a {ids}: una regla no puede reemplazarse dos veces ni reemplazar a una "
                f"que ya fue reemplazada. Sigue abierta y no se retiró ninguna regla; respondé de nuevo de modo coherente con {ids}")
        return base + (f". Tu respuesta anterior ({previous}) sigue vigente: solo se rechazó la letra nueva" if previous else "")
    base = (f"option {option} clashes with the answer to {ids}: a rule cannot be replaced twice or replace one that was already "
            f"replaced. It stays open and no rule was retired; answer again so that it agrees with {ids}")
    return base + (f". Your previous answer ({previous}) stays in force: only the new letter was rejected" if previous else "")


def reopen_gap(project_id: str, entry: dict[str, Any], note: str) -> None:
    """Reopen the gaps.md row of an overlap question, with `note` as its resolution note."""
    from .core.text import project_language
    from .gaps import open_project_gap

    language = project_language(project_id)
    open_project_gap(project_id, overlap_gap(entry["key"], entry["old"][0], entry["new"][0], entry.get("element", ""), language,
                                             restored=bool(entry.get("restored"))), language, note)


def move_conflicts(result: dict[str, Any], effects: list[dict[str, Any]], project_id: str) -> None:
    """The gaps `apply_answers` reopened (a conflicting answer) are no longer closed in the run's `result`; counts are retaken."""
    ids = {str(e["id"]) for e in effects if e.get("conflict")}
    if not ids:
        return
    moved = [g for g in result["closed"] if str(g["id"]).strip("`") in ids]
    result["closed"] = [g for g in result["closed"] if g not in moved]
    result["open"] = [*result["open"], *moved]
    recount(project_id, result)


def apply_answers(project_id: str, closed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply the answers `A` / `B` given to `GAP-COV-*` questions; returns what each did (empty when none was given).

    A stamps the new rows (so they replace by the text match, recorded in `replaces`); B leaves them unstamped (nothing is
    replaced); a flipped answer takes the other path again, which undoes the first. Idempotent for an answer already applied."""
    from .core.text import project_language
    from .workspace import read_state, update_state

    found = questions(project_id)
    applied: list[dict[str, Any]] = []
    stamped = [str(x) for x in read_state(project_id, {}).get("ears_after_backlog", [])]
    for gap in closed:
        entry = found.get(str(gap.get("id", "")).strip("`"))
        option = str(gap.get("option", "")).strip().upper()
        if entry is not None and entry.get("kind") == KIND_OVERLAP:  # H29-07: A, B or C; nothing is stamped (no positional pairing)
            if option in ("A", "B", "C") and entry.get("option") != option:
                gap_id = str(gap["id"]).strip("`")
                decided = choose(entry, option)
                clash = _overlap_conflicts(found, gap_id, decided["replaces"])
                if clash:  # final fix wave M-1: this answer would chain or double a replacement; it stays open, nothing is retired
                    previous = str(entry.get("option") or "")  # review M-2: a valid earlier answer is not withdrawn by a clashing one
                    if previous not in ("A", "B", "C"):
                        found[gap_id] = {**entry, "status": "open", "option": "", "replaces": {}, "kept": []}
                    note = _conflict_note(option, clash, project_language(project_id), previous if previous in ("A", "B", "C") else "")
                    reopen_gap(project_id, entry, note)
                    applied.append({"id": gap_id, "option": option, "conflict": clash, "note": note})
                    continue
                found[gap_id] = decided
                applied.append({"id": gap_id, "option": option, "replaced": decided["replaces"], "kept": decided["kept"]})
            continue
        if entry is None or entry.get("kind") not in RULE_KINDS or option not in ("A", "B") or entry.get("option") == option:
            continue
        new_ids = [item["id"] for item in entry["new"]]
        draft_ids = [str(item["id"]) for item in entry.get("drafts", [])]
        decided = choose(entry, option)
        found[str(gap["id"]).strip("`")] = decided
        stamped = [x for x in stamped if x not in new_ids and x not in draft_ids]
        if option == "A":
            stamped += new_ids
        effect = {"id": str(gap["id"]).strip("`"), "option": option, "replaced": decided["replaces"], "kept": decided["kept"]}
        if decided.get("retires"):
            effect["retired"] = decided["retires"]
        applied.append(effect)
    if applied:
        update_state(project_id, **{STATE_KEY: found, "ears_after_backlog": stamped})
    return applied


def answered_rules(project_id: str) -> dict[str, dict[str, str]]:
    """H29-04: {old row: {"by": new row or "", "question": GAP-COV id, "cause", "cause_ref", "explicit"}} of every rule a
    question answered `A` replaced or retired (its `replaces`, plus the drafts it retired: retired by A; kept by B).

    The one reading of the answers both `explicit_replacements` and `retired_rules` derive from; `/specs` also uses it to
    name, in specs.md, the PRD and requirements.md, the question that took a rule out of force."""
    answered: dict[str, dict[str, str]] = {}
    for gap_id, entry in questions(project_id).items():
        if entry.get("kind") not in RULE_KINDS or entry.get("option") not in (("A", "B") if entry.get("kind") == KIND_OVERLAP else ("A",)):
            continue
        why = {"question": gap_id, "cause": str(entry.get("cause", "")), "cause_ref": str(entry.get("cause_ref", "")),
               "explicit": "yes" if entry.get("explicit") else ""}  # `retire_explicitly`: `Delta: REMOVED` in cause_ref
        for old, new in [*(entry.get("replaces") or {}).items(), *(entry.get("retires") or {}).items()]:
            answered[str(old)] = {"by": str(new), **why}
    return answered


def explicit_replacements(project_id: str) -> dict[str, str]:
    """{old row: new row} of every question answered `A`, plus the drafts it retired (retired by A; kept by B): the only
    replacements that are not a legacy same-or-more pairing."""
    return {old: found["by"] for old, found in answered_rules(project_id).items()}


def retired_rules(project_id: str) -> dict[str, str]:
    """IMP-450: {rule: question id} of every rule an answer A retired with no successor (`replaces {rule: ""}`).

    The new answer had no rule at all (a prose re-answer, a document or version that no longer mentions it) or the document
    retired it explicitly. H29-04: a draft an answer A retired with nothing in its place counts too (it is out of force for
    `in_force_rows` already). `/specs` marks the rule's unit `retired_by` and `/backlog` moves its story to Stale."""
    return {old: found["question"] for old, found in answered_rules(project_id).items() if not found["by"]}


def _record_groups(rows: list[dict[str, Any]]) -> dict[str, list[list[dict[str, str]]]]:
    """{gap id: [rows of each record, in order]} of the EARS rows that answer a question."""
    from .compilers.specs import _EARS_SOURCE_RE

    groups: dict[str, dict[str, list[dict[str, str]]]] = {}
    for row in rows:
        found = _EARS_SOURCE_RE.match(str(row.get("source", "")).strip())
        if found:
            groups.setdefault(found.group(1), {}).setdefault(found.group(2), []).append(
                {"id": str(row["id"]), "statement": str(row.get("statement", ""))})
    return {gap: list(records.values()) for gap, records in groups.items()}


def reconcile_legacy_pairs(project_id: str, rows: list[dict[str, Any]], language: str) -> None:
    """IMP-441 (final review I-1): a 0.43.0 workspace that stamped a fewer-rules answer and paired it by position.

    One time, at `/specs`: for each stamped group with fewer new rules than the earlier record and no coverage question for
    it, open the `GAP-COV-*` question (same id scheme, `legacy: true` in its entry) and unstamp the new rows, so nothing is
    paired until the BA answers. `/backlog` then undoes the story replacements 0.43.0 recorded (`legacy_old_rows`).
    Idempotent: once the question exists (or the rows are unstamped) the group is skipped."""
    from .gaps import open_project_gap
    from .workspace import read_state, update_state

    stamped = [str(x) for x in read_state(project_id, {}).get("ears_after_backlog", [])]
    found = questions(project_id)
    reopened: set[str] = set()
    for gap_id, groups in _record_groups(rows).items():
        for old, new in zip(groups, groups[1:]):
            new_ids = [item["id"] for item in new]
            if len(new) >= len(old) or not all(i in stamped for i in new_ids):
                continue
            if any(e.get("key") == gap_id and [n.get("id") for n in e.get("new", [])] == new_ids for e in found.values()):
                continue
            row = coverage_gap(KIND_RULES, gap_id, old, new, language, "")
            found.setdefault(row["id"], {**new_entry(KIND_RULES, gap_id, old, new), "legacy": True})
            open_project_gap(project_id, row, language)
            reopened.update(new_ids)
    if reopened:
        update_state(project_id, **{STATE_KEY: found, "ears_after_backlog": [x for x in stamped if x not in reopened]})


def legacy_old_rows(project_id: str) -> set[str]:
    """The old EARS rows of the questions opened by `reconcile_legacy_pairs`: their story replacements may be undone."""
    return {str(o["id"]) for e in questions(project_id).values() if e.get("legacy") for o in e.get("old", [])}


def recount(project_id: str, result: dict[str, Any]) -> None:
    """The question is a new row in gaps.md after the counts of this run were taken: count again, as `open_split_gap` does."""
    from .gaps import count_gaps, parse_gap_rows
    from .series_scope import series_scope

    path = series_scope(project_id).gaps_path
    if path.exists():
        result["counts"] = count_gaps([r for r in parse_gap_rows(path.read_text(encoding="utf-8")) if r.get("id") != "NONE"])


def open_overlap_question_ids(project_id: str) -> list[str]:
    """H29-07: the overlap questions (a gap-answer rule and an extraction row: one rule or two?) still open, by id."""
    return sorted(i for i, e in questions(project_id).items() if e.get("kind") == KIND_OVERLAP and e.get("status") == "open")


def open_question_ids(project_id: str) -> list[str]:
    """The `GAP-COV-*` rows still OPEN or ANSWERED in the project's gaps.md (what `/next` names)."""
    from .gaps import parse_gap_rows
    from .series_scope import series_scope

    path = series_scope(project_id).gaps_path
    if not path.exists():
        return []
    return [str(r["id"]).strip("`") for r in parse_gap_rows(path.read_text(encoding="utf-8"))
            if str(r.get("id", "")).strip("`").startswith(PREFIX) and str(r.get("status", "")).strip("`").upper() != "CLOSED"]


# --- change sink ---------------------------------------------------------------------------------------------------
# IMP-441 (D-47): the same question for a change whose gap answer is given again with fewer rows. The row, the entry and the
# choice are the pure core above; the sink is the change's own gaps.md (`add_change_gaps`) and its own store of questions.

KIND_CHANGE_RULES = "change_rules"


def change_store_path(project_id: str, change_id: str):
    from .workspace import workspace_path

    return layout.artifact_path(workspace_path(project_id), "coverage_questions", change=change_id)


def change_questions(project_id: str, change_id: str) -> dict[str, dict[str, Any]]:
    from .core.io import read_json

    stored = read_json(change_store_path(project_id, change_id), {})
    found = stored.get("questions") if isinstance(stored, dict) else None
    return {str(k): v for k, v in found.items() if isinstance(v, dict)} if isinstance(found, dict) else {}


def _save_change(project_id: str, change_id: str, found: dict[str, dict[str, Any]]) -> None:
    from .core.io import write_json

    path = change_store_path(project_id, change_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, {"schema_version": 1, "questions": found})


def held_rules(project_id: str, change_id: str, key: str) -> list[dict[str, str]]:
    """The rules (`old`) an unanswered question of this gap keeps in force (a new answer must not supersede them meanwhile).

    0.52.0 (final review I-2): the items, not only their ids, so a new answer is compared with them (`needs_question`)."""
    return [{"id": str(o["id"]), "statement": str(o.get("statement", ""))} for e in change_questions(project_id, change_id).values()
            if e.get("kind") == KIND_CHANGE_RULES and e.get("key") == key and e.get("status") == "open"
            for o in e.get("old", []) if isinstance(o, dict) and "id" in o]


def pending_rows(project_id: str, change_id: str, key: str) -> set[str]:
    """0.52.0 (final review I-2): the ids of the rows an open question of this gap (any kind) holds as its undecided answer
    (`new` and refresh `drafts`): never compared as rules in force, never paired by count."""
    return {str(i["id"]) for e in change_questions(project_id, change_id).values() if e.get("key") == key and e.get("status") == "open"
            for i in [*e.get("new", []), *e.get("drafts", [])] if isinstance(i, dict) and "id" in i}


def open_change_question(project_id: str, change_id: str, key: str, old: list[dict[str, str]], new: list[dict[str, str]],
                         language: str, lens: str = "product", kind: str = KIND_CHANGE_RULES) -> str:
    """Open (or find) the question of a change answered again with fewer rows; returns its id.

    IMP-450 (2c, H28-20): `kind` is `prior_decisions.KIND_PRIOR` when the rules in force are an earlier decision's
    ("Already decided in ..."); the same row, id scheme and store, applied by `prior_decisions.apply_prior_answers`."""
    from .crosses.record import add_change_gaps

    row = coverage_gap(kind, key, old, new, language, lens)
    add_change_gaps(project_id, change_id, [row])
    found = change_questions(project_id, change_id)
    if row["id"] not in found:
        found[row["id"]] = new_entry(kind, key, old, new)
        _save_change(project_id, change_id, found)
    return row["id"]


def refresh_change_row(project_id: str, change_id: str, gap_id: str, entry: dict[str, Any], language: str) -> None:
    """H29-05 fix round 1 (I-1): the change's gaps.md row of an open question refreshed with a newer answer says what the
    stored entry now asks (its `old` and newest `new`), same id, through `coverage_gap` and `rewrite_row`."""
    from .changes import change_gaps_path
    from .crosses.record import _save_change_gaps
    from .gaps import parse_gap_rows
    from .workspace import workspace_path

    path = change_gaps_path(workspace_path(project_id), change_id)
    if not path.exists():
        return
    rows = [r for r in parse_gap_rows(path.read_text(encoding="utf-8-sig")) if r.get("id") != "NONE"]
    lens = next((str(r.get("lens", "")).strip("`") for r in rows if str(r.get("id", "")).strip("`") == gap_id), "")
    fresh = coverage_gap(str(entry.get("kind", KIND_CHANGE_RULES)), str(entry["key"]), entry["old"], entry["new"], language, lens or "product",
                         entry.get("drafts"))
    if rewrite_row(rows, gap_id, fresh):
        _save_change_gaps(project_id, change_id, path, rows)


def refreshed_entry(entry: dict[str, Any], new: list[dict[str, str]]) -> dict[str, Any]:
    """An open change question that now asks about `new`; pure. The earlier pending rows the newest answer no longer has
    become `drafts` (named in the question, retired by A, kept by B: `draft_retirements`); a row the question holds in force
    (`old`) is never a draft. Shared by `refresh_pending` and (0.52.0 release review m-3) the change-on-change refresh of
    `prior_decisions.mark_overridden`."""
    kept = {str(o["id"]) for o in entry.get("old", [])} | {str(item["id"]) for item in new}
    seen = {str(d["id"]) for d in entry.get("drafts", [])}
    drafts = [d for d in [*entry.get("drafts", []), *[i for i in entry.get("new", []) if str(i["id"]) not in seen]]
              if str(d["id"]) not in kept]
    return {**{k: v for k, v in entry.items() if k != "drafts"}, "new": new, **({"drafts": drafts} if drafts else {})}


def refresh_pending(project_id: str, change_id: str, key: str, new: list[dict[str, str]], language: str) -> list[str]:
    """The answer was given again while the question was open: it now applies to the rows of the latest answer.

    0.52.0 (final review I-2/I-3), the project side's `_refresh_open`: the earlier pending rows the newest answer no longer
    has become `drafts` (named in the question, retired by A, kept by B: `draft_retirements`); a row the question holds in
    force (`old`) is never a draft. Each refreshed question's gaps.md row is re-rendered (`refresh_change_row`). Returns the
    ids of the questions refreshed."""
    found = change_questions(project_id, change_id)
    changed: list[str] = []
    for gap_id, entry in found.items():
        if entry.get("kind") != KIND_CHANGE_RULES or entry.get("key") != key or entry.get("status") != "open" or entry.get("new") == new:
            continue
        found[gap_id] = refreshed_entry(entry, new)
        changed.append(gap_id)
    if changed:
        _save_change(project_id, change_id, found)
        for gap_id in changed:
            refresh_change_row(project_id, change_id, gap_id, found[gap_id], language)
    return changed


def release_moot(project_id: str, change_id: str, key: str, language: str) -> None:
    """A new answer covers every row the question held: nothing is left to ask, the question closes."""
    from .crosses.record import retire_change_gaps

    found = change_questions(project_id, change_id)
    moot = [i for i, e in found.items() if e.get("kind") == KIND_CHANGE_RULES and e.get("key") == key and e.get("status") == "open"]
    for gap_id in moot:
        found[gap_id]["status"] = "moot"
    if moot:
        _save_change(project_id, change_id, found)
        retire_change_gaps(project_id, change_id, moot, "ya no hace falta: la respuesta nueva cubre las reglas anteriores" if language == "es"
                           else "no longer needed: the new answer covers the earlier rules")


def apply_change_answers(project_id: str, change_id: str, closed: list[dict[str, Any]], language: str) -> list[dict[str, Any]]:
    """Apply the answers `A` / `B` given to the change's `GAP-COV-*` questions; returns what each did.

    A moves the rows the new answer repeats or adjusts, and the drafts the question names, to the superseded table (the others
    stay in force); B moves nothing;
    a flipped answer takes the other path, which undoes the first. Idempotent for an answer already applied."""
    from .change_requirements import move_rows

    found = change_questions(project_id, change_id)
    applied: list[dict[str, Any]] = []
    for gap in closed:
        gap_id = str(gap.get("id", "")).strip("`")
        entry = found.get(gap_id)
        option = str(gap.get("option", "")).strip().upper()
        if entry is None or entry.get("kind") != KIND_CHANGE_RULES or option not in ("A", "B") or entry.get("option") == option:
            continue
        before = [*(entry.get("replaces") or {}), *(entry.get("retires") or {})]
        decided = choose(entry, option)
        replaces = {o: n for o, n in decided["replaces"].items() if o != n}  # a row the new answer repeats exactly is not replaced
        decided["replaces"] = replaces
        gone = [*replaces, *[d for d in decided.get("retires") or {} if d not in replaces]]  # 0.52.0: A retires the named drafts
        moved = move_rows(project_id, change_id, [o for o in gone if o not in before], [o for o in before if o not in gone], language)
        found[gap_id] = decided
        applied.append({"id": gap_id, "option": option, "replaced": moved["superseded"], "restored": moved["restored"], "kept": decided["kept"]})
    if applied:
        _save_change(project_id, change_id, found)
    from .prior_decisions import apply_prior_answers

    applied.extend(apply_prior_answers(project_id, change_id, closed, language))  # IMP-450: 2c's answers to "fewer rules than before"
    return applied


def open_change_question_ids(project_id: str, change_id: str) -> list[str]:
    """The `GAP-COV-*` rows still OPEN or ANSWERED in the change's gaps.md (what the change's `/next` names)."""
    from .changes import change_gaps_path
    from .gaps import parse_gap_rows
    from .workspace import workspace_path

    path = change_gaps_path(workspace_path(project_id), change_id)
    if not path.exists():
        return []
    return [str(r["id"]).strip("`") for r in parse_gap_rows(path.read_text(encoding="utf-8-sig"))
            if str(r.get("id", "")).strip("`").startswith(PREFIX) and str(r.get("status", "")).strip("`").upper() != "CLOSED"]
