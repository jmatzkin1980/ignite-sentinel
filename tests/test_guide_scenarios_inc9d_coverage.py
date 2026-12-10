"""IMP-441 (task 1, serves Tasks 9 and 9b): when a new answer covers LESS than what was decided, Sentinel asks.

Jose, 2026-11-29 (binding): a re-answer that leaves out rules opens a question `GAP-COV-...` ("does the new answer replace or
complement the earlier one?"); until it is answered nothing earlier is marked replaced and nothing is paired by position.
Answer A replaces the rules the new answer covers and keeps the ones it does not; B adds and replaces nothing. The question is
not blocking: `/next` names it (key `coverage_question`); 0.52.0 release review I-1: `/health` is DIRTY only by the question
(`coverage_question_open`), `/backlog` still runs and flags the stories of the rules it holds `blocked_by` it.

- `TestCoverageQuestion` / `TestCoverageQuestionEs`: the project, a rule answered after the first backlog (Task 9, D-43).
- `TestCoverageQuestionChange` (Task 9b, D-47): the same for a change that is answered again with fewer rows.
Fields, counts, ids and statuses only; the rows are told apart by their ids, never by paths or bytes.
"""
from __future__ import annotations

import json
import os
import shutil
import unittest
from pathlib import Path

from sentinel.change_requirements import load_change_ears
from sentinel.core.paths import workspace_path
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import (
    FX, FX9D, FX_ES, P, QUESTION_DIRTY, JsonBackend, cli, coverage_gaps, gap_rows, gap_status, ok, question_verdict, stage, workdir,
)
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

LABELS = {
    "en": {"answer": "Answer", "owner": "Owner / source", "evidence": "Evidence or reference", "status": "Decision status",
           "confirmed": "confirmed", "option": "Option"},
    "es": {"answer": "Respuesta", "owner": "Owner / fuente", "evidence": "Evidencia o referencia", "status": "Estado de decisión",
           "confirmed": "confirmado", "option": "Opción"},
}


def coverage_answer(language: str, gap_id: str, option: str | None) -> str:
    """The BA's answer to a `GAP-COV-...` question, with the option letter when given."""
    t = LABELS[language]
    lines = [f"### {gap_id}", f"- {t['answer']}: {'Replace the earlier rules' if option == 'A' else 'Keep the earlier rules and add the new one'}",
             f"- {t['owner']}: Head of Purchasing", f"- {t['evidence']}: Purchasing workshop notes, 2026-11-29"]
    if option:
        lines.append(f"- {t['option']}: {option}")
    lines.append(f"- {t['status']}: {t['confirmed']}")
    return "\n".join(lines) + "\n"


