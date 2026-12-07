"""IMP-410 (H27 inc 3): the earlier decisions a change's questions already have.

The side file (layout key `prior_decisions` with `change=`) maps a question id to the decision that already
answers it. It never rewrites `gaps.md` rows by itself: `render_gaps` reads it to prefill the section, and
the BA confirms (`/gaps --change --id --accept-prior`, or an answer file) or writes a new answer.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .core import layout
from .core.io import read_json, write_json
from .gaps.model import PRE_DECIDED


def prior_path(base: Path, change_id: str | None) -> Path:
    if change_id is None:
        return layout.artifact_path(base, "prior_decisions")
    return layout.artifact_path(base, "prior_decisions", change=change_id)


def load_priors(base: Path, change_id: str) -> dict[str, dict]:
    data = read_json(prior_path(base, change_id), {})
    return {str(k): v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def save_priors(base: Path, change_id: str, entries: dict[str, dict]) -> None:
    write_json(prior_path(base, change_id), entries)


KIND_PRIOR = "prior_rules"  # IMP-450 (2c, H28-20): the rules in force of a change's coverage question are an earlier decision's
_GAP_KEY = re.compile(r"\s*`?(GAP-[A-Z0-9-]+)`?")


def _rows_of(rows: list[dict], gap_id: str) -> list[dict[str, str]]:
    """The EARS rows (as coverage items, with the cells a carry needs) whose Source starts with `gap_id`."""
    found = []
    for row in rows:
        key = _GAP_KEY.match(str(row.get("source", "")))
        if key and key.group(1) == gap_id:
            found.append({"id": str(row["id"]), "statement": str(row.get("statement", "")), "pattern": str(row.get("pattern", "")),
                          "delta": str(row.get("delta", "")), "affects": ", ".join(row.get("affects") or []) or "-",
                          "surfaces": "; ".join(row.get("surfaces") or []) or "-"})
    return found


PROJECT_SCOPE = "project"  # final review I-2: `scope` of a prior entry that the project decided


def scope_rules(project_id: str, scope: str, gap_id: str) -> list[dict[str, str]]:
    """IMP-450 (final review I-2): the EARS rules in force of `gap_id` in `scope` (`PROJECT_SCOPE` or an earlier change).

    The project: the rows `coverage_question.rules_in_force` keeps (nothing replaced, retired or held by an open question).
    A change: its active rows (the superseded table is not read). Each item is `{"id", "statement", "pattern"}`."""
    from .change_requirements import load_change_ears

    if scope != PROJECT_SCOPE:
        return [{"id": r["id"], "statement": r["statement"], "pattern": r["pattern"]} for r in _rows_of(load_change_ears(project_id, scope), gap_id)]
    return _project_rules(project_id, gap_id, _project_rows(project_id))


def _project_rows(project_id: str) -> list[dict]:
    from .generation import parse_ears_requirements
    from .workspace import workspace_path

    path = layout.artifact_path(workspace_path(project_id), "requirements")
    return parse_ears_requirements(path.read_text(encoding="utf-8")) if path.is_file() else []


def _project_rules(project_id: str, gap_id: str, rows: list[dict]) -> list[dict[str, str]]:
    from .coverage_question import rules_in_force

    if not any(str(r.get("source", "")).strip("` ").startswith(gap_id) for r in rows):
        return []
    pattern = {str(r["id"]): str(r.get("pattern", "")) for r in rows}
    return [{**item, "pattern": pattern.get(item["id"], "")} for group in rules_in_force(project_id, gap_id, rows, "") for item in group]


def project_rules_in_force(project_id: str) -> list[dict[str, str]]:
    """H29-05: every EARS rule in force in the project, of every question (`scope_rules` per gap), with its `gap`."""
    rows = _project_rows(project_id)
    gaps = dict.fromkeys(found.group(1) for r in rows if (found := _GAP_KEY.match(str(r.get("source", "")))))
    return [{**item, "gap": gap} for gap in gaps for item in _project_rules(project_id, gap, rows)]


def _entry_rules(project_id: str, entry: dict) -> list[dict[str, str]]:
    """The rules in force of an earlier-scope entry: its question's in its scope, or only the project `rules` it names (a
    `Delta: MODIFIED` row linked by text to a rule of another question, H29-05)."""
    named = entry.get("rules")
    if named:
        return [{"id": r["id"], "statement": r["statement"], "pattern": r["pattern"]}
                for r in project_rules_in_force(project_id) if r["id"] in named]
    return scope_rules(project_id, str(entry["scope"]), str(entry.get("prior", "")))


def earlier_rules(project_id: str, change_id: str, gap_id: str) -> tuple[str, list[dict[str, str]]] | None:
    """IMP-450 (final review I-2, P4): the latest earlier decision of the same question that put EARS rules in force.

    P4 (Jose, 2026-12-04) covers a question "ya decidida por un cambio anterior o por el proyecto": the earlier changes,
    newest first, then the project. Only a decision with rules in force: a prose answer elsewhere decides nothing here.
    H29-05 (0.52.0): any question, not only the ones `is_ears_eligible_gap` lists: a change makes rows for any gap answered
    with EARS and a Delta. `(scope, rules)` or None. Used when the change's answer arrives (`_earlier_scope_priors`), never
    to prefill a question at birth."""
    from .changes import list_changes

    if not change_id:
        return None
    for scope in [*sorted((c for c in list_changes(project_id) if c < change_id), reverse=True), PROJECT_SCOPE]:
        rules = scope_rules(project_id, scope, gap_id)
        if rules:
            return scope, rules
    return None


def where(entry: dict, language: str) -> str:
    """`GAP-X`, or `GAP-X (CHG-001)` / `GAP-X (project)` when the earlier decision is another scope's (final review I-2)."""
    prior, scope = str(entry.get("prior", "")), str(entry.get("scope", ""))
    if not scope:
        return prior
    return f"{prior} ({'proyecto' if language == 'es' else 'project'})" if scope == PROJECT_SCOPE else f"{prior} ({scope})"


