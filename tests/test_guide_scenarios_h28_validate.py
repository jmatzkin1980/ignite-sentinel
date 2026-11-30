"""IMP-448 (H28 axis 1, written first; Task 8 owns `/validate`): the verdict of `/validate` does not change (D-17).

VALID means well formed. The blocking findings of health stay in `health_blockers` (one warning each); a transient line is a
warning with its step and never a blocker; every text is in the language of the workspace.
Fields and exit codes only.
"""
from __future__ import annotations

from tests.h28_support import (
    ES_NEEDLES, P, BuiltProject, JsonBackend, as_text, metric_without_source, ok, payload, unindexed_node,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class TestValidateReadsTheOneResult(BuiltProject):
    def test_an_unindexed_node_is_a_warning_with_its_step_not_a_blocker(self) -> None:
        unindexed_node()
        valid = payload("validate", P)
        self.assertEqual(valid["verdict"], "VALID")
        self.assertNotIn("NOTE-003", as_text(valid["health_blockers"]), "a transient line is listed as a blocker of /validate")
        self.assertIn("NOTE-003", as_text(valid.get("warnings")), "the node is not named as a warning")
        self.assertIn("/reindex", as_text(valid.get("warnings")) + as_text(valid.get("pending")))

    def test_a_metric_without_source_is_valid_with_a_blocker_and_its_step(self) -> None:
        """Control, green today: D-17 (the verdict is about structure; the blocker has its step)."""
        metric_without_source()
        res = ok("validate", P)
        valid = payload("validate", P)
        self.assertEqual((res.code, valid["verdict"]), (0, "VALID"))
        self.assertEqual([b["finding"] for b in valid["health_blockers"]], ["Metric without explicit source detected in note.md."])
        self.assertTrue(valid["health_blockers"][0]["next_step"].startswith("/"))


class TestValidateInSpanish(BuiltProject):
    LANGUAGE = "es"

    def test_the_blocker_and_its_warning_have_no_english_finding(self) -> None:
        self.assertEqual(payload("status", P)["project_language"], "es")
        metric_without_source()
        valid = payload("validate", P)
        self.assertEqual(valid["verdict"], "VALID")
        blockers = valid["health_blockers"]
        self.assertEqual(len(blockers), 1)
        self.assertIn("note.md", blockers[0]["finding"])  # ids, paths and commands stay verbatim
        self.assertTrue(blockers[0]["next_step"].startswith("/"))
        # the warnings of the state (a blocker or a pending line): the EARS quality warnings are another surface, not part of this axis
        health_warnings = [w for w in valid.get("warnings", []) if w.startswith(("/health lista un bloqueo", "pendiente:"))]
        self.assertEqual(len(health_warnings), 1)
        english = [needle for needle in ES_NEEDLES if needle in as_text(valid["health_blockers"]) + as_text(health_warnings)]
        self.assertEqual(english, [], "English in /validate of a workspace in Spanish")
