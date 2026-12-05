"""IMP-450 (0.49.0, H28 2b + 2c, Task 2): the pure core of "a document left out rules in force -> ask replace or complement".

Only pure functions here (no state, no workspace): the walks that drive them through real commands live in the wave-2
modules (`test_guide_scenarios_h28_replace`, `_superseded`, `_prose_reanswer`, `_prior`).
"""
from __future__ import annotations

import unittest

from sentinel.coverage_question import (
    KIND_DOCUMENT,
    KIND_RULES,
    PREFIX,
    carry_question_rows,
    choose,
    coverage_gap,
    coverage_gap_id,
    explicit_retirements,
    new_entry,
    omission_gap,
    rules_by_record,
)

OLD = [
    {"id": "REQ-EARS-001", "statement": "When a supplier registration exceeds the approval threshold, the system shall route it to the Head of Purchasing queue."},
    {"id": "REQ-EARS-002", "statement": "When the Head of Purchasing rejects a registration, the system shall notify the requester with the reason."},
]


def _row(gap_id: str, status: str = "OPEN", note: str = "", evidence: str = "N/A", origin: str = "checklist") -> dict[str, str]:
    return {"id": gap_id, "lens": "product", "severity": "medium", "status": status, "description": "d", "question": "q",
            "evidence_mention": evidence, "origin": origin, "resolution_note": note}


class OmissionGap(unittest.TestCase):
    def test_omission_gap_id_is_deterministic_and_differs_from_coverage_gap(self) -> None:
        first = omission_gap("GAP-ACCEPTANCE", OLD, "replaced_document", "request_alta_v2_en.md", "en")
        again = omission_gap("GAP-ACCEPTANCE", OLD, "superseded_source", "F-02", "es")
        self.assertEqual(first["id"], again["id"])  # the id depends on the key and the rules, not on the cause or the language
        self.assertEqual(first["id"], coverage_gap_id(KIND_DOCUMENT, "GAP-ACCEPTANCE", OLD, []))
        self.assertTrue(first["id"].startswith(PREFIX))
        self.assertNotEqual(first["id"], coverage_gap(KIND_RULES, "GAP-ACCEPTANCE", OLD, [], "en")["id"])
        self.assertEqual((first["status"], first["severity"], first["origin"]), ("OPEN", "medium", "coverage"))
        self.assertEqual(first["evidence_mention"], "REQ-EARS-001, REQ-EARS-002 // ")

    def test_omission_gap_lists_every_rule_left_out_in_es_and_en(self) -> None:
        en = omission_gap("GAP-ACCEPTANCE", OLD, "replaced_document", "request_alta_v2_en.md", "en")
        es = omission_gap("GAP-ACCEPTANCE", OLD, "superseded_source", "F-02", "es")
        for row in (en, es):
            for rule in OLD:
                self.assertIn(rule["id"], row["description"])
                self.assertIn(rule["id"], row["question"])
        self.assertIn("request_alta_v2_en.md", en["description"])
        self.assertIn("no longer mentions", en["description"])
        self.assertIn("(A)", en["question"])
        self.assertIn("(B)", en["question"])
        self.assertIn("F-02", es["description"])
        self.assertIn("ya no", es["description"])
        self.assertIn("(A)", es["question"])
        self.assertIn("(B)", es["question"])
        self.assertNotEqual(en["description"], omission_gap("GAP-ACCEPTANCE", OLD, "superseded_source", "F-02", "en")["description"])

    def test_choose_a_on_an_omission_retires_every_rule(self) -> None:
        entry = new_entry(KIND_DOCUMENT, "GAP-ACCEPTANCE", OLD, [])
        self.assertEqual(choose(entry, "A")["replaces"], {"REQ-EARS-001": "", "REQ-EARS-002": ""})
        self.assertEqual(choose(entry, "A")["kept"], [])
        self.assertEqual(choose(entry, "B")["replaces"], {})
        self.assertEqual(choose(entry, "B")["kept"], ["REQ-EARS-001", "REQ-EARS-002"])


