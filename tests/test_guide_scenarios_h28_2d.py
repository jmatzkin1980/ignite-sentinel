"""IMP-451 (0.50.0, H28 2d): one command numbers changes (`CHG-nnn`), every event is `EVT-nnn`, keys stay stable.

Today four paths still spend change numbers on events ("ghost" `CHG` ids): the answer records of a change
(`/resolve-gaps --change`), the refinement of a change (`/refine-backlog --change`), a story marked Stale and an acceptance
criteria delta. `ids.next_id` takes the highest number of the prefix over the whole graph, so each ghost pushes the next
real change: the guide shows `"refinement_id": "CHG-006"` (page 08) and "here the change is `CHG-003`" (page 12).

The walks run the guide's Compras / supplier registration project (ALTA_PROV) through real commands, JSON memory index:

- H28-21 (change, en): project with backlog, a change answered with `Affects`, derived and refined, then a second change.
- H28-22 (project with backlog, en): a Ready story, a second acceptance answer (criteria delta), a `/sync` note that
  touches a spec unit (Stale stories), then the first change: it must be `CHG-001`.
- H28-23 (keys, same walks): `event_id` beside `resolution_id` / `refinement_id`, `last_event_id` beside `last_change_id`,
  same value, for one version (Decisions of Jose 2026-12-04: P1 the keys renamed in 0.43.0/0.44.0 stay as they are; P2 the
  old names leave in 0.51.0).
- H28-24 (es): a Spanish change over a project with stories; `/backlog --change` marks a project story Stale.
- H28-25 (guard): no `add_node` outside `sentinel/changes.py` can number `CHG` (a static scan; no walk proves "no other path").

Controls (what the walk must keep exercising after the fix) carry no mark; the desired behaviour carries
`@expected_defect("H28-2x")` until the task that fixes it removes the mark. Fields and ids only, never bytes.
"""
from __future__ import annotations

import ast
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from sentinel.changes import list_changes
from sentinel.core.graph import load_graph
from tests.guide_paths import ROOT, expected_defect
from tests.inc9d_support import FX, P, JsonBackend, build_to_backlog, cli, ok, stage

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

INPUTS = ROOT / "tests" / "fixtures" / "h28_2d" / "inputs"
EVENT_TYPES = ("story_staleness", "acceptance_criteria_delta", "backlog_refinement", "story_status_change")
CHANGE_FILES_EN = ["change_modify_request_en.md", "change_modify_scope_en.md", "change_modify_answers_en.md",
                   "change_modify_rules_affects_en.md"]
CHANGE_FILES_ES = ["cambio_delegacion_es.md", "cambio_borde_es.md", "cambio_respuestas_es.md", "cambio_reglas_es.md"]


def numbered() -> dict[str, str]:
    """`{id: type}` of the graph nodes numbered CHG or EVT."""
    return {str(n["id"]): str(n["type"]) for n in load_graph(P)["nodes"] if str(n["id"]).startswith(("CHG-", "EVT-"))}


def chg_ids() -> list[str]:
    return sorted(node_id for node_id in numbered() if node_id.startswith("CHG-"))


def types_numbered(prefix: str) -> set[str]:
    return {node_type for node_id, node_type in numbered().items() if node_id.startswith(prefix + "-")}


def point_refinement_at_its_unit(name: str, change_id: str) -> None:
    """The proposal cites a confirmed answer; its unit number depends on the units before it, so read it from the specs."""
    path = Path("input") / name
    draft = json.loads(path.read_text(encoding="utf-8"))
    quote = draft["proposals"][0]["citations"][0]
    units = sorted((Path("workspaces") / P / "03_specs" / change_id / "units").glob("SPEC-U-*.md"))
    draft["proposals"][0]["source_units"] = [next(u.stem for u in units if quote in u.read_text(encoding="utf-8"))]
    path.write_text(json.dumps(draft, indent=2), encoding="utf-8")


def open_and_derive_change(files: list[str]) -> tuple[str, list[dict], dict]:
    """`/ingest --change`, its answers, then `/brief`, `/specs`, `/backlog --change`. Returns (id, answers, backlog)."""
    change_id = ok("ingest", P, "--source", f"input/{files[0]}", "--change").json["change_id"]
    answers = [ok("resolve-gaps", P, "--source", f"input/{name}", "--change", change_id).json for name in files[1:]]
    for command in ("brief", "specs"):
        ok(command, P, "--change", change_id)
    return change_id, answers, ok("backlog", P, "--change", change_id).json


