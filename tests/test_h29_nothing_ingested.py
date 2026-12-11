"""H29-11 (0.54.0, CD-01): `/maturity` before `/ingest` leaves the workspace "nothing ingested".

`/maturity` moved the phase to `maturity_evaluated`; `/specs` and `/backlog` then sent the BA to `/resolve-gaps` and
`/validate` lost `nothing_generated_yet`. The phase now stays `initialized`, and every reader asks `nothing_ingested`.
"""
from __future__ import annotations

import json
import unittest

from sentinel.core.paths import state_path
from sentinel.core.state import nothing_ingested
from tests.inc9d_support import FX, stage, JsonBackend, cli, ok, next_step, workdir
from tests.guide_paths import expected_defect
from tests.test_h28_2d_legacy import unpack_legacy

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

ZZ = "ZZE2"


def phase(pid: str) -> str:
    return json.loads(state_path(pid).read_text(encoding="utf-8"))["phase"]


class TestMaturityBeforeIngest(unittest.TestCase):
    def setUp(self) -> None:
        self._cm = workdir()
        self.dir = self._cm.__enter__()
        self.addCleanup(self._cm.__exit__, None, None, None)
        ok("init", ZZ)
        ok("maturity", ZZ)

    def test_phase_stays_initialized_and_next_says_ingest(self) -> None:
        self.assertEqual(phase(ZZ), "initialized")
        self.assertTrue(nothing_ingested(ZZ))
        self.assertIn("/ingest", json.dumps(ok("next", ZZ).json))

    def test_specs_and_backlog_refuse_before_ingest(self) -> None:
        for command in ("specs", "backlog"):
            res = cli(command, ZZ)
            self.assertEqual(res.code, 4, command)
            self.assertIn("before /ingest", res.err, command)
            self.assertNotIn("/resolve-gaps", res.err, command)
            self.assertIn("/ingest", next_step(res.err), command)

    def test_validate_says_nothing_generated_yet(self) -> None:
        warnings = ok("validate", ZZ).json["warnings"]
        self.assertTrue(any("nothing_generated_yet" in w for w in warnings), warnings)

    def test_legacy_state_maturity_evaluated_without_gaps_reads_as_nothing_ingested(self) -> None:
        """A workspace already moved by 0.51.0 (`maturity_evaluated`, no gaps.md) gets the same answer."""
        from sentinel.core.state import update_state

        update_state(ZZ, phase="maturity_evaluated")  # injects: the phase an old /maturity left behind, which the fixed code no longer writes
        self.assertTrue(nothing_ingested(ZZ))
        res = cli("specs", ZZ)
        self.assertEqual(res.code, 4)
        self.assertIn("before /ingest", res.err)


class TestChangeOnlyWorkspace(unittest.TestCase):
    def test_a_workspace_holding_a_change_is_not_nothing_ingested(self) -> None:
        with workdir():
            ok("init", ZZ)
            stage(["request_alta_en.md"], FX)
            ok("ingest", ZZ, "--source", "input/request_alta_en.md", "--change")
            self.assertFalse(nothing_ingested(ZZ))
            status = json.dumps(ok("status", ZZ).json)
            self.assertNotIn("Nothing has been ingested", status)
            res = cli("validate", ZZ)  # a change-only workspace refuses with the change's command, never "nothing"
            self.assertNotIn("nothing_generated_yet", res.out + res.err)


class TestLegacyFixtureUnchanged(unittest.TestCase):
    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_specs_on_the_047_workspace_is_not_a_before_ingest_refusal(self) -> None:
        with workdir() as folder:
            unpack_legacy(folder)
            self.assertFalse(nothing_ingested("ALTA_PROV"))
            res = cli("specs", "ALTA_PROV")
            self.assertNotIn("before /ingest", res.err)
            self.assertNotIn("/resolve-gaps", res.err)  # no maturity-BLOCKED refusal either
            self.assertEqual(res.code, 0, res.err)  # /specs runs on the matured 0.47.0 workspace as it did before


if __name__ == "__main__":
    unittest.main()
