"""IMP-449 (release 0.48.0, H28 2a + 3b): the walk of the guide for the rules in force of a question, end to end.

Compras / supplier-registration project, in English and in Spanish, by real commands only: the first coverage question is
answered A (one rule replaced, one kept in force), a third answer revises the kept rule, and the screens agree at every step:
`/next` names the question (`coverage_question`), `/status` and `/health` are DIRTY only by it (0.52.0 release review I-1),
nothing is replaced until the BA answers.
Answer A and answer B close the question. A confirmed release series with no kept rule opens no question (control).
Fields, keys and ids only.

Fix round from the early review (0.48.0): a re-answer while the question is open sets the earlier, undecided answer (the
draft) aside, so answer A pairs the newest rule with the rule in force it revises, never with the draft (I-2); answers given
before the first backlog count as records in force (M-1); a retired rule never pairs by position (M-2); a legacy question
of 0.43.0 is not refreshed (M-4).
"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from sentinel.compilers.specs import replaced_ears_rows
from sentinel.coverage_question import _open_rules
from tests.h28_support import JsonBackend, P, ok, payload, workdir
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX, QUESTION_DIRTY, coverage_gaps, question_verdict
from tests.test_guide_scenarios_h28_covigent import FX2A, FX9D, FX_ES, _KeptRule
from tests.test_inc9c_series_decisions import confirmed_series
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
R1 = ["--release", "r1"]


class _Walk(_KeptRule):
    def screens(self) -> tuple[str, str, str]:
        return payload("next", P)["key"], payload("status", P)["health"], payload("health", P)["verdict"]

    def open_second_question(self) -> None:
        self.reanswer("input/third.md")
        self.regenerate()
        self.assertEqual(sorted(status for _, status in coverage_gaps()), ["CLOSED", "OPEN"])
        self.assertEqual(self.screens(), ("coverage_question", "DIRTY", "DIRTY"))  # release review I-1
        self.assertEqual(question_verdict(), QUESTION_DIRTY)

    def test_the_screens_agree_while_the_question_is_open_and_after_answer_a(self) -> None:
        self.open_second_question()
        before = self.replaced_units()
        self.answer_second("A")
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED", "CLOSED"])
        self.assertEqual(len(self.replaced_units()), len(before) + 1, "answer A replaced nothing or more than what it covers")
        next_key, status_health, verdict = self.screens()
        self.assertNotEqual(next_key, "coverage_question")
        self.assertEqual((status_health, verdict), ("CLEAN", "CLEAN"))

    def test_answer_b_closes_the_question_and_replaces_nothing(self) -> None:
        self.open_second_question()
        before = self.replaced_units()
        self.answer_second("B")
        self.assertEqual(self.replaced_units(), before)
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED", "CLOSED"])
        self.assertNotEqual(payload("next", P)["key"], "coverage_question")

    # --- I-2: the refreshed question decides the draft too ----------------------------------------------------------
    def in_force_units(self) -> list[str]:
        units = sorted(path.stem for path in (layout.artifact_path(self.ws, "units_dir")).glob("SPEC-U-*.md"))
        return [unit for unit in units if unit not in self.replaced_units()]

    def refresh(self) -> None:
        """Third answer (draft REQ-EARS-004) opens the question; the two-rule answer (005 = 004 corrected, 006 new) refreshes it."""
        self.reanswer("input/third.md")
        self.reanswer("input/third-two.md")
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED", "OPEN"])

    def test_refresh_then_a_replaces_the_revised_rule_and_retires_the_draft(self) -> None:
        self.refresh()
        self.answer_second("A")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001", "SPEC-U-002", "SPEC-U-004"],
                         "after a refresh, A kept the revised rule in force next to its revision")
        self.assertEqual(self.in_force_units(), ["SPEC-U-003", "SPEC-U-005", "SPEC-U-006"])

    def test_refresh_then_b_adds_the_newest_answer_and_keeps_the_draft(self) -> None:
        """H29-02 fix round 1 (owner ruling): B keeps everything, the draft too (this test pinned that B retired it)."""
        self.refresh()
        self.answer_second("B")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001"], "after a refresh, B retired the draft")
        self.assertEqual(self.in_force_units(), ["SPEC-U-002", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006"])


class TestWalkEnglish(_Walk, SnapshotWorkspaceCase):
    """English workspace."""


class TestWalkSpanish(_Walk, SnapshotWorkspaceCase):
    """Spanish workspace: the same walk."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)
    first_answers = FX9D / "coverage_answers_es.md"
    one_rule = FX9D / "coverage_one_rule_es.md"
    third = FX2A / "third_answer_es.md"
    third_two_rules = FX2A / "third_answer_two_rules_es.md"


