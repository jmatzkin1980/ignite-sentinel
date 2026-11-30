"""IMP-441 (0.44.0, D-43): when something new covers LESS than what was decided, Sentinel asks; it never pairs by position.

Binding rule (Jose, 2026-11-29): a re-answer that covers fewer rules than the previous one opens a question
`GAP-COV-<sha8>` ("does the new answer replace or complement the earlier one?"). Until it is answered nothing earlier is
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

PREFIX = "GAP-COV-"
KIND_RULES = "rules"
STATE_KEY = "coverage_questions"
MATCH_THRESHOLD = 0.5  # share of words two statements must have in common to be the same rule, repeated or adjusted

_WORD = re.compile(r"[\w]+", re.UNICODE)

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


def _cite(item: dict[str, str]) -> str:
    return f"{item['id']} «{item['statement'][:160]}»"


def coverage_gap(kind: str, key: str, old: list[dict[str, str]], new: list[dict[str, str]], language: str, lens: str = "product") -> dict[str, str]:
    """The question as a gap row (the shape of `conflict_gap`): what the earlier answer said and what the new one leaves out."""
    replaces, uncovered = match_by_text(old, new)
    covered = [f"{o['id']} -> {replaces[o['id']]}" for o in old if o["id"] in replaces]
    old_ids = ", ".join(o["id"] for o in old)
    new_ids = ", ".join(n["id"] for n in new)
    left_out = "; ".join(_cite(o) for o in uncovered) or ("ninguna" if language == "es" else "none")
    kept = ", ".join(o["id"] for o in uncovered) or ("ninguna" if language == "es" else "none")
    shown = ", ".join(covered) or ("ninguna" if language == "es" else "none")
    if not new:
        if language == "es":
            description = (f"{key} se respondió de nuevo sin ninguna regla EARS y la respuesta anterior tenía {len(old)} ({old_ids}). "
                           f"No cubre: {left_out}. Mientras no respondas, nada de lo anterior se marca reemplazado.")
            question = (f"¿La nueva respuesta reemplaza o complementa la anterior? Opciones: (A) reemplaza: todas las reglas anteriores ({old_ids}) "
                        "se marcan reemplazadas; (B) complementa: las reglas anteriores siguen vigentes.")
        else:
            description = (f"{key} was answered again with no EARS rule at all and the earlier answer had {len(old)} ({old_ids}). "
                           f"It does not cover: {left_out}. Until you answer, nothing earlier is marked replaced.")
            question = (f"Does the new answer replace or complement the earlier one? Options: (A) it replaces: every earlier rule ({old_ids}) "
                        "is marked replaced; (B) it complements: the earlier rules stay in force.")
    elif language == "es":
        description = (f"{key} se respondió de nuevo con {len(new)} regla(s) ({new_ids}) y la respuesta anterior tenía {len(old)} ({old_ids}). "
                       f"La nueva repite o ajusta: {shown}. No cubre: {left_out}. Mientras no respondas, nada de lo anterior se marca reemplazado.")
        question = (f"¿La nueva respuesta reemplaza o complementa la anterior? Opciones: (A) reemplaza lo que cubre ({shown}) y lo que no cubre "
                    f"sigue vigente ({kept}); (B) complementa: las reglas nuevas se suman y no se reemplaza nada.")
    else:
        description = (f"{key} was answered again with {len(new)} rule(s) ({new_ids}) and the earlier answer had {len(old)} ({old_ids}). "
                       f"The new one repeats or adjusts: {shown}. It does not cover: {left_out}. Until you answer, nothing earlier is marked replaced.")
        question = (f"Does the new answer replace or complement the earlier one? Options: (A) it replaces what it covers ({shown}) and what it "
                    f"does not cover stays in force ({kept}); (B) it complements: the new rules are added and nothing is replaced.")
    return {
        "id": coverage_gap_id(kind, key, old, new), "lens": lens or "product", "severity": "medium", "status": "OPEN",
        "description": description, "question": question, "evidence_mention": f"{old_ids} // {new_ids}",
        "origin": "coverage", "resolution_note": "",
    }


def new_entry(kind: str, key: str, old: list[dict[str, str]], new: list[dict[str, str]]) -> dict[str, Any]:
    """What the sink stores for an open question, so the answer can be applied (and undone) later."""
    return {"kind": kind, "key": key, "old": old, "new": new, "status": "open", "option": "", "replaces": {}, "kept": []}


def choose(entry: dict[str, Any], option: str) -> dict[str, Any]:
    """The entry after answer `A` (replace what the new one covers) or `B` (complement, replace nothing)."""
    option = option.strip().upper()
    if option == "A":
        if not entry["new"]:  # the new answer has no rule at all: replacing means retiring every old one
            return {**entry, "status": "closed", "option": "A", "replaces": {o["id"]: "" for o in entry["old"]}, "kept": []}
        replaces, uncovered = match_by_text(entry["old"], entry["new"])
        return {**entry, "status": "closed", "option": "A", "replaces": replaces, "kept": [o["id"] for o in uncovered]}
    if option == "B":
        return {**entry, "status": "closed", "option": "B", "replaces": {}, "kept": [o["id"] for o in entry["old"]]}
    return entry


def coverage_note(language: str) -> str:
    """The finding for a `GAP-COV-` confirmed without a valid letter (the rule of `GAP-CHQ-`: it stays ANSWERED)."""
    if language == "es":
        return "elegí «Opción: A» (reemplaza lo que cubre) o «Opción: B» (complementa)"
    return "say \"Option: A\" (it replaces what it covers) or \"Option: B\" (it complements)"


# --- project sink --------------------------------------------------------------------------------------------------


def questions(project_id: str) -> dict[str, dict[str, Any]]:
    from .workspace import read_state

    stored = read_state(project_id, {}).get(STATE_KEY, {})
    return {str(k): v for k, v in stored.items() if isinstance(v, dict)} if isinstance(stored, dict) else {}


def snapshot(project_id: str) -> set[str]:
    return set(questions(project_id))


def opened_since(project_id: str, before: set[str]) -> list[str]:
    return sorted(set(questions(project_id)) - before)


def previous_record_rows(rows: list[dict[str, str]], gap_id: str, record_id: str) -> list[dict[str, str]]:
    """The EARS rows of the latest earlier record that answered `gap_id` (the unit `replaced_ears_rows` compares)."""
    from .compilers.specs import _EARS_SOURCE_RE

    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        found = _EARS_SOURCE_RE.match(str(row.get("source", "")).strip())
        if found and found.group(1) == gap_id and found.group(2) != record_id:
            groups.setdefault(found.group(2), []).append({"id": str(row["id"]), "statement": str(row["statement"])})
    return list(groups.values())[-1] if groups else []


def screen_rows(project_id: str, rows_before: list[dict[str, str]], per_gap: dict[str, dict[str, Any]], record_id: str,
                language: str) -> set[str]:
    """Open a question for each gap whose new rows are fewer than the previous record's; return the new ids to hold back.

    The rows held back are not stamped (`ears_after_backlog`): they replace nothing until the answer says so. Same or more
    rules keep the 0.43.0 behavior (nothing asked here)."""
    from .gaps import open_project_gap

    held: set[str] = set()
    found = questions(project_id)
    for gap_id, info in per_gap.items():
        new = info["new"]
        old = previous_record_rows(rows_before, gap_id, record_id)
        if not old or len(new) >= len(old):
            continue
        row = coverage_gap(KIND_RULES, gap_id, old, new, language, str(info.get("lens", "")))
        held.update(item["id"] for item in new)
        found.setdefault(row["id"], new_entry(KIND_RULES, gap_id, old, new))
        open_project_gap(project_id, row, language)
    _save(project_id, found)
    return held


def _save(project_id: str, found: dict[str, dict[str, Any]]) -> None:
    from .workspace import update_state

    if found != questions(project_id):
        update_state(project_id, **{STATE_KEY: found})


def apply_answers(project_id: str, closed: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply the answers `A` / `B` given to `GAP-COV-*` questions; returns what each did (empty when none was given).

    A stamps the new rows (so they replace by the text match, recorded in `replaces`); B leaves them unstamped (nothing is
    replaced); a flipped answer takes the other path again, which undoes the first. Idempotent for an answer already applied."""
    from .workspace import read_state, update_state

    found = questions(project_id)
    applied: list[dict[str, Any]] = []
    stamped = [str(x) for x in read_state(project_id, {}).get("ears_after_backlog", [])]
    for gap in closed:
        entry = found.get(str(gap.get("id", "")).strip("`"))
        option = str(gap.get("option", "")).strip().upper()
        if entry is None or entry.get("kind") != KIND_RULES or option not in ("A", "B") or entry.get("option") == option:
            continue
        new_ids = [item["id"] for item in entry["new"]]
        decided = choose(entry, option)
        found[str(gap["id"]).strip("`")] = decided
        stamped = [x for x in stamped if x not in new_ids]
        if option == "A":
            stamped += new_ids
        applied.append({"id": str(gap["id"]).strip("`"), "option": option, "replaced": decided["replaces"], "kept": decided["kept"]})
    if applied:
        update_state(project_id, **{STATE_KEY: found, "ears_after_backlog": stamped})
    return applied


