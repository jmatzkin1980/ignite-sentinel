"""IMP-443 / IMP-448 (H28): the catalog of health findings is complete, and it is the table the runtime reads.

`sentinel/health_catalog.py` names every finding `/health` can produce with its class (`blocks`, `warns`, `transient`), its
scopes and the named groups of its data. `sentinel.workspace_state` classifies with it. These tests keep that table honest: a
producer call, a mutation of `findings`/`warnings` or a new message text inside one of the helpers that build them fails the
static checks, and a real finding nobody classified fails the driven one. What each surface does with a class is tested by the
`test_h28_*` modules (one result, every screen).
"""
from __future__ import annotations

import ast
import re
import shutil
import unittest
from pathlib import Path

from sentinel import health as health_module
from sentinel.core.graph import load_graph, save_graph
from sentinel.core.paths import workspace_path
from sentinel.health import STORY_WARNING_TEXT, collect_health, health_fixes
from sentinel.health_catalog import BY_CODE, CATALOG, CLASSES, SCOPES, classify
from sentinel.workspace import read_json, state_path, update_state
from tests.inc9d_support import JsonBackend, P, build_to_backlog, ok, workdir
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
SENTINEL = Path(health_module.__file__).parent
FIX_KINDS = {"reindex", "gaps", "feedback", "stale", "chain", "review", "other"}
LINE_KINDS = {"finding", "warning"}
# `collect_health` extends from these variables; the helper that fills each is what holds the message texts
VARIABLE_HELPERS = {"staleness": "knowledge_staleness_findings", "suspicious": "suspicious_trace_link_findings",
                    "privacy": "backlog_privacy_findings"}
MESSAGE_MIN_LENGTH = 40  # shorter literals are pieces of a message (` Changed domains: ...`), not messages


def _tree(name: str) -> ast.Module:
    return ast.parse((SENTINEL / name).read_text(encoding="utf-8"))


def _function(name: str, *modules: str) -> ast.FunctionDef | None:
    for module in modules:
        for node in ast.walk(_tree(module)):
            if isinstance(node, ast.FunctionDef) and node.name == name:
                return node
    return None


def producer_sites() -> set[str]:
    """Everything `collect_health` does to `findings`/`warnings`: an f-string appended, the function called, the variable extended.

    Any other way of growing them (`+=`, `insert`, a new assignment) is a site too, with a name no entry has, so it fails.
    """
    func = _function("collect_health", "health.py")
    sites: set[str] = set()
    names = {"findings", "warnings"}
    for node in ast.walk(func):
        if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id in names:
            sites.add(f"{node.target.id} {type(node.op).__name__}: {ast.unparse(node.value)}")
        elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
            sites.add(f"assign: {ast.unparse(node)}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                and node.func.value.id in names:
            if node.func.attr not in {"append", "extend"}:
                sites.add(f"{node.func.value.id}.{node.func.attr}(...)")
                continue
            arg = node.args[0]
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


def _is_text(node: ast.AST) -> bool:
    if isinstance(node, ast.JoinedStr) or (isinstance(node, ast.Constant) and isinstance(node.value, str)):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return _is_text(node.left) or _is_text(node.right)
    return False


def message_count(func: ast.FunctionDef) -> int:
    """How many message texts a helper builds: its outermost string expressions of message length (docstring excluded)."""
    count = 0

    def visit(node: ast.AST) -> None:
        nonlocal count
        if _is_text(node):
            literal = "".join(n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str))
            if len(literal) >= MESSAGE_MIN_LENGTH:
                count += 1
            return
        for child in ast.iter_child_nodes(node):
            visit(child)

    for statement in func.body[1:] if ast.get_docstring(func) is not None else func.body:
        visit(statement)
    if "STORY_WARNING_TEXT" in ast.unparse(func):
        count += len(STORY_WARNING_TEXT["en"])  # the texts live in a module dict, per language
    return count


def helper_expectations() -> dict[str, int]:
    """For each helper that holds texts: the messages the catalog accounts for (distinct markers, times their variants)."""
    sites: dict[str, dict[str, int]] = {}
    for entry in CATALOG:
        if entry.kind == "state" or entry.producer == "protocols.py":
            continue
        sites.setdefault(entry.site, {})[entry.marker] = entry.variants
    result = {}
    for site, markers in sites.items():
        helper = VARIABLE_HELPERS.get(site, site)
        if _function(helper, "health.py", "drift.py") is not None:
            result[helper] = sum(markers.values())
    return result