class _ProjectCoverage:
    """The rule answered after the first backlog, then answered again with fewer rules; es and en subclasses fill the fixtures."""

    language = "en"
    request: tuple[str, Path] = ("request_alta_en.md", FX)
    first_answers = FX9D / "coverage_answers_en.md"        # two rules
    one_rule = FX9D / "coverage_one_rule_en.md"            # one rule, the first one adjusted
    same_count = ("When an analyst submits a supplier registration above the approval threshold, the system shall send it to the "
                  "approvals queue of the Compliance reviewer. When the Head of Purchasing rejects a registration, the system shall "
                  "return it to the analyst with the reason.")

    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage([cls.request[0]], cls.request[1])
        shutil.copy(cls.first_answers, "input/answers.md")
        shutil.copy(cls.one_rule, "input/one-rule.md")
        ok("init", P)
        ok("ingest", P, "--source", f"input/{cls.request[0]}")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("resolve-gaps", P, "--source", "input/answers.md")
        ok("specs", P)
        ok("backlog", P)

    # --- helpers -----------------------------------------------------------------------------------------------------
    @property
    def ws(self) -> Path:
        return workspace_path(P)

    def regenerate(self) -> dict:
        ok("specs", P)
        return ok("backlog", P).json

    def reanswer(self, source: str = "input/one-rule.md") -> dict:
        ok("resolve-gaps", P, "--source", source)
        return self.regenerate()

    def unit_text(self, number: int) -> str:
        return (layout.artifact_path(self.ws, "units_dir", name=f"SPEC-U-{number:03d}.md")).read_text(encoding="utf-8")

    def replaced_units(self) -> list[str]:
        return sorted(path.stem for path in (layout.artifact_path(self.ws, "units_dir")).glob("SPEC-U-*.md")
                      if "replaced_by:" in path.read_text(encoding="utf-8"))

    def unit_count(self) -> int:
        return len(list((layout.artifact_path(self.ws, "units_dir")).glob("SPEC-U-*.md")))

    def statuses(self) -> dict[str, str]:
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        return {story: item.get("status") for story, item in state.get("story_lifecycle", {}).items() if isinstance(item, dict)}

    def question_id(self) -> str:
        found = coverage_gaps()
        self.assertEqual(len(found), 1, f"expected one GAP-COV question, found {found}")
        return found[0][0]

    def answer_question(self, option: str | None) -> None:
        gap_id = self.question_id()
        Path("input/coverage-answer.md").write_text(coverage_answer(self.language, gap_id, option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/coverage-answer.md")
        self.regenerate()

    # --- the scenarios -----------------------------------------------------------------------------------------------
    def test_fewer_rules_after_the_backlog_open_a_question_and_mark_nothing(self) -> None:
        backlog = self.reanswer()
        self.assertEqual([status for _, status in coverage_gaps()], ["OPEN"], "no GAP-COV question was opened")
        self.assertEqual(self.replaced_units(), [], "an earlier rule was marked replaced before anybody answered")
        self.assertEqual(backlog.get("replaced_stories", {}), {})
        self.assertNotIn("Stale", set(self.statuses().values()))
        self.assertFalse((layout.artifact_path(self.ws, "ac_deltas")).exists())

    def test_the_question_says_what_the_new_answer_leaves_out(self) -> None:
        self.reanswer()
        gap_id = self.question_id()
        row = next(r for r in gap_rows() if r["id"] == gap_id)
        text = json.dumps(row, ensure_ascii=False)
        self.assertIn("REQ-EARS-002", text, "the rule the new answer does not cover is not named")
        self.assertTrue("(A)" in text and "(B)" in text, "the question does not offer both ways out")

    def test_the_question_does_not_block_and_next_names_it(self) -> None:
        self.reanswer()
        self.assertEqual(ok("next", P).json["key"], "coverage_question")
        self.assertEqual(question_verdict(), QUESTION_DIRTY)  # release review I-1: the open question holds rules

    def test_answer_a_replaces_the_covered_rule_and_keeps_the_other(self) -> None:
        self.reanswer()
        self.answer_question("A")
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED"])
        self.assertIn("replaced_by: SPEC-U-003", self.unit_text(1), "the rule the new answer adjusts is not replaced")
        self.assertNotIn("replaced_by:", self.unit_text(2), "the rule the new answer leaves out was replaced")

    def test_answer_b_adds_the_new_rule_and_replaces_nothing(self) -> None:
        self.reanswer()
        self.answer_question("B")
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED"])
        self.assertEqual(self.replaced_units(), [])
        self.assertEqual(self.unit_count(), 3, "the new rule is not added next to the two earlier ones")

    def test_an_answer_without_a_letter_stays_answered_and_changes_nothing(self) -> None:
        self.reanswer()
        self.answer_question(None)
        self.assertEqual([status for _, status in coverage_gaps()], ["ANSWERED"])
        self.assertEqual(self.replaced_units(), [])

    def test_the_same_number_of_rules_asks_and_answer_a_replaces_by_text(self) -> None:
        """H29-02 (0.52.0, SC-02): two rules answered again by two rules (one adjusted) no longer replace position by position
        with nothing asked (the 0.43.0 control this test pinned): the question opens, and answer A replaces by text."""
        t = LABELS[self.language]
        text = (f"### GAP-ACCEPTANCE\n- {t['answer']}: {self.same_count}\n- {t['owner']}: Head of Purchasing\n"
                f"- {t['evidence']}: board note 2026-11-27\n- {t['status']}: {t['confirmed']}\n")
        Path("input/two-rules.md").write_text(text, encoding="utf-8")
        backlog = self.reanswer("input/two-rules.md")
        self.assertEqual([status for _, status in coverage_gaps()], ["OPEN"])
        self.assertEqual(self.replaced_units(), [], "a same-count re-answer was paired by position")
        self.assertEqual(backlog.get("replaced_stories", {}), {})
        self.answer_question("A")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001", "SPEC-U-002"])


class TestCoverageQuestion(_ProjectCoverage, SnapshotWorkspaceCase):
    """English workspace."""


class TestCoverageQuestionEs(_ProjectCoverage, SnapshotWorkspaceCase):
    """Spanish workspace: the same scenario, the same question."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)
    first_answers = FX9D / "coverage_answers_es.md"
    one_rule = FX9D / "coverage_one_rule_es.md"
    same_count = ("Cuando un analista envía un alta de proveedor por encima del umbral de aprobación, el sistema deberá enviarla a la "
                  "bandeja de aprobaciones del revisor de Cumplimiento. Cuando la Jefa de Compras rechaza un alta, el sistema deberá "
                  "devolverla al analista con el motivo.")


class _ChangeCoverage:
    """A change answered with two rules and then again with fewer: the change's own question, nothing superseded in silence."""

    language = "en"
    two = ("When an analyst saves an incomplete registration, the system shall keep the data entered. "
           "When an analyst opens the pending list, the system shall list the incomplete registrations.")
    one = "When an analyst saves an incomplete registration, the system shall keep the data entered and the date it was saved."
    reworded = ("When an analyst saves an incomplete registration, the system shall keep the data typed. "
                "When an analyst opens the pending list, the system shall show the incomplete registrations.")
    surface = "Approvals queue"
    surface_label = "Superficie"

    def start(self) -> str:
        if self.language == "en":
            stage(["change_modify_request_en.md", "change_modify_scope_en.md"])
            request, scope = "input/change_modify_request_en.md", "input/change_modify_scope_en.md"
        else:
            from tests.guide_paths import ROOT
            from tests.test_change_flow import SCOPE_ANSWER

            shutil.copy(ROOT / "tests" / "fixtures" / "change_borrador.md", "pedido.md")
            Path("scope.md").write_text(SCOPE_ANSWER, encoding="utf-8")
            request, scope = "pedido.md", "scope.md"
        ok("init", P)
        cid = ok("ingest", P, "--source", request, "--change").json["change_id"]
        ok("resolve-gaps", P, "--source", scope, "--change", cid)
        self.answer(cid, self.two)
        return cid

    def answer(self, cid: str, text: str) -> dict:
        t = LABELS[self.language]
        lines = ["### GAP-ACCEPTANCE", f"- {t['answer']}: {text}", f"- {t['owner']}: Head of Purchasing",
                 f"- {t['evidence']}: Purchasing workshop notes, 2026-11-25", "- Delta: ADDED", f"- {self.surface_label}: {self.surface}",
                 f"- {t['status']}: {t['confirmed']}"]
        Path("input").mkdir(exist_ok=True)
        name = f"input/acc-{len(text)}.md"
        Path(name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return ok("resolve-gaps", P, "--source", name, "--change", cid).json

    def active_ids(self, cid: str) -> list[str]:
        return [row["id"] for row in load_change_ears(P, cid)]

    def answer_question(self, cid: str, option: str | None) -> None:
        found = coverage_gaps(P, cid)
        self.assertEqual(len(found), 1, f"expected one GAP-COV question in the change, found {found}")
        gap_id = found[0][0]
        name = "input/coverage-answer.md"
        Path(name).write_text(coverage_answer(self.language, gap_id, option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", name, "--change", cid)

    def test_an_answer_with_fewer_rows_opens_the_change_question_and_supersedes_nothing(self) -> None:
        with workdir():
            cid = self.start()
            res = self.answer(cid, self.one)
            self.assertEqual(res["superseded_rows"], [], "the earlier rows were superseded in silence")
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["OPEN"], "no GAP-COV question in the change")
            self.assertTrue({"REQ-EARS-001", "REQ-EARS-002"} <= set(self.active_ids(cid)))

    def test_answer_a_supersedes_the_covered_row_and_keeps_the_other(self) -> None:
        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            self.answer_question(cid, "A")
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["CLOSED"])
            active = self.active_ids(cid)
            self.assertNotIn("REQ-EARS-001", active, "the row the new answer adjusts is still active")
            self.assertIn("REQ-EARS-002", active, "the row the new answer leaves out was superseded")

    def test_answer_b_adds_the_new_row_and_supersedes_nothing(self) -> None:
        with workdir():
            cid = self.start()
            self.answer(cid, self.one)
            self.answer_question(cid, "B")
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["CLOSED"])
            active = self.active_ids(cid)
            self.assertTrue({"REQ-EARS-001", "REQ-EARS-002"} <= set(active))
            self.assertEqual(len(active), 3, "the new row is not added next to the two earlier ones")

    def test_the_same_number_of_rows_asks_and_answer_a_replaces_by_text(self) -> None:
        """0.52.0 final review I-2 (owner rule 1): two rows answered again by two reworded rows no longer supersede position by
        position with nothing asked (the 0.43.0 control this test pinned): the question opens, and answer A replaces by text."""
        with workdir():
            cid = self.start()
            res = self.answer(cid, self.reworded)
            self.assertEqual(res["superseded_rows"], [], "a same-count re-answer was paired by count")
            self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["OPEN"])
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-001", "REQ-EARS-002", "REQ-EARS-003", "REQ-EARS-004"])
            self.answer_question(cid, "A")
            self.assertEqual(self.active_ids(cid), ["REQ-EARS-003", "REQ-EARS-004"])


class TestCoverageQuestionChange(_ChangeCoverage, unittest.TestCase):
    """English change."""


class TestCoverageQuestionChangeEs(_ChangeCoverage, unittest.TestCase):
    """Spanish change."""

    language = "es"
    two = ("Cuando el comprador guarda el alta incompleta, el sistema debe conservar los datos cargados. "
           "Cuando el comprador abre la lista de pendientes, el sistema debe listar sus altas incompletas.")
    one = "Cuando el comprador guarda el alta incompleta, el sistema debe conservar los datos cargados y la fecha de guardado."
    reworded = ("Cuando el comprador guarda el alta incompleta, el sistema debe conservar los datos ingresados. "
                "Cuando el comprador abre la lista de pendientes, el sistema debe mostrar sus altas incompletas.")
    surface = "Tabla de proveedores"


if __name__ == "__main__":
    unittest.main()