def prior_rules(project_id: str, change_id: str, entry: dict) -> list[dict[str, str]]:
    """IMP-450 (2c): the rules an earlier decision put in force: the active EARS rows of its gap, in this change first, then in
    the project, then in another change; with none, the EARS statements of its answer (ids `PRIOR#n`)."""
    from .change_requirements import load_change_ears
    from .changes import list_changes
    from .gap_resolution import ears_statements

    prior = str(entry.get("prior", ""))
    if entry.get("scope"):  # final review I-2: an earlier change's or the project's decision: its rules in force there
        return [{**item, "pattern": item.get("pattern", ""), "delta": "UNCHANGED", "affects": "-", "surfaces": "-"}
                for item in _entry_rules(project_id, entry)]
    for scope in (change_id, None, *sorted(c for c in list_changes(project_id) if c != change_id)):
        found = _rows_of(load_change_ears(project_id, scope), prior)
        if found:
            return [{**item, "delta": "UNCHANGED", "affects": "-", "surfaces": "-"} if scope is None else item for item in found]
    return [{"id": f"{prior}#{n}", "statement": text, "pattern": pattern, "delta": "UNCHANGED", "affects": "-", "surfaces": "-"}
            for n, (text, pattern) in enumerate(ears_statements(str(entry.get("answer", ""))), 1)]


def carry_candidates(uncovered: list[dict[str, str]], active: list[dict[str, str]]) -> list[dict[str, str]]:
    """IMP-450 (2c), pure: the earlier rules answer B brings into the change: the uncovered ones that are not already an active
    row of it (same id, or the same statement)."""
    ids = {str(r["id"]) for r in active}
    texts = {_flat(r.get("statement")).lower() for r in active}
    return [o for o in uncovered if str(o["id"]) not in ids and _flat(o.get("statement")).lower() not in texts]


def _prior_questions(project_id: str, change_id: str, key: str) -> list[tuple[str, dict]]:
    from .coverage_question import change_questions

    return [(i, e) for i, e in change_questions(project_id, change_id).items() if e.get("kind") == KIND_PRIOR and e.get("key") == key]


def _earlier_scope_priors(project_id: str, change_id: str, closed: list[dict[str, str]]) -> tuple[dict[str, dict], list[str]]:
    """IMP-450 (final review I-2, P4) + H29-05 (0.52.0, SC-08): the earlier decisions of OTHER scopes the change's new answers
    revise, as prior entries, and the `Delta: MODIFIED` rows that reach no project rule.

    Owner rule 5: change-on-change asks when the question was already decided by an earlier change or by the project. A
    question of the change with no prior entry is compared with the rules in force of the same question in the earlier
    changes (newest first) and then in the project (`earlier_rules`). Every answer that is not an identical repeat of them
    (`needs_question`, the one comparer: the same count, more, fewer, or a prose answer with no rule) gets an entry: the
    caller opens the change's question for it (`scope`, so the note reads "already decided in GAP-X (project)" / "(CHG-nnn)").
    No text link is required: prose has no text to link, and it is the same question. 0.52.0 release review I-2 (owner
    rule): a `Delta: REMOVED` row asks nothing only for the earlier rule it names by id or quotes (`split_removals`); a
    REMOVED row that names no earlier rule is compared like any other row, so it asks (the rule of a re-answer inside a
    change, `_reconcile_groups`).

    A question with no earlier rules whose new rows say `Delta: MODIFIED` must reach the project rule they modify: each such
    row is matched (`match_by_text`, its threshold) against every project rule in force (`project_rules_in_force`). Exactly
    one match links it (the entry names it in `rules`, scope project); none or several (never guessed) leave the row in the
    second list (`modified_unlinked` of the /resolve-gaps result)."""
    from .change_requirements import load_change_ears
    from .coverage_question import match_by_text, needs_question, split_removals
    from .workspace import workspace_path

    priors = load_priors(workspace_path(project_id), change_id)
    found: dict[str, dict] = {}
    unlinked: list[str] = []
    rows: list[dict] | None = None
    project: list[dict[str, str]] | None = None
    for gap in closed:
        key = str(gap.get("id", "")).strip("`")
        if key in priors or key in found:
            continue
        rows = load_change_ears(project_id, change_id) if rows is None else rows
        mine = _rows_of(rows, key)
        new = [{"id": r["id"], "statement": r["statement"]} for r in mine]
        earlier = earlier_rules(project_id, change_id, key)
        removed = [r for r in mine if r["delta"].strip("`").upper() == "REMOVED"]
        if removed and earlier is not None:
            # release review I-2 (owner rule): a `Delta: REMOVED` row asks nothing only for the earlier rule it names (id or
            # quoted text); what it does not name, and every row that names nothing, is compared as usual
            left, _named, linked = split_removals(earlier[1], [r["statement"] for r in removed])
            linked_ids = {removed[i]["id"] for i in linked}
            new = [item for item in new if item["id"] not in linked_ids]
            earlier = (earlier[0], left) if left else None
            if earlier is None:
                continue  # every earlier rule is named by a REMOVED row: explicit input, it applies without asking
        named: list[str] = []
        if earlier is None:
            modified = [r for r in mine if r["delta"].strip("`").upper() == "MODIFIED"]
            if not modified:
                continue
            project = project_rules_in_force(project_id) if project is None else project
            linked: list[dict[str, str]] = []
            for row in modified:
                fits = [rule for rule in project if match_by_text([rule], [row])[0]]
                if len(fits) != 1:
                    unlinked.append(row["id"])
                elif fits[0] not in linked:
                    linked.append(fits[0])
            if not linked:
                continue
            earlier, named = (PROJECT_SCOPE, linked), [rule["id"] for rule in linked]
        scope, old = earlier
        if needs_question([[{"id": o["id"], "statement": o["statement"]} for o in old]], new):
            found[key] = {"prior": str(old[0]["gap"]) if named else key, "match": "linked", "basis": "rules", "scope": scope,
                          "answer": " ".join(o["statement"] for o in old), **({"rules": named} if named else {})}
    if found:
        save_priors(workspace_path(project_id), change_id, {**priors, **found})
    return found, unlinked


