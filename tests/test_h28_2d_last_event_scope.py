"""IMP-451 (0.50.0) final review I-1, option (a): what `last_event_id` names, pinned.

`last_event_id` (its old twin `last_change_id` was removed in 0.51.0) is the last project `/resolve-gaps` or `/sync` event, not every
event: a `/story-status` event leaves it as it is, while a project `/resolve-gaps` moves it. It is `null` until the first
project `/resolve-gaps` or `/sync` event. The guide, the MCP description of `status` and the `status` command say so.
"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from sentinel.mcp import TOOL_SPECS
from tests.guide_paths import ROOT, expected_defect
from tests.inc9d_support import P, JsonBackend, cli, ok, workdir
from tests.test_h28_2d_legacy import INC9B, unpack_legacy

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

SCOPE = "last project /resolve-gaps or /sync event"


def last_event() -> str | None:
    status = ok("status", P, "--full").json
    assert "last_change_id" not in status
    return status["last_event_id"]


class TestLastEventScope(unittest.TestCase):
    def test_null_until_the_first_project_resolve_gaps(self) -> None:
        with workdir() as folder:
            Path("input").mkdir(exist_ok=True)
            shutil.copy(INC9B / "request_alta_en.md", "input/request.md")
            shutil.copy(INC9B / "answers_alta_en.md", "input/answers.md")
            ok("init", P)
            ok("ingest", P, "--source", "input/request.md")
            self.assertIsNone(last_event())
            res = ok("resolve-gaps", P, "--source", "input/answers.md")
            self.assertRegex(res.json["event_id"], r"^EVT-\d{3}$")
            self.assertEqual(last_event(), res.json["event_id"])

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_story_status_does_not_move_it_a_project_resolve_gaps_does(self) -> None:
        with workdir() as folder:
            unpack_legacy(folder)
            Path("input").mkdir(exist_ok=True)
            before = last_event()
            self.assertIsNotNone(before)
            story = ok("story-status", P, "--story", "US-001", "--set", "Ready")
            self.assertRegex(story.json["event_id"], r"^EVT-\d{3}$")
            self.assertEqual(last_event(), before)
            shutil.copy(INC9B / "answers_alta_round2_en.md", "input/answers.md")
            answers = ok("resolve-gaps", P, "--source", "input/answers.md")
            self.assertNotEqual(answers.json["event_id"], before)
            self.assertEqual(last_event(), answers.json["event_id"])


class TestLastEventDocs(unittest.TestCase):
    def test_every_text_names_the_narrow_scope(self) -> None:
        mcp_status = next(desc for name, desc, _ in TOOL_SPECS if name == "status")
        self.assertIn(SCOPE, mcp_status)
        texts = {
            "guide": (ROOT / "user_guide" / "16-command-reference.md").read_text(encoding="utf-8"),
            "claude": (ROOT / ".claude" / "commands" / "status.md").read_text(encoding="utf-8"),
            "kilo": (ROOT / ".kilo" / "commands" / "status.md").read_text(encoding="utf-8"),
        }
        for name, text in texts.items():
            with self.subTest(name):
                self.assertIn("last project `/resolve-gaps` or `/sync` event", text)
                self.assertNotIn("before any event", text)
                self.assertNotIn("project's last event", text)


if __name__ == "__main__":
    unittest.main()
