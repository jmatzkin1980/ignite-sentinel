"""IMP-441 (Task 8): a replaced story in progress keeps being flagged (D-42, M-3); a Stale story of a change does not stop the project (D-46, M-8)."""
from __future__ import annotations

import json
import unittest

from sentinel.core.paths import workspace_path
from sentinel.health import backlog_lifecycle_findings, collect_health, health_fixes
from sentinel.workspace import read_json, update_state
from tests.inc9d_support import P, JsonBackend, build_to_backlog, cli, ok, workdir
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def _lifecycle(**items: dict) -> None:
    current = read_json(workspace_path(P) / layout.rel("state"), {}).get("story_lifecycle", {})
    update_state(P, story_lifecycle={**current, **items})


def _make_change_story(story_id: str, change_id: str) -> None:
    """A story the change wrote: a copy of the first project story with `change:` in its front matter."""
    backlog = layout.artifact_path(workspace_path(P), "backlog_dir")
    source = sorted(backlog.glob("US-*.md"))[0]
    text = source.read_text(encoding="utf-8").replace("---\n", f"---\nchange: {change_id}\n", 1)
    (backlog / f"{story_id}.md").write_text(text, encoding="utf-8")


def _first_story() -> str:
    return sorted(p.stem for p in (layout.artifact_path(workspace_path(P), "backlog_dir")).glob("US-*.md"))[0]


class TestReplacementReview(unittest.TestCase):
    def test_replaced_story_in_progress_shows_health_warning_and_status_line(self) -> None:
        with workdir():
            build_to_backlog()
            story = _first_story()
            _lifecycle(**{story: {"status": "In Progress", "owner": "ana", "replacement_review": "US-099"}})
            health = ok("health", P).json
            warned = [w for w in health["warnings"] if story in w and "US-099" in w]
            self.assertEqual(len(warned), 1, health["warnings"])
            self.assertIn(f"/story-status {P} --story {story}", warned[0])
            status = ok("status", P).json
            lines = [w for w in status.get("warnings", []) if story in json.dumps(w)]
            self.assertEqual(len(lines), 1, status.get("warnings"))

    def test_replaced_story_warning_in_spanish(self) -> None:
        with workdir():
            build_to_backlog()
            story = _first_story()
            update_state(P, project_language="es")
            _lifecycle(**{story: {"status": "In Progress", "owner": "", "replacement_review": "US-099"}})
            warned = [w for w in collect_health(P)["warnings"] if story in w]
            self.assertEqual(len(warned), 1)
            self.assertIn("reemplaz", warned[0])

    def test_warning_does_not_block_backlog(self) -> None:
        with workdir():
            build_to_backlog()
            story = _first_story()
            _lifecycle(**{story: {"status": "In Progress", "owner": "ana", "replacement_review": "US-099"}})
            self.assertEqual(collect_health(P)["findings"], [])
            self.assertEqual(ok("health", P).json["verdict"], "CLEAN")
            self.assertEqual(cli("backlog", P).code, 0)

    def test_warning_clears_when_story_done_or_stale(self) -> None:
        with workdir():
            build_to_backlog()
            story = _first_story()
            for status in ("Done", "Stale"):
                _lifecycle(**{story: {"status": status, "owner": "ana", "replacement_review": "US-099", "replaced_by": "US-099"}})
                self.assertEqual([w for w in collect_health(P)["warnings"] if story in w], [], status)

    def test_project_without_replacement_has_no_status_warnings_key(self) -> None:
        with workdir():
            build_to_backlog()
            self.assertNotIn("warnings", ok("status", P).json)


class TestChangeStaleDoesNotBlockProject(unittest.TestCase):
    def test_change_stale_story_does_not_block_project_backlog_with_wrong_step(self) -> None:
        with workdir():
            build_to_backlog()
            _make_change_story("US-900", "CHG-001")
            _lifecycle(**{"US-900": {"status": "Stale", "owner": ""}})
            self.assertEqual(backlog_lifecycle_findings(P), [])
            self.assertEqual(collect_health(P)["findings"], [])
            self.assertEqual(ok("health", P).json["verdict"], "CLEAN")
            self.assertFalse(any("/story-status" in json.dumps(f) for f in health_fixes(P)))

    def test_project_stale_story_still_blocks(self) -> None:
        with workdir():
            build_to_backlog()
            story = _first_story()
            _make_change_story("US-900", "CHG-001")
            _lifecycle(**{story: {"status": "Stale", "owner": ""}, "US-900": {"status": "Stale", "owner": ""}})
            found = backlog_lifecycle_findings(P)
            self.assertEqual(len(found), 1)
            self.assertIn(story, found[0])
            self.assertNotIn("US-900", found[0])
            self.assertEqual(ok("health", P).json["verdict"], "DIRTY")

    def test_mixed_workspace_names_change_step(self) -> None:
        with workdir():
            build_to_backlog()
            _make_change_story("US-900", "CHG-001")
            _lifecycle(**{"US-900": {"status": "Stale", "owner": ""}})
            warned = [w for w in collect_health(P)["warnings"] if "US-900" in w]
            self.assertEqual(len(warned), 1)
            self.assertIn(f"/next {P} --change CHG-001", warned[0])
            self.assertNotIn("/story-status", warned[0])


class TestHealthFixesLanguage(unittest.TestCase):
    def test_fix_sentences_follow_workspace_language(self) -> None:
        with workdir():
            build_to_backlog()
            story = _first_story()
            _lifecycle(**{story: {"status": "Stale", "owner": ""}})
            en = [f["fix"] for f in health_fixes(P)]
            self.assertTrue(any(f.startswith("Review each story") for f in en), en)
            update_state(P, project_language="es")
            es = [f["fix"] for f in health_fixes(P)]
            self.assertTrue(any(f.startswith("Revisá cada historia") for f in es), es)
            self.assertFalse(any("Review" in f for f in es), es)


if __name__ == "__main__":
    unittest.main()