class _Walk(unittest.TestCase):
    """One walk per class, in its own folder (the current folder while the class runs); tests only read."""

    r: dict

    @classmethod
    def walk(cls) -> None:
        raise NotImplementedError

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._old = Path.cwd()
        cls._dir = Path(tempfile.mkdtemp(prefix=f"sentinel_{cls.__name__}_"))
        os.chdir(cls._dir)
        cls.r = {}
        try:
            cls.walk()
        except BaseException:
            os.chdir(cls._old)
            shutil.rmtree(cls._dir, ignore_errors=True)
            raise

    @classmethod
    def tearDownClass(cls) -> None:
        os.chdir(cls._old)
        shutil.rmtree(cls._dir, ignore_errors=True)
        super().tearDownClass()


class TestChangeEventsAreEvents(_Walk):
    """H28-21 and H28-23 (change side): pages 08 and 12, a change over a project that has stories."""

    @classmethod
    def walk(cls) -> None:
        stage(CHANGE_FILES_EN)
        stage(["change_refinement_delegate_en.json", "change_second_request_en.md"], INPUTS)
        build_to_backlog()
        ok("quality", P)
        r = cls.r
        r["change"], r["answers"], r["backlog"] = open_and_derive_change(CHANGE_FILES_EN)
        point_refinement_at_its_unit("change_refinement_delegate_en.json", r["change"])
        r["refine"] = ok("refine-backlog", P, "--source", "input/change_refinement_delegate_en.json", "--change", r["change"]).json
        r["second"] = ok("ingest", P, "--source", "input/change_second_request_en.md", "--change").json["change_id"]
        r["validate"] = cli("validate", P)
        r["nodes"], r["listed"] = numbered(), sorted(list_changes(P))

    def test_the_walk_reaches_every_ghost_path(self) -> None:
        """Control: the first change is CHG-001, it stales the project story it affects, and its refinement is accepted."""
        self.assertEqual(self.r["change"], "CHG-001")
        self.assertEqual(self.r["backlog"]["stale"], ["US-001"])
        self.assertEqual(self.r["refine"]["accepted"], ["BREF-001"])
        self.assertTrue({"story_staleness", "backlog_refinement"} <= set(self.r["nodes"].values()))
        self.assertEqual((self.r["validate"].code, self.r["validate"].json["verdict"]), (0, "VALID"), self.r["validate"].json["findings"])

    @expected_defect("H28-21")
    def test_the_second_change_is_chg_002(self) -> None:
        self.assertEqual(self.r["second"], "CHG-002", "events of the first change spent change numbers")

    @expected_defect("H28-21")
    def test_only_changes_are_numbered_chg(self) -> None:
        self.assertEqual(self.r["listed"], ["CHG-001", "CHG-002"])
        self.assertEqual({k: v for k, v in self.r["nodes"].items() if k.startswith("CHG-")}, {"CHG-001": "change", "CHG-002": "change"})

    @expected_defect("H28-21")
    def test_answers_and_refinement_of_a_change_are_events(self) -> None:
        for answer in self.r["answers"]:
            self.assertRegex(str(answer.get("event_id")), r"^EVT-\d{3}$", answer)
        self.assertRegex(str(self.r["refine"].get("event_id")), r"^EVT-\d{3}$")
        self.assertEqual(types_numbered("CHG"), {"change"})

    @expected_defect("H28-23")
    def test_answer_keys_of_a_change(self) -> None:
        """`event_id` and `resolution_id`, same value; `change_id` is still the change."""
        for answer in self.r["answers"]:
            self.assertEqual(answer["change_id"], "CHG-001")
            self.assertIn("event_id", answer)
            self.assertEqual(answer["resolution_id"], answer["event_id"])

    @expected_defect("H28-23")
    def test_refinement_keys_of_a_change(self) -> None:
        self.assertEqual(self.r["refine"]["change_id"], "CHG-001")
        self.assertIn("event_id", self.r["refine"])
        self.assertEqual(self.r["refine"]["refinement_id"], self.r["refine"]["event_id"])


