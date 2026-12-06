"""H29-05 (0.52.0, SC-08): a change on a change asks "replace or complement?" when the question was already decided.

Owner rule 5: a change's answer to a question an earlier change or the project already decided with EARS rules asks
whenever it differs from that decision: the same number of rules (a modification), more, fewer, or a prose re-answer with no
rule. An identical answer asks nothing. A `Delta: MODIFIED` row reaches the project rule it modifies, or the result says it
did not (`modified_unlinked`).

The walks come from the H29 review (CHG-001 / CHG-002, logs 129-131): CR-1 decides the draft expiry (30 days), two quality
rules and the approval reminder (5 working days, `Delta: MODIFIED`); CR-2 answers the expiry with 60 days, the quality with
one rule and the reminder in prose. Before the fix only the same-count answer asked (H29-02 side effect); the fewer-rules and
the prose answers overrode CHG-001 in silence, and the MODIFIED reminder never reached the project's 3-day rule.
Synthetic Purchasing (supplier registration) data; everything through commands.
"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from sentinel.core.io import forget_read_snapshots
from sentinel.core.paths import workspace_path
from sentinel.coverage_question import change_questions, removal_targets
from sentinel.prior_decisions import load_priors
from tests.guide_paths import ROOT
from tests.inc9d_support import FX, P, JsonBackend, coverage_gaps, gap_rows, ok, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

FXC = ROOT / "tests" / "fixtures" / "h29_change_on_change"

REMINDER_3 = ("When a registration waits more than 3 working days in the approvals queue, the system shall send an e-mail "
              "reminder to the Head of Purchasing.")
REMINDER_5 = ("When a registration waits more than 5 working days in the approvals queue, the system shall send an e-mail "
              "reminder to the Head of Purchasing.")
REMINDER_10 = ("When a registration waits more than 10 working days in the approvals queue, the system shall send an e-mail "
               "reminder to the Purchasing management.")
EXPIRY_30 = "When a draft is older than 30 days, the system shall delete it automatically."
EXPIRY_60 = "When a draft is older than 60 days, the system shall delete it automatically."
EXPIRY_90 = "When a draft is older than 90 days, the system shall delete it automatically."
CHECK_DIGIT = "If the tax id fails the check-digit validation on submission, then the system shall block the registration."
BY_AMOUNT = ("When the estimated annual purchase amount is above the approval threshold, the system shall send the registration "
             "to the approvals queue of the Head of Purchasing.")
CHECK_DIGIT_V2 = ("If the tax id fails the check-digit validation on submission, then the system shall block the registration "
                  "and show the reason.")
BY_AMOUNT_V2 = ("When the estimated annual purchase amount is above the approval threshold, the system shall send the "
                "registration to the approvals queue of the Head of Purchasing for review.")
STATES_PROSE = "Reminders are no longer needed for drafts; keep the usual approval states."


def block(gap_id: str, text: str, delta: str = "", surface: str = "", ref: str = "CR-1") -> str:
    lines = [f"### {gap_id}", f"- Answer: {text}", "- Owner / source: Head of Purchasing (L.O.)",
             f"- Evidence or reference: change request {ref}", "- Decision status: confirmed"]
    lines += [f"- Delta: {delta}"] if delta else []
    lines += [f"- Surface: {surface}"] if surface else []
    return "\n".join(lines) + "\n\n"


class TestChangeOnChange(unittest.TestCase):
    """CR-1 then CR-2 on a supplier-registration project (English workspace)."""

    def project(self, *answers: str) -> None:
        Path("input").mkdir()
        shutil.copy(FX / "request_alta_en.md", "input/request.md")
        ok("init", P)
        ok("ingest", P, "--source", "input/request.md")
        if answers:
            Path("input/workshop.md").write_text("".join(answers), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/workshop.md")

    def open_change(self, number: int) -> str:
        shutil.copy(FXC / f"cr{number}_request_en.md", f"cr{number}.md")
        shutil.copy(FXC / f"cr{number}_scope_en.md", f"input/cr{number}_scope.md")
        cid = ok("ingest", P, "--source", f"cr{number}.md", "--change").json["change_id"]
        ok("resolve-gaps", P, "--source", f"input/cr{number}_scope.md", "--change", cid)
        return cid

    def answer(self, cid: str, name: str, *blocks: str) -> dict:
        Path(f"input/{name}.md").write_text("".join(blocks), encoding="utf-8")
        return ok("resolve-gaps", P, "--source", f"input/{name}.md", "--change", cid).json

    def chg001(self) -> tuple[str, dict]:
        cid = self.open_change(1)
        res = self.answer(cid, "cr1-answers",
                          block("GAP-DESIGN-STATES", REMINDER_5, "MODIFIED", "Approval reminder"),
                          block("GAP-BUSINESS-RULES", EXPIRY_30, "ADDED", "Draft expiry after 30 days"),
                          block("GAP-QUALITY", f"{CHECK_DIGIT} {BY_AMOUNT}", "UNCHANGED", "Tax id validation; Approval by amount"))
        return cid, res

    def chg002(self) -> str:
        self.project()
        self.chg001()
        return self.open_change(2)

    def question_rows(self, cid: str) -> dict[str, dict]:
        forget_read_snapshots()
        return {r["id"]: r for r in gap_rows(P, cid) if str(r["id"]).startswith("GAP-COV-")}

    def asks(self, cid: str, res: dict, gap_id: str, scope: str, names: list[str]) -> str:
        """The answer opened exactly one question about `gap_id`, recorded as decided in `scope`, naming `names`."""
        forget_read_snapshots()
        mine = [i for i, e in change_questions(P, cid).items() if e.get("key") == gap_id and e.get("status") == "open"]
        self.assertEqual(len(mine), 1, f"{gap_id}: no open replace-or-complement question in {cid}")
        self.assertIn(mine[0], res.get("coverage_questions", []), "the result does not list the question")
        self.assertEqual(res["prior_overridden"], [], "the earlier decision was overridden in silence")
        self.assertEqual(load_priors(workspace_path(P), cid)[gap_id]["scope"], scope)
        description = self.question_rows(cid)[mine[0]]["description"]
        for rule in names:
            self.assertIn(rule, description, f"the question does not name {rule}")
        return mine[0]

    # --- CHG-002 answers what CHG-001 decided (review CHG-002, logs 129-131) ------------------------------------------------

    def test_the_same_number_of_rules_asks(self) -> None:
        """Log 129: 60 days for the 30 days CHG-001 decided (a modification) asks; green since H29-02, pinned here."""
        with workdir():
            cid = self.chg002()
            res = self.answer(cid, "cr2-answers", block("GAP-BUSINESS-RULES", EXPIRY_60, "MODIFIED", "Draft expiry after 30 days", "CR-2"))
            self.asks(cid, res, "GAP-BUSINESS-RULES", "CHG-001", ["REQ-EARS-001"])

    def test_fewer_rules_ask(self) -> None:
        """Log 130: one quality rule for the two CHG-001 decided asks (the gap is not one `is_ears_eligible_gap` lists)."""
        with workdir():
            cid = self.chg002()
            res = self.answer(cid, "cr2-quality", block("GAP-QUALITY", CHECK_DIGIT, "UNCHANGED", "Tax id validation", "CR-2"))
            self.asks(cid, res, "GAP-QUALITY", "CHG-001", ["REQ-EARS-002", "REQ-EARS-003"])

    def test_a_prose_reanswer_asks(self) -> None:
        """Log 131: a prose answer to the reminder CHG-001 decided with an EARS rule asks; nothing is retired meanwhile."""
        with workdir():
            cid = self.chg002()
            res = self.answer(cid, "cr2-states", block("GAP-DESIGN-STATES", STATES_PROSE, ref="CR-2"))
            self.asks(cid, res, "GAP-DESIGN-STATES", "CHG-001", ["REQ-EARS-004"])

    def test_a_newer_answer_refreshes_the_open_question_in_gaps_md(self) -> None:
        """Fix round 1 (I-1): one quality rule, then two reworded ones: the open question follows the newest rows in gaps.md
        and the result lists it. Re-pinned (release review m-3): the earlier pending row is not superseded in silence; the
        question names it as an earlier pending answer (a draft: A retires it, B keeps it)."""
        with workdir():
            cid = self.chg002()
            first = self.answer(cid, "cr2-quality", block("GAP-QUALITY", CHECK_DIGIT, "UNCHANGED", "Tax id validation", "CR-2"))
            question = self.asks(cid, first, "GAP-QUALITY", "CHG-001", ["REQ-EARS-002", "REQ-EARS-003", "REQ-EARS-005"])
            res = self.answer(cid, "cr2-quality-v2", block("GAP-QUALITY", f"{CHECK_DIGIT_V2} {BY_AMOUNT_V2}", "UNCHANGED",
                                                            "Tax id validation", "CR-2"))
            self.assertEqual(res["superseded_rows"], [])
            self.assertEqual(coverage_gaps(P, cid), [(question, "OPEN")], "the question was closed or duplicated")
            self.assertIn(question, res.get("coverage_questions", []), "the result does not list the refreshed question")
            description = self.question_rows(cid)[question]["description"]
            self.assertIn("REQ-EARS-006, REQ-EARS-007", description, "the gaps.md row does not name the newest rows")
            self.assertIn("Earlier pending answers the newest one stands in for: REQ-EARS-005", description,
                          "the gaps.md row does not name the earlier pending answer as a draft")

    def test_a_reanswer_inside_one_change_refreshes_its_question_in_gaps_md(self) -> None:
        """0.52.0 final review I-3 (probe P1): inside CHG-001, GAP-QUALITY (two rules) answered again with one, then again with
        another one: the gaps.md row of the open question names the newest row, not the earlier answer's, and the result lists
        the question."""
        with workdir():
            self.project()
            cid, _ = self.chg001()
            first = self.answer(cid, "cr1-quality", block("GAP-QUALITY", CHECK_DIGIT, "UNCHANGED", "Tax id validation"))
            (question, status), = coverage_gaps(P, cid)
            self.assertEqual(status, "OPEN")
            self.assertIn(question, first.get("coverage_questions", []))
            self.assertIn("answered again with 1 rule(s) (REQ-EARS-002)", self.question_rows(cid)[question]["description"])
            res = self.answer(cid, "cr1-quality-v2", block("GAP-QUALITY", CHECK_DIGIT_V2, "UNCHANGED", "Tax id validation"))
            self.assertEqual(coverage_gaps(P, cid), [(question, "OPEN")], "the question was closed or duplicated")
            self.assertIn(question, res.get("coverage_questions", []), "the result does not list the refreshed question")
            forget_read_snapshots()
            self.assertEqual([i["id"] for i in change_questions(P, cid)[question]["new"]], ["REQ-EARS-005"])
            description = self.question_rows(cid)[question]["description"]
            self.assertIn("answered again with 1 rule(s) (REQ-EARS-005)", description, "the gaps.md row does not name the newest row")
            self.assertNotIn("(REQ-EARS-002) and", description, "the gaps.md row still names the earlier answer")
            self.assertNotIn("REQ-EARS-002 -> REQ-EARS-002", description, "the gaps.md row still names the earlier answer")

    def test_an_identical_answer_asks_nothing(self) -> None:
        """Control: the same statement CHG-001 decided changes nothing and asks nothing."""
        with workdir():
            cid = self.chg002()
            res = self.answer(cid, "cr2-same", block("GAP-BUSINESS-RULES", EXPIRY_30, "UNCHANGED", "Draft expiry after 30 days", "CR-2"))
            self.assertEqual(coverage_gaps(P, cid), [])
            self.assertNotIn("coverage_questions", res)
            self.assertEqual(res["prior_overridden"], [])

    # --- a Delta: MODIFIED row reaches the project rule it modifies (review CHG-001) -----------------------------------------

    def test_a_modified_row_names_the_project_rule_of_its_gap(self) -> None:
        """The project decided the reminder at 3 days; CR-1 modifies it to 5: CHG-001 asks, and A replaces the project rule."""
        with workdir():
            self.project(block("GAP-DESIGN-STATES", REMINDER_3, ref="workshop"))
            cid, res = self.chg001()
            question = self.asks(cid, res, "GAP-DESIGN-STATES", "project", ["REQ-EARS-001"])
            self.assertNotIn("modified_unlinked", res)
            Path("input/a.md").write_text(f"### {question}\n- Answer: It replaces the 3-day reminder.\n- Option: A\n"
                                          "- Owner / source: Head of Purchasing (L.O.)\n- Evidence or reference: change request CR-1\n"
                                          "- Decision status: confirmed\n", encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/a.md", "--change", cid)
            forget_read_snapshots()
            entry = change_questions(P, cid)[question]
            self.assertEqual(entry["option"], "A")
            self.assertEqual(entry["replaces"], {"REQ-EARS-001": "REQ-EARS-005"}, "A does not record the project rule it replaces")
            self.assertTrue(load_priors(workspace_path(P), cid)["GAP-DESIGN-STATES"].get("overridden"))

    def test_a_modified_row_finds_the_one_project_rule_it_modifies_under_another_question(self) -> None:
        """No earlier rule of GAP-DESIGN-STATES: the one project rule the row adjusts (by text) is the one the question names."""
        with workdir():
            self.project(block("GAP-ACCEPTANCE", REMINDER_3, ref="workshop"))
            cid, res = self.chg001()
            self.asks(cid, res, "GAP-DESIGN-STATES", "project", ["REQ-EARS-001"])
            self.assertNotIn("modified_unlinked", res)

    def test_a_modified_row_that_reaches_no_project_rule_is_listed(self) -> None:
        """No project rule to modify: nothing is asked and the result names the row, so the BA sees it."""
        with workdir():
            self.project()
            cid, res = self.chg001()
            self.assertEqual(coverage_gaps(P, cid), [])
            self.assertEqual(res.get("modified_unlinked"), ["REQ-EARS-004"])

    def test_a_modified_row_that_fits_several_project_rules_is_listed_not_guessed(self) -> None:
        """Two project rules the row could adjust: no guess, no question; the row is listed unlinked."""
        with workdir():
            self.project(block("GAP-ACCEPTANCE", f"{REMINDER_3} {REMINDER_10}", ref="workshop"))
            cid, res = self.chg001()
            self.assertEqual(coverage_gaps(P, cid), [])
            self.assertEqual(res.get("modified_unlinked"), ["REQ-EARS-006"])

    # --- Delta: REMOVED skips the question only for the earlier rule it names (0.52.0 release review I-2) -------------------

    def test_a_removed_row_that_names_no_earlier_rule_asks(self) -> None:
        """Release review I-2 (the review's walk): CHG-001 decides 30 days; CHG-002 answers 60 days with `Delta: REMOVED`. The
        row neither names REQ-EARS-001 nor quotes it, so it is no explicit retirement: it asks like any other answer."""
        with workdir():
            cid = self.chg002()
            res = self.answer(cid, "cr2-removed", block("GAP-BUSINESS-RULES", EXPIRY_60, "REMOVED", "Draft expiry after 30 days", "CR-2"))
            self.asks(cid, res, "GAP-BUSINESS-RULES", "CHG-001", ["REQ-EARS-001"])

    def test_a_removed_row_that_quotes_the_earlier_rule_asks_nothing(self) -> None:
        """Control (owner rule): the REMOVED row quotes the 30-day rule CHG-001 decided: explicit input, nothing is asked."""
        with workdir():
            cid = self.chg002()
            res = self.answer(cid, "cr2-removed", block("GAP-BUSINESS-RULES", EXPIRY_30, "REMOVED", "Draft expiry after 30 days", "CR-2"))
            self.assertEqual(coverage_gaps(P, cid), [])
            self.assertNotIn("coverage_questions", res)

    def test_inside_one_change_a_removed_row_that_names_no_earlier_row_asks(self) -> None:
        """Release review I-2 inside one change: CHG-001 answers 30 days, then the same gap again with 60 days and `Delta:
        REMOVED`. Nothing names REQ-EARS-001, so the question opens and nothing is superseded; quoting it asks nothing."""
        with workdir():
            self.project()
            cid, _ = self.chg001()
            res = self.answer(cid, "cr1-expiry-60", block("GAP-BUSINESS-RULES", EXPIRY_60, "REMOVED", "Draft expiry after 30 days"))
            self.assertEqual(res["superseded_rows"], [], "the 30-day rule was superseded in silence")
            (question, status), = coverage_gaps(P, cid)
            self.assertEqual(status, "OPEN")
            self.assertIn(question, res.get("coverage_questions", []))
            self.assertIn("REQ-EARS-001", self.question_rows(cid)[question]["description"])

    def test_inside_one_change_a_removed_row_that_quotes_the_earlier_row_asks_nothing(self) -> None:
        with workdir():
            self.project()
            cid, _ = self.chg001()
            res = self.answer(cid, "cr1-expiry-removed", block("GAP-BUSINESS-RULES", EXPIRY_30, "REMOVED", "Draft expiry after 30 days"))
            self.assertEqual(coverage_gaps(P, cid), [])
            self.assertNotIn("coverage_questions", res)
            self.assertEqual(res["delta_updated"], ["REQ-EARS-001"], "the quoted row does not take the REMOVED Delta")

    # --- a refreshed change-on-change question keeps the earlier pending answer as a draft (release review m-3) -------------

    def option(self, cid: str, question: str, letter: str, name: str) -> None:
        Path(f"input/{name}.md").write_text(f"### {question}\n- Answer: Decided with Purchasing.\n- Option: {letter}\n"
                                            "- Owner / source: Head of Purchasing (L.O.)\n- Evidence or reference: change request CR-2\n"
                                            "- Decision status: confirmed\n", encoding="utf-8")
        ok("resolve-gaps", P, "--source", f"input/{name}.md", "--change", cid)

    def rule(self, cid: str, statement: str) -> tuple[str, bool]:
        """(id, active) of the change row with `statement` (active or superseded)."""
        from sentinel.change_requirements import change_requirements_path

        forget_read_snapshots()
        text = change_requirements_path(workspace_path(P), cid).read_text(encoding="utf-8")
        head, _, old = text.partition("## Superseded")
        for part, active in ((head, True), (old, False)):
            for line in part.splitlines():
                if line.startswith("| REQ-EARS-") and statement.rstrip(".") in line:
                    return line.split("|")[1].strip(), active
        self.fail(f"no row with {statement!r}")

    def test_a_refreshed_question_keeps_the_earlier_pending_answer_as_a_draft(self) -> None:
        """Release review m-3: CHG-002 answers 60 days (the question opens), then 90 days while it is open. The 60-day row is
        not superseded in silence: the question names it as a draft, B keeps it, A retires it (the project side's rule)."""
        with workdir():
            cid = self.chg002()
            first = self.answer(cid, "cr2-60", block("GAP-BUSINESS-RULES", EXPIRY_60, "MODIFIED", "Draft expiry after 30 days", "CR-2"))
            question = self.asks(cid, first, "GAP-BUSINESS-RULES", "CHG-001", ["REQ-EARS-001"])
            res = self.answer(cid, "cr2-90", block("GAP-BUSINESS-RULES", EXPIRY_90, "MODIFIED", "Draft expiry after 30 days", "CR-2"))
            sixty, active = self.rule(cid, EXPIRY_60)
            self.assertTrue(active, "the earlier pending answer was superseded in silence")
            self.assertEqual(res["superseded_rows"], [])
            forget_read_snapshots()
            self.assertEqual([d["id"] for d in change_questions(P, cid)[question].get("drafts", [])], [sixty])
            self.assertIn(sixty, self.question_rows(cid)[question]["description"], "the question does not name the draft")
            self.option(cid, question, "B", "b")
            self.assertTrue(self.rule(cid, EXPIRY_60)[1], "B retired the draft")
            self.option(cid, question, "A", "a")
            self.assertFalse(self.rule(cid, EXPIRY_60)[1], "A kept the draft the question named")
            self.assertTrue(self.rule(cid, EXPIRY_90)[1])

    def test_removal_targets_need_the_id_or_the_quoted_text(self) -> None:
        """Pure: an id (whole), the same statement or a long quote of exactly one rule names it; a reworded rule does not."""
        rules = [{"id": "REQ-EARS-001", "statement": EXPIRY_30}, {"id": "REQ-EARS-0011", "statement": CHECK_DIGIT}]
        self.assertEqual(removal_targets(EXPIRY_60, rules), set())
        self.assertEqual(removal_targets(EXPIRY_30.upper(), rules), {"REQ-EARS-001"})
        self.assertEqual(removal_targets(f"{EXPIRY_60} It ends REQ-EARS-001.", rules), {"REQ-EARS-001"})
        self.assertEqual(removal_targets("the tax id fails the check-digit validation", rules), {"REQ-EARS-0011"})
        self.assertEqual(removal_targets("short", rules), set())


if __name__ == "__main__":
    unittest.main()
