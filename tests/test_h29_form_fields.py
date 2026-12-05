"""H29-03 (0.52.0): the fields of the answer form are not business statements.

`Evidence or reference: workshop 2026-11-22` (v1) against `workshop 2026-11-29` (v2) read as two values of one subject
and opened a `GAP-CTR-*` about the form field. Compras / supplier registration.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from sentinel.source_conflicts import extract_statements
from tests.guide_paths import expected_defect
from tests.inc9d_support import FX, JsonBackend, P, gap_rows, ok, stage, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

V1 = """# Workshop answers v1, 2026-11-22

### GAP-DESIGN-STATES
- Answer: When a registration waits more than 3 working days in the approvals queue, the system shall send an e-mail reminder to the Head of Purchasing.
- Owner / source: Head of Purchasing (L. Ortega)
- Evidence or reference: workshop 2026-11-22
- Decision status: confirmed
"""
V2 = """# Workshop answers v2, 2026-11-29

### GAP-DESIGN-STATES
- Answer: When a registration waits more than 5 working days in the approvals queue, the system shall send an e-mail reminder to the Head of Purchasing.
- Owner / source: Treasury Lead (P. Sosa)
- Evidence or reference: workshop 2026-11-29
- Decision status: confirmed
"""
FORM_LINES = (
    "- Owner / source: Head of Purchasing (L. Ortega)",
    "- Evidence or reference: workshop 2026-11-22",
    "- Decision status: confirmed",
    "- Closure reason: workshop 2026-11-22",
    "- Owner / fuente: Jefe de Compras (L. Ortega)",
    "- Evidencia o referencia: taller 2026-11-22",
    "- Estado de decisión: confirmado",
    "- Motivo de cierre: taller 2026-11-22",
)


class TestFormFieldsAreNotStatements(unittest.TestCase):
    @expected_defect("H29-03")
    def test_form_labels_yield_no_statement_in_english_and_spanish(self) -> None:
        for line in FORM_LINES:
            with self.subTest(line=line):
                self.assertEqual(extract_statements(line + "\n"), [])

    def test_the_value_of_an_answer_line_still_yields_its_statement(self) -> None:
        got = extract_statements("- Answer: the reminder is 3 working days\n")
        self.assertEqual([s["value"] for s in got], ["3 working days"])

    @expected_defect("H29-03")
    def test_a_re_answer_with_new_evidence_and_owner_opens_no_contradiction_about_the_form(self) -> None:
        with workdir():
            stage(["request_alta_en.md"], FX)
            Path("input/answers").mkdir()
            Path("input/answers/v1.md").write_text(V1, encoding="utf-8")
            Path("input/answers/v2.md").write_text(V2, encoding="utf-8")
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            ok("sync", P, "--source", "input/answers/v1.md")
            ok("sync", P, "--source", "input/answers/v2.md")
            report = workspace_path(P) / "01_discovery" / "contradictions.md"
            text = report.read_text(encoding="utf-8").lower() if report.exists() else ""
            for word in ("evidence or reference", "owner / source", "decision status"):
                self.assertNotIn(word, text)
            ctr = [r["id"] for r in gap_rows() if str(r["id"]).startswith("GAP-CTR-")]
            for gap in ctr:
                row = next(r for r in gap_rows() if r["id"] == gap)
                self.assertNotIn("evidence", str(row).lower())


if __name__ == "__main__":
    unittest.main()
