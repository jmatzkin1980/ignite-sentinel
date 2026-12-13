from __future__ import annotations

import json
import sys
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from sentinel.cli import main
from sentinel.core import layout
from sentinel.core.paths import workspace_path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, build_matured_workspace, gap_acceptance_answer  # noqa: E402


RAW = """# Operations Risk Dashboard

Objective: let operations leads review risk queues before the daily meeting.

Users: operations leads and analysts.

In scope: read-only risk dashboard for open queues and queue drilldown.
"""

EARS = """When queue metrics are available, the system shall display open risk queues.
When an operations lead selects a queue, the system shall show the queue detail with current risk indicators.
"""


class BacklogHooksTests(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace("HOOKS", RAW, gap_acceptance_answer(EARS))

    def setUp(self) -> None:
        super().setUp()
        self.ws = workspace_path("HOOKS", self.temp)

    def test_sync_spec_unit_marks_only_derived_story_stale(self) -> None:
        readiness = json.loads((layout.artifact_path(self.ws, "implementation_readiness")).read_text(encoding="utf-8"))
        readiness["stories"].append(
            {
                **readiness["stories"][0],
                "story_id": "US-002",
                "source_unit": "SPEC-U-002",
                "trace": ["REQ-001", "PRD-001", "SPEC-001", "SPEC-U-002"],
                "story_status": "Draft",
            }
        )
        (layout.artifact_path(self.ws, "implementation_readiness")).write_text(
            json.dumps(readiness, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        story_two = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8").replace("US-001", "US-002").replace("SPEC-U-001", "SPEC-U-002")
        (layout.artifact_path(self.ws, "backlog_item", name="US-002")).write_text(story_two, encoding="utf-8")
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        state["story_lifecycle"]["US-002"] = {"status": "Draft", "owner": ""}
        (self.ws / layout.rel("state")).write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

        source_units = [story["source_unit"] for story in readiness["stories"] if story.get("type") != "cross_cutting_enabler"]
        self.assertGreaterEqual(len(source_units), 2)

        changed_unit = source_units[0]
        unchanged_unit = source_units[1]
        changed_path = layout.artifact_path(self.ws, "units_dir", name=f"{changed_unit}.md")
        self.assertEqual(main(["sync", "HOOKS", "--source", str(changed_path), "--kind", "answers", "--note", "spec unit changed"]), 0)

        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        stale_by_story = {
            story_id: payload
            for story_id, payload in state["story_lifecycle"].items()
            if payload.get("status") == "Stale"
        }
        self.assertEqual(list(stale_by_story), ["US-001"])
        self.assertIn("/sync event", stale_by_story["US-001"]["stale_reason"])
        self.assertNotEqual(stale_by_story["US-001"]["stale_reason"], "activity_divergence")
        self.assertEqual(stale_by_story["US-001"]["stale_spec_units"], [changed_unit])
        self.assertNotEqual(state["story_lifecycle"]["US-002"]["status"], "Stale")
        refreshed = json.loads((layout.artifact_path(self.ws, "implementation_readiness")).read_text(encoding="utf-8"))
        status_by_unit = {story["source_unit"]: story["story_status"] for story in refreshed["stories"] if story.get("source_unit")}
        self.assertEqual(status_by_unit[changed_unit], "Stale")
        self.assertNotEqual(status_by_unit[unchanged_unit], "Stale")

    def test_slice_plan_warns_by_default_for_missing_dor(self) -> None:
        plan = json.loads((layout.artifact_path(self.ws, "slice_plan_json")).read_text(encoding="utf-8"))
        gate = plan["pre_handoff_gate"]
        self.assertFalse(gate["strict"])
        self.assertEqual(gate["verdict"], "WARN")
        self.assertTrue(gate["warnings"])
        self.assertIn("## Pre-Handoff Gate", (layout.artifact_path(self.ws, "slice_plan_md")).read_text(encoding="utf-8"))

    def test_strict_pre_handoff_gate_blocks_backlog_handoff(self) -> None:
        config = self.ws / layout.rel("config")
        config.write_text(
            config.read_text(encoding="utf-8") + "\nbacklog_gate:\n  threshold: 1.0\n  strict: true\n",
            encoding="utf-8",
        )
        self.assertEqual(main(["backlog", "HOOKS"]), 4)  # IMP-302: gate refusal

    def test_backlog_privacy_scan_warns_by_default_without_blocking(self) -> None:
        story_path = layout.artifact_path(self.ws, "backlog_item", name="US-001")
        story_path.write_text(story_path.read_text(encoding="utf-8") + "\nOwner contact: analyst@example.org\n", encoding="utf-8")

        stderr = StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(main(["quality", "HOOKS"]), 0)
        self.assertIn("Backlog privacy scan warning", stderr.getvalue())

        self.assertEqual(main(["health", "HOOKS"]), 0)
        health = json.loads((layout.artifact_path(self.ws, "health_report_json")).read_text(encoding="utf-8"))
        self.assertEqual(health["verdict"], "CLEAN")
        self.assertTrue(any("Backlog privacy scan finding" in warning for warning in health["warnings"]))

    def test_backlog_privacy_scan_blocks_when_opted_in(self) -> None:
        config = self.ws / layout.rel("config")
        config.write_text(config.read_text(encoding="utf-8") + "\nprivacy_scan:\n  mode: block\n", encoding="utf-8")
        story_path = layout.artifact_path(self.ws, "backlog_item", name="US-001")
        story_path.write_text(story_path.read_text(encoding="utf-8") + "\npassword: super-secret\n", encoding="utf-8")

        self.assertEqual(main(["quality", "HOOKS"]), 4)  # IMP-302: gate refusal

    def test_backlog_privacy_scan_off_suppresses_scan(self) -> None:
        config = self.ws / layout.rel("config")
        config.write_text(config.read_text(encoding="utf-8") + "\nprivacy_scan:\n  mode: off\n", encoding="utf-8")
        story_path = layout.artifact_path(self.ws, "backlog_item", name="US-001")
        story_path.write_text(story_path.read_text(encoding="utf-8") + "\nAPI: https://private.internal.test/v1\n", encoding="utf-8")

        stderr = StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(main(["quality", "HOOKS"]), 0)
        self.assertNotIn("Backlog privacy scan", stderr.getvalue())

        self.assertEqual(main(["health", "HOOKS"]), 0)
        health = json.loads((layout.artifact_path(self.ws, "health_report_json")).read_text(encoding="utf-8"))
        self.assertFalse(any("Backlog privacy scan finding" in warning for warning in health["warnings"]))


if __name__ == "__main__":
    unittest.main()
