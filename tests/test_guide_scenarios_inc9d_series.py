"""IMP-441 (task 1, serves Tasks 5 and 6): the series preview, the export status of a change brief and the feedback of a release.

- Task 5 (D-24, D-33): a proposal that fails the preview names each finding; a change brief exported without `--final` says `draft`.
- Task 6 (D-29, D-30): `/implementation-feedback --release r1` registers in the release; two files in a row leave both in the report.
- Jose decision 4: the feedback of a release stays in the release, so the project's `/health` is the same before and after.
Fields, counts and exit codes only.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from tests import test_guide_scenarios_change as C
from tests.guide_paths import expected_defect
from tests.inc9d_support import FX, P, JsonBackend, build_to_backlog, cli, next_step, ok, stage, workdir
from tests.test_inc9c_series_decisions import confirmed_series

_BACKEND = JsonBackend()


def setUpModule() -> None:
    _BACKEND.up()


def tearDownModule() -> None:
    _BACKEND.down()
    C.tearDownModule()


FIRST, SECOND = "input/feedback_alta_en.json", "input/feedback_alta_second_en.json"


def report_text(result) -> str:
    """The text of the report a feedback run names in its result (its path is read, never compared)."""
    return Path(result.json["report"]).read_text(encoding="utf-8")


class TestSeriesPreview(unittest.TestCase):
    def build_bad_proposal(self) -> None:
        stage(["series_request_en.md", "series_answers_en.md", "series_proposal_en.json"])
        ok("init", P)
        ok("ingest", P, "--source", "input/series_request_en.md")
        ok("resolve-gaps", P, "--source", "input/series_answers_en.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        proposal = json.loads(Path("input/series_proposal_en.json").read_text(encoding="utf-8"))
        proposal["releases"][2]["contains"] = [c for c in proposal["releases"][2]["contains"] if "item" not in c]  # C-03 is left out
        Path("input/series_missing_item.json").write_text(json.dumps(proposal), encoding="utf-8")

    def test_a_good_proposal_previews_valid_and_a_bad_one_keeps_its_codes(self) -> None:
        with workdir():
            self.build_bad_proposal()
            good = ok("split", P, "--propose", "--source", "input/series_proposal_en.json").json["partition_preview"]
            self.assertEqual((good["valid"], good["codes"]), (True, []))
            bad = ok("split", P, "--propose", "--source", "input/series_missing_item.json").json["partition_preview"]
            self.assertEqual((bad["valid"], bad["codes"]), (False, ["coverage_missing"]))

    @expected_defect("D-33")
    def test_a_failing_preview_names_each_finding_with_where_and_a_phrase(self) -> None:
        with workdir():
            self.build_bad_proposal()
            preview = ok("split", P, "--propose", "--source", "input/series_missing_item.json").json["partition_preview"]
            findings = preview.get("findings") or []
            self.assertEqual(sorted({f["code"] for f in findings}), preview["codes"])
            for finding in findings:
                self.assertTrue(str(finding.get("where", "")).strip(), finding)
                self.assertTrue(str(finding.get("reason", "")).strip(), finding)
                self.assertNotEqual(finding["reason"], finding["code"], "the reason is only the code again")


class TestChangeBriefExportStatus(unittest.TestCase):
    def test_the_sealed_export_is_final(self) -> None:
        """Control, green today: `--final` after the seal says `final`."""
        self.assertEqual(C.chain()["export_final"].json["deliverable"], "final")

    @expected_defect("D-24")
    def test_a_change_brief_exported_without_final_says_draft(self) -> None:
        draft = C.chain()["export_draft"].json
        self.assertEqual(draft["deliverable"], "draft", "the exported file says Status: draft; the result says it is final")


class TestSeriesFeedback(unittest.TestCase):
    def series_with_r1(self) -> None:
        stage(["feedback_alta_en.json", "feedback_alta_second_en.json"])
        confirmed_series()
        ok("specs", P, "--release", "r1")
        ok("backlog", P, "--release", "r1")

    @expected_defect("D-29")
    def test_release_feedback_registers_in_the_release_and_leaves_the_project_health(self) -> None:
        with workdir():
            self.series_with_r1()
            before = ok("health", P).json
            res = cli("implementation-feedback", P, "--release", "r1", "--source", FIRST)
            self.assertEqual(res.code, 0, res.err)
            self.assertEqual(res.json["accepted"], ["IFB-001"])
            after = ok("health", P).json
            self.assertEqual((after["verdict"], after["findings"]), (before["verdict"], before["findings"]),
                             "the feedback of a release leaked into the project's health")

    @expected_defect("D-29")
    @expected_defect("D-30")
    def test_two_files_in_a_row_leave_both_findings_in_the_release_report(self) -> None:
        with workdir():
            self.series_with_r1()
            ok("implementation-feedback", P, "--release", "r1", "--source", FIRST)
            second = ok("implementation-feedback", P, "--release", "r1", "--source", SECOND)
            text = report_text(second)
            self.assertTrue("IFB-001" in text and "IFB-002" in text, "the report lists only the last file's findings")


class TestProjectFeedbackReport(unittest.TestCase):
    def test_one_file_reports_its_findings(self) -> None:
        """Control, green today: a single file is reported as before."""
        with workdir():
            stage(["feedback_alta_en.json"])
            build_to_backlog()
            first = ok("implementation-feedback", P, "--source", FIRST)
            self.assertEqual(first.json["accepted"], ["IFB-001"])
            self.assertIn("IFB-001", report_text(first))

    @expected_defect("D-30")
    def test_two_files_in_a_row_leave_both_findings_in_the_report(self) -> None:
        with workdir():
            stage(["feedback_alta_en.json", "feedback_alta_second_en.json"])
            build_to_backlog()
            ok("implementation-feedback", P, "--source", FIRST)
            second = ok("implementation-feedback", P, "--source", SECOND)
            self.assertEqual(second.json["accepted"], ["IFB-002"])
            text = report_text(second)
            self.assertTrue("IFB-001" in text and "IFB-002" in text, "the report lists only the last file's findings")


if __name__ == "__main__":
    unittest.main()
