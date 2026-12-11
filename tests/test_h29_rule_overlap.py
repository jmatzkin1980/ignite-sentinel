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
from tests.test_guide_scenarios_inc9d_coverage import LABELS, coverage_answer
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

FXO = ROOT / "tests" / "fixtures" / "h29_rule_overlap"
BANK = "bank account"  # BR-04's pair: the gap answer blocks the registration, the extraction row blocks the first payment


def rules_text() -> str:
    return (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")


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
                     for path in (layout.artifact_path(workspace_path(P), "units_dir")).glob("SPEC-U-*.md")}
            replaced = [u for u, text in units.items() if "replaced_by:" in text]
            self.assertEqual(len(replaced), 3, f"three extraction rows are replaced by the gap rules: {replaced}")
            for element in ("BR-01", "BR-02", "BR-03"):
                self.assertTrue(any(ext[element] in text and "replaced_by:" in text for text in units.values()), element)
            self.assertFalse(any(ext["BR-04"] in text and "replaced_by:" in text for text in units.values()), "C keeps BR-04")
            stories = {path.stem: path.read_text(encoding="utf-8") for path in (layout.artifact_path(workspace_path(P), "backlog_dir")).glob("US-*.md")}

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


def proposal(element: str, lines: int, quote: str, statement: str) -> str:
    return f"### {element}\n- Treatment: requirement\n- Lines: {lines}-{lines}\n- Quote: \"{quote}\"\n- Statement: {statement}\n"


BR05 = (26, "A rejected registration must keep the rejection reason and can be resubmitted once.")
BR06 = (27, "Supplier records must be kept for ten years after the supplier is deactivated.")


