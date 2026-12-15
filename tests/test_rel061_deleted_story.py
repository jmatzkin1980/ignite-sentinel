"""REL-061 (D-5 = A): a deleted story file does not dead-end the project; `/backlog` regenerates it."""
from __future__ import annotations

import unittest

from sentinel.core import layout
from sentinel.core.graph import load_graph
from sentinel.core.paths import workspace_path
from sentinel.workspace import read_json, state_path
from tests.h28_support import P, build_to_backlog, cli, ok, workdir


def story_file():
    return layout.artifact_path(workspace_path(P), "backlog_dir") / "US-001.md" if False else next(
        __import__("pathlib").Path(n["path"]) for n in load_graph(P)["nodes"] if n["id"] == "US-001")


class DeletedStoryTest(unittest.TestCase):
    def setUp(self) -> None:
        self._ctx = workdir()
        self.tmp = self._ctx.__enter__()
        self.addCleanup(self._ctx.__exit__, None, None, None)
        build_to_backlog()

    def _health(self) -> str:
        return ok("health", P).json["verdict"] if False else ok("health", P).out

    def test_backlog_regenerates_a_deleted_story_file(self) -> None:
        path = story_file()
        path.unlink()
        self.assertIn("DIRTY", self._health())
        res = cli("backlog", P)
        self.assertEqual(res.code, 0, res.out + res.err)
        self.assertTrue(path.exists())
        self.assertNotIn("DIRTY", self._health())

    def test_another_blocker_keeps_the_gate_closed(self) -> None:
        story_file().unlink()
        layout.artifact_path(workspace_path(P), "specs_dir", name="note.md").write_text("Reach 99% of suppliers.\n", encoding="utf-8")
        res = cli("backlog", P)
        self.assertNotEqual(res.code, 0)
        self.assertFalse(story_file().exists())

    def test_regeneration_keeps_the_recorded_status(self) -> None:
        ok("story-status", P, "--story", "US-001", "--set", "Ready", "--owner", "ana")
        before = read_json(state_path(P), {})["story_lifecycle"]["US-001"]["status"]
        story_file().unlink()
        res = cli("backlog", P)
        self.assertEqual(res.code, 0, res.out + res.err)
        after = read_json(state_path(P), {})["story_lifecycle"]["US-001"]
        self.assertEqual(after["status"], before)
        self.assertIn(f"status: {before}", story_file().read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
