from __future__ import annotations

import json
import sys
import unittest
from hashlib import sha256
from pathlib import Path

from sentinel.cli import main
from sentinel.core import layout
from sentinel.core.paths import workspace_path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, build_matured_workspace, gap_acceptance_answer  # noqa: E402


RAW = """# Operations Risk Dashboard

Objective: let operations leads review risk queues before the daily meeting.

Users: operations leads.

In scope: read-only risk dashboard for open queues.
"""

EARS = "When queue metrics are available, the system shall display open risk queues."


class StoryStatusTests(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace("STATUS", RAW, gap_acceptance_answer(EARS))

    def setUp(self):
        super().setUp()
        self.ws = workspace_path("STATUS", self.temp)

    def add_peer_story(self, story_id: str, source_unit: str, domain: str | None = None) -> None:
        readiness_path = layout.artifact_path(self.ws, "implementation_readiness")
        readiness = json.loads(readiness_path.read_text(encoding="utf-8"))
        peer = {
            **readiness["stories"][0],
            "story_id": story_id,
            "source_unit": source_unit,
            "trace": ["REQ-001", "PRD-001", "SPEC-001", source_unit],
            "story_status": "Draft",
        }
        if domain is not None:
            peer["domain"] = domain
        readiness["stories"].append(peer)
        readiness_path.write_text(json.dumps(readiness, indent=2, ensure_ascii=False), encoding="utf-8")

        story_text = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        story_text = story_text.replace("US-001", story_id).replace("SPEC-U-001", source_unit)
        (layout.artifact_path(self.ws, "backlog_dir") / f"{story_id}.md").write_text(story_text, encoding="utf-8")

        state_path = self.ws / layout.rel("state")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["story_lifecycle"][story_id] = {"status": "Draft", "owner": ""}
        state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

    def test_story_status_updates_state_frontmatter_and_trace(self):
        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Ready", "--owner", "Delivery Lead"]),
            0,
        )

        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertEqual(state["story_lifecycle"]["US-001"]["status"], "Ready")
        self.assertEqual(state["story_lifecycle"]["US-001"]["owner"], "Delivery Lead")
        freeze = state["acceptance_criteria_freezes"]["US-001"]
        self.assertEqual(freeze["version"], 1)
        self.assertEqual(freeze["trigger"], "/story-status --set Ready")
        self.assertTrue(freeze["items"][0]["criterion"].startswith("Given "))
        story = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        self.assertIn("status: Ready", story)
        self.assertIn('owner: "Delivery Lead"', story)
        self.assertIn("## Lifecycle", story)
        graph = (layout.artifact_path(self.ws, "graph")).read_text(encoding="utf-8")
        self.assertIn('"type": "story_status_change"', graph)
        self.assertIn('"relation": "updates_story_status"', graph)
        board = (layout.artifact_path(self.ws, "backlog_board")).read_text(encoding="utf-8")
        self.assertIn("# Backlog Board - STATUS", board)
        self.assertIn("| 1 | 1 | 100.0% | 0.0%", board)
        log = (layout.artifact_path(self.ws, "command_protocol_log")).read_text(encoding="utf-8")
        self.assertIn("`story-status`", log)
        self.assertFalse(state["story_gates"]["US-001"]["dor"]["passed"])
        self.assertTrue(state["story_gates"]["US-001"]["dor"]["missing"])

    def test_strict_backlog_gate_blocks_ready_when_dor_missing(self):
        config = self.ws / layout.rel("config")
        config.write_text(
            config.read_text(encoding="utf-8") + "\nbacklog_gate:\n  threshold: 1.0\n  strict: true\n",
            encoding="utf-8",
        )

        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Ready", "--owner", "Delivery Lead"]),
            4,  # IMP-302: gate refusal
        )
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertEqual(state["story_lifecycle"]["US-001"]["status"], "Draft")

    def test_dod_evidence_is_registered_and_traced(self):
        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Ready", "--owner", "Delivery Lead"]),
            0,
        )
        self.assertEqual(main(["story-status", "STATUS", "--story", "US-001", "--set", "In Progress"]), 0)
        self.assertEqual(main(["story-status", "STATUS", "--story", "US-001", "--set", "In Review"]), 0)
        evidence = self.temp / "acceptance.md"
        evidence.write_text("Fail-to-pass and pass-to-pass evidence for US-001 is green.", encoding="utf-8")

        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Done", "--evidence", str(evidence)]),
            0,
        )

        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        entries = state["story_acceptance_evidence"]["US-001"]
        self.assertTrue(entries[0]["path"].startswith(layout.rel("acceptance_evidence_dir", name="US-001-")))
        graph = (layout.artifact_path(self.ws, "graph")).read_text(encoding="utf-8")
        self.assertIn('"type": "story_acceptance_evidence"', graph)
        self.assertIn('"relation": "acceptance_evidence_for"', graph)

    def test_story_status_rejects_illegal_transition(self):
        self.assertEqual(main(["story-status", "STATUS", "--story", "US-001", "--set", "Done"]), 3)  # IMP-302: invalid input
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertEqual(state["story_lifecycle"]["US-001"]["status"], "Draft")

    # IMP-369: these two tests asserted the IMP-133 "activity divergence" rule (a story moving
    # to In Progress marked the Draft/Ready stories of its spec unit, or else its domain, Stale).
    # A sibling's progress changes no source and no spec, and the rule left health DIRTY on
    # almost every sprint step, so it is gone. Stale stays reserved for a real change (see
    # test_backlog_hooks: a /sync touching a spec unit marks only the stories built from it).
    def test_story_progress_leaves_a_shared_source_unit_peer_alone(self):
        self.add_peer_story("US-002", "SPEC-U-001")
        self._move_us001_to_in_progress()
        self._assert_peer_untouched()

    def test_story_progress_leaves_a_domain_peer_alone(self):
        readiness = json.loads((layout.artifact_path(self.ws, "implementation_readiness")).read_text(encoding="utf-8"))
        self.add_peer_story("US-002", "SPEC-U-002", domain=readiness["stories"][0]["domain"])
        self._move_us001_to_in_progress()
        self._assert_peer_untouched()

    def _move_us001_to_in_progress(self) -> None:
        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Ready", "--owner", "Delivery Lead"]),
            0,
        )
        self.assertEqual(main(["story-status", "STATUS", "--story", "US-001", "--set", "In Progress"]), 0)

    def _assert_peer_untouched(self) -> None:
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertEqual(state["story_lifecycle"]["US-001"]["status"], "In Progress")
        self.assertEqual(state["story_lifecycle"]["US-002"]["status"], "Draft")
        readiness = json.loads((layout.artifact_path(self.ws, "implementation_readiness")).read_text(encoding="utf-8"))
        peer_item = next(item for item in readiness["stories"] if item["story_id"] == "US-002")
        self.assertEqual(peer_item["story_status"], "Draft")
        self.assertNotIn("staleness", peer_item)

    def test_story_status_keeps_health_clean(self):
        # IMP-369: the CHG and EV nodes /story-status creates are indexed by the command
        # itself; /health used to report "CHG-00N is not indexed in memory." until /reindex.
        from sentinel.health import run_health

        self.assertEqual(run_health("STATUS")["verdict"], "CLEAN")
        self._move_us001_to_in_progress()
        self.assertEqual(main(["story-status", "STATUS", "--story", "US-001", "--set", "In Review"]), 0)
        evidence = self.temp / "acceptance.md"
        evidence.write_text("Demo on 22 March: the queue list showed every open risk queue.", encoding="utf-8")
        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Done", "--evidence", str(evidence)]), 0
        )
        report = run_health("STATUS")
        self.assertEqual(report["verdict"], "CLEAN", report["findings"])

    def test_backlog_regeneration_preserves_story_lifecycle(self):
        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Ready", "--owner", "Delivery Lead"]),
            0,
        )
        self.assertEqual(main(["backlog", "STATUS"]), 0)

        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertEqual(state["story_lifecycle"]["US-001"]["status"], "Ready")
        self.assertEqual(state["story_lifecycle"]["US-001"]["owner"], "Delivery Lead")
        story = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        self.assertIn("status: Ready", story)
        self.assertIn('owner: "Delivery Lead"', story)
        readiness = json.loads((layout.artifact_path(self.ws, "implementation_readiness")).read_text(encoding="utf-8"))
        self.assertEqual(readiness["stories"][0]["story_status"], "Ready")
        self.assertEqual(readiness["stories"][0]["owner"], "Delivery Lead")

    def test_backlog_regeneration_records_acceptance_delta_after_freeze(self):
        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Ready", "--owner", "Delivery Lead"]),
            0,
        )
        state_path = self.ws / layout.rel("state")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        frozen = state["acceptance_criteria_freezes"]["US-001"]["items"][0]
        frozen["criterion"] = "Given previous approved behavior, When backlog regenerates, Then the delta is explicit."
        fingerprint = f"{frozen['id']}\n{frozen['classification']}\n{frozen['criterion']}"
        frozen["hash"] = sha256(fingerprint.encode("utf-8")).hexdigest()
        state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

        self.assertEqual(main(["backlog", "STATUS"]), 0)

        report = (layout.artifact_path(self.ws, "ac_deltas")).read_text(encoding="utf-8")
        self.assertIn("changed", report)
        self.assertIn("previous approved behavior", report)
        self.assertIn("queue metrics", report)
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(state["acceptance_criteria_deltas"][-1]["delta_count"], 1)
        graph = (layout.artifact_path(self.ws, "graph")).read_text(encoding="utf-8")
        self.assertIn('"type": "acceptance_criteria_delta"', graph)

    def test_story_with_domain_context_passes_dor(self):
        (layout.artifact_path(self.ws, "raw_technology_context", name="tech.md")).write_text(
            "Execution commands: run pytest. Critical surfaces: risk dashboard module and queue metrics API. "
            "Engineering practices: preserve trace IDs and validate queue failures.",
            encoding="utf-8",
        )
        (layout.artifact_path(self.ws, "raw_quality_context", name="quality.md")).write_text(
            "Quality evidence: fail-to-pass, pass-to-pass and acceptance evidence must cover queue metrics.",
            encoding="utf-8",
        )
        self.assertEqual(main(["reindex", "STATUS"]), 0)
        self.assertEqual(main(["backlog", "STATUS"]), 0)
        self.assertEqual(
            main(["story-status", "STATUS", "--story", "US-001", "--set", "Ready", "--owner", "Delivery Lead"]),
            0,
        )

        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertTrue(state["story_gates"]["US-001"]["dor"]["passed"])
        story = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        self.assertIn("**DoR Gate:** Passed.", story)


if __name__ == "__main__":
    unittest.main()
