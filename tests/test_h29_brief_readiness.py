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
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def own_titles(project_id: str = P) -> dict[str, str]:
    """`## N. Title` of the brief on disk -> {N: Title}."""
    text = (layout.artifact_path(workspace_path(project_id), "brief")).read_text(encoding="utf-8")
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
            by_status = [info["status"] for info in readiness["sections"].values()]
            self.assertEqual(readiness["sections_populated"], by_status.count("populated"))  # review M-7: agrees with the statuses
            self.assertEqual(readiness["sections_with_content"], len(by_status) - by_status.count("pending"))
            self.assertGreater(readiness["sections_with_content"], readiness["sections_populated"])
            self.assertGreaterEqual(readiness["sections_with_content"], 2)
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
            self.assertNotIn("Governance and Constraints", " ".join(result["warnings"]))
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
            poor_two = next(p for p in readiness["poor_sections"] if p["section"] == "2")
            self.assertEqual(poor_two["title"], titles["2"])
            self.assertEqual(readiness["sections"]["2"]["title"], titles["2"])


class TestMissingV2SectionTitle(unittest.TestCase):
    """Final fix wave M-5: a section a v2 brief lacks takes its title from the v2 schema, never from the v1 heading."""

    BRIEF = "\n".join(["<!-- sentinel-artifact: v2 -->", "# Brief", "", "## 1. Overview", "", "### 1.1 Goal", "",
                       "A supplier registration portal.", ""])

    def titles(self, language: str) -> dict[str, str]:
        from sentinel.maturity import brief_section_readiness

        readiness = brief_section_readiness(self.BRIEF, None, language)
        self.assertEqual(readiness["brief_version"], 2)
        return {sec: info["title"] for sec, info in readiness["sections"].items()}

    def test_missing_sections_use_the_v2_schema_title_in_the_language(self) -> None:
        en, es = self.titles("en"), self.titles("es")
        self.assertEqual(en["6"], "Release Agreements")
        self.assertNotIn("Governance and Constraints", en.values())  # the v1 heading of the same number
        self.assertEqual(en["3"], "Product Lens")
        self.assertNotIn("Product Lens: Process and Journey", en.values())  # the v1 heading
        self.assertEqual(es["3"], "Lente de Producto")
        self.assertNotIn("Lente de Producto: Proceso y Journey", es.values())


class TestPendingListCap(unittest.TestCase):
    def readiness(self, count: int) -> dict:
        ids = [f"5.{n}" for n in range(1, count + 1)]
        return {
            "brief_version": 2,
            "sections": {"5": {"subsections_filled": 1, "subsections_total": count + 1}},
            "poor_sections": [{"section": "5", "title": "Technical Lens", "pending_subsections": ids, "feeding_gaps": []}],
        }

    def test_more_than_eight_pending_ids_are_cut_with_the_remainder_counted(self) -> None:
        en = brief_gate_warnings(self.readiness(11), "en")[0]
        self.assertIn("(pending 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, +3 more)", en)
        self.assertNotIn("5.9", en)
        es = brief_gate_warnings(self.readiness(11), "es")[0]
        self.assertIn("(pendientes 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, +3 más)", es)

    def test_eight_or_fewer_are_listed_whole(self) -> None:
        self.assertIn("5.8); feed it via", brief_gate_warnings(self.readiness(8), "en")[0])


class TestBriefToPrdContinuity(unittest.TestCase):
    def test_a_partially_filled_v2_section_still_fires_the_continuity_check(self) -> None:
        from sentinel.validation import check_brief_prd_continuity

        with workdir():
            stage(["request_alta_en.md"], FX)
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            base = workspace_path(P)
            readiness = ok("brief", P).json["brief_section_readiness"]["sections"]
            self.assertEqual(readiness["2"]["status"], "partial")  # some filled, some pending: not empty
            (layout.artifact_path(base, "prd")).parent.mkdir(parents=True, exist_ok=True)
            (layout.artifact_path(base, "prd")).write_text("# PRD\n\n## 1. Executive Summary\n\n[PENDING INPUT]\n", encoding="utf-8")
            checks, warnings = [], []
            check_brief_prd_continuity(P, base, checks, warnings)
            self.assertEqual(checks[0]["status"], "WARN")
            self.assertTrue(any("Brief section 2 is populated" in w["message"] for w in warnings), warnings)


class TestV1Unchanged(unittest.TestCase):
    def test_v1_warning_text_is_the_same(self) -> None:
        readiness = {"poor_sections": [{"section": "2", "title": "x", "feeding_gaps": ["GAP-USERS"]}]}
        self.assertEqual(
            brief_gate_warnings(readiness, "en"),
            ["Section 2 (Business Lens (actors)) lacks enough evidence; feed it via `GAP-USERS`."],
        )


if __name__ == "__main__":
    unittest.main()
