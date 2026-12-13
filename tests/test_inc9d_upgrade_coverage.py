"""IMP-441 (final review I-1): a 0.43.0 workspace that already paired a fewer-rules re-answer by position.

0.43.0 stamped the new rows and, at /backlog, marked the paired stories Stale with `replaced_by`. On 0.44.0 the specs stop
pairing them (fewer is asked), so the stories would stay replaced for good while nobody is asked. One-time reconciliation at
/specs: open the `GAP-COV-*` question for that group, unstamp the rows, and let /backlog undo the positional story
replacements (the status before Stale from the status log, else Draft). Nothing stays replaced until the user answers.

The 0.43.0 state is crafted on a 0.44.0 workspace: the re-answer is made, then the question, the held rows and the story
replacements are rewritten the way 0.43.0 left them.
"""
from __future__ import annotations

import json
import unittest

from sentinel.backlog.status import append_status_log
from sentinel.gaps import parse_gap_rows, render_gaps
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import QUESTION_DIRTY, JsonBackend, P, coverage_gaps, ok, question_verdict
from tests.test_guide_scenarios_inc9d_coverage import _ProjectCoverage
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

REASON = "a later answer to the same question replaced this story's rule"


class UpgradeFrom043(_ProjectCoverage, SnapshotWorkspaceCase):
    def state(self) -> dict:
        return json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))

    def forge_043(self) -> None:
        """What a 0.43.0 run left: rows stamped, no question, both old stories Stale by position."""
        ok("resolve-gaps", P, "--source", "input/one-rule.md")
        state = self.state()
        (entry,) = state["coverage_questions"].values()
        new_ids = [item["id"] for item in entry["new"]]
        path = layout.artifact_path(self.ws, "gaps")
        rows = [r for r in parse_gap_rows(path.read_text(encoding="utf-8")) if r["id"] != "NONE" and not r["id"].startswith("GAP-COV-")]
        path.write_text(render_gaps(P, rows, "REQ-001", self.language), encoding="utf-8")
        append_status_log(P, "US-001", "Draft", "Stale", "")
        append_status_log(P, "US-002", "Ready", "Stale", "")
        lifecycle = state.get("story_lifecycle", {})
        for story in ("US-001", "US-002"):
            lifecycle[story] = {"status": "Stale", "owner": "", "updated_at": "2026-11-20T10:00:00Z", "stale_reason": REASON, "replaced_by": "US-003"}
        state.pop("coverage_questions")
        state["ears_after_backlog"] = [*state["ears_after_backlog"], *new_ids]
        state["story_lifecycle"] = lifecycle
        state["story_replacements"] = {story: {"replaced_by": "US-003", "action": "stale", "recorded_at": "2026-11-20T10:00:00Z"}
                                       for story in ("US-001", "US-002")}
        (self.ws / layout.rel("state")).write_text(json.dumps(state, indent=2), encoding="utf-8")
        self.assertEqual(coverage_gaps(), [])

    def test_upgrade_opens_the_question_and_undoes_the_positional_replacements(self) -> None:
        self.forge_043()
        ok("specs", P)
        backlog = ok("backlog", P).json
        self.assertEqual([status for _, status in coverage_gaps()], ["OPEN"], "the question did not open")
        self.assertEqual(self.replaced_units(), [], "a unit is still replaced before anybody answered")
        statuses = self.statuses()
        self.assertEqual((statuses["US-001"], statuses["US-002"]), ("Draft", "Ready"), "the old pairing was not undone")
        self.assertNotIn("Stale", statuses.values())
        self.assertNotIn("replaced_by", self.state()["story_lifecycle"]["US-001"])
        self.assertEqual(self.state().get("story_replacements", {}), {})
        self.assertEqual(backlog.get("replaced_stories", {}), {})
        self.assertEqual(ok("next", P).json["key"], "coverage_question")
        self.assertEqual(question_verdict(), QUESTION_DIRTY)  # release review I-1: the open question holds rules

    def test_answer_a_replaces_by_text(self) -> None:
        self.forge_043()
        self.regenerate()
        self.answer_question("A")
        self.assertEqual(self.replaced_units(), ["SPEC-U-001"])
        self.assertIn("replaced_by: SPEC-U-003", self.unit_text(1))
        self.assertNotIn("replaced_by:", self.unit_text(2))
        self.assertEqual(self.statuses()["US-001"], "Stale")
        self.assertNotEqual(self.statuses()["US-002"], "Stale")

    def test_the_reconciliation_runs_once(self) -> None:
        self.forge_043()
        self.regenerate()
        first = (self.state().get("coverage_questions"), self.state().get("ears_after_backlog"), self.statuses())
        self.regenerate()
        self.regenerate()
        self.assertEqual(len(coverage_gaps()), 1)
        self.assertEqual((self.state().get("coverage_questions"), self.state().get("ears_after_backlog"), self.statuses()), first)

    def test_an_answered_question_is_not_reopened(self) -> None:
        self.forge_043()
        self.regenerate()
        self.answer_question("B")
        self.regenerate()
        self.assertEqual([status for _, status in coverage_gaps()], ["CLOSED"])
        self.assertEqual(self.replaced_units(), [])


for _name in [n for n in dir(_ProjectCoverage) if n.startswith("test_")]:
    setattr(UpgradeFrom043, _name, None)  # the scenarios run in their own module

if __name__ == "__main__":
    unittest.main()
