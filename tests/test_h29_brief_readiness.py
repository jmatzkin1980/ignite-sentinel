"""H29-12 (0.54.0, CD-05): `/brief` section readiness reports the v2 sections the brief has, with its own titles.

The readiness named the six lenses of the v1 layout, in Spanish, in an English project whose brief is v2 (§0-§9), and
scored 0.0 after §1.1, §2.1 and §2.2 had content, because one pending mark anywhere in a lens made the whole lens pending.
Now each section counts its filled subsections and carries the heading text the brief itself shows.
"""
from __future__ import annotations

import re
import shutil
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from sentinel.maturity import brief_gate_warnings
from tests.inc9d_support import FX, FX9D, JsonBackend, P, ok, stage, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def own_titles(project_id: str = P) -> dict[str, str]:
    """`## N. Title` of the brief on disk -> {N: Title}."""
    text = (workspace_path(project_id) / "02_requirements" / "project-brief.md").read_text(encoding="utf-8")
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^## (\d+)\.\s+(.*?)\s*$", text, re.M)}


class TestBriefReadiness(unittest.TestCase):
    language = "en"
    request = "request_alta_en.md"
    answers = "coverage_answers_en.md"
    source = FX

    def walk(self) -> dict:
        stage([self.request], self.source)
        Path("input/answers").mkdir()
        ok("init", P)
        ok("ingest", P, "--source", f"input/{self.request}")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        shutil.copy(FX9D / self.answers, "input/answers/a.md")
        ok("resolve-gaps", P, "--source", "input/answers/a.md")
        return ok("brief", P).json

    def test_v2_readiness_counts_filled_subsections_with_the_brief_titles(self) -> None:
        with workdir():
            result = self.walk()
            readiness = result["brief_section_readiness"]
            self.assertEqual(readiness["brief_version"], 2)
            self.assertGreater(readiness["coverage_score"], 0)
            self.assertGreaterEqual(readiness["sections_populated"], 2)
            titles = own_titles()
            for sec, info in readiness["sections"].items():
                self.assertEqual(info["title"], titles[sec])
                self.assertLessEqual(info["subsections_filled"], info["subsections_total"])
                self.assertEqual(info["subsections_total"] - info["subsections_filled"], len(info["pending_subsections"]))
            second = readiness["sections"]["2"]
            self.assertNotIn("2.1", second["pending_subsections"])
            self.assertEqual(second["status"], "partial")
            for poor in readiness["poor_sections"]:
                self.assertEqual(poor["title"], titles[poor["section"]])
            joined = " ".join(result["warnings"]) + " ".join(p["title"] for p in readiness["poor_sections"])
            self.assertNotIn("Governance and Constraints", " ".join(w for w in result["warnings"] if w.startswith("Section 6")))
            for word in ("Identidad", "Lente"):
                self.assertNotIn(word, joined)

    def test_v2_warnings_list_the_pending_subsections(self) -> None:
        with workdir():
            result = self.walk()
            warnings = [w for w in result["warnings"] if w.startswith(self.expected_prefix("2"))]
            self.assertEqual(len(warnings), 1, result["warnings"])
            self.assertRegex(warnings[0], self.warning_pattern)
            # re-running /brief is stable
            self.assertEqual(ok("brief", P).json["brief_section_readiness"], result["brief_section_readiness"])

    expected_prefix = staticmethod(lambda n: f"Section {n} (")
    warning_pattern = r"Section 2 \(Business Lens\) has \d of \d subsections filled \(pending 2\.[\d, .]+\); feed it via"


class TestBriefReadinessEs(TestBriefReadiness):
    language = "es"
    request = "request_alta_es.md"
    answers = "coverage_answers_es.md"
    expected_prefix = staticmethod(lambda n: f"Sección {n} (")
    warning_pattern = r"Sección 2 \(.+\) tiene \d de \d subsecciones completas \(pendientes 2\.[\d, .]+\); alimentarla vía"

    def test_v2_readiness_counts_filled_subsections_with_the_brief_titles(self) -> None:
        with workdir():
            result = self.walk()
            readiness = result["brief_section_readiness"]
            titles = own_titles()
            self.assertGreater(readiness["coverage_score"], 0)
            for sec, info in readiness["sections"].items():
                self.assertEqual(info["title"], titles[sec])
            self.assertNotIn("Business Lens", " ".join(p["title"] for p in readiness["poor_sections"]))


class TestV1Unchanged(unittest.TestCase):
    def test_v1_warning_text_is_the_same(self) -> None:
        readiness = {"poor_sections": [{"section": "2", "title": "x", "feeding_gaps": ["GAP-USERS"]}]}
        self.assertEqual(
            brief_gate_warnings(readiness, "en"),
            ["Section 2 (Business Lens (actors)) lacks enough evidence; feed it via `GAP-USERS`."],
        )


if __name__ == "__main__":
    unittest.main()
