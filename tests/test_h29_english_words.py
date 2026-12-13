"""H29-10 (0.54.0, SC-10b): an English workspace was told Spanish enum words (`--kind contradicciones`, `--role linea_de_base`).

Ruling: the stored keys stay the canonical Spanish ones (`state.json`, JSON files); every input accepts the English alias and
everything printed for an English workspace uses the English word. Compras / supplier registration.
"""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from tests.change_inc8b_flow import isolated_flow
from tests.test_guide_scenarios_change import CHANGE_INPUT, PID, Run, write_inputs
from sentinel.workspace import workspace_path
from sentinel.core import layout


def _walk(work: Path) -> tuple[Run, str]:
    inp = write_inputs(work, CHANGE_INPUT)
    f = lambda name: str(inp / name)  # noqa: E731
    run = Run(work)
    run.do("init", "init", PID)
    cid = run.do("ingest", "ingest", PID, "--source", f("change-request.md"), "--change").json["change_id"]
    c = ["--change", cid]
    run.do("scope", "resolve-gaps", PID, "--source", f("scope.md"), *c)
    run.do("next_baseline", "next", PID, *c)
    run.do("sad", "sources", PID, "--load", f("sad.md"), "--role", "baseline", *c)
    run.do("manual", "sources", PID, "--load", f("manual.md"), "--role", "baseline", *c)
    run.do("baseline_answers", "resolve-gaps", PID, "--source", f("baseline-answers.md"), *c)
    run.do("answers", "resolve-gaps", PID, "--source", f("answers.md"), *c)
    run.do("next_crosses", "next", PID, *c)
    run.do("harvest", "harvest", PID, "--source", f("harvest.md"), *c)
    run.do("prototype", "sources", PID, "--load", f("prototype.html"), "--role", "new_design", *c)
    run.do("cross_design", "cross", PID, *c, "--kind", "design", "--claims", f("cross-design.md"))
    run.do("answers_crosses_1", "resolve-gaps", PID, "--source", f("answers-crosses.md"), *c)
    run.do("next_one_left", "next", PID, *c)
    run.do("cross_contradictions", "cross", PID, *c, "--kind", "contradictions", "--claims", f("cross-contradictions.md"))
    run.do("status", "status", PID, *c)
    return run, cid


