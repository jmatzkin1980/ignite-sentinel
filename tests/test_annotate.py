"""Tests for the agentic analysis protocol /annotate (IMP-021).

Proves the acceptance criteria:
- A valid agent analysis merges into gaps.md with `origin: agent`, appears in
  traceability and in /status (gap_counts), and respects the normal lifecycle.
- An invalid analysis (no verbatim citation, fabricated citation, unknown lens,
  out-of-range severity, malformed id, empty) is rejected with a clear error.
- `origin` survives /gaps regeneration (round-trip render -> parse -> render).
- On the expense-approval eval fixture, the agentic pass moves target_recall
  from 0.00 (lexical ceiling) to 1.00 — the falsifiable IMP-021 result.

Deterministic and local-first: real CLI in a temp cwd, no network.
"""
from __future__ import annotations

import json
from sentinel.core.state import read_workspace_state  # IMP-300: state.json + .sentinel/derived
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from sentinel.cli import main
from sentinel.discovery import AnnotationError, apply_annotation, parse_gap_rows, validate_agent_gaps
from sentinel.core import layout
from sentinel.core.paths import workspace_path


RAW = (
    "# Reporting Portal\n\n"
    "We need a reporting portal for the operations team. The objective is to "
    "reduce manual work. Data is stored in the legacy billing system.\n"
)


def _gap(**over):
    base = {
        "id": "GAP-DATA-RETENTION",
        "lens": "technical",
        "severity": "high",
        "question": "How long must report data be retained and where is the source of truth?",
        "evidence": "legacy billing system",
    }
    base.update(over)
    return base


class AnnotateValidationTests(unittest.TestCase):
    """Unit-level: validate_agent_gaps rejects ungrounded analysis."""

    def test_valid_gap_passes(self):
        gaps = validate_agent_gaps({"gaps": [_gap()]}, RAW)
        self.assertEqual(gaps[0]["id"], "GAP-DATA-RETENTION")
        self.assertEqual(gaps[0]["origin"], "agent")
        self.assertEqual(gaps[0]["status"], "OPEN")

    def test_empty_gaps_rejected(self):
        with self.assertRaises(AnnotationError):
            validate_agent_gaps({"gaps": []}, RAW)

    def test_missing_evidence_rejected(self):
        with self.assertRaises(AnnotationError):
            validate_agent_gaps({"gaps": [_gap(evidence="")]}, RAW)

    def test_fabricated_evidence_rejected(self):
        with self.assertRaises(AnnotationError):
            validate_agent_gaps({"gaps": [_gap(evidence="a quote that is not in the input")]}, RAW)

    def test_normalized_evidence_accepted_and_near_miss_hinted(self):
        raw = "El alumno debe realizar la inscripción al curso antes del cierre.\n"
        gaps = validate_agent_gaps({"gaps": [_gap(evidence="REALIZAR LA INSCRIPCION al curso")]}, raw)
        self.assertEqual(gaps[0]["id"], "GAP-DATA-RETENTION")
        self.assertEqual(gaps[0]["evidence_mention"], "realizar la inscripción al curso")
        with self.assertRaises(AnnotationError) as ctx:
            validate_agent_gaps({"gaps": [_gap(evidence="realizar la inscripcion a cursos antes del cierre")]}, raw)
        self.assertIn("closest passage", str(ctx.exception))

    def test_unknown_lens_rejected(self):
        with self.assertRaises(AnnotationError):
            validate_agent_gaps({"gaps": [_gap(lens="marketing")]}, RAW)

    def test_bad_severity_rejected(self):
        with self.assertRaises(AnnotationError):
            validate_agent_gaps({"gaps": [_gap(severity="urgent")]}, RAW)

    def test_malformed_id_rejected(self):
        with self.assertRaises(AnnotationError):
            validate_agent_gaps({"gaps": [_gap(id="DATA-RETENTION")]}, RAW)


class AnnotationLogLineBreakTests(unittest.TestCase):
    """Final review M-2: a quote whose source slice spans a line break stays one log row."""

    def setUp(self):
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        src = self.temp / "raw.md"
        src.write_bytes(
            b"# Supplier Portal\r\n\r\nThe supplier must upload the\r\ntax certificate before the review starts.\r\n"
        )
        self.assertEqual(main(["init", "ANNLB", "--brief-version", "1"]), 0)
        self.assertEqual(main(["ingest", "ANNLB", "--source", str(src)]), 0)
        self.ws = workspace_path("ANNLB", self.temp)

    def tearDown(self):
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def test_wrapped_quote_is_one_table_row(self):
        path = self.temp / "annotation.json"
        gap = _gap(id="GAP-TAX-CERT", evidence="The supplier must upload the tax certificate")
        path.write_text(json.dumps({"gaps": [gap]}), encoding="utf-8")
        apply_annotation("ANNLB", path)
        log = (layout.artifact_path(self.ws, "agent_annotation_log")).read_text(encoding="utf-8")
        rows = [line for line in log.splitlines() if line.startswith("| `GAP-TAX-CERT`")]
        self.assertEqual(len(rows), 1, log)
        self.assertTrue(rows[0].rstrip().endswith("|"), rows[0])
        self.assertIn("upload the", rows[0])
        self.assertIn("tax certificate", rows[0])
        self.assertEqual(rows[0].count(" | "), 4, rows[0])  # five cells, none cut

    def test_log_renderers_escape_the_evidence_cell(self):
        from sentinel.discovery.channels import (
            render_annotation_log_entry,
            render_challenge_report,
            render_probe_report,
            render_scrutiny_report,
        )

        gap = {"id": "GAP-X", "lens": "technical", "severity": "high", "question": "Q?",
               "evidence_mention": "upload the\r\ntax | certificate", "unit": "RU-001"}
        for text in (
            render_annotation_log_entry("label", [gap], [], {}),
            render_challenge_report("P", "label", [gap], [], {}),
            render_scrutiny_report("P", "label", [gap], [], {}),
            render_probe_report("P", "label", [gap], [], {}),
        ):
            row = next(line for line in text.splitlines() if line.startswith("| `GAP-X`"))
            self.assertIn("upload the tax \\| certificate |", row)


