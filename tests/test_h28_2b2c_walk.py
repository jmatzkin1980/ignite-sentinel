"""IMP-450 (0.49.0, H28 2b + 2c): the integration walk, by real commands (en and es).

Two parts:

1. A rule retired with no successor shows downstream. Answer A to a question whose new answer has no rule at all (a prose
   re-answer, an omission after `/ingest --replace` or `/sources --superseded-by`) records `replaces {rule: ""}`. The rule
   leaves `rules_in_force`, and since 0.49.0 `/specs` writes `retired_by: GAP-COV-...` on its unit and `/backlog` moves the
   story to Stale with the same `retired_by` (health stays CLEAN: nothing to review). B, or a flip back to B, undoes it.
2. The release walk: one project goes through `/ingest --replace`, `/sources --superseded-by` and a prose minute; `/next`,
   `/status`, `/health` and `/dashboard` agree (`coverage_question`; DIRTY only by the question, release review I-1).

Fields, counts, ids and statuses only.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import P, QUESTION_DIRTY, JsonBackend, coverage_gaps, ok, question_verdict
from tests import test_guide_scenarios_h28_prose_reanswer as prose
from tests.test_guide_scenarios_h28_prose_reanswer import _ProseReanswer
from tests.test_guide_scenarios_inc9d_coverage import coverage_answer
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class _RetiredRule:
    """0.44.0's two-rule workspace after the first backlog, re-answered in prose by a minute (`_ProseReanswer`'s build)."""

    language = "en"
    request = _ProseReanswer.request
    first_answers = _ProseReanswer.first_answers
    one_rule = _ProseReanswer.one_rule
    regenerate = _ProseReanswer.regenerate
    sync = _ProseReanswer.sync
    open_questions = _ProseReanswer.open_questions
    ws = _ProseReanswer.ws

    @classmethod
    def build_workspace(cls) -> None:
        _ProseReanswer.build_workspace.__func__(cls)

    def answer(self, gap_id: str, option: str, name: str) -> dict:
        Path(name).write_text(coverage_answer(self.language, gap_id, option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", name)
        ok("specs", P)
        return ok("backlog", P).json

    def retired_units(self, gap_id: str) -> list[str]:
        return sorted(path.stem for path in (layout.artifact_path(self.ws, "units_dir")).glob("SPEC-U-*.md")
                      if f"retired_by: {gap_id}" in path.read_text(encoding="utf-8"))

    def lifecycle(self) -> dict[str, dict]:
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        return {k: v for k, v in state.get("story_lifecycle", {}).items() if isinstance(v, dict)}

    def test_answer_a_with_no_rule_left_retires_the_units_and_their_stories(self) -> None:
        self.sync("minutes_prose")
        gap_id = self.open_questions()[0]
        backlog = self.answer(gap_id, "A", "input/answer-a.md")
        self.assertEqual(len(self.retired_units(gap_id)), 2, "the retired rules' units carry no retired_by")
        stale = {story: item for story, item in self.lifecycle().items() if item.get("retired_by") == gap_id}
        self.assertEqual(len(stale), 2, f"the stories of the retired rules were not marked: {self.lifecycle()}")
        self.assertEqual({item["status"] for item in stale.values()}, {"Stale"})
        self.assertEqual(sorted(backlog.get("retired_stories", {})), sorted(stale))
        for story in stale:
            text = (layout.artifact_path(self.ws, "backlog_dir") / f"{story}.md").read_text(encoding="utf-8")
            self.assertIn(f"retired_by: {gap_id}", text, f"{story}.md does not say what retired it")
        self.assertEqual(ok("health", P).json["verdict"], "CLEAN", "a retired story blocks health")

    def test_answer_b_after_a_restores_the_stories(self) -> None:
        self.sync("minutes_prose")
        gap_id = self.open_questions()[0]
        self.answer(gap_id, "A", "input/answer-a.md")
        self.answer(gap_id, "B", "input/answer-b.md")
        self.assertEqual(self.retired_units(gap_id), [], "answer B left a unit retired")
        self.assertEqual([s for s, item in self.lifecycle().items() if item.get("retired_by") or item.get("status") == "Stale"], [])

    def test_answer_b_retires_nothing(self) -> None:
        self.sync("minutes_prose")
        gap_id = self.open_questions()[0]
        self.answer(gap_id, "B", "input/answer-b.md")
        self.assertEqual(self.retired_units(gap_id), [])
        self.assertEqual(coverage_gaps(), [(gap_id, "CLOSED")])


class TestRetiredRule(_RetiredRule, SnapshotWorkspaceCase):
    pass


class TestRetiredRuleEs(_RetiredRule, SnapshotWorkspaceCase):
    language = "es"
    request = prose.TestProseReanswerEs.request
    first_answers = prose.TestProseReanswerEs.first_answers
    one_rule = prose.TestProseReanswerEs.one_rule


class _ReleaseWalk:
    """One project through the three inputs of 0.49.0: a prose minute, `/ingest --replace` and `/sources --superseded-by`."""

    language = "en"
    request = _ProseReanswer.request
    first_answers = _ProseReanswer.first_answers
    one_rule = _ProseReanswer.one_rule

    @classmethod
    def build_workspace(cls) -> None:
        _ProseReanswer.build_workspace.__func__(cls)
        Path("input/request_again.md").write_bytes(Path("input", cls.request[0]).read_bytes())

    def regenerate(self) -> dict:
        ok("specs", P)
        return ok("backlog", P).json

    def surfaces(self) -> tuple[str, str, str, str, str]:
        from sentinel.dashboard import collect_dashboard_model

        ok("dashboard")
        status = ok("status", P).json
        board = collect_dashboard_model(".")["workspaces"][0]["next_action"]["key"]
        return ok("next", P).json["key"], status["next_action"]["key"], board, status["health"], ok("health", P).json["verdict"]

    def test_the_question_survives_replace_and_superseding_and_every_surface_names_it(self) -> None:
        ok("sync", P, "--source", "input/minutes_prose.md", "--kind", "meetings")
        self.regenerate()
        opened = [gap for gap, status in coverage_gaps() if status == "OPEN"]
        self.assertEqual(len(opened), 1, "the prose minute opened no question")
        replaced = ok("ingest", P, "--source", "input/request_again.md", "--replace").json["replaced"]
        self.assertEqual(replaced["questions_carried"], opened, "--replace dropped the open question (I-3)")
        self.assertEqual(sorted(replaced["rules_carried"]), ["REQ-EARS-001", "REQ-EARS-002"])
        self.assertEqual(replaced["questions_opened"], [], "the same document asked about rules it still mentions")
        for saved in replaced["saved_answers"]:
            ok("resolve-gaps", P, "--source", saved)
        self.assertEqual(self.regenerate().get("replaced_stories", {}), {}, "re-applying the saved answers replaced a story")
        Path("input/minutes_v2.md").write_text(Path("input/minutes_prose.md").read_text(encoding="utf-8") + "\n", encoding="utf-8")
        ok("sync", P, "--source", "input/minutes_v2.md", "--kind", "meetings")
        rows = ok("sources", P).json["registry"]
        source = {Path(row["paths"][0]).name: str(row["id"]) for row in rows if row.get("paths")}
        result = ok("sources", P, "--id", source["minutes_prose.md"], "--superseded-by", source["minutes_v2.md"],
                    "--reason", "version 2 of the minutes").json
        self.assertNotIn("coverage_questions", result, "a minute with no rule asked about rules on superseding")
        self.regenerate()
        self.assertEqual(coverage_gaps(), [(opened[0], "OPEN")])
        self.assertEqual(self.surfaces(), ("coverage_question",) * 3 + ("DIRTY", "DIRTY"))  # release review I-1
        self.assertEqual(question_verdict(), QUESTION_DIRTY)


class TestReleaseWalk(_ReleaseWalk, SnapshotWorkspaceCase):
    pass


class TestReleaseWalkEs(_ReleaseWalk, SnapshotWorkspaceCase):
    language = "es"
    request = prose.TestProseReanswerEs.request
    first_answers = prose.TestProseReanswerEs.first_answers
    one_rule = prose.TestProseReanswerEs.one_rule


class TestConfirmedSeriesDoesNotChange(unittest.TestCase):
    """A confirmed series with no backlog has no rule in force: a prose re-answer asks nothing (no question, no state)."""

    def test_a_prose_reanswer_in_a_confirmed_series_asks_nothing(self) -> None:
        from tests.inc9d_support import workdir
        from tests.test_inc9c_series_decisions import confirmed_series

        with workdir():
            confirmed_series()
            ok("resolve-gaps", P, "--source", "input/other-answer.md")
            self.assertEqual(coverage_gaps(), [])
            state = json.loads((workspace_path(P) / layout.rel("state")).read_text(encoding="utf-8"))
            self.assertEqual(state.get("coverage_questions", {}), {})
            self.assertEqual(state.get("ears_after_backlog", []), [])
