"""H29-07 (0.54.0, SC-04): the same business rule arrives as a gap answer and as an extraction row; Sentinel asks, never duplicates.

Compras / supplier registration. The review's walk: `GAP-BUSINESS-RULES` answered with four rules (REQ-EARS-001..004) and the
request's rows BR-01..BR-04 extracted (`EXT:BR-*`, REQ-EARS-005..008) both landed in requirements.md, `/backlog` built a story
for each copy, and one pair disagreed (the gap answer says to block the registration, the extraction row says to block the
first payment until Treasury validates) with nothing flagged. Owner rule: text similarity may find a candidate pair, never
decide it. Each pair opens one `GAP-COV-*` question (`kind: overlap`): (A) one rule, keep the gap answer's wording; (B) one
rule, keep the extraction row's wording; (C) two different rules, keep both. Until it is answered both rules are held
pending; identical statements are the same rule and open nothing.

Out of scope (ledger ruling): the change path (`--change CHG-nnn`). A change's gap answers and extraction rows live in the change's
own 5-column table with a `Delta:` and are reconciled by the change's own questions (`prior_decisions`, `GAP-COV` of kind
`change_rules`); an overlap sink for them needs its own pairing over those rows and is not part of 0.54.0.
"""
from __future__ import annotations

import re
import shutil
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from sentinel.generation import parse_ears_requirements
from tests.guide_paths import ROOT
from tests.inc9d_support import JsonBackend, P, cli, coverage_gaps, gap_rows, ok, stage, workdir
from tests.test_guide_scenarios_inc9d_coverage import LABELS

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

FXO = ROOT / "tests" / "fixtures" / "h29_rule_overlap"
BANK = "bank account"  # BR-04's pair: the gap answer blocks the registration, the extraction row blocks the first payment


def rules_text() -> str:
    return (workspace_path(P) / "02_requirements" / "requirements.md").read_text(encoding="utf-8")


def rules() -> list[dict[str, str]]:
    return parse_ears_requirements(rules_text())


def overlap_answer(language: str, answers: dict[str, str]) -> str:
    t = LABELS[language]
    blocks = []
    for gap_id, option in answers.items():
        blocks.append(f"### {gap_id}\n- {t['answer']}: Decided by the Head of Purchasing\n- {t['owner']}: Head of Purchasing\n"
                      f"- {t['evidence']}: Purchasing workshop notes, 2026-12-02\n- {t['option']}: {option}\n"
                      f"- {t['status']}: {t['confirmed']}\n")
    return "\n".join(blocks)


