"""IMP-449 (0.48.0, H28-13): the pure pieces of "rules in force per question" the walks do not reach one by one.

The walks (a kept rule revised later, A, B, flips, refresh, es/en, controls) are in `tests/test_guide_scenarios_h28_covigent.py`.
Here: which rows are in force, when the question opens (P1), and that positional pairing never survives an asked record.
"""
from __future__ import annotations

import unittest

from sentinel.compilers.specs import replaced_ears_rows
from sentinel.coverage_question import in_force_rows, needs_question

FIRST, SECOND, THIRD = "`GAP-ACCEPTANCE` / `CHG-001`", "`GAP-ACCEPTANCE` / `CHG-002`", "`GAP-ACCEPTANCE` / `CHG-003`"


def _rows(*sources: str) -> list[dict[str, str]]:
    return [{"id": f"REQ-EARS-{i:03d}", "statement": f"rule {i}", "source": src} for i, src in enumerate(sources, start=1)]


def _ids(groups: list[list[dict[str, str]]]) -> list[list[str]]:
    return [[item["id"] for item in group] for group in groups]


class InForce(unittest.TestCase):
    def test_in_force_is_the_latest_record_plus_the_kept_rows(self) -> None:
        """Three records, the second answered A (001 -> 003, 002 kept): in force = 002 (kept) and the third record."""
        rows = _rows(FIRST, FIRST, SECOND, THIRD)
        found = in_force_rows(rows, "GAP-ACCEPTANCE", "CHG-009", stamped={"REQ-EARS-003"},
                              explicit={"REQ-EARS-001": "REQ-EARS-003"}, asked={"REQ-EARS-003"}, held=set())
        self.assertEqual(_ids(found), [["REQ-EARS-002"], ["REQ-EARS-003"], ["REQ-EARS-004"]])

    def test_a_row_held_by_an_open_question_is_not_in_force(self) -> None:
        rows = _rows(FIRST, FIRST, SECOND)
        found = in_force_rows(rows, "GAP-ACCEPTANCE", "CHG-009", stamped=set(), explicit={}, asked={"REQ-EARS-003"},
                              held={"REQ-EARS-003"})
        self.assertEqual(_ids(found), [["REQ-EARS-001", "REQ-EARS-002"]])

    def test_the_record_being_answered_and_other_questions_are_left_out(self) -> None:
        rows = _rows(FIRST, "`GAP-USERS` / `CHG-001`", SECOND)
        found = in_force_rows(rows, "GAP-ACCEPTANCE", "CHG-002", stamped=set(), explicit={}, asked=set(), held=set())
        self.assertEqual(_ids(found), [["REQ-EARS-001"]])

    def test_a_rule_retired_by_answer_a_with_no_new_rule_is_not_in_force(self) -> None:
        rows = _rows(FIRST, FIRST)
        found = in_force_rows(rows, "GAP-ACCEPTANCE", "CHG-002", stamped=set(), explicit={"REQ-EARS-001": ""}, asked=set(), held=set())
        self.assertEqual(_ids(found), [["REQ-EARS-002"]])


class Trigger(unittest.TestCase):
    one = [{"id": "REQ-EARS-001", "statement": "a"}]
    two = [{"id": "REQ-EARS-001", "statement": "a"}, {"id": "REQ-EARS-002", "statement": "b"}]

    def test_needs_question_with_kept_rows_even_when_the_count_matches(self) -> None:
        self.assertTrue(needs_question([self.one, [{"id": "REQ-EARS-003", "statement": "c"}]], self.two))

    def test_fewer_rules_than_one_record_asks_as_in_0_44_0(self) -> None:
        self.assertTrue(needs_question([self.two], self.one))
        self.assertTrue(needs_question([self.two], []))

    def test_same_or_more_rules_against_one_record_ask_unless_identical(self) -> None:
        """H29-02 (0.52.0, SC-02): the same count or more no longer pairs by position; only an identical repeat (or no rule in
        force) asks nothing."""
        self.assertFalse(needs_question([self.two], self.two))
        self.assertFalse(needs_question([self.two], [{"id": "REQ-EARS-009", "statement": "B."}, {"id": "REQ-EARS-008", "statement": " a "}]))
        self.assertFalse(needs_question([], self.one))
        self.assertTrue(needs_question([self.one], self.two))
        self.assertTrue(needs_question([self.one], [{"id": "REQ-EARS-002", "statement": "a, adjusted"}]))


class Pairing(unittest.TestCase):
    def test_replaced_rows_skip_positional_pairing_when_asked(self) -> None:
        rows = _rows(FIRST, FIRST, SECOND, THIRD)  # 003 answered a question (kept 002), 004 answered the next one
        stamped = {"REQ-EARS-003", "REQ-EARS-004"}
        explicit = {"REQ-EARS-001": "REQ-EARS-003", "REQ-EARS-002": "REQ-EARS-004"}
        self.assertEqual(replaced_ears_rows(rows, stamped, explicit, asked={"REQ-EARS-003", "REQ-EARS-004"}), explicit)
        self.assertEqual(replaced_ears_rows(rows, stamped, {"REQ-EARS-001": "REQ-EARS-003"}, asked={"REQ-EARS-003", "REQ-EARS-004"}),
                         {"REQ-EARS-001": "REQ-EARS-003"}, "003 was paired by position with the asked 004")

    def test_single_record_is_byte_identical_to_0_44_0(self) -> None:
        """The inputs of `test_inc9c_medium` and `test_inc9d_coverage_question`: an empty `asked` changes nothing."""
        rows = _rows(FIRST, FIRST, SECOND, SECOND, SECOND)
        for stamped in (None, {"REQ-EARS-003", "REQ-EARS-004", "REQ-EARS-005"}, set()):
            self.assertEqual(replaced_ears_rows(rows, stamped, None, asked=set()), replaced_ears_rows(rows, stamped))
        fewer = _rows(FIRST, FIRST, SECOND)
        self.assertEqual(replaced_ears_rows(fewer, {"REQ-EARS-003"}, {"REQ-EARS-001": "REQ-EARS-003"}, asked={"REQ-EARS-003"}),
                         {"REQ-EARS-001": "REQ-EARS-003"})


if __name__ == "__main__":
    unittest.main()
