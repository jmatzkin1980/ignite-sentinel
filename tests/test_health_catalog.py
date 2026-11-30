"""IMP-443 (H28 inc 1a): the catalog of health findings is complete, and says what each surface does today.

`sentinel/health_catalog.py` names every finding `/health` can produce with its class, scope and how `/status`, `/next`,
`/validate`, `/health` and the DIRTY gate of `/quality` read it. These tests keep that table honest: a producer that
appears without an entry fails the static check, a real finding nobody classified fails the driven one, and the `reads`
column is compared with what the CLI really does on the made-up Compras workspace.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import unittest
from pathlib import Path

from sentinel import health as health_module
from sentinel.core.graph import load_graph, save_graph
from sentinel.core.paths import workspace_path
from sentinel.health import collect_health, health_fixes
from sentinel.health_catalog import BY_CODE, CATALOG, CLASSES, SCOPES, SURFACES, classify, disagreements
from sentinel.workspace import read_json, state_path, update_state
from tests.inc9d_support import JsonBackend, P, build_to_backlog, cli, ok, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
SENTINEL = Path(health_module.__file__).parent
FIX_KINDS = {"reindex", "gaps", "feedback", "stale", "chain", "review", "other"}


def producer_sites() -> set[str]:
    """What `collect_health` appends to `findings`/`warnings`: the text of an f-string, the function called or the variable extended."""
    tree = ast.parse((SENTINEL / "health.py").read_text(encoding="utf-8"))
    func = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "collect_health")
    sites: set[str] = set()
    for call in (n for n in ast.walk(func) if isinstance(n, ast.Call)):
        target = call.func
        if not (isinstance(target, ast.Attribute) and target.attr in {"append", "extend"} and isinstance(target.value, ast.Name)
                and target.value.id in {"findings", "warnings"}):
            continue
        arg = call.args[0]
        if isinstance(arg, ast.JoinedStr):
            sites.add("".join(v.value for v in arg.values if isinstance(v, ast.Constant)).strip())
        elif isinstance(arg, ast.Constant):
            sites.add(str(arg.value))
        elif isinstance(arg, ast.Call):
            sites.add(ast.unparse(arg.func))
        elif isinstance(arg, ast.Name):
            sites.add(arg.id)
        elif isinstance(arg, ast.Subscript) and isinstance(arg.value, ast.Name) and arg.value.id == "privacy":
            sites.add("privacy")
        else:
            sites.add(ast.unparse(arg))
    return sites


class TestCatalogShape(unittest.TestCase):
    def test_entries_are_well_formed(self) -> None:
        self.assertEqual(len(BY_CODE), len(CATALOG), "a code appears twice")
        for entry in CATALOG:
            self.assertIn(entry.cls, CLASSES, entry.code)
            self.assertTrue(entry.scopes and set(entry.scopes) <= set(SCOPES), entry.code)
            self.assertEqual(set(entry.reads), set(SURFACES), entry.code)
            if entry.kind == "finding":
                self.assertIn(entry.fix, FIX_KINDS, entry.code)
            if entry.kind != "state":
                re.compile(entry.pattern)

    def test_every_text_is_in_its_producer(self) -> None:
        for entry in CATALOG:
            source = (SENTINEL / entry.producer).read_text(encoding="utf-8")
            self.assertIn(entry.marker, source, entry.code)

    def test_every_producer_call_of_collect_health_has_an_entry(self) -> None:
        wanted = {entry.site for entry in CATALOG if entry.kind in {"finding", "warning"}}
        self.assertEqual(producer_sites(), wanted, "collect_health produces something the catalog does not classify (or the reverse)")

    def test_samples_match_their_own_entry(self) -> None:
        samples = {
            "story_no_parent_trace": ("US-001 has no parent trace.", "finding"),
            "node_not_indexed": ("PRD-001 is not indexed in memory.", "finding"),
            "metric_without_source": ("Metric without explicit source detected in note.md.", "finding"),
            "project_stale_stories": ("Backlog contains Stale stories after source changes: US-001.", "finding"),
            "backlog_privacy_blocked": ("Backlog privacy scan finding in a.md:3 (email).", "finding"),
            "backlog_privacy_warned": ("Backlog privacy scan finding in a.md:3 (email).", "warning"),
            "needs_context_strict": ("Project holds 90 indexed chunks but no focus context pack (x).", "finding"),
            "needs_context_soft": ("Project holds 90 indexed chunks but no focus context pack (x).", "warning"),
            "change_stale_stories": ("CHG-001 tiene historias Stale: US-009. No frenan al proyecto.", "warning"),
        }
        for code, (line, kind) in samples.items():
            self.assertIs(classify(line, kind), BY_CODE[code], code)
        self.assertIsNone(classify("Something nobody classified.", "finding"))

    def test_only_the_not_indexed_node_is_transient_among_findings(self) -> None:
        self.assertEqual({e.code for e in CATALOG if e.kind == "finding" and e.cls == "transient"}, {"node_not_indexed"})
        self.assertTrue(all(e.cls == "warns" for e in CATALOG if e.kind == "warning"))

    def test_disagreements_are_listed(self) -> None:
        names = {code for code, _ in disagreements()}
        self.assertIn("node_not_indexed", names)
        self.assertIn("metric_without_source", names)
        self.assertNotIn("project_stale_stories", names)


class TestCatalogDriven(unittest.TestCase):
    """The Compras project built to its quality audit; each test injects what `/health` reports and compares with the table."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._ctx = workdir()
        cls.tmp = cls._ctx.__enter__()
        build_to_backlog()
        ok("quality", P)
        cls.snap = cls.tmp / "snap"
        shutil.copytree(cls.tmp / "workspaces", cls.snap)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._ctx.__exit__(None, None, None)

    def setUp(self) -> None:
        shutil.rmtree(self.tmp / "workspaces")
        shutil.copytree(self.snap, self.tmp / "workspaces")

    def _surfaces(self) -> dict[str, object]:
        """`/status`, `/next`, `/validate`, the gate (through `/quality`) and last `/health`, which is the only one that writes."""
        status, nxt, valid = (json.loads(cli(c, P).out) for c in ("status", "next", "validate"))
        gate = cli("quality", P)
        return {"status": status["health"], "next": nxt["key"], "gate": gate.code,
                "validate": sum("/health lists a blocker" in w for w in valid.get("warnings", [])),
                "health": json.loads(cli("health", P).out)["verdict"]}

    def _metric(self) -> None:
        (workspace_path(P) / "03_specs" / "note.md").write_text("Reach 99% of suppliers.\n", encoding="utf-8")

    def _unindexed(self) -> None:
        graph = load_graph(P)
        graph["nodes"].append({"id": "NOTE-001", "type": "note", "title": "n", "path": "03_specs/not_indexed.md"})
        save_graph(P, graph)
        (workspace_path(P) / "03_specs" / "not_indexed.md").write_text("Plain text.\n", encoding="utf-8")

    def _stale(self) -> None:
        lifecycle = read_json(state_path(P), {}).get("story_lifecycle", {})
        update_state(P, story_lifecycle={**lifecycle, "US-001": {"status": "Stale"}})

    def test_every_finding_and_warning_produced_is_classified(self) -> None:
        self._metric()
        self._unindexed()
        graph = load_graph(P)
        graph["nodes"].append({"id": "NOTE-002", "type": "note", "title": "n", "path": str(workspace_path(P) / "03_specs" / "gone.md")})
        save_graph(P, graph)
        lifecycle = read_json(state_path(P), {}).get("story_lifecycle", {})
        (workspace_path(P) / "04_backlog" / "US-CHG.md").write_text("---\nchange: CHG-001\n---\n# US-CHG\n", encoding="utf-8")
        update_state(P, story_lifecycle={**lifecycle, "US-001": {"status": "Stale"}, "US-CHG": {"status": "Stale"},
                                         "US-002": {"status": "In Progress", "replacement_review": "US-003"}},
                     implementation_feedback={"open_by_story": {"US-001": ["F-1"]}})
        with open(workspace_path(P) / "03_specs" / "specs.md", "a", encoding="utf-8") as handle:
            handle.write("\nA hand edit.\n")
        collected = collect_health(P, read_only=True)
        seen = set()
        for kind, lines in (("finding", collected["findings"]), ("warning", collected["warnings"])):
            for line in lines:
                entry = classify(line, kind)
                self.assertIsNotNone(entry, f"unclassified {kind}: {line}")
                seen.add(entry.code)
        self.assertTrue({"metric_without_source", "node_not_indexed", "path_missing", "project_stale_stories", "implementation_feedback_open",
                         "hand_edit_outside_cli", "story_replaced_in_progress", "change_stale_stories"} <= seen, seen)
        # the `fix` column is what `health_fixes` already says about the same line
        for fix in health_fixes(P, collected):
            for line in fix["findings"]:
                entry = classify(line)
                self.assertEqual(fix["kind"] if entry.fix != "other" else fix["kind"].split("-")[0], entry.fix, line)

    def test_the_reads_column_is_what_the_cli_does(self) -> None:
        """The table says the gate only reads a metric finding once state.json says DIRTY: `/quality` still runs."""
        self.assertEqual(BY_CODE["metric_without_source"].reads["guard"], "stored")
        self._metric()
        update_state(P, health="CLEAN")
        got = self._surfaces()
        self.assertEqual((got["status"], got["next"], got["validate"], got["gate"], got["health"]), ("DIRTY", "health", 1, 0, "DIRTY"))

    def test_stale_story_is_read_live_by_every_surface(self) -> None:
        self.assertEqual(BY_CODE["project_stale_stories"].reads["guard"], "blocks")
        self._stale()
        update_state(P, health="CLEAN")
        got = self._surfaces()
        self.assertEqual((got["status"], got["next"], got["validate"], got["gate"], got["health"]), ("DIRTY", "health", 1, 4, "DIRTY"))

    def test_dirty_stored_without_finding_splits_the_surfaces(self) -> None:
        entry = BY_CODE["stored_dirty_without_finding"]
        self.assertEqual((entry.reads["status"], entry.reads["next"], entry.reads["guard"]), ("ignores", "stored", "stored"))
        update_state(P, health="DIRTY")
        got = self._surfaces()
        self.assertEqual((got["status"], got["next"], got["gate"], got["health"]), ("CLEAN", "health", 4, "CLEAN"))

    def test_next_treats_the_unindexed_node_as_transient_and_status_does_not(self) -> None:
        entry = BY_CODE["node_not_indexed"]
        self.assertEqual((entry.cls, entry.reads["status"], entry.reads["next"]), ("transient", "blocks", "ignores"))
        self._unindexed()
        update_state(P, health="CLEAN")
        self.assertEqual(json.loads(cli("status", P).out)["health"], "DIRTY")
        self.assertEqual(json.loads(cli("next", P).out)["key"], "handoff")


if __name__ == "__main__":
    unittest.main()
