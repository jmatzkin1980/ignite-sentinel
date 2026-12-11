"""IMP-450 (0.49.0, H28 2b, H28-18): a new version of a source that no longer answers a decided gap asks, never drops it in silence.

`/sources --id F-OLD --superseded-by F-NEW` is how a person says "this file is the new version of that one" (the source
registry has no `--replace`). Before 0.49.0 the project side only flipped the row's validity: a gap whose rules came from the
old version and that the new version no longer answers kept those rules in force with nothing asked, or (once the old row
stopped counting) lost them with nothing asked. Jose's rule (binding): new input that covers LESS than what was decided asks
"replace or complement?"; nothing is inferred. The exception (P2, 2026-12-04): the new version says so explicitly with the
marker `Delta: REMOVED` next to the rule's id or a quote of it, and the rule is retired without asking.

The walk, by real commands (en and es): init -> ingest -> brief -> sync answers v1 (GAP-USERS, GAP-ACCEPTANCE with two rules,
GAP-BUSINESS-RULES with one) -> specs -> backlog -> sync answers v2 (only GAP-ACCEPTANCE, revised) ->
sources --id F-v1 --superseded-by F-v2.
Fields, counts, ids and statuses only.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from sentinel.core.paths import workspace_path
from tests.guide_paths import ROOT, expected_defect
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX, FX_ES, P, QUESTION_DIRTY, JsonBackend, cli, coverage_gaps, gap_rows, ok, question_verdict, stage
from tests.test_guide_scenarios_inc9d_coverage import coverage_answer
from sentinel.core import layout

FXS = ROOT / "tests" / "fixtures" / "h28_2b_sources"

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class _Superseded:
    """The project with answers v1 synced before the first backlog; each test syncs its own v2 and supersedes v1 with it."""

    language = "en"
    request: tuple[str, Path] = ("request_alta_en.md", FX)

    @classmethod
    def build_workspace(cls) -> None:
        stage([cls.request[0]], cls.request[1])
        for name in ("answers_v1", "answers_v2", "answers_v2_retires"):
            shutil.copy(FXS / f"{name}_{cls.language}.md", f"input/{name}.md")
        ok("init", P)
        ok("ingest", P, "--source", f"input/{cls.request[0]}")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("sync", P, "--source", "input/answers_v1.md", "--kind", "answers")
        ok("specs", P)
        ok("backlog", P)

    # --- helpers -----------------------------------------------------------------------------------------------------
    @property
    def ws(self) -> Path:
        return workspace_path(P)

    def source_of(self, name: str) -> str:
        rows = ok("sources", P).json["registry"]
        return next(str(row["id"]) for row in rows if any(path.endswith(name) for path in row["paths"]))

    def supersede(self, second: str = "answers_v2", *, synced: bool = False) -> dict:
        """Sync `second` (unless `synced`), then say it is the new version of answers v1; returns the `/sources` result."""
        if not synced:
            ok("sync", P, "--source", f"input/{second}.md", "--kind", "answers")
        old, new = self.source_of("answers_v1.md"), self.source_of(f"{second}.md")
        return ok("sources", P, "--id", old, "--superseded-by", new, "--reason", "version 2 of the workshop answers").json

    def in_force(self, rule: str) -> bool:
        """Whether `rule` is still in force: not retired or replaced by an answer (read through the runtime, nothing written)."""
        from sentinel.coverage_question import explicit_replacements

        return rule not in explicit_replacements(P)

    def regenerate(self) -> None:
        ok("specs", P)
        ok("backlog", P)

    def replaced_units(self) -> list[str]:
        return sorted(path.stem for path in (layout.artifact_path(self.ws, "units_dir")).glob("SPEC-U-*.md")
                      if "replaced_by:" in path.read_text(encoding="utf-8"))

    def unit_of(self, rule: str) -> str:
        """The text of the spec unit that cites `rule`."""
        return next(text for path in sorted((layout.artifact_path(self.ws, "units_dir")).glob("SPEC-U-*.md"))
                    if rule in (text := path.read_text(encoding="utf-8")))

    def omission_gaps(self) -> list[tuple[str, str]]:
        """The `GAP-COV-*` rows about GAP-BUSINESS-RULES (the rule v2 leaves out). H29-02 (0.52.0): the /sync of v2 also asks
        about GAP-ACCEPTANCE, which it revises with the same count of rules (no longer paired by position)."""
        about = {r["id"] for r in gap_rows() if "GAP-BUSINESS-RULES" in str(r.get("description", ""))}
        return [item for item in coverage_gaps() if item[0] in about]

    def question_row(self) -> dict:
        found = self.omission_gaps()
        self.assertEqual(len(found), 1, f"expected one GAP-COV question, found {found}")
        return next(r for r in gap_rows() if r["id"] == found[0][0])

    def answer(self, option: str) -> None:
        gap_id = self.question_row()["id"]
        Path("input/omission-answer.md").write_text(coverage_answer(self.language, gap_id, option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/omission-answer.md")
        self.regenerate()

    # --- the scenarios -----------------------------------------------------------------------------------------------

    def test_superseding_opens_the_question_for_the_gap_the_new_version_leaves_out(self) -> None:
        ok("sync", P, "--source", "input/answers_v2.md", "--kind", "answers")
        self.regenerate()
        before = self.replaced_units()
        result = self.supersede(synced=True)
        row = self.question_row()
        self.assertEqual(result.get("coverage_questions"), [row["id"]], "the /sources result does not name the question")
        self.assertEqual(str(row["status"]).strip("`").upper(), "OPEN")
        text = json.dumps(row, ensure_ascii=False)
        for needle in ("REQ-EARS-001", "GAP-BUSINESS-RULES", self.source_of("answers_v2.md"), "(A)", "(B)"):
            self.assertIn(needle, text, f"{needle} is not named in the question")
        self.regenerate()
        self.assertEqual(self.replaced_units(), before, "a rule was marked replaced before anybody answered")
        self.assertEqual(ok("next", P).json["key"], "coverage_question")
        self.assertEqual(question_verdict(), QUESTION_DIRTY)  # release review I-1: the open question holds rules


    def test_the_gap_the_new_version_answers_again_is_not_asked_twice(self) -> None:
        self.supersede()
        text = json.dumps(self.question_row(), ensure_ascii=False)
        for rule in ("REQ-EARS-002", "REQ-EARS-003", "REQ-EARS-004", "REQ-EARS-005"):
            self.assertNotIn(rule, text, f"{rule} belongs to GAP-ACCEPTANCE, which the new version answered again")


    def test_explicit_retirement_in_the_new_version_applies_without_asking(self) -> None:
        result = self.supersede("answers_v2_retires")
        self.assertEqual(self.omission_gaps(), [], "an explicit retirement was asked about")
        self.assertEqual(len(coverage_gaps()), 1, "the revised GAP-ACCEPTANCE is asked about (H29-02)")
        self.assertEqual(result.get("rules_retired"), ["REQ-EARS-001"])
        self.assertFalse(self.in_force("REQ-EARS-001"), "the explicitly retired rule is still in force")
        self.regenerate()
        self.assertEqual(question_verdict(), QUESTION_DIRTY)  # release review I-1: the open question holds rules


    def test_answer_a_retires_b_keeps(self) -> None:
        self.regenerate()
        self.supersede()
        self.answer("B")
        self.assertEqual([status for _, status in self.omission_gaps()], ["CLOSED"])
        self.assertTrue(self.in_force("REQ-EARS-001"), "answer B retired the rule")
        self.assertNotIn("replaced_by:", self.unit_of("REQ-EARS-001"), "answer B marked the rule replaced")
        Path("input/flip.md").write_text(coverage_answer(self.language, self.omission_gaps()[0][0], "A"), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/flip.md")
        self.regenerate()
        self.assertFalse(self.in_force("REQ-EARS-001"), "answer A kept the rule the new version left out")

    def test_superseding_a_source_without_rules_opens_nothing(self) -> None:
        """Control (Review Focus 5): a row loaded by `/sources --load` has no /sync event, so it holds no rule."""
        for name in ("context_a.md", "context_b.md"):
            Path(f"input/{name}").write_text(f"# Purchasing context {name}\n\nThe approvals queue is reviewed weekly.\n", encoding="utf-8")
        first = ok("sources", P, "--load", "input/context_a.md", "--role", "linea_de_base").json["source_id"]
        second = ok("sources", P, "--load", "input/context_b.md", "--role", "linea_de_base").json["source_id"]
        result = ok("sources", P, "--id", first, "--superseded-by", second, "--reason", "newer context").json
        self.assertNotIn("coverage_questions", result)
        self.assertEqual(coverage_gaps(), [])

    def test_change_side_is_unchanged(self) -> None:
        """Control: a change's request superseded by its new version runs the touched set as before and asks the project nothing."""
        stage(["change_modify_request_en.md"], FX)
        change = ok("ingest", P, "--source", "input/change_modify_request_en.md", "--change").json["change_id"]
        old = self.source_of("change_modify_request_en.md")
        path = Path("input/change_modify_request_en.md")
        path.write_text(path.read_text(encoding="utf-8") + "\nThe analyst also sees the date it was saved.\n", encoding="utf-8")
        new = ok("sources", P, "--load", str(path), "--role", "pedido", "--change", change).json["source_id"]
        result = ok("sources", P, "--id", old, "--superseded-by", new, "--reason", "v2").json
        self.assertEqual([item["change_id"] for item in result["sync"]], [change])
        self.assertNotIn("coverage_questions", result)
        self.assertEqual(coverage_gaps(), [])


class TestSuperseded(_Superseded, SnapshotWorkspaceCase):
    """English workspace."""


class TestSupersededEs(_Superseded, SnapshotWorkspaceCase):
    """Spanish workspace: the same walk, the question in Spanish."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)


    def test_the_question_is_in_spanish(self) -> None:
        self.supersede()
        self.assertIn("versión nueva de la fuente", self.question_row()["description"])
