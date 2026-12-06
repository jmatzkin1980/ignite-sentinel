"""IMP-441 (0.44.0) release walk, lean: the corrections seen from the CLI, in both languages and in a series.

- project, es and en: `/init` -> `/validate` (VALID with the "nothing generated yet" warning) -> backlog -> a rule answer with
  fewer rules -> `GAP-COV` open, nothing Stale, `/health` DIRTY only by the question (release review I-1) -> `Option: A` -> the replacement is recorded; event ids `EVT-`.
- series: `/implementation-feedback --release r1` twice -> the report accumulates; the release validates with its own feedback blocker, not a phantom one.
The change-side coverage leg lives in the 9b tests; the change story text in `test_inc9d_story_text`.
"""
from __future__ import annotations

import json
import re
import unittest

from tests import test_guide_scenarios_inc9d_coverage as cov
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import P, QUESTION_DIRTY, JsonBackend, cli, coverage_gaps, ok, question_verdict, stage, workdir
from tests.test_guide_scenarios_inc9d_series import FIRST, SECOND, report_text
from tests.test_inc9c_series_decisions import confirmed_series

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class _ProjectWalk(cov._ProjectCoverage):
    def test_walk(self) -> None:
        empty = cli("init", "EMPTYP")
        self.assertEqual(empty.code, 0, empty.err)
        validated = cli("validate", "EMPTYP")
        self.assertEqual(validated.code, 0, validated.err)
        self.assertIn("nothing_generated_yet", validated.out)

        resolved = ok("resolve-gaps", P, "--source", "input/one-rule.md")
        self.assertTrue(re.fullmatch(r"EVT-\d{3}", resolved.json["event_id"]), resolved.json)
        self.assertNotIn("change_id", resolved.json)
        self.regenerate()
        self.assertEqual([status for _, status in coverage_gaps()], ["OPEN"])
        self.assertEqual(self.replaced_units(), [])
        self.assertNotIn("Stale", set(self.statuses().values()))
        self.assertEqual(ok("next", P).json["key"], "coverage_question")
        self.assertEqual(question_verdict(), QUESTION_DIRTY)  # release review I-1: the open question holds rules

        self.answer_question("A")
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED"])
        self.assertIn("replaced_by: SPEC-U-003", self.unit_text(1))
        self.assertNotIn("replaced_by:", self.unit_text(2))


class ProjectWalkEn(_ProjectWalk, SnapshotWorkspaceCase):
    pass


class ProjectWalkEs(_ProjectWalk, SnapshotWorkspaceCase):
    language = "es"
    request = ("pedido_alta.md", cov.FX_ES)
    first_answers = cov.FX9D / "coverage_answers_es.md"
    one_rule = cov.FX9D / "coverage_one_rule_es.md"
    # H29-02: the Spanish rules, as the es scenario has them (the English ones only "replaced" by position, never by text)
    same_count = cov.TestCoverageQuestionEs.same_count


class SeriesWalk(unittest.TestCase):
    def test_release_feedback_twice_accumulates_and_the_release_validates(self) -> None:
        with workdir():
            stage(["feedback_alta_en.json", "feedback_alta_second_en.json"])
            confirmed_series()
            ok("specs", P, "--release", "r1")
            ok("backlog", P, "--release", "r1")
            ok("implementation-feedback", P, "--release", "r1", "--source", FIRST)
            second = ok("implementation-feedback", P, "--release", "r1", "--source", SECOND)
            text = report_text(second)
            self.assertTrue("IFB-001" in text and "IFB-002" in text, text)
            self.assertTrue(re.fullmatch(r"EVT-\d{3}", second.json["event_id"]), second.json)
            self.assertEqual(ok("health", P).json["verdict"], "CLEAN")
            validated = cli("validate", P, "--release", "r1")
            self.assertIn(validated.code, (0, 5), validated.err)
            blockers = json.dumps(validated.json, ensure_ascii=False)
            self.assertNotIn("memory index", blockers.lower(), "a phantom memory-index blocker in the release")
            self.assertIn("Open implementation feedback blocks DoD", blockers, "the real blocker is the feedback of the release")
            self.assertEqual(cli("status", P, "--release", "r1").code, 0)


if __name__ == "__main__":
    unittest.main()