def mark_overridden(project_id: str, change_id: str, closed: list[dict[str, str]], language: str) -> dict[str, list]:
    """IMP-410: a question an earlier decision answered that the BA closed with a different answer; the side file says so.

    IMP-450 (Task 2): moved here from `gap_resolution._mark_prior_overridden`. Returns `{"overridden": [...], "questions":
    [...], "coverage": [], "modified_unlinked": [...]}`. H29-05 (0.52.0, owner rule 5): when the new answer differs from the
    earlier decision's rules in force (`prior_rules`, `needs_question`: the same count, more, fewer or prose; an identical
    answer asks nothing), the change's coverage question opens (`KIND_PRIOR`) and the entry is not marked overridden until it
    is answered (`apply_prior_answers`). Answered again while it is open: still different, the question now applies to the
    newest rows (its row in gaps.md re-rendered, `refresh_change_row`; listed in `questions`); identical to the earlier
    decision's rules, it is moot (the `release_moot` note) and the entry is overridden. An entry answered B (`complemented`) is never overridden here."""
    from .change_requirements import load_change_ears
    from .coverage_question import (
        _save_change, change_questions, needs_question, open_change_question, refresh_change_row, refreshed_entry,
    )
    from .workspace import workspace_path

    base = workspace_path(project_id)
    earlier, unlinked = _earlier_scope_priors(project_id, change_id, closed)
    priors = {**load_priors(base, change_id), **earlier}
    overridden: list[str] = []
    opened: list[str] = []
    rows: list[dict] | None = None
    for gap in closed:
        key = gap["id"]
        entry = priors.get(key)
        if entry is None or entry.get("accepted_at") or entry.get("complemented"):
            continue
        asked = _prior_questions(project_id, change_id, key)
        pending = [(i, e) for i, e in asked if e.get("status") == "open"]
        if not pending and _flat(gap.get("answer")) == _flat(entry.get("answer")):
            continue  # the earlier answer given again word for word, nothing asked: nothing changed
        if asked and not pending:
            overridden.append(key)  # answered A (or made moot) before: the entry is already overridden
            continue
        rows = load_change_ears(project_id, change_id) if rows is None else rows
        new = [{"id": r["id"], "statement": r["statement"]} for r in _rows_of(rows, key)]
        if pending:  # release review m-3: the pending rows the question keeps active are not this answer unless it says them
            from .coverage_question import flat_statement
            from .gap_resolution import ears_statements

            held = {str(i["id"]) for _, q in pending for i in [*q.get("new", []), *q.get("drafts", [])] if isinstance(i, dict)}
            said = {flat_statement(text) for text, _ in ears_statements(str(gap.get("answer", "")))}
            new = [n for n in new if n["id"] not in held or flat_statement(n["statement"]) in said]
        old = pending[0][1]["old"] if pending else prior_rules(project_id, change_id, entry)
        if needs_question([[{"id": o["id"], "statement": o["statement"]} for o in old]], new):
            if pending:  # still different: the open question now asks about the newest rows, in the store and in gaps.md
                found = change_questions(project_id, change_id)
                for gap_id, question in pending:  # release review m-3: the earlier pending answer stays, as a named draft
                    found[gap_id] = refreshed_entry(question, new)
                _save_change(project_id, change_id, found)
                for gap_id, _ in pending:
                    refresh_change_row(project_id, change_id, gap_id, found[gap_id], language)
                    opened.append(gap_id)  # fix round 1 (I-1): the result lists the refreshed question too
            else:
                opened.append(open_change_question(project_id, change_id, key, old, new, language,
                                                   str(gap.get("lens", "")).strip("`") or "product", kind=KIND_PRIOR))
            continue
        if pending:  # the newest answer repeats the earlier decision's rules: nothing is left to ask
            _release_prior(project_id, change_id, [i for i, _ in pending], language, {n["id"] for n in new})
        overridden.append(key)
    if overridden:
        save_priors(base, change_id, {**priors, **{i: {**priors[i], "overridden": True} for i in overridden}})
    return {"overridden": overridden, "questions": opened, "coverage": [], "modified_unlinked": unlinked}


