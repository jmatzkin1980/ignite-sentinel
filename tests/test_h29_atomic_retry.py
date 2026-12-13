"""H29-06 (0.52.0): a replace held by another program (Windows) is retried, then refused without a traceback.

`os.replace` raised `PermissionError` while an antivirus or indexer held the destination for a moment and the command
died with a raw traceback. Only the public names `os.replace` and `time.sleep` are patched.
"""
from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from sentinel.core import io as core_io
from sentinel.errors import EXIT_BUSY, WorkspaceBusy, exit_code_for
from tests.inc9d_support import FX, JsonBackend, P, cli, ok, stage, workdir
from sentinel.core import layout
from sentinel.workspace import workspace_path

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
_REAL_REPLACE = os.replace


class TestAtomicWriteRetry(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="sentinel_h29_io_"))
        self.target = self.dir / "note.md"

    def tearDown(self) -> None:
        for item in self.dir.iterdir():
            item.unlink()
        self.dir.rmdir()

    def test_two_denied_replaces_then_success_lands_the_write(self) -> None:
        calls = []

        def flaky(src, dst):
            calls.append(src)
            if len(calls) <= 2:
                raise PermissionError(5, "Access is denied")
            return _REAL_REPLACE(src, dst)

        with mock.patch.object(os, "replace", flaky), mock.patch.object(time, "sleep") as sleep:
            core_io.write_text(self.target, "hello\n", root=self.dir)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "hello\n")
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleep.call_count, 2)

    def test_always_denied_is_workspace_busy_and_leaves_no_temp_file(self) -> None:
        with mock.patch.object(os, "replace", side_effect=PermissionError(5, "Access is denied")), mock.patch.object(time, "sleep"):
            with self.assertRaises(WorkspaceBusy) as caught:
                core_io.write_text(self.target, "hello\n", root=self.dir)
        self.assertEqual(exit_code_for(caught.exception), EXIT_BUSY)
        self.assertIn("note.md", str(caught.exception))
        self.assertIn("could not be replaced: another program holds it, or it is read-only.", str(caught.exception),
                      "final review M-1: a lasting refusal may be a read-only file, not only a held one")
        self.assertIn("Run the command again.", caught.exception.next_step)
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_other_oserrors_are_not_retried(self) -> None:
        with mock.patch.object(os, "replace", side_effect=OSError("disk gone")) as replace, mock.patch.object(time, "sleep"):
            with self.assertRaises(OSError):
                core_io.write_text(self.target, "hello\n", root=self.dir)
        self.assertEqual(replace.call_count, 1)

    def test_the_cli_prints_no_traceback(self) -> None:
        with workdir():
            with mock.patch.object(os, "replace", side_effect=PermissionError(5, "Access is denied")), mock.patch.object(time, "sleep"):
                got = cli("init", P)
        self.assertEqual(got.code, EXIT_BUSY)
        self.assertNotIn("Traceback", got.err)
        self.assertIn("next step: Run the command again.", got.err)

    def test_a_held_file_after_the_command_succeeded_says_check_before_running_again(self) -> None:
        """Release review m-4: the replace fails in `postflight_command`, after the command's own work and its JSON. The advice
        is not "Run the command again." (a second /ingest --change would open a second change): check first."""
        from sentinel import traceability

        held = WorkspaceBusy(layout.rel("traceability_dir", name="traceability.md could not be replaced: another program holds it, or it is read-only."),
                             "Run the command again.")
        with workdir():
            stage(["request_alta_en.md"], FX)
            ok("init", P)
            with mock.patch.object(traceability, "write_traceability_matrix", side_effect=held):
                got = cli("ingest", P, "--source", "input/request_alta_en.md")
            self.assertTrue((layout.artifact_path(workspace_path(P), "gaps")).is_file(), "the ingest itself did not land")
        self.assertEqual(got.code, EXIT_BUSY)
        self.assertIn('"raw_id"', got.out, "the command's own result was not printed")
        self.assertNotIn("Run the command again.", got.err)
        self.assertIn("already succeeded", got.err)
        self.assertIn(f"/status {P}", got.err)
        self.assertNotIn("Traceback", got.err)


if __name__ == "__main__":
    unittest.main()
