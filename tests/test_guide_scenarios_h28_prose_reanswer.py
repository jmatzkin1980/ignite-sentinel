"""IMP-450 (0.49.0, H28 2c-a, H28-19): a re-answer with no EARS rule at all, of a question with rules in force, asks.

Jose's rule (binding): new input that covers LESS than what was decided asks "replace or complement?"; nothing is inferred.
A prose re-answer covers none of the rules in force, so it is the extreme case of "fewer rules". It used to stop early in
`materialize_ears_requirements` (no EARS candidate, nothing to do) and never reached the question. It arrives two ways and
both go through the same function: the minutes of `/sync` (structured `### GAP-...` blocks) and an answer of `/resolve-gaps`.
The change side already asks in that case (guide p. 12).

The walk, by real commands (en and es): init -> ingest -> brief -> resolve-gaps (two rules, REQ-EARS-001 and 002) -> specs ->
backlog -> sync minutes that answer GAP-ACCEPTANCE again in prose. Fields, counts, ids and statuses only.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from sentinel.core.paths import workspace_path
from tests.guide_paths import ROOT
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX9D, FX_ES, P, QUESTION_DIRTY, JsonBackend, coverage_gaps, gap_rows, ok, question_verdict
from tests.test_guide_scenarios_inc9d_coverage import _ProjectCoverage, coverage_answer
from sentinel.core import layout

FX2C = ROOT / "tests" / "fixtures" / "h28_2c"
RULES = ("REQ-EARS-001", "REQ-EARS-002")

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def _stage_2c(language: str) -> None:
    for name in ("minutes_prose", "minutes_other_gap", "prose_reanswer"):
        shutil.copy(FX2C / f"{name}_{language}.md", f"input/{name}.md")


class _ProseReanswer:
    """0.44.0's workspace (two rules decided before the first backlog, then specs and backlog), plus the 2c inputs.

    Its build and helpers are borrowed from `_ProjectCoverage`, not inherited, so its scenarios do not run twice."""

    language = _ProjectCoverage.language
    request = _ProjectCoverage.request
    first_answers = _ProjectCoverage.first_answers
    one_rule = _ProjectCoverage.one_rule
    regenerate = _ProjectCoverage.regenerate
    reanswer = _ProjectCoverage.reanswer
    unit_text = _ProjectCoverage.unit_text
    unit_count = _ProjectCoverage.unit_count
    replaced_units = _ProjectCoverage.replaced_units
    statuses = _ProjectCoverage.statuses
    ws = _ProjectCoverage.ws

    @classmethod
    def build_workspace(cls) -> None:
        _ProjectCoverage.build_workspace.__func__(cls)
        _stage_2c(cls.language)

    # --- helpers -----------------------------------------------------------------------------------------------------
    def sync(self, name: str) -> dict:
        result = ok("sync", P, "--source", f"input/{name}.md", "--kind", "answers").json
        self.regenerate()
        return result

    def open_questions(self) -> list[str]:
        return [gap for gap, status in coverage_gaps() if status == "OPEN"]

    def question_text(self, gap_id: str) -> str:
        return json.dumps(next(r for r in gap_rows() if r["id"] == gap_id), ensure_ascii=False)

    def answer(self, gap_id: str, option: str, name: str) -> None:
        Path(name).write_text(coverage_answer(self.language, gap_id, option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", name)
        self.regenerate()

    def rules_in_force_rows(self) -> list[dict[str, str]]:
        from sentinel.generation import parse_ears_requirements

        text = (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")
        return [{"id": str(r["id"]), "statement": str(r["statement"])} for r in parse_ears_requirements(text) if r["id"] in RULES]

    # --- the scenarios -----------------------------------------------------------------------------------------------
    def test_minutes_that_reanswer_without_rules_open_the_question(self) -> None:
        before = self.replaced_units()
        self.sync("minutes_prose")
        opened = self.open_questions()
        self.assertEqual(len(opened), 1, f"no GAP-COV question for the prose re-answer: {coverage_gaps()}")
        for rule in RULES:
            self.assertIn(rule, self.question_text(opened[0]), f"{rule} is not named in the question")
        self.assertEqual(self.replaced_units(), before, "a rule was marked replaced before anybody answered")
        self.assertEqual(ok("next", P).json["key"], "coverage_question")
        self.assertEqual(question_verdict(), QUESTION_DIRTY)  # release review I-1: the open question holds rules

    def test_resolve_gaps_prose_reanswer_opens_the_same_question(self) -> None:
        before = self.replaced_units()
        self.reanswer("input/prose_reanswer.md")
        opened = self.open_questions()
        self.assertEqual(len(opened), 1, f"no GAP-COV question for the prose re-answer: {coverage_gaps()}")
        text = self.question_text(opened[0])
        self.assertTrue(all(rule in text for rule in RULES) and "(A)" in text and "(B)" in text)
        self.assertEqual(self.replaced_units(), before)

    def test_minutes_that_do_not_mention_the_gap_open_nothing(self) -> None:
        self.sync("minutes_other_gap")
        self.assertEqual(coverage_gaps(), [], "minutes that do not answer the rules' question opened one")

    def test_answer_b_keeps_the_rules_a_retires_them(self) -> None:
        before = self.replaced_units()
        self.sync("minutes_prose")
        gap_id = self.open_questions()[0]
        self.answer(gap_id, "B", "input/answer-b.md")
        self.assertEqual(coverage_gaps(), [(gap_id, "CLOSED")])
        self.assertEqual(self.replaced_units(), before, "answer B retired a rule")
        self.answer(gap_id, "A", "input/answer-a.md")
        self.assertEqual(coverage_gaps(), [(gap_id, "CLOSED")])
        entry = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))["coverage_questions"][gap_id]
        self.assertEqual((entry["option"], entry["replaces"]), ("A", {rule: "" for rule in RULES}), "answer A did not retire every rule")
        self.reanswer("input/prose_reanswer.md")
        self.assertEqual(self.open_questions(), [], "rules answer A retired were asked about again")

    def test_a_second_prose_reanswer_after_b_asks_again(self) -> None:
        self.sync("minutes_prose")
        gap_id = self.open_questions()[0]
        self.answer(gap_id, "B", "input/answer-b.md")
        self.reanswer("input/prose_reanswer.md")
        self.assertEqual(self.open_questions(), [gap_id], "a later prose re-answer of the kept rules asked nothing")

    def test_prose_reanswer_with_an_open_omission_question(self) -> None:
        """Review Focus 3: an open omission question already asks retire-or-keep for every rule in force; the prose
        re-answer does not open a second question about the same rules, and the omission question is not refreshed."""
        from sentinel.coverage_question import open_omission

        # The omission question is what `/ingest --replace` (W-R) opens; that command is not on this branch, so the public
        # sink it calls opens it here (no state write by hand). Task 8 may walk it through the command instead.
        omission = open_omission(P, "GAP-ACCEPTANCE", self.rules_in_force_rows(), "replaced_document", "input/request_v2.md",
                                 self.language)
        before = self.question_text(omission)
        self.sync("minutes_prose")
        self.assertEqual(self.open_questions(), [omission], "a second question about the same rules was opened")
        self.assertEqual(self.question_text(omission), before, "the omission question was refreshed by the prose re-answer")
        self.answer(omission, "A", "input/omission-a.md")
        self.reanswer("input/prose_reanswer.md")
        self.assertEqual(self.open_questions(), [], "rules already retired were asked about again")


class _BeforeBacklog:
    """Before the first backlog nothing is replaced or stamped; H29-02 (0.52.0, SC-02): the prose re-answer asks there too.

    This class pinned "nothing is asked before the first backlog" (0.43.0's design); the owner's ruling for H29-02 screens
    every re-answer of a question with rules in force, before and after the first backlog. Stamping stays after-backlog."""

    language = "en"
    request: tuple[str, Path] = ("request_alta_en.md", _ProjectCoverage.request[1])
    first_answers = FX9D / "coverage_answers_en.md"

    @classmethod
    def build_workspace(cls) -> None:
        import os

        from tests.inc9d_support import stage

        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage([cls.request[0]], cls.request[1])
        shutil.copy(cls.first_answers, "input/answers.md")
        _stage_2c(cls.language)
        ok("init", P)
        ok("ingest", P, "--source", f"input/{cls.request[0]}")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("resolve-gaps", P, "--source", "input/answers.md")

    def test_before_the_first_backlog_it_asks_and_stamps_nothing(self) -> None:
        ok("sync", P, "--source", "input/minutes_prose.md", "--kind", "meetings")
        ok("resolve-gaps", P, "--source", "input/prose_reanswer.md")
        self.assertEqual([status for _, status in coverage_gaps()], ["OPEN"], "one question, asked once for both prose re-answers")
        state = json.loads((workspace_path(P) / layout.rel("state")).read_text(encoding="utf-8"))
        (entry,) = state.get("coverage_questions", {}).values()
        self.assertEqual(([o["id"] for o in entry["old"]], entry["new"]), (list(RULES), []))
        self.assertEqual(state.get("ears_after_backlog", []), [])


class TestProseReanswer(_ProseReanswer, SnapshotWorkspaceCase):
    """English workspace."""


class TestProseReanswerEs(_ProseReanswer, SnapshotWorkspaceCase):
    """Spanish workspace: the same walk, the same question."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)
    first_answers = FX9D / "coverage_answers_es.md"
    one_rule = FX9D / "coverage_one_rule_es.md"


class TestProseReanswerBeforeBacklog(_BeforeBacklog, SnapshotWorkspaceCase):
    """English workspace, no backlog yet."""


class TestProseReanswerBeforeBacklogEs(_BeforeBacklog, SnapshotWorkspaceCase):
    """Spanish workspace, no backlog yet."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)
    first_answers = FX9D / "coverage_answers_es.md"
