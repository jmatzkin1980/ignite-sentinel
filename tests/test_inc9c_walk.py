"""IMP-439 (0.43.0): a short end-to-end walk of the two journeys, run through the CLI.

It is a semantic check of what 0.43.0 fixed, not more coverage. The pieces are the runs the guide scenarios already build.

Project, in en and es: init, ingest, gaps --top, brief, resolve-gaps, status = health, specs, backlog, quality, next = handoff.
Change: a consolidation that overrules a value is INVALID and /next names the fix; the corrected run is VALID; a closed release
with a late unit and no open release makes /next ask for `/split --propose`.
Series of a project: answering GAP-SPLIT-CLIENT does not refuse the next --move. Not covered: GAP-SPLIT-CLIENT on the series of
a change (only a project series asks it), and regenerating the overruled change in place (the corrected run stands for it).
"""
from __future__ import annotations

import json
import os
import unittest

from tests import test_guide_scenarios_change as C
from tests.test_guide_scenarios_project import FX, FX_ES, P, cli, ok, stage, workdir
from tests.test_inc9c_series_decisions import MOVE, confirmed_series

_OLD = None


def setUpModule() -> None:
    global _OLD
    _OLD = os.environ.get("SENTINEL_MEMORY_BACKEND")
    os.environ["SENTINEL_MEMORY_BACKEND"] = "json"


def tearDownModule() -> None:
    if _OLD is None:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    else:
        os.environ["SENTINEL_MEMORY_BACKEND"] = _OLD
    C.tearDownModule()


class TestProjectWalk(unittest.TestCase):
    def walk(self, request: str, answers: str, source) -> None:
        with workdir():
            stage([request, answers], source)
            ok("init", P)
            ok("ingest", P, "--source", f"input/{request}")
            top = ok("gaps", P, "--top", "5").json
            self.assertTrue(top["round"], "the first round has questions")
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            ok("resolve-gaps", P, "--source", f"input/{answers}")
            status, health = ok("status", P).json, ok("health", P).json
            self.assertEqual(status["health"], health["verdict"], "/status and /health agree")
            for command in ("specs", "backlog", "quality"):
                ok(command, P)
            self.assertEqual(ok("next", P).json["key"], "handoff")

    def test_project_walk_in_english(self) -> None:
        self.walk("request_alta_en.md", "answers_alta_en.md", FX)

    def test_project_walk_in_spanish(self) -> None:
        self.walk("pedido_alta.md", "respuestas_alta.md", FX_ES)


class TestChangeWalk(unittest.TestCase):
    def test_overruled_value_is_invalid_and_next_names_the_fix(self) -> None:
        validate = C.control()["validate"]
        self.assertEqual((validate.code, validate.json["verdict"]), (5, "INVALID"))
        self.assertIn(C.LOSING, json.dumps(validate.json["findings"]))
        step = C.control()["next_done"].json
        self.assertTrue(step["command"].startswith("/extract "), step)
        corrected = C.chain()["validate"]
        self.assertEqual((corrected.code, corrected.json["verdict"]), (0, "VALID"))

    def test_late_unit_with_every_release_closed_asks_for_a_new_release(self) -> None:
        series = C.change_series()
        self.assertEqual(series["move_late"].json["status"], "moved")
        nxt = series["next_no_open_release"].json
        self.assertEqual(nxt["key"], "series_closed_units")
        self.assertIn("--propose", nxt["command"])
        self.assertNotIn("--move", nxt["command"])

    def test_answering_split_client_keeps_the_move_open(self) -> None:
        with workdir():
            confirmed_series()
            answered = ok("resolve-gaps", P, "--source", "input/series_client_confirms_en.md").json
            self.assertEqual(answered["closed"], ["GAP-SPLIT-CLIENT"])
            self.assertEqual(cli(*MOVE).json["status"], "moved")


if __name__ == "__main__":
    unittest.main()
