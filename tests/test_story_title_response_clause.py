"""REL-058 SC-16c: a story title reads from the response clause, not from the middle of the condition."""
from __future__ import annotations

import unittest

from sentinel.compilers.slicing import title_for_spec_unit_story


class StoryTitleTests(unittest.TestCase):
    def test_condition_then_response_titles_from_the_response(self):
        unit = {"id": "SPEC-U-001", "statement": "If the tax id fails the check-digit validation, then the system shall block the supplier registration."}
        self.assertEqual(title_for_spec_unit_story(unit), "SPEC-U-001 - Block the supplier registration")

    def test_when_condition_without_then(self):
        unit = {"id": "SPEC-U-002", "statement": "When a supervisor approves the supplier, the system shall register it in the ERP."}
        self.assertEqual(title_for_spec_unit_story(unit), "SPEC-U-002 - Register the supplier in the ERP")  # D-09: names its object

    def test_spanish_response_clause(self):
        unit = {"id": "SPEC-U-003", "statement": "Cuando el CUIT no valida el digito verificador, entonces el sistema deberá bloquear el alta del proveedor."}
        self.assertEqual(title_for_spec_unit_story(unit), "SPEC-U-003 - Bloquear el alta del proveedor")

    def test_long_response_keeps_the_length_limit(self):
        unit = {"id": "SPEC-U-004", "statement": "If x, then the system shall " + "notify the supervisor about the pending supplier registration " * 4}
        title = title_for_spec_unit_story(unit)
        self.assertTrue(title.startswith("SPEC-U-004 - Notify the supervisor"))
        self.assertLessEqual(len(title) - len("SPEC-U-004 - "), 97)

    def test_no_condition_clause_is_unchanged(self):
        unit = {"id": "SPEC-U-005", "statement": "The system shall list pending supplier registrations."}
        self.assertEqual(title_for_spec_unit_story(unit), "SPEC-U-005 - list pending supplier registrations")


if __name__ == "__main__":
    unittest.main()
