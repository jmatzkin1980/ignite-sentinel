"""IMP-439 (H27 inc 9c) task 9, D-08: the project commands print an EVT-nnn event id, never a CHG-nnn that is not an open change."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, build_matured_workspace, gap_acceptance_answer, run_cli, run_ok  # noqa: E402

RAW = """# Operations Risk Dashboard

Objective: let operations leads review risk queues before the daily meeting.

Users: operations leads.

In scope: read-only risk dashboard for open queues.
"""
EARS = "When queue metrics are available, the system shall display open risk queues."
EVENT = r"^EVT-\d{3}$"


class PhantomChangeIdTests(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace("PHANT", RAW, gap_acceptance_answer(EARS))

    def _json(self, argv: list[str]) -> dict:
        return json.loads(run_ok(argv))

    def test_project_sync_prints_no_change_id(self) -> None:
        note = self.temp / "minutes.md"
        note.write_text("Subject: Review cadence: weekly\n\nThe team met.\n", encoding="utf-8")
        out = self._json(["sync", "PHANT", "--source", str(note), "--kind", "answers"])
        self.assertNotIn("change_id", out)
        self.assertRegex(out["event_id"], EVENT)
        self.assertNotIn("CHG-", json.dumps(out))

    def test_validate_accepts_the_event_node(self) -> None:
        note = self.temp / "minutes.md"
        note.write_text("Subject: Review cadence: weekly"+chr(10), encoding="utf-8")
        run_ok(["sync", "PHANT", "--source", str(note), "--kind", "answers"])
        code, out = run_cli(["validate", "PHANT"])
        self.assertNotIn("prefix does not match", out)

    def test_story_status_prints_no_change_id(self) -> None:
        out = self._json(["story-status", "PHANT", "--story", "US-001", "--set", "Ready"])
        self.assertNotIn("change_id", out)
        self.assertRegex(out["event_id"], EVENT)

    def test_implementation_feedback_prints_event_not_change(self) -> None:
        source = self.temp / "feedback.json"
        source.write_text(json.dumps({"findings": [{
            "id": "IFB-001", "type": "gap", "story": "US-001", "acceptance_criteria": "AC-001-01",
            "source_units": ["SPEC-U-001"], "summary": "The queue detail dependency is not in the story contract.",
            "evidence": "Queue detail test fails.", "source": "implementation test run"}]}), encoding="utf-8")
        out = self._json(["implementation-feedback", "PHANT", "--source", str(source)])
        self.assertNotIn("feedback_id", out)
        self.assertNotIn("change_id", out)
        self.assertRegex(out["event_id"], EVENT)

    def test_change_commands_still_print_change_id(self) -> None:
        # `--change` keeps its CHG-nnn; the project events before it (EVT-nnn) are not changes
        note = self.temp / "minutes.md"
        note.write_text("Subject: Review cadence: weekly\n\nThe team met.\n", encoding="utf-8")
        event = self._json(["sync", "PHANT", "--source", str(note), "--kind", "answers"])["event_id"]
        request = self.temp / "request.md"
        request.write_text("# Change\nAdd a weekly digest of the risk queues.\n", encoding="utf-8")
        out = self._json(["ingest", "PHANT", "--source", str(request), "--change"])
        self.assertRegex(out["change_id"], r"^CHG-\d{3}$")
        code, _ = run_cli(["sync", "PHANT", "--change", out["change_id"]])
        self.assertEqual(code, 0)
        code, text = run_cli(["sync", "PHANT", "--change", event])  # an event is refused as a change
        self.assertEqual(code, 3, text)


if __name__ == "__main__":
    unittest.main()
