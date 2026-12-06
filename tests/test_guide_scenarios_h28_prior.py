"""IMP-450 (H28 2c, H28-20): an answer that overrides an earlier decision with FEWER rules asks "replace or complement?".

H29-05 (0.52.0, owner rule 5): any answer that differs from the earlier decision asks (the same count or more too); only
an answer identical to the earlier decision's rules asks nothing or makes an open question moot.

Jose's rule (P4, 2026-12-04): a question of a change already decided by an earlier decision ("Already decided in ...",
IMP-410) and answered with fewer rules than that decision opens the change's coverage question; with B the earlier rules
stay in the change. Today the answer only marks the earlier decision `overridden`, in silence.

"Already decided in ..." is what IMP-410 finds inside the change itself (`closed_decisions(project, change)`): the walk
decides a contradiction with two EARS rules, re-records the contradictions cross with the quotes in the other order (the new
question is born PRE_DECIDED, pointing at the first one) and answers the new question. Everything through commands.
"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from sentinel.change_requirements import load_change_ears
from sentinel.changes import change_gaps_path
from sentinel.core.io import forget_read_snapshots
from sentinel.core.paths import workspace_path
from sentinel.prior_decisions import load_priors
from sentinel.status import change_sources
from tests.guide_paths import ROOT
from tests.inc9d_support import P, JsonBackend, coverage_gaps, ok, workdir
from tests.test_guide_scenarios_inc9d_coverage import LABELS, coverage_answer

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

FX = ROOT / "tests" / "fixtures" / "h28_2c_prior"
CROSSES = ROOT / "tests" / "fixtures" / "change_crosses"


class _PriorWalk:
    """A contradiction decided with two rules; the same contradiction read again is born PRE_DECIDED and answered again."""

    language = "en"
    request = FX / "request_en.md"
    scope = FX / "scope_en.md"
    first_cross = FX / "contradiction_en.md"
    second_cross = FX / "contradiction_swapped_en.md"
    surface = "Approvals queue"
    two = ("When the head of Purchasing approves a registration she entered herself, the system shall reject the approval. "
           "When no other head is available, the system shall send the registration to the Purchasing management.")
    one = ("When the head of Purchasing approves a registration she entered herself, the system shall reject the approval "
           "and record the attempt.")
    two_reworded = ("When the head of Purchasing approves a registration she entered herself, the system shall reject the approval "
                    "and record the attempt. When no other head is available, the system shall send the registration to the "
                    "Purchasing management for approval.")

    def start(self) -> tuple[str, str, str]:
        """(change id, the first contradiction decided with `two`, the second one, born PRE_DECIDED)."""
        shutil.copy(self.request, "pedido.md")
        shutil.copy(self.scope, "scope.md")
        ok("init", P)
        cid = ok("ingest", P, "--source", "pedido.md", "--change").json["change_id"]
        ok("resolve-gaps", P, "--source", "scope.md", "--change", cid)
        first = self.cross(cid, self.first_cross)
        self.answer(cid, first, self.two, "A")
        second = self.cross(cid, self.second_cross)
        forget_read_snapshots()
        self.assertEqual(load_priors(workspace_path(P), cid)[second]["prior"], first, "the second question is not pre-decided")
        return cid, first, second

    def cross(self, cid: str, fixture: Path) -> str:
        pedido = change_sources(P, cid)["by_role"]["pedido"][0]
        name = f"cross-{fixture.name}"
        Path(name).write_text(fixture.read_text(encoding="utf-8").replace("F-PED", pedido), encoding="utf-8")
        opened = ok("cross", P, "--change", cid, "--kind", "contradicciones", "--claims", name).json["gaps_opened"]
        return next(g for g in opened if g.startswith("GAP-CON-"))

    def answer(self, cid: str, gap_id: str, text: str, option: str) -> dict:
        t = LABELS[self.language]
        pedido = change_sources(P, cid)["by_role"]["pedido"][0]
        surface = "Superficie" if self.language == "es" else "Surface"
        lines = [f"### {gap_id}", f"- {t['answer']}: {text}", f"- {t['option']}: {option}", f"- {t['owner']}: Head of Purchasing",
                 f"- {t['evidence']}: {pedido}:20", "- Delta: ADDED", f"- {surface}: {self.surface}", f"- {t['status']}: {t['confirmed']}"]
        Path("input").mkdir(exist_ok=True)
        name = f"input/answer-{gap_id}-{len(text)}.md"
        Path(name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return ok("resolve-gaps", P, "--source", name, "--change", cid).json

    def answer_question(self, cid: str, option: str) -> dict:
        found = [g for g, status in coverage_gaps(P, cid)]
        self.assertEqual(len(found), 1, f"expected one GAP-COV question in the change, found {found}")
        name = f"input/coverage-{option}-{len(list(Path('input').glob('coverage-*')))}.md"
        Path(name).write_text(coverage_answer(self.language, found[0], option), encoding="utf-8")
        return ok("resolve-gaps", P, "--source", name, "--change", cid).json

    def rows(self, cid: str) -> dict[str, str]:
        forget_read_snapshots()
        return {row["id"]: row["source"] for row in load_change_ears(P, cid)}

    def prior(self, cid: str, gap_id: str) -> dict:
        forget_read_snapshots()
        return load_priors(workspace_path(P), cid)[gap_id]

    def test_fewer_rules_than_the_earlier_decision_open_the_change_question(self) -> None:
        with workdir():
            cid, first, second = self.start()
            res = self.answer(cid, second, self.one, "B")
            self.assertEqual(res["prior_overridden"], [], "the earlier decision was overridden in silence")
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["OPEN"], "no GAP-COV question in the change")
            self.assertEqual(res.get("coverage_questions"), [coverage_gaps(P, cid)[0][0]], "the result does not list the question")
            self.assertFalse(self.prior(cid, second).get("overridden"))
            active = self.rows(cid)
            self.assertTrue({"REQ-EARS-001", "REQ-EARS-002"} <= set(active), "an earlier rule left the change")
            ok("sources", P, "--change", cid, "--no-baseline", "--reason", "nothing built to read")
            self.answer_blocking(cid)
            step = ok("next", P, "--change", cid).json
            gap_id = coverage_gaps(P, cid)[0][0]
            self.assertEqual(step["key"], "coverage_question", step)
            self.assertIn(gap_id, step["text"])
            row = next(r for r in self.change_gap_rows(cid) if r["id"] == gap_id)
            self.assertIn("REQ-EARS-002", row["description"], "the question does not cite the rule the answer leaves out")

    def test_answer_a_overrides_as_today(self) -> None:
        with workdir():
            cid, first, second = self.start()
            self.answer(cid, second, self.one, "B")
            res = self.answer_question(cid, "A")
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["CLOSED"])
            self.assertTrue(self.prior(cid, second).get("overridden"))
            active = self.rows(cid)
            self.assertNotIn("REQ-EARS-001", active, "the earlier rule the new answer adjusts is still active")
            self.assertIn("REQ-EARS-002", active, "the earlier rule the new answer leaves out was dropped")
            self.assertIn("REQ-EARS-003", active)
            effect = next(e for e in res["coverage"] if e["option"] == "A")
            self.assertEqual(effect["replaced"], ["REQ-EARS-001"])

    def test_answer_b_carries_the_uncovered_earlier_rule_into_the_change(self) -> None:
        with workdir():
            cid, first, second = self.start()
            self.answer(cid, second, self.one, "B")
            self.answer_question(cid, "B")
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["CLOSED"])
            entry = self.prior(cid, second)
            self.assertTrue(entry.get("complemented"))
            self.assertFalse(entry.get("overridden"))
            active = self.rows(cid)
            self.assertTrue({"REQ-EARS-001", "REQ-EARS-002", "REQ-EARS-003"} <= set(active), active)
            self.assertNotIn("--accept-prior", self.section(cid, second), "the answered question is still prefilled")

    def test_flipping_a_to_b_restores_the_earlier_rule(self) -> None:
        with workdir():
            cid, first, second = self.start()
            self.answer(cid, second, self.one, "B")
            self.answer_question(cid, "A")
            self.answer_question(cid, "B")
            self.assertIn("REQ-EARS-001", self.rows(cid), "B after A does not undo what A superseded")
            entry = self.prior(cid, second)
            self.assertTrue(entry.get("complemented") and not entry.get("overridden"))

    def test_a_later_different_answer_refreshes_the_question_and_only_the_earlier_rules_make_it_moot(self) -> None:
        """H29-05 (owner rule 5): while the question is open a newer answer that still differs (here: as many rules as the
        earlier decision, reworded) refreshes it; only an answer identical to the earlier decision's rules makes it moot."""
        with workdir():
            cid, first, second = self.start()
            self.answer(cid, second, self.one, "B")
            question = coverage_gaps(P, cid)[0][0]
            res = self.answer(cid, second, self.two_reworded, "B")
            self.assertEqual(coverage_gaps(P, cid), [(question, "OPEN")], "a different answer closed or duplicated the question")
            self.assertEqual(res["prior_overridden"], [])
            forget_read_snapshots()
            from sentinel.coverage_question import change_questions

            newest = [str(n["id"]) for n in change_questions(P, cid)[question]["new"]]
            self.assertEqual(newest, ["REQ-EARS-003", "REQ-EARS-004"], "the open question does not follow the newest answer")
            # fix round 1 (I-1): the row in gaps.md says what the stored question asks, and the result lists it
            row = next(r for r in self.change_gap_rows(cid) if r["id"] == question)
            self.assertIn("REQ-EARS-003, REQ-EARS-004", row["description"], "the gaps.md row still describes the earlier answer")
            self.assertIn(question, res.get("coverage_questions", []), "the result does not list the refreshed question")
            res = self.answer(cid, second, self.two, "B")
            self.assertEqual(coverage_gaps(P, cid), [(question, "CLOSED")])
            self.assertEqual(res["prior_overridden"], [second])

    def test_the_same_or_more_rules_ask_too(self) -> None:
        """H29-05 (owner rule 5): an answer with as many rules as the earlier decision, reworded, is not an identical repeat:
        it asks replace or complement, and the earlier decision is not overridden in silence (it was before 0.52.0)."""
        with workdir():
            cid, first, second = self.start()
            res = self.answer(cid, second, self.two_reworded, "B")
            self.assertEqual(res["prior_overridden"], [])
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["OPEN"])
            self.assertEqual(res.get("coverage_questions"), [coverage_gaps(P, cid)[0][0]])

    def test_the_earlier_answer_given_again_asks_nothing(self) -> None:
        """Control (H29-05): the earlier decision's own words change nothing and ask nothing."""
        with workdir():
            cid, first, second = self.start()
            res = self.answer(cid, second, self.two, "B")
            self.assertEqual(coverage_gaps(P, cid), [])
            self.assertEqual(res["prior_overridden"], [])

    def test_export_final_still_passes_with_the_question_open(self) -> None:
        """Control (as D-47): the open question is a warning of the verdict, never something that holds back the build."""
        from sentinel.changes import deferred_gaps
        from sentinel.readiness_verdict import build_change_verdict

        with workdir():
            cid, first, second = self.start()
            self.answer(cid, second, self.one, "B")
            found = coverage_gaps(P, cid)
            for gap_id, _status in found:
                self.assertEqual([d["impact"] for d in deferred_gaps(P, cid) if d["id"] == gap_id], ["operativo"])
                self.assertFalse(any(gap_id in b for b in build_change_verdict(P, cid)["blockers"]))

    def answer_blocking(self, cid: str) -> None:
        """The lens round is not what this walk is about: its blocking questions are answered in prose."""
        t = LABELS[self.language]
        blocking = [r["id"] for r in self.change_gap_rows(cid) if str(r["status"]).strip("`") == "OPEN"
                    and str(r["severity"]).strip("`") in ("critical", "high")]
        blocks = [chr(10).join([f"### {gap_id}", f"- {t['answer']}: The request already says it.", f"- {t['owner']}: Head of Purchasing",
                                f"- {t['evidence']}: Purchasing workshop notes, 2026-12-04", f"- {t['status']}: {t['confirmed']}", ""])
                  for gap_id in blocking]
        Path("input/blocking.md").write_text(chr(10).join(blocks), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/blocking.md", "--change", cid)

    def change_gap_rows(self, cid: str) -> list[dict]:
        from tests.inc9d_support import gap_rows

        forget_read_snapshots()
        return gap_rows(P, cid)

    def section(self, cid: str, gap_id: str) -> str:
        forget_read_snapshots()
        text = change_gaps_path(workspace_path(P), cid).read_text(encoding="utf-8")
        start = text.find(f"### {gap_id}")
        self.assertGreaterEqual(start, 0, f"no section for {gap_id}")
        end = text.find("\n### ", start + 1)
        return text[start:end if end > 0 else len(text)]


class TestPriorFewerRulesEn(_PriorWalk, unittest.TestCase):
    language = "en"


class TestPriorFewerRulesEs(_PriorWalk, unittest.TestCase):
    language = "es"
    request = CROSSES / "pedido_contradiccion.md"
    scope = FX / "scope_es.md"
    first_cross = CROSSES / "cruce_contradicciones.md"
    second_cross = FX / "contradiccion_invertida_es.md"
    surface = "Bandeja de aprobaciones"
    two = ("Cuando la jefa de Compras intenta aprobar un alta que cargó ella misma, el sistema debe rechazar la aprobación. "
           "Cuando no hay otra jefatura disponible, el sistema debe enviar el alta a la gerencia de Compras.")
    one = ("Cuando la jefa de Compras intenta aprobar un alta que cargó ella misma, el sistema debe rechazar la aprobación "
           "y registrar el intento.")
    two_reworded = ("Cuando la jefa de Compras intenta aprobar un alta que cargó ella misma, el sistema debe rechazar la aprobación "
                    "y registrar el intento. Cuando no hay otra jefatura disponible, el sistema debe enviar el alta a la gerencia "
                    "de Compras para su aprobación.")


class TestCarryCandidates(unittest.TestCase):
    """The pure choice of answer B: the uncovered earlier rules that are not already rows of the change."""

    def test_a_rule_already_in_the_change_is_not_carried_again(self) -> None:
        from sentinel.prior_decisions import carry_candidates

        uncovered = [{"id": "REQ-EARS-002", "statement": "When x, the system shall y."},
                     {"id": "GAP-CON-1#2", "statement": "When a, the system shall b."},
                     {"id": "GAP-CON-1#3", "statement": "When c,  the system shall d."}]
        active = [{"id": "REQ-EARS-002", "statement": "When x, the system shall y."},
                  {"id": "REQ-EARS-009", "statement": "when c, the system shall d."}]
        self.assertEqual([o["id"] for o in carry_candidates(uncovered, active)], ["GAP-CON-1#2"])


if __name__ == "__main__":
    unittest.main()
