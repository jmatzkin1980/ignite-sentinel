"""REL-061 D2/D3 (rulings D-3=A, D-4=A): closure never rests on a weaker evidence than a named decision.

D-3: an unknown closure reason, or `by_decision` without a DEC-* id, leaves the gap PARTIALLY_CLOSED with the finding;
     the rest of the answers file still applies.
D-4: an agent-drafted answer with no named owner stays ANSWERED until a named owner signs it.
Synthetic Compras domain, resolve-gaps on a project workspace; fields and statuses only.
"""
from __future__ import annotations

import os
import unittest
from pathlib import Path

from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import P, JsonBackend, gap_status, ok, stage

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

USERS = """### GAP-USERS
- Answer: The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold.
- Owner / source: Head of Purchasing
- Evidence or reference: {evidence}
- Decision status: confirmed
{extra}"""
ACCEPTANCE = """
### GAP-ACCEPTANCE
- Answer: When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed
"""


class TestClosureRulings(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage(["request_alta_en.md"])
        ok("init", P)
        ok("ingest", P, "--source", "input/request_alta_en.md")

    def resolve(self, users: str):
        Path("input/a.md").write_text(users + ACCEPTANCE, encoding="utf-8")
        return ok("resolve-gaps", P, "--source", "input/a.md")

    def test_unknown_closure_reason_does_not_close_but_rest_applies(self) -> None:
        res = self.resolve(USERS.format(evidence="Synthetic workshop", extra="- Closure reason: because\n"))
        self.assertNotIn("GAP-USERS", res.json["closed"])
        self.assertEqual(gap_status("GAP-USERS"), "PARTIALLY_CLOSED")
        self.assertTrue(any("unknown closure reason" in f for f in res.json["closure_findings"]), res.json["closure_findings"])
        self.assertIn("GAP-ACCEPTANCE", res.json["closed"])

    def test_by_decision_without_dec_id_does_not_close(self) -> None:
        res = self.resolve(USERS.format(evidence="Synthetic workshop", extra="- Closure reason: by_decision\n"))
        self.assertNotIn("GAP-USERS", res.json["closed"])
        self.assertEqual(gap_status("GAP-USERS"), "PARTIALLY_CLOSED")
        self.assertTrue(any("DEC-" in f for f in res.json["closure_findings"]), res.json["closure_findings"])

    def test_by_decision_with_dec_id_closes(self) -> None:
        res = self.resolve(USERS.format(evidence="DEC-004", extra="- Closure reason: by_decision\n"))
        self.assertIn("GAP-USERS", res.json["closed"])
        self.assertEqual(gap_status("GAP-USERS"), "CLOSED")

    def test_agent_draft_without_named_owner_stays_answered(self) -> None:
        text = USERS.format(evidence="Synthetic workshop", extra="- Drafted by: agent\n").replace(
            "- Owner / source: Head of Purchasing\n", "")
        res = self.resolve(text)
        self.assertNotIn("GAP-USERS", res.json["closed"])
        self.assertEqual(gap_status("GAP-USERS"), "ANSWERED")
        self.assertTrue(any("Owner / source" in f for f in res.json["closure_findings"]), res.json["closure_findings"])
        self.assertIn("GAP-ACCEPTANCE", res.json["closed"])

    def test_agent_draft_with_named_owner_closes(self) -> None:
        res = self.resolve(USERS.format(evidence="Synthetic workshop", extra="- Drafted by: agent\n"))
        self.assertIn("GAP-USERS", res.json["closed"])
        self.assertEqual(gap_status("GAP-USERS"), "CLOSED")


if __name__ == "__main__":
    unittest.main()
