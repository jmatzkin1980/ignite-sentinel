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
from sentinel.core import layout
from sentinel.core.paths import workspace_path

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
        self.ws = workspace_path(P, self.dir)

    def second_acceptance_answer(self) -> None:
        sync = ok("sync", P, "--source", "input/board-note.md", "--kind", "answers", "--analysis", "input/change-analysis.json").json
        ok("gaps", P, "--id", sync["change_analysis"]["opened"][0], "--disposition", "accepted")
        ok("resolve-gaps", P, "--source", "input/acceptance-answer.md")

    def unit(self, n: int) -> str:
        return (layout.artifact_path(self.ws, "units_dir") / f"SPEC-U-{n:03d}.md").read_text(encoding="utf-8")

    def status(self, story: str) -> str:
        return json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))["story_lifecycle"][story]["status"]

    def assert_accumulated(self) -> None:
        self.assertNotIn("replaced_by", self.unit(1))
        self.assertEqual((self.status("US-001"), self.status("US-002")), ("Draft", "Draft"))
        self.assertFalse((layout.artifact_path(self.ws, "ac_deltas")).exists())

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
        """H29-02 (0.52.0, SC-02): the second answer no longer replaces by position on its own: it asks, and answer A
        replaces (by text). What this pins is unchanged: after the first backlog, the replacement reaches unit and story."""
        from tests.inc9d_support import coverage_gaps
        from tests.test_guide_scenarios_inc9d_coverage import coverage_answer

        ok("specs", P)
        ok("backlog", P)
        self.second_acceptance_answer()
        ok("specs", P)
        self.assertEqual(ok("backlog", P).json.get("replaced_stories", {}), {}, "replaced before the BA answered")
        (question, status), = coverage_gaps()
        self.assertEqual(status, "OPEN")
        Path("input/coverage-answer.md").write_text(coverage_answer("en", question, "A"), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/coverage-answer.md")
        ok("specs", P)
        out = ok("backlog", P).json
        self.assertIn("replaced_by: SPEC-U-002", self.unit(1))
        self.assertEqual(out["replaced_stories"], {"US-001": "US-002"})

    def test_a_workspace_from_0_42_0_never_pairs(self) -> None:
        """0.42.0 recorded no stamp: its rows are unstamped, so the first /specs after the upgrade pairs nothing."""
        ok("specs", P)
        ok("backlog", P)
        self.second_acceptance_answer()
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        state.pop("ears_after_backlog", None)
        (self.ws / layout.rel("state")).write_text(json.dumps(state), encoding="utf-8")
        ok("specs", P)
        self.assertNotIn("replaced_by", self.unit(1))
        self.assertEqual(ok("backlog", P).json.get("replaced_stories", {}), {})

    def test_a_story_of_a_change_is_not_the_project_backlog(self) -> None:
        backlog = layout.artifact_path(self.ws, "backlog_dir")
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


class TestI4DecidedValueNextStep(unittest.TestCase):
    def test_following_the_finding_literally_regenerates_the_overruled_change_in_place(self) -> None:
        import tempfile

        C.chain()  # builds the snapshots once
        work = Path(tempfile.mkdtemp(prefix="sentinel_inc9c_i4_"))
        self.addCleanup(shutil.rmtree, work, True)
        shutil.rmtree(work)
        C.restore(C.tmp_root() / "snap_inventory", work)
        proposals = work / "input" / "proposals.md"
        right = proposals.read_text(encoding="utf-8")
        proposals.write_text(right.replace(f"is above {C.DECIDED}, the system shall require approval",
                                           f"is above {C.LOSING}, the system shall require approval"), encoding="utf-8")
        run = C.Run(work)
        with C.isolated_flow(work):
            cid = C.chain().facts["cid"]
            C.inventory_to_final(run, work, cid)
            C.derive(run, cid, validate_code=None)
            finding = " ".join(run["validate"].json["findings"])
            self.assertEqual(run["validate"].code, 5)
            # the printed next step names the whole chain, in order
            tail = finding[finding.index("--proposals"):]
            positions = [tail.index(command) for command in
                         ("--confirm all", f"/brief {P} --change {cid}", f"/export {P} --artifact brief --change {cid} --final",
                          f"/specs {P} --change {cid}", f"/backlog {P} --change {cid}", f"/quality {P} --change {cid}")]
            self.assertEqual(positions, sorted(positions), tail)
            # ... and following it as printed converges: re-propose with the value in force, then the chain
            proposals.write_text(right, encoding="utf-8")
            c = ["--change", cid]
            run.do("repropose", "extract", P, *c, "--proposals", str(proposals))
            run.do("reconfirm", "extract", P, *c, "--confirm", "all")
            run.do("reconfirm_item", "extract", P, *c, "--confirm-item", "Story 3", code=None)
            run.do("rebrief", "brief", P, *c)
            for element in ("BR-02", "Decision 1", "Decision 3"):
                run.do(f"reconfirm_{element}", "extract", P, *c, "--confirm-replacement", element, code=None)
            run.do("refinal", "export", P, "--artifact", "brief", *c, "--final")
            C.derive(run, cid)
            self.assertEqual(run["validate"].json["verdict"], "VALID", run["validate"].json["findings"])
            self.assertEqual(run["next_done"].json["key"], "close")


if __name__ == "__main__":
    unittest.main()
