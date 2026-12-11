"""IMP-450 (0.49.0): the fix round of the final review of H28 2b + 2c, every finding walked by real commands.

Jose's rule (binding): new input that covers LESS than what was decided asks "replace or complement?"; nothing is inferred,
nothing is paired by position, and a decided rule is never duplicated or dropped in silence. Each class below is the walk
that reproduced one finding of the review (it failed before the fix):

- C-1: `/ingest --replace` keeps the decided rules, so re-applying the saved answers (what the result tells the BA to do)
  wrote them again under new ids and the next `/backlog` staled every story. An answer identical to the rules in force now
  changes nothing; the result names only the gaps the replace really reopened (M-3: `answered_gaps_reopened` counts them).
- C-2: a prose minute about a gap whose rules question is open turned the client's pending rule into a draft that A or B
  retired without the question naming it. The open question now keeps asking about what it named.
- I-1: a prose re-answer and `/sources --superseded-by` opened two questions about the same rule. Both orders ask one.
- I-2 (P4: "ya decidida por un cambio anterior o por el proyecto"): a change's rule question that the project or an
  earlier change decided with EARS rules, answered with fewer rules that revise them, asks. H29-05 (0.52.0): any answer
  that differs asks, with no text link (a rule about something else too); only the same statements ask nothing.
- M-1: `--replace` asks before the first backlog too (the safe direction); the guide and MCP text say so.
- M-2: an omission question closes as no longer needed when the element comes back or the gap is answered again with
  rules that cover it.
- M-4: a Spanish project's spec units are written in Spanish.
Fields, counts, ids and statuses only.
"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

from sentinel.core.io import forget_read_snapshots
from sentinel.core.paths import workspace_path
from sentinel.coverage_question import explicit_replacements, questions
from sentinel.status import change_sources
from tests.guide_paths import ROOT
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX, FX9D, FX_ES, P, JsonBackend, coverage_gaps, gap_rows, gap_status, ok, workdir
from tests.test_guide_scenarios_inc9d_coverage import LABELS, _ProjectCoverage, coverage_answer
from sentinel.core import layout

FX2B = ROOT / "tests" / "fixtures" / "h28_2b"
FX2C = ROOT / "tests" / "fixtures" / "h28_2c"
FXS = ROOT / "tests" / "fixtures" / "h28_2b_sources"
FXP = ROOT / "tests" / "fixtures" / "h28_2c_prior"

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def _ears_ids() -> list[str]:
    text = (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")
    return [line.split("|")[1].strip() for line in text.splitlines() if line.startswith("| REQ-EARS-")]


def _statuses() -> dict[str, str]:
    state = json.loads((workspace_path(P) / layout.rel("state")).read_text(encoding="utf-8"))
    return {story: item.get("status") for story, item in state.get("story_lifecycle", {}).items() if isinstance(item, dict)}


def _answer(language: str, gap_id: str, option: str, name: str) -> None:
    Path(name).write_text(coverage_answer(language, gap_id, option), encoding="utf-8")
    ok("resolve-gaps", P, "--source", name)


# --- C-1, M-2, M-3: replace and re-apply, with no question holding rows back -----------------------------------------------


class _ReplacePlain:
    """v1 (with its approval workflow) answered with two rules (REQ-EARS-001, 002) before the first backlog; nothing open."""

    language = "en"
    v1, v2 = FX2B / "request_alta_v1_en.md", FX2B / "request_alta_v2_en.md"
    answers = FX9D / "coverage_answers_en.md"
    covering = _ProjectCoverage.same_count  # two rules: the first one adjusted, the second one repeated

    @classmethod
    def build_workspace(cls) -> None:
        Path("input").mkdir()
        shutil.copy(cls.v1, "input/v1.md")
        shutil.copy(cls.v2, "input/v2.md")
        shutil.copy(cls.answers, "input/answers.md")
        ok("init", P)
        ok("ingest", P, "--source", "input/v1.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("resolve-gaps", P, "--source", "input/answers.md")
        ok("specs", P)
        ok("backlog", P)

    def replace(self, name: str) -> dict:
        return ok("ingest", P, "--source", f"input/{name}.md", "--replace").json["replaced"]

    def test_reapplying_the_same_saved_answer_changes_nothing(self) -> None:
        """C-1: no new REQ-EARS id, no story replaced or staled (the review's walk, without an open GAP-COV)."""
        ids = _ears_ids()
        replaced = self.replace("v1")
        self.assertEqual(replaced["rules_carried"], ["REQ-EARS-001", "REQ-EARS-002"])
        for saved in replaced["saved_answers"]:
            ok("resolve-gaps", P, "--source", saved)
        ok("specs", P)
        backlog = ok("backlog", P).json
        self.assertEqual(_ears_ids(), ids, "re-applying the saved answer wrote the decided rules again")
        self.assertEqual(backlog.get("replaced_stories") or {}, {})
        self.assertNotIn("Stale", set(_statuses().values()))

    def test_the_result_names_only_the_gaps_it_reopened(self) -> None:
        """M-3 and C-1 (b): the gap whose rules are kept stays closed and is not counted nor pointed at."""
        replaced = self.replace("v1")
        self.assertIn("GAP-USERS", replaced["gaps_reopened"])
        self.assertNotIn("GAP-ACCEPTANCE", replaced["gaps_reopened"])
        self.assertEqual(replaced["answered_gaps_reopened"], len(replaced["gaps_reopened"]))
        self.assertIn("GAP-USERS", replaced["next_step"])
        self.assertEqual(gap_status("GAP-ACCEPTANCE"), "CLOSED")

    def test_the_question_closes_when_the_element_comes_back(self) -> None:
        """M-2: v2 leaves the approval workflow out (question), v1 has it again (released), v2 again asks again."""
        question = self.replace("v2")["questions_opened"]
        self.assertEqual(len(question), 1)
        back = self.replace("v1")
        self.assertEqual(back["questions_released"], question)
        self.assertEqual(gap_status(question[0]), "CLOSED")
        self.assertIn("REQ-EARS-001", back["rules_carried"])
        self.assertNotEqual(ok("next", P).json["key"], "coverage_question")
        self.assertEqual(self.replace("v2")["questions_opened"], question, "the element left out again was not asked about")
        self.assertEqual(gap_status(question[0]), "OPEN")

    def test_a_reanswer_with_rules_covering_the_omission_closes_it(self) -> None:
        """M-2: the gap answered again with rules that repeat or adjust every rule the question named."""
        question = self.replace("v2")["questions_opened"][0]
        t = LABELS[self.language]
        Path("input/covering.md").write_text("\n".join([
            "### GAP-ACCEPTANCE", f"- {t['answer']}: {self.covering}", f"- {t['owner']}: Head of Purchasing",
            f"- {t['evidence']}: workshop", f"- {t['status']}: {t['confirmed']}", ""]), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/covering.md")
        self.assertEqual(gap_status(question), "CLOSED")
        forget_read_snapshots()
        self.assertEqual(questions(P)[question]["status"], "moot")


class TestReplacePlain(_ReplacePlain, SnapshotWorkspaceCase):
    """English workspace."""


class TestReplacePlainEs(_ReplacePlain, SnapshotWorkspaceCase):
    """Spanish workspace."""

    language = "es"
    v1, v2 = FX2B / "request_alta_v1_es.md", FX2B / "request_alta_v2_es.md"
    answers = FX9D / "coverage_answers_es.md"
    covering = ("Cuando un analista envía un alta de proveedor por encima del umbral de aprobación, el sistema deberá enviarla a la "
                "bandeja de aprobaciones del revisor de Cumplimiento. Cuando la Jefa de Compras rechaza un alta, el sistema deberá "
                "devolverla al analista con el motivo.")

    def test_spec_units_are_written_in_spanish(self) -> None:
        """M-4: the project's units take the project language (a change's already did)."""
        text = next((layout.artifact_path(workspace_path(P), "units_dir")).glob("SPEC-U-*.md")).read_text(encoding="utf-8")
        self.assertIn("## Requisito normalizado", text)
        self.assertNotIn("## Normalized Requirement", text)


class TestReplaceBeforeTheFirstBacklog(unittest.TestCase):
    """M-1: before the first backlog `--replace` asks as well (the guide and MCP text say so)."""

    def test_replace_before_the_first_backlog_asks(self) -> None:
        with workdir():
            Path("input").mkdir()
            shutil.copy(FX2B / "request_alta_v1_en.md", "input/v1.md")
            shutil.copy(FX2B / "request_alta_v2_en.md", "input/v2.md")
            shutil.copy(FX9D / "coverage_answers_en.md", "input/answers.md")
            ok("init", P)
            ok("ingest", P, "--source", "input/v1.md")
            ok("resolve-gaps", P, "--source", "input/answers.md")
            opened = ok("ingest", P, "--source", "input/v2.md", "--replace").json["replaced"]["questions_opened"]
            self.assertEqual([status for gap, status in coverage_gaps() if gap in opened], ["OPEN"])


# --- C-2: a prose minute while the rules question is open ----------------------------------------------------------------


class _ProseWithOpenQuestion:
    """Two rules in force (001, 002), an open GAP-COV holding the client's newer one-rule answer (003)."""

    language = "en"
    request = _ProjectCoverage.request
    first_answers = _ProjectCoverage.first_answers
    one_rule = _ProjectCoverage.one_rule

    @classmethod
    def build_workspace(cls) -> None:
        _ProjectCoverage.build_workspace.__func__(cls)
        shutil.copy(FX2C / f"minutes_prose_{cls.language}.md", "input/minutes.md")
        ok("resolve-gaps", P, "--source", "input/one-rule.md")
        ok("sync", P, "--source", "input/minutes.md", "--kind", "meetings")

    def question(self) -> str:
        found = [gap for gap, status in coverage_gaps() if status == "OPEN"]
        self.assertEqual(len(found), 1, f"expected one open question, found {coverage_gaps()}")
        return found[0]

    def test_the_minute_does_not_drop_the_pending_rule(self) -> None:
        gap_id = self.question()
        row = next(r for r in gap_rows() if r["id"] == gap_id)
        self.assertIn("REQ-EARS-003", row["evidence_mention"], "the question no longer names the client's pending rule")
        self.assertEqual([i["id"] for i in questions(P)[gap_id]["new"]], ["REQ-EARS-003"])

    def test_answer_b_keeps_the_pending_rule(self) -> None:
        _answer(self.language, self.question(), "B", "input/b.md")
        self.assertNotIn("REQ-EARS-003", explicit_replacements(P), "answer B retired the client's pending rule")

    def test_answer_a_retires_only_what_the_question_names(self) -> None:
        _answer(self.language, self.question(), "A", "input/a.md")
        replaced = explicit_replacements(P)
        self.assertNotIn("REQ-EARS-003", replaced, "answer A retired the rule it was meant to put in force")
        self.assertNotIn("REQ-EARS-002", replaced, "answer A retired a rule the new answer does not cover")


class TestProseWithOpenQuestion(_ProseWithOpenQuestion, SnapshotWorkspaceCase):
    """English workspace."""


class TestProseWithOpenQuestionEs(_ProseWithOpenQuestion, SnapshotWorkspaceCase):
    """Spanish workspace."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)
    first_answers = FX9D / "coverage_answers_es.md"
    one_rule = FX9D / "coverage_one_rule_es.md"


# --- I-1: prose re-answer and a new version of the source, in both orders --------------------------------------------------


class _ProseAndSuperseded:
    """answers v1 synced (GAP-BUSINESS-RULES with one rule) before the first backlog."""

    language = "en"
    request = ("request_alta_en.md", FX)

    @classmethod
    def build_workspace(cls) -> None:
        Path("input").mkdir()
        shutil.copy(cls.request[1] / cls.request[0], "input/request.md")
        for name in ("answers_v1", "answers_v2_prose"):
            shutil.copy(FXS / f"{name}_{cls.language}.md", f"input/{name}.md")
        shutil.copy(FX2C / f"minutes_prose_{cls.language}.md", "input/minutes.md")
        ok("init", P)
        ok("ingest", P, "--source", "input/request.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("sync", P, "--source", "input/answers_v1.md", "--kind", "answers")
        ok("specs", P)
        ok("backlog", P)

    @staticmethod
    def source_of(name: str) -> str:
        return next(str(r["id"]) for r in ok("sources", P).json["registry"] if any(p.endswith(name) for p in r["paths"]))

    def supersede(self, new: str) -> dict:
        return ok("sources", P, "--id", self.source_of("answers_v1.md"), "--superseded-by", self.source_of(new),
                  "--reason", "version 2").json

    def open_about(self, gap: str) -> list[str]:
        forget_read_snapshots()
        return sorted(i for i, e in questions(P).items() if e.get("status") == "open" and e.get("key") == gap)

    def test_prose_first_then_the_new_version_asks_once(self) -> None:
        ok("sync", P, "--source", "input/answers_v2_prose.md", "--kind", "answers")
        first = self.open_about("GAP-BUSINESS-RULES")
        self.assertEqual(len(first), 1)
        self.supersede("answers_v2_prose.md")
        self.assertEqual(self.open_about("GAP-BUSINESS-RULES"), first, "a second question about the same rule was opened")

    def test_the_new_version_first_then_prose_asks_once(self) -> None:
        ok("sync", P, "--source", "input/minutes.md", "--kind", "meetings")  # answers GAP-ACCEPTANCE only: the new version of v1 leaves the rule out
        self.supersede("minutes.md")
        first = self.open_about("GAP-BUSINESS-RULES")
        self.assertEqual(len(first), 1)
        ok("sync", P, "--source", "input/answers_v2_prose.md", "--kind", "answers")
        self.assertEqual(self.open_about("GAP-BUSINESS-RULES"), first, "a second question about the same rule was opened")


class TestProseAndSuperseded(_ProseAndSuperseded, SnapshotWorkspaceCase):
    """English workspace."""


class TestProseAndSupersededEs(_ProseAndSuperseded, SnapshotWorkspaceCase):
    """Spanish workspace."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)


# --- I-2: "Already decided in" the project or an earlier change ------------------------------------------------------------


class _EarlierScopes:
    """P4: a change's GAP-ACCEPTANCE already decided with two EARS rules elsewhere, answered in the change with one rule."""

    language = "en"
    request = ("request_alta_en.md", FX)
    project_answers = FX9D / "coverage_answers_en.md"
    pedido = FXP / "request_en.md"
    scope = FXP / "scope_en.md"
    surface = "Approvals queue"
    two = ("When an analyst submits a supplier registration above the approval threshold, the system shall send it to the "
           "approvals queue of the Head of Purchasing. When the Head of Purchasing rejects a registration, the system shall "
           "return it to the analyst with the reason.")
    one = ("When an analyst submits a supplier registration above the approval threshold, the system shall send it to the "
           "approvals queue of the Head of Purchasing and notify the analyst.")
    other = "When a buyer saves an incomplete registration, the system shall keep the data entered."

    def open_change(self, name: str) -> str:
        cid = ok("ingest", P, "--source", name, "--change").json["change_id"]
        ok("resolve-gaps", P, "--source", "scope.md", "--change", cid)
        return cid

    def answer(self, cid: str, text: str, name: str) -> dict:
        t = LABELS[self.language]
        pedido = change_sources(P, cid)["by_role"]["pedido"][0]
        surface = "Superficie" if self.language == "es" else "Surface"
        Path(name).write_text("\n".join([
            "### GAP-ACCEPTANCE", f"- {t['answer']}: {text}", f"- {t['owner']}: Head of Purchasing", f"- {t['evidence']}: {pedido}:20",
            "- Delta: ADDED", f"- {surface}: {self.surface}", f"- {t['status']}: {t['confirmed']}", ""]), encoding="utf-8")
        return ok("resolve-gaps", P, "--source", name, "--change", cid).json

    def assert_asks(self, cid: str, scope: str) -> None:
        res = self.answer(cid, self.one, "input/one.md")
        self.assertEqual(res["prior_overridden"], [], "the earlier decision was overridden in silence")
        self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["OPEN"])
        self.assertEqual(res.get("coverage_questions"), [coverage_gaps(P, cid)[0][0]])
        forget_read_snapshots()
        from sentinel.prior_decisions import load_priors

        self.assertEqual(load_priors(workspace_path(P), cid)["GAP-ACCEPTANCE"]["scope"], scope, "the earlier decision is not recorded")

    def assert_asks_without_a_text_link(self, cid: str) -> None:
        """H29-05 (owner rule 5): the same question already decided is enough; no rule of the answer has to repeat or adjust
        an earlier one (prose has no text to link). Before 0.52.0 a rule that matched no earlier one by text asked nothing."""
        res = self.answer(cid, self.other, "input/other.md")
        self.assertEqual([status for _, status in coverage_gaps(P, cid)], ["OPEN"], "the project's decision was overridden in silence")
        self.assertEqual(res["prior_overridden"], [])
        forget_read_snapshots()
        from sentinel.prior_decisions import load_priors

        self.assertEqual(load_priors(workspace_path(P), cid)["GAP-ACCEPTANCE"]["scope"], "project")

    def assert_quiet(self, cid: str) -> None:
        """Control: the project's own statements given again ask nothing."""
        res = self.answer(cid, self.two, "input/same.md")
        self.assertEqual(coverage_gaps(P, cid), [], "an identical answer asked")
        self.assertEqual(res["prior_overridden"], [])

    def stage(self) -> None:
        Path("input").mkdir()
        shutil.copy(self.pedido, "pedido.md")
        shutil.copy(self.scope, "scope.md")

    def test_a_project_decision_then_a_change_with_fewer_rules_asks(self) -> None:
        with workdir():
            self.stage()
            shutil.copy(self.request[1] / self.request[0], "input/request.md")
            shutil.copy(self.project_answers, "input/answers.md")
            ok("init", P)
            ok("ingest", P, "--source", "input/request.md")
            ok("resolve-gaps", P, "--source", "input/answers.md")
            cid = self.open_change("pedido.md")
            self.assert_asks(cid, "project")

    def project_then_change(self) -> str:
        self.stage()
        shutil.copy(self.request[1] / self.request[0], "input/request.md")
        shutil.copy(self.project_answers, "input/answers.md")
        ok("init", P)
        ok("ingest", P, "--source", "input/request.md")
        ok("resolve-gaps", P, "--source", "input/answers.md")
        return self.open_change("pedido.md")

    def test_a_different_rule_for_a_question_the_project_decided_asks_too(self) -> None:
        with workdir():
            self.assert_asks_without_a_text_link(self.project_then_change())

    def test_the_project_rules_given_again_ask_nothing(self) -> None:
        with workdir():
            self.assert_quiet(self.project_then_change())

    def test_an_earlier_change_then_a_later_change_with_fewer_rules_asks(self) -> None:
        with workdir():
            self.stage()
            ok("init", P)
            first = self.open_change("pedido.md")
            self.answer(first, self.two, "input/two.md")
            Path("pedido2.md").write_text(Path("pedido.md").read_text(encoding="utf-8") + "\n<!-- second change -->\n", encoding="utf-8")
            later = self.open_change("pedido2.md")
            self.assert_asks(later, first)

    def test_answer_b_carries_the_earlier_rule_into_the_change(self) -> None:
        with workdir():
            self.stage()
            ok("init", P)
            first = self.open_change("pedido.md")
            self.answer(first, self.two, "input/two.md")
            Path("pedido2.md").write_text(Path("pedido.md").read_text(encoding="utf-8") + "\n<!-- second change -->\n", encoding="utf-8")
            later = self.open_change("pedido2.md")
            self.answer(later, self.one, "input/one.md")
            gap_id = coverage_gaps(P, later)[0][0]
            Path("input/b.md").write_text(coverage_answer(self.language, gap_id, "B"), encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/b.md", "--change", later)
            from sentinel.change_requirements import load_change_ears

            forget_read_snapshots()
            carried = [r for r in load_change_ears(P, later) if f"prior:GAP-ACCEPTANCE@{first}" in r["source"]]
            self.assertEqual(len(carried), 1, "the earlier rule the new answer leaves out did not enter the change")


class TestEarlierScopes(_EarlierScopes, unittest.TestCase):
    """English workspaces."""


class TestEarlierScopesEs(_EarlierScopes, unittest.TestCase):
    """Spanish workspaces."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)
    project_answers = FX9D / "coverage_answers_es.md"
    pedido = FXP / "request_es.md"
    scope = FXP / "scope_es.md"
    surface = "Bandeja de aprobaciones"
    two = ("Cuando un analista envía un alta de proveedor por encima del umbral de aprobación, el sistema deberá enviarla a la "
           "bandeja de aprobaciones de la Jefa de Compras. Cuando la Jefa de Compras rechaza un alta, el sistema deberá devolverla "
           "al analista con el motivo.")
    one = ("Cuando un analista envía un alta de proveedor por encima del umbral de aprobación, el sistema deberá enviarla a la "
           "bandeja de aprobaciones de la Jefa de Compras y avisar al analista.")
    other = "Cuando el comprador guarda el alta incompleta, el sistema deberá conservar los datos cargados."


if __name__ == "__main__":
    unittest.main()
