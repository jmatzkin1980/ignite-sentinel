"""H29b R2 task 3: KB search (filters, history, shapes, evidence flag), the ba_memory bridge and the refresh hooks."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_ok  # noqa: E402
from test_kb_backfill import LATER, NOW, PID, BackfillCase  # noqa: E402

from sentinel.glossary import write_glossary  # noqa: E402
from sentinel.knowledge import backfill, memory_bridge, pieces, search  # noqa: E402
from sentinel.knowledge.refresh import KB_REFRESH_COMMANDS, refresh_kb  # noqa: E402
from sentinel.knowledge.search import KBQuery  # noqa: E402
from sentinel.memory import ContextBroker, reindex_workspace  # noqa: E402

THEN = "2026-12-13T12:00:00+00:00"  # between NOW and LATER


class SearchCase(BackfillCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        patcher.start()
        self.addCleanup(patcher.stop)
        backfill.refresh_pieces(PID, now=NOW)

    def ids(self, result):
        return [hit["piece_id"] for hit in result["hits"]]


class FilterTests(SearchCase):
    def test_search_filters_kind_status_change(self):
        everything = search.search(PID, KBQuery("proveedor alta CUIT razón social aprobación"))
        self.assertGreater(len(everything["hits"]), 3)
        terms = search.search(PID, KBQuery("proveedor CUIT razón social", kinds=("term",)))
        self.assertTrue(terms["hits"])
        self.assertEqual({h["kind"] for h in terms["hits"]}, {"term"})
        self.assertEqual(terms["coverage"], {"term": len(terms["hits"])})
        self.assertEqual(search.search(PID, KBQuery("proveedor", kinds=("endpoint",)))["coverage"], {"endpoint": 0})
        design = search.search(PID, KBQuery("proveedor alta aprobación", lenses=("business",)))
        self.assertTrue(design["hits"])
        in_change = search.search(PID, KBQuery("alcance alta proveedores aprobación monto", change_id="CHG-001"))
        self.assertTrue(in_change["hits"])
        detailed = search.search(PID, KBQuery("alcance alta proveedores aprobación monto", change_id="CHG-001", response_format="detailed"))
        self.assertEqual({h["scope"]["change_id"] for h in detailed["hits"]}, {"CHG-001"})
        self.assertIn("decision:CHG-001.GAP-SCOPE", self.ids(in_change))
        self.assertNotIn("decision:GAP-SCOPE", self.ids(in_change))  # the project's own decision is not the change's
        # a superseded piece is not served by default, and is when asked for by status
        write_glossary(PID, [])
        backfill.refresh_pieces(PID, now=LATER)
        self.assertNotIn("term:cuit", self.ids(search.search(PID, KBQuery("CUIT clave tributaria"))))
        gone = search.search(PID, KBQuery("CUIT clave tributaria", statuses=("superseded",)))
        self.assertIn("term:cuit", self.ids(gone))
        self.assertEqual(gone["hits"][0]["status"], "superseded")

    def test_certainty_origin_source_and_entity_filters(self):
        inferred = search.search(PID, KBQuery("CUIT proveedor", certainty="inferred"))
        self.assertTrue(inferred["hits"])
        self.assertEqual({h["certainty"] for h in inferred["hits"]}, {"inferred"})
        self.assertEqual(search.search(PID, KBQuery("CUIT proveedor", origin="agent"))["hits"], [])
        entity = search.search(PID, KBQuery("qué significa", entity="Razón social"))
        self.assertEqual(self.ids(entity), [])  # no shared content word: the entity filter narrows, it never invents a hit
        by_entity = search.search(PID, KBQuery("razón social nombre legal", entity="razon social"))
        self.assertEqual(self.ids(by_entity), ["term:razon_social"])
        cited = next(p for p in pieces.load_ledger(PID)["pieces"] if p["kind"] == "screen")
        sid = cited["citations"][0]["source_id"]
        by_source = search.search(PID, KBQuery("proveedor alta aprobación", source_id=sid))
        self.assertTrue(by_source["hits"])
        self.assertEqual(search.search(PID, KBQuery("proveedor", source_id="F-99"))["hits"], [])

    def test_include_history_and_as_of(self):
        write_glossary(PID, [{"term": "Razón social", "definition": "Denominación legal inscripta del proveedor.",
                              "canonical": "legal_name", "not_confuse": "", "source": "F-01", "inferred": False}])
        backfill.refresh_pieces(PID, now=LATER)
        query = "razón social proveedor nombre denominación legal"
        now_hits = search.search(PID, KBQuery(query, kinds=("term",)))
        self.assertEqual([h["version"] for h in now_hits["hits"] if h["piece_id"] == "term:razon_social"], [2])
        past = search.search(PID, KBQuery(query, kinds=("term",), as_of=THEN, response_format="detailed"))
        old = next(h for h in past["hits"] if h["piece_id"] == "term:razon_social")
        self.assertEqual((old["version"], old["narrative"]), (1, "Nombre legal del proveedor registrado."))
        self.assertIn("term:cuit", self.ids(search.search(PID, KBQuery("CUIT clave tributaria", as_of=THEN))))
        self.assertNotIn("term:cuit", self.ids(search.search(PID, KBQuery("CUIT clave tributaria"))))  # no longer stated
        history = search.search(PID, KBQuery(query, kinds=("term",), include_history=True))
        versions = sorted((h["version"], h["status"]) for h in history["hits"] if h["piece_id"] == "term:razon_social")
        self.assertEqual(versions, [(1, "superseded"), (2, "current")])
        chain = search.piece_history(PID, "term:razon_social")
        self.assertEqual([row["version"] for row in chain], [1, 2])
        self.assertEqual(chain[0]["superseded_by"], "term:razon_social@v2")


class ShapeTests(SearchCase):
    def test_concise_vs_detailed_shapes(self):
        concise = search.search(PID, KBQuery("razón social nombre legal", kinds=("term",)))
        hit = concise["hits"][0]
        self.assertEqual(set(concise), {"evidence", "coverage", "backend", "hits"})
        self.assertEqual({"piece_id", "title", "kind", "status", "certainty", "snippet", "why_retrieved", "resource_link"}
                         - set(hit), set())
        for name in ("narrative", "attrs", "citations", "links", "scope", "recorded_at", "retracted_at", "valid_from", "valid_to"):
            self.assertNotIn(name, hit)
        detailed = search.search(PID, KBQuery("razón social nombre legal", kinds=("term",), response_format="detailed"))["hits"][0]
        for name in ("narrative", "attrs", "citations", "links", "scope", "recorded_at", "retracted_at", "valid_from", "valid_to"):
            self.assertIn(name, detailed)
        self.assertEqual(detailed["narrative"], "Nombre legal del proveedor registrado.")
        self.assertRegex(hit["snippet"], r"^F-\d+(:\d+(-\d+)?)? «")

    def test_resource_link_uri(self):
        hit = search.search(PID, KBQuery("razón social nombre legal", kinds=("term",)))["hits"][0]
        self.assertEqual(hit["resource_link"], {"type": "resource_link", "uri": f"sentinel://{PID}/piece/term:razon_social",
                                                "name": "Razón social", "mimeType": "application/json"})
        piece = pieces.make_piece(kind="term", key="x#abc", title="t", narrative="n", certainty="confirmed", scope={}, citations=[])
        row = {**piece, "_history": False}
        self.assertIn("x%23abc", search._hit(PID, row, 1.0, "w", False)["resource_link"]["uri"])

    def test_limit_and_deterministic_order(self):
        first = search.search(PID, KBQuery("proveedor alta aprobación", limit=3))
        self.assertEqual(len(first["hits"]), 3)
        self.assertEqual(first, search.search(PID, KBQuery("proveedor alta aprobación", limit=3)))
        scores = [h["score"] for h in first["hits"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_get_piece_expands_neighbours(self):
        screen = f"screen:{[p for p in pieces.load_ledger(PID)['pieces'] if p['kind'] == 'screen'][0]['piece_id'].split(':', 1)[1]}"
        one = search.get_piece(PID, screen, expand=1)
        self.assertEqual(one["piece"]["piece_id"], screen)
        self.assertTrue(one["neighbors"])
        self.assertEqual({n["hops"] for n in one["neighbors"]}, {1})
        self.assertEqual({n["rel"] for n in one["neighbors"]}, {"part_of"})
        self.assertEqual(search.get_piece(PID, screen)["neighbors"], [])
        self.assertIsNone(search.get_piece(PID, "term:no-such"))
        self.assertIsNone(search.get_piece(PID, screen, as_of="2020-01-01T00:00:00+00:00"))


class EvidenceTests(SearchCase):
    def test_evidence_none_for_unrelated_query(self):
        result = search.search(PID, KBQuery("estacionamiento de bicicletas del edificio"))
        self.assertEqual((result["evidence"], result["hits"]), ("none", []))
        self.assertEqual(search.search(PID, KBQuery("the of and a"))["evidence"], "none")  # stopwords only
        self.assertEqual(search.search(PID, KBQuery(""))["evidence"], "none")

    def test_evidence_present_and_weak(self):
        present = search.search(PID, KBQuery("razón social nombre legal del proveedor"))
        self.assertEqual(present["evidence"], "present")
        weak = search.search(PID, KBQuery("razón social garantía bancaria vencimiento póliza seguro"))
        self.assertEqual(weak["evidence"], "weak")
        self.assertLess(weak["hits"][0]["score"], 2)

    def test_short_or_mostly_unrelated_queries_are_at_most_weak(self):
        for text in ("bicicleta proveedor", "estacionamiento proveedor", "feriados proveedor", "aprobación vacaciones",
                     "garantía alta", "proveedor", "supplier"):
            with self.subTest(text):
                self.assertNotEqual(search.search(PID, KBQuery(text))["evidence"], "present")
        self.assertEqual(search.search(PID, KBQuery("proveedor"))["evidence"], "weak")

    def test_include_history_keeps_explicit_statuses(self):
        write_glossary(PID, [])
        backfill.refresh_pieces(PID, now=LATER)
        only = search.search(PID, KBQuery("CUIT clave tributaria", statuses=("superseded",)))
        self.assertIn("term:cuit", self.ids(only))  # explicit opt-in, no include_history needed
        kept = search.search(PID, KBQuery("CUIT clave tributaria", statuses=("current",), include_history=True))
        self.assertNotIn("term:cuit", self.ids(kept))

    def test_no_ledger_is_empty_not_a_crash(self):
        run_ok(["init", "KBN"])
        result = search.search("KBN", KBQuery("proveedor"))
        self.assertEqual((result["evidence"], result["hits"]), ("none", []))
        self.assertIsNone(search.get_piece("KBN", "term:x"))
        self.assertEqual(search.piece_history("KBN", "term:x"), [])


class BridgeAndRefreshTests(SearchCase):
    def test_ids_stable_across_reindex_full(self):
        reindex_workspace(PID, full=True)
        first = pieces.load_ledger(PID)
        reindex_workspace(PID, full=True)
        second = pieces.load_ledger(PID)
        self.assertEqual([p["piece_id"] for p in first["pieces"]], [p["piece_id"] for p in second["pieces"]])
        self.assertEqual({p["recorded_at"] for p in first["pieces"]}, {p["recorded_at"] for p in second["pieces"]})
        self.assertEqual(first, second)

    def test_retrieve_finds_rendered_piece(self):
        reindex_workspace(PID, full=True)
        rows = ContextBroker(PID).retrieve("denominación nombre legal proveedor registrado", "discovery",
                                           artifact_type="kb_term", limit=5)
        self.assertTrue(rows)
        self.assertEqual(rows[0]["artifact_type"], "kb_term")
        self.assertEqual(rows[0]["artifact_id"], "KB-term:razon_social")
        self.assertEqual(rows[0]["domain"], "business")
        self.assertIn("term:razon_social", rows[0]["trace_ids"])
        self.assertEqual(rows[0]["metadata"]["piece_id"], "term:razon_social")

    def test_plain_retrieve_shows_pieces_only_for_the_named_workflows(self):
        from sentinel.memory import KB_RETRIEVE_WORKFLOWS

        self.assertEqual(KB_RETRIEVE_WORKFLOWS, {"specs", "backlog", "implementation"})
        reindex_workspace(PID, full=True)
        query = "denominación nombre legal proveedor registrado"

        def kb_rows(workflow):
            rows = json.loads(run_ok(["retrieve", PID, "--query", query, "--workflow", workflow, "--limit", "20"]))
            return [row for row in rows if str(row.get("artifact_type", "")).startswith("kb_")]

        self.assertEqual(kb_rows("discovery"), [])  # plain /retrieve stays as it was
        self.assertTrue(kb_rows("specs"))
        internal = ContextBroker(PID).retrieve(query, "specs", limit=20)  # generation's own retrieve never opts in
        self.assertEqual([row for row in internal if row["artifact_type"].startswith("kb_")], [])

    def test_only_current_pieces_are_rendered_and_stale_ones_forgotten(self):
        reindex_workspace(PID, full=True)
        broker = ContextBroker(PID)
        kb = {a["artifact_id"] for a in broker.data["artifacts"] if a["artifact_id"].startswith("KB-")}
        self.assertIn("KB-term:cuit", kb)
        write_glossary(PID, [])
        reindex_workspace(PID)
        kb = {a["artifact_id"] for a in ContextBroker(PID).data["artifacts"] if a["artifact_id"].startswith("KB-")}
        self.assertNotIn("KB-term:cuit", kb)
        self.assertEqual(pieces.history_of(pieces.load_ledger(PID), "term:cuit")[-1]["status"], "superseded")

    def test_postflight_refreshes_only_when_the_ledger_changes(self):
        self.assertEqual(KB_REFRESH_COMMANDS, {"ingest", "sync", "resolve-gaps", "gaps", "harvest", "prototype", "extract",
                                               "assume", "scrutinize", "annotate", "challenge", "change", "sources", "cross", "brief", "specs"})
        write_glossary(PID, [{"term": "Alta", "definition": "Registro de un proveedor nuevo.", "canonical": "",
                              "not_confuse": "", "source": "", "inferred": False}])
        with mock.patch.object(memory_bridge, "index_pieces", wraps=memory_bridge.index_pieces) as bridge:
            first = refresh_kb(PID)
            second = refresh_kb(PID)
        self.assertTrue(first["synced"])
        self.assertFalse(second["synced"])
        self.assertEqual(bridge.call_count, 1)
        self.assertIn("KB-term:alta", {a["artifact_id"] for a in ContextBroker(PID).data["artifacts"]})

    def test_a_command_postflight_runs_the_refresh_and_a_failure_does_not_fail_it(self):
        write_glossary(PID, [{"term": "Alta", "definition": "Registro de un proveedor nuevo.", "canonical": "",
                              "not_confuse": "", "source": "", "inferred": False}])
        run_ok(["gaps", PID])
        self.assertIn("term:alta", {p["piece_id"] for p in pieces.load_ledger(PID)["pieces"]})
        with mock.patch("sentinel.knowledge.refresh.refresh_kb", side_effect=RuntimeError("boom")):
            run_ok(["gaps", PID])

    def test_legacy_workspace_is_skipped(self):
        with mock.patch("sentinel.core.layout.is_legacy_workspace", return_value=True):
            self.assertEqual(refresh_kb(PID), {"skipped": "legacy workspace"})


class FinalReviewTests(SearchCase):
    def test_brief_and_specs_refresh_the_kb(self):
        self.assertLessEqual({"brief", "specs"}, KB_REFRESH_COMMANDS)

    def test_normalized_citation_is_not_rendered_as_a_verbatim_quote(self):
        row = {"narrative": "n", "title": "t", "citations": [{"source_id": "F-02", "quote": "Aprueba la jefa", "match": "normalized"}]}
        text = search.snippet(row)
        self.assertEqual(text, "F-02 ≈ Aprueba la jefa")
        self.assertNotIn("«", text)
        verbatim = search.snippet({**row, "citations": [{**row["citations"][0], "match": "exact", "line_start": 3}]})
        self.assertEqual(verbatim, "F-02:3 «Aprueba la jefa»")
        doc = memory_bridge.render_piece({**row, "piece_id": "x", "kind": "decision", "lens": "interactions",
                                          "certainty": "confirmed"})
        self.assertIn("cites F-02 ≈ Aprueba la jefa", doc)
        self.assertNotIn("«", doc)

    def test_limit_zero_means_no_limit(self):
        everything = search.search(PID, KBQuery("proveedor alta aprobación", limit=0))["hits"]
        self.assertGreater(len(everything), 3)
        self.assertEqual(len(search.search(PID, KBQuery("proveedor alta aprobación", limit=3))["hits"]), 3)

    def test_hit_is_present_bar(self):
        self.assertFalse(search.hit_is_present(0.5, 3))
        self.assertFalse(search.hit_is_present(0.9, 1))
        self.assertTrue(search.hit_is_present(0.6, 2))


if __name__ == "__main__":
    unittest.main()
