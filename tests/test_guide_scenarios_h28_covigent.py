"""IMP-449 (0.48.0, H28 2a, H28-13): a re-answer is compared with EVERY rule in force of the question, not only the last answer.

The rule a coverage answer kept in force (`GAP-COV-*`, answer A, the rule the new answer did not cover) and a later revision of
it used to live side by side in silence: the comparison only looked at the previous record. Jose's rule (binding): new input
that covers LESS than what was decided asks "replace or complement?"; nothing is inferred and nothing is paired by position.
Decisions of 2026-11-30 (night): P1 the question opens when the rules in force come from more than one record or the new answer
covers fewer rules; P2 nothing retroactive; P3 a re-answer while the question is open refreshes it.

The walk, by real commands (en and es): init -> ingest -> brief -> resolve-gaps (two rules, REQ-EARS-001 and 002) -> specs ->
backlog -> resolve-gaps (one rule that adjusts 001: the first `GAP-COV`) -> answer A -> specs -> backlog (001 replaced by 003,
002 kept in force) -> resolve-gaps with a third answer that revises 002.
Fields, counts, ids and statuses only.
"""
from __future__ import annotations

import json
from pathlib import Path

from sentinel.core.paths import workspace_path
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX9D, FX_ES, P, QUESTION_DIRTY, JsonBackend, coverage_gaps, gap_rows, ok, question_verdict
from tests.guide_paths import ROOT
from tests.test_guide_scenarios_inc9d_coverage import _ChangeCoverage, _ProjectCoverage, coverage_answer
from sentinel.core import layout

