"""IMP-439 (D-15, task 15a): the medium defects that 0.43.0 keeps.

1. `--accept-prior` keeps the option letter pointing at the statement the earlier answer chose, even when the
   second reading quotes the same statements in the other order (27b I5).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from sentinel.core import layout

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_ok  # noqa: E402
from test_h26_cross_record import CID, PID, CrossCase  # noqa: E402

from sentinel.changes import accept_prior_decision  # noqa: E402
from sentinel.core.io import forget_read_snapshots  # noqa: E402
from sentinel.crosses.record import record_cross  # noqa: E402
from sentinel.errors import InputError  # noqa: E402
from sentinel.prior_decisions import load_priors, save_priors  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

FIRST = "La jefa de Compras no puede aprobar un alta que cargó ella misma."
SECOND = "la jefa de Compras puede aprobar las altas que cargó ella misma"


class AcceptPriorLetter(CrossCase):
    def swapped(self) -> Path:
        ids = self.ids()
        text = ("# Contradicciones internas del pedido — CHG-001\n\n"
                "- [CONTRADICCIÓN] PD-03 permite que la jefa apruebe sus altas y RN-04 lo prohíbe.\n"
                f"  - Pedido: {ids['pedido']} \"{SECOND}\"\n"
                f"  - Pedido: {ids['pedido']} \"{FIRST}\"\n")
        path = Path.cwd() / "swapped.md"
        path.write_text(text, encoding="utf-8")
        return path

    def first_reading(self) -> str:
        result = record_cross(PID, CID, "contradicciones", self.write("cruce_contradicciones.md"))
        gap = next(g for g in result["gaps"] if g.startswith("GAP-CON-"))
        lines = [f"### {gap}", "- Respuesta: Rige RN-04: la jefa nunca aprueba sus propias altas.", "- Opción: A",
                 "- Owner / fuente: Jefa de Compras", f"- Evidencia o referencia: {self.ids()['pedido']}:31",
                 "- Estado de decisión: confirmado", ""]
        path = Path.cwd() / "resp-con.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        forget_read_snapshots()
        run_ok(["resolve-gaps", PID, "--source", str(path), "--change", CID])
        return gap

    def test_letter_follows_the_chosen_quote_when_the_order_changes(self):
        self.first_reading()
        forget_read_snapshots()
        result = record_cross(PID, CID, "contradicciones", self.swapped())
        con = next(g for g in result["gaps"] if g.startswith("GAP-CON-"))
        self.assertEqual(self.gaps()[con]["status"].strip("`"), "PRE_DECIDED")
        self.assertEqual(load_priors(workspace_path(PID), CID)[con]["option"], "B")  # RN-04 is now the second quote
        forget_read_snapshots()
        out = json.loads(run_ok(["gaps", PID, "--change", CID, "--id", con, "--accept-prior"]))
        self.assertEqual(out["option"], "B")

    def test_letter_is_kept_when_the_order_is_the_same(self):
        gap = self.first_reading()
        self.assertEqual(load_priors(workspace_path(PID), CID).get(gap, {}).get("option", "A") or "A", "A")

    def test_unmappable_letter_refuses_with_a_next_step(self):
        self.first_reading()
        forget_read_snapshots()
        result = record_cross(PID, CID, "contradicciones", self.swapped())
        con = next(g for g in result["gaps"] if g.startswith("GAP-CON-"))
        base = workspace_path(PID)
        priors = load_priors(base, CID)
        save_priors(base, CID, {**priors, con: {**priors[con], "option": "", "option_unmapped": True}})
        forget_read_snapshots()
        with self.assertRaises(InputError) as raised:
            accept_prior_decision(PID, CID, con)
        self.assertIn("/resolve-gaps", str(raised.exception))


_OLD = None


def setUpModule() -> None:
    import os

    global _OLD
    _OLD = os.environ.get("SENTINEL_MEMORY_BACKEND")
    os.environ["SENTINEL_MEMORY_BACKEND"] = "json"


def tearDownModule() -> None:
    import os

    if _OLD is None:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    else:
        os.environ["SENTINEL_MEMORY_BACKEND"] = _OLD


class ReplacedEarsRows(unittest.TestCase):
    def test_pairs_the_rows_of_an_earlier_record_with_the_next_one_only_when_it_covers_as_many(self) -> None:
        from sentinel.compilers.specs import replaced_ears_rows

        def row(ears, source):
            return {"id": ears, "source": source}

        # IMP-441 (D-43): the pairing by position is only for a record with the same number of rules or more; a record with
        # fewer (REQ-EARS-004 after two) is asked (`GAP-COV-*`), never paired. Here: two rules answered by two.
        rows = [row("REQ-EARS-001", "`GAP-ACCEPTANCE` / `CHG-001`"), row("REQ-EARS-002", "`GAP-ACCEPTANCE` / `CHG-001`"),
                row("REQ-EARS-003", "`GAP-USERS` / `CHG-001`"),
                row("REQ-EARS-004", "`GAP-ACCEPTANCE` / `CHG-002`"), row("REQ-EARS-007", "`GAP-ACCEPTANCE` / `CHG-002`"),
                row("REQ-EARS-005", "`EXT:RN-01`"), row("REQ-EARS-006", "`GAP-ACCEPTANCE` / `CHG-003`")]
        self.assertEqual(replaced_ears_rows(rows), {"REQ-EARS-001": "REQ-EARS-004", "REQ-EARS-002": "REQ-EARS-007"})
        self.assertEqual(replaced_ears_rows(rows[:3]), {})  # one record per question: nothing is replaced
        self.assertEqual(replaced_ears_rows([rows[0], rows[1], rows[3]]), {})  # two rules answered by one: asked, not paired


class ReplacedRule(unittest.TestCase):
    """A new answer to a rule question after the first backlog: the old unit and story are marked replaced (page 11, scenario 9)."""

    def setUp(self) -> None:
        import os
        import shutil
        import tempfile

        from tests.test_guide_scenarios_project import FX, P, ok, stage

        self.P, self.ok = P, ok
        self.old = Path.cwd()
        self.dir = Path(tempfile.mkdtemp(prefix="sentinel_inc9c_replaced_"))
        os.chdir(self.dir)
        stage(["request_alta_en.md", "answers_alta_en.md"])
        Path("input").mkdir(exist_ok=True)
        for src, name in (("sync_note_board_en.md", "board-note.md"), ("sync_analysis_board_en.json", "change-analysis.json"),
                          ("sync_answer_acceptance_en.md", "acceptance-answer.md")):
            shutil.copy(FX / src, Path("input") / name)
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(os.chdir, self.old)
        for argv in (["init", P], ["ingest", P, "--source", "input/request_alta_en.md"],
                     ["brief", P, "--profile", "UI", "--genesis", "greenfield"],
                     ["resolve-gaps", P, "--source", "input/answers_alta_en.md"], ["specs", P], ["backlog", P], ["quality", P]):
            ok(*argv)
        self.ws = workspace_path(P, self.dir)

    def state(self) -> dict:
        return json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))

    def set_status(self, story: str, status: str) -> None:
        state = self.state()
        state["story_lifecycle"][story]["status"] = status
        (self.ws / layout.rel("state")).write_text(json.dumps(state), encoding="utf-8")

    def new_rule(self) -> dict:
        P, ok = self.P, self.ok
        sync = ok("sync", P, "--source", "input/board-note.md", "--kind", "answers", "--analysis", "input/change-analysis.json").json
        ok("gaps", P, "--id", sync["change_analysis"]["opened"][0], "--disposition", "accepted")
        ok("resolve-gaps", P, "--source", "input/acceptance-answer.md")
        # H29-02 (0.52.0, SC-02): the new answer asks "replace or complement?" instead of pairing by position; the BA's
        # answer A is what replaces now (by text), and the rest of this class pins what the replacement does downstream
        from tests.inc9d_support import coverage_gaps
        from tests.test_guide_scenarios_inc9d_coverage import coverage_answer

        (question, _status), = coverage_gaps()
        Path("input/coverage-answer.md").write_text(coverage_answer("en", question, "A"), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/coverage-answer.md")
        ok("specs", P)
        return ok("backlog", P).json

    def test_unit_and_story_are_marked_replaced(self) -> None:
        out = self.new_rule()
        self.assertIn("replaced_by: SPEC-U-002", (layout.artifact_path(self.ws, "units_dir", name="SPEC-U-001.md")).read_text(encoding="utf-8"))
        self.assertNotIn("replaced_by", (layout.artifact_path(self.ws, "units_dir", name="SPEC-U-002.md")).read_text(encoding="utf-8"))
        self.assertEqual(out["replaced_stories"], {"US-001": "US-002"})
        item = self.state()["story_lifecycle"]["US-001"]
        self.assertEqual((item["status"], item["replaced_by"]), ("Stale", "US-002"))
        front = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8").split("---")[1]
        self.assertIn("status: Stale", front)
        self.assertIn("replaced_by: US-002", front)
        self.assertEqual(self.state()["story_lifecycle"]["US-002"]["status"], "Draft")

    def test_differences_file_lists_old_and_new_criteria(self) -> None:
        self.new_rule()
        text = (layout.artifact_path(self.ws, "ac_deltas")).read_text(encoding="utf-8")
        self.assertIn("US-001", text)
        self.assertIn("US-002", text)
        self.assertIn("Head of Purchasing", text)
        self.assertIn("Compliance reviewer", text)

    def test_a_replaced_story_does_not_block_health(self) -> None:
        self.assertEqual(self.new_rule()["replaced_stories"], {"US-001": "US-002"})
        findings = self.ok("health", self.P).json["findings"]
        self.assertFalse([f for f in findings if f.startswith("Backlog contains Stale stories")], findings)

    def test_in_progress_story_is_flagged_not_restaled(self) -> None:
        self.set_status("US-001", "In Progress")
        out = self.new_rule()
        self.assertEqual(out["replacement_review"], {"US-001": "US-002"})
        self.assertEqual(self.state()["story_lifecycle"]["US-001"]["status"], "In Progress")
        self.assertIn("US-001", (layout.artifact_path(self.ws, "ac_deltas")).read_text(encoding="utf-8"))

    def test_the_page_shows_what_the_run_printed(self) -> None:
        from tests.guide_paths import page_text

        out = self.new_rule()
        page = page_text("scenarios")
        self.assertIn('"replaced_stories": { "US-001": "US-002" }', page)
        self.assertEqual(out["replaced_stories"], {"US-001": "US-002"})
        self.assertIn("`SPEC-U-001` now says `replaced_by: SPEC-U-002`", page)
        self.assertNotIn("nothing marks it as replaced", page)
        self.assertIn('"replacement_review": { "US-001": "US-002" }', page)

    def test_marking_happens_once(self) -> None:
        self.assertEqual(self.new_rule()["replaced_stories"], {"US-001": "US-002"})
        self.ok("story-status", self.P, "--story", "US-001", "--set", "Draft")
        again = self.ok("backlog", self.P).json
        self.assertEqual(self.state()["story_lifecycle"]["US-001"]["status"], "Draft")
        self.assertNotIn("replaced_stories", again)


if __name__ == "__main__":
    unittest.main()
