"""IMP-441 (Task 6): `/implementation-feedback --release rN` and the report that accumulates by file (D-29, D-30)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from tests import test_guide_scenarios_change as C
from tests.inc9d_support import FX, P, JsonBackend, build_to_backlog, cli, next_step, ok, stage, workdir
from tests.test_inc9c_series_decisions import confirmed_series
from sentinel.core import layout
from sentinel.release_scope import mirror_workspace

_BACKEND = JsonBackend()


def setUpModule() -> None:
    _BACKEND.up()


def tearDownModule() -> None:
    _BACKEND.down()
    C.tearDownModule()


FIRST, SECOND = "input/feedback_alta_en.json", "input/feedback_alta_second_en.json"


def state() -> dict:
    return json.loads((workspace_path(P) / layout.rel("state")).read_text(encoding="utf-8"))


def feedback_dir() -> Path:
    return layout.artifact_path(workspace_path(P), "feedback_dir")


def write_gap_file(name: str, finding_id: str, summary: str) -> str:
    path = f"input/{name}"
    Path(path).write_text(json.dumps({"findings": [{
        "id": finding_id, "type": "gap", "story": "US-001", "status": "open",
        "summary": summary, "evidence": "Platform team note, 2026-11-27"}]}), encoding="utf-8")
    return path


class TestReleaseFeedback(unittest.TestCase):
    def series_with_r1(self) -> None:
        stage(["feedback_alta_en.json", "feedback_alta_second_en.json"])
        confirmed_series()
        ok("specs", P, "--release", "r1")
        ok("backlog", P, "--release", "r1")

    def test_feedback_release_registers_in_the_release(self) -> None:
        with workdir():
            self.series_with_r1()
            res = ok("implementation-feedback", P, "--release", "r1", "--source", FIRST)
            self.assertEqual(res.json["accepted"], ["IFB-001"])
            report = layout.artifact_path(workspace_path(P), "feedback_report", release="r1")
            self.assertTrue(report.is_file(), "the release's report is under 05_implementation_feedback/r1/")
            self.assertEqual(Path(res.json["report"]).resolve(), report.resolve())
            self.assertIn("IFB-001", report.read_text(encoding="utf-8"))
            mirror_state = json.loads((mirror_workspace(workspace_path(P), P, "r1") / layout.rel("state"))
                                      .read_text(encoding="utf-8"))
            self.assertEqual(list(mirror_state["implementation_feedback"]["findings"]), ["IFB-001"])

    def test_feedback_release_does_not_touch_project_health(self) -> None:
        with workdir():
            self.series_with_r1()
            before_state = state()
            before = ok("health", P).json
            ok("implementation-feedback", P, "--release", "r1", "--source", FIRST)
            after = ok("health", P).json
            self.assertEqual((after["verdict"], after["findings"]), (before["verdict"], before["findings"]))
            self.assertNotIn("implementation_feedback", state())
            self.assertEqual(state().get("health"), before_state.get("health"))
            self.assertFalse((feedback_dir() / "feedback_report.md").exists(), "nothing at the project's level")

    def test_feedback_release_unknown_release_refused_with_next_step(self) -> None:
        with workdir():
            self.series_with_r1()
            res = cli("implementation-feedback", P, "--release", "r9", "--source", FIRST)
            self.assertNotEqual(res.code, 0)
            self.assertTrue(next_step(res.err), res.err)
            self.assertNotIn("implementation_feedback", state())

    def test_feedback_release_gap_file_lives_in_the_release(self) -> None:
        with workdir():
            self.series_with_r1()
            source = write_gap_file("gap_r1.json", "IFB-001", "The tax id registry has no sandbox.")
            ok("implementation-feedback", P, "--release", "r1", "--source", source)
            self.assertTrue((layout.artifact_path(workspace_path(P), "feedback_gaps", release="r1")).is_file())
            self.assertFalse((layout.artifact_path(workspace_path(P), "feedback_gaps")).exists())


class TestAccumulatedReport(unittest.TestCase):
    def test_feedback_report_accumulates_by_file(self) -> None:
        with workdir():
            stage(["feedback_alta_en.json", "feedback_alta_second_en.json"])
            build_to_backlog()
            ok("implementation-feedback", P, "--source", FIRST)
            second = ok("implementation-feedback", P, "--source", SECOND)
            text = Path(second.json["report"]).read_text(encoding="utf-8")
            self.assertIn("IFB-001", text)
            self.assertIn("IFB-002", text)
            self.assertIn("feedback_alta_en.json", text)
            self.assertIn("feedback_alta_second_en.json", text)
            self.assertLess(text.index("IFB-001"), text.index("IFB-002"))
            self.assertEqual(text.count("## Rejected Findings"), 1)

    def test_feedback_report_single_file_unchanged(self) -> None:
        with workdir():
            stage(["feedback_alta_en.json"])
            build_to_backlog()
            res = ok("implementation-feedback", P, "--source", FIRST)
            text = Path(res.json["report"]).read_text(encoding="utf-8")
            self.assertIn("## Accepted Findings\n\n| Finding | Type | Story | AC | Status | Marks Stale | Summary |\n", text)
            self.assertNotIn("###", text)

    def test_feedback_report_legacy_findings_grouped_unknown(self) -> None:
        with workdir():
            stage(["feedback_alta_en.json", "feedback_alta_second_en.json"])
            build_to_backlog()
            ok("implementation-feedback", P, "--source", FIRST)
            path = workspace_path(P) / layout.rel("state")
            data = json.loads(path.read_text(encoding="utf-8"))
            for finding in data["implementation_feedback"]["findings"].values():
                finding.pop("source_file", None)  # a state written before 0.44.0
            path.write_text(json.dumps(data), encoding="utf-8")
            from sentinel.core.io import forget_read_snapshots

            forget_read_snapshots()
            second = ok("implementation-feedback", P, "--source", SECOND)
            text = Path(second.json["report"]).read_text(encoding="utf-8")
            self.assertIn("IFB-001", text)
            self.assertIn("IFB-002", text)
            self.assertIn("before 0.44.0", text)

    def test_feedback_gap_ids_stay_unique_across_files(self) -> None:
        with workdir():
            build_to_backlog()
            first = write_gap_file("gap_one.json", "IFB-001", "The registry has no sandbox.")
            second = write_gap_file("gap_two.json", "IFB-002", "The registry rate limit is unknown.")
            ok("implementation-feedback", P, "--source", first)
            ok("implementation-feedback", P, "--source", second)
            findings = state()["implementation_feedback"]["findings"]
            self.assertEqual({findings["IFB-001"]["gap_id"], findings["IFB-002"]["gap_id"]},
                             {"GAP-FEEDBACK-001", "GAP-FEEDBACK-002"})
            rows = (layout.artifact_path(workspace_path(P), "feedback_gaps")).read_text(encoding="utf-8")
            self.assertIn("GAP-FEEDBACK-001", rows)
            self.assertIn("GAP-FEEDBACK-002", rows)


if __name__ == "__main__":
    unittest.main()
