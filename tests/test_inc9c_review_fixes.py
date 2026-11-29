"""IMP-439 (0.43.0) final review: the four Important findings, reproduced through the CLI (synthetic Compras domain)."""
from __future__ import annotations

import json
import os
import shutil
import unittest
from pathlib import Path

from tests import test_guide_scenarios_change as C
from tests.test_guide_scenarios_project import FX, P, cli, ok, stage, workdir
from tests.test_inc9c_series_decisions import confirmed_series

_OLD = None


def setUpModule() -> None:
    global _OLD
    _OLD = os.environ.get("SENTINEL_MEMORY_BACKEND")
    os.environ["SENTINEL_MEMORY_BACKEND"] = "json"


def tearDownModule() -> None:
    if _OLD is None:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    else:
        os.environ["SENTINEL_MEMORY_BACKEND"] = _OLD
    C.tearDownModule()


class TestI1ReleaseHealth(unittest.TestCase):
    def test_release_scope_has_no_phantom_memory_index_blocker(self) -> None:
        with workdir():
            confirmed_series()
            for command in (("specs", P, "--release", "r1"), ("backlog", P, "--release", "r1")):
                ok(*command)
            cli("quality", P, "--release", "r1")
            project_health = ok("health", P).json["verdict"]
            validate = cli("validate", P, "--release", "r1")
            self.assertEqual(validate.json["verdict"], "VALID", validate.err)
            self.assertEqual(validate.json["health_blockers"], [])
            self.assertFalse([w for w in validate.json["warnings"] if "not indexed" in w])
            status = ok("status", P, "--release", "r1").json
            self.assertEqual(status["health"], project_health)


class TestI2ReplacementIsDecidedAtAnswerTime(unittest.TestCase):
    """A rule answered twice replaces the older unit only when the second answer came after the first PROJECT backlog."""

    def setUp(self) -> None:
        self._cm = workdir()
        self.dir = self._cm.__enter__()
        self.addCleanup(self._cm.__exit__, None, None, None)
        stage(["request_alta_en.md", "answers_alta_en.md", "answers_alta_round2_en.md"])
        for src, name in (("sync_note_board_en.md", "board-note.md"), ("sync_analysis_board_en.json", "change-analysis.json"),
                          ("sync_answer_acceptance_en.md", "acceptance-answer.md")):
            shutil.copy(FX / src, Path("input") / name)
        for argv in (["init", P], ["ingest", P, "--source", "input/request_alta_en.md"],
                     ["brief", P, "--profile", "UI", "--genesis", "greenfield"],
                     ["resolve-gaps", P, "--source", "input/answers_alta_en.md"]):
            ok(*argv)
        self.ws = self.dir / "workspaces" / P

    def second_acceptance_answer(self) -> None:
        sync = ok("sync", P, "--source", "input/board-note.md", "--analysis", "input/change-analysis.json").json
        ok("gaps", P, "--id", sync["change_analysis"]["opened"][0], "--disposition", "accepted")
        ok("resolve-gaps", P, "--source", "input/acceptance-answer.md")

    def unit(self, n: int) -> str:
        return (self.ws / "03_specs" / "units" / f"SPEC-U-{n:03d}.md").read_text(encoding="utf-8")

    def status(self, story: str) -> str:
        return json.loads((self.ws / "state.json").read_text(encoding="utf-8"))["story_lifecycle"][story]["status"]

    def assert_accumulated(self) -> None:
        self.assertNotIn("replaced_by", self.unit(1))
        self.assertEqual((self.status("US-001"), self.status("US-002")), ("Draft", "Draft"))
        self.assertFalse((self.ws / "04_backlog" / "acceptance_criteria_deltas.md").exists())

    def test_two_answers_before_the_first_backlog_stay_when_an_unrelated_round_follows(self) -> None:
        self.second_acceptance_answer()
        ok("specs", P)
        ok("backlog", P)
        self.assert_accumulated()
        ok("resolve-gaps", P, "--source", "input/answers_alta_round2_en.md")
        ok("specs", P)
        ok("backlog", P)
        self.assert_accumulated()

    def test_an_answer_after_the_first_backlog_replaces(self) -> None:
        ok("specs", P)
        ok("backlog", P)
        self.second_acceptance_answer()
        ok("specs", P)
        out = ok("backlog", P).json
        self.assertIn("replaced_by: SPEC-U-002", self.unit(1))
        self.assertEqual(out["replaced_stories"], {"US-001": "US-002"})

    def test_a_workspace_from_0_42_0_never_pairs(self) -> None:
        """0.42.0 recorded no stamp: its rows are unstamped, so the first /specs after the upgrade pairs nothing."""
        ok("specs", P)
        ok("backlog", P)
        self.second_acceptance_answer()
        state = json.loads((self.ws / "state.json").read_text(encoding="utf-8"))
        state.pop("ears_after_backlog", None)
        (self.ws / "state.json").write_text(json.dumps(state), encoding="utf-8")
        ok("specs", P)
        self.assertNotIn("replaced_by", self.unit(1))
        self.assertEqual(ok("backlog", P).json.get("replaced_stories", {}), {})

    def test_a_story_of_a_change_is_not_the_project_backlog(self) -> None:
        backlog = self.ws / "04_backlog"
        backlog.mkdir(exist_ok=True)
        (backlog / "US-900.md").write_text("---\nid: US-900\nchange: CHG-001\nstatus: Draft\n---\n# A change story\n", encoding="utf-8")
        self.second_acceptance_answer()
        ok("specs", P)
        self.assertNotIn("replaced_by", self.unit(1))


class TestI3LegacyStatusChangeNode(unittest.TestCase):
    def test_a_chg_story_status_change_node_of_0_42_0_stays_valid_and_the_next_id_is_an_event(self) -> None:
        from sentinel.core.paths import graph_path

        with workdir():
            for argv in (["init", P], ["ingest", P, "--source", "input/request_alta_en.md"]):
                if argv[0] == "ingest":
                    stage(["request_alta_en.md", "answers_alta_en.md"])
                ok(*argv)
            for argv in (["brief", P, "--profile", "UI", "--genesis", "greenfield"],
                         ["resolve-gaps", P, "--source", "input/answers_alta_en.md"], ["specs", P], ["backlog", P], ["quality", P]):
                ok(*argv)
            first = ok("story-status", P, "--story", "US-001", "--set", "Ready").json
            self.assertTrue(first["event_id"].startswith("EVT-"), first)
            path = graph_path(P)
            path.write_text(path.read_text(encoding="utf-8").replace(first["event_id"], "CHG-901"), encoding="utf-8")
            validate = cli("validate", P)
            self.assertEqual((validate.code, validate.json["verdict"]), (0, "VALID"), validate.json["findings"])
            second = ok("story-status", P, "--story", "US-001", "--set", "In Progress").json
            self.assertTrue(second["event_id"].startswith("EVT-"), second)
            self.assertEqual(cli("validate", P).json["verdict"], "VALID")


if __name__ == "__main__":
    unittest.main()
