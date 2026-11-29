"""IMP-441 task 5 (D-24, D-33): the series preview names each finding; a change brief exported without --final is a draft."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from sentinel.release_split import PARTITION_CODES, PARTITION_PHRASES, partition_phrase
from tests import test_guide_scenarios_change as C
from tests.inc9d_support import JsonBackend, P, ok, stage, workdir

_BACKEND = JsonBackend()


def setUpModule() -> None:
    _BACKEND.up()


def tearDownModule() -> None:
    _BACKEND.down()
    C.tearDownModule()


def bad_proposal() -> None:
    stage(["series_request_en.md", "series_answers_en.md", "series_proposal_en.json"])
    ok("init", P)
    ok("ingest", P, "--source", "input/series_request_en.md")
    ok("resolve-gaps", P, "--source", "input/series_answers_en.md")
    ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
    proposal = json.loads(Path("input/series_proposal_en.json").read_text(encoding="utf-8"))
    proposal["releases"][2]["contains"] = [c for c in proposal["releases"][2]["contains"] if "item" not in c]
    Path("input/series_missing_item.json").write_text(json.dumps(proposal), encoding="utf-8")


class TestPreviewFindings(unittest.TestCase):
    def test_every_partition_code_has_a_phrase(self) -> None:
        for code in PARTITION_CODES:
            for language in ("es", "en"):
                phrase = partition_phrase(code, language)
                self.assertTrue(phrase and phrase != code, (code, language))
        self.assertEqual(set(PARTITION_PHRASES["es"]), set(PARTITION_CODES))
        self.assertEqual(set(PARTITION_PHRASES["en"]), set(PARTITION_CODES))

    def test_preview_findings_have_code_where_and_phrase_es_en(self) -> None:
        for language in ("en", "es"):
            with workdir():
                bad_proposal()
                if language == "es":
                    from sentinel.workspace import update_state

                    update_state(P, project_language="es")
                preview = ok("split", P, "--propose", "--source", "input/series_missing_item.json").json["partition_preview"]
                self.assertEqual(preview["codes"], ["coverage_missing"])  # compatibility kept
                self.assertTrue(preview["findings"])
                for finding in preview["findings"]:
                    self.assertEqual(finding["code"], "coverage_missing")
                    self.assertTrue(finding["where"].strip())
                    self.assertEqual(finding["reason"], PARTITION_PHRASES[language]["coverage_missing"])

    def test_preview_codes_kept(self) -> None:
        with workdir():
            bad_proposal()
            good = ok("split", P, "--propose", "--source", "input/series_proposal_en.json").json["partition_preview"]
            self.assertEqual((good["valid"], good["codes"], good["findings"]), (True, [], []))


class TestExportStatus(unittest.TestCase):
    def test_change_brief_export_without_final_is_draft(self) -> None:
        draft = C.chain()["export_draft"].json
        self.assertEqual(draft["deliverable"], "draft")
        self.assertIn("**DRAFT**", C.chain().facts["draft_text"])

    def test_change_brief_export_final_is_final(self) -> None:
        final = C.chain()["export_final"].json
        self.assertEqual(final["deliverable"], "final")
        self.assertNotIn("DRAFT", Path(final["path"]).read_text(encoding="utf-8"))

    def test_working_artifacts_unchanged(self) -> None:
        from sentinel.deliverables import gate

        self.assertEqual(gate("x", artifact="gaps", fmt="md", final=False)["deliverable"], "working")


if __name__ == "__main__":
    unittest.main()