class TestSeriesWithoutAKeptRule(unittest.TestCase):
    def test_a_confirmed_series_opens_no_question(self) -> None:
        with workdir():
            confirmed_series()
            for command in ("specs", "backlog"):
                ok(command, P, *R1)
            self.assertEqual(coverage_gaps(), [])
            self.assertNotEqual(payload("next", P, *R1)["key"], "coverage_question")
            self.assertEqual(payload("health", P, *R1)["verdict"], "CLEAN")


class TestAnswersBeforeTheFirstBacklog(unittest.TestCase):
    """M-1 (declared in 0.48.0): two answers given before the first backlog are two records in force; a later re-answer asks.

    H29-02 (0.52.0, SC-02): the second answer before the backlog no longer only accumulates; it asks right away, and the
    re-answer after the backlog refreshes that open question (P3) instead of opening a second one."""

    def test_a_re_answer_after_the_backlog_opens_a_question(self) -> None:
        fixtures = Path(_Walk.first_answers).parent
        with workdir():
            from tests.inc9d_support import stage

            stage(["request_alta_en.md"], FX)
            shutil.copy(fixtures / "coverage_answers_en.md", "input/answers.md")
            shutil.copy(FX2A / "third_answer_en.md", "input/early.md")
            shutil.copy(FX2A / "third_answer_two_rules_en.md", "input/late.md")
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            ok("resolve-gaps", P, "--source", "input/answers.md")
            ok("resolve-gaps", P, "--source", "input/early.md")
            ok("specs", P)
            ok("backlog", P)
            early = coverage_gaps()
            self.assertEqual([status for _, status in early], ["OPEN"], "a re-answer before the first backlog asks too (H29-02)")
            ok("resolve-gaps", P, "--source", "input/late.md")
            self.assertEqual(coverage_gaps(), early, "the open question is refreshed, not doubled")


class TestPurePieces(unittest.TestCase):
    FIRST, SECOND, THIRD = "`GAP-ACCEPTANCE` / `CHG-001`", "`GAP-ACCEPTANCE` / `CHG-002`", "`GAP-ACCEPTANCE` / `CHG-003`"

    def test_a_retired_rule_never_pairs_by_position(self) -> None:
        """M-2: A on an answer with no rule retired REQ-EARS-001 (-> ""); a later answer must not pair with it by position."""
        rows = [{"id": "REQ-EARS-001", "statement": "rule 1", "source": self.FIRST},
                {"id": "REQ-EARS-002", "statement": "rule 2", "source": self.THIRD}]
        self.assertEqual(replaced_ears_rows(rows, {"REQ-EARS-002"}, {"REQ-EARS-001": ""}, set()), {})

    def test_a_legacy_question_is_not_refreshed(self) -> None:
        """M-4: a question opened by `reconcile_legacy_pairs` keeps its rows; a re-answer does not refresh it."""
        found = {"GAP-COV-1": {"kind": "rules", "key": "GAP-ACCEPTANCE", "status": "open", "legacy": True},
                 "GAP-COV-2": {"kind": "rules", "key": "GAP-ACCEPTANCE", "status": "open"}}
        self.assertEqual(_open_rules(found, "GAP-ACCEPTANCE", refreshable=True), ["GAP-COV-2"])
        self.assertEqual(_open_rules(found, "GAP-ACCEPTANCE"), ["GAP-COV-1", "GAP-COV-2"])


if __name__ == "__main__":
    unittest.main()
