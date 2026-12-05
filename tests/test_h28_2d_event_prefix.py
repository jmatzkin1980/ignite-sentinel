"""IMP-451 (H28 2d, Task 2): one source of truth for the event prefix in the graph (`sentinel/ids.py`).

Every event is `EVT-nnn`; only `/ingest --change` numbers `CHG-nnn`. `accepts_prefix` is what `/validate` reads: a node written
by an earlier version with `CHG` stays valid, so an old workspace keeps its numbers (decision P3: nothing renumbered).
The walks that show it end to end are in `tests/test_guide_scenarios_h28_2d.py` (H28-22, H28-24) and `tests/test_h28_2d_legacy.py`.
"""
from __future__ import annotations

import unittest

from sentinel import ids


class TestEventPrefix(unittest.TestCase):
    def test_one_constant_per_prefix(self) -> None:
        self.assertEqual((ids.EVENT_PREFIX, ids.CHANGE_PREFIX), ("EVT", "CHG"))
        self.assertTrue({ids.EVENT_PREFIX, ids.CHANGE_PREFIX} <= set(ids.ID_PREFIXES))

    def test_every_event_type_maps_to_evt(self) -> None:
        for node_type in ("backlog_refinement", "story_status_change", "story_staleness", "acceptance_criteria_delta"):
            self.assertEqual(ids.prefix_for_node_type(node_type), ids.EVENT_PREFIX, node_type)
        self.assertEqual(ids.prefix_for_node_type("change"), ids.CHANGE_PREFIX)

    def test_an_event_reads_evt_and_an_old_chg(self) -> None:
        for node_type in sorted(ids.EVENT_NODE_TYPES):
            self.assertTrue(ids.accepts_prefix("EVT-004", node_type), node_type)
            self.assertTrue(ids.accepts_prefix("CHG-004", node_type), node_type)  # written before 0.50.0
            self.assertFalse(ids.accepts_prefix("DEC-004", node_type), node_type)

    def test_a_change_node_reads_chg_and_evt(self) -> None:
        """A real change is CHG; a project /sync or answer record is a `change` node numbered EVT (D-08, D-40)."""
        self.assertTrue(ids.accepts_prefix("CHG-001", "change"))
        self.assertTrue(ids.accepts_prefix("EVT-001", "change"))
        self.assertFalse(ids.accepts_prefix("REQ-001", "change"))

    def test_other_types_keep_their_own_prefix(self) -> None:
        self.assertTrue(ids.accepts_prefix("US-001", "user_story"))
        self.assertFalse(ids.accepts_prefix("EVT-001", "user_story"))
        self.assertFalse(ids.accepts_prefix("CHG-001", "spec"))
        self.assertTrue(ids.accepts_prefix("ANY-001", "a_type_without_prefix"))


if __name__ == "__main__":
    unittest.main()
