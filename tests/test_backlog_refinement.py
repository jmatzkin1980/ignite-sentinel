"""Tests for IMP-059 sanctioned backlog refinement."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

from sentinel.cli import main
from sentinel.core import layout
from sentinel.core.paths import workspace_path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, build_matured_workspace, gap_acceptance_answer  # noqa: E402


RAW = """# Operations Risk Dashboard

Objective: let operations leads review risk queues before the daily meeting.

Users: operations leads.

In scope: read-only risk dashboard for open queues. Out of scope: editing cases.

Metric: reduce manual preparation by 30 percent in the first release month.
"""

EARS = "When queue metrics are available, the system shall display open risk queues."


class BacklogRefinementTests(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace("BREF", RAW, gap_acceptance_answer(EARS))

    def setUp(self):
        super().setUp()
        self.raw = self.temp / "raw.md"
        self.ws = workspace_path("BREF", self.temp)

    def _draft(self, payload: dict) -> Path:
        path = self.temp / "refine.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_valid_refinement_merges_origin_agent_proposal(self):
        draft = {
            "proposals": [
                {
                    "id": "BREF-001",
                    "kind": "reslice",
                    "target_stories": ["US-001"],
                    "source_units": ["SPEC-U-001"],
                    "slicing_pattern": "Data / External Dependency",
                    "recommendation": "Keep this story focused on the confirmed queue metrics dependency.",
                    "rationale": "The Spec Unit names queue metrics as the observable trigger and response.",
                    "citations": [EARS],
                }
            ]
        }

        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(self._draft(draft))]), 0)

        epic = (layout.artifact_path(self.ws, "backlog_item", name="EPIC-001")).read_text(encoding="utf-8")
        story = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        self.assertIn("## Agent Backlog Refinements", epic)
        self.assertIn("Origin: agent", epic)
        self.assertIn("BREF-001", story)
        report = (layout.artifact_path(self.ws, "refinement_report")).read_text(encoding="utf-8")
        self.assertIn("BREF-001", report)
        accepted = json.loads((layout.artifact_path(self.ws, "accepted_refinements")).read_text(encoding="utf-8"))
        self.assertEqual(accepted[0]["origin"], "agent")
        graph = (layout.artifact_path(self.ws, "graph")).read_text(encoding="utf-8")
        self.assertIn('"type": "backlog_refinement"', graph)
        self.assertIn('"relation": "refined_by"', graph)
        self.assertIn('"relation": "proposes_refinement_for"', graph)

    def test_same_file_twice_adds_nothing_and_a_new_default_id_is_renumbered(self):
        # IMP-370: the same file appended a second BREF-001 row.
        proposal = {
            "kind": "reslice",
            "target_stories": ["US-001"],
            "source_units": ["SPEC-U-001"],
            "recommendation": "Keep this story focused on the confirmed queue metrics dependency.",
            "rationale": "The Spec Unit names queue metrics as the observable trigger and response.",
            "citations": [EARS],
        }
        draft = self._draft({"proposals": [proposal]})
        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(draft)]), 0)
        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(draft)]), 0)
        accepted_path = layout.artifact_path(self.ws, "accepted_refinements")
        self.assertEqual([item["id"] for item in json.loads(accepted_path.read_text(encoding="utf-8"))], ["BREF-001"])
        epic = (layout.artifact_path(self.ws, "backlog_item", name="EPIC-001")).read_text(encoding="utf-8")
        self.assertEqual(epic.count("| `BREF-001` |"), 1)

        other = dict(proposal, recommendation="Split the dashboard view from the queue metrics feed.")
        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(self._draft({"proposals": [other]}))]), 0)
        ids = [item["id"] for item in json.loads(accepted_path.read_text(encoding="utf-8"))]
        self.assertEqual(ids, ["BREF-001", "BREF-002"])

    def test_refinement_merges_discarded_alternative_context(self):
        draft = {
            "proposals": [
                {
                    "id": "BREF-ALT-001",
                    "kind": "reslice",
                    "target_stories": ["US-001"],
                    "source_units": ["SPEC-U-001"],
                    "slicing_pattern": "Data / External Dependency",
                    "recommendation": "Keep story focused on confirmed queue metrics dependency.",
                    "rationale": "The Spec Unit names queue metrics as observable trigger response.",
                    "discarded_alternative": {
                        "option": "Split the dashboard by every queue field immediately.",
                        "reason": "The cited evidence only confirms open queue metrics for the first slice.",
                    },
                    "citations": [EARS],
                }
            ]
        }

        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(self._draft(draft))]), 0)

        accepted = json.loads(
            (layout.artifact_path(self.ws, "accepted_refinements")).read_text(encoding="utf-8")
        )
        self.assertEqual(accepted[0]["discarded_alternative"], draft["proposals"][0]["discarded_alternative"])
        epic = (layout.artifact_path(self.ws, "backlog_item", name="EPIC-001")).read_text(encoding="utf-8")
        story = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        report = (layout.artifact_path(self.ws, "refinement_report")).read_text(encoding="utf-8")
        self.assertIn("Discarded alternative / Alternativa descartada", epic)
        self.assertIn("Split the dashboard by every queue field immediately.", story)
        self.assertIn("Discarded alternative: Split the dashboard", report)

    def test_refinement_rejects_incomplete_discarded_alternative(self):
        draft = {
            "proposals": [
                {
                    "kind": "reslice",
                    "target_stories": ["US-001"],
                    "source_units": ["SPEC-U-001"],
                    "recommendation": "Keep story focused on confirmed queue metrics dependency.",
                    "rationale": "The Spec Unit names queue metrics as observable trigger response.",
                    "discarded_alternative": {
                        "option": "Split the dashboard by every queue field immediately.",
                    },
                    "citations": [EARS],
                }
            ]
        }

        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(self._draft(draft))]), 3)  # IMP-302: invalid input
        report = (layout.artifact_path(self.ws, "refinement_report")).read_text(encoding="utf-8")
        self.assertIn("discarded_alternative requires reason", report)

    def test_refinement_rejects_fabricated_citation(self):
        draft = {
            "proposals": [
                {
                    "kind": "reslice",
                    "target_stories": ["US-001"],
                    "source_units": ["SPEC-U-001"],
                    "recommendation": "Unsupported recommendation.",
                    "rationale": "Unsupported rationale.",
                    "citations": ["not present in local evidence"],
                }
            ]
        }

        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(self._draft(draft))]), 3)  # IMP-302: invalid input
        report = (layout.artifact_path(self.ws, "refinement_report")).read_text(encoding="utf-8")
        self.assertIn("citation not found verbatim", report)

    def test_refinement_accepts_measurable_enabler_candidate(self):
        draft = {
            "proposals": [
                {
                    "id": "BREF-EN-001",
                    "kind": "enabler-candidate",
                    "target_stories": ["US-001"],
                    "source_units": ["SPEC-U-001"],
                    "enables_stories": ["US-001"],
                    "supports_boundary": "Risk dashboard open-queue rendering depends on confirmed queue metrics freshness.",
                    "enabled_capability": "Risk dashboard can render open queues only when queue metrics freshness is confirmed.",
                    "verification_method": "Run a backlog acceptance fixture with current queue metrics and stale queue metrics.",
                    "risk_reduced": "Prevents implementing queue views without a measurable freshness contract.",
                    "objective_evidence": "Acceptance evidence includes current and stale queue metric fixture results.",
                    "recommendation": "Add a cross-cutting queue metrics freshness enabler.",
                    "rationale": "The Spec Unit names queue metrics as the observable trigger for the dashboard.",
                    "citations": [EARS],
                }
            ]
        }

        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(self._draft(draft))]), 0)

        accepted = json.loads(
            (layout.artifact_path(self.ws, "accepted_refinements")).read_text(encoding="utf-8")
        )
        self.assertEqual(accepted[0]["enabled_capability"], draft["proposals"][0]["enabled_capability"])
        self.assertEqual(accepted[0]["verification_method"], draft["proposals"][0]["verification_method"])
        epic = (layout.artifact_path(self.ws, "backlog_item", name="EPIC-001")).read_text(encoding="utf-8")
        self.assertIn("Enabled capability / Capacidad habilitada", epic)
        self.assertIn("Verification / Verificacion", epic)

    def test_refinement_rejects_enabler_without_verification_method(self):
        draft = {
            "proposals": [
                {
                    "kind": "enabler-candidate",
                    "target_stories": ["US-001"],
                    "source_units": ["SPEC-U-001"],
                    "enables_stories": ["US-001"],
                    "supports_boundary": "Risk dashboard open-queue rendering depends on confirmed queue metrics freshness.",
                    "enabled_capability": "Risk dashboard can render open queues only when queue metrics freshness is confirmed.",
                    "risk_reduced": "Prevents implementing queue views without a measurable freshness contract.",
                    "objective_evidence": "Acceptance evidence includes current and stale queue metric fixture results.",
                    "recommendation": "Add a cross-cutting queue metrics freshness enabler.",
                    "rationale": "The Spec Unit names queue metrics as the observable trigger for the dashboard.",
                    "citations": [EARS],
                }
            ]
        }

        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(self._draft(draft))]), 3)  # IMP-302: invalid input
        report = (layout.artifact_path(self.ws, "refinement_report")).read_text(encoding="utf-8")
        self.assertIn("requires verification_method", report)

    def test_refinement_rejects_loose_enabler_boundary(self):
        draft = {
            "proposals": [
                {
                    "kind": "enabler-candidate",
                    "target_stories": ["US-001"],
                    "source_units": ["SPEC-U-001"],
                    "enables_stories": ["US-001"],
                    "supports_boundary": "Generic setup so the internal tool accessible precondition is met.",
                    "enabled_capability": "Risk dashboard can render open queues only when queue metrics freshness is confirmed.",
                    "verification_method": "Run a backlog acceptance fixture with current queue metrics and stale queue metrics.",
                    "risk_reduced": "Generic environment availability.",
                    "objective_evidence": "Environment available.",
                    "recommendation": "Create a broad setup enabler.",
                    "rationale": "This is only a loose precondition.",
                    "citations": [EARS],
                }
            ]
        }

        self.assertEqual(main(["refine-backlog", "BREF", "--source", str(self._draft(draft))]), 3)  # IMP-302: invalid input
        report = (layout.artifact_path(self.ws, "refinement_report")).read_text(encoding="utf-8")
        self.assertIn("loose precondition", report)


if __name__ == "__main__":
    unittest.main()