class TestProjectEventsSpendNoChangeNumber(_Walk):
    """H28-22 and H28-23 (project side): the walk of page 11 with a backlog, then the first change (page 12's variant)."""

    @classmethod
    def walk(cls) -> None:
        stage(["sync_note_board_en.md", "sync_analysis_board_en.json", "sync_answer_acceptance_en.md", "refinement_alta_en.json",
               "change_modify_request_en.md"])
        stage(["sync_unit_note_en.md"], INPUTS)
        build_to_backlog()
        ok("quality", P)
        r = cls.r
        ok("story-status", P, "--story", "US-001", "--set", "Ready")  # freezes its criteria
        sync = ok("sync", P, "--source", "input/sync_note_board_en.md", "--analysis", "input/sync_analysis_board_en.json").json
        ok("gaps", P, "--id", sync["change_analysis"]["opened"][0], "--disposition", "accepted")
        ok("resolve-gaps", P, "--source", "input/sync_answer_acceptance_en.md")  # the second acceptance answer
        ok("specs", P)
        r["backlog"] = ok("backlog", P).json
        ok("backlog-status", P)
        ok("trace", P, "--reviewed", sync["event_id"], "--reason", "the board note was applied as the second acceptance answer")
        r["refine"] = ok("refine-backlog", P, "--source", "input/refinement_alta_en.json").json
        r["sync"] = ok("sync", P, "--source", "input/sync_unit_note_en.md").json
        r["status"] = ok("status", P, "--full").json
        try:
            from sentinel.mcp import run_cli
        except ImportError as missing:  # pragma: no cover - the MCP module ships with the runtime
            r["mcp_status"] = f"sentinel.mcp does not import: {missing}"
        else:
            r["mcp_status"] = run_cli(["status", P, "--full"])  # what the sentinel_status tool returns with full=true
        r["change"] = ok("ingest", P, "--source", "input/change_modify_request_en.md", "--change").json["change_id"]
        r["validate"] = cli("validate", P)
        r["nodes"] = numbered()

    def test_the_walk_reaches_the_delta_and_the_stale_story(self) -> None:
        """Control: the replaced Ready story gives a criteria delta and the note stales the story of SPEC-U-002."""
        self.assertEqual(self.r["backlog"]["replaced_stories"], {"US-001": "US-002"})
        self.assertEqual(self.r["sync"]["staleness"]["stale_stories"], ["US-002"])
        self.assertTrue({"story_staleness", "acceptance_criteria_delta"} <= set(self.r["nodes"].values()))
        self.assertEqual((self.r["validate"].code, self.r["validate"].json["verdict"]), (0, "VALID"), self.r["validate"].json["findings"])

    @expected_defect("H28-22")
    def test_the_first_change_is_chg_001(self) -> None:
        self.assertEqual(self.r["change"], "CHG-001", "the delta and the Stale mark spent change numbers (page 12: CHG-003)")

    @expected_defect("H28-22")
    def test_the_delta_and_the_stale_mark_are_events(self) -> None:
        self.assertEqual(types_numbered("CHG"), {"change"})
        self.assertTrue({"story_staleness", "acceptance_criteria_delta"} <= types_numbered("EVT"))

    @expected_defect("H28-23")
    def test_refinement_keys_of_a_project(self) -> None:
        self.assertRegex(str(self.r["refine"].get("event_id")), r"^EVT-\d{3}$")
        self.assertEqual(self.r["refine"]["refinement_id"], self.r["refine"]["event_id"])

    @expected_defect("H28-23")
    def test_status_names_the_last_event_with_both_keys(self) -> None:
        status = self.r["status"]
        self.assertEqual(status["last_change_id"], self.r["sync"]["event_id"], "control: the last event is the last /sync")
        self.assertIn("last_event_id", status)
        self.assertEqual(status["last_event_id"], status["last_change_id"])

    @expected_defect("H28-23")
    def test_the_mcp_status_tool_returns_the_same_two_keys(self) -> None:
        payload = self.r["mcp_status"]
        if isinstance(payload, str):
            self.skipTest(payload)
        self.assertEqual(payload["exit_code"], 0, payload)
        output = payload["output"]
        self.assertEqual(output["last_change_id"], self.r["status"]["last_change_id"], "control: the tool runs the same /status")
        self.assertIn("last_event_id", output)
        self.assertEqual(output["last_event_id"], output["last_change_id"])


class TestSpanishChangeStalesAsAnEvent(_Walk):
    """H28-24: the same delegation change in Spanish over a Spanish project with stories (one run per language)."""

    @classmethod
    def walk(cls) -> None:
        build_to_backlog("request_alta_es.md", "answers_alta_es.md")
        ok("quality", P)
        stage([*CHANGE_FILES_ES, "cambio_segundo_es.md"], INPUTS)
        r = cls.r
        r["change"], r["answers"], r["backlog"] = open_and_derive_change(CHANGE_FILES_ES)
        r["validate"] = cli("validate", P)
        r["nodes_before_second"] = numbered()
        r["second"] = ok("ingest", P, "--source", "input/cambio_segundo_es.md", "--change").json["change_id"]

    def test_the_change_stales_the_story_it_modifies(self) -> None:
        """Control: `Afecta: US-001` on a MODIFIED rule marks the Draft project story Stale."""
        self.assertEqual(self.r["change"], "CHG-001")
        self.assertEqual(self.r["backlog"]["stale"], ["US-001"])
        self.assertIn("story_staleness", self.r["nodes_before_second"].values())
        self.assertEqual((self.r["validate"].code, self.r["validate"].json["verdict"]), (0, "VALID"), self.r["validate"].json["findings"])

    @expected_defect("H28-24")
    def test_the_stale_mark_of_a_change_is_an_event(self) -> None:
        stale = [node_id for node_id, node_type in self.r["nodes_before_second"].items() if node_type == "story_staleness"]
        self.assertTrue(stale and all(node_id.startswith("EVT-") for node_id in stale), stale)

    @expected_defect("H28-24")
    def test_no_chg_besides_the_change(self) -> None:
        self.assertEqual([k for k in self.r["nodes_before_second"] if k.startswith("CHG-")], ["CHG-001"])
        self.assertEqual(self.r["second"], "CHG-002")


