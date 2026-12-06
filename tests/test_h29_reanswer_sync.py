"""H29-02 (0.52.0, SC-02): a rule answered again keeps both versions in force down to specs and stories.

Compras / supplier registration. The review's walk: the workshop answers v1 (`/sync`) say a registration waiting more than 3
working days sends a reminder to the Head of Purchasing; v2 (`/sync`, the same `GAP-DESIGN-STATES`) says 5 working days, to the
Head of Purchasing and the Purchasing analyst. Both arrive before the first backlog, so nothing paired them and `/specs` kept
both rules in force. Owner rule: a re-answer of a gap with rules in force asks "replace or complement?" (`GAP-COV-*`),
before and after the first backlog; nothing is paired by position. `Option: A` replaces by text, `Option: B` keeps both.
"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from sentinel.generation import parse_ears_requirements
from tests.inc9d_support import FX, FX9D, JsonBackend, P, coverage_gaps, gap_rows, ok, stage, workdir
from tests.test_guide_scenarios_inc9d_coverage import coverage_answer

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

V1 = (
    "# Workshop answers v1 (business rules), 2026-11-22\n\n"
    "### GAP-DESIGN-STATES\n"
    "- Answer: When a registration waits more than 3 working days in the approvals queue, the system shall send a reminder "
    "to the Head of Purchasing.\n"
    "- Owner / source: Head of Purchasing (L. O.)\n"
    "- Evidence or reference: workshop 2026-11-22\n"
    "- Decision status: confirmed\n"
)
V2 = (
    "# Workshop answers v2 (business rules), 2026-11-29\n\n"
    "### GAP-DESIGN-STATES\n"
    "- Answer: When a registration waits more than 5 working days in the approvals queue, the system shall send a reminder "
    "to the Head of Purchasing and to the Purchasing analyst.\n"
    "- Owner / source: Head of Purchasing (L. O.)\n"
    "- Evidence or reference: workshop 2026-11-29\n"
    "- Decision status: confirmed\n"
)


class TestReanswerAsks(unittest.TestCase):
    """v1 then v2 for the same gap, before the first backlog: by `/sync` (the review) and by `/resolve-gaps`."""

    channel = "sync"

    def start(self) -> None:
        stage(["request_alta_en.md"], FX)
        Path("input/answers").mkdir()
        Path("input/answers/workshop-answers-v1.md").write_text(V1, encoding="utf-8")
        Path("input/answers/workshop-answers-v2.md").write_text(V2, encoding="utf-8")
        ok("init", P)
        ok("ingest", P, "--source", "input/request_alta_en.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        shutil.copy(FX9D / "coverage_answers_en.md", "input/answers/blocking.md")  # GAP-USERS, GAP-ACCEPTANCE: /specs may run
        ok("resolve-gaps", P, "--source", "input/answers/blocking.md")
        ok(self.channel, P, "--source", "input/answers/workshop-answers-v1.md")
        ok(self.channel, P, "--source", "input/answers/workshop-answers-v2.md")

    def rule_id(self, words: str) -> str:
        text = (workspace_path(P) / "02_requirements" / "requirements.md").read_text(encoding="utf-8")
        rows = [row for row in parse_ears_requirements(text) if words in row["statement"]]
        self.assertEqual(len(rows), 1, f"expected one rule with {words!r}")
        return str(rows[0]["id"])

    @property
    def units(self) -> dict[str, str]:
        folder = workspace_path(P) / "03_specs" / "units"
        return {path.stem: path.read_text(encoding="utf-8") for path in sorted(folder.glob("SPEC-U-*.md"))}

    def unit_with(self, words: str) -> tuple[str, str]:
        found = [(uid, text) for uid, text in self.units.items() if words in text]
        self.assertEqual(len(found), 1, f"expected one unit with {words!r}, found {[u for u, _ in found]}")
        return found[0]

    def in_force(self, words: str) -> bool:
        _, text = self.unit_with(words)
        return "replaced_by:" not in text and "retired_by:" not in text

    def answer(self, option: str) -> None:
        found = coverage_gaps()
        self.assertEqual(len(found), 1, f"expected one GAP-COV question, found {found}")
        Path("input/coverage-answer.md").write_text(coverage_answer("en", found[0][0], option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/coverage-answer.md")
        ok("specs", P)

    def test_the_re_answer_opens_a_question_naming_both_rules(self) -> None:
        with workdir():
            self.start()
            found = coverage_gaps()
            self.assertEqual([status for _, status in found], ["OPEN"], "no GAP-COV question was opened")
            row = next(r for r in gap_rows() if r["id"] == found[0][0])
            self.assertIn("GAP-DESIGN-STATES", row["description"])
            for words in ("3 working days", "5 working days"):
                self.assertIn(self.rule_id(words), row["description"], f"the question does not name the {words} rule")
            ok("specs", P)  # a /sync of answers leaves the brief stale (health DIRTY) until /specs runs
            self.assertEqual(ok("next", P).json["key"], "coverage_question")

    def test_specs_never_keep_both_rules_in_force_silently(self) -> None:
        with workdir():
            self.start()
            ok("specs", P)
            both = self.in_force("3 working days") and self.in_force("5 working days")
            self.assertFalse(both and not coverage_gaps(), "the 3-day and the 5-day rules are both in force and nothing asks")

    def test_option_a_replaces_the_three_day_rule(self) -> None:
        with workdir():
            self.start()
            self.answer("A")
            five, _ = self.unit_with("5 working days")
            _, three = self.unit_with("3 working days")
            self.assertIn(f"replaced_by: {five}", three)
            self.assertTrue(self.in_force("5 working days"))

    def test_option_b_keeps_both(self) -> None:
        with workdir():
            self.start()
            self.answer("B")
            self.assertTrue(self.in_force("3 working days"))
            self.assertTrue(self.in_force("5 working days"))


class TestReanswerAsksByResolveGaps(TestReanswerAsks):
    channel = "resolve-gaps"


if __name__ == "__main__":
    unittest.main()
