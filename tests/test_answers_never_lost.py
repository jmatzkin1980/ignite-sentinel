"""IMP-322: an answer is never dropped without a word.

The independent review found three answers that vanished with exit 0: an answer written
as indented bullets under `- Answer:` (the format the gap itself asks for), the first
answer of a file saved with a UTF-8 BOM, and an answer under a gap id that is not in
gaps.md. It also found that a gap closed without `Evidence or reference` was only flagged
in the command's JSON, not in the stored report.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from sentinel.core import layout
from sentinel.core.paths import workspace_path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, run_ok  # noqa: E402

from sentinel.gaps import parse_gap_responses  # noqa: E402

PROJECT = "ANSW"

RAW = """# Operations Risk Dashboard

Objective: let operations leads review risk queues before the daily meeting.

Users: operations leads.

Scope: a read-only dashboard for the current quarter.
"""

ACCEPTANCE = (
    "### GAP-ACCEPTANCE\n"
    "- Answer: When a queue has cases above the SLA threshold, the dashboard shall mark the queue as high risk.\n"
    "- Owner / source: Client workshop\n"
    "- Evidence or reference: Synthetic workshop notes\n"
    "- Decision status: confirmed\n"
)


class ParserTests(unittest.TestCase):
    def test_bulleted_answer_is_read(self):
        block = (
            "### GAP-SCOPE\n"
            "- Answer:\n"
            "  - In scope: the read-only dashboard\n"
            "  - Out of scope: editing tickets\n"
            "- Owner / source: Product owner\n"
            "- Evidence or reference: Kickoff minutes\n"
            "- Decision status: confirmed\n"
        )
        answer = parse_gap_responses(block)["GAP-SCOPE"]["answer"]
        self.assertIn("In scope: the read-only dashboard", answer)
        self.assertIn("Out of scope: editing tickets", answer)

    def test_single_line_fields_are_unchanged(self):
        response = parse_gap_responses(ACCEPTANCE)["GAP-ACCEPTANCE"]
        self.assertEqual(response["owner"], "Client workshop")
        self.assertEqual(response["decision_status"], "confirmed")
        self.assertNotIn("sections", response)

    def test_repeated_section_is_merged_not_overwritten(self):
        # IMP-370: a second `### GAP-X` section used to replace the first one.
        second = ACCEPTANCE.replace(
            "When a queue has cases above the SLA threshold, the dashboard shall mark the queue as high risk.",
            "While a queue is high risk, the dashboard shall show it first.",
        ).replace("Client workshop", "Operations lead")
        response = parse_gap_responses(ACCEPTANCE + "\n" + second)["GAP-ACCEPTANCE"]
        self.assertIn("shall mark the queue as high risk.", response["answer"])
        self.assertIn("While a queue is high risk", response["answer"])
        self.assertEqual(response["owner"], "Client workshop; Operations lead")
        self.assertEqual(response["decision_status"], "confirmed")
        self.assertEqual(response["sections"], "2")
        self.assertNotIn("conflicting_status", response)

    def test_repeated_sections_with_different_statuses_are_flagged(self):
        pending = ACCEPTANCE.replace("confirmed", "pending")
        response = parse_gap_responses(ACCEPTANCE + "\n" + pending)["GAP-ACCEPTANCE"]
        self.assertEqual(response["decision_status"], "confirmed; pending")
        self.assertEqual(response["conflicting_status"], "yes")


class EarsStatementTests(unittest.TestCase):
    def test_several_ears_sentences_each_become_a_statement(self):
        from sentinel.gap_resolution import ears_statements

        answer = ("When a claim is submitted, the system shall show its reference number. "
                  "If the policy system is down, then the system shall retry the lookup.; "
                  "While a claim is under review, the system shall show its status. Agreed in the workshop.")
        statements = ears_statements(answer)
        self.assertEqual([pattern for _, pattern in statements], ["event", "unwanted", "state"])
        self.assertEqual(statements[0][0], "When a claim is submitted, the system shall show its reference number.")
        self.assertTrue(statements[2][0].endswith("Agreed in the workshop."))

    def test_one_ears_sentence_keeps_the_whole_answer(self):
        from sentinel.gap_resolution import ears_statements

        answer = "When a claim is submitted, the system shall show its reference number. The client agreed."
        self.assertEqual(ears_statements(answer), [(answer, "event")])
        self.assertEqual(ears_statements("Prose only, no EARS here."), [])


class ResolveGapsTests(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        root = Path.cwd()
        (root / "raw.md").write_text(RAW, encoding="utf-8")
        run_ok(["init", PROJECT, "--brief-version", "1"])
        run_ok(["ingest", PROJECT, "--source", str(root / "raw.md")])

    def resolve(self, name: str, text: str, encoding: str = "utf-8") -> dict:
        path = self.temp / name
        path.write_text(text, encoding=encoding)
        return json.loads(run_ok(["resolve-gaps", PROJECT, "--source", str(path)]))

    def test_bom_file_keeps_its_first_answer(self):
        result = self.resolve("bom.md", ACCEPTANCE, encoding="utf-8-sig")
        self.assertIn("GAP-ACCEPTANCE", result["closed"])

    def test_unknown_gap_id_is_reported(self):
        typo = ACCEPTANCE.replace("GAP-ACCEPTANCE", "GAP-ACCEPTANCES")
        result = self.resolve("typo.md", typo)
        self.assertEqual(result["unknown_gap_ids"], ["GAP-ACCEPTANCES"])
        self.assertTrue(any("GAP-ACCEPTANCES" in finding for finding in result["closure_findings"]))

    def test_two_ears_sentences_in_one_answer_become_two_requirements(self):
        # IMP-370: the whole answer became one REQ-EARS row; a repeated section kept only the last.
        two = ACCEPTANCE.replace(
            "the dashboard shall mark the queue as high risk.",
            "the dashboard shall mark the queue as high risk. "
            "While a queue is high risk, the dashboard shall show it first.",
        )
        third = ACCEPTANCE.replace(
            "When a queue has cases above the SLA threshold, the dashboard shall mark the queue as high risk.",
            "If the metrics feed is late, then the dashboard shall show the last refresh time.",
        )
        result = self.resolve("two-ears.md", two + "\n" + third)
        self.assertIn("GAP-ACCEPTANCE", result["closed"])
        self.assertIn("GAP-ACCEPTANCE: answered in 2 sections; the answers were merged into one.", result["closure_findings"])
        requirements = (layout.artifact_path(workspace_path(PROJECT, self.temp), "requirements")).read_text(encoding="utf-8")
        rows = [line for line in requirements.splitlines() if line.startswith("| REQ-EARS-")]
        self.assertEqual(len(rows), 3, rows)
        self.assertIn("| event | When a queue has cases above the SLA threshold", rows[0])
        self.assertIn("| state | While a queue is high risk", rows[1])
        self.assertIn("| unwanted | If the metrics feed is late", rows[2])

    def test_findings_are_in_the_stored_report(self):
        no_evidence = ACCEPTANCE.replace("Synthetic workshop notes", "")
        result = self.resolve("noevidence.md", no_evidence)
        self.assertIn("GAP-ACCEPTANCE", result["closed"])
        report = Path(result["path"]).read_text(encoding="utf-8")
        self.assertIn("## Findings", report)
        self.assertIn("closed without a citation", report)


if __name__ == "__main__":
    unittest.main()
