"""H29b R4 task 6: kb_candidates on newly opened gaps; the interview lists KB-answered questions for BA confirmation."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_cli, run_ok  # noqa: E402
from test_kb_backfill import CID, NOW, PID, BackfillCase  # noqa: E402

from sentinel import changes  # noqa: E402
from sentinel.discovery.elicitation import build_interview_script, render_interview_script  # noqa: E402
from sentinel.gaps import parse_gap_rows  # noqa: E402
from sentinel.core import layout  # noqa: E402
from sentinel.knowledge import backfill, candidates  # noqa: E402
from sentinel.mcp import gap_elicitation  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

QUOTE = "la jefatura aprueba las altas de monto alto dentro del sistema"
LEGAL = {"id": "GAP-NOMBRE-LEGAL", "lens": "business", "severity": "high", "evidence": QUOTE,
         "description": "No se sabe cómo se registra el nombre legal del proveedor.",
         "question": "¿Cuál es la razón social, el nombre legal del proveedor registrado?"}
SCOPE = {"id": "GAP-ALCANCE-ALTAS", "lens": "product", "severity": "critical", "evidence": QUOTE,
         "description": "El alcance del alta no está claro.",
         "question": "¿Qué está explícitamente dentro y fuera del alcance del alta de proveedores con aprobación por monto?"}
TAXID = {"id": "GAP-CUIT-IDENT", "lens": "technical", "severity": "medium", "evidence": QUOTE,
         "description": "No se sabe qué clave tributaria identifica al proveedor.",
         "question": "¿La Clave Única de Identificación Tributaria CUIT identifica al proveedor?"}


class KBCandidatesCase(BackfillCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        patcher.start()
        self.addCleanup(patcher.stop)
        backfill.refresh_pieces(PID, now=NOW)

    def annotate(self, *gaps: dict) -> dict:
        Path("analysis.json").write_text(json.dumps({"gaps": list(gaps)}, ensure_ascii=False), encoding="utf-8")
        code, out = run_cli(["annotate", PID, "--source", "analysis.json"])
        self.assertEqual(code, 0, out)
        return json.loads(out[out.index("{"):])

    def project_gap(self, gap_id: str) -> dict:
        path = layout.artifact_path(workspace_path(PID), "gaps")
        return next(g for g in parse_gap_rows(path.read_text(encoding="utf-8")) if g["id"] == gap_id)

    def lookups(self) -> dict:
        return candidates.load_lookups(workspace_path(PID))


class CandidateTests(KBCandidatesCase):
    def test_lens_mapping(self):
        self.assertEqual([candidates.lens_for_gap_lens(x) for x in
                          ("business", "product", "compliance", "quality", "design", "frontend", "technical", "technology",
                           "backend", "delivery", "weird", "")],
                         ["business", "business", "business", "business", "design", "design", "technical", "technical",
                          "technical", "technical", None, None])

    def test_gap_whose_answer_is_confirmed_piece_gets_candidate(self):
        result = self.annotate(LEGAL, SCOPE)
        self.assertIn("term:razon_social", result["kb_candidates"]["GAP-NOMBRE-LEGAL"])
        self.assertIn("decision:GAP-SCOPE", result["kb_candidates"]["GAP-ALCANCE-ALTAS"])  # a decision answers across lenses
        entry = self.lookups()["GAP-NOMBRE-LEGAL"]
        self.assertEqual(entry["evidence"], "present")
        self.assertTrue(entry["snippets"]["term:razon_social"])

    def test_inferred_piece_never_a_candidate(self):
        result = self.annotate(TAXID)
        self.assertNotIn("kb_candidates", result)
        entry = self.lookups()["GAP-CUIT-IDENT"]
        self.assertEqual(entry["pieces"], [])
        self.assertNotIn("term:cuit", json.dumps(entry["pieces"]))

    def test_gap_stays_open(self):
        self.annotate(LEGAL)
        gap = self.project_gap("GAP-NOMBRE-LEGAL")
        self.assertEqual(gap["status"].strip("`").upper(), "OPEN")
        self.assertEqual(gap.get("resolution_note", "").strip("`"), "")
        self.assertEqual(gap["severity"].strip("`"), "high")

    def test_lookup_recorded_even_when_none(self):
        weird = {**LEGAL, "id": "GAP-ZZZ", "question": "¿Qué zzzzz xxxxx yyyyy qqqqq?", "description": "wwwww vvvvv"}
        self.annotate(weird)
        entry = self.lookups()["GAP-ZZZ"]
        self.assertEqual((entry["evidence"], entry["pieces"]), ("none", []))

    def test_lookup_recorded_without_a_pieces_ledger(self):
        layout.artifact_path(workspace_path(PID), "kb_pieces_json").unlink(missing_ok=True)
        entry = candidates.kb_candidates_for_gap(PID, LEGAL)
        self.assertEqual((entry["evidence"], entry["pieces"]), ("none", []))
        written = candidates.record_lookups(PID, [LEGAL])
        self.assertEqual(written["GAP-NOMBRE-LEGAL"]["evidence"], "none")

    def test_existing_lookup_is_never_overwritten(self):
        candidates.record_lookups(PID, [LEGAL])
        before = self.lookups()["GAP-NOMBRE-LEGAL"]
        self.assertEqual(candidates.record_lookups(PID, [LEGAL]), {})
        self.assertEqual(self.lookups()["GAP-NOMBRE-LEGAL"], before)

    def test_change_path_via_merge_change_gaps(self):
        gap = {"id": "GAP-APROBADOR-MONTO", "lens": "business", "severity": "high", "status": "OPEN", "origin": "agent",
               "description": "No se sabe quién aprueba el alta de monto alto.",
               "question": "¿Quién aprueba un alta con monto anual estimado mayor a 5.000.000, la jefa de Compras?",
               "evidence_mention": "monto alto"}
        sunk = changes.merge_change_gaps(PID, CID, [gap], [])
        self.assertIn("GAP-APROBADOR-MONTO", sunk["opened"])
        self.assertIn("business_rule:CHG-001.RN-02", sunk["kb_candidates"]["GAP-APROBADOR-MONTO"])
        stored = candidates.load_lookups(workspace_path(PID), CID)["GAP-APROBADOR-MONTO"]
        self.assertEqual(stored["evidence"], "present")
        self.assertNotIn("GAP-APROBADOR-MONTO", self.lookups())  # the project's file is untouched


class InterviewTests(KBCandidatesCase):
    GAPS = [{"id": "GAP-A", "lens": "business", "severity": "critical", "status": "OPEN", "question": "¿Quién aprueba?"},
            {"id": "GAP-B", "lens": "business", "severity": "high", "status": "OPEN", "question": "¿Qué plazo hay?"}]
    ANSWERED = {"GAP-A": [{"piece_id": "decision:GAP-A", "snippet": "F-02:3-4 «La jefa de Compras aprueba»"}]}

    def test_interview_moves_answered_gap_to_confirm_block(self):
        es = render_interview_script("P", self.GAPS, "es", None, self.ANSWERED)
        en = render_interview_script("P", self.GAPS, "en", None, self.ANSWERED)
        self.assertIn("## Confirmar con el BA — ya está en la base de conocimiento", es)
        self.assertIn("## Confirm with the BA — already in the knowledge base", en)
        for text in (es, en):
            confirm = text[text.index("## Confirm"):]
            self.assertIn("`GAP-A`", confirm)
            self.assertIn("critical", confirm)  # a critical gap stays visible with its severity
            self.assertIn("`decision:GAP-A` F-02:3-4 «La jefa de Compras aprueba»", confirm)
            self.assertNotIn("### GAP-A", text)  # not asked to the client
            self.assertIn("### GAP-B", text)
        self.assertEqual(render_interview_script("P", self.GAPS, "en"), render_interview_script("P", self.GAPS, "en", None, {}))

    def test_interview_built_from_the_side_file(self):
        self.annotate(LEGAL)
        script = build_interview_script(PID)
        self.assertIn("## Confirmar con el BA — ya está en la base de conocimiento", script)  # the project is Spanish
        self.assertIn("`term:razon_social`", script)
        self.assertNotIn("### GAP-NOMBRE-LEGAL", script)

    def test_gap_elicitation_reports_kb_candidates(self):
        self.annotate(LEGAL)
        out = gap_elicitation(PID, "GAP-NOMBRE-LEGAL", {"elicitation": {}})["output"]
        self.assertTrue(out["already_answered"])
        self.assertEqual(out["kb_candidates"][0]["piece_id"], "term:razon_social")
        self.assertTrue(out["kb_candidates"][0]["snippet"])
        self.annotate({**LEGAL, "id": "GAP-ZZZ", "question": "¿Qué zzzzz xxxxx yyyyy?", "description": "wwwww vvvvv"})
        quiet = gap_elicitation(PID, "GAP-ZZZ", {"elicitation": {}})["output"]
        self.assertEqual((quiet["kb_candidates"], quiet["already_answered"]), ([], False))

    def test_stale_candidate_is_revalidated_at_render_time(self):
        from sentinel.glossary import write_glossary

        self.annotate(LEGAL)
        self.assertNotIn("### GAP-NOMBRE-LEGAL", build_interview_script(PID))
        ledger = candidates.pieces.load_ledger(PID)
        for row in ledger["pieces"]:  # the candidate pieces stop being current + confirmed (superseded / downgraded)
            if row["piece_id"] in self.lookups()["GAP-NOMBRE-LEGAL"]["pieces"]:
                row["status"] = "superseded"
        candidates.pieces.save_ledger(PID, ledger)
        self.assertIn("### GAP-NOMBRE-LEGAL", build_interview_script(PID))
        out = gap_elicitation(PID, "GAP-NOMBRE-LEGAL", {"elicitation": {}})["output"]
        self.assertEqual((out["kb_candidates"], out["already_answered"]), ([], False))

    def test_hits_of_another_change_record_none(self):
        with mock.patch.object(candidates.search, "search", return_value={"evidence": "present", "hits": [
                {"piece_id": "x", "snippet": "s", "scope": {"change_id": "CHG-009"}, "match": {"coverage": 1.0, "shared": 5}}]}):
            entry = candidates.kb_candidates_for_gap(PID, LEGAL, CID)
        self.assertEqual((entry["evidence"], entry["pieces"]), ("weak", []))


class FinalReviewTests(KBCandidatesCase):
    def test_one_word_overlap_is_never_a_candidate(self):
        result = self.annotate(LEGAL)
        found = result["kb_candidates"]["GAP-NOMBRE-LEGAL"]
        self.assertIn("term:razon_social", found)
        self.assertNotIn("fact:SEED-001", found)  # shares one of seven words ("provee")
        self.assertNotIn("decision:GAP-SCOPE", found)
        for hit in search_detailed(LEGAL):
            if hit["piece_id"] in found:
                self.assertTrue(candidates.search.hit_is_present(hit["match"]["coverage"], hit["match"]["shared"]))

    def test_only_weak_hits_leave_no_candidate_and_evidence_weak(self):
        gap = {**LEGAL, "id": "GAP-WEAKONLY", "description": "provee x1 x2 x3 x4 x5", "question": "provee x1 x2 x3 x4 x5 x6"}
        entry = candidates.kb_candidates_for_gap(PID, gap)
        self.assertEqual((entry["evidence"], entry["pieces"]), ("weak", []))

    def test_other_change_present_hit_does_not_make_weak_in_scope_hit_present(self):
        hits = [{"piece_id": "a", "snippet": "s", "scope": {"change_id": "CHG-009"}, "match": {"coverage": 1.0, "shared": 5}},
                {"piece_id": "b", "snippet": "s", "scope": {"change_id": CID}, "match": {"coverage": 0.2, "shared": 1}}]
        with mock.patch.object(candidates.search, "search", return_value={"evidence": "present", "hits": hits}):
            entry = candidates.kb_candidates_for_gap(PID, LEGAL, CID)
        self.assertEqual((entry["evidence"], entry["pieces"]), ("weak", []))

    def test_snippet_is_rendered_from_the_live_ledger_row(self):
        self.annotate(LEGAL)
        ledger = candidates.pieces.load_ledger(PID)
        for row in ledger["pieces"]:
            if row["piece_id"] == "term:razon_social":
                row["citations"][0]["quote"] = "texto vigente actualizado"
        candidates.pieces.save_ledger(PID, ledger)
        shown = candidates.candidate_snippets(PID)["GAP-NOMBRE-LEGAL"]
        self.assertIn("texto vigente actualizado", next(r["snippet"] for r in shown if r["piece_id"] == "term:razon_social"))
        self.assertIn("texto vigente actualizado", build_interview_script(PID))
        out = gap_elicitation(PID, "GAP-NOMBRE-LEGAL", {"elicitation": {}})["output"]
        self.assertIn("texto vigente actualizado", out["kb_candidates"][0]["snippet"])


def search_detailed(gap: dict) -> list[dict]:
    q = candidates.search.KBQuery(candidates._query_text(gap), statuses=("current",), certainty="confirmed",
                                  limit=candidates.SEARCH_LIMIT, response_format="detailed")
    return candidates.search.search(PID, q)["hits"]


if __name__ == "__main__":
    unittest.main()
