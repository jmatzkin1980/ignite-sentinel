"""IMP-449 (release 0.48.0, H28 2a + 3b): the walk of the guide for the rules in force of a question, end to end.

Compras / supplier-registration project, in English and in Spanish, by real commands only: the first coverage question is
answered A (one rule replaced, one kept in force), a third answer revises the kept rule, and the screens agree at every step:
`/next` names the question (`coverage_question`), `/status` and `/health` stay CLEAN, nothing is replaced until the BA answers.
Answer A and answer B close the question. A confirmed release series with no kept rule opens no question (control).
Fields, keys and ids only.
"""
from __future__ import annotations

import unittest

from tests.h28_support import JsonBackend, P, ok, payload, workdir
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import coverage_gaps
from tests.test_guide_scenarios_h28_covigent import FX2A, FX9D, FX_ES, _KeptRule
from tests.test_inc9c_series_decisions import confirmed_series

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
        self.assertEqual(self.screens(), ("coverage_question", "CLEAN", "CLEAN"))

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


if __name__ == "__main__":
    unittest.main()
