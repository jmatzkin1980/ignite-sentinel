"""IMP-448 (H28 axis 1, release 0.47.0): the walk of the guide, end to end, in English, in Spanish and through a release series.

One scenario per promise of the release: the screens that read the workspace state say the same thing at every step of the
Compras / supplier-registration project: CLEAN with a pending `/ingest` after `/init`, DIRTY with the same step on every
screen (and `/quality` refused, exit 4) when a blocking finding appears, CLEAN with `pending` for a node that waits for
`/reindex`, and the same health on the three screens of a release. Fields, keys and exit codes only.
"""
from __future__ import annotations

import os
import unittest

from sentinel.core.paths import workspace_path
from tests.h28_support import (
    FX, FX_ES, P, BuiltProject, JsonBackend, as_text, cli, metric_without_source, ok, payload, stage, step_key, unindexed_node, workdir,
)
from tests.test_inc9c_series_decisions import confirmed_series
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
R1 = ["--release", "r1"]


def screens() -> dict:
    """The four read screens of the project, once each."""
    return {"status": payload("status", P), "health": payload("health", P), "validate": payload("validate", P), "next": payload("next", P)}


class TestFreshProjectInBothLanguages(unittest.TestCase):
    def check(self, request: str, source) -> None:
        with workdir():
            stage([request], source)
            ok("init", P)
            got = screens()
            self.assertEqual((got["status"]["health"], got["health"]["verdict"]), ("CLEAN", "CLEAN"))
            self.assertEqual(got["validate"]["health_blockers"], [])
            for name in ("status", "health"):
                self.assertTrue(got[name]["pending"], f"/{name} lost the pending /ingest")
            self.assertEqual(got["next"]["key"], "ingest")
            ok("ingest", P, "--source", f"input/{request}")
            self.assertNotIn("pending", payload("health", P), "the pending line stayed after /ingest")

    def test_english(self) -> None:
        self.check("request_alta_en.md", FX)

    def test_spanish(self) -> None:
        self.check("pedido_alta.md", FX_ES)


class FiveScreens(BuiltProject):
    """The project built to its quality audit; a blocking finding is injected and then fixed."""

    def agree_on(self, health: str) -> dict:
        got = screens()
        self.assertEqual((got["status"]["health"], got["health"]["verdict"], bool(got["validate"]["health_blockers"])), (health, health, health == "DIRTY"))
        return got

    def test_a_blocking_finding_is_dirty_everywhere_with_one_step_and_the_guard_refuses(self) -> None:
        self.agree_on("CLEAN")
        metric_without_source()
        got = self.agree_on("DIRTY")
        self.assertEqual(got["next"]["key"], step_key(got["status"]))
        self.assertEqual(got["next"]["key"], "health")
        finding = got["health"]["findings"][0]
        self.assertIn(finding, as_text(got["validate"]["health_blockers"]))
        refused = cli("quality", P)
        self.assertEqual(refused.code, 4, refused.err[-400:])
        self.assertIn(finding, refused.err)
        os.remove(layout.artifact_path(workspace_path(P), "specs_dir", name="note.md"))
        self.agree_on("CLEAN")
        self.assertEqual(cli("quality", P).code, 0)

    def test_an_unindexed_node_is_clean_with_pending_until_reindex(self) -> None:
        unindexed_node()
        got = self.agree_on("CLEAN")
        for name in ("status", "health", "next"):
            self.assertIn("NOTE-003", as_text(got[name].get("pending")), f"/{name} does not say what is pending")
        self.assertIn("NOTE-003", as_text(got["validate"]["warnings"]))
        self.assertEqual(cli("quality", P).code, 0, "a pending line stopped /quality")
        ok("reindex", P)
        got = self.agree_on("CLEAN")
        self.assertNotIn("NOTE-003", as_text(got))


class FiveScreensInSpanish(FiveScreens):
    LANGUAGE = "es"

    def test_the_finding_is_spanish_on_every_screen(self) -> None:
        metric_without_source()
        got = self.agree_on("DIRTY")
        finding = got["health"]["findings"][0]
        self.assertNotIn("Metric without", finding)
        self.assertIn(finding, as_text(got["validate"]["health_blockers"]))
        self.assertNotIn("Cannot run", cli("quality", P).err)


class TestReleaseSeries(unittest.TestCase):
    def test_the_three_screens_of_a_release_agree_and_show_no_phantom_blocker(self) -> None:
        with workdir():
            confirmed_series()
            for command in ("specs", "backlog", "quality"):
                ok(command, P, *R1)
            status, valid, health = (payload(name, P, *R1) for name in ("status", "validate", "health"))
            self.assertEqual((status["health"], health["verdict"], valid["health_blockers"]), ("CLEAN", "CLEAN", []))
            self.assertEqual(health["findings"], [])
            self.assertNotIn("is not indexed", as_text([status, valid, health]))


if __name__ == "__main__":
    unittest.main()