FX2A = ROOT / "tests" / "fixtures" / "h28_2a"

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class _KeptRule(_ProjectCoverage):
    """The workspace of 0.44.0's scenario, one step further: the first question answered A, so REQ-EARS-002 is kept in force."""

    third = FX2A / "third_answer_en.md"
    third_two_rules = FX2A / "third_answer_two_rules_en.md"

    @classmethod
    def build_workspace(cls) -> None:
        super().build_workspace()
        import shutil

        shutil.copy(cls.third, "input/third.md")
        shutil.copy(cls.third_two_rules, "input/third-two.md")
        ok("resolve-gaps", P, "--source", "input/one-rule.md")
        ok("specs", P)
        ok("backlog", P)
        gap_id = coverage_gaps()[0][0]
        Path("input/first-question.md").write_text(coverage_answer(cls.language, gap_id, "A"), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/first-question.md")
        ok("specs", P)
        ok("backlog", P)

    # --- helpers -----------------------------------------------------------------------------------------------------
    def second_question(self) -> str:
        found = coverage_gaps()
        self.assertEqual(len(found), 2, f"expected a second GAP-COV question, found {found}")
        return found[1][0]

    def answer_second(self, option: str, name: str = "input/second-question.md") -> None:
        Path(name).write_text(coverage_answer(self.language, self.second_question(), option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", name)
        self.regenerate()

    def story_of(self, unit: str) -> str:
        readiness = json.loads((layout.artifact_path(workspace_path(P), "implementation_readiness")).read_text(encoding="utf-8"))
        return next(str(s["story_id"]) for s in readiness.get("stories", []) if s.get("source_unit") == unit)

    # --- the scenarios -----------------------------------------------------------------------------------------------
    def test_a_later_answer_that_revises_a_kept_rule_opens_a_question(self) -> None:
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED"])
        before = self.replaced_units()
        self.reanswer("input/third.md")
        self.assertEqual(sorted(status for _, status in coverage_gaps()), ["CLOSED", "OPEN"], "no question about the rules in force")
        self.assertEqual(self.replaced_units(), before, "a rule was marked replaced before anybody answered")
        self.assertEqual(list(self.statuses().values()).count("Stale"), 1, "a story went Stale before anybody answered")
        self.assertEqual(ok("next", P).json["key"], "coverage_question")
        self.assertEqual(question_verdict(), QUESTION_DIRTY)  # release review I-1: the open question holds rules

    def test_the_same_count_still_asks_when_a_rule_is_kept(self) -> None:
        """P1: rules in force from two records; the two-rule answer covers as many rules and is still asked, not paired."""
        before = self.replaced_units()
        self.reanswer("input/third-two.md")
        self.assertEqual(sorted(status for _, status in coverage_gaps()), ["CLOSED", "OPEN"])
        self.assertEqual(self.replaced_units(), before)

    def test_the_question_names_every_rule_in_force_the_answer_leaves_out(self) -> None:
        self.reanswer("input/third.md")
        gap_id = self.second_question()
        text = json.dumps(next(r for r in gap_rows() if r["id"] == gap_id), ensure_ascii=False)
        for rule in ("REQ-EARS-002", "REQ-EARS-003", "REQ-EARS-004"):
            self.assertIn(rule, text, f"{rule} is not named in the question")
        self.assertTrue("(A)" in text and "(B)" in text, "the question does not offer both ways out")

    def test_answer_a_replaces_what_the_third_answer_covers_and_keeps_the_rest(self) -> None:
        self.reanswer("input/third.md")
        self.answer_second("A")
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED", "CLOSED"])
        self.assertIn("replaced_by: SPEC-U-004", self.unit_text(2), "the kept rule the third answer revises is not replaced")
        self.assertNotIn("replaced_by:", self.unit_text(3), "the rule in force the third answer leaves out was paired by position")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001", "SPEC-U-002"])

    def test_answer_b_adds_and_replaces_nothing(self) -> None:
        before = self.replaced_units()
        self.reanswer("input/third.md")
        self.answer_second("B")
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED", "CLOSED"])
        self.assertEqual(self.replaced_units(), before)
        self.assertEqual(self.unit_count(), 4)

    def test_a_flipped_answer_undoes_the_first(self) -> None:
        self.reanswer("input/third.md")
        self.answer_second("A")
        story = self.story_of("SPEC-U-002")
        self.assertEqual(self.statuses()[story], "Stale")
        self.answer_second("B", "input/flip-b.md")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001"], "answer B left the kept rule replaced")
        self.assertNotEqual(self.statuses()[story], "Stale", "answer B left the story Stale")
        self.answer_second("A", "input/flip-a.md")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001", "SPEC-U-002"])
        self.assertEqual(self.statuses()[story], "Stale")

    def test_a_story_moved_by_hand_is_respected_when_the_answer_flips(self) -> None:
        self.reanswer("input/third.md")
        self.answer_second("A")
        story = self.story_of("SPEC-U-002")
        ok("story-status", P, "--story", story, "--set", "Ready")
        self.answer_second("B", "input/flip-b.md")
        self.assertEqual(self.statuses()[story], "Ready", "the flip overwrote what the BA did by hand")

    def test_a_re_answer_while_the_question_is_open_refreshes_it(self) -> None:
        """P3: one question per key; the newest answer is the one the question asks about."""
        self.reanswer("input/third.md")
        first = self.second_question()
        self.reanswer("input/third-two.md")
        open_rows = [gap for gap, status in coverage_gaps() if status == "OPEN"]
        self.assertEqual(open_rows, [first], "a second open question was opened instead of refreshing the first")
        text = json.dumps(next(r for r in gap_rows() if r["id"] == first), ensure_ascii=False)
        self.assertIn("REQ-EARS-006", text, "the open question does not ask about the newest answer")


for _name in [n for n in dir(_ProjectCoverage) if n.startswith("test_")]:
    setattr(_KeptRule, _name, None)  # 0.44.0's scenarios run in their own module


class TestKeptRule(_KeptRule, SnapshotWorkspaceCase):
    """English workspace."""


class TestKeptRuleEs(_KeptRule, SnapshotWorkspaceCase):
    """Spanish workspace: the same walk, the question in Spanish."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)
    first_answers = FX9D / "coverage_answers_es.md"
    one_rule = FX9D / "coverage_one_rule_es.md"
    third = FX2A / "third_answer_es.md"
    third_two_rules = FX2A / "third_answer_two_rules_es.md"

    def test_the_question_is_in_spanish(self) -> None:
        self.reanswer("input/third.md")
        row = next(r for r in gap_rows() if r["id"] == self.second_question())
        self.assertIn("¿La nueva respuesta reemplaza o complementa", row["question"])


class TestWithoutAKeptRule(_ProjectCoverage, SnapshotWorkspaceCase):
    """Control: with one record in force (same-count answers) each re-answer asks once and answer A replaces by text.

    H29-02 (0.52.0, SC-02): this control pinned "nothing is asked, the same count pairs by position" (0.43.0); a same-count
    re-answer now asks too. What it still pins: one record in force at a time, one question per re-answer, A chains."""

    def test_without_a_kept_rule_each_re_answer_asks_once(self) -> None:
        t = {"answer": "Answer", "owner": "Owner / source", "evidence": "Evidence or reference", "status": "Decision status"}
        for index, extra in enumerate(("", " and the date")):
            text = (f"### GAP-ACCEPTANCE\n- {t['answer']}: {self.same_count[:-1]}{extra}.\n- {t['owner']}: Head of Purchasing\n"
                    f"- {t['evidence']}: board note 2026-11-2{index + 7}\n- {t['status']}: confirmed\n")
            Path(f"input/same-{index}.md").write_text(text, encoding="utf-8")
            self.reanswer(f"input/same-{index}.md")
            pending = [gap_id for gap_id, status in coverage_gaps() if status == "OPEN"]
            self.assertEqual(len(pending), 1, f"expected one open GAP-COV question, found {coverage_gaps()}")
            Path(f"input/cov-{index}.md").write_text(coverage_answer("en", pending[0], "A"), encoding="utf-8")
            ok("resolve-gaps", P, "--source", f"input/cov-{index}.md")
            self.regenerate()
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED", "CLOSED"])
        self.assertEqual(self.replaced_units(), ["SPEC-U-001", "SPEC-U-002", "SPEC-U-003", "SPEC-U-004"])


for _name in [n for n in dir(_ProjectCoverage) if n.startswith("test_")]:
    setattr(TestWithoutAKeptRule, _name, None)


class TestChangeSideControl(_ChangeCoverage, __import__("unittest").TestCase):
    """Control, green today (D-47): a change already compares with the rows in force; 2a must not break it."""

    revise_kept = ("When an analyst opens the pending list, the system shall list the incomplete registrations "
                   "sorted by the date they were saved.")

    def test_change_side_already_compares_against_the_rules_in_force(self) -> None:
        from tests.inc9d_support import workdir

        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            self.answer_question(cid, "A")
            res = self.answer(cid, self.revise_kept)
            self.assertEqual(res["superseded_rows"], [])
            self.assertEqual(sorted(status for _, status in coverage_gaps(P, cid)), ["CLOSED", "OPEN"])


for _name in [n for n in dir(_ChangeCoverage) if n.startswith("test_")]:
    setattr(TestChangeSideControl, _name, None)
