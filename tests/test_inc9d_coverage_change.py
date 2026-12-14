"""IMP-441 (Task 9b, D-47): a change answered again with FEWER rows asks "replace or complement?" before it supersedes.

The end-to-end scenarios (the question opens and nothing is superseded; A; B; same count as in 0.43.0; es and en) are in
`tests/test_guide_scenarios_inc9d_coverage.py` (`TestCoverageQuestionChange*`). Here: what they do not pin (a flipped answer, an
answer without a letter, a second answer while the question is open (a named draft), a different one that refreshes it, only
an identical one that makes it moot, a same-count answer that swaps a rule (0.52.0: never paired by count), an input that
explicitly retires, `/next --change`, the question never blocking) and the unit behavior of the change sink.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from sentinel.change_requirements import load_change_ears
from sentinel.coverage_question import KIND_CHANGE_RULES, change_questions, choose, open_change_question_ids
from tests.inc9d_support import P, JsonBackend, coverage_gaps, gap_rows, ok, workdir
from tests.test_guide_scenarios_inc9d_coverage import LABELS, _ChangeCoverage, coverage_answer

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class _ChangeMore(_ChangeCoverage):
    """Same change as the scenarios: two rules answered, then fewer."""

    def superseded_ids(self, cid: str) -> list[str]:
        from sentinel.change_requirements import change_requirements_path
        from sentinel.core.paths import workspace_path

        lines = change_requirements_path(workspace_path(P), cid).read_text(encoding="utf-8").splitlines()
        start = next((n for n, line in enumerate(lines) if line.startswith(("## Superseded", "## Requisitos reemplazados"))), len(lines))
        return [line.split("|")[1].strip() for line in lines[start:] if line.startswith("| REQ-EARS-")]

    def reply(self, cid: str, text: str, delta: str = "ADDED") -> dict:
        t = LABELS[self.language]
        lines = ["### GAP-ACCEPTANCE", f"- {t['answer']}: {text}", f"- {t['owner']}: Head of Purchasing",
                 f"- {t['evidence']}: Purchasing workshop notes, 2026-11-25", f"- Delta: {delta}",
                 f"- {self.surface_label}: {self.surface}", f"- {t['status']}: {t['confirmed']}"]
        name = f"input/reply-{delta}-{len(text)}.md"
        Path("input").mkdir(exist_ok=True)
        Path(name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return ok("resolve-gaps", P, "--source", name, "--change", cid).json

    def test_the_result_names_the_question_and_the_rows_stay(self) -> None:
        with workdir():
            cid = self.start()
            res = self.answer(cid, self.one)
            self.assertEqual(len(res["coverage_questions"]), 1)
            self.assertTrue(res["coverage_questions"][0].startswith("GAP-COV-"))
            self.assertEqual(self.superseded_ids(cid), [])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002", "REQ-EARS-003"])

    def test_the_question_cites_what_the_new_answer_leaves_out(self) -> None:
        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            row = next(r for r in gap_rows(P, cid) if r["id"].startswith("GAP-COV-"))
            self.assertEqual(str(row["origin"]).strip("`"), "coverage")
            self.assertIn("REQ-EARS-002", row["description"])
            self.assertTrue("(A)" in row["question"] and "(B)" in row["question"])

    def test_flipping_the_answer_undoes_what_the_other_did(self) -> None:
        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            self.answer_question(cid, "A")
            self.assertEqual(self.superseded_ids(cid), ["REQ-EARS-001"])
            self.answer_question_again(cid, "B")
            self.assertEqual(self.superseded_ids(cid), [])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002", "REQ-EARS-003"])
            self.answer_question_again(cid, "A")
            self.assertEqual(self.superseded_ids(cid), ["REQ-EARS-001"])

    def no_blocking_left(self, cid: str, blocking: int = 0) -> None:
        """The lens round is not what this test is about: its blocking questions count as closed (or as `blocking`)."""
        from sentinel.changes import list_changes
        from sentinel.workspace import update_state

        changes = {k: dict(v) for k, v in list_changes(P).items()}
        changes[cid]["gap_counts"] = {**changes[cid].get("gap_counts", {}), "blocking_open": blocking}
        update_state(P, changes=changes)

    def answer_question_again(self, cid: str, option: str) -> None:
        gap_id = coverage_gaps(P, cid)[0][0]
        name = f"input/coverage-{option}-{len(list(Path('input').iterdir()))}.md"
        Path(name).write_text(coverage_answer(self.language, gap_id, option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", name, "--change", cid)

    def test_an_answer_without_a_letter_stays_answered_and_changes_nothing(self) -> None:
        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            gap_id = coverage_gaps(P, cid)[0][0]
            name = "input/no-letter.md"
            Path(name).write_text(coverage_answer(self.language, gap_id, None), encoding="utf-8")
            res = ok("resolve-gaps", P, "--source", name, "--change", cid).json
            self.assertIn(gap_id, res["answered"])
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["ANSWERED"])
            self.assertTrue(any(gap_id in str(f) for f in res["closure_findings"]), res["closure_findings"])
            self.assertEqual(self.superseded_ids(cid), [])
            self.assertEqual(open_change_question_ids(P, cid), [gap_id])

    def question_row(self, cid: str) -> dict:
        from sentinel.core.io import forget_read_snapshots

        forget_read_snapshots()
        rows = [r for r in gap_rows(P, cid) if str(r["id"]).startswith("GAP-COV-")]
        self.assertEqual(len(rows), 1, f"expected one GAP-COV question in the change, found {[r['id'] for r in rows]}")
        return rows[0]

    def test_a_second_answer_while_the_question_is_open_keeps_the_pending_row_as_a_named_draft(self) -> None:
        """0.52.0 final review I-2/I-3: the pending answer the newest one stands in for is not superseded in silence: it is
        named in the refreshed question as a draft; B keeps it, A retires it (the project side's `_refresh_open`)."""
        with workdir():
            cid = self.start()
            first = self.answer(cid, self.one)
            question = first["coverage_questions"][0]
            res = self.answer(cid, self.one + " It also keeps who saved it.")
            self.assertEqual(res["superseded_rows"], [], "the pending answer was superseded in silence")
            self.assertEqual(self.superseded_ids(cid), [])
            self.assertEqual(coverage_gaps(P, cid), [(question, "OPEN")], "the question was closed or duplicated")
            self.assertIn(question, res.get("coverage_questions", []), "the result does not list the refreshed question")
            row = self.question_row(cid)
            self.assertIn("REQ-EARS-004", row["description"], "the question does not name the newest row")
            self.assertIn("REQ-EARS-003", row["description"], "the question does not name the draft it would retire")
            self.assertIn("REQ-EARS-003", row["question"])
            self.answer_question(cid, "B")
            self.assertEqual(self.superseded_ids(cid), [], "B keeps everything, the draft too")
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002", "REQ-EARS-003", "REQ-EARS-004"])
            self.answer_question_again(cid, "A")
            self.assertIn("REQ-EARS-003", self.superseded_ids(cid), "A retires the draft the question named")
            self.assertIn("REQ-EARS-004", self.active_ids(cid))
            self.answer_question_again(cid, "B")
            self.assertEqual(self.superseded_ids(cid), [], "a flip back to B restores what A retired")

    def test_a_different_answer_while_the_question_is_open_refreshes_it_and_is_not_moot(self) -> None:
        """0.52.0 final review I-2: the same number of rules as the question held, reworded, is not identical: no moot by count;
        the open question now asks about the newest rows and nothing is superseded."""
        with workdir():
            cid = self.start()
            question = self.answer(cid, self.one)["coverage_questions"][0]
            res = self.answer(cid, self.reworded)
            self.assertEqual(coverage_gaps(P, cid), [(question, "OPEN")])
            self.assertEqual(res["superseded_rows"], [])
            self.assertIn(question, res.get("coverage_questions", []))
            self.assertEqual([e["status"] for e in change_questions(P, cid).values()], ["open"])
            description = self.question_row(cid)["description"]
            self.assertIn("REQ-EARS-004, REQ-EARS-005", description, "the gaps.md row does not name the newest rows")

    def test_only_an_identical_answer_while_the_question_is_open_makes_it_moot(self) -> None:
        """0.52.0 final review I-2: the earlier rules given again word for word leave nothing to ask: the question is moot and
        the pending answer the newest one stands in for is superseded."""
        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            res = self.answer(cid, self.two)
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["CLOSED"])
            self.assertEqual(open_change_question_ids(P, cid), [])
            self.assertEqual([e["status"] for e in change_questions(P, cid).values()], ["moot"])
            self.assertEqual(res["superseded_rows"], ["REQ-EARS-003"])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002"])

    def test_a_same_count_answer_that_swaps_a_rule_asks_and_drops_nothing(self) -> None:
        """0.52.0 final review I-2 (owner rule 1, never pair by count): R1, R2 answered again as R1, R3 asks; R2 is never
        dropped without asking, and A keeps it (R3 does not revise it)."""
        with workdir():
            cid = self.start()
            res = self.answer(cid, self.swapped)
            self.assertEqual(len(res.get("coverage_questions", [])), 1, "a same-count re-answer asked nothing")
            self.assertEqual(res["superseded_rows"], [])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002", "REQ-EARS-003"])
            self.assertIn("REQ-EARS-002", self.question_row(cid)["description"])
            self.answer_question(cid, "A")
            self.assertIn("REQ-EARS-002", self.active_ids(cid), "A dropped the rule the new answer does not revise")
            self.assertEqual(self.superseded_ids(cid), [])

    def test_an_identical_reanswer_asks_nothing(self) -> None:
        with workdir():
            cid = self.start()
            res = self.answer(cid, self.two.replace(". ", ".  "))
            self.assertNotIn("coverage_questions", res)
            self.assertEqual(coverage_gaps(P, cid), [])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002"])

    def test_a_removed_row_asks_about_the_rule_it_does_not_name(self) -> None:
        """Re-pinned (0.52.0 release review I-2, owner rule): the REMOVED row quotes the first rule only. The second one is
        not named, so it is not retired in silence: the question asks about it and nothing is superseded."""
        with workdir():
            cid = self.start()
            res = self.reply(cid, self.one, delta="REMOVED")
            self.assertEqual(res["superseded_rows"], [])
            self.assertEqual(len(res.get("coverage_questions", [])), 1)
            row = self.question_row(cid)
            self.assertIn("REQ-EARS-002", row["description"])
            self.assertNotIn("REQ-EARS-001", row["description"], "the rule the REMOVED row quotes was asked about")

    def test_an_input_that_names_every_rule_removed_applies_without_asking(self) -> None:
        """Release review I-2: a prose `Delta: REMOVED` answer that names both rules by id retires them without asking."""
        with workdir():
            cid = self.start()
            res = self.reply(cid, "REQ-EARS-001 and REQ-EARS-002 no longer apply to this change.", delta="REMOVED")
            self.assertEqual(coverage_gaps(P, cid), [])
            self.assertEqual(res["superseded_rows"], ["REQ-EARS-001", "REQ-EARS-002"])

    prose = "Purchasing will define how the incomplete registrations are handled after the next workshop."

    def test_an_answer_with_no_row_at_all_opens_the_question_and_supersedes_nothing(self) -> None:
        with workdir():
            cid = self.start()
            res = self.answer(cid, self.prose)
            self.assertEqual(res["superseded_rows"], [], "zero rows is also less than was decided: it must ask")
            self.assertEqual(len(res["coverage_questions"]), 1)
            self.assertEqual(self.superseded_ids(cid), [])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002"])
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["OPEN"])

    def test_with_no_row_a_supersedes_every_old_row_and_b_keeps_them(self) -> None:
        with workdir():
            cid = self.start()
            self.answer(cid, self.prose)
            self.answer_question(cid, "A")
            self.assertEqual(self.superseded_ids(cid), ["REQ-EARS-001", "REQ-EARS-002"])
            self.assertEqual(self.active_ids(cid), [])
            self.answer_question_again(cid, "B")
            self.assertEqual(self.superseded_ids(cid), [])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002"])

    def test_with_no_row_a_removed_input_that_names_no_rule_asks(self) -> None:
        """Re-pinned (0.52.0 release review I-2, owner rule): `Delta: REMOVED` on prose that names no rule is no explicit
        retirement: it asks like any prose re-answer and supersedes nothing."""
        with workdir():
            cid = self.start()
            res = self.reply(cid, self.prose, delta="REMOVED")
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["OPEN"])
            self.assertEqual(res["superseded_rows"], [])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002"])

    def test_next_of_the_change_names_the_question_and_it_does_not_block(self) -> None:
        with workdir():
            cid = self.start()
            ok("sources", P, "--change", cid, "--no-baseline", "--reason", "nothing built to read")
            before = ok("next", P, "--change", cid).json
            self.assertNotEqual(before["key"], "coverage_question")
            self.answer(cid, self.one)
            # 0.58.0 (SC-05): the fixture's `## Objective`/`## Users` sections now count, so no lens gap of the change
            # blocks; one blocking question is injected to pin the order.
            self.no_blocking_left(cid, blocking=1)
            self.assertEqual(ok("next", P, "--change", cid).json["key"], "lenses", "a blocking question still comes first")
            self.no_blocking_left(cid)
            step = ok("next", P, "--change", cid).json
            self.assertEqual(step["key"], "coverage_question")
            gap_id = coverage_gaps(P, cid)[0][0]
            self.assertIn(gap_id, step["text"])
            self.assertIn(f"--change {cid}", step["command"])
            self.assertNotEqual(ok("validate", P, "--change", cid).json.get("verdict"), "BLOCKED")
            self.answer_question(cid, "B")
            self.assertNotEqual(ok("next", P, "--change", cid).json["key"], "coverage_question")

    def test_an_open_question_is_a_warning_of_the_verdict_never_a_build_blocker(self) -> None:
        from sentinel.changes import deferred_gaps, set_gap_impact
        from sentinel.readiness_verdict import build_change_verdict

        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            gap_id = coverage_gaps(P, cid)[0][0]
            mine = [d for d in deferred_gaps(P, cid) if d["id"] == gap_id]
            self.assertEqual([d["impact"] for d in mine], ["operativo"], "an open coverage question must not hold back the build")
            found = build_change_verdict(P, cid)
            self.assertFalse(any(gap_id in b for b in found["blockers"]), found["blockers"])
            self.assertTrue(any(gap_id in w for w in found["warnings"]), found["warnings"])
            set_gap_impact(P, cid, gap_id, "construccion", "the BA decides it does stop the build")  # the BA can still class it
            self.assertTrue(any(gap_id in b for b in build_change_verdict(P, cid)["blockers"]))

    def test_the_question_is_not_a_decision_of_the_change(self) -> None:
        from sentinel.decision_memory import closed_decisions

        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            self.answer_question(cid, "B")
            self.assertEqual([d["id"] for d in closed_decisions(P, cid) if d["id"].startswith("GAP-COV-")], [])