class AnnotateLifecycleTests(unittest.TestCase):
    """Integration: /annotate merges, traces, and survives regeneration."""

    def setUp(self):
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        self.src = self.temp / "raw.md"
        self.src.write_text(RAW, encoding="utf-8")
        self.assertEqual(main(["init", "ANN", "--brief-version", "1"]), 0)
        self.assertEqual(main(["ingest", "ANN", "--source", str(self.src)]), 0)
        self.ws = workspace_path("ANN", self.temp)

    def tearDown(self):
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def _write_annotation(self, payload) -> Path:
        path = self.temp / "annotation.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_valid_annotation_merges_with_origin_agent(self):
        result = apply_annotation("ANN", self._write_annotation({"gaps": [_gap()]}))
        self.assertIn("GAP-DATA-RETENTION", result["merged"])

        gaps_md = (layout.artifact_path(self.ws, "gaps")).read_text(encoding="utf-8")
        self.assertIn("### GAP-DATA-RETENTION", gaps_md)
        self.assertIn("| Detected Trigger | Origin |", gaps_md)
        # the merged row carries origin agent in the trace table
        row = next(line for line in gaps_md.splitlines() if line.startswith("| GAP-DATA-RETENTION"))
        self.assertEqual(parse_gap_rows(row)[0].get("origin"), "agent", row)

        # traceability: agent_annotation node + edges
        graph = (layout.artifact_path(self.ws, "graph")).read_text(encoding="utf-8")
        self.assertIn('"type": "agent_annotation"', graph)
        self.assertIn('"relation": "annotated_by"', graph)
        self.assertIn('"relation": "raises"', graph)

        # /status visibility: agent_origin count in state gap_counts
        state = read_workspace_state(self.ws)
        self.assertGreaterEqual(state["gap_counts"].get("agent_origin", 0), 1)

        # auditable annotation log records the citation
        log = (layout.artifact_path(self.ws, "agent_annotation_log")).read_text(encoding="utf-8")
        self.assertIn("GAP-DATA-RETENTION", log)
        self.assertIn("legacy billing system", log)

    def test_origin_survives_gaps_regeneration(self):
        apply_annotation("ANN", self._write_annotation({"gaps": [_gap()]}))
        self.assertEqual(main(["gaps", "ANN"]), 0)
        gaps_md = (layout.artifact_path(self.ws, "gaps")).read_text(encoding="utf-8")
        row = next(line for line in gaps_md.splitlines() if line.startswith("| GAP-DATA-RETENTION"))
        self.assertEqual(parse_gap_rows(row)[0].get("origin"), "agent", row)

    def test_duplicate_gap_is_skipped(self):
        ann = self._write_annotation({"gaps": [_gap()]})
        apply_annotation("ANN", ann)
        second = apply_annotation("ANN", ann)
        self.assertEqual(second["merged"], [])
        self.assertIn("GAP-DATA-RETENTION", second["skipped_duplicates"])

    def test_agent_gap_is_resolvable_via_lifecycle(self):
        apply_annotation("ANN", self._write_annotation({"gaps": [_gap()]}))
        response = self.temp / "response.md"
        response.write_text(
            "### GAP-DATA-RETENTION\n\n"
            "- Answer: Reports retain data for 24 months; source of truth is the billing service.\n"
            "- Owner / source: Platform team\n"
            "- Evidence or reference: data-policy-v3\n"
            "- Decision status: confirmed\n",
            encoding="utf-8",
        )
        self.assertEqual(main(["resolve-gaps", "ANN", "--source", str(response)]), 0)
        gaps_md = (layout.artifact_path(self.ws, "gaps")).read_text(encoding="utf-8")
        row = next(line for line in gaps_md.splitlines() if line.startswith("| GAP-DATA-RETENTION"))
        self.assertIn("CLOSED", row)
        # origin tag is preserved through resolution re-render
        self.assertEqual(parse_gap_rows(row)[0].get("origin"), "agent", row)

    def test_cli_rejects_fabricated_evidence(self):
        bad = self._write_annotation({"gaps": [_gap(evidence="totally invented quote")]})
        self.assertEqual(main(["annotate", "ANN", "--source", str(bad)]), 3)  # IMP-302: invalid input


# IMP-305: the IMP-021 result on expense-approval (lexical recall 0.0, annotated 1.0)
# is locked in test_evals_brief (ExpenseApprovalCeilingTests, AnnotatedDiscoveryEvalTests).


if __name__ == "__main__":
    unittest.main()
