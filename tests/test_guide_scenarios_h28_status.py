"""IMP-448 (H28 axis 1, written first; Task 5 owns `/status`, Task 2 and 7 the rest): one result, read the same by every screen.

Decision of Jose (2026-11-30): a transient line (a node not yet indexed, a project just created) never makes health DIRTY; it
shows as `pending` with its step. A stored `health` is a cache nobody reads. `/status --change` computes its health.
Fields, `/next` keys and exit codes only.
"""
from __future__ import annotations

import json
import shutil
import unittest

from sentinel.workspace import read_json, state_path
from tests.guide_paths import ROOT, expected_defect
from tests.h28_support import (
    P, BuiltProject, JsonBackend, as_text, live_blockers, ok, payload, step_key, unindexed_node, update_state, workdir, workspace_path,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
PID, CID = "HLTC", "CHG-001"


class TestUnindexedNodeIsPending(BuiltProject):
    @expected_defect("H28-02")
    def test_status_and_next_name_it_as_pending_and_stay_clean(self) -> None:
        """A node the flow indexes by itself: `/status` says DIRTY (M-2) while `/next` ignores it."""
        unindexed_node()
        status = payload("status", P)
        self.assertEqual(status["health"], "CLEAN", "a transient line made health DIRTY")
        self.assertIn("NOTE-003", as_text(status.get("pending")), "the node is not listed as pending in /status")
        nxt = payload("next", P)
        self.assertIn("NOTE-003", as_text(nxt.get("pending")), "the node is not listed as pending in /next")
        self.assertNotEqual(nxt["key"], "health")

    def test_a_clean_project_has_no_pending_key(self) -> None:
        """Control, green today: a key appears only when there is something to say."""
        for command in ("status", "next", "health"):
            self.assertNotIn("pending", payload(command, P), command)


class TestStoredDirtyWithoutFinding(BuiltProject):
    @expected_defect("H28-04")
    def test_status_and_next_agree_when_the_cache_says_dirty_and_nothing_backs_it(self) -> None:
        """`/status` computes CLEAN; `/next` reads the cache and says 'Run /health' (the step of a DIRTY nobody can name)."""
        update_state(P, health="DIRTY")
        self.assertEqual(live_blockers(), [])
        status = payload("status", P)
        self.assertEqual(status["health"], "CLEAN")
        self.assertEqual(payload("next", P)["key"], step_key(status))
        self.assertNotEqual(step_key(status), "health")


class TestFreshProject(unittest.TestCase):
    @expected_defect("H28-05")
    def test_status_health_and_validate_agree_on_a_project_just_created(self) -> None:
        """`/status` says DIRTY with no finding behind it while `/health` computes CLEAN and `/validate` VALID."""
        with workdir():
            ok("init", P)
            status = payload("status", P)
            self.assertEqual(status["health"], payload("health", P)["verdict"])
            self.assertEqual(status["health"], "CLEAN")
            self.assertIn("ingest", as_text(status.get("pending")).lower(), "the step of a new project is /ingest")
            self.assertEqual(payload("validate", P)["verdict"], "VALID")
            self.assertEqual(payload("next", P)["key"], "ingest")


class TestStatusOfAChange(unittest.TestCase):
    """A workspace that only holds a change (the made-up Compras request of the change fixtures)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._ctx = workdir()
        cls.tmp = cls._ctx.__enter__()
        shutil.copy(ROOT / "tests" / "fixtures" / "change_extraction" / "pedido_ids.md", cls.tmp / "pedido.md")
        ok("init", PID)
        ok("ingest", PID, "--source", "pedido.md", "--change")
        cls.snap = cls.tmp / "snap"
        shutil.copytree(cls.tmp / "workspaces", cls.snap)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._ctx.__exit__(None, None, None)

    def setUp(self) -> None:
        shutil.rmtree(self.tmp / "workspaces")
        shutil.copytree(self.snap, self.tmp / "workspaces")

    def status(self) -> dict:
        return json.loads(ok("status", PID, "--change", CID).out)

    @expected_defect("H28-06")
    def test_a_finding_the_cache_does_not_know_makes_the_change_status_dirty(self) -> None:
        """The cache says CLEAN, `/health` computes DIRTY; `/status --change` reads the cache."""
        (workspace_path(PID) / "03_specs").mkdir(exist_ok=True)
        (workspace_path(PID) / "03_specs" / "note.md").write_text("Reach 99% of suppliers.\n", encoding="utf-8")
        update_state(PID, health="CLEAN")
        status = self.status()
        self.assertEqual(status["health"], json.loads(ok("health", PID).out)["verdict"])
        self.assertEqual(status["health"], "DIRTY")
        self.assertIn("note.md", as_text(status.get("health_detail")), "the detail does not name the finding")

    @expected_defect("H28-06")
    def test_a_cache_with_nothing_behind_it_is_not_a_dirty_change(self) -> None:
        """`/status --change` says 'Health was never evaluated' and DIRTY for a cache no finding backs."""
        update_state(PID, health="DIRTY")
        status = self.status()
        self.assertEqual(status["health"], "CLEAN")
        self.assertNotIn("health_detail", status)

    @expected_defect("H28-06")
    def test_the_stale_story_of_the_change_is_a_line_of_the_change_not_of_the_project(self) -> None:
        (workspace_path(PID) / "04_backlog").mkdir(exist_ok=True)
        (workspace_path(PID) / "04_backlog" / "US-CHG.md").write_text("---\nchange: CHG-001\n---\n# US-CHG\n", encoding="utf-8")
        lifecycle = read_json(state_path(PID), {}).get("story_lifecycle", {})
        update_state(PID, story_lifecycle={**lifecycle, "US-CHG": {"status": "Stale"}})
        status = self.status()
        self.assertEqual(status["health"], "CLEAN")  # D-46: a change's Stale story never dirties the project
        self.assertIn("US-CHG", as_text(status.get("change_lines")), "the change's own line is not in change_lines")
        self.assertEqual(json.loads(ok("status", PID).out)["health"], "CLEAN")


if __name__ == "__main__":
    unittest.main()
