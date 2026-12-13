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

Objective: operations leads review risk queues before the daily meeting.
Users: operations leads.
In scope: read-only dashboard for open queues.
"""

EARS = "When queue metrics are available, the system shall display open risk queues."


class GateOverrideDecisionTests(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace("OVERRIDE", RAW, gap_acceptance_answer(EARS, evidence_label="Evidence reference"))

    def setUp(self) -> None:
        super().setUp()
        self.ws = workspace_path("OVERRIDE", self.temp)

    def test_backlog_status_without_override_creates_no_gate_decision_register(self) -> None:
        self.assertEqual(main(["backlog-status", "OVERRIDE"]), 0)
        self.assertFalse((layout.artifact_path(self.ws, "gate_overrides_dir")).exists())

    def test_backlog_status_override_records_rationale(self) -> None:
        quote = self.quoted_line(layout.artifact_path(self.ws, "backlog_item", name="US-001"), "queue")
        source = self.write_override(
            "DEC-BACKLOG-DOR-OVERRIDE",
            "Proceed with backlog review even though DoR blockers remain visible.",
            quote,
            stem="backlog-status-override",
        )
        self.assertEqual(main(["backlog-status", "OVERRIDE", "--override", str(source)]), 0)
        self.assert_gate_override("backlog-status", "DEC-BACKLOG-DOR-OVERRIDE")

    def test_quality_override_records_rationale_without_changing_command_success(self) -> None:
        story_path = layout.artifact_path(self.ws, "backlog_item", name="US-001")
        story_text = story_path.read_text(encoding="utf-8")
        story_path.write_text(
            "\n".join(line for line in story_text.splitlines() if not line.startswith("| AC-")),
            encoding="utf-8",
        )
        quote = self.quoted_line(layout.artifact_path(self.ws, "brief"), "queue")
        source = self.write_override(
            "DEC-QUALITY-UNDER-THRESHOLD",
            "Proceed with implementation planning while the story quality audit remains below PASS.",
            quote,
            stem="quality-override",
        )
        self.assertEqual(main(["quality", "OVERRIDE", "--override", str(source)]), 0)
        self.assert_gate_override("quality", "DEC-QUALITY-UNDER-THRESHOLD")

    def test_validate_override_records_rationale_but_keeps_invalid_exit_code(self) -> None:
        (self.ws / layout.rel("config")).unlink()
        quote = self.quoted_line(layout.artifact_path(self.ws, "brief"), "queue")
        source = self.write_override(
            "DEC-VALIDATE-CONFIG-OVERRIDE",
            "Proceed with the structural review while configuration remediation is tracked separately.",
            quote,
            stem="validate-override",
        )
        self.assertEqual(main(["validate", "OVERRIDE", "--override", str(source)]), 5)  # IMP-302: unfavourable verdict
        self.assert_gate_override("validate", "DEC-VALIDATE-CONFIG-OVERRIDE")

    def write_override(self, decision_id: str, decision: str, evidence: str, *, stem: str) -> Path:
        path = self.temp / f"{stem}.json"
        path.write_text(
            json.dumps(
                {
                    "decisions": [
                        {
                            "id": decision_id,
                            "title": decision_id.replace("DEC-", "").replace("-", " ").title(),
                            "lens": "product",
                            "risk": "high",
                            "reversibility": "hard-to-reverse",
                            "decision": decision,
                            "evidence": evidence,
                            "consequence": "Downstream agents must keep the gate failure visible while the team proceeds.",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        return path

    def assert_gate_override(self, gate: str, decision_id: str) -> None:
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        entries = state.get("gate_override_decisions", [])
        self.assertTrue(entries)
        self.assertEqual(entries[-1]["gate"], gate)
        register = (layout.artifact_path(self.ws, "gate_overrides_dir", name="decision_register.md")).read_text(encoding="utf-8")
        report_dir = layout.artifact_path(self.ws, "gate_overrides_dir")
        reports = sorted(report_dir.glob(f"{gate}-override-report*.md"))
        self.assertTrue(reports)
        self.assertIn(decision_id, register)
        self.assertIn(f"Gate: `/{gate}`", reports[-1].read_text(encoding="utf-8"))

    def quoted_line(self, path: Path, token: str) -> str:
        for line in path.read_text(encoding="utf-8").splitlines():
            if token.lower() in line.lower():
                return line.strip()
        self.fail(f"Could not find token {token!r} in {path}")


if __name__ == "__main__":
    unittest.main()