class Walk:
    """The workspace of the review, built by the CLI; `lang` picks the fixtures."""

    lang = "en"

    def stage_all(self) -> None:
        names = [f"request_compras_{self.lang}.md", f"answers_blocking_{self.lang}.md", f"answers_rules_{self.lang}.md",
                 f"proposals_{self.lang}.md"]
        stage(names, FXO)

    def start(self) -> None:
        self.stage_all()
        ok("init", P)
        ok("ingest", P, "--source", f"input/request_compras_{self.lang}.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("resolve-gaps", P, "--source", f"input/answers_blocking_{self.lang}.md")

    def answer_rules(self) -> dict:
        return ok("resolve-gaps", P, "--source", f"input/answers_rules_{self.lang}.md").json

    def extract(self, proposals: str | None = None) -> dict:
        ok("extract", P)
        ok("extract", P, "--proposals", proposals or f"input/proposals_{self.lang}.md")
        return ok("extract", P, "--confirm", "all").json

    def answer_first(self) -> dict:
        self.start()
        self.answer_rules()
        return self.extract()

    def extraction_first(self) -> dict:
        self.start()
        self.extract()
        return self.answer_rules()

    def questions(self) -> list[tuple[str, str]]:
        return coverage_gaps()

    def rule_of(self, element: str) -> dict[str, str]:
        found = [r for r in rules() if f"EXT:{element}`" in r["source"]]
        self.assertEqual(len(found), 1, f"expected one rule for {element}")
        return found[0]

    def question_of(self, rule_id: str) -> str:
        found = [r["id"] for r in gap_rows() if str(r["id"]).startswith("GAP-COV-") and rule_id in str(r["evidence_mention"])]
        self.assertEqual(len(found), 1, f"expected one question about {rule_id}, found {found}")
        return found[0]


class TestOverlapEn(Walk, unittest.TestCase):
    def test_answer_first_extract_after_opens_one_question_per_pair(self) -> None:
        with workdir():
            result = self.answer_first()
            found = self.questions()
            self.assertEqual(len(found), 4, f"expected one question per paired rule, found {found}")
            self.assertEqual([status for _, status in found], ["OPEN"] * 4)
            self.assertEqual(sorted(result.get("coverage_questions", [])), sorted(question for question, _ in found),
                             "/extract --confirm does not list the questions it opened")
            rows = [r for r in gap_rows() if str(r["id"]).startswith("GAP-COV-")]
            for row in rows:
                self.assertEqual(str(row["severity"]).strip("`").lower(), "high", row["id"])
            bank = next(r for r in rows if self.rule_of("BR-04")["id"] in str(r["evidence_mention"]))
            gap_rule = next(r["id"] for r in rules() if BANK in r["statement"] and "GAP-BUSINESS-RULES" in r["source"])
            for text in (bank["description"], bank["question"]):
                self.assertIn(gap_rule, text)
                self.assertIn("BR-04", text)
            for letter in ("(A)", "(B)", "(C)"):
                self.assertIn(letter, bank["question"])
            self.assertIn("two different rules", bank["question"])

    def test_specs_refuses_and_both_rules_are_held_pending(self) -> None:
        with workdir():
            self.answer_first()
            ids = [question for question, _ in self.questions()]
            res = cli("specs", P)
            self.assertNotEqual(res.code, 0, "/specs ran with four open overlap questions")
            self.assertTrue(all(question in res.err for question in ids), res.err)
            health = ok("health", P).json
            self.assertEqual(health["verdict"], "DIRTY")
            self.assertTrue(all(any(question in line for line in health["findings"]) for question in ids), health["findings"])
            self.assertNotEqual(cli("backlog", P).code, 0, "/backlog ran with open overlap questions")

    def test_a_a_a_c_leaves_no_duplicate_story_and_keeps_both_bank_rules(self) -> None:
        with workdir():
            self.answer_first()
            bank_ext = self.rule_of("BR-04")["id"]
            choices = {question: ("C" if self.rule_of("BR-04")["id"] in next(
                str(r["evidence_mention"]) for r in gap_rows() if r["id"] == question) else "A") for question, _ in self.questions()}
            self.assertEqual(sorted(choices.values()), ["A", "A", "A", "C"])
            Path("input/overlap-answers.md").write_text(overlap_answer("en", choices), encoding="utf-8")
            done = ok("resolve-gaps", P, "--source", "input/overlap-answers.md").json
            self.assertEqual(sorted(done["options"].values()), ["A", "A", "A", "C"])
            self.assertEqual([status for _, status in self.questions()], ["CLOSED"] * 4)
            ok("specs", P)
            ok("backlog", P)
            by_id = {r["id"]: r for r in rules()}
            ext = {el: self.rule_of(el)["id"] for el in ("BR-01", "BR-02", "BR-03", "BR-04")}
            units = {path.stem: path.read_text(encoding="utf-8")
                     for path in (workspace_path(P) / "03_specs" / "units").glob("SPEC-U-*.md")}
            replaced = [u for u, text in units.items() if "replaced_by:" in text]
            self.assertEqual(len(replaced), 3, f"three extraction rows are replaced by the gap rules: {replaced}")
            for element in ("BR-01", "BR-02", "BR-03"):
                self.assertTrue(any(ext[element] in text and "replaced_by:" in text for text in units.values()), element)
            self.assertFalse(any(ext["BR-04"] in text and "replaced_by:" in text for text in units.values()), "C keeps BR-04")
            stories = {path.stem: path.read_text(encoding="utf-8") for path in (workspace_path(P) / "04_backlog").glob("US-*.md")}

            def story_of(rule: str) -> str:
                found = [text for text in stories.values() if any(f"`{rule}`" in line for line in text.splitlines() if line.startswith("| Product requirement"))]
                self.assertEqual(len(found), 1, f"expected one story for {rule}, found {len(found)}")
                return found[0]

            for element in ("BR-01", "BR-02", "BR-03"):
                self.assertIn("Stale", story_of(ext[element]), f"{element} still builds a live story next to the gap answer's")
            gap_rule = next(r["id"] for r in by_id.values() if BANK in r["statement"] and "GAP-BUSINESS-RULES" in r["source"])
            for rule in (gap_rule, ext["BR-04"]):
                self.assertNotIn("Stale", story_of(rule), f"{rule} lost its story")
            for rule in (r["id"] for r in by_id.values() if "GAP-BUSINESS-RULES" in r["source"]):
                self.assertNotIn("Stale", story_of(rule), f"{rule} lost its story")
            health = ok("health", P).json
            self.assertFalse(any("GAP-COV-" in line for line in health["findings"]), health["findings"])

    def test_rerunning_the_confirmation_opens_nothing_new(self) -> None:
        with workdir():
            self.answer_first()
            before = self.questions()
            again = ok("extract", P, "--confirm", "all").json
            self.assertNotIn("coverage_questions", again)
            ok("extract", P, "--proposals", f"input/proposals_{self.lang}.md")
            second = ok("extract", P, "--confirm", "all").json
            self.assertEqual(self.questions(), before)
            self.assertFalse(second.get("coverage_questions"), second)
            self.assertEqual(len([r for r in rules() if "EXT:" in r["source"]]), 4)

    def test_extraction_first_then_the_answer_asks_too(self) -> None:
        with workdir():
            result = self.extraction_first()
            found = self.questions()
            self.assertEqual([status for _, status in found], ["OPEN"] * 4, found)
            self.assertEqual(sorted(result.get("coverage_questions", [])), sorted(question for question, _ in found),
                             "/resolve-gaps does not list the questions it opened")
            self.assertNotEqual(cli("specs", P).code, 0)
            again = self.answer_rules()  # the same answer file, run twice: the identical rules are not written again
            self.assertEqual(self.questions(), found)
            self.assertNotIn("coverage_questions", again)

    def test_identical_statements_are_the_same_rule_and_ask_nothing(self) -> None:
        with workdir():
            self.start()
            self.answer_rules()
            gap_statement = next(r["statement"] for r in rules() if "already registered" in r["statement"])
            proposals = Path("input/proposals_identical.md")
            block = re.search(r"### BR-02.*?(?=\n### |\Z)", (FXO / "proposals_en.md").read_text(encoding="utf-8"), re.S).group(0)
            block = re.sub(r"- Statement: .*", lambda _m: f"- Statement: {gap_statement}", block)
            proposals.write_text(block + "\n", encoding="utf-8")
            result = self.extract(str(proposals))
            self.assertEqual(self.questions(), [], "an identical statement opened a question")
            self.assertEqual([r for r in rules() if "EXT:BR-02" in r["source"]], [], "the identical rule was written twice")
            decided = result.get("rules_already_decided")
            self.assertTrue(decided and "BR-02" in str(decided), result.keys())
            ok("specs", P)

    def test_identical_statement_extracted_first_is_not_written_by_the_answer(self) -> None:
        with workdir():
            self.start()
            first = [r for r in re.split(r"\n(?=### )", (FXO / "proposals_en.md").read_text(encoding="utf-8")) if r.startswith("### BR-02")][0]
            statement = re.search(r"- Statement: (.*)", first).group(1)
            Path("input/proposals_one.md").write_text(first + "\n", encoding="utf-8")
            self.extract("input/proposals_one.md")
            answer = Path("input/answers_rules_en.md").read_text(encoding="utf-8")
            answer = re.sub(r"(?s)(Answer: ).*?(\n- Owner)", lambda m: f"{m.group(1)}{statement}{m.group(2)}", answer)
            Path("input/answers_identical.md").write_text(answer, encoding="utf-8")
            result = ok("resolve-gaps", P, "--source", "input/answers_identical.md").json
            self.assertEqual(self.questions(), [])
            self.assertEqual(len([r for r in rules() if r["statement"] == statement]), 1, "the same rule was written twice")
            self.assertTrue(result.get("rules_already_decided"), result.keys())


class TestOverlapEs(Walk, unittest.TestCase):
    lang = "es"

    def test_the_question_is_asked_in_spanish_and_answers_a_and_c_are_accepted(self) -> None:
        with workdir():
            result = self.answer_first()
            found = self.questions()
            self.assertEqual(len(found), 2, found)
            self.assertEqual(sorted(result.get("coverage_questions", [])), sorted(question for question, _ in found))
            rows = [r for r in gap_rows() if str(r["id"]).startswith("GAP-COV-")]
            for row in rows:
                self.assertIn("dos reglas distintas", row["question"])
                self.assertIn("(C)", row["question"])
                self.assertNotIn("two different rules", row["question"])
            first, second = (question for question, _ in found)
            Path("input/overlap-answers.md").write_text(overlap_answer("es", {first: "A", second: "C"}), encoding="utf-8")
            done = ok("resolve-gaps", P, "--source", "input/overlap-answers.md").json
            self.assertEqual(sorted(done["options"].values()), ["A", "C"])
            self.assertEqual([status for _, status in self.questions()], ["CLOSED"] * 2)
            ok("specs", P)

    def test_a_coverage_answer_without_a_valid_letter_stays_answered(self) -> None:
        with workdir():
            self.answer_first()
            question = self.questions()[0][0]
            Path("input/overlap-answers.md").write_text(overlap_answer("es", {question: "D"}), encoding="utf-8")
            res = cli("resolve-gaps", P, "--source", "input/overlap-answers.md")
            self.assertEqual(res.code, 0, res.err)
            self.assertEqual(dict(self.questions())[question], "ANSWERED")


if __name__ == "__main__":
    unittest.main()
