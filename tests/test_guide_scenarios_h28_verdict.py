"""IMP-448 (H28 axis 1, written first; Task 4 owns the readiness verdict of `/status`): the verdict counts health.

Decision of Jose (2026-11-30): the blocking findings of health and the strict drift count in the verdict of `/status`: a
`READY_WITH_WARNINGS` never sits next to `health: DIRTY`. With no finding the verdict does not change at all.
Fields (`health`, `verdict`, `blockers`, `gate_matrix`) only.
"""
from __future__ import annotations

import inspect
import shutil
import unittest

from sentinel.health import collect_health, health_fixes
from sentinel.readiness_verdict import build_readiness_verdict, next_step
from tests.guide_paths import expected_defect
from tests.h28_support import (
    FX, P, JsonBackend, as_text, ok, open_feedback, payload, stage, stale_story, strict_drift, workdir, metric_without_source,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
READY = {"READY", "READY_WITH_WARNINGS"}


class TestVerdictAndHealth(unittest.TestCase):
    """The project of the guide's page 12 closed with the 'ready' answers: its verdict is READY_WITH_WARNINGS."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._ctx = workdir()
        cls.tmp = cls._ctx.__enter__()
        stage(["request_alta_en.md", "answers_alta_en.md", "answers_alta_ready_en.md"], FX)
        ok("init", P)
        ok("ingest", P, "--source", "input/request_alta_en.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("resolve-gaps", P, "--source", "input/answers_alta_en.md")
        ok("resolve-gaps", P, "--source", "input/answers_alta_ready_en.md")
        ok("specs", P)
        ok("backlog", P)
        ok("quality", P)
        cls.snap = cls.tmp / "snap"
        shutil.copytree(cls.tmp / "workspaces", cls.snap)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._ctx.__exit__(None, None, None)

    def setUp(self) -> None:
        shutil.rmtree(self.tmp / "workspaces")
        shutil.copytree(self.snap, self.tmp / "workspaces")

    def test_with_no_finding_the_verdict_has_no_health_row(self) -> None:
        """Control, green today: the clean flows of the guide (and their goldens) do not move."""
        status = payload("status", P)
        self.assertEqual((status["health"], status["verdict"]["verdict"]), ("CLEAN", "READY_WITH_WARNINGS"))
        self.assertEqual(status["verdict"]["blockers"], [])
        self.assertNotIn("health", [row["gate"] for row in status["verdict"]["gate_matrix"]])

    @expected_defect("H28-08")
    def test_the_verdict_never_says_ready_next_to_a_dirty_health(self) -> None:
        stale_story()
        open_feedback()
        metric_without_source()
        status = payload("status", P)
        self.assertEqual(status["health"], "DIRTY")
        self.assertNotIn(status["verdict"]["verdict"], READY, "READY next to health: DIRTY")
        self.assertEqual(status["verdict"]["verdict"], "NOT_READY")

    @expected_defect("H28-08")
    def test_each_fix_of_health_is_a_blocker_of_the_verdict_and_a_gate_row(self) -> None:
        stale_story()
        open_feedback()
        metric_without_source()
        fixes = health_fixes(P, collect_health(P, read_only=True))
        self.assertGreaterEqual(len(fixes), 3)  # the stale story, the open feedback and the unsourced metric
        verdict = payload("status", P)["verdict"]
        blockers = as_text(verdict["blockers"])
        for finding in ("note.md", "US-001"):
            self.assertIn(finding, blockers, f"no blocker of the verdict names {finding}")
        self.assertGreaterEqual(len(verdict["blockers"]), len(fixes), "one blocker per fix")
        rows = [row for row in verdict["gate_matrix"] if row["gate"] == "health"]
        self.assertEqual([row["blocks"] for row in rows], [True], "the gate matrix has no blocking `health` row")

    @expected_defect("H28-09")
    def test_strict_drift_is_dirty_everywhere_and_one_blocker_in_the_verdict(self) -> None:
        """Today the verdict calls it a blocker while `/status` and `/health` list a warning and say CLEAN."""
        strict_drift()
        status = payload("status", P)
        self.assertEqual(status["health"], "DIRTY")
        self.assertEqual(payload("health", P)["verdict"], "DIRTY")
        self.assertEqual(status["verdict"]["verdict"], "NOT_READY")
        drifted = [b for b in status["verdict"]["blockers"] if "DRIFTED" in b]
        self.assertEqual(len(drifted), 1, "the drift line must be one blocker, never two (the verdict's own and health's)")

    def test_strict_drift_is_a_blocker_of_the_verdict_today(self) -> None:
        """Control, green today: the verdict already counts the strict drift (its own gate)."""
        strict_drift()
        verdict = payload("status", P)["verdict"]
        self.assertEqual(verdict["verdict"], "NOT_READY")
        self.assertEqual(len([b for b in verdict["blockers"] if "DRIFTED" in b]), 1)

    @expected_defect("H28-08")
    def test_the_readers_take_the_one_result_as_a_parameter(self) -> None:
        """`/status` computes the result once and passes it: the verdict and the next step accept it (Task 4)."""
        for function in (build_readiness_verdict, next_step):
            self.assertIn("health_state", inspect.signature(function).parameters, function.__name__)


if __name__ == "__main__":
    unittest.main()
