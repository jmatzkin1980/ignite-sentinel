"""IMP-448 (H28 axis 1, written first; Task 11 owns the board): the board shows what `/status` says, and `pending` only when there is some.

`_workspace_model` is built from `project_status`; the board must never flag a workspace as needing attention for a transient line.
"""
from __future__ import annotations

from pathlib import Path

from sentinel.dashboard import _needs_attention, _workspace_model
from sentinel.status import project_status
from tests.guide_paths import expected_defect
from tests.h28_support import P, BuiltProject, JsonBackend, metric_without_source, unindexed_node, update_state

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class TestBoardFollowsStatus(BuiltProject):
    def model(self) -> dict:
        return _workspace_model(P, Path.cwd())

    def test_the_model_health_is_the_status_health_whatever_the_cache_says(self) -> None:
        """Control, green today: the model is `{**project_status, ...}`."""
        for prepare in (lambda: None, metric_without_source, lambda: update_state(P, health="DIRTY")):
            self.restore()
            prepare()
            self.assertEqual(self.model()["health"], project_status(P)["health"])

    def test_a_clean_project_has_no_pending_in_the_model(self) -> None:
        self.assertNotIn("pending", self.model())

    @expected_defect("H28-12")
    def test_a_transient_line_is_pending_and_does_not_need_attention(self) -> None:
        baseline = _needs_attention(self.model())  # the same project with nothing pending (its own story warnings count)
        unindexed_node()
        model = self.model()
        self.assertIn("NOTE-003", str(model.get("pending")), "the board does not show what is pending")
        self.assertEqual(model["health"], "CLEAN")
        self.assertEqual(_needs_attention(model), baseline, "the board flags a workspace for a transient line")

    def test_a_blocking_finding_still_needs_attention(self) -> None:
        """Control, green today."""
        metric_without_source()
        self.assertTrue(_needs_attention(self.model()))
