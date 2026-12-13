"""rel-056 (H29a R-b), Task 3: the stories and the epic of an open change live in `4_changes/CHG-NNN/3_deliverables/backlog/`.

`/story-status` finds them by id there; the project backlog never holds a copy, and its board only adds a line per open change.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import SnapshotWorkspaceCase, build_matured_workspace, gap_acceptance_answer, run_ok  # noqa: E402
from sentinel import story_ids  # noqa: E402
from sentinel.core import layout  # noqa: E402
from sentinel.core.markdown import parse_frontmatter  # noqa: E402
from sentinel.workspace import read_json, update_state, workspace_path  # noqa: E402
from test_change_specs import ALL_ANSWERS, PROJECT_EARS, PROJECT_RAW, answer, open_change  # noqa: E402

PROJECT = "PROV_ALTA"
ROOT = Path(__file__).resolve().parent.parent
CHANGE_BACKLOG = "4_changes/CHG-001/3_deliverables/backlog"
GLOB = "4_changes/CHG-*/3_deliverables/backlog/*.md"


def base() -> Path:
    return workspace_path(PROJECT)


def change_dir() -> Path:
    return base() / CHANGE_BACKLOG


def project_dir() -> Path:
    return base() / "3_deliverables" / "backlog"


class ChangeStoriesInChangeFolder(SnapshotWorkspaceCase):
    cid = "CHG-001"

    @classmethod
    def build_workspace(cls):
        build_matured_workspace(PROJECT, PROJECT_RAW, gap_acceptance_answer(PROJECT_EARS))
        cid = open_change(PROJECT)
        answer(PROJECT, cid, "a.md", ALL_ANSWERS.replace("- Delta: MODIFIED\n", "- Delta: MODIFIED\n- Afecta: ninguna\n"))
        run_ok(["brief", PROJECT, "--change", cid])
        run_ok(["specs", PROJECT, "--change", cid])

    def backlog(self) -> dict:
        return json.loads(run_ok(["backlog", PROJECT, "--change", self.cid]))

    def test_layout_key_has_a_change_form(self):
        self.assertEqual(layout.rel("backlog_item", change="CHG-001", name="US-003"), f"{CHANGE_BACKLOG}/US-003.md")
        self.assertEqual(layout.rel("backlog_item", name="US-003"), "3_deliverables/backlog/US-003.md")

    def test_change_backlog_writes_into_change_folder(self):
        res = self.backlog()
        self.assertTrue(res["stories"])
        self.assertEqual(res["path"], f"{CHANGE_BACKLOG}/EPIC-CHG-001.md")
        self.assertTrue((change_dir() / "EPIC-CHG-001.md").is_file())
        self.assertTrue((change_dir() / "SLICE-PLAN.md").is_file())
        for story_id in res["stories"]:
            path = change_dir() / f"{story_id}.md"
            self.assertTrue(path.is_file(), story_id)
            self.assertEqual(parse_frontmatter(path.read_text(encoding="utf-8"))["change"], self.cid)
        self.assertEqual([p.stem for p in story_ids.change_story_paths(base(), self.cid)], res["stories"])

    def test_project_backlog_has_no_change_story_files(self):
        res = self.backlog()
        names = {p.name for p in project_dir().glob("*.md")}
        self.assertFalse(names & {f"{sid}.md" for sid in res["stories"]}, names)
        self.assertNotIn("EPIC-CHG-001.md", names)
        before = {p.name: p.read_bytes() for p in change_dir().glob("*.md")}
        run_ok(["backlog", PROJECT])  # the project run never writes or deletes in a change folder
        self.assertEqual({p.name: p.read_bytes() for p in change_dir().glob("*.md")}, before)
        self.assertFalse({p.name for p in project_dir().glob("*.md")} & {f"{sid}.md" for sid in res["stories"]})

    def test_story_status_finds_open_change_story(self):
        res = self.backlog()
        story_id = res["stories"][0]
        out = json.loads(run_ok(["story-status", PROJECT, "--story", story_id, "--set", "Ready", "--owner", "ana"]))
        self.assertEqual(out["status"], "Ready")
        self.assertTrue(out["path"].endswith(f"{CHANGE_BACKLOG}/{story_id}.md"), out["path"])
        front = parse_frontmatter((change_dir() / f"{story_id}.md").read_text(encoding="utf-8"))
        self.assertEqual((front["status"], front["owner"]), ("Ready", "ana"))
        self.assertFalse((project_dir() / f"{story_id}.md").exists())  # no copy in the project backlog
        self.assertEqual(read_json(base() / layout.rel("state"), {})["story_lifecycle"][story_id]["status"], "Ready")
        self.assertEqual(story_ids.find_story_path(base(), story_id), change_dir() / f"{story_id}.md")

    def test_backlog_status_lists_open_change_line(self):
        res = self.backlog()
        board_path = base() / layout.rel("backlog_board")
        run_ok(["backlog-status", PROJECT])
        board = board_path.read_text(encoding="utf-8")
        self.assertIn(f"- CHG-001: {len(res['stories'])} stories open in {CHANGE_BACKLOG}", board)
        self.assertNotIn(f"`{res['stories'][0]}`", board)  # the project board lists project stories only
        update_state(PROJECT, project_language="es")  # injects: the board line is read in the project language
        run_ok(["backlog-status", PROJECT])
        self.assertIn(f"- CHG-001: {len(res['stories'])} historias abiertas en {CHANGE_BACKLOG}", board_path.read_text(encoding="utf-8"))

    def test_no_open_change_line_without_change_stories(self):
        run_ok(["backlog-status", PROJECT])
        self.assertNotIn("CHG-001:", (base() / layout.rel("backlog_board")).read_text(encoding="utf-8"))

    def test_change_story_ids_stable_on_rerun(self):
        first = self.backlog()
        text = {p.name: p.read_bytes() for p in change_dir().glob("*.md")}
        second = self.backlog()
        self.assertEqual(second["stories"], first["stories"])
        self.assertEqual({p.name: p.read_bytes() for p in change_dir().glob("*.md")}, text)
        self.assertFalse({p.name for p in project_dir().glob("*.md")} & {f"{sid}.md" for sid in first["stories"]})

    def test_story_dirs_find_and_closed_change(self):
        res = self.backlog()
        story_id = res["stories"][0]
        self.assertEqual(story_ids.story_dirs(base()), [project_dir(), change_dir()])
        self.assertEqual(story_ids.story_dirs(base(), open_changes=False), [project_dir()])
        self.assertEqual(story_ids.find_story_path(base(), "EPIC-001"), project_dir() / "EPIC-001.md")
        self.assertEqual(story_ids.find_story_path(base(), "EPIC-CHG-001"), change_dir() / "EPIC-CHG-001.md")
        self.assertIsNone(story_ids.find_story_path(base(), "US-999"))
        # closed: nothing sets the status yet; by hand. The stories are then the project's, found by frontmatter `change:`
        record = read_json(base() / layout.rel("state"), {})["changes"][self.cid]
        update_state(PROJECT, changes={self.cid: {**record, "status": "closed"}})  # injects: nothing sets it yet (a later task)
        self.assertEqual(story_ids.story_dirs(base()), [project_dir()])
        self.assertEqual(story_ids.change_story_paths(base(), self.cid), [])  # still in the change folder: none moved yet
        moved = project_dir() / f"{story_id}.md"
        moved.write_bytes((change_dir() / f"{story_id}.md").read_bytes())
        self.assertEqual(story_ids.change_story_paths(base(), self.cid), [moved])
        self.assertEqual(story_ids.find_story_path(base(), story_id), moved)


class GovernedGlobs(unittest.TestCase):
    def test_governed_globs_cover_change_backlog(self):
        from sentinel.governed_artifacts import WORKSPACE_GLOBS
        from sentinel.hooks_logic import governed_artifact_deny_reason

        self.assertIn(GLOB, WORKSPACE_GLOBS)
        concrete = "workspaces/_own/projects/PROV_ALTA/4_changes/CHG-001/3_deliverables/backlog/US-001.md"
        self.assertIsNotNone(governed_artifact_deny_reason("Write", concrete))
        kilo = (ROOT / "kilo.jsonc").read_text(encoding="utf-8")
        self.assertIn(f'"workspaces/*/projects/*/{GLOB}": "deny"', kilo)
        settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        self.assertIn(GLOB, settings["_comment"])


if __name__ == "__main__":
    unittest.main()
