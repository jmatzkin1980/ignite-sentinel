"""IMP-441 (Task 9, D-43): the mechanism "the new input covers LESS than what was decided -> ask replace or complement".

The end-to-end scenarios (a question opens, A, B, no letter, same count, `/next`, `/health`) are in
`tests/test_guide_scenarios_inc9d_coverage.py`. Here: what they do not pin (a flipped answer, more rules, the text match is
never positional, the note of an answer without a letter in es/en) and the unit behavior of the pieces.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from sentinel.compilers.specs import replaced_ears_rows
from sentinel.coverage_question import choose, coverage_gap, match_by_text, new_entry
from sentinel.gaps import parse_gap_rows
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX9D, FX_ES, P, FX, JsonBackend, coverage_gaps, ok, workdir, stage
from tests.test_guide_scenarios_inc9d_coverage import LABELS, _ProjectCoverage, coverage_answer
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def _rows(old_sources: list[str], new_sources: list[str]) -> list[dict]:
    rows = [{"id": f"REQ-EARS-{i:03d}", "source": src} for i, src in enumerate([*old_sources, *new_sources], start=1)]
    return rows


class ReplacedEarsRowsRule(unittest.TestCase):
    """The pairing by position survives only for the same number of rules or more (0.43.0); fewer is never paired."""

    old = "`GAP-ACCEPTANCE` / `CHG-001`"
    new = "`GAP-ACCEPTANCE` / `CHG-002`"

    def test_same_or_more_rules_pair_as_in_0_43_0(self) -> None:
        self.assertEqual(replaced_ears_rows(_rows([self.old] * 2, [self.new] * 2)), {"REQ-EARS-001": "REQ-EARS-003", "REQ-EARS-002": "REQ-EARS-004"})
        self.assertEqual(replaced_ears_rows(_rows([self.old] * 2, [self.new] * 3)), {"REQ-EARS-001": "REQ-EARS-003", "REQ-EARS-002": "REQ-EARS-004"})

    def test_fewer_rules_are_never_paired_not_even_when_stamped(self) -> None:
        rows = _rows([self.old] * 2, [self.new])
        self.assertEqual(replaced_ears_rows(rows), {})
        self.assertEqual(replaced_ears_rows(rows, {"REQ-EARS-003"}), {})

    def test_only_the_answer_of_the_ba_replaces_when_fewer(self) -> None:
        rows = _rows([self.old] * 2, [self.new])
        self.assertEqual(replaced_ears_rows(rows, {"REQ-EARS-003"}, {"REQ-EARS-001": "REQ-EARS-003"}), {"REQ-EARS-001": "REQ-EARS-003"})


class TextMatch(unittest.TestCase):
    def test_the_match_is_by_statement_text_never_by_position(self) -> None:
        old = [{"id": "REQ-EARS-001", "statement": "When an analyst rejects a registration, the system shall return it with the reason."},
               {"id": "REQ-EARS-002", "statement": "When an analyst submits a registration above the threshold, the system shall send it to the approvals queue."}]
        new = [{"id": "REQ-EARS-003", "statement": "When an analyst submits a registration above the threshold, the system shall send it to the compliance queue."}]
        replaces, uncovered = match_by_text(old, new)
        self.assertEqual(replaces, {"REQ-EARS-002": "REQ-EARS-003"})  # the second old row, not the first
        self.assertEqual([o["id"] for o in uncovered], ["REQ-EARS-001"])

    def test_a_new_rule_that_repeats_nothing_replaces_nothing(self) -> None:
        old = [{"id": "REQ-EARS-001", "statement": "When the Head of Purchasing rejects a registration, the system shall return it."},
               {"id": "REQ-EARS-002", "statement": "When an analyst saves a draft, the system shall keep the data entered."}]
        new = [{"id": "REQ-EARS-003", "statement": "While the supplier list is loading, the system shall show a progress bar."}]
        entry = choose(new_entry("rules", "GAP-ACCEPTANCE", old, new), "A")
        self.assertEqual(entry["replaces"], {})
        self.assertEqual(entry["kept"], ["REQ-EARS-001", "REQ-EARS-002"])

    def test_the_row_is_a_conflict_gap_shape_with_both_options_and_a_deterministic_id(self) -> None:
        old = [{"id": "REQ-EARS-001", "statement": "a b c"}, {"id": "REQ-EARS-002", "statement": "d e f"}]
        new = [{"id": "REQ-EARS-003", "statement": "a b c"}]
        for language in ("es", "en"):
            row = coverage_gap("rules", "GAP-ACCEPTANCE", old, new, language)
            self.assertEqual(row["id"], coverage_gap("rules", "GAP-ACCEPTANCE", old, new, "en")["id"])
            self.assertTrue(row["id"].startswith("GAP-COV-"))
            self.assertEqual((row["severity"], row["status"], row["origin"]), ("medium", "OPEN", "coverage"))
            self.assertIn("(A)", row["question"])
            self.assertIn("(B)", row["question"])
            self.assertIn("REQ-EARS-002", row["description"])


class _Flow(_ProjectCoverage, SnapshotWorkspaceCase):
    """The workspace of the scenarios (two rules, backlog), with only the tests of this module."""


for _name in [n for n in dir(_ProjectCoverage) if n.startswith("test_")]:
    setattr(_Flow, _name, None)  # the scenarios run in their own module


class FlippedAnswer(_Flow):
    def test_flipping_answer_a_to_b_restores_and_b_to_a_replaces_again(self) -> None:
        self.reanswer()
        self.answer_question("A")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001"])
        statuses = self.statuses()
        self.assertIn("Stale", statuses.values(), "answer A did not mark the replaced story")
        gap_id = self.question_id()
        Path("input/flip-b.md").write_text(coverage_answer(self.language, gap_id, "B"), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/flip-b.md")
        self.regenerate()
        self.assertEqual(self.replaced_units(), [], "answer B left a rule replaced")
        self.assertNotIn("Stale", self.statuses().values(), "answer B left the story Stale")
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertEqual(state["coverage_questions"][gap_id]["option"], "B")
        self.assertEqual(state.get("story_replacements", {}), {})
        Path("input/flip-a.md").write_text(coverage_answer(self.language, gap_id, "A"), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/flip-a.md")
        self.regenerate()
        self.assertEqual(self.replaced_units(), ["SPEC-U-001"])


class AnswerWithoutLetter(_Flow):
    def test_the_note_says_how_to_answer(self) -> None:
        self.reanswer()
        gap_id = self.question_id()
        Path("input/no-letter.md").write_text(coverage_answer(self.language, gap_id, None), encoding="utf-8")
        findings = ok("resolve-gaps", P, "--source", "input/no-letter.md").json["closure_findings"]
        word = "Opción: A" if self.language == "es" else "Option: A"
        self.assertTrue(any(gap_id in f and word in f for f in findings), findings)
        self.assertEqual([status for _, status in coverage_gaps()], ["ANSWERED"])


class AnswerWithoutLetterEs(AnswerWithoutLetter):
    language = "es"
    request = ("pedido_alta.md", FX_ES)
    first_answers = FX9D / "coverage_answers_es.md"
    one_rule = FX9D / "coverage_one_rule_es.md"


class MoreRules(_Flow):
    def test_a_third_rule_added_after_the_backlog_asks_and_answer_a_replaces_by_text(self) -> None:
        """H29-02 (0.52.0, SC-02): was "asks nothing and replaces as in 0.43.0"; more rules now ask too, A replaces by text."""
        t = LABELS[self.language]
        text = (f"### GAP-ACCEPTANCE\n- {t['answer']}: {self.same_count} When an analyst saves a draft, the system shall keep the "
                f"data entered.\n- {t['owner']}: Head of Purchasing\n- {t['evidence']}: board note 2026-11-27\n"
                f"- {t['status']}: {t['confirmed']}\n")
        Path("input/three-rules.md").write_text(text, encoding="utf-8")
        self.reanswer("input/three-rules.md")
        self.assertEqual([status for _, status in coverage_gaps()], ["OPEN"])
        self.assertEqual(self.replaced_units(), [])
        self.answer_question("A")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001", "SPEC-U-002"])


class SplitClientGapHelper(unittest.TestCase):
    """`open_split_gap` now delegates to the shared `open_project_gap`: same row, opened once, reopened when closed."""

    def test_split_client_gap_unchanged_after_helper_extraction(self) -> None:
        from sentinel.core.paths import workspace_path
        from sentinel.release_split import CLIENT_GAP_ID, _open_client_gap

        with workdir():
            stage(["request_alta_en.md"], FX)
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            path = layout.artifact_path(workspace_path(P), "gaps")

            def rows() -> list[dict]:
                return [r for r in parse_gap_rows(path.read_text(encoding="utf-8")) if r["id"] == CLIENT_GAP_ID]

            _open_client_gap(P, "Ana", "Luis", "en")
            _open_client_gap(P, "Ana", "Luis", "en")
            self.assertEqual(len(rows()), 1, "the client question was opened twice")
            self.assertEqual((rows()[0]["severity"], rows()[0]["origin"], rows()[0]["status"]), ("medium", "split", "OPEN"))
            from sentinel.gaps import render_gaps

            closed = [{**r, "status": "CLOSED"} if r["id"] == CLIENT_GAP_ID else r for r in parse_gap_rows(path.read_text(encoding="utf-8"))]
            path.write_text(render_gaps(P, closed, "REQ-001", "en"), encoding="utf-8")
            _open_client_gap(P, "Ana", "Luis", "en")
            self.assertEqual([r["status"].strip("`").upper() for r in rows()], ["OPEN"], "a closed client question was not reopened")


if __name__ == "__main__":
    unittest.main()
