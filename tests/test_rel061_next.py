"""0.61.0 (C1, C2, C4, D-2 tail, D-5 tail): `/next` and `/change --close` stay honest."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import SnapshotWorkspaceCase, run_ok  # noqa: E402
from sentinel.cli import main  # noqa: E402
from sentinel.workspace import read_json, update_state, workspace_path  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def run3(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def next_line(err: str) -> str:
    return "".join(line for line in err.splitlines() if line.startswith("next step:"))


class ChangeOnlyClosed(SnapshotWorkspaceCase):
    """A change-only workspace whose only change is closed (the state fact `/change --close` records)."""

    @classmethod
    def build_workspace(cls):
        shutil.copy(FIXTURES / "change_borrador.md", Path.cwd() / "pedido.md")
        run_ok(["init", "BORR"])
        run_ok(["ingest", "BORR", "--source", "pedido.md", "--change"])

    def _close(self) -> None:
        from sentinel.changes import list_changes

        changes = list_changes("BORR")
        for record in changes.values():
            record.update(status="closed", closed_at="2026-12-01T00:00:00")
        update_state("BORR", changes=changes)  # injects: every change closed without walking each close gate

    def test_c1_close_refuses_a_placeholder_closer_and_records_nothing(self) -> None:
        from sentinel.changes import list_changes

        before = json.dumps(list_changes("BORR"), sort_keys=True)
        code, out, err = run3(["change", "BORR", "--close", "CHG-001", "--by", "..."])
        self.assertEqual(code, 3, out + err)
        self.assertIn("--by", err)
        self.assertEqual(before, json.dumps(list_changes("BORR"), sort_keys=True))

    def test_c2_every_change_closed_points_to_a_new_change_not_the_closed_one(self) -> None:
        self._close()
        code, out, err = run3(["specs", "BORR"])
        self.assertNotEqual(code, 0)
        self.assertNotIn("--change CHG-001", err)
        self.assertTrue("cerrados" in err or "every one is closed" in err, err)
        self.assertIn("--change", err)  # /ingest P --source FILE --change
        self.assertIn("/ingest BORR --source", next_line(err))
        step = json.loads(run3(["next", "BORR"])[1])
        self.assertNotEqual(step["key"], "brief_settings")
        self.assertNotIn("CHG-001", step["command"])
        self.assertIn("--change", step["command"])
        self.assertTrue(step["command"].startswith("/ingest BORR"))

    def test_unsupported_file_in_sources_is_a_warning_in_the_verdict_not_a_blocker(self) -> None:
        folder = workspace_path("BORR") / "1_sources"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "norma.pdf").write_bytes(b"%PDF-1.4")
        verdict = json.loads(run3(["status", "BORR"])[1])["verdict"]
        self.assertTrue(any("norma.pdf" in w for w in verdict["warnings"]), verdict["warnings"])
        self.assertFalse(any("norma.pdf" in b for b in verdict["blockers"]))


class ScopedReleaseNext(unittest.TestCase):
    """The NOVA series of test_rel061_release_freeze (r1 closed, r2 open), built once."""

    @classmethod
    def setUpClass(cls) -> None:
        from tests.test_rel061_release_freeze import ClosedReleaseIsFrozen as F

        cls._f = F
        F.setUpClass()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._f.tearDownClass()

    def _next(self, *argv: str) -> dict:
        code, out = self._f.cli("next", "NOVA", *argv)
        self.assertEqual(code, 0, out)
        return json.loads(out)

    def test_c4_text_and_command_both_carry_the_release(self) -> None:
        step = self._next("--release", "r2")
        self.assertIn("--release r2", step["command"])
        self.assertIn("--release r2", step["text"])

    def test_c4_health_fix_keeps_the_release_in_command_and_text(self) -> None:
        from sentinel import release_scope
        from sentinel.readiness_verdict import health_fix_step

        fix = {"kind": "stale", "label": "Stale.", "fix": "Run /story-status NOVA --story US-001 --set Draft.",
               "steps": ["/story-status NOVA --story US-001 --set Draft"], "findings": []}
        release_scope._ACTIVE.update(release="r2")
        try:
            step = health_fix_step("NOVA", [fix], only_backlog=False)
        finally:
            release_scope._ACTIVE.pop("release", None)
        self.assertIn("--release r2", step["command"])
        self.assertIn("--release r2", step["text"])

    def test_d2_closed_release_next_is_terminal_not_handoff(self) -> None:
        step = self._next("--release", "r1")
        self.assertEqual(step["key"], "release_closed")
        self.assertIn("r1 is closed (2026-12-01)", step["text"])
        self.assertEqual(step["command"], "/status NOVA --release r1")
        self.assertNotEqual(self._next("--release", "r2")["key"], "release_closed")

    def test_d2_closed_release_status_verdict_next_step_agrees(self) -> None:
        code, out = self._f.cli("status", "NOVA", "--release", "r1")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["verdict"]["next_step"]["key"], "release_closed")


class DeletedStoryNext(unittest.TestCase):
    def test_d5_only_backlog_names_backlog_not_health(self) -> None:
        from tests.test_rel061_deleted_story import DeletedStoryTest as D, story_file
        from tests.h28_support import P, cli

        case = D("test_backlog_regenerates_a_deleted_story_file")
        case.setUp()
        try:
            story_file().unlink()
            step = json.loads(cli("next", P).out)
            self.assertEqual(step["key"], "health")
            self.assertTrue(step["command"].startswith(f"/backlog {P}"), step["command"])
        finally:
            case._ctx.__exit__(None, None, None)


if __name__ == "__main__":
    unittest.main()