# --- H28-25: only changes.py numbers CHG ----------------------------------------------------------------------------
SENTINEL = ROOT / "sentinel"
OWNER = "changes.py"
CHANGE_NAMES = {"CHANGE_PREFIX"}  # the constant 0.50.0 adds in sentinel/ids.py for the change prefix
EVENT_NAMES = {"EVENT_PREFIX"}


def _prefix_can_be_chg(node: ast.AST | None, function: ast.AST | None) -> str:
    """'yes', 'no' or 'unknown': can this `prefix` argument of `add_node` evaluate to "CHG"?"""
    if node is None:
        return "unknown"
    if isinstance(node, ast.Constant):
        return "yes" if node.value == "CHG" else "no"
    if isinstance(node, ast.IfExp):
        branches = {_prefix_can_be_chg(node.body, function), _prefix_can_be_chg(node.orelse, function)}
        return "yes" if "yes" in branches else ("unknown" if "unknown" in branches else "no")
    name = node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None
    if name in CHANGE_NAMES:
        return "yes"
    if name in EVENT_NAMES:
        return "no"
    if (isinstance(node, ast.Name) and isinstance(function, ast.FunctionDef) and function.name == "add_node"
            and node.id in {a.arg for a in function.args.args}):
        return "no"  # the facade passes its own `prefix` parameter through (core/graph.py)
    if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "prefix_for_node_type":
        from sentinel.ids import prefix_for_node_type

        arg = node.args[0] if node.args else None
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return "yes" if prefix_for_node_type(arg.value) == "CHG" else "no"
    return "unknown"


def add_node_calls_that_can_number_chg() -> list[tuple[str, int, str, str]]:
    """`[(file, line, prefix source, yes|unknown)]` of every `add_node(...)` call in `sentinel/` whose prefix can be CHG."""
    found = []
    for path in sorted(SENTINEL.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
            if getattr(call.func, "id", getattr(call.func, "attr", None)) != "add_node":
                continue
            prefix = call.args[1] if len(call.args) > 1 else next((k.value for k in call.keywords if k.arg == "prefix"), None)
            owner = next((f for f in reversed(functions) if f.lineno <= call.lineno <= (f.end_lineno or f.lineno)), None)
            verdict = _prefix_can_be_chg(prefix, owner)
            if verdict != "no":
                found.append((path.relative_to(SENTINEL).as_posix(), call.lineno, ast.unparse(prefix) if prefix else "?", verdict))
    return found


class TestOnlyChangesNumberChg(unittest.TestCase):
    def test_the_scan_reads_each_kind_of_prefix(self) -> None:
        """Control of the scanner itself, on code written here."""
        source = ("def f(cid):\n    add_node(p, 'CHG', 'change', x, t)\n    add_node(p, 'CHG' if cid else 'EVT', 't', x, t)\n"
                  "    add_node(p, ids.CHANGE_PREFIX, 't', x, t)\n    add_node(p, EVENT_PREFIX, 't', x, t)\n"
                  "    add_node(p, 'EVT', 't', x, t)\n    add_node(p, prefix_for_node_type('change'), 't', x, t)\n"
                  "    add_node(p, somewhere, 't', x, t)\n")
        tree = ast.parse(source)
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "add_node"]
        verdicts = [_prefix_can_be_chg(call.args[1], tree.body[0]) for call in sorted(calls, key=lambda c: c.lineno)]
        self.assertEqual(verdicts, ["yes", "yes", "yes", "no", "no", "yes", "unknown"])

    def test_changes_py_numbers_the_change(self) -> None:
        """Control: `/ingest --change` is still the one place that numbers a change."""
        self.assertIn(OWNER, {name for name, *_ in add_node_calls_that_can_number_chg()})

    @expected_defect("H28-25")
    def test_no_other_add_node_can_number_chg(self) -> None:
        others = [call for call in add_node_calls_that_can_number_chg() if call[0] != OWNER]
        self.assertEqual(others, [], "only sentinel/changes.py numbers CHG; every event is EVT")


if __name__ == "__main__":
    unittest.main()