def _release_prior(project_id: str, change_id: str, moot: list[str], language: str, newest: set[str] | None = None) -> None:
    """A new answer covers every earlier rule the question held: it closes with the note of `release_moot`.

    Release review m-3: the pending answers it held (its `new` rows and drafts) are kept active while it is open; once it is
    moot the newest answer stands, so the ones the newest answer no longer has move to the superseded table."""
    from .change_requirements import load_change_ears, move_rows
    from .coverage_question import _save_change, change_questions
    from .crosses.record import retire_change_gaps

    found = change_questions(project_id, change_id)
    stale: list[str] = []
    for gap_id in moot:
        entry = found[gap_id]
        stale += [str(i["id"]) for i in [*entry.get("new", []), *entry.get("drafts", [])]
                  if isinstance(i, dict) and str(i["id"]) not in (newest or set()) and str(i["id"]) not in stale]
        found[gap_id] = {**entry, "status": "moot"}
    _save_change(project_id, change_id, found)
    if stale:
        active = {str(r["id"]) for r in load_change_ears(project_id, change_id)}
        move_rows(project_id, change_id, [i for i in stale if i in active], [], language)
    retire_change_gaps(project_id, change_id, moot, "ya no hace falta: la respuesta nueva cubre las reglas anteriores" if language == "es"
                       else "no longer needed: the new answer covers the earlier rules")


def apply_prior_answers(project_id: str, change_id: str, closed: list[dict], language: str) -> list[dict]:
    """IMP-450 (2c, H28-20): the answers A / B to a question "an earlier decision had more rules" (`KIND_PRIOR`).

    A: the entry is `overridden` (as before 0.49.0) with `replaces`; the earlier rules the new answer covers that are active
    rows of this change move to the superseded table. B: the entry is `complemented` (never prefilled again) and the earlier
    rules the new answer leaves out stay in the change: the ones that are not already its rows enter as rows of the question
    (`carry_prior_rows`, Source `prior:`). A flipped answer undoes the other (rows moved back; carried rows superseded or
    restored, never re-numbered). Idempotent for an answer already applied."""
    from .change_requirements import carry_prior_rows, load_change_ears, move_rows
    from .coverage_question import _save_change, change_questions, choose, match_by_text
    from .workspace import workspace_path

    found = change_questions(project_id, change_id)
    base = workspace_path(project_id)
    priors = load_priors(base, change_id)
    applied: list[dict] = []
    for gap in closed:
        gap_id = str(gap.get("id", "")).strip("`")
        entry = found.get(gap_id)
        option = str(gap.get("option", "")).strip().upper()
        if entry is None or entry.get("kind") != KIND_PRIOR or option not in ("A", "B") or entry.get("option") == option:
            continue
        key = str(entry["key"])
        before = {**(entry.get("replaces") or {}), **(entry.get("retires") or {})}  # m-3: a flip to B restores the drafts too
        carried: dict[str, str] = dict(entry.get("carried") or {})
        decided = choose(entry, option)
        decided["replaces"] = {o: n for o, n in decided["replaces"].items() if o != n}
        active = {r["id"] for r in load_change_ears(project_id, change_id)}
        if option == "A":  # release review m-3: A also retires the drafts the refreshed question names (`retires`)
            moved = move_rows(project_id, change_id, [i for i in [*decided["replaces"], *(decided.get("retires") or {}),
                                                                  *carried.values()] if i in active], [], language)
        else:
            moved = move_rows(project_id, change_id, [], [*before, *carried.values()], language)
        added: list[str] = []
        if option == "B":
            _, uncovered = match_by_text(entry["old"], entry["new"])
            todo = [o for o in carry_candidates(uncovered, load_change_ears(project_id, change_id)) if str(o["id"]) not in carried]
            if todo:
                prior_entry = priors.get(key, {})
                label = str(prior_entry.get("prior", "")) + (f"@{prior_entry['scope']}" if prior_entry.get("scope") else "")
                added = carry_prior_rows(project_id, change_id, key, label, todo, language)
                carried.update(zip((str(o["id"]) for o in todo), added))
        found[gap_id] = {**decided, **({"carried": carried} if carried else {})}
        if key in priors:
            flag, other = ("overridden", "complemented") if option == "A" else ("complemented", "overridden")
            priors[key] = {**{k: v for k, v in priors[key].items() if k != other}, flag: True}
        effect = {"id": gap_id, "option": option, "replaced": moved["superseded"], "restored": moved["restored"], "kept": decided["kept"]}
        applied.append({**effect, **({"carried": added} if added else {})})
    if applied:
        _save_change(project_id, change_id, found)
        save_priors(base, change_id, priors)
    return applied


