"""Tests for IMP-040 sanctioned PRD composition."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from sentinel.cli import main
from sentinel.prd import render_prd_compositions
from sentinel.core import layout
from sentinel.core.paths import workspace_path


RAW = """# Client Request: Support Operations Dashboard

Objective: reduce support leads' weekly review preparation time.

Users: support team leads.

In scope: read-only dashboard for ticket volume and SLA breach risk. Out of scope: editing tickets.

Metric: reduce preparation effort by 30 percent in the first release month.

Acceptance: support leads can identify SLA breach risk queues before the weekly review.
"""


class ComposeLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        self.raw = self.temp / "raw.md"
        self.raw.write_text(RAW, encoding="utf-8")
        self.assertEqual(main(["init", "COMP", "--brief-version", "1"]), 0)
        self.assertEqual(main(["ingest", "COMP", "--source", str(self.raw)]), 0)
        self.assertEqual(main(["brief", "COMP"]), 0)
        self.assertEqual(main(["specs", "COMP"]), 0)
        self.ws = workspace_path("COMP", self.temp)

    def tearDown(self):
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def _draft(self, payload: dict) -> Path:
        path = self.temp / "compose.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_valid_compose_merges_origin_agent_block(self):
        draft = {
            "blocks": [
                {
                    "section": "1",
                    "paragraphs": [
                        {
                            "text": "The PRD narrative can say the dashboard is meant to reduce weekly review preparation effort.",
                            "citations": ["Objective: reduce support leads' weekly review preparation time."],
                        }
                    ],
                }
            ]
        }

        self.assertEqual(main(["compose", "COMP", "--source", str(self._draft(draft))]), 0)

        prd = (layout.artifact_path(self.ws, "prd")).read_text(encoding="utf-8")
        self.assertIn("### Agent Composition", prd)
        self.assertIn("Origin: agent", prd)
        self.assertIn("reduce weekly review preparation effort", prd)
        report = (layout.artifact_path(self.ws, "composition_report")).read_text(encoding="utf-8")
        self.assertIn("COMP-001", report)
        status = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertEqual(status["prd_composition_count"], 1)
        graph = (layout.artifact_path(self.ws, "graph")).read_text(encoding="utf-8")
        self.assertIn('"type": "prd_composition"', graph)
        self.assertIn('"relation": "composed_by"', graph)

    def test_compose_rejects_fabricated_citation(self):
        draft = {
            "blocks": [
                {
                    "section": "1",
                    "paragraphs": [
                        {"text": "Unsupported narrative.", "citations": ["not present in any local evidence"]}
                    ],
                }
            ]
        }
        self.assertEqual(main(["compose", "COMP", "--source", str(self._draft(draft))]), 3)  # IMP-302: invalid input
        report = (layout.artifact_path(self.ws, "composition_report")).read_text(encoding="utf-8")
        self.assertIn("citation not found verbatim", report)

    def test_compose_rejects_pending_section(self):
        draft = {
            "blocks": [
                {
                    "section": "5",
                    "paragraphs": [
                        {
                            "text": "Quality is fully understood.",
                            "citations": ["Metric: reduce preparation effort by 30 percent in the first release month."],
                        }
                    ],
                }
            ]
        }
        self.assertEqual(main(["compose", "COMP", "--source", str(self._draft(draft))]), 3)  # IMP-302: invalid input
        report = (layout.artifact_path(self.ws, "composition_report")).read_text(encoding="utf-8")
        self.assertIn("pending input", report)

    def test_regeneration_discards_block_when_citation_is_no_longer_valid(self):
        comp_dir = layout.artifact_path(self.ws, "compositions_dir")
        comp_dir.mkdir(parents=True, exist_ok=True)
        accepted = [
            {
                "id": "COMP-001",
                "section": "1",
                "origin": "agent",
                "paragraphs": [{"text": "Now stale.", "citations": ["removed evidence"]}],
            }
        ]
        accepted_path = layout.artifact_path(self.ws, "accepted_blocks")
        accepted_path.parent.mkdir(parents=True, exist_ok=True)
        accepted_path.write_text(json.dumps(accepted), encoding="utf-8")
        prd_path = layout.artifact_path(self.ws, "prd")
        prd = prd_path.read_text(encoding="utf-8")

        rendered = render_prd_compositions("COMP", prd)

        self.assertNotIn("Now stale.", rendered)
        report = layout.artifact_path(self.ws, "composition_regeneration_report").read_text(encoding="utf-8")
        self.assertIn("discarded", report.lower())
        self.assertIn("citation not found verbatim", report)


if __name__ == "__main__":
    unittest.main()
