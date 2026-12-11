"""IMP-441 (Task 7): ids of the project commands, `saved_answers`, GAP-FEEDBACK finding, stable semantic-change id."""
from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from sentinel.gap_resolution import saved_response_files, unknown_gap_id_finding
from sentinel.health import pending_suspicious_links
from sentinel.workspace import update_state
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import P, JsonBackend, build_to_backlog, cli, ok, stage
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class TestEventIds(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage(["answers_alta_round2_en.md", "refinement_alta_en.json", "change_request_en.md", "change_answers_en.md"])
        build_to_backlog()
        ok("quality", P)

    def test_project_commands_print_events_and_the_old_ids_stay_valid(self) -> None:
        ref = ok("refine-backlog", P, "--source", "input/refinement_alta_en.json")
        res = ok("resolve-gaps", P, "--source", "input/answers_alta_round2_en.md")
        self.assertRegex(res.json["event_id"], r"^EVT-\d{3}$")
        self.assertNotIn("change_id", res.json)
        self.assertRegex(ref.json["event_id"], r"^EVT-\d{3}$")
        self.assertEqual(ok("validate", P).json["verdict"], "VALID")
        # a 0.43.0 workspace numbered both nodes CHG-nnn: still VALID
        graph = layout.artifact_path(workspace_path(P), "graph")
        text = graph.read_text(encoding="utf-8")
        for event in (res.json["event_id"], ref.json["event_id"]):
            text = text.replace(event, event.replace("EVT", "CHG"))
        graph.write_text(text, encoding="utf-8")
        self.assertEqual(ok("validate", P).json["verdict"], "VALID")

    def test_keys_deprecated_in_0_50_0_are_gone(self) -> None:
        """0.51.0: `resolution_id`, `refinement_id` and `last_change_id` no longer come out; `event_id` / `last_event_id` do."""
        from sentinel.mcp import run_cli

        refine = ok("refine-backlog", P, "--source", "input/refinement_alta_en.json").json
        change = ok("ingest", P, "--source", "input/change_request_en.md", "--change").json["change_id"]
        answer = ok("resolve-gaps", P, "--source", "input/change_answers_en.md", "--change", change).json
        status = ok("status", P, "--full").json
        mcp_status = run_cli(["status", P, "--full"])  # what the sentinel_status tool returns with full=true
        self.assertEqual(mcp_status["exit_code"], 0, mcp_status)
        self.assertRegex(refine["event_id"], r"^EVT-\d{3}$")
        self.assertNotIn("refinement_id", refine)
        self.assertEqual(answer["change_id"], change)
        self.assertRegex(answer["event_id"], r"^EVT-\d{3}$")
        self.assertNotIn("resolution_id", answer)
        for output in (status, mcp_status["output"]):
            self.assertIn("last_event_id", output)
            self.assertNotIn("last_change_id", output)


class TestSavedAnswersAndFindings(unittest.TestCase):
    def test_saved_answers_skip_reports_and_change_responses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            folder = layout.artifact_path(base, "answers_dir")
            folder.mkdir(parents=True)
            for name in ("a.md", "b.md", "a_gap_resolution_report.md"):
                (folder / name).write_text("x", encoding="utf-8")
            (base / layout.rel("state")).parent.mkdir(parents=True, exist_ok=True)
            (base / layout.rel("state")).write_text(json.dumps(
                {"changes": {"CHG-001": {"responses": [layout.rel("answers_dir", name="b.md")]}}}), encoding="utf-8")
            self.assertEqual([Path(p).name for p in saved_response_files(base)], ["a.md"])

    def test_feedback_and_unknown_gap_findings_in_both_languages(self) -> None:
        self.assertIn("/implementation-feedback P --source FILE", unknown_gap_id_finding("P", "GAP-FEEDBACK-001", "en"))
        self.assertIn("pregunta de feedback de implementación", unknown_gap_id_finding("P", "GAP-FEEDBACK-001", "es"))
        self.assertIn("no está en gaps.md", unknown_gap_id_finding("P", "GAP-X", "es"))
        self.assertIn("not in gaps.md", unknown_gap_id_finding("P", "GAP-X", "en"))


class TestStableSemanticId(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage(["answers_alta_round2_en.md"])
        build_to_backlog()

    @staticmethod
    def _marker(change_id: str, at: int) -> dict:
        link = {"from": change_id, "to": "US-001", "relation": "may_impact"}
        return {"change_id": change_id, "count": 1, "links": [link], "recorded_at": "2999-01-01T00:00:00+00:00",
                "recorded_at_ns": at, "downstream_artifacts": []}

    def test_the_oldest_pending_id_is_named_whichever_sync_ran_last(self) -> None:
        # an unreachable future `recorded_at_ns` with no artifacts keeps both pending (legacy-style, nothing regenerated)
        update_state(P, suspicious_trace_links=self._marker("EVT-901", 1),
                     suspicious_trace_links_queue=[self._marker("EVT-902", 2)])
        self.assertEqual(pending_suspicious_links(P)["change_id"], "EVT-901")
        res = cli("trace", P, "--reviewed", "EVT-902")
        self.assertNotEqual(res.code, 0, "/health names EVT-901; EVT-902 is not the one to review yet")
        ok("trace", P, "--reviewed", "EVT-901")
        self.assertEqual(pending_suspicious_links(P)["change_id"], "EVT-902")
        ok("trace", P, "--reviewed", "EVT-902")
        self.assertIsNone(pending_suspicious_links(P))


if __name__ == "__main__":
    unittest.main()
