"""H29-07 (final fix wave I-1): a rule written once because its twin was word for word the same is never lost silently.

A gap answer and an extraction row with the same statement are one rule: only one row is written (the survivor) and the other
source's confirmed decision is kept here as a link `{survivor, kind, ...}` in `state.json` (`rule_twins`). When the survivor
leaves the table (an extraction row rejected or re-confirmed with other wording) or goes out of force (replaced or retired by an
answer), the twin is written back as a row of its own: it stays decided. `restore` runs wherever the overlap screen runs.
"""
from __future__ import annotations

import re
from typing import Any

STATE_KEY = "rule_twins"
RETIRED_KEY = "rule_twins_retired"  # twins that shared the fate of a survivor an answer retired (listed in the commands' results)
GAP_TWIN = "gap"  # the twin is a gap-answer rule; the survivor is an extraction row
EXTRACTION_TWIN = "extraction"  # the twin is an extraction statement; the survivor is a gap-answer rule


def links(project_id: str) -> list[dict[str, Any]]:
    from .workspace import read_state

    stored = read_state(project_id, {}).get(STATE_KEY, [])
    return [item for item in stored if isinstance(item, dict)] if isinstance(stored, list) else []


def retired_log(project_id: str) -> list[dict[str, str]]:
    from .workspace import read_state

    stored = read_state(project_id, {}).get(RETIRED_KEY, [])
    return [item for item in stored if isinstance(item, dict)] if isinstance(stored, list) else []


def retired_since(project_id: str, count: int) -> list[dict[str, str]]:
    """The twins retired after the log had `count` entries (a command takes `len(retired_log)` first and lists the rest)."""
    return retired_log(project_id)[count:]


def settle_retired(project_id: str) -> list[dict[str, str]]:
    """An identical twin shares its survivor's fate when an answer retired the survivor with nothing in its place.

    A `Delta: REMOVED` (explicit retirement) or a BA answer to a question that named the survivor retires the rule the BA decided
    about; the twin said the same word for word, so it is retired alongside (same `retired_by`) instead of coming back in force.
    Nothing is written for it (it never had a row, so it builds no story); the link is dropped and the twin is logged. Only a
    survivor that left the table or was replaced (an extraction row rejected or reworded, a rule an answer replaced) writes the
    twin back (`restore`). Returns the twins retired now."""
    from .compilers.specs import rules_out_of_force
    from .coverage_question import _requirement_rows
    from .workspace import update_state

    found = links(project_id)
    if not found:
        return []
    rows = _requirement_rows(project_id)
    known = {str(r.get("id", "")) for r in rows}
    out = rules_out_of_force(project_id, rows, reconcile=False)
    gone: list[dict[str, Any]] = []
    for link in found:
        why = out.get(str(link["survivor"]), {})
        if str(link["survivor"]) in known and why.get("retired_by") and not why.get("replaced_by"):
            gone.append(link)
    if not gone:
        return []
    entries = [{"rule": str(i["survivor"]), "statement": str(i["statement"]), "retired_by": str(out[str(i["survivor"])]["retired_by"])}
               for i in gone]
    update_state(project_id, **{STATE_KEY: [i for i in found if i not in gone], RETIRED_KEY: [*retired_log(project_id), *entries]})
    return entries


def record(project_id: str, link: dict[str, Any]) -> None:
    """Remember a twin; the same link is never stored twice."""
    from .workspace import update_state

    found = links(project_id)
    key = (link["survivor"], link["kind"], link["statement"], link.get("gap", ""), link.get("element", ""))
    if any((i.get("survivor"), i.get("kind"), i.get("statement"), i.get("gap", ""), i.get("element", "")) == key for i in found):
        return
    update_state(project_id, **{STATE_KEY: [*found, link]})


def _insert_row(project_id: str, line: str) -> None:
    from .change_requirements import PROJECT_TABLE_HEADER, _PROJECT_HEADING, change_requirements_path
    from .core.io import write_text
    from .workspace import workspace_path

    path = change_requirements_path(workspace_path(project_id), None)
    lines = path.read_text(encoding="utf-8").split("\n") if path.is_file() else []
    heading = next((n for n, text in enumerate(lines) if text.strip() == _PROJECT_HEADING), None)
    if heading is None:
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", _PROJECT_HEADING, "", *PROJECT_TABLE_HEADER, line, ""]
    else:
        end = next((n for n in range(heading + 1, len(lines)) if lines[n].startswith("## ")), len(lines))
        last = max((n for n in range(heading + 1, end) if lines[n].startswith("|")), default=None)
        if last is None:
            lines[heading + 1:heading + 1] = ["", *PROJECT_TABLE_HEADER, line]
        else:
            lines.insert(last + 1, line)
    write_text(path, "\n".join(lines))


def _write_gap_twin(project_id: str, link: dict[str, Any]) -> str:
    from .change_requirements import change_requirements_path, next_ears_index
    from .core.graph import add_node
    from .workspace import workspace_path

    base = workspace_path(project_id)
    req_id = f"REQ-EARS-{next_ears_index(base):03d}"
    statement = " ".join(str(link["statement"]).split()).replace("|", "\\|")
    _insert_row(project_id, f"| {req_id} | {link['pattern']} | {statement} | `{link['gap']}` / `{link['record']}` |")
    add_node(project_id, "REQ", "ears_requirement", change_requirements_path(base, None),
             f"{req_id} ({link['pattern']}) from {link['gap']}", status="confirmed", domain="product")
    return req_id


