"""IMP-451 (0.50.0, H28 2d, Task 3): the events of a change are `EVT-nnn` and the keys that change keep the old name one version.

The walks of `tests/test_guide_scenarios_h28_2d.py` run a project with a backlog; this module adds the flow they do not
cover, a change-only workspace (`/init` then `/ingest --change`, no project ingest), and the MCP descriptions that tell an
integrator which key to read (Decisions of Jose 2026-12-04: P2 the old names leave in 0.51.0).
"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from sentinel.core.graph import load_graph
from tests.guide_paths import ROOT
from tests.inc9d_support import P, JsonBackend, ok, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

INC9B = ROOT / "tests" / "fixtures" / "inc9b"
H28_2D = ROOT / "tests" / "fixtures" / "h28_2d" / "inputs"


class TestChangeOnlyWorkspace(unittest.TestCase):
    """A workspace that only has changes: the answers of the change are an event and the next change is CHG-002."""

    def test_answers_of_a_change_spend_no_change_number(self) -> None:
        with workdir():
            Path("input").mkdir()
            shutil.copy(INC9B / "change_request_en.md", "input/change_request_en.md")
            shutil.copy(INC9B / "change_answers_en.md", "input/change_answers_en.md")
            shutil.copy(H28_2D / "change_second_request_en.md", "input/change_second_request_en.md")
            ok("init", P)
            change = ok("ingest", P, "--source", "input/change_request_en.md", "--change").json["change_id"]
            answer = ok("resolve-gaps", P, "--source", "input/change_answers_en.md", "--change", change).json
            status = ok("status", P, "--full").json
            second = ok("ingest", P, "--source", "input/change_second_request_en.md", "--change").json["change_id"]
            nodes = {str(n["id"]): str(n["type"]) for n in load_graph(P)["nodes"] if str(n["id"]).startswith(("CHG-", "EVT-"))}
            verdict = ok("validate", P, "--change", change).json["verdict"]  # a change-only workspace validates per change

        self.assertEqual(change, "CHG-001")
        self.assertEqual(answer["change_id"], "CHG-001")
        self.assertRegex(str(answer.get("event_id")), r"^EVT-\d{3}$")
        self.assertEqual(answer["resolution_id"], answer["event_id"])
        self.assertEqual(second, "CHG-002", "the answer record of CHG-001 spent a change number")
        self.assertEqual(sorted(k for k in nodes if k.startswith("CHG-")), ["CHG-001", "CHG-002"])
        self.assertEqual(nodes[answer["event_id"]], "change", "the record keeps its node type; only its prefix changes")
        # an answer of a change is not a project /resolve-gaps or /sync event: both keys stay null, side by side
        self.assertIn("last_event_id", status)
        self.assertIsNone(status["last_event_id"])
        self.assertEqual(status["last_event_id"], status["last_change_id"])
        self.assertEqual(verdict, "VALID")


class TestMcpDescriptionsNameTheNewKeys(unittest.TestCase):
    """The tool text an MCP client reads says which key to use and when the old one leaves."""

    def test_each_tool_names_the_new_key_and_the_deprecated_one(self) -> None:
        from sentinel.mcp import TOOL_DESCRIPTIONS

        for tool, new, old in (("resolve_gaps", "event_id", "resolution_id"), ("refine_backlog", "event_id", "refinement_id"),
                               ("status", "last_event_id", "last_change_id")):
            text = TOOL_DESCRIPTIONS[tool]
            with self.subTest(tool=tool):
                self.assertIn(new, text)
                self.assertIn(f"{old} is deprecated", text)
                self.assertIn("removed in 0.51.0", text)


if __name__ == "__main__":
    unittest.main()