def explicit_replacements(project_id: str) -> dict[str, str]:
    """{old row: new row} of every question answered `A`: the only replacement that is not a same-or-more pairing."""
    replaced: dict[str, str] = {}
    for entry in questions(project_id).values():
        if entry.get("kind") == KIND_RULES and entry.get("option") == "A":
            replaced.update({str(o): str(n) for o, n in (entry.get("replaces") or {}).items()})
    return replaced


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

    return workspace_path(project_id) / "01_discovery" / change_id / "coverage_questions.json"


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


def hold_for_key(project_id: str, change_id: str, key: str) -> set[str]:
    """The rows an unanswered question of this gap keeps in force (a new answer must not supersede them meanwhile)."""
    return {str(o["id"]) for e in change_questions(project_id, change_id).values()
            if e.get("kind") == KIND_CHANGE_RULES and e.get("key") == key and e.get("status") == "open" for o in e.get("old", [])}


def open_change_question(project_id: str, change_id: str, key: str, old: list[dict[str, str]], new: list[dict[str, str]],
                         language: str, lens: str = "product") -> str:
    """Open (or find) the question of a change answered again with fewer rows; returns its id."""
    from .crosses.record import add_change_gaps

    row = coverage_gap(KIND_CHANGE_RULES, key, old, new, language, lens)
    add_change_gaps(project_id, change_id, [row])
    found = change_questions(project_id, change_id)
    if row["id"] not in found:
        found[row["id"]] = new_entry(KIND_CHANGE_RULES, key, old, new)
        _save_change(project_id, change_id, found)
    return row["id"]


def refresh_pending(project_id: str, change_id: str, key: str, new: list[dict[str, str]]) -> None:
    """The answer was given again while the question was open: it now applies to the rows of the latest answer."""
    found = change_questions(project_id, change_id)
    changed = False
    for entry in found.values():
        if entry.get("kind") == KIND_CHANGE_RULES and entry.get("key") == key and entry.get("status") == "open" and entry.get("new") != new:
            entry["new"] = new
            changed = True
    if changed:
        _save_change(project_id, change_id, found)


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

    A moves the rows the new answer repeats or adjusts to the superseded table (the others stay in force); B moves nothing;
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
        before = {o: n for o, n in (entry.get("replaces") or {}).items()}
        decided = choose(entry, option)
        replaces = {o: n for o, n in decided["replaces"].items() if o != n}  # a row the new answer repeats exactly is not replaced
        decided["replaces"] = replaces
        moved = move_rows(project_id, change_id, [o for o in replaces if o not in before], [o for o in before if o not in replaces], language)
        found[gap_id] = decided
        applied.append({"id": gap_id, "option": option, "replaced": moved["superseded"], "restored": moved["restored"], "kept": decided["kept"]})
    if applied:
        _save_change(project_id, change_id, found)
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