class TestOverlapFixRound1(Walk, unittest.TestCase):
    def pair_ids(self) -> dict[str, str]:
        """{extraction element: question id} of the four first pairs."""
        out = {}
        for el in ("BR-01", "BR-02", "BR-03", "BR-04"):
            out[el] = self.question_of(self.rule_of(el)["id"])
        return out

    def answer_all(self, options: dict[str, str]) -> None:
        pairs = self.pair_ids()
        Path("input/overlap-answers.md").write_text(overlap_answer("en", {pairs[el]: letter for el, letter in options.items()}),
                                                    encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/overlap-answers.md")
        ok("specs", P)
        ok("backlog", P)

    def story_state(self, rule: str) -> str:
        found = []
        for path in (layout.artifact_path(workspace_path(P), "backlog_dir")).glob("US-*.md"):
            text = path.read_text(encoding="utf-8")
            if any(f"`{rule}`" in line for line in text.splitlines() if line.startswith("| Product requirement")):
                found.append("Stale" if "Stale" in text else "live")
        self.assertEqual(len(found), 1, f"expected one story for {rule}: {found}")
        return found[0]

    def gap_rule_of(self, words: str) -> str:
        return next(r["id"] for r in rules() if words in r["statement"] and "GAP-BUSINESS-RULES" in r["source"])

    def test_next_names_the_overlap_question_with_its_own_key_and_option_c(self) -> None:
        with workdir():
            self.answer_first()
            ids = [question for question, _ in self.questions()]
            step = ok("next", P).json
            self.assertEqual(step["key"], "overlap_question", step)
            self.assertIn("Option: C", step["text"])
            self.assertIn("keep both", step["text"])
            self.assertTrue(all(question in step["text"] for question in ids), step["text"])
            from sentinel.mcp import run_cli

            self.assertEqual(run_cli(["next", P])["output"]["key"], "overlap_question")

    def test_answer_b_retires_only_the_gap_rule(self) -> None:
        with workdir():
            self.answer_first()
            self.answer_all({"BR-01": "B", "BR-02": "B", "BR-03": "B", "BR-04": "B"})
            for el in ("BR-01", "BR-02", "BR-03", "BR-04"):
                self.assertEqual(self.story_state(self.rule_of(el)["id"]), "live", el)
            self.assertEqual(self.story_state(self.gap_rule_of(BANK)), "Stale")
            self.assertEqual(ok("next", P).json["key"] != "overlap_question", True)

    def test_an_answer_can_change_from_a_to_c_and_back(self) -> None:
        with workdir():
            self.answer_first()
            bank_ext = self.rule_of("BR-04")["id"]
            self.answer_all({"BR-01": "A", "BR-02": "A", "BR-03": "A", "BR-04": "A"})
            self.assertEqual(self.story_state(bank_ext), "Stale")
            self.answer_all({"BR-04": "C"})
            self.assertEqual(self.story_state(bank_ext), "live")
            self.assertEqual(self.story_state(self.gap_rule_of(BANK)), "live")
            self.answer_all({"BR-04": "A"})
            self.assertEqual(self.story_state(bank_ext), "Stale")
            self.answer_all({"BR-04": "B"})
            self.assertEqual(self.story_state(self.gap_rule_of(BANK)), "Stale")
            self.assertEqual(self.story_state(bank_ext), "live")

    def test_every_similar_extraction_row_is_asked_on_its_own(self) -> None:
        with workdir():
            self.start()
            self.answer_rules()
            same = self.gap_rule_of("already registered")
            first = proposal("BR-02", 23, "A tax id that is already registered must be rejected and the existing supplier must be shown to the analyst.",
                             "When an analyst enters a tax id that is already registered, the system shall reject the registration and show the existing supplier.")
            second = proposal("BR-05", *BR05, "When an analyst enters a tax id that is already registered, the system shall reject the registration and show the supplier and its status.")
            Path("input/two.md").write_text(first + "\n" + second, encoding="utf-8")
            self.extract("input/two.md")
            asked = [r["id"] for r in gap_rows() if str(r["id"]).startswith("GAP-COV-") and same in str(r["evidence_mention"])]
            self.assertEqual(len(asked), 2, asked)
            self.assertEqual(len(set(asked)), 2)
            # C on one, A on the other; a later similar row (BR-06) is asked again
            Path("input/two-answers.md").write_text(overlap_answer("en", {asked[0]: "C", asked[1]: "A"}), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/two-answers.md")
            third = proposal("BR-06", *BR06, "When an analyst enters a tax id that is already registered, the system shall reject the registration and show the supplier.")
            Path("input/third.md").write_text(third, encoding="utf-8")
            self.extract("input/third.md")
            after = [r["id"] for r in gap_rows() if str(r["id"]).startswith("GAP-COV-") and same in str(r["evidence_mention"])]
            self.assertEqual(len(after), 3, after)
            again = ok("extract", P, "--confirm", "all").json
            self.assertFalse(again.get("coverage_questions"))
            self.assertEqual(len([r for r in gap_rows() if str(r["id"]).startswith("GAP-COV-")]), len(self.questions()))

    def test_a_coverage_answer_that_frees_a_rule_screens_it_at_once(self) -> None:
        from tests.test_h29_reanswer_sync import V1, V2

        with workdir():
            self.start()
            Path("input/v1.md").write_text(V1, encoding="utf-8")
            Path("input/v2.md").write_text(V2, encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/v1.md")
            ok("resolve-gaps", P, "--source", "input/v2.md")
            (rules_question, _), = self.questions()
            similar = proposal("BR-05", *BR05, "When a registration waits more than 5 working days in the approvals queue, the system shall send an e-mail reminder to the Head of Purchasing and the Purchasing analyst.")
            Path("input/similar.md").write_text(similar, encoding="utf-8")
            result = self.extract("input/similar.md")
            self.assertFalse(result.get("coverage_questions"), "the pending rules were compared while a question holds them")
            Path("input/cov.md").write_text(coverage_answer("en", rules_question, "A"), encoding="utf-8")
            done = ok("resolve-gaps", P, "--source", "input/cov.md").json
            overlap = [q for q, status in self.questions() if q != rules_question and status == "OPEN"]
            self.assertEqual(len(overlap), 1, self.questions())
            self.assertEqual(done.get("coverage_questions"), overlap)

    def test_a_reanswer_adding_a_rule_the_extraction_holds_opens_no_question(self) -> None:
        r1 = "If the tax id fails the check-digit validation, then the system shall block the registration."
        r2 = "When an analyst enters a tax id that is already registered, the system shall reject the registration."
        r3 = "The system shall keep supplier records for ten years after the supplier is deactivated."

        def answer(*texts: str) -> str:
            return ("### GAP-BUSINESS-RULES\n- Answer: " + " ".join(texts) + "\n- Owner / source: Head of Purchasing\n"
                    "- Evidence or reference: Synthetic Purchasing workshop\n- Decision status: confirmed\n")

        with workdir():
            self.start()
            Path("input/a1.md").write_text(answer(r1, r2), encoding="utf-8")
            Path("input/a2.md").write_text(answer(r1, r2, r3), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/a1.md")
            Path("input/p6.md").write_text(proposal("BR-06", *BR06, r3), encoding="utf-8")
            self.extract("input/p6.md")
            before = len(rules())
            done = ok("resolve-gaps", P, "--source", "input/a2.md").json
            self.assertEqual(self.questions(), [], "the repeat opened a replace-or-complement question")
            self.assertNotIn("coverage_questions", done)
            self.assertTrue(done.get("rules_already_decided"), done.keys())
            self.assertEqual(len(rules()), before, "a rule was written twice")

    def test_option_c_exists_only_on_overlap_questions(self) -> None:
        from sentinel.coverage_question import KIND_RULES, coverage_gap, overlap_gap
        from sentinel.gaps import question_option_labels

        rule = {"id": "REQ-EARS-001", "statement": "When x, the system shall y."}
        other = {"id": "REQ-EARS-002", "statement": "When x, the system shall z."}
        self.assertEqual(question_option_labels(coverage_gap(KIND_RULES, "GAP-X", [rule], [other], "en")["question"]), ["A", "B"])
        for language in ("en", "es"):
            self.assertEqual(question_option_labels(overlap_gap("GAP-X", rule, other, "BR-01", language)["question"]), ["A", "B", "C"])


STATEMENT_02 = "When an analyst enters a tax id that is already registered, the system shall reject the registration and show the existing supplier's legal name and status."
BR02_QUOTE = "A tax id that is already registered must be rejected and the existing supplier must be shown to the analyst."


class TestOverlapFinalWave(Walk, unittest.TestCase):
    """Final whole-branch review fix wave (I-1, M-7, M-1): a decision is never lost silently."""

    def gap_rule_stmt(self) -> str:
        return next(r["statement"] for r in rules() if "already registered" in r["statement"] and "GAP-BUSINESS-RULES" in r["source"])

    def rows_with(self, statement: str) -> list[dict[str, str]]:
        return [r for r in rules() if r["statement"] == statement]

    def gap_first(self) -> str:
        """The gap answer R2 stands; BR-02 is extracted word for word the same (dropped, remembered as a twin)."""
        self.start()
        self.answer_rules()
        statement = self.gap_rule_stmt()
        Path("input/p_same.md").write_text(proposal("BR-02", 23, BR02_QUOTE, statement), encoding="utf-8")
        self.extract("input/p_same.md")
        self.assertEqual(len(self.rows_with(statement)), 1)
        return statement

    def extraction_first(self) -> str:
        """BR-02 is extracted; the gap answer says the same word for word (dropped, remembered as a twin)."""
        self.start()
        Path("input/p_same.md").write_text(proposal("BR-02", 23, BR02_QUOTE, STATEMENT_02), encoding="utf-8")
        self.extract("input/p_same.md")
        answer = Path("input/answers_rules_en.md").read_text(encoding="utf-8")
        answer = re.sub(r"(?s)(Answer: ).*?(\n- Owner)", lambda m: f"{m.group(1)}{STATEMENT_02}{m.group(2)}", answer)
        Path("input/answers_same.md").write_text(answer, encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/answers_same.md")
        self.assertEqual(len(self.rows_with(STATEMENT_02)), 1)
        return STATEMENT_02

    def test_rejecting_the_surviving_extraction_row_writes_the_gap_answer_back(self) -> None:
        with workdir():
            statement = self.extraction_first()
            ok("extract", P, "--reject-item", "BR-02", "--reason", "the request is wrong here")
            found = self.rows_with(statement)
            self.assertEqual(len(found), 1, "the decided gap answer vanished with the rejected row")
            self.assertIn("GAP-BUSINESS-RULES", found[0]["source"])

    def test_reconfirming_with_new_wording_writes_the_gap_answer_back_and_asks(self) -> None:
        with workdir():
            statement = self.extraction_first()
            reworded = statement.replace("existing supplier's legal name and status", "existing supplier and its status")
            Path("input/p_new.md").write_text(proposal("BR-02", 23, BR02_QUOTE, reworded), encoding="utf-8")
            result = self.extract("input/p_new.md")
            gap_rows_now = [r for r in self.rows_with(statement) if "GAP-BUSINESS-RULES" in r["source"]]
            self.assertEqual(len(gap_rows_now), 1, "the gap answer vanished when the extraction row was reworded")
            self.assertEqual(len(self.rows_with(reworded)), 1)
            self.assertTrue(result.get("coverage_questions"), "the reworded row and the restored answer were not asked")

    def test_a_coverage_answer_that_replaces_the_surviving_gap_rule_writes_the_extraction_back(self) -> None:
        with workdir():
            statement = self.gap_first()
            similar = proposal("BR-05", *BR05, "When an analyst enters a tax id that is already registered, the system shall reject the registration and show the supplier and its status.")
            Path("input/p_sim.md").write_text(similar, encoding="utf-8")
            self.extract("input/p_sim.md")
            gap_rule = next(r["id"] for r in rules() if r["statement"] == statement)
            question = self.question_of(gap_rule)
            Path("input/b.md").write_text(overlap_answer("en", {question: "B"}), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/b.md")
            from sentinel.coverage_question import answered_rules

            written = [r for r in self.rows_with(statement) if "EXT:BR-02" in r["source"]]
            self.assertEqual(len(written), 1, "BR-02 vanished when its twin was replaced")
            self.assertNotIn(written[0]["id"], answered_rules(P))
            self.assertIn(gap_rule, answered_rules(P))
            # ruling: the twin written back is asked against the row that replaced its survivor, never left silently beside it
            replacer = answered_rules(P)[gap_rule]["by"]
            again = self.question_of(written[0]["id"])
            row = next(r for r in gap_rows() if r["id"] == again)
            self.assertEqual(str(row["status"]).upper(), "OPEN")
            self.assertIn(replacer, str(row["evidence_mention"]))
            self.assertIn("(C)", row["question"])
            self.assertNotEqual(cli("specs", P).code, 0, "/specs ran with the written-back twin undecided")

    def test_a_confirmed_answer_is_never_the_same_as_a_speculative_row(self) -> None:
        with workdir():
            self.start()
            request = Path("input/request_compras_en.md")
            text = request.read_text(encoding="utf-8")
            request.write_text(text.replace("shown to the analyst.", "shown to the analyst (tentative).", 1), encoding="utf-8")
            ok("ingest", P, "--source", "input/request_compras_en.md", "--replace")
            self.answer_rules()
            statement = self.gap_rule_stmt()
            Path("input/p_spec.md").write_text(proposal("BR-02", 23, "A tax id that is already registered must be rejected", statement), encoding="utf-8")
            ok("extract", P)
            ok("extract", P, "--proposals", "input/p_spec.md")
            result = ok("extract", P, "--confirm-item", "BR-02", "--reason", "Head of Purchasing confirmed it in the workshop").json
            found = self.rows_with(statement)
            self.assertEqual(len(found), 2, "the speculative row was taken for the confirmed answer")
            self.assertTrue(result.get("coverage_questions"), "the identical pair with a speculative row was not asked")

    def two_pairs(self) -> tuple[str, str, str]:
        self.start()
        self.answer_rules()
        same = self.gap_rule_stmt()
        first = proposal("BR-02", 23, BR02_QUOTE, "When an analyst enters a tax id that is already registered, the system shall reject the registration and show the existing supplier.")
        second = proposal("BR-05", *BR05, "When an analyst enters a tax id that is already registered, the system shall reject the registration and show the supplier and its status.")
        Path("input/two.md").write_text(first + "\n" + second, encoding="utf-8")
        self.extract("input/two.md")
        gap_rule = next(r["id"] for r in rules() if r["statement"] == same)
        asked = sorted(r["id"] for r in gap_rows() if str(r["id"]).startswith("GAP-COV-") and gap_rule in str(r["evidence_mention"]))
        self.assertEqual(len(asked), 2, asked)
        return gap_rule, asked[0], asked[1]

    def conflicting(self, first: str, second: str) -> None:
        from sentinel.coverage_question import answered_rules

        _gap_rule, one, two = self.two_pairs()
        Path("input/clash.md").write_text(overlap_answer("en", {one: first, two: second}), encoding="utf-8")
        done = ok("resolve-gaps", P, "--source", "input/clash.md").json
        status = dict(self.questions())
        self.assertEqual(sorted([status[one], status[two]]), ["CLOSED", "OPEN"], "the later clashing answer must stay open")
        kept_open = one if status[one] == "OPEN" else two
        other = two if kept_open == one else one
        notes = [c for c in done["coverage"] if c.get("conflict")]
        self.assertEqual(len(notes), 1, done["coverage"])
        self.assertEqual(notes[0]["id"], kept_open)
        self.assertIn("clashes with the answer to " + other, notes[0]["note"])
        self.assertIn(kept_open, done["open"])
        self.assertEqual(sorted(k for k, v in answered_rules(P).items() if v["question"] == kept_open), [], "the clashing answer retired a rule")
        row = next(r for r in gap_rows() if r["id"] == kept_open)
        self.assertIn("clashes", row["resolution_note"])

    def test_the_conflict_note_is_written_in_both_languages(self) -> None:
        from sentinel.coverage_question import _conflict_note

        self.assertIn("choca con la respuesta a GAP-COV-X", _conflict_note("A", ["GAP-COV-X"], "es"))
        self.assertIn("clashes with the answer to GAP-COV-X", _conflict_note("A", ["GAP-COV-X"], "en"))
        self.assertIn("respuesta anterior (C) sigue vigente", _conflict_note("A", ["GAP-COV-X"], "es", "C"))
        self.assertIn("previous answer (C) stays in force", _conflict_note("A", ["GAP-COV-X"], "en", "C"))

    def test_a_on_one_pair_and_b_on_the_other_do_not_chain(self) -> None:
        with workdir():
            self.conflicting("A", "B")

    def test_two_b_on_the_same_gap_rule_do_not_replace_it_twice(self) -> None:
        with workdir():
            self.conflicting("B", "B")


    # follow-up: a twin shares its survivor's fate when an answer retired it; a clash never writes a decision
    def test_a_delta_removed_retires_the_identical_twin_too(self) -> None:
        with workdir():
            statement = self.gap_first()
            gap_rule = next(r["id"] for r in rules() if r["statement"] == statement)
            first = Path("input/answers_rules_en.md")
            v2 = ("Version 2 of the Purchasing workshop answers.\n\n"
                  f"- Delta: REMOVED {gap_rule} (the duplicate-tax-id rule is dropped)\n\n"
                  "### GAP-USERS\n- Answer: Purchasing analysts register suppliers; the Head of Purchasing approves.\n"
                  "- Owner / source: Head of Purchasing\n- Evidence or reference: workshop 2026-12-09\n- Decision status: confirmed\n")
            Path("input/v2.md").write_text(v2, encoding="utf-8")
            ok("sync", P, "--source", "input/v2.md", "--kind", "answers")
            rows = ok("sources", P).json["registry"]
            ids = {Path(path).name: str(row["id"]) for row in rows for path in row["paths"]}
            done = ok("sources", P, "--id", ids[first.name], "--superseded-by", ids["v2.md"], "--reason", "version 2 of the workshop answers").json
            self.assertIn(gap_rule, done.get("rules_retired") or [])
            self.assertTrue(done.get("twins_retired"), done.keys())
            ok("extract", P, "--confirm", "all")  # the next screen must not bring the twin back
            self.assertEqual([r for r in rules() if r["statement"] == statement and "EXT:" in r["source"]], [],
                             "the identical extraction twin came back in force after Delta: REMOVED")
            ok("specs", P)
            ok("backlog", P)
            stories = [p for p in (layout.artifact_path(workspace_path(P), "backlog_dir")).glob("US-*.md") if statement in p.read_text(encoding="utf-8") and "Stale" not in p.read_text(encoding="utf-8")]
            self.assertEqual(stories, [], "a live story stands on the retired rule or its twin")

    def test_a_coverage_answer_a_naming_the_survivor_retires_the_twin_too(self) -> None:
        with workdir():
            statement = self.gap_first()
            prose = "\n".join(["### GAP-BUSINESS-RULES", "- Answer: The supplier rules are being rewritten; do not apply them for now.",
                               "- Owner / source: Head of Purchasing", "- Evidence or reference: workshop 2026-12-09",
                               "- Decision status: confirmed", ""])
            Path("input/prose.md").write_text(prose, encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/prose.md")
            asked = [q for q, status in self.questions() if status == "OPEN"]
            self.assertEqual(len(asked), 1, self.questions())
            Path("input/a.md").write_text(coverage_answer("en", asked[0], "A"), encoding="utf-8")
            done = ok("resolve-gaps", P, "--source", "input/a.md").json
            self.assertTrue(done.get("twins_retired"), done.keys())
            self.assertEqual([r for r in rules() if r["statement"] == statement and "EXT:BR-02" in r["source"]], [],
                             "the identical extraction twin came back in force")
            self.assertEqual(len([r for r in rules() if r["statement"] == statement]), 1)

    def test_undoing_a_replacement_never_leaves_two_identical_rules_in_force(self) -> None:
        # review I-1: A (B replaces the gap rule, the identical twin comes back), then the first answer becomes C
        with workdir():
            statement = self.gap_first()
            similar = proposal("BR-05", *BR05, "When an analyst enters a tax id that is already registered, the system shall reject the registration and show the supplier and its status.")
            Path("input/p_sim.md").write_text(similar, encoding="utf-8")
            self.extract("input/p_sim.md")
            gap_rule = next(r["id"] for r in rules() if r["statement"] == statement)
            first = self.question_of(gap_rule)
            Path("input/b.md").write_text(overlap_answer("en", {first: "B"}), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/b.md")
            twin = next(r["id"] for r in self.rows_with(statement) if r["id"] != gap_rule)
            restored = self.question_of(twin)
            Path("input/c1.md").write_text(overlap_answer("en", {first: "C"}), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/c1.md")
            Path("input/c2.md").write_text(overlap_answer("en", {restored: "C"}), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/c2.md")
            ok("specs", P)
            ok("backlog", P)
            stories = [p for p in (layout.artifact_path(workspace_path(P), "backlog_dir")).glob("US-*.md")
                       if statement in p.read_text(encoding="utf-8") and "Stale" not in p.read_text(encoding="utf-8")]
            self.assertLessEqual(len(stories), 1, "the same statement built two stories: " + ", ".join(p.name for p in stories))
            open_now = [q for q, status in self.questions() if status == "OPEN" and q in (first, restored)]
            self.assertEqual(open_now, [], "a question about the same rule stays open")

    def test_a_clashing_reanswer_keeps_the_previous_valid_answer_in_force(self) -> None:
        from sentinel.coverage_question import questions

        with workdir():
            _gap_rule, one, two = self.two_pairs()
            Path("input/first.md").write_text(overlap_answer("en", {one: "A", two: "C"}), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/first.md")
            self.assertEqual(questions(P)[two]["option"], "C")
            Path("input/flip.md").write_text(overlap_answer("en", {two: "B"}), encoding="utf-8")
            done = ok("resolve-gaps", P, "--source", "input/flip.md").json
            notes = [c for c in done["coverage"] if c.get("conflict")]
            self.assertEqual(len(notes), 1, done["coverage"])
            self.assertIn("previous answer (C) stays in force", notes[0]["note"])
            self.assertEqual(questions(P)[two]["option"], "C", "the clashing letter withdrew the earlier valid answer")
            self.assertEqual(questions(P)[two]["status"], "closed")
            self.assertEqual(questions(P)[one]["option"], "A")

    def test_a_clashing_answer_gets_no_decision_row_and_is_not_listed_closed(self) -> None:
        with workdir():
            _gap_rule, one, two = self.two_pairs()
            Path("input/clash.md").write_text(overlap_answer("en", {one: "A", two: "B"}), encoding="utf-8")
            done = ok("resolve-gaps", P, "--source", "input/clash.md").json
            clashed = [c["id"] for c in done["coverage"] if c.get("conflict")]
            self.assertEqual(len(clashed), 1)
            self.assertNotIn(clashed[0], done["closed"])
            decisions = layout.artifact_path(workspace_path(P), "decisions")
            self.assertTrue(decisions.is_file(), "the accepted answer of the same file wrote no decisions.md")
            self.assertNotIn(clashed[0], decisions.read_text(encoding="utf-8"))
            reports = list(layout.artifact_path(workspace_path(P), "answer_report", name="x.md").parent.glob("clash*_report.md"))
            self.assertTrue(reports)
            text = reports[0].read_text(encoding="utf-8")
            closed_section = text.split("Open", 1)[0]
            self.assertNotIn(clashed[0], closed_section, "the report lists the clashing answer as closed")


class TestOverlapEsMoot(Walk, unittest.TestCase):
    lang = "es"

    def test_rejecting_the_extraction_row_closes_its_question_as_moot(self) -> None:
        with workdir():
            self.answer_first()
            self.assertEqual(len(self.questions()), 2)
            row_one = self.rule_of("RN-01")["id"]
            moot_question = self.question_of(row_one)
            ok("extract", P, "--reject-item", "RN-01", "--reason", "el pedido corrige esta regla")
            status = dict(self.questions())
            self.assertEqual(status[moot_question], "CLOSED")
            self.assertEqual(sum(1 for value in status.values() if value == "OPEN"), 1, status)
            row = next(r for r in gap_rows() if r["id"] == moot_question)
            self.assertIn("ya no hace falta", row["resolution_note"])


if __name__ == "__main__":
    unittest.main()