def _flat(text: Any) -> str:
    return " ".join(str(text or "").split())


def prior_note(entry: dict, language: str) -> str:
    """The `resolution_note` of a PRE_DECIDED row."""
    prior, answer = where(entry, language), _flat(entry.get("answer"))[:120]
    if entry.get("changed") and entry.get("match") == "linked":
        return (f"ya decidido en {prior} (la decisión previa cambió): {answer}" if language == "es"
                else f"already decided in {prior} (the earlier decision changed): {answer}")
    if entry.get("match") == "suggested":
        return f"posible decisión previa en {prior}: {answer}" if language == "es" else f"possible earlier decision in {prior}: {answer}"
    if entry.get("match") == "design_request":
        return (f"ya registrado en el pedido como pedido a Diseño ({prior}): {answer}" if language == "es"
                else f"already registered in the request as a request to Design ({prior}): {answer}")
    return f"ya decidido en {prior}: {answer}" if language == "es" else f"already decided in {prior}: {answer}"


def prefill_lines(entry: dict, gap_id: str, project_id: str, change_id: str, language: str) -> list[str]:
    prior, answer = where(entry, language), _flat(entry.get("answer"))
    es = language == "es"
    match = entry.get("match")
    if match == "suggested":
        return [f"Posible decisión previa en {prior} (sugerida por memoria): {answer}" if es
                else f"Possible earlier decision in {prior} (suggested by memory): {answer}"]
    if match == "design_request":
        return [f"Ya registrado en el pedido como pedido a Diseño ({prior}): {answer}" if es
                else f"Already registered in the request as a request to Design ({prior}): {answer}"]
    command = f"/gaps {project_id} --change {change_id} --id {gap_id} --accept-prior"
    if es:
        return [f"Ya decidido en {prior}: {answer}" + (" (la decisión previa cambió)" if entry.get("changed") else ""),
                f"Si sigue valiendo, confirmalo con `{command}` o con «Estado de decisión: confirmado»; "
                "si cambió, escribí la respuesta nueva."]
    return [f"Already decided in {prior}: {answer}" + (" (the earlier decision changed)" if entry.get("changed") else ""),
            f"If it still holds, confirm it with `{command}` or with \"Decision status: confirmed\"; "
            "if it changed, write the new answer."]


def pre_decided_gaps(project_id: str, change_id: str) -> list[dict[str, str]]:
    """The questions of the change still waiting for the BA to confirm what was already decided."""
    from .changes import change_gaps_path
    from .gaps import parse_gap_rows
    from .workspace import workspace_path

    base = workspace_path(project_id)
    path = change_gaps_path(base, change_id)
    if not path.exists():
        return []
    priors = load_priors(base, change_id)
    return [{"id": row["id"], "prior": str(priors.get(row["id"], {}).get("prior", ""))}
            for row in parse_gap_rows(path.read_text(encoding="utf-8-sig"))
            if str(row.get("status", "")).strip("`").upper() == "PRE_DECIDED"]


def live_prior_answer(project_id: str, change_id: str, entry: dict, live: dict[str, dict] | None = None) -> str | None:
    """What the earlier decision an entry points to says now, or None when it is no longer a decision (reopened, retired)."""
    from .changes import change_language, resolve_scope

    prior = str(entry.get("prior", ""))
    if entry.get("scope"):  # final review I-2: the earlier change's or the project's rules in force now
        rules = _entry_rules(project_id, entry)
        return " ".join(r["statement"] for r in rules) if rules else None
    if live is None:
        from .decision_memory import closed_decisions

        live = {d["id"]: d for d in closed_decisions(project_id, change_id) if d.get("closure", "") in PRIOR_CLOSURES}
    if prior in live:
        return str(live[prior]["answer"])
    change = resolve_scope(project_id, change_id).entry
    decision = (change.get("new_surfaces") or {}).get(prior)
    if entry.get("basis") == "surface" and isinstance(decision, dict) and decision.get("decision") in ("accepted", "declined"):
        return _surface_answer(decision, change_language(project_id, change))
    return None


