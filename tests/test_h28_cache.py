"""IMP-448 (H28 axis 1, written first; Task 6 and 7 own the cache): `state["health"]` is a cache of the one result, never a source.

After every command that writes, the stored value equals what the single result says; a command that only reads writes nothing; no
code under `sentinel/` reads the stored value to decide (except the log entry of `protocols.py`, which records the value just
written). A workspace from 0.45.0 / 0.46.0 with a stale cache gives screens that agree at the first call.
Fields only.
"""
from __future__ import annotations

import re
import unittest

from tests.guide_paths import ROOT
from tests.h28_support import (
    FX, P, BuiltProject, JsonBackend, expected_health, live_blockers, metric_without_source, ok, payload, stage, step_key,
    stored_health, update_state, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
SENTINEL = ROOT / "sentinel"
# a read of the stored value: `state.get("health"...)`, `workspace.get(...)`, `read_json(...).get("health"...)`
READ = re.compile(r"""(?:\bstate|\bworkspace|read_json\([^\n]*?\))\.get\(\s*["']health["']""")
# the log entry records the value just written; the board reads the /status model (`workspace` there is project_status, computed)
ALLOWED = (("workspace_state.py", None), ("protocols.py", '"health": state.get("health", "UNKNOWN")'),
           ("dashboard.py", 'workspace.get("health", "UNKNOWN")'))


class TestStoredEqualsComputed(unittest.TestCase):
    def test_after_every_command_that_writes_the_cache_is_the_result(self) -> None:
        """`/init` stores DIRTY for a project with no finding at all; the result says CLEAN with a pending `/ingest`."""
        with workdir():
            stage(["request_alta_en.md", "answers_alta_en.md"], FX)
            steps = [
                ("init", P), ("ingest", P, "--source", "input/request_alta_en.md"), ("brief", P, "--profile", "UI", "--genesis", "greenfield"),
                ("resolve-gaps", P, "--source", "input/answers_alta_en.md"), ("specs", P), ("backlog", P), ("quality", P), ("trace", P),
                ("health", P),
            ]
            mismatches = []
            for argv in steps:
                ok(*argv)
                if stored_health() != expected_health():
                    mismatches.append(f"/{argv[0]}: stored {stored_health()}, the result says {expected_health()}")
            self.assertEqual(mismatches, [])


class TestReadOnlyCommandsWriteNothing(BuiltProject):
    def test_status_next_and_validate_do_not_refresh_the_cache(self) -> None:
        """Control, green today: a stale cache is not refreshed by a command that only reads (the log fields it writes are bookkeeping)."""
        metric_without_source()
        update_state(P, health="CLEAN")
        for command in ("status", "next", "validate"):
            ok(command, P)
            self.assertEqual(stored_health(), "CLEAN", f"/{command} wrote the health cache")


class TestNoReaderOfTheCache(unittest.TestCase):
    def test_nothing_under_sentinel_reads_the_stored_health(self) -> None:
        offenders = []
        for path in sorted(SENTINEL.rglob("*.py")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if READ.search(line) and not any(path.name == name and (marker is None or marker in line) for name, marker in ALLOWED):
                    offenders.append(f"{path.relative_to(ROOT).as_posix()}:{number}: {line.strip()[:90]}")
        self.assertEqual(offenders, [], "these lines decide with the cache; the result is the only source")

    def test_the_scanner_sees_a_read(self) -> None:
        self.assertTrue(READ.search('    health = str(state.get("health", "UNKNOWN")).upper()'))
        self.assertTrue(READ.search('    health = str(read_json(state_path(project_id), {}).get("health", ""))'))
        self.assertFalse(READ.search('    updates["health"] = "DIRTY"'))


class TestStaleCacheFromAnOlderRelease(BuiltProject):
    """0.45.0 and 0.46.0 wrote `health` from several places; a workspace may carry a value no finding backs, or miss one."""

    def screens(self) -> dict[str, object]:
        status, health, valid = payload("status", P), payload("health", P), payload("validate", P)
        return {"status": status["health"], "health": health["verdict"], "validate": bool(valid["health_blockers"]),
                "next": payload("next", P)["key"], "step": step_key(status)}

    def test_stale_cache_clean_with_a_finding_every_screen_says_dirty(self) -> None:
        """Control, green today (the guard of this scenario is H28-01, in its own module)."""
        metric_without_source()
        update_state(P, health="CLEAN")
        got = self.screens()
        self.assertEqual((got["status"], got["health"], got["validate"]), ("DIRTY", "DIRTY", True))
        self.assertEqual(got["next"], got["step"])

    def test_stale_cache_dirty_without_a_finding_every_screen_says_clean(self) -> None:
        update_state(P, health="DIRTY")
        got = self.screens()
        self.assertEqual((got["status"], got["health"], got["validate"]), ("CLEAN", "CLEAN", False))
        self.assertEqual(got["next"], got["step"], "`/next` follows the cache: it names a step `/status` does not")
        self.assertNotEqual(got["next"], "health")
        self.assertEqual(live_blockers(), [])


if __name__ == "__main__":
    unittest.main()
