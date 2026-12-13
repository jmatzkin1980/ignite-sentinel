"""IMP-439 (D-06) - `/status` and the DIRTY gate say what `/health` computes, without writing.

`/status` used to copy the `health` field of state.json, which only `/health` refreshes: a Stale story left it `CLEAN`
while `/next` and `/health` said `DIRTY`, and `/backlog` ran. Now `/status` computes the verdict in memory.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from sentinel.cli import main
from sentinel.workspace import read_json, state_path, update_state
from sentinel.core import layout
from sentinel.core.paths import workspace_path

RAW = "# Reporting Portal\n\nWe need a reporting portal for the operations team. Data is stored in the legacy billing system.\n"
PID = "STH"


def _run(argv: list[str], code: int = 0) -> tuple[str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        got = main(argv)
    if got != code:
        raise AssertionError(f"{argv} exited {got}, wanted {code}: {out.getvalue()[-600:]} {err.getvalue()[-600:]}")
    return out.getvalue(), err.getvalue()


def _json(argv: list[str]) -> dict:
    return json.loads(_run(argv)[0])


class StatusHealthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.old_backend = os.environ.get("SENTINEL_MEMORY_BACKEND")
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        (self.temp / "raw.md").write_text(RAW, encoding="utf-8")
        _run(["init", PID, "--brief-version", "1"])
        _run(["ingest", PID, "--source", "raw.md"])
        _json(["health", PID])
        update_state(PID, health="CLEAN")  # what a command that sets health on its own criteria leaves behind

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        if self.old_backend is None:
            os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
        else:
            os.environ["SENTINEL_MEMORY_BACKEND"] = self.old_backend
        shutil.rmtree(self.temp, ignore_errors=True)

    def _mark_stale(self) -> None:
        """A Stale story: a finding of `/health` that state.json does not know until `/health` runs."""
        state = read_json(state_path(PID), {})
        update_state(PID, story_lifecycle={**state.get("story_lifecycle", {}), "US-001": {"status": "Stale"}})

    def test_status_health_matches_health_command(self) -> None:
        self._mark_stale()
        status = _json(["status", PID])
        self.assertEqual(status["health"], "DIRTY")  # state.json still says CLEAN: /health has not run yet
        self.assertEqual(_json(["health", PID])["verdict"], status["health"])

    def test_status_next_step_never_contradicts_health_field(self) -> None:
        self._mark_stale()
        status = _json(["status", PID])
        nxt = _json(["next", PID])
        self.assertEqual(status["health"], "DIRTY")
        self.assertEqual(status["next_action"]["key"], nxt["key"])

    def test_stale_story_blocks_backlog_without_prior_health(self) -> None:
        self._mark_stale()
        _, err = _run(["backlog", PID], 4)
        self.assertIn("Stale stories", err)
        self.assertIn("US-001", err)

    def test_status_is_still_read_only(self) -> None:
        self._mark_stale()
        base = workspace_path(PID)
        before = {p: p.read_bytes() for p in base.rglob("*") if p.is_file() and layout.rel("sentinel_dir") not in p.parts}
        _run(["status", PID])
        _run(["status", PID, "--full"])
        after = {p: p.read_bytes() for p in base.rglob("*") if p.is_file() and layout.rel("sentinel_dir") not in p.parts}
        changed = {k.name for k in before if before[k] != after.get(k)}
        self.assertEqual(changed - {layout.rel("state"), "command_protocol_log.md"}, set())  # only the audit trail moves
        self.assertEqual(read_json(state_path(PID), {}).get("health"), "CLEAN")  # nothing was persisted


if __name__ == "__main__":
    unittest.main()