def reconcile_priors(project_id: str, change_id: str) -> dict[str, list[str]]:
    """The questions that took an earlier decision follow it: a reopened one falls back to OPEN, a re-answered one is refreshed."""
    from .changes import change_gaps_path, change_language, resolve_scope
    from .crosses.record import _save_change_gaps
    from .gaps import parse_gap_rows
    from .workspace import workspace_path

    base = workspace_path(project_id)
    priors = load_priors(base, change_id)
    pending = {k: e for k, e in priors.items() if e.get("match") == "linked" and not e.get("accepted_at") and not e.get("overridden")}
    path = change_gaps_path(base, change_id)
    if not pending or not path.exists():
        return {}
    rows = [g for g in parse_gap_rows(path.read_text(encoding="utf-8-sig")) if g.get("id") != "NONE"]
    by_id = {g["id"]: g for g in rows}
    language = resolve_scope(project_id, change_id).language
    from .decision_memory import closed_decisions

    live = {d["id"]: d for d in closed_decisions(project_id, change_id) if d.get("closure", "") in PRIOR_CLOSURES}
    reopened: list[str] = []
    changed: list[str] = []
    for gap_id, entry in pending.items():
        row = by_id.get(gap_id)
        if row is None or str(row.get("status", "")).strip("`").upper() == "CLOSED":
            continue
        answer = live_prior_answer(project_id, change_id, entry, live)
        if answer is None:
            del priors[gap_id]
            row["resolution_note"] = ""
            if str(row.get("status", "")).strip("`").upper() == PRE_DECIDED:
                row["status"] = "OPEN"
            reopened.append(gap_id)
        elif _flat(answer) != _flat(entry.get("answer")):
            priors[gap_id] = {**entry, "answer": answer, "changed": True}
            row["resolution_note"] = prior_note(priors[gap_id], language)
            changed.append(gap_id)
    if reopened or changed:
        save_priors(base, change_id, priors)
        _save_change_gaps(project_id, change_id, path, rows)
    return {"reopened": reopened, "changed": changed}


# --- the lookup: before a question of the change is opened ----------------------------------------

PRIOR_MEMORY_MIN_SCORE = 0.75
PRIOR_CLOSURES = ("", "answered", "by_decision")  # a question closed any other way decided nothing for another one
_WEAK_PRIORS = ("GAP-SED-", "GAP-SRD-")  # "only in the design" / "no support" answers settle their own claim only
_LINKABLE = ("rule", "criterion", "story", "decision")
_PD = re.compile(r"\bPD-\d+(?:\.\d+)*\b")


@dataclass(frozen=True)
class PriorDecision:
    gap_id: str
    match: str  # linked | suggested
    basis: str  # quote | surface | element | memory
    answer: str
    option: str = ""
    score: float = 0.0
    option_unmapped: bool = False


def candidate_from_claim(gap: dict, claim: dict) -> dict:
    cites = [{"side": str(c.get("side", "")), "source_id": str(c.get("source_id", "")),
              "quote": str(c.get("quote", "")), "line": c.get("line")} for c in claim.get("citations", [])]
    return {"id": str(gap["id"]), "citations": cites, "text": str(claim.get("text", "")), "sources": []}


def candidate_from_gap(gap: dict, sources: list[str]) -> dict:
    text = _flat(f"{gap.get('description', '')} {gap.get('question', '')}")
    return {"id": str(gap["id"]), "citations": [], "text": text, "sources": [str(s) for s in sources if s]}


def pick_memory_match(rows: list[dict], sources: set[str], min_score: float = PRIOR_MEMORY_MIN_SCORE) -> dict | None:
    """The best memory row that is a decision of the change, scores enough and shares a source with the candidate."""
    fit = [r for r in rows if r.get("artifact_type") == "change_decision" and float(r.get("score", 0) or 0) >= min_score
           and set(r.get("trace_ids") or []) & sources]
    return min(fit, key=lambda r: (-float(r["score"]), str(r.get("artifact_id", "")))) if fit else None


def _family(gap_id: str) -> str:
    return gap_id.rpartition("-")[0]


def _linkable(element_id: str) -> bool:
    from .extraction.inventory import match_element_id

    found = match_element_id(element_id)
    return bool(found) and found[1] in _LINKABLE