class EnglishWords(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.mkdtemp(prefix="sentinel_h29_words_")
        work = Path(cls._tmp)
        cls._cm = isolated_flow(work)
        cls._cm.__enter__()
        cls.run_, cls.cid = _walk(work)

    @classmethod
    def tearDownClass(cls) -> None:
        import shutil
        cls._cm.__exit__(None, None, None)
        shutil.rmtree(cls._tmp, ignore_errors=True)

    def test_inputs_accept_english_and_store_the_canonical_key(self) -> None:
        by_role = self.run_["status"].json["sources"]["by_role"]
        self.assertTrue(by_role["linea_de_base"])
        self.assertTrue(by_role["diseno_nuevo"])
        base = layout.artifact_path(workspace_path(PID), "crosses_dir", change=self.cid)
        self.assertTrue((base / "diseno.json").is_file())
        self.assertTrue((base / "contradicciones.json").is_file())

    def test_sources_id_role_and_sync_role_accept_english_and_store_spanish(self) -> None:
        from tests.test_guide_scenarios_change import run_all

        c = ["--change", self.cid]
        code, out, err = run_all(["sources", PID, "--id", "F-03", "--role", "baseline"])
        self.assertEqual(code, 0, err)
        note = Path(self._tmp) / "input" / "late-note.md"
        note.write_text("The supplier registration form also asks for a tax id.", encoding="utf-8")
        code, out, err = run_all(["sync", PID, *c, "--source", str(note), "--role", "request"])
        self.assertEqual(code, 0, err)
        code, out, err = run_all(["status", PID, *c])
        by_role = json.loads(out)["sources"]["by_role"]
        self.assertIn("F-03", by_role["linea_de_base"])
        self.assertTrue(by_role["pedido"])
        self.assertNotIn("baseline", by_role)
        self.assertNotIn("request", by_role)

    def test_next_prints_english_words_in_an_english_workspace(self) -> None:
        for key in ("next_baseline", "next_crosses", "next_one_left"):
            step = self.run_[key].json
            blob = step["command"] + " " + step["text"]
            for spanish in ("linea_de_base", "diseno_nuevo", "contradicciones", "--kind diseno", "--role pedido"):
                self.assertNotIn(spanish, blob, (key, blob))
        crosses = self.run_["next_crosses"].json
        self.assertEqual(crosses["key"], "crosses")
        self.assertRegex(crosses["text"], r"--kind (design|contradictions) --claims")
        self.assertIn("--role baseline", self.run_["next_baseline"].json["command"])

    def test_missing_message_names_the_english_kind(self) -> None:
        step = self.run_["next_one_left"].json
        self.assertEqual(step["key"], "crosses")
        self.assertIn("--kind contradictions", step["command"])
        self.assertRegex(step["text"], r"missing: internal contradictions of the request \(/cross \S+ --change \S+ --kind contradictions")


class Helpers(unittest.TestCase):
    def test_display_and_normalize(self) -> None:
        from sentinel.crosses import display_kind, normalize_kind
        from sentinel.source_registry import display_role, normalize_role

        self.assertEqual(display_kind("contradicciones", "en"), "contradictions")
        self.assertEqual(display_kind("contradicciones", "es"), "contradicciones")
        self.assertEqual(display_kind("diseno", "en"), "design")
        self.assertEqual(display_kind("linea_de_base", "en"), "baseline")
        self.assertEqual(normalize_kind("Contradictions", "en"), "contradicciones")
        self.assertEqual(display_role("diseno_nuevo", "en"), "new_design")
        self.assertEqual(display_role("pedido", "en"), "request")
        self.assertEqual(display_role("plan_previo", "en"), "prior_plan")
        self.assertEqual(display_role("pedido", "es"), "pedido")
        for word, key in (("request", "pedido"), ("baseline", "linea_de_base"), ("new_design", "diseno_nuevo"),
                          ("prior_plan", "plan_previo"), ("diseno_nuevo", "diseno_nuevo")):
            self.assertEqual(normalize_role(word), key)
        self.assertEqual(normalize_role("nope"), "nope")

    def test_localize_command_words(self) -> None:
        from sentinel.crosses import localize_words

        text = "/cross P --kind contradicciones --claims F; /sources P --load X --role diseno_nuevo; --role pedido|linea_de_base"
        self.assertEqual(localize_words(text, "es"), text)
        english = localize_words(text, "en")
        self.assertIn("--kind contradictions", english)
        self.assertIn("--role new_design", english)
        self.assertIn("--role request|baseline", english)
        self.assertFalse(re.search(r"linea_de_base|diseno_nuevo|contradicciones", english))

    def test_impact_accepts_english_and_prints_english_in_an_english_workspace(self) -> None:
        import argparse

        from sentinel.commands import _gaps
        from sentinel.core.words import localize_words, normalize_impact

        parser = argparse.ArgumentParser()
        _gaps(parser)
        for word, key in (("operational", "operativo"), ("construction", "construccion"), ("operativo", "operativo"),
                          ("Construccion", "construccion")):
            self.assertEqual(parser.parse_args(["P", "--impact", word]).impact, key)
            self.assertEqual(normalize_impact(word), key)
        with self.assertRaises(SystemExit):
            parser.parse_args(["P", "--impact", "nope"])
        text = '/gaps P --change C --id GAP --impact operativo --reason "x"'
        self.assertEqual(localize_words(text, "es"), text)
        self.assertIn("--impact operational", localize_words(text, "en"))


if __name__ == "__main__":
    unittest.main()
