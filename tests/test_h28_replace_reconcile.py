"""IMP-450 (0.49.0, H28 2b): the pure pieces of `/ingest --replace` reconciliation (`sentinel/replace_reconcile.py`).

The walk lives in `tests/test_guide_scenarios_h28_replace.py`; these pin the three decisions it rests on: an element left out
is a `REMOVED` entry of the IMP-150 delta that was not merely reworded, a rule belongs to an element by its gap's `unit` or
by `match_by_text`, and a rule that belongs to no element is not asked about (P1: it stays in force and is listed).
"""
from __future__ import annotations

import unittest

from sentinel.replace_reconcile import removed_elements, rules_of_element

OLD = ("Purchasing needs a supplier registration form in the backoffice. "
       "Approval workflow: when an analyst submits a supplier registration above the approval threshold, the system sends it "
       "to the approvals queue of the Head of Purchasing. In scope: registration form, approvals queue and tax id validation.")
NEW = "Purchasing needs a supplier registration form in the backoffice. In scope: registration form, the approvals queue and tax id validation."
BEFORE = {
    "supplier registration form in the backoffice": {"id": "RU-001", "label": "supplier registration form in the backoffice", "evidence": "form"},
    "approval workflow when an analyst": {"id": "RU-002", "label": "Approval workflow when an analyst", "evidence": "workflow"},
    "scope registration form approvals queue and": {"id": "RU-003", "label": "scope registration form approvals queue and", "evidence": "form"},
}
AFTER = [
    {"id": "RU-001", "label": "supplier registration form in the backoffice", "evidence_mention": "form"},
    {"id": "RU-002", "label": "scope registration form the approvals queue", "evidence_mention": "form"},
]
QUEUE = {"id": "REQ-EARS-001", "gap": "GAP-ACCEPTANCE",
         "statement": "When an analyst submits a supplier registration above the approval threshold, the system shall send it to the "
                      "approvals queue of the Head of Purchasing."}
REJECT = {"id": "REQ-EARS-002", "gap": "GAP-ACCEPTANCE",
          "statement": "When the Head of Purchasing rejects a registration, the system shall return it to the analyst with the reason."}


class TestReplaceReconcile(unittest.TestCase):
    def test_removed_elements_uses_the_ru_delta(self) -> None:
        """REMOVED entries only; the in-scope unit whose label changed but whose sentence did not was only reworded."""
        self.assertEqual([e["id"] for e in removed_elements(BEFORE, AFTER)], ["RU-002", "RU-003"], "without the texts: the bare delta")
        removed = removed_elements(BEFORE, AFTER, OLD, NEW)
        self.assertEqual([e["id"] for e in removed], ["RU-002"])
        self.assertIn("approvals queue of the Head of Purchasing", removed[0]["statement"], "the element carries its citing sentence")
        self.assertEqual(removed_elements(BEFORE, [{"id": "RU-001", "label": u["label"], "evidence_mention": u["evidence"]}
                                                   for u in BEFORE.values()], OLD, OLD), [], "an unchanged document removes nothing")

    def test_rule_of_element_by_unit_or_by_text(self) -> None:
        element = removed_elements(BEFORE, AFTER, OLD, NEW)[0]
        self.assertEqual([r["id"] for r in rules_of_element(element, [], [QUEUE, REJECT])], ["REQ-EARS-001"], "by text")
        anchored = [{"id": "GAP-ACCEPTANCE", "unit": "RU-002"}]
        self.assertEqual([r["id"] for r in rules_of_element(element, anchored, [QUEUE, REJECT])], ["REQ-EARS-001", "REQ-EARS-002"],
                         "by the gap's unit, whatever the text")
        self.assertEqual(rules_of_element(element, [{"id": "GAP-ACCEPTANCE", "unit": "RU-001"}], [REJECT]), [],
                         "a gap anchored to another unit does not tie its rules here")

    def test_rules_without_element_follow_question_1(self) -> None:
        """P1: a rule that rests on nothing the old document said belongs to no removed element, so it is never asked about."""
        for element in removed_elements(BEFORE, AFTER, OLD, NEW):
            self.assertNotIn("REQ-EARS-002", [r["id"] for r in rules_of_element(element, [], [QUEUE, REJECT])])


if __name__ == "__main__":
    unittest.main()
