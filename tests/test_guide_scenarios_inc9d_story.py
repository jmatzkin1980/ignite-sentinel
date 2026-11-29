"""IMP-441 (task 1, serves Task 3): the story of a change reads well and carries the change's own benefit (D-38, D-39).

The shared change chain of pages 07 and 08 is run again from its inventory snapshot with one rule whose statement is written
"When when ..." (a trigger that keeps its own "when"), and the change confirmed its own `GAP-OBJECTIVE`. Then the story that
the rule produced is read: it must say "when" once, and its benefit is the change's objective, not nothing and not the project's.
"""
from __future__ import annotations

import os
import re
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from tests import test_guide_scenarios_change as C
from tests.guide_paths import expected_defect
from tests.inc9d_support import JsonBackend

_BACKEND = JsonBackend()


def setUpModule() -> None:
    _BACKEND.up()


def tearDownModule() -> None:
    _BACKEND.down()
    C.tearDownModule()


DOUBLED = "- Statement: When when the Purchasing head opens the approval inbox, the system shall list the registrations pending approval."
PLAIN = "- Statement: When the Purchasing head opens the approval inbox, the system shall list the registrations pending approval."


class TestStoryWhenWhen(unittest.TestCase):
    story: str

    @classmethod
    def setUpClass(cls) -> None:
        cid = C.chain().facts["cid"]  # builds the shared run and its snapshots once
        work = C.tmp_root() / "work"
        C.restore(C.tmp_root() / "snap_inventory", work)
        run = C.Run(work)
        with C.isolated_flow(work):
            proposals = work / "input" / "proposals.md"
            text = proposals.read_text(encoding="utf-8")
            assert PLAIN in text, "the proposals fixture changed: update the rule this scenario rewrites"
            proposals.write_text(text.replace(PLAIN, DOUBLED), encoding="utf-8")
            C.inventory_to_final(run, work, cid)
            C.derive(run, cid)
            stories = [p.read_text(encoding="utf-8") for p in sorted((workspace_path(C.PID) / "04_backlog").rglob("US-*.md"))]
        C.restore(C.tmp_root() / "snap_done", work)  # leave the shared folder as the chain left it
        cls.story = next(line for text in stories for line in text.splitlines() if "approval inbox" in line and "I want" in line)

    def test_the_trigger_is_the_same_story_when_written_with_one_when(self) -> None:
        """Control, green today: the story of the unmodified chain says the same trigger."""
        stories = [p.read_text(encoding="utf-8") for p in sorted((C.tmp_root() / "work" / "workspaces" / C.PID / "04_backlog").rglob("US-*.md"))]
        plain = next(line for text in stories for line in text.splitlines() if "approval inbox" in line and "I want" in line)
        self.assertIn("when the Purchasing head opens the approval inbox", plain)

    @expected_defect("D-38")
    def test_the_doubled_when_is_gone(self) -> None:
        self.assertNotIn("when when", self.story.lower(), self.story)
        self.assertEqual(len(re.findall(r"\bwhen\b", self.story.lower())), 1, self.story)
        self.assertIn("when the purchasing head opens the approval inbox", self.story.lower())

    @expected_defect("D-39")
    def test_the_benefit_is_the_objective_the_change_confirmed(self) -> None:
        self.assertIn("so that", self.story, "the change confirmed its own GAP-OBJECTIVE: its story carries the benefit")
        benefit = self.story.split("so that", 1)[1].lower()
        self.assertTrue(any(word in benefit for word in ("approved", "paper", "status")), f"the benefit is not the change's objective: {self.story}")


if __name__ == "__main__":
    unittest.main()