class _Index:
    """What the lookup reads about a change, once: its decisions, the elements of its request and its surfaces."""

    def __init__(self, project_id: str, change_id: str, decisions: bool = True) -> None:
        self.project_id, self.change_id = project_id, change_id
        self._decisions: list[dict] | None = None if decisions else []
        self._elements: list[dict] | None = None
        self._surfaces: list[tuple[str, dict, set[str]]] | None = None

    @property
    def decisions(self) -> list[dict]:
        if self._decisions is None:
            from .decision_memory import closed_decisions

            self._decisions = sorted(closed_decisions(self.project_id, self.change_id), key=lambda d: d["id"])
        return self._decisions

    @property
    def elements(self) -> list[dict]:
        if self._elements is None:
            from .decision_memory import _pedido_elements

            self._elements = _pedido_elements(self.project_id, self.change_id)
        return self._elements

    def elements_of(self, candidate: dict) -> tuple[list[str], bool]:
        """The linkable request elements a candidate touches, and whether every pedido citation of it sits in one."""
        from .extraction.inventory import element_lines, match_element_id

        found: list[str] = []
        complete = True
        for cite in candidate.get("citations", []):
            if cite.get("side") != "pedido":
                continue
            here: list[str] = []
            if cite.get("line"):
                for element in self.elements:
                    first, last = element_lines(element)
                    if element["source_id"] == cite.get("source_id") and first <= int(cite["line"]) <= last:
                        here.append(str(element["id"]))
            linkable = [e for e in here if _linkable(e)]
            complete = complete and bool(linkable)
            found.extend(linkable)
        named = match_element_id(str(candidate.get("text", "")))
        if named:
            found.append(named[0])
        return [e for e in dict.fromkeys(found) if _linkable(e)], complete

    @property
    def surfaces(self) -> list[tuple[str, dict, set[str]]]:
        """The decided surfaces and the (flattened, lower-case) design quotes each one came from."""
        if self._surfaces is None:
            from .changes import resolve_scope
            from .crosses.record import load_cross
            from .crosses.surfaces import new_surface_candidates
            from .workspace import workspace_path

            change = resolve_scope(self.project_id, self.change_id).entry
            decided = {k: v for k, v in (change.get("new_surfaces") or {}).items()
                       if isinstance(v, dict) and v.get("decision") in ("accepted", "declined")}
            found: list[tuple[str, dict, set[str]]] = []
            if decided:
                record = load_cross(workspace_path(self.project_id), self.change_id, "diseno") or {}
                texts = {name: c["text"] for c in new_surface_candidates(self.project_id, self.change_id)
                         for name in (c["id"], *c["aliases"])}
                for key in sorted(decided):
                    quotes = {_flat(c.get("quote")).lower() for claim in record.get("claims", []) if claim.get("gap") == key
                              for c in claim.get("citations", []) if c.get("side") == "diseno"}
                    if key in texts:
                        quotes.add(_flat(texts[key]).lower())
                    found.append((key, decided[key], {q for q in quotes if q}))
            self._surfaces = found
        return self._surfaces


COVER_RATIO = 0.8


def _overlap(a: Any, b: Any) -> float:
    """How much of the longer text the shorter one is, when it sits inside it (0 when it does not)."""
    a, b = _flat(a).lower(), _flat(b).lower()
    if not a or not b:
        return 0.0
    short, long = sorted((a, b), key=len)
    return len(short) / len(long) if short in long else 0.0


def _cite_matched(mine: dict, theirs: dict) -> bool:
    """The two quotes are the same text (one covers at least COVER_RATIO of the other), whatever line they sit on."""
    return _overlap(mine.get("quote"), theirs.get("quote")) >= COVER_RATIO


def _quote_link(candidate: dict, decision: dict) -> bool:
    """The prior decided on a statement the candidate is about: one of its pedido citations (any, if none is pedido) is the same quote."""
    citations = candidate.get("citations", [])
    mine = [c for c in citations if c.get("side") == "pedido"] or citations
    return any(_cite_matched(c, t) for c in mine for t in decision.get("citations", []))


def _surface_answer(decision: dict, language: str) -> str:
    es = language == "es"
    name = _flat(decision.get("name"))
    if decision.get("decision") == "accepted":
        kind = _flat(decision.get("type"))
        return f"Aceptada como superficie nueva: {kind} «{name}»" if es else f"Accepted as a new surface: {kind} “{name}”"
    reason = _flat(decision.get("reason"))
    return ("Descartada como superficie nueva" if es else "Declined as a new surface") + (f": {reason}" if reason else "")


def carry_option(gap_id: str, candidate: dict, decision: dict) -> tuple[str, bool]:
    """The option letter of an earlier answer for the new question, and whether it could not be carried.

    In a contradiction `A` is "the first quote governs" and `B` "the second": when the new question quotes the same
    statements in the other order the letter follows the statement the earlier answer chose. A letter that cannot be
    pointed at a quote of the new question is not carried (the flag makes `--accept-prior` refuse).
    """
    letter = str(decision.get("option", "")).strip().upper()
    if not letter or not gap_id.startswith("GAP-CON-") or letter not in ("A", "B"):
        return str(decision.get("option", "")), False
    before = [c for c in decision.get("citations", []) if c.get("side") == "pedido"]
    now = [c for c in candidate.get("citations", []) if c.get("side") == "pedido"]
    if len(before) != 2 or len(now) != 2:
        return "", True
    for position, cite in enumerate(now):
        if _cite_matched(before[ord(letter) - ord("A")], cite):
            return chr(ord("A") + position), False
    return "", True


