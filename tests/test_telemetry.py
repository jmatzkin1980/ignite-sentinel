"""Tests for maturation-cycle telemetry (IMP-028).

After two /resolve-gaps rounds, /status (and /maturity) expose: number of
resolve iterations, closed-gap split by provenance, count of open blocking gaps,
and the age (in rounds) of the oldest surviving blocking gap. Fields are additive
and optional.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from sentinel.cli import main
from sentinel.discovery import parse_gap_rows
from sentinel.gap_resolution import classify_resolution_source, resolve_gaps
from sentinel.maturity import maturation_telemetry
from sentinel.status import project_status
from sentinel.sync import sync_change
from sentinel.core import layout
from sentinel.core.paths import workspace_path

RAW = "# Ops Dashboard\n\nWe need a dashboard for the operations team to see queue risk.\n"


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        src = self.temp / "raw.md"
        src.write_text(RAW, encoding="utf-8")
        self.assertEqual(main(["init", "TEL", "--brief-version", "1"]), 0)
        self.assertEqual(main(["ingest", "TEL", "--source", str(src)]), 0)
        self.ws = workspace_path("TEL", self.temp)

    def tearDown(self):
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def _gap_ids(self):
        gaps = parse_gap_rows((layout.artifact_path(self.ws, "gaps")).read_text(encoding="utf-8"))
        return [g["id"] for g in gaps if g["id"] != "NONE"]

    def _answer(self, gap_id, name, owner="Ops"):
        path = self.temp / f"{name}.md"
        path.write_text(
            f"### {gap_id} - x\n"
            f"- Answer: The operations lead confirmed this scope and ownership in the workshop.\n"
            f"- Owner / source: {owner}\n- Evidence or reference: Workshop\n- Decision status: confirmed\n",
            encoding="utf-8",
        )
        return path

    def test_two_rounds_telemetry(self):
        ids = self._gap_ids()
        self.assertGreaterEqual(len(ids), 2)
        resolve_gaps("TEL", self._answer(ids[0], "r1"))
        resolve_gaps("TEL", self._answer(ids[1], "r2"))

        tel = maturation_telemetry("TEL")
        self.assertEqual(tel["resolve_iterations"], 2)
        self.assertGreaterEqual(tel["closed_total"], 1)
        self.assertIn("checklist", tel["closed_by_origin"])
        # Some blocking gaps remain unanswered, so the age proxy equals the rounds run.
        if tel["open_blocking_gaps"]:
            self.assertEqual(tel["oldest_blocking_age_rounds"], 2)

    def test_status_surfaces_telemetry(self):
        resolve_gaps("TEL", self._answer(self._gap_ids()[0], "r1"))
        status = project_status("TEL")
        self.assertIn("maturation_telemetry", status["maturity_metrics"])
        self.assertEqual(status["maturity_metrics"]["maturation_telemetry"]["resolve_iterations"], 1)

    def test_closed_split_by_client_domain_and_inference_source(self):
        ids = self._gap_ids()
        self.assertGreaterEqual(len(ids), 3)
        resolve_gaps("TEL", self._answer(ids[0], "client", owner="Client product owner"))
        resolve_gaps("TEL", self._answer(ids[1], "domain", owner="Technology architect"))
        resolve_gaps("TEL", self._answer(ids[2], "inference", owner="Sentinel inference"))

        tel = maturation_telemetry("TEL")
        self.assertEqual(tel["closed_by_response_source"]["client"], 1)
        self.assertEqual(tel["closed_by_response_source"]["domain"], 1)
        self.assertEqual(tel["closed_by_response_source"]["inference"], 1)
        self.assertEqual(tel["closed_by_response_source_pct"]["client"], 0.333)

    def test_sync_does_not_reopen_closed_gaps_when_workspace_context_still_answers_them(self):
        ids = self._gap_ids()
        self.assertIn("GAP-USERS", ids)
        resolve_gaps("TEL", self._answer("GAP-USERS", "users", owner="Client product owner"))

        change = self.temp / "late-change.md"
        change.write_text("We need a dashboard for queue risk. Acceptance remains undefined.", encoding="utf-8")
        result = sync_change("TEL", change, "late clarification", kind="answers")
        self.assertNotIn("GAP-USERS", result["closed_gaps_detected_again"])

        tel = maturation_telemetry("TEL")
        self.assertEqual(tel["reopened_by_sync_total"], 0)
        self.assertNotIn("GAP-USERS", tel["reopened_by_sync_gap_ids"])


class ResolutionSourceClassificationTests(unittest.TestCase):
    """The answer file's folder must not decide who answered (CI flake: a
    `mkdtemp` name like `/tmp/tmpqa3k_x9z` turned a client answer into `domain`)."""

    def test_directory_of_the_answer_file_is_ignored(self):
        for folder in ("/tmp/tmpqa3k_x9z", "/home/ci/techdebt", "/srv/agents"):
            source = Path(folder) / "client.md"
            self.assertEqual(classify_resolution_source("Client product owner", "Workshop", source), "client", folder)

    def test_tokens_match_at_word_start_not_inside_words(self):
        self.assertEqual(classify_resolution_source("Aqua Retail sponsor"), "client")
        self.assertEqual(classify_resolution_source("Fintech partner"), "client")

    def test_owner_evidence_and_file_name_still_classify(self):
        self.assertEqual(classify_resolution_source("UX Designer"), "domain")
        self.assertEqual(classify_resolution_source("QA lead"), "domain")
        self.assertEqual(classify_resolution_source("Sentinel inference"), "inference")
        self.assertEqual(classify_resolution_source("Ops", "", Path("/x/architecture-answers.md")), "domain")
        self.assertEqual(classify_resolution_source("Ops", "", Path("/x/client_qa.md")), "domain")


if __name__ == "__main__":
    unittest.main()