def _write_extraction_twin(project_id: str, link: dict[str, Any]) -> str:
    from .change_requirements import reconcile_project_extraction_ears
    from .coverage_question import already_answered
    from .extraction.proposals import load_proposals
    from .workspace import workspace_path

    item = load_proposals(workspace_path(project_id), None)["items"].get(link["element"])
    if not item or item.get("status") != "confirmed" or item.get("treatment") != "requisito":
        return ""  # the element was rejected or reopened: nothing to write back
    statements, _same = already_answered(project_id, item.get("statements") or [], link["element"], str(link.get("cite", "")),
                                         bool(item.get("a_confirmar")))
    added = reconcile_project_extraction_ears(project_id, link["element"], statements, str(link.get("cite", "")),
                                              bool(item.get("a_confirmar")))["added"]
    return added[0] if added else ""


def _gap_of(rows: list[dict[str, Any]], rule_id: str) -> str:
    from .compilers.specs import _EARS_SOURCE_RE

    row = next((r for r in rows if str(r.get("id")) == rule_id), {})
    found = _EARS_SOURCE_RE.match(str(row.get("source", "")).strip())
    return found.group(1) if found else ""


def restore(project_id: str) -> list[dict[str, str]]:
    """Write back the twin of every survivor that left the table or went out of force.

    Returns `{"survivor", "twin" (the new row), "replacer" (the in-force rule that replaced the survivor), "key"}` for each twin
    written back after an answer replaced its survivor: the caller asks about the twin and its replacer."""
    from .compilers.specs import rules_out_of_force
    from .coverage_question import _requirement_rows
    from .workspace import update_state

    settle_retired(project_id)  # a twin whose survivor an answer retired is retired too, never written back
    found = links(project_id)
    if not found:
        return []
    rows = _requirement_rows(project_id)
    known = {str(r.get("id", "")) for r in rows}
    out = rules_out_of_force(project_id, rows, reconcile=False)
    restored: list[dict[str, str]] = []
    keep: list[dict[str, Any]] = []
    for link in found:
        survivor = str(link["survivor"])
        why = out.get(survivor, {})
        if survivor in known and not why.get("replaced_by"):
            keep.append(link)
            continue
        twin = _write_gap_twin(project_id, link) if link["kind"] == GAP_TWIN else _write_extraction_twin(project_id, link)
        replacer = str(why.get("replaced_by") or "")
        if twin and replacer and replacer in known and replacer not in out:
            gap_id = link.get("gap") or _gap_of(rows, survivor)
            restored.append({"survivor": survivor, "twin": twin, "replacer": replacer, "key": str(gap_id or "GAP-RULES")})
    if len(keep) != len(found):  # links recorded meanwhile (a write-back dropped again) are kept as they are
        update_state(project_id, **{STATE_KEY: [i for i in links(project_id) if i in keep or i not in found]})
    return restored


_EXTRACTION_SOURCE = re.compile(r"^`?EXT:([^`\s/]+)`?\s*/\s*`?([^`]*?)`?\s*$")


def _remove_row(project_id: str, rule_id: str) -> bool:
    from .change_requirements import change_requirements_path
    from .core.io import write_text
    from .workspace import workspace_path

    path = change_requirements_path(workspace_path(project_id), None)
    lines = path.read_text(encoding="utf-8").split("\n") if path.is_file() else []
    kept = [line for line in lines if not line.startswith(f"| {rule_id} |")]
    if len(kept) == len(lines):
        return False
    write_text(path, "\n".join(kept))
    return True


def absorb(project_id: str, survivor: dict[str, Any], twin: dict[str, Any]) -> bool:
    """Review I-1 (0.54.0): two rows in force with the same statement are one rule; the newer one leaves the table as a twin.

    Same treatment `already_extracted` / `already_answered` give at write time: the older row survives, the newer one is
    remembered as a link (so it comes back if the survivor leaves) and no second story is built from it. Rows are
    `{id, statement, source, pattern}`. Returns True when the twin was taken out."""
    from .compilers.specs import _EARS_SOURCE_RE

    by_gap = _EARS_SOURCE_RE.match(str(twin.get("source", "")).strip())
    by_element = _EXTRACTION_SOURCE.match(str(twin.get("source", "")).replace(" / `a_confirmar`", "").strip())
    if by_gap:
        link = {"kind": GAP_TWIN, "survivor": str(survivor["id"]), "gap": by_gap.group(1), "record": by_gap.group(2),
                "statement": str(twin["statement"]), "pattern": str(twin.get("pattern", ""))}
    elif by_element:
        link = {"kind": EXTRACTION_TWIN, "survivor": str(survivor["id"]), "element": by_element.group(1),
                "statement": str(twin["statement"]), "cite": by_element.group(2)}
    else:
        return False
    if not _remove_row(project_id, str(twin["id"])):
        return False
    record(project_id, link)
    return True
