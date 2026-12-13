from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from sentinel import discovery
import sentinel.gap_resolution as gap_resolution
import sentinel.maturity as maturity
from sentinel.backlog import gates
from sentinel.backlog.gates import blocking_gaps_for_trace
from sentinel.gaps import (
    BLOCKING_GAP_STATUSES,
    GAP_ROW_FIELDS,
    blocking_severities,
    is_blocking,
    parse_gap_answers,
    parse_gap_responses,
    parse_gap_table,
)
from sentinel.health import has_blocking_open_gap, run_health
from sentinel.maturity import evaluate, parse_blocking_gaps
from sentinel.workspace import ensure_workspace
from sentinel.core import layout


class GapContractTests(unittest.TestCase):
    def test_parse_gap_table_matches_discovery_parse_gap_rows(self):
        text = "\n".join(
            [
                "| GAP-001 | product | high | OPEN | REQ-001 | Missing users | Who uses it? | client | quote | agent | pending |",
                "| GAP-002 | tech | medium | CLOSED | REQ-001 | Missing auth | Which IdP? | design | N/A | N/A | Done |",
                "| NOT-GAP | product | high | OPEN | REQ-001 | ignored | ignored | client |",
                "| GAP-003 | short | high | OPEN |",
            ]
        )
        expected = [
            {
                "id": "GAP-001",
                "lens": "product",
                "severity": "high",
                "status": "OPEN",
                "parent": "REQ-001",
                "description": "Missing users",
                "question": "Who uses it?",
                "source": "client",
                "evidence_mention": "quote",
                "origin": "agent",
                "resolution_note": "pending",
            },
            {
                "id": "GAP-002",
                "lens": "tech",
                "severity": "medium",
                "status": "CLOSED",
                "parent": "REQ-001",
                "description": "Missing auth",
                "question": "Which IdP?",
                "source": "design",
                "resolution_note": "Done",
            },
        ]
        self.assertEqual(parse_gap_table(text), expected)
        self.assertEqual(parse_gap_table(text), discovery.parse_gap_rows(text))

    def test_parse_gap_table_strips_backticks_like_existing_contract(self):
        text = "| `GAP-010` | `quality` | `critical` | `ANSWERED` | `REQ-001` | Desc | Q? | Client |\n"
        self.assertEqual(
            parse_gap_table(text),
            [
                {
                    "id": "GAP-010",
                    "lens": "quality",
                    "severity": "critical",
                    "status": "ANSWERED",
                    "parent": "REQ-001",
                    "description": "Desc",
                    "question": "Q?",
                    "source": "Client",
                }
            ],
        )

    def test_parse_gap_table_supports_legacy_rows_only_when_requested(self):
        text = "\n".join(
            [
                "| GAP-001 | high | OPEN | Missing scope |",
                "| GAP-002 | product | medium | PARTIALLY_CLOSED | Missing variant |",
            ]
        )
        self.assertEqual(parse_gap_table(text), [])
        self.assertEqual(
            parse_gap_table(text, include_legacy=True),
            [
                {
                    "id": "GAP-001",
                    "lens": "",
                    "severity": "high",
                    "status": "OPEN",
                    "parent": "",
                    "description": "Missing scope",
                    "question": "",
                    "source": "",
                },
                {
                    "id": "GAP-002",
                    "lens": "product",
                    "severity": "medium",
                    "status": "PARTIALLY_CLOSED",
                    "parent": "",
                    "description": "Missing variant",
                    "question": "",
                    "source": "",
                },
            ],
        )

    def test_parse_blocking_gaps_uses_canonical_predicate_with_legacy_support(self):
        text = "\n".join(
            [
                "| GAP-001 | high | OPEN | Missing scope |",
                "| GAP-002 | product | medium | PARTIALLY_CLOSED | Missing variant |",
                "| GAP-003 | product | low | OPEN | REQ-001 | Missing edge | Q? | Client |",
                "| GAP-004 | product | high | CLOSED | REQ-001 | Already closed | Q? | Client |",
            ]
        )
        self.assertEqual(parse_blocking_gaps(text, {"critical", "high"}), ["GAP-001"])
        self.assertEqual(parse_blocking_gaps(text, {"medium"}), ["GAP-002"])

    def test_blocking_contract_has_single_exported_status_set(self):
        self.assertEqual(GAP_ROW_FIELDS[:4], ("id", "lens", "severity", "status"))
        self.assertIs(gates.BLOCKING_GAP_STATUSES, BLOCKING_GAP_STATUSES)

    def test_blocking_severities_honors_config_with_default_fallback(self):
        self.assertEqual(blocking_severities({}), {"critical", "high"})
        self.assertEqual(
            blocking_severities({"maturity": {"blocking_gap_severities": ["HIGH", "medium", ""]}}),
            {"high", "medium"},
        )
        self.assertEqual(
            blocking_severities({"maturity": {"blocking_gap_severities": "medium"}}),
            {"critical", "high"},
        )

    def test_is_blocking_uses_canonical_predicate(self):
        self.assertTrue(is_blocking({"severity": "HIGH", "status": "OPEN"}, {"high"}))
        self.assertTrue(is_blocking({"severity": "`critical`", "status": "`ANSWERED`"}))
        self.assertFalse(is_blocking({"severity": "medium", "status": "OPEN"}))
        self.assertFalse(is_blocking({"severity": "high", "status": "CLOSED"}))

    def test_backlog_gates_use_canonical_blocking_config(self):
        old_cwd = Path.cwd()
        temp = Path(tempfile.mkdtemp())
        try:
            os.chdir(temp)
            workspace = ensure_workspace("GAPCFG")
            config = workspace / layout.rel("config")
            config.write_text(
                config.read_text(encoding="utf-8").replace(
                    "    - critical\n    - high",
                    "    - MEDIUM",
                ),
                encoding="utf-8",
            )
            gaps_path = layout.artifact_path(workspace, "gaps")
            gaps_path.write_text(
                "| GAP-900 | product | medium | OPEN | REQ-001 | Missing variant | Q? | Client |\n"
                "| GAP-901 | product | high | OPEN | REQ-001 | Missing high | Q? | Client |\n",
                encoding="utf-8",
            )
            self.assertEqual(blocking_gaps_for_trace("GAPCFG", ["GAP-900"]), ["GAP-900"])
            self.assertEqual(blocking_gaps_for_trace("GAPCFG", ["GAP-901"]), [])
        finally:
            os.chdir(old_cwd)
            shutil.rmtree(temp)

    def test_health_and_maturity_honor_same_blocking_gap_config(self):
        old_cwd = Path.cwd()
        temp = Path(tempfile.mkdtemp())
        try:
            os.chdir(temp)
            workspace = ensure_workspace("HEALTHCFG")
            # IMP-311: this test is about severities; a v2 project would also open GAP-BRIEF-PROFILE.
            from sentinel.brief_schema import set_brief_settings

            set_brief_settings("HEALTHCFG", brief_version=1)
            config = workspace / layout.rel("config")
            config.write_text(
                config.read_text(encoding="utf-8").replace(
                    "    - critical\n    - high",
                    "    - medium",
                ),
                encoding="utf-8",
            )
            layout.artifact_path(workspace, "requirements").parent.mkdir(parents=True, exist_ok=True)
            (layout.artifact_path(workspace, "requirements")).write_text(
                "# Requirements\n\nWhen X, the system shall Y.\n",
                encoding="utf-8",
            )
            gaps_path = layout.artifact_path(workspace, "gaps")
            gaps_path.write_text(
                "| GAP-900 | product | medium | OPEN | REQ-001 | Missing variant | Q? | Client |\n"
                "| GAP-901 | product | high | OPEN | REQ-001 | Missing high | Q? | Client |\n",
                encoding="utf-8",
            )

            maturity = evaluate("HEALTHCFG")
            health = run_health("HEALTHCFG")

            self.assertEqual(maturity["readiness"], "BLOCKED")
            self.assertEqual(maturity["blocking_gaps"], ["GAP-900"])
            self.assertEqual(health["verdict"], "DIRTY")
            self.assertIn("Blocking gaps remain open.", health["findings"])
            self.assertTrue(has_blocking_open_gap(gaps_path.read_text(encoding="utf-8"), {"medium"}))
            self.assertFalse(has_blocking_open_gap(gaps_path.read_text(encoding="utf-8"), {"critical"}))
        finally:
            os.chdir(old_cwd)
            shutil.rmtree(temp)

    def test_gap_response_parsers_are_canonical_with_compatibility_shims(self):
        response_text = (
            "### GAP-USERS\n"
            "- Answer: Operations leads and analysts.\n"
            "- Owner / source: Product owner\n"
            "- Evidence or reference: Workshop notes\n"
            "- Decision status: confirmed\n\n"
            "### GAP-SCOPE\n"
            "- Respuesta: Solo lectura del tablero.\n"
            "- Owner / fuente: Cliente\n"
            "- Evidencia o referencia: Acta\n"
            "- Estado de decisión: confirmado\n"
        )
        expected_responses = {
            "GAP-USERS": {
                "answer": "Operations leads and analysts.",
                "owner": "Product owner",
                "evidence": "Workshop notes",
                "decision_status": "confirmed",
            },
            "GAP-SCOPE": {
                "answer": "Solo lectura del tablero.",
                "owner": "Cliente",
                "evidence": "Acta",
                "decision_status": "confirmado",
            },
        }
        self.assertEqual(parse_gap_responses(response_text), expected_responses)
        self.assertIs(gap_resolution.parse_gap_responses, parse_gap_responses)

        answers_text = "\n".join(
            [
                "| Seed ID | Gap ID | Status | Statement | Source |",
                "| --- | --- | --- | --- | --- |",
                "| SEED-001 | `GAP-USERS` | CONFIRMED | Operations leads. | `CHG-001` |",
                "| SEED-002 | GAP-SCOPE | pending | Read-only. | Client |",
            ]
        )
        expected_answers = {"GAP-USERS": {"statement": "Operations leads.", "source": "CHG-001"}}
        self.assertEqual(parse_gap_answers(answers_text), expected_answers)
        self.assertIs(maturity.parse_gap_answers, parse_gap_answers)


if __name__ == "__main__":
    unittest.main()
