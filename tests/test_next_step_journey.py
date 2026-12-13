"""IMP-325: one verdict of "ready", and a /next that never sends the BA in circles.

The independent review found /next repeating /quality forever (the stage never moves after
/quality), sending a DIRTY project to /backlog or /quality (which refuse it), ignoring a
deleted brief past /brief, and saying "Waiting for client answers" when the BA had assumed
the answer, with no word on how to move on. It also found /status saying READY_WITH_WARNINGS
while the brief v2 said "Ready to build: no".

IMP-449 (H28-14): every /next case is a walk. The Compras / supplier-registration project gets to each state through the
commands a BA runs (or the hand action the guide describes, deleting the brief), and the test reads `/next` as the BA does.
No typed state is built by hand and no health is injected: a DIRTY project is DIRTY because `/health` says so.

"After /quality the next step is the handoff" is not repeated here: `tests/test_inc9c_walk.py` (`TestProjectWalk`, en and es)
walks the same request through specs, backlog and quality and asserts `handoff`, and so does the guide journey
(`tests/test_guide_scenarios_project.py`, `test_audit_and_handoff`).
"""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from sentinel.readiness_verdict import brief_ready_to_build
from tests.h28_support import (
    FX_ES, P, Checkpoints, JsonBackend, assume_blocking_gap, delete_brief, ok, payload, report_open_feedback, stage, workdir,
)
from sentinel.core import layout

_BACKEND = JsonBackend()
REQUEST, ANSWERS = "request_alta_en.md", "answers_alta_en.md"


def setUpModule() -> None:
    _BACKEND.up()


def tearDownModule() -> None:
    _BACKEND.down()


class NextStepWalk(unittest.TestCase):
    """English walk: init -> ingest -> brief (checkpoint `brief`) -> resolve-gaps (`answered`) -> specs -> backlog (`backlog`)."""

    _ctx = None

    @classmethod
    def setUpClass(cls) -> None:
        cls._ctx = workdir()
        cls.points = Checkpoints(cls._ctx.__enter__())
        stage([REQUEST, ANSWERS])
        ok("init", P)
        ok("ingest", P, "--source", f"input/{REQUEST}")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        cls.points.save("brief")
        ok("resolve-gaps", P, "--source", f"input/{ANSWERS}")
        cls.points.save("answered")
        ok("specs", P)
        ok("backlog", P)
        cls.points.save("backlog")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._ctx.__exit__(None, None, None)

    def next_after(self, walk: str, key: str) -> dict:
        """`/next` after the named steps; on a wrong key the message names the steps and what `/next` answered."""
        step = payload("next", P)
        self.assertEqual(step["key"], key, f"/next {P} after {walk}: got {step['key']!r} ({step['text']})")
        return step

    def test_before_quality_it_is_still_quality(self):
        self.points.restore("backlog")
        self.next_after("backlog", "quality")

    def test_dirty_project_is_sent_to_health(self):
        self.points.restore("backlog")
        report_open_feedback()
        walk = "backlog -> implementation-feedback (IFB-001 open)"
        self.assertEqual(payload("health", P)["verdict"], "DIRTY", f"/health {P} after {walk}")
        step = self.next_after(walk, "health")
        self.assertIn("/implementation-feedback", step["text"])

    def test_deleted_brief_past_brief_is_named(self):
        self.points.restore("backlog")
        delete_brief()
        self.next_after("backlog -> brief deleted by hand", "brief_missing")

    def test_assumed_blocking_gap_explains_the_exit(self):
        self.points.restore("brief")
        assume_blocking_gap()
        step = self.next_after("brief -> assume (ASM-USERS-SCOPE closes_gap GAP-USERS)", "resolve_blocking")
        self.assertIn("An assumption is registered for GAP-USERS", step["text"])
        self.assertIn("never unblocks", step["text"])
        self.assertIn("/resolve-gaps", step["text"])

    def test_non_blocking_gaps_name_specs(self):
        self.points.restore("answered")
        counts = payload("status", P)["gap_counts"]
        self.assertEqual(counts["blocking_open"], 0, counts)
        self.assertGreater(counts["open"], 0, counts)
        step = self.next_after("brief -> resolve-gaps (blocking gaps closed, others open)", "specs")
        self.assertIn("/specs", step["text"])
        self.assertIn("does not wait for the other gaps", step["text"])


class SpanishNextStepWalk(unittest.TestCase):
    def test_deleted_brief_past_brief_is_named_in_spanish(self):
        """The same key in a Spanish workspace: pedido -> respuestas -> /specs, then the brief is deleted by hand."""
        with workdir():
            stage(["pedido_alta.md", "respuestas_alta.md"], FX_ES)
            ok("init", P)
            ok("ingest", P, "--source", "input/pedido_alta.md")
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            ok("resolve-gaps", P, "--source", "input/respuestas_alta.md")
            ok("specs", P)
            delete_brief()
            step = payload("next", P)
            self.assertEqual(step["key"], "brief_missing", f"/next {P} (es) after specs -> brief deleted by hand: got {step}")


class ReadyToBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        (layout.artifact_path(self.temp, "requirements_dir")).mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.temp, ignore_errors=True)

    def brief(self, text):
        (layout.artifact_path(self.temp, "brief")).write_text(text, encoding="utf-8")
        return brief_ready_to_build(self.temp)

    def test_english_no(self):
        result = self.brief("# Brief\n\n> Ready to build: no. 15 pending marks block (§7).\n")
        self.assertIs(result["ready"], False)
        self.assertIn("15 pending marks", result["line"])

    def test_spanish_yes(self):
        self.assertIs(self.brief("Listo para construir: sí. Ninguna marca pendiente bloquea.\n")["ready"], True)

    def test_v1_brief_has_no_line(self):
        self.assertIsNone(self.brief("# Project Brief\n\nNo such line.\n"))


if __name__ == "__main__":
    unittest.main()
