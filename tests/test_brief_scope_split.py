"""REL-058 SC-09: the in-scope statement is one 6.1 fact per listed item; 9.1 one C-NN per item."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sentinel.brief_model import parse_brief
from sentinel.compilers.brief_v2 import BriefInputs, raw_facts, render_brief_v2

LIST_RAW = (
    "# Supplier registration\n\nObjective: register suppliers in the Compras module.\n\n"
    "In scope: supplier registration, tax id validation, supervisor approval, ERP creation, "
    "logical deactivation and a new-supplier report. Out of scope: payments.\n"
)
BULLET_RAW = (
    "# Supplier registration\n\nObjective: register suppliers in the Compras module.\n\n"
    "## In scope\n\n- Supplier registration form\n- Tax id validation.\n- Supervisor approval\n\n"
    "## Out of scope\n\n- Payments\n"
)
SINGLE_RAW = "# Supplier registration\n\nIn scope: the supplier registration form for the Compras module.\n"


def facts_61(text: str) -> list[str]:
    return [f.text for f in raw_facts([("F-01", "raw.md", text)]).get("6.1", [])]


def render(text: str) -> str:
    inputs = BriefInputs(project_id="SCOPE", language="en", profiles=["UI"], genesis="greenfield",
                         raw_sources=[("F-01", "raw.md", text)], gaps=[],
                         registry=[{"id": "F-01", "paths": ["raw.md"], "validity": "current"}],
                         source_log_title="Source log - SCOPE")
    return render_brief_v2(inputs)[0]


class ScopeSplitTests(unittest.TestCase):
    def test_list_statement_is_one_fact_per_item_each_a_verbatim_piece(self):
        items = facts_61(LIST_RAW)
        self.assertEqual(items, ["supplier registration", "tax id validation", "supervisor approval", "ERP creation",
                                 "logical deactivation", "a new-supplier report"])
        for item in items:
            self.assertIn(item, LIST_RAW)

    def test_bullets_under_an_in_scope_heading_are_one_fact_each(self):
        self.assertEqual(facts_61(BULLET_RAW), ["Supplier registration form", "Tax id validation", "Supervisor approval"])

    def test_single_item_statement_is_unchanged(self):
        self.assertEqual(facts_61(SINGLE_RAW), ["In scope: the supplier registration form for the Compras module."])

    def test_bare_pair_without_a_list_stays_one_item(self):
        self.assertEqual(facts_61("In scope: claim review and approval by adjusters.\n"),
                         ["In scope: claim review and approval by adjusters."])

    def test_qualifier_clauses_are_not_items(self):
        text = "In scope: registration review by reviewers, from a review queue, with a decision the analyst can see.\n"
        self.assertEqual(facts_61(text), [text.strip()])

    def test_9_1_has_one_build_item_per_listed_item(self):
        text = render(LIST_RAW)
        build = re.findall(r"^- `C-(\d{2})`", text, re.M)
        self.assertEqual(build, ["01", "02", "03", "04", "05", "06"])
        brief = parse_brief(text)
        self.assertEqual(brief.version, 2)


if __name__ == "__main__":
    unittest.main()