class TestChangeCoverageMore(_ChangeMore, unittest.TestCase):
    """English change."""

    swapped = ("When an analyst saves an incomplete registration, the system shall keep the data entered. "
               "When an analyst deletes an incomplete registration, the system shall ask for confirmation.")


class TestChangeCoverageMoreEs(_ChangeMore, unittest.TestCase):
    """Spanish change."""

    language = "es"
    two = ("Cuando el comprador guarda el alta incompleta, el sistema debe conservar los datos cargados. "
           "Cuando el comprador abre la lista de pendientes, el sistema debe listar sus altas incompletas.")
    one = "Cuando el comprador guarda el alta incompleta, el sistema debe conservar los datos cargados y la fecha de guardado."
    reworded = ("Cuando el comprador guarda el alta incompleta, el sistema debe conservar los datos ingresados. "
                "Cuando el comprador abre la lista de pendientes, el sistema debe mostrar sus altas incompletas.")
    surface = "Tabla de proveedores"
    swapped = ("Cuando el comprador guarda el alta incompleta, el sistema debe conservar los datos cargados. "
               "Cuando el comprador borra un alta incompleta, el sistema debe pedir confirmación.")


class ChangeSinkUnit(unittest.TestCase):
    def test_the_choice_never_replaces_a_row_with_itself_in_the_sink(self) -> None:
        old = [{"id": "REQ-EARS-001", "statement": "the system shall keep the data entered"},
               {"id": "REQ-EARS-002", "statement": "the system shall list the pending registrations"}]
        new = [{"id": "REQ-EARS-001", "statement": "the system shall keep the data entered"}]
        entry = {"kind": KIND_CHANGE_RULES, "key": "GAP-ACCEPTANCE", "old": old, "new": new, "status": "open", "option": "",
                 "replaces": {}, "kept": []}
        self.assertEqual(choose(entry, "A")["kept"], ["REQ-EARS-002"])
        self.assertEqual(choose(entry, "B")["replaces"], {})


if __name__ == "__main__":
    unittest.main()
