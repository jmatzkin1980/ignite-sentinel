"""REL-058 T8a: SC-05 (heading-with-body counts as evidence), SC-13 (`Option: B`), SC-16a (metric thousands), SC-16b (coverage evidence line)."""
from __future__ import annotations

import unittest
from pathlib import Path

from sentinel.coverage_question import coverage_gap, omission_gap
from sentinel.discovery.detection import METRIC_RE, detect_gaps, extract_metric_signals
from sentinel.gaps import evidence_note_for_gap, option_markers, candidate_options_for_gap

# Synthetic Compras supplier-registration domain.
STRUCTURED = (Path(__file__).parent / "fixtures" / "rel058" / "supplier_registration_structured.md").read_text(encoding="utf-8")

STRUCTURED_ES = """# Alta de proveedores

## Usuarios

Los analistas de compras registran proveedores nuevos y el oficial de cumplimiento los aprueba.

## Objetivo

Reducir el tiempo de alta de un proveedor hasta la primera orden de compra.

## Reglas de negocio

- BR-01. Un proveedor con certificado fiscal vencido no puede aprobarse.
"""

BARE_HEADINGS = """# Supplier registration request

## Users

## Objective

## Business rules

The portal lists suppliers in a table.
"""

NO_SECTIONS = "The portal lists suppliers in a table and exports them to a spreadsheet.\n"
IDS = ("GAP-USERS", "GAP-OBJECTIVE", "GAP-BUSINESS-RULES")
HEADED = ("GAP-USERS", "GAP-OBJECTIVE")  # owner ruling (SC-05 = A): business rules are still asked for


def _ids(text: str) -> set[str]:
    return {gap["id"] for gap in detect_gaps(text)}


class HeadingBodyEvidence(unittest.TestCase):
    def test_sections_with_body_open_neither_objective_nor_users(self) -> None:
        self.assertFalse(set(HEADED) & _ids(STRUCTURED))

    def test_spanish_sections_with_body_open_none(self) -> None:
        self.assertFalse(set(HEADED) & _ids(STRUCTURED_ES))

    def test_bare_headings_do_not_count(self) -> None:
        self.assertTrue({"GAP-USERS", "GAP-OBJECTIVE"} <= _ids(BARE_HEADINGS))

    def test_request_without_them_still_opens_the_gaps(self) -> None:
        self.assertTrue(set(IDS) <= _ids(NO_SECTIONS))

    def test_negated_heading_body_is_not_evidence(self) -> None:
        text = "## Users\n\nNo users are defined yet for the supplier portal.\n"
        self.assertIn("GAP-USERS", _ids(text))

    def test_listed_br_rows_still_ask_for_the_business_rules(self) -> None:
        """Owner ruling (SC-05 = A): a client's BR list may be incomplete, so GAP-BUSINESS-RULES still opens."""
        self.assertIn("GAP-BUSINESS-RULES", _ids(STRUCTURED))
        self.assertIn("GAP-BUSINESS-RULES", _ids("- BR-01. A supplier with an expired tax certificate cannot be approved.\n"))


class OptionColon(unittest.TestCase):
    def test_option_with_colon_is_read(self) -> None:
        self.assertEqual(option_markers("Option: B. Keep both rules."), ["B"])
        self.assertEqual(option_markers("Opción: B. Se complementan."), ["B"])

    def test_old_forms_still_read(self) -> None:
        self.assertEqual(option_markers("Option B"), ["B"])
        self.assertEqual(option_markers("(A) replaces"), ["A"])

    def test_question_text_says_either_form(self) -> None:
        old = [{"id": "REQ-EARS-001", "statement": "When a supplier is approved, the system shall notify procurement."}]
        new = [{"id": "REQ-EARS-002", "statement": "When a supplier is rejected, the system shall notify the requester."}]
        self.assertIn("Option B", coverage_gap("answer", "GAP-X", old, new, "en")["question"])
        self.assertIn("Option: B", coverage_gap("answer", "GAP-X", old, new, "en")["question"])


class MetricThousands(unittest.TestCase):
    def test_thousands_separator_kept_whole(self) -> None:
        match = METRIC_RE.search("The purchase order limit is 50,000 USD per supplier.")
        self.assertEqual(match.group(0), "50,000 USD")
        match = METRIC_RE.search("El limite es 50.000 USD por proveedor.")
        self.assertEqual(match.group(0), "50.000 USD")

    def test_no_match_inside_a_larger_number(self) -> None:
        self.assertIsNone(METRIC_RE.search("Reference 7000 USDX"))
        signals = extract_metric_signals("The limit is 1,250,000 USD per year for each supplier.")
        self.assertEqual(signals[0]["metric"], "1,250,000 USD")

    def test_plain_metrics_unchanged(self) -> None:
        self.assertEqual(METRIC_RE.search("Reduce errors by 15% in the first quarter.").group(0), "15%")
        self.assertEqual(METRIC_RE.search("Approve within 48 hours of the request.").group(0), "48 hours")


class CoverageEvidenceLine(unittest.TestCase):
    old = [{"id": "REQ-EARS-001", "statement": "When a supplier is approved, the system shall notify procurement."},
           {"id": "REQ-EARS-002", "statement": "When a supplier is blocked, the system shall hide it from orders."}]
    new = [{"id": "REQ-EARS-006", "statement": "When a supplier is approved, the system shall notify procurement."}]

    def test_en_line_has_no_artifacts(self) -> None:
        gap = coverage_gap("answer", "GAP-X", self.old, self.new, "en")
        note = evidence_note_for_gap(gap, "en")
        self.assertIn("REQ-EARS-001, REQ-EARS-002", note)
        self.assertIn("REQ-EARS-006", note)
        self.assertNotIn("//", note)
        self.assertNotIn("The input mentions", note)

    def test_es_line(self) -> None:
        gap = coverage_gap("answer", "GAP-X", self.old, self.new, "es")
        note = evidence_note_for_gap(gap, "es")
        self.assertIn("REQ-EARS-001, REQ-EARS-002", note)
        self.assertNotIn("//", note)
        self.assertNotIn("El input menciona", note)

    def test_empty_side_is_named(self) -> None:
        gap = omission_gap("GAP-X", self.old, "replaced_document", "doc.md", "en")
        note = evidence_note_for_gap(gap, "en")
        self.assertIn("REQ-EARS-001", note)
        self.assertNotIn("//", note)
        self.assertTrue(note.rstrip().endswith("none."), note)

    def test_stored_evidence_format_unchanged(self) -> None:
        gap = coverage_gap("answer", "GAP-X", self.old, self.new, "en")
        self.assertEqual(gap["evidence_mention"], "REQ-EARS-001, REQ-EARS-002 // REQ-EARS-006")

    def test_no_generic_candidate_options_for_coverage_gaps(self) -> None:
        gap = coverage_gap("answer", "GAP-X", self.old, self.new, "en")
        self.assertEqual(candidate_options_for_gap(gap, "en"), [])


if __name__ == "__main__":
    unittest.main()
