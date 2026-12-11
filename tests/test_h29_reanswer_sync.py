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
from tests.inc9d_support import FX, FX9D, JsonBackend, P, cli, coverage_gaps, gap_rows, ok, stage, workdir
from tests.test_guide_scenarios_inc9d_coverage import coverage_answer
from sentinel.core import layout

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

    def start(self) -> list[dict]:
        stage(["request_alta_en.md"], FX)
        Path("input/answers").mkdir()
        Path("input/answers/workshop-answers-v1.md").write_text(V1, encoding="utf-8")
        Path("input/answers/workshop-answers-v2.md").write_text(V2, encoding="utf-8")
        ok("init", P)
        ok("ingest", P, "--source", "input/request_alta_en.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        shutil.copy(FX9D / "coverage_answers_en.md", "input/answers/blocking.md")  # GAP-USERS, GAP-ACCEPTANCE: /specs may run
        ok("resolve-gaps", P, "--source", "input/answers/blocking.md")
        kind = ["--kind", "answers"] if self.channel == "sync" else []  # H29a: /sync of an outside file names its kind
        ok(self.channel, P, "--source", "input/answers/workshop-answers-v1.md", *kind)
        self.v2 = ok(self.channel, P, "--source", "input/answers/workshop-answers-v2.md", *kind).json

    def rule_id(self, words: str) -> str:
        text = (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")
        rows = [row for row in parse_ears_requirements(text) if words in row["statement"]]
        self.assertEqual(len(rows), 1, f"expected one rule with {words!r}")
        return str(rows[0]["id"])

    @property
    def units(self) -> dict[str, str]:
        folder = layout.artifact_path(workspace_path(P), "units_dir")
        return {path.stem: path.read_text(encoding="utf-8") for path in sorted(folder.glob("SPEC-U-*.md"))}

    def unit_with(self, words: str) -> tuple[str, str]:
        found = [(uid, text) for uid, text in self.units.items() if words in text]
        self.assertEqual(len(found), 1, f"expected one unit with {words!r}, found {[u for u, _ in found]}")
        return found[0]

    def in_force(self, words: str) -> bool:
        _, text = self.unit_with(words)
        return "replaced_by:" not in text and "retired_by:" not in text and "pending_decision:" not in text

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
            self.assertEqual(self.v2.get("coverage_questions"), [found[0][0]], f"/{self.channel} does not name the question")
            row = next(r for r in gap_rows() if r["id"] == found[0][0])
            self.assertIn("GAP-DESIGN-STATES", row["description"])
            for words in ("3 working days", "5 working days"):
                self.assertIn(self.rule_id(words), row["description"], f"the question does not name the {words} rule")
            ok("specs", P)  # a /sync of answers leaves the brief stale (health DIRTY) until /specs runs
            self.assertEqual(ok("next", P).json["key"], "coverage_question")

    def test_specs_never_keep_both_rules_in_force_silently(self) -> None:
        """Re-pinned (0.52.0 release review I-1): while the question is open neither rule is in force; both units say which
        question holds them (the earlier pin accepted both in force while the question was open)."""
        with workdir():
            self.start()
            ok("specs", P)
            (question, status), = coverage_gaps()
            self.assertEqual(status, "OPEN")
            for words in ("3 working days", "5 working days"):
                self.assertFalse(self.in_force(words), f"the {words} rule is in force while {question} is open")
                self.assertIn(f"pending_decision: {question}", self.unit_with(words)[1])

    def test_an_open_question_keeps_both_rules_out_of_confirmed_and_blocks_their_stories(self) -> None:
        """0.52.0 release review I-1 (owner ruling): the review's walk, /sync v1 then v2, then /specs and /backlog without
        answering. specs.md, prd.md and the units mark both rules "Pending decision (GAP-COV-x)", /health is not CLEAN and
        names the question. /backlog runs but flags the two stories `blocked_by` the question (so /quality, the handoff,
        waits while health is DIRTY). Answer B puts both back and unblocks them."""
        with workdir():
            self.start()
            (question, _status), = coverage_gaps()
            ok("specs", P)
            three, five = self.rule_id("3 working days"), self.rule_id("5 working days")
            base = layout.artifact_path(workspace_path(P), "specs_dir")
            specs = (base / "specs.md").read_text(encoding="utf-8")
            prd = layout.artifact_path(workspace_path(P), "prd").read_text(encoding="utf-8")
            confirmed = specs.split("## Confirmed EARS Requirements", 1)[1].split("\n## ", 1)[0]
            for rule in (three, five):
                self.assertNotIn(rule, confirmed, f"{rule} is listed as confirmed while {question} is open")
                for name, text in (("specs.md", specs), ("prd.md", prd)):
                    self.assertIn(f"`{rule}`: Pending decision (`{question}`)", text, f"{name} does not mark {rule} pending")
            health = cli("health", P).json
            self.assertEqual(health["verdict"], "DIRTY")
            self.assertTrue(any(question in line for line in health["findings"]), health["findings"])
            built = ok("backlog", P).json
            stories = {path.stem: path.read_text(encoding="utf-8") for path in (layout.artifact_path(workspace_path(P), "backlog_dir")).glob("US-*.md")}
            held = sorted(story for story, text in stories.items() if three in text or five in text)
            self.assertEqual(len(held), 2, f"expected one story per held rule, got {held}")
            for story in held:
                self.assertIn(f"blocked_by: {question}", stories[story], f"{story} is not flagged blocked by {question}")
            self.assertEqual(built.get("blocked_stories"), {story: question for story in held})
            epic = (layout.artifact_path(workspace_path(P), "backlog_item", name="EPIC-001")).read_text(encoding="utf-8")
            for rule in (three, five):
                self.assertIn(f"`{rule}`: Pending decision (`{question}`)", epic, f"the epic does not mark {rule} pending")
            self.assertNotEqual(cli("quality", P).code, 0, "/quality ran while the question holds two stories")
            self.answer("B")
            confirmed = (base / "specs.md").read_text(encoding="utf-8").split("## Confirmed EARS Requirements", 1)[1].split("\n## ", 1)[0]
            for rule in (three, five):
                self.assertIn(rule, confirmed)
            self.assertFalse(any(question in line for line in cli("health", P).json["findings"]))
            self.assertNotIn("blocked_stories", ok("backlog", P).json)
            stories = [path.read_text(encoding="utf-8") for path in (layout.artifact_path(workspace_path(P), "backlog_dir")).glob("US-*.md")]
            self.assertFalse([text for text in stories if "blocked_by:" in text], "a story is still blocked after answer B")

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


RULES = (
    "When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals "
    "queue of the Head of Purchasing.",
    "When the Head of Purchasing rejects a registration, the system shall return it to the analyst with the reason.",
    "When an analyst saves an incomplete registration, the system shall keep the data entered for 30 days.",
)


def acceptance(rule: str) -> str:
    return (f"### GAP-ACCEPTANCE\n- Answer: {rule}\n- Owner / source: Head of Purchasing (L. O.)\n"
            "- Evidence or reference: Purchasing workshop\n- Decision status: confirmed\n")


class TestDraftsOfARefreshedQuestion(unittest.TestCase):
    """Fix round 1 (H29-02): GAP-ACCEPTANCE answered three times, one rule each, without answering the question in between.

    The second answer opens the question; the third refreshes it, and the second becomes a draft. B ("complement") keeps
    everything: the three rules stay in force down to specs and stories. A retires the draft, as before."""

    def start(self) -> list[dict]:
        stage(["request_alta_en.md"], FX)
        Path("input/answers").mkdir()
        users = (FX9D / "coverage_answers_en.md").read_text(encoding="utf-8").split("### GAP-ACCEPTANCE")[0]
        Path("input/answers/users.md").write_text(users, encoding="utf-8")
        ok("init", P)
        ok("ingest", P, "--source", "input/request_alta_en.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("resolve-gaps", P, "--source", "input/answers/users.md")
        results = []
        for index, rule in enumerate(RULES, start=1):
            Path(f"input/answers/rule-{index}.md").write_text(acceptance(rule), encoding="utf-8")
            results.append(ok("resolve-gaps", P, "--source", f"input/answers/rule-{index}.md").json)
        return results

    def test_the_result_lists_the_refreshed_question(self) -> None:
        """0.52.0 final review M-5: the answer that refreshes the open question lists it, as the change side does."""
        with workdir():
            _first, second, third = self.start()
            (question, _status), = coverage_gaps()
            self.assertEqual(second.get("coverage_questions"), [question])
            self.assertEqual(third.get("coverage_questions"), [question], "the refreshed question is not listed")

    def answer(self, option: str) -> dict:
        (question, status), = coverage_gaps()
        self.assertEqual(status, "OPEN")
        Path("input/coverage-answer.md").write_text(coverage_answer("en", question, option), encoding="utf-8")
        result = ok("resolve-gaps", P, "--source", "input/coverage-answer.md").json
        ok("specs", P)
        ok("backlog", P)
        return result

    def marked(self, folder: str, pattern: str) -> list[str]:
        return sorted(path.stem for path in (workspace_path(P) / folder).glob(pattern)
                      if any(mark in path.read_text(encoding="utf-8") for mark in ("replaced_by:", "retired_by:")))

    def test_answer_b_keeps_the_draft_in_force(self) -> None:
        with workdir():
            self.start()
            result = self.answer("B")
            self.assertNotIn("retired", result["coverage"][0], "answer B retired the draft")
            requirements = (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")
            specs = (layout.artifact_path(workspace_path(P), "specs")).read_text(encoding="utf-8")
            for rule in RULES:
                self.assertIn(rule, requirements)
                self.assertIn(rule.rstrip("."), specs)
            self.assertEqual(self.marked(layout.rel("units_dir"), "SPEC-U-*.md"), [], "a unit was marked replaced or retired")
            self.assertEqual(self.marked(layout.rel("backlog_dir"), "US-*.md"), [], "a story was marked replaced or retired")
            stories = (layout.artifact_path(workspace_path(P), "backlog_dir")).glob("US-*.md")
            backlog = " ".join(path.read_text(encoding="utf-8") for path in stories)
            for rule in RULES:
                self.assertIn(self.rule_id(rule), backlog, "a rule has no story")

    def test_the_refreshed_question_names_the_draft_it_retires_under_a(self) -> None:
        """Fix round 2 (review Important 1): A retires the draft, so the question in gaps.md names it (B keeps it)."""
        with workdir():
            self.start()
            (question, _status), = coverage_gaps()
            row = next(r for r in gap_rows() if r["id"] == question)
            draft = self.rule_id(RULES[1])
            option_a, option_b = row["question"].split("(B)", 1)
            self.assertIn(draft, row["description"], "the description does not name the pending earlier answer")
            self.assertIn(RULES[1][:40], row["description"], "the description does not quote the pending earlier answer")
            self.assertIn(draft, option_a.split("(A)", 1)[1], "option A does not say it retires the pending earlier answer")
            self.assertIn(draft, option_b, "option B does not say the pending earlier answer stays in force")

    def test_answer_a_retires_the_draft(self) -> None:
        with workdir():
            self.start()
            result = self.answer("A")
            self.assertEqual(result["coverage"][0].get("retired"), {self.rule_id(RULES[1]): ""})

    def rule_id(self, statement: str) -> str:
        text = (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")
        return next(str(row["id"]) for row in parse_ears_requirements(text) if row["statement"].rstrip(".") == statement.rstrip("."))


if __name__ == "__main__":
    unittest.main()