def find_prior_decision(project_id: str, change_id: str, candidate: dict, _index: _Index | None = None) -> PriorDecision | None:
    """The earlier decision that already answers a question about to be opened: a direct link first, then memory."""
    index = _index or _Index(project_id, change_id)
    gap_id = str(candidate.get("id", ""))
    decisions = [d for d in index.decisions if d["id"] != gap_id and d.get("closure", "") in PRIOR_CLOSURES
                 and (_family(d["id"]) == _family(gap_id) or not d["id"].startswith(_WEAK_PRIORS))]

    def carried(decision: dict) -> str:
        return carry_option(gap_id, candidate, decision)[0] if _family(decision["id"]) == _family(gap_id) else ""

    def unmapped(decision: dict) -> bool:
        return _family(decision["id"]) == _family(gap_id) and carry_option(gap_id, candidate, decision)[1]

    for decision in decisions:  # (a) the same quote
        if _quote_link(candidate, decision):
            return PriorDecision(decision["id"], "linked", "quote", decision["answer"], carried(decision),
                                 option_unmapped=unmapped(decision))
    mine = {_flat(c.get("quote")).lower() for c in candidate.get("citations", []) if c.get("side") == "diseno" and c.get("quote")}
    if mine and gap_id.startswith("GAP-SED-"):  # (b) a surface already decided
        for key, decision, quotes in index.surfaces:
            if mine & quotes:
                from .changes import change_language, resolve_scope

                language = resolve_scope(project_id, change_id).language
                return PriorDecision(key, "linked", "surface", _surface_answer(decision, language))
    named, complete = index.elements_of(candidate)
    wanted = set(named)
    if wanted and complete:  # (c) every element the candidate touches is one the prior decided on
        for decision in decisions:
            if wanted <= {e for e in decision["elements"] if _linkable(e)}:
                return PriorDecision(decision["id"], "linked", "element", decision["answer"], carried(decision),
                                     option_unmapped=unmapped(decision))
    sources = set(candidate.get("sources") or []) or {str(c["source_id"]) for c in candidate.get("citations", []) if c.get("source_id")}
    query = " ".join(_flat(c.get("quote")) for c in candidate.get("citations", []) if c.get("quote")) or _flat(candidate.get("text"))
    if change_id is None or not decisions or not sources or not query:
        return None  # the project's decisions are not indexed in memory: only the direct links apply
    from .memory import ContextBroker

    rows = ContextBroker(project_id).retrieve(query, "decision", limit=5, artifact_type="change_decision",
                                              trace_id=change_id, recency_weight=0.0)
    row = pick_memory_match(rows, sources)
    if row is None:
        return None
    found = str(row["artifact_id"]).removeprefix(f"DECISION-{change_id}-")
    decision = next((d for d in decisions if d["id"] == found), None)
    if decision is None:
        return None
    return PriorDecision(found, "suggested", "memory", decision["answer"], carried(decision), float(row["score"]),
                         option_unmapped=unmapped(decision))


def design_request_ref(project_id: str, change_id: str, claim: dict) -> dict | None:
    """The `PD-nn` of the request that already asks Design for what a divergence claim reports, with its text."""
    if claim.get("tag") != "divergencia":
        return None
    from .extraction.inventory import _LIST_MARKER, element_lines

    pd_elements = [e for e in _Index(project_id, change_id, decisions=False).elements if _PD.fullmatch(str(e["id"]))]

    def result(element: dict) -> dict:
        return {"ref": str(element["id"]), "text": _LIST_MARKER.sub("", _flat(element.get("excerpt")), count=1)[:160]}

    for cite in claim.get("citations", []):
        if cite.get("side") != "pedido" or not cite.get("line"):
            continue
        for element in pd_elements:
            first, last = element_lines(element)
            if element["source_id"] == cite.get("source_id") and first <= int(cite["line"]) <= last:
                return result(element)
    named = _PD.search(str(claim.get("text", "")))
    if not named:
        return None
    element = next((e for e in pd_elements if e["id"] == named.group(0)), None)
    return result(element) if element else None


def apply_prior_decisions(project_id: str, change_id: str, gaps: list[dict], candidates: dict[str, dict],
                          refs: dict[str, dict] | None = None) -> dict[str, dict]:
    """Settle the new questions of a change against what was already decided; writes the side file."""
    from .changes import change_language, resolve_scope
    from .workspace import workspace_path

    if not gaps:
        return {}
    base = workspace_path(project_id)
    language = resolve_scope(project_id, change_id).language
    es = language == "es"
    priors = load_priors(base, change_id)
    index = _Index(project_id, change_id)
    new: dict[str, dict] = {}
    for gap in gaps:
        gap_id = str(gap["id"])
        if gap_id in priors or gap_id in new:
            continue  # an entry that exists is never overwritten
        candidate = candidates.get(gap_id)
        found = find_prior_decision(project_id, change_id, candidate, _index=index) if candidate else None
        ref = (refs or {}).get(gap_id)
        if found is not None:
            entry = {"prior": found.gap_id, "match": found.match, "basis": found.basis, "answer": found.answer,
                     "option": found.option, **({"score": found.score} if found.match == "suggested" else {}),
                     **({"option_unmapped": True} if found.option_unmapped else {})}
        elif ref:
            quoted = f"{ref['ref']}: «{ref['text']}»" if es else f"{ref['ref']}: “{ref['text']}”"
            entry = {"prior": ref["ref"], "match": "design_request", "basis": "pd", "option": "B",
                     "answer": f"Rige el pedido; Diseño ajusta según {quoted}" if es
                     else f"The request governs; Design adjusts per {quoted}"}
        else:
            continue
        if entry["match"] == "linked":
            gap["resolution_note"] = prior_note(entry, language)
            if str(gap.get("severity", "")).strip("`").lower() != "critical":
                gap["status"] = PRE_DECIDED  # a critical question keeps blocking: the prior is only prefilled
        new[gap_id] = entry
    if new:
        save_priors(base, change_id, {**priors, **new})
    return new
