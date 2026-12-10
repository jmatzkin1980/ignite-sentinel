"""IMP-450 (0.49.0, H28 2b, H28-15, 16, 17): `/ingest --replace` never drops a decision in silence.

Replacing the primary requirement used to rewrite `gaps.md` and `requirements.md` from scratch: the open coverage question
(`GAP-COV-*`) and the series' client question (`GAP-SPLIT-*`) vanished while the state still held them open (I-3 of 0.44.0,
H28-15), and the decided EARS rules went with the old file, so the next answer reused `REQ-EARS-001` (H28-16). Jose's rule
(binding): new input that covers LESS than what was decided asks "replace or complement?"; nothing is inferred. Decisions of
2026-12-04: P1 rules the client decided that rest on nothing the old document said stay in force and the result lists them;
only the rules of something the new document no longer mentions are asked about (H28-17); P2 a document retires a rule only
with the marker `Delta: REMOVED` next to its id or quoted text; P3 answered gaps whose rules are kept stay closed.

The walk, by real commands (en and es): init -> ingest (v1: the request plus its approval workflow) -> brief -> resolve-gaps
(two rules, REQ-EARS-001 and 002) -> specs -> backlog -> resolve-gaps (one rule, 003: the first `GAP-COV`, open) ->
ingest --replace (v2: the request without the approval workflow).
Fields, counts, ids and statuses only.
"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from tests.guide_paths import ROOT
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX9D, P, QUESTION_DIRTY, JsonBackend, cli, coverage_gaps, gap_rows, gap_status, ok, question_verdict, workdir
from tests.test_guide_scenarios_inc9d_coverage import _ProjectCoverage, coverage_answer
from sentinel.core import layout

FX2A = ROOT / "tests" / "fixtures" / "h28_2a"
FX2B = ROOT / "tests" / "fixtures" / "h28_2b"

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class _Replace(_ProjectCoverage):
    """0.44.0's coverage walk on a request that states its approval workflow, one rule answered again (question open)."""

    request = ("request_alta_v1_en.md", FX2B)
    v2 = FX2B / "request_alta_v2_en.md"
    v2_retires = FX2B / "request_alta_v2_retires_en.md"
    reworded = FX2B / "request_alta_v1_reworded_en.md"
    third = FX2A / "third_answer_en.md"

    @classmethod
    def build_workspace(cls) -> None:
        super().build_workspace()
        for name, path in (("v2", cls.v2), ("v2-retires", cls.v2_retires), ("v1-reworded", cls.reworded), ("third", cls.third)):
            if path is not None:
                shutil.copy(path, f"input/{name}.md")
        ok("resolve-gaps", P, "--source", "input/one-rule.md")

    # --- helpers -----------------------------------------------------------------------------------------------------
    def replace(self, name: str = "input/v2.md") -> dict:
        return ok("ingest", P, "--source", name, "--replace").json["replaced"]

    def requirements(self) -> str:
        return (layout.artifact_path(self.ws, "requirements")).read_text(encoding="utf-8")

    def row_text(self, gap_id: str) -> str:
        return json.dumps(next(r for r in gap_rows() if r["id"] == gap_id), ensure_ascii=False)

    def opened_by(self, before: set[str]) -> list[str]:
        return [gap for gap, _ in coverage_gaps() if gap not in before]

    def reapply_answers(self) -> None:
        ok("resolve-gaps", P, "--source", "input/answers.md")

    def answer(self, gap_id: str, option: str, name: str = "input/omission.md") -> None:
        Path(name).write_text(coverage_answer(self.language, gap_id, option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", name)

    def open_question(self) -> str:
        found = coverage_gaps()
        self.assertEqual([status for _, status in found], ["OPEN"], f"the walk should leave one open GAP-COV, found {found}")
        return found[0][0]

    # --- H28-15: the open questions survive -----------------------------------------------------------------------------
    def test_replace_keeps_the_open_coverage_question_answerable(self) -> None:
        carried = self.open_question()
        self.replace()
        self.assertIn((carried, "OPEN"), coverage_gaps(), "the open coverage question left gaps.md")
        self.reapply_answers()  # the replace reopens the answered gaps without rules (GAP-USERS blocks): `/next` names them first
        self.regenerate()  # and the derived artifacts are behind the answers (health DIRTY before the replace already)
        self.assertEqual(ok("next", P).json["key"], "coverage_question")
        self.answer(carried, "A", "input/carried.md")
        self.assertEqual(gap_status(carried), "CLOSED", "the carried question cannot be answered any more")

    # --- H28-16: the decided rules stay, their ids are never reused -----------------------------------------------------
    def test_replace_keeps_the_decided_rules_and_never_reuses_their_ids(self) -> None:
        self.replace()
        text = self.requirements()
        for rule in ("REQ-EARS-001", "REQ-EARS-002", "REQ-EARS-003"):
            self.assertIn(f"| {rule} |", text, f"{rule} left requirements.md")
        ok("resolve-gaps", P, "--source", "input/third.md")
        text = self.requirements()
        self.assertIn("| REQ-EARS-004 |", text, "the next answer did not continue the numbering")
        self.assertEqual(text.count("| REQ-EARS-001 |"), 1, "REQ-EARS-001 was reused")

    def test_an_answered_gap_whose_rules_are_kept_stays_closed(self) -> None:
        """P3: the gap the rules answer keeps its answer; nothing has to be answered again for it."""
        self.replace()
        self.assertEqual(gap_status("GAP-ACCEPTANCE"), "CLOSED")

    # --- H28-17: what the new document no longer mentions is asked about ------------------------------------------------
    def test_a_removed_element_with_rules_opens_the_question(self) -> None:
        before = {gap for gap, _ in coverage_gaps()}
        units = self.replaced_units()
        res = self.replace()
        opened = self.opened_by(before)
        self.assertEqual(len(opened), 1, f"expected one question about what v2 leaves out, found {opened}")
        self.assertEqual(res["questions_opened"], opened)
        text = self.row_text(opened[0])
        self.assertIn("REQ-EARS-001", text, "the rule of the approval workflow is not named")
        self.assertNotIn("REQ-EARS-002", text, "a rule that rests on nothing the old document said was asked about (P1)")
        self.assertTrue("(A)" in text and "(B)" in text)
        self.assertIn("REQ-EARS-002", res["rules_carried"], "the rule kept in force is not listed (P1)")
        self.reapply_answers()
        self.regenerate()
        self.assertEqual(self.replaced_units(), units, "a rule was marked replaced before anybody answered")
        self.assertEqual(ok("next", P).json["key"], "coverage_question")
        self.assertEqual(question_verdict(), QUESTION_DIRTY)  # release review I-1: the open question holds rules

    def test_answer_a_retires_the_rules_the_document_no_longer_mentions(self) -> None:
        before = {gap for gap, _ in coverage_gaps()}
        question = self.replace()["questions_opened"][0]
        self.answer(question, "A")
        self.assertEqual(gap_status(question), "CLOSED")
        again = self.replace()
        self.assertNotIn("REQ-EARS-001", again["rules_carried"], "answer A left the rule in force")
        self.assertEqual(again["questions_opened"], [], "the answered question was asked again")
        self.assertEqual(self.opened_by(before), [question])

    def test_answer_b_keeps_them_in_force(self) -> None:
        question = self.replace()["questions_opened"][0]
        self.answer(question, "B")
        self.assertEqual(gap_status(question), "CLOSED")
        again = self.replace()
        self.assertIn("REQ-EARS-001", again["rules_carried"], "answer B retired the rule")
        self.assertEqual(again["questions_opened"], [])

    def test_explicit_retirement_applies_without_asking(self) -> None:
        """P2: `Delta: REMOVED REQ-EARS-001` in the new document retires the rule; nothing is asked."""
        before = {gap for gap, _ in coverage_gaps()}
        res = self.replace("input/v2-retires.md")
        self.assertEqual(res["rules_retired"], ["REQ-EARS-001"])
        self.assertEqual(res["questions_opened"], [])
        self.assertEqual(self.opened_by(before), [])
        self.assertEqual(self.replace()["questions_opened"], [], "a retired rule was asked about by the next replace")

    # --- controls ---------------------------------------------------------------------------------------------------------
    def test_unchanged_document_opens_nothing(self) -> None:
        before = {gap for gap, _ in coverage_gaps()}
        self.replace(f"input/{self.request[0]}")
        self.assertEqual(self.opened_by(before), [])

    def test_a_reworded_element_opens_nothing(self) -> None:
        """Review Focus 2: an element only reworded (its label changes, its sentence does not) is not one left out."""
        before = {gap for gap, _ in coverage_gaps()}
        self.replace("input/v1-reworded.md")
        self.assertEqual(self.opened_by(before), [])

    def test_reapplying_the_same_saved_answer_replaces_no_story(self) -> None:
        """Review Focus 1: the rules are kept, so re-applying the same answer replaces nothing by identical rules."""
        units = self.replaced_units()
        self.replace(f"input/{self.request[0]}")
        self.reapply_answers()
        backlog = self.regenerate()
        self.assertEqual(self.replaced_units(), units)
        self.assertEqual(backlog.get("replaced_stories", {}), {})
        self.assertNotIn("Stale", set(self.statuses().values()))


for _name in [n for n in dir(_ProjectCoverage) if n.startswith("test_")]:
    setattr(_Replace, _name, None)  # 0.44.0's scenarios run in their own module


class TestReplace(_Replace, SnapshotWorkspaceCase):
    """English workspace."""


class TestReplaceEs(_Replace, SnapshotWorkspaceCase):
    """Spanish workspace: the same walk, the question in Spanish."""

    language = "es"
    request = ("request_alta_v1_es.md", FX2B)
    first_answers = FX9D / "coverage_answers_es.md"
    one_rule = FX9D / "coverage_one_rule_es.md"
    v2 = FX2B / "request_alta_v2_es.md"
    v2_retires = FX2B / "request_alta_v2_retires_es.md"
    reworded = None
    third = FX2A / "third_answer_es.md"
    test_a_reworded_element_opens_nothing = None  # the rewording control runs in English only

    def test_the_question_is_in_spanish(self) -> None:
        question = self.replace()["questions_opened"][0]
        row = next(r for r in gap_rows() if r["id"] == question)
        self.assertIn("¿El documento nuevo reemplaza o complementa", row["question"])


class TestSeriesReplace(unittest.TestCase):
    """H28-15 in a confirmed series: the client's question (`GAP-SPLIT-CLIENT`) survives the replace."""

    def test_series_client_question_survives_replace(self) -> None:
        from tests.test_inc9c_series_decisions import confirmed_series

        with workdir():
            confirmed_series()
            self.assertEqual(gap_status("GAP-SPLIT-CLIENT"), "OPEN")
            res = cli("ingest", P, "--source", "input/series_request_en.md", "--replace")
            self.assertEqual(res.code, 0, res.err)
            self.assertEqual(gap_status("GAP-SPLIT-CLIENT"), "OPEN", "the series' client question left gaps.md")
            self.assertIn("GAP-SPLIT-CLIENT", res.json["replaced"]["questions_carried"])


if __name__ == "__main__":
    unittest.main()
