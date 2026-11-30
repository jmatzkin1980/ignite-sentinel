"""IMP-448 (H28 axis 1, written first; Task 9 owns the release scope): the health of a release is its own.

Decision of Jose (2026-11-30): `/status --release rN`, `/validate --release rN` and `/health --release rN` calculate on the
mirror of that release and agree; the project's index checks do not apply to it ("RAW-001 is not indexed" never shows); a
feedback open in r1 dirties r1 and not the project; the `health` copy kept in the mirror is not read.
Fields, `/next` keys and exit codes only.
"""
from __future__ import annotations

import json
import shutil

from tests.guide_paths import expected_defect
from tests.h28_support import FX, P, BuiltProject, JsonBackend, as_text, next_key, ok, payload, stage, workdir
from tests.test_inc9c_series_decisions import confirmed_series

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
R1 = ["--release", "r1"]


class BuiltSeries(BuiltProject):
    """A project cut in three releases and confirmed, r1 derived to its quality audit."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._ctx = workdir()
        cls.tmp = cls._ctx.__enter__()
        stage(["feedback_alta_en.json"], FX)
        confirmed_series()
        for command in ("specs", "backlog", "quality"):
            ok(command, P, *R1)
        cls.snap = cls.tmp / "snap"
        shutil.copytree(cls.tmp / "workspaces", cls.snap)

    def mirror_state(self):
        return self.tmp / "workspaces" / P / ".series_work" / "r1" / "workspaces" / P / "state.json"

    def screens(self) -> dict:
        """What the three screens of r1 say: health, and the blockers each one names."""
        status = payload("status", P, *R1)
        valid = payload("validate", P, *R1)
        health = payload("health", P, *R1)  # `/health` does not take --release today: this is where a red test breaks
        return {
            "health": (status["health"], health["verdict"]),
            "blockers": (sorted(b["finding"] for b in valid["health_blockers"]), sorted(health["findings"])),
            "text": as_text([status, valid, health]),
        }


class TestReleaseScreensAgree(BuiltSeries):
    @expected_defect("H28-07")
    def test_a_derived_release_is_clean_on_the_three_screens(self) -> None:
        screens = self.screens()
        self.assertEqual(screens["health"], ("CLEAN", "CLEAN"))
        self.assertEqual(screens["blockers"], ([], []))
        self.assertNotIn("is not indexed in memory", screens["text"], "a project check (the index) leaked into the release")

    def test_the_release_never_asks_for_the_project_index_today(self) -> None:
        """Control, green today: the screens that exist already hide the project's index lines."""
        text = as_text([payload("status", P, *R1), payload("validate", P, *R1)])
        self.assertNotIn("is not indexed in memory", text)

    @expected_defect("H28-07")
    def test_a_feedback_open_in_r1_dirties_r1_and_not_the_project(self) -> None:
        ok("implementation-feedback", P, *R1, "--source", "input/feedback_alta_en.json")
        screens = self.screens()
        self.assertEqual(screens["health"], ("DIRTY", "DIRTY"))
        self.assertEqual(screens["blockers"][0], screens["blockers"][1])
        self.assertIn("US-001", as_text(screens["blockers"][0]))
        self.assertEqual((payload("status", P)["health"], payload("health", P)["verdict"]), ("CLEAN", "CLEAN"))

    @expected_defect("H28-07")
    def test_the_health_copy_kept_in_the_mirror_is_not_read(self) -> None:
        """A mirror that says DIRTY with nothing behind it: `/status --release` computes CLEAN, `/next --release` reads the copy."""
        state = json.loads(self.mirror_state().read_text(encoding="utf-8"))
        state["health"] = "DIRTY"
        self.mirror_state().write_text(json.dumps(state), encoding="utf-8")
        self.assertEqual(payload("status", P, *R1)["health"], "CLEAN")
        self.assertNotEqual(next_key(*R1), "health")
        self.assertEqual(payload("health", P, *R1)["verdict"], "CLEAN")