class TestCatalogShape(unittest.TestCase):
    def test_entries_are_well_formed(self) -> None:
        self.assertEqual(len(BY_CODE), len(CATALOG), "a code appears twice")
        for entry in CATALOG:
            self.assertIn(entry.cls, CLASSES, entry.code)
            self.assertTrue(entry.scopes and set(entry.scopes) <= set(SCOPES), entry.code)
            self.assertIn(entry.verdict, {"", "own"}, entry.code)
            if entry.kind == "finding":
                self.assertTrue(entry.fix and set(entry.fix.split("|")) <= FIX_KINDS, entry.code)
            if entry.kind != "state":
                self.assertTrue(re.compile(entry.pattern).groupindex or entry.pattern.endswith(r"\.$"), entry.code)

    def test_every_text_is_in_its_producer(self) -> None:
        for entry in CATALOG:
            source = (SENTINEL / entry.producer).read_text(encoding="utf-8")
            self.assertIn(entry.marker, source, entry.code)

    def test_every_producer_call_of_collect_health_has_an_entry(self) -> None:
        wanted = {entry.site for entry in CATALOG if entry.kind in LINE_KINDS}
        self.assertEqual(producer_sites(), wanted, "collect_health produces something the catalog does not classify (or the reverse)")

    def test_every_message_of_each_helper_has_an_entry(self) -> None:
        """A new text inside a helper `collect_health` calls (or inside the foundation drift gate) must get its row."""
        expected = helper_expectations()
        self.assertGreaterEqual(len(expected), 9, expected)
        self.assertIn("foundation_drift_warnings", expected)
        for helper, wanted in expected.items():
            func = _function(helper, "health.py", "drift.py")
            self.assertEqual(message_count(func), wanted, f"{helper} builds a different number of messages than the catalog lists")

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
            "derived_drifted": ("Derived artifact `specs` may have DRIFTED: its source(s) changed since generation: a.", "warning"),
            "derived_drifted_strict": ("Derived artifact `specs` may have DRIFTED: its source(s) changed since generation: a.", "strict_warning"),
            "foundation_drift_strict": ("Foundation for /backlog may be STALE: `specs` was generated before its source(s) changed (a).", "strict_warning"),
        }
        for code, (line, kind) in samples.items():
            self.assertIs(classify(line, kind), BY_CODE[code], code)
        self.assertIsNone(classify("Something nobody classified.", "finding"))

    def test_only_the_not_indexed_node_is_transient_among_findings(self) -> None:
        self.assertEqual({e.code for e in CATALOG if e.kind == "finding" and e.cls == "transient"}, {"node_not_indexed"})
        self.assertTrue(all(e.cls == "warns" for e in CATALOG if e.kind == "warning"))
        self.assertTrue(all(e.cls == "blocks" for e in CATALOG if e.kind == "strict_warning"))

    def test_strict_turns_the_drift_warning_into_its_blocking_twin(self) -> None:
        line = "Derived artifact `specs` may have DRIFTED: its source(s) changed since generation: a."
        self.assertIs(classify(line, "warning"), BY_CODE["derived_drifted"])
        self.assertIs(classify(line, "warning", strict=False), BY_CODE["derived_drifted"])
        self.assertIs(classify(line, "warning", strict=True), BY_CODE["derived_drifted_strict"])
        self.assertEqual(BY_CODE["derived_drifted_strict"].cls, "blocks")
        self.assertIs(classify("Governed artifact edited outside the CLI: a.md. Its bytes differ.", "warning", strict=True),
                      BY_CODE["hand_edit_outside_cli"])  # strict only changes the lines that have a strict twin

    def test_strict_keeps_an_unverifiable_derived_artifact_blocking(self) -> None:
        """Ruling (IMP-448): `drift_gate.strict` blocks all foundation drift as before 0.47.0, the unverifiable case included."""
        line = "Derived artifact `specs` cannot be verified: no source fingerprint was recorded. Regenerate /specs through the CLI to record it."
        self.assertIs(classify(line, "warning"), BY_CODE["derived_unverifiable"])
        self.assertIs(classify(line, "warning", strict=True), BY_CODE["derived_unverifiable_strict"])
        self.assertEqual(BY_CODE["derived_unverifiable_strict"].cls, "blocks")

    def test_the_verdict_column_marks_the_two_blockers_the_verdict_already_says(self) -> None:
        self.assertEqual({e.code for e in CATALOG if e.verdict == "own"}, {"blocking_gaps_open", "derived_drifted_strict", "derived_unverifiable_strict"})

    def test_the_named_groups_hold_the_data(self) -> None:
        samples = {
            "story_no_parent_trace": ("US-001 has no parent trace.", "finding", {"id": "US-001"}),
            "metric_without_source": ("Metric without explicit source detected in note.md.", "finding", {"file": "note.md"}),
            "path_missing": (f"NOTE-002 points to a path that does not exist: {layout.rel('specs_dir', name='gone.md.')}", "finding",
                             {"id": "NOTE-002", "path": layout.rel("specs_dir", name="gone.md")}),
            "path_outside_workspace": ("NOTE-001 points outside the workspace: C:/x/y.md. Move the file into the workspace and regenerate it.",
                                       "finding", {"id": "NOTE-001", "path": "C:/x/y.md"}),
            "project_stale_stories": ("Backlog contains Stale stories after source changes: US-001, US-002.", "finding",
                                      {"stories": "US-001, US-002"}),
            "semantic_change_review": ("Semantic change may invalidate downstream trace links for EVT-003; BA review required.", "finding",
                                       {"change": "EVT-003", "rest": "BA review required."}),
            "change_stale_stories": ("CHG-001 tiene historias Stale: US-009. No frenan al proyecto.", "warning",
                                     {"change": "CHG-001", "stories": "US-009"}),
        }
        for code, (line, kind, wanted) in samples.items():
            got = BY_CODE[code].groups(line)
            self.assertIs(classify(line, kind), BY_CODE[code], code)
            self.assertEqual({name: got[name] for name in wanted}, wanted, code)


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

    def _metric(self) -> None:
        (layout.artifact_path(workspace_path(P), "specs_dir", name="note.md")).write_text("Reach 99% of suppliers.\n", encoding="utf-8")

    def _unindexed(self) -> None:
        graph = load_graph(P)
        graph["nodes"].append({"id": "NOTE-001", "type": "note", "title": "n", "path": layout.rel("specs_dir", name="not_indexed.md")})
        save_graph(P, graph)
        (layout.artifact_path(workspace_path(P), "specs_dir", name="not_indexed.md")).write_text("Plain text.\n", encoding="utf-8")

    def test_every_finding_and_warning_produced_is_classified(self) -> None:
        self._metric()
        self._unindexed()
        graph = load_graph(P)
        graph["nodes"].append({"id": "NOTE-002", "type": "note", "title": "n", "path": str(layout.artifact_path(workspace_path(P), "specs_dir", name="gone.md"))})
        save_graph(P, graph)
        lifecycle = read_json(state_path(P), {}).get("story_lifecycle", {})
        (layout.artifact_path(workspace_path(P), "backlog_item", name="US-CHG")).write_text("---\nchange: CHG-001\n---\n# US-CHG\n", encoding="utf-8")
        update_state(P, story_lifecycle={**lifecycle, "US-001": {"status": "Stale"}, "US-CHG": {"status": "Stale"},
                                         "US-002": {"status": "In Progress", "replacement_review": "US-003"}},
                     implementation_feedback={"open_by_story": {"US-001": ["F-1"]}},
                     suspicious_trace_links={"change_id": "EVT-001", "links": [{"to": "US-001"}], "reviewed": None})
        with open(layout.artifact_path(workspace_path(P), "specs"), "a", encoding="utf-8") as handle:
            handle.write("\nA hand edit.\n")
        collected = collect_health(P, read_only=True)
        seen = set()
        for kind, lines in (("finding", collected["findings"]), ("warning", collected["warnings"])):
            for line in lines:
                entry = classify(line, kind)
                self.assertIsNotNone(entry, f"unclassified {kind}: {line}")
                seen.add(entry.code)
        self.assertTrue({"metric_without_source", "node_not_indexed", "path_missing", "project_stale_stories", "implementation_feedback_open",
                         "semantic_change_review", "hand_edit_outside_cli", "story_replaced_in_progress", "change_stale_stories"} <= seen, seen)
        # the `fix` column is what `health_fixes` already says about the same line
        for fix in health_fixes(P, collected):
            for line in fix["findings"]:
                allowed = classify(line).fix.split("|")
                self.assertIn(fix["kind"] if allowed != ["other"] else fix["kind"].split("-")[0], allowed, line)


if __name__ == "__main__":
    unittest.main()
