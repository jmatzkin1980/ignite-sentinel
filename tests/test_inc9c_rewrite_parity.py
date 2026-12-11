"""IMP-439 (D-07, D-16): the same answers rewrite the same places of the brief in es and en; the same request gives the same units.

Root of D-07: the source log was rendered during `/ingest` before the project language was known (English), so a Spanish
brief cited `Source log` at its first compile and `Registro de fuentes` after `/resolve-gaps`; every place with a citation
looked rewritten (1.1, 3.2, 6.1, 6.2) although its answer had not changed. The log is now rendered in the project language.
"""
from __future__ import annotations

import os
import re
import unittest

from sentinel.workspace import workspace_path
from tests.change_inc8b_flow import isolated_flow
from tests.test_guide_scenarios_project import FX, P, ok, stage, workdir
from sentinel.core import layout


class TestRewriteParity(unittest.TestCase):
    def setUp(self) -> None:
        self._old = os.environ.get("SENTINEL_MEMORY_BACKEND")
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"

    def tearDown(self) -> None:
        if self._old is None:
            os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
        else:
            os.environ["SENTINEL_MEMORY_BACKEND"] = self._old

    def run_pair(self, lang: str) -> tuple[list[str], str, str]:
        request, answers = f"request_alta_{lang}.md", f"answers_alta_{lang}.md"
        with workdir() as tmp:
            stage([request, answers])
            ok("init", P)
            ok("ingest", P, "--source", f"input/{request}")
            log = (layout.artifact_path(workspace_path(P), "source_log")).read_text(encoding="utf-8")
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            brief = layout.artifact_path(workspace_path(P), "brief")
            before = brief.read_text(encoding="utf-8")
            places = ok("resolve-gaps", P, "--source", f"input/{answers}").json["brief_v2"]["rewritten_places"]
            return places, log.splitlines()[0], before

    def test_resolve_gaps_rewrites_same_places_es_en(self) -> None:
        en, es = self.run_pair("en")[0], self.run_pair("es")[0]
        self.assertEqual(es, en)
        self.assertEqual(en, ["1.5", "2.1"])

    def test_each_closed_gap_rewrites_its_section(self) -> None:
        # GAP-USERS lives in 2.1 and GAP-ACCEPTANCE in 1.5; no other place changes for those two answers
        for lang in ("en", "es"):
            self.assertEqual(self.run_pair(lang)[0], ["1.5", "2.1"], lang)

    def test_source_log_and_first_brief_cite_the_log_in_the_project_language(self) -> None:
        places, heading, before = self.run_pair("es")
        self.assertTrue(heading.startswith("# Registro de fuentes"), heading)
        self.assertIn("[[sources § Registro de fuentes", before)
        self.assertNotIn("Source log", before)

    def test_accented_metric_is_a_requirement_unit_trigger(self) -> None:
        from sentinel.discovery.intake import extract_requirement_units

        units = extract_requirement_units("Métrica: tiempo promedio de alta medido en el reporte mensual.")
        self.assertTrue(any(re.search("(?i)m[eé]trica", u["evidence_mention"]) for u in units), units)


if __name__ == "__main__":
    unittest.main()