class CarryQuestionRows(unittest.TestCase):
    def test_carry_keeps_cov_and_split_rows_with_their_status_and_answer(self) -> None:
        previous = [
            _row("GAP-ACCEPTANCE", "CLOSED", "answered"),
            _row("GAP-COV-1A2B3C4D", "ANSWERED", "say Option: A", "REQ-EARS-001, REQ-EARS-002 // REQ-EARS-003", "coverage"),
            _row("GAP-SPLIT-CLIENT", "OPEN"),
        ]
        current = [_row("GAP-ACCEPTANCE"), _row("GAP-NEW-ONE")]
        carried = carry_question_rows(previous, current, set(), "en")
        self.assertEqual([r["id"] for r in carried], ["GAP-ACCEPTANCE", "GAP-NEW-ONE", "GAP-COV-1A2B3C4D", "GAP-SPLIT-CLIENT"])
        self.assertEqual(carried[0]["status"], "OPEN")  # a detected gap comes from the new document, not carried
        self.assertEqual((carried[2]["status"], carried[2]["resolution_note"]), ("ANSWERED", "say Option: A"))
        self.assertEqual(carried[3]["status"], "OPEN")
        self.assertEqual(carry_question_rows(previous, [{"id": "NONE", "status": "CLOSED"}], set(), "en")[0]["id"], "GAP-COV-1A2B3C4D")

    def test_carry_closes_a_question_whose_rules_were_all_retired(self) -> None:
        previous = [
            _row("GAP-COV-1A2B3C4D", "OPEN", "", "REQ-EARS-001, REQ-EARS-002 // REQ-EARS-003", "coverage"),
            _row("GAP-COV-5E6F7A8B", "OPEN", "", "REQ-EARS-001, REQ-EARS-002 // ", "coverage"),
        ]
        en = carry_question_rows(previous, [], {"REQ-EARS-001", "REQ-EARS-002"}, "en")
        self.assertEqual(en[0]["status"], "OPEN")  # REQ-EARS-003 was not retired: the question still stands
        self.assertEqual(en[1]["status"], "CLOSED")
        self.assertIn("retired", en[1]["resolution_note"])
        es = carry_question_rows(previous, [], {"REQ-EARS-001", "REQ-EARS-002", "REQ-EARS-003"}, "es")
        self.assertEqual([r["status"] for r in es], ["CLOSED", "CLOSED"])
        self.assertIn("retirada", es[0]["resolution_note"])
        self.assertEqual(previous[1]["status"], "OPEN")  # pure: the input rows are not changed


class ExplicitRetirements(unittest.TestCase):
    def test_explicit_retirements_needs_the_marker(self) -> None:
        self.assertEqual(explicit_retirements("- Delta: REMOVED REQ-EARS-001 (the threshold approval goes away)", OLD), {"REQ-EARS-001"})
        self.assertEqual(explicit_retirements("Delta: `REMOVED` - REQ-EARS-002", OLD), {"REQ-EARS-002"})
        quoted = ('- Delta: REMOVED «When the Head of Purchasing rejects a registration, the system shall notify the requester '
                  'with the reason.»')
        self.assertEqual(explicit_retirements(quoted, OLD), {"REQ-EARS-002"})
        self.assertEqual(explicit_retirements("REQ-EARS-001 no longer applies; the threshold approval is removed.", OLD), set())
        self.assertEqual(explicit_retirements("Ya no aplica la regla REQ-EARS-001, se elimina.", OLD), set())
        self.assertEqual(explicit_retirements("- Delta: REMOVED\n\nREQ-EARS-001 stays as it is.", OLD), set())  # not next to it
        self.assertEqual(explicit_retirements('- Delta: REMOVED "the system shall"', OLD), set())  # a quote too short to name one

    def test_explicit_retirements_ignores_unknown_ids(self) -> None:
        self.assertEqual(explicit_retirements("- Delta: REMOVED REQ-EARS-009", OLD), set())
        self.assertEqual(explicit_retirements("- Delta: REMOVED REQ-EARS-0011", OLD), set())
        self.assertEqual(explicit_retirements("- Delta: REMOVED «a rule nobody ever decided about invoices»", OLD), set())


class RulesByRecord(unittest.TestCase):
    def test_rules_by_record_groups_by_gap(self) -> None:
        rows = [
            {"id": "REQ-EARS-001", "statement": "s1", "source": "`GAP-ACCEPTANCE` / `EVT-001`"},
            {"id": "REQ-EARS-002", "statement": "s2", "source": "GAP-ACCEPTANCE / EVT-001"},
            {"id": "REQ-EARS-003", "statement": "s3", "source": "GAP-BUSINESS-RULES / EVT-001"},
            {"id": "REQ-EARS-004", "statement": "s4", "source": "GAP-ACCEPTANCE / EVT-002"},
            {"id": "REQ-EARS-005", "statement": "s5", "source": "not a record"},
        ]
        self.assertEqual(rules_by_record(rows, {"EVT-001"}), {
            "GAP-ACCEPTANCE": [{"id": "REQ-EARS-001", "statement": "s1"}, {"id": "REQ-EARS-002", "statement": "s2"}],
            "GAP-BUSINESS-RULES": [{"id": "REQ-EARS-003", "statement": "s3"}],
        })
        self.assertEqual(rules_by_record(rows, {"EVT-002", "EVT-009"}), {"GAP-ACCEPTANCE": [{"id": "REQ-EARS-004", "statement": "s4"}]})
        self.assertEqual(rules_by_record(rows, set()), {})


if __name__ == "__main__":
    unittest.main()
