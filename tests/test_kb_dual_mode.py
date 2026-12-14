"""H29b R2 task 3: the ``kb_pieces`` Lance table prefilters, one Python path scores: JSON and Lance agree exactly."""
from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_kb_backfill import LATER, NOW, PID, BackfillCase  # noqa: E402

from sentinel import memory  # noqa: E402
from sentinel.core import layout  # noqa: E402
from sentinel.core.io import read_json  # noqa: E402
from sentinel.glossary import write_glossary  # noqa: E402
from sentinel.knowledge import backfill, search, store  # noqa: E402
from sentinel.knowledge.search import KBQuery  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

HAS_LANCEDB = importlib.util.find_spec("lancedb") is not None
QUERIES = (
    KBQuery("razón social nombre legal del proveedor"),
    KBQuery("CUIT clave tributaria proveedor", limit=3),
    KBQuery("quién aprueba las altas de monto alto", kinds=("business_rule", "decision")),
    KBQuery("alcance alta proveedores aprobación monto", change_id="CHG-001", response_format="detailed"),
    KBQuery("proveedor pantalla aprobación", lenses=("design",), certainty="confirmed"),
    KBQuery("estacionamiento de bicicletas"),
    KBQuery("CUIT", entity="cuit", statuses=("current", "contradicted", "superseded")),
)


class DualModeCase(BackfillCase):
    def setUp(self):
        super().setUp()
        env = {k: v for k, v in os.environ.items() if k != "SENTINEL_MEMORY_BACKEND"}
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        backfill.refresh_pieces(PID, now=NOW)
        store.sync_table(PID)  # the refresh/reindex step: reads below never write the table


class JsonFallbackTests(DualModeCase):
    def test_json_env_forces_the_ledger_scan(self):
        with mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"}):
            self.assertEqual(store.sync_table(PID), "json")
            result = search.search(PID, QUERIES[0])
            self.assertIsNone(store.candidates(PID, QUERIES[0]))
        self.assertEqual(result["backend"], "json")
        self.assertNotIn("degraded_reason", result)

    def test_a_lance_failure_degrades_to_json_with_a_reason_never_a_crash(self):
        expected = search.search(PID, QUERIES[1], backend="json")["hits"]
        with mock.patch.object(store, "_connect", side_effect=RuntimeError("lance down")):  # injects: a LanceDB connection that fails
            result = search.search(PID, QUERIES[1])
        self.assertEqual(result["backend"], "json")
        if HAS_LANCEDB:
            self.assertIn("lance down", result["degraded_reason"])
        self.assertEqual(result["hits"], expected)


@unittest.skipUnless(HAS_LANCEDB, "lancedb not installed")
class LanceTests(DualModeCase):
    def test_lance_and_json_identical(self):
        for q in QUERIES:
            with self.subTest(query=q.query, filters=q):
                via_json = search.search(PID, q, backend="json")
                via_lance = search.search(PID, q)
                self.assertEqual((via_json["backend"], via_lance["backend"]), ("json", "lancedb"))
                self.assertEqual(via_lance["hits"], via_json["hits"])  # ids, order, scores, shapes
                self.assertEqual(via_lance["evidence"], via_json["evidence"])
                self.assertEqual(via_lance["coverage"], via_json["coverage"])

    def test_history_and_as_of_are_applied_in_python_and_still_agree(self):
        write_glossary(PID, [{"term": "Razón social", "definition": "Denominación legal inscripta del proveedor.",
                              "canonical": "legal_name", "not_confuse": "", "source": "F-01", "inferred": False}])
        backfill.refresh_pieces(PID, now=LATER)
        for q in (KBQuery("razón social nombre legal", include_history=True), KBQuery("razón social nombre legal", as_of="2026-12-13T12:00:00+00:00")):
            self.assertEqual(search.search(PID, q)["hits"], search.search(PID, q, backend="json")["hits"])
            self.assertEqual(search.search(PID, q)["backend"], "json")  # the table holds only the live rows

    def test_table_is_rebuilt_only_when_the_ledger_changes(self):
        self.assertEqual(store.sync_table(PID), "lancedb")
        meta_path = layout.artifact_path(workspace_path(PID), "kb_pieces_table_json")
        meta = read_json(meta_path, {})
        total = len(read_json(layout.artifact_path(workspace_path(PID), "kb_pieces_json"), {})["pieces"])
        self.assertEqual((meta["table"], meta["rows"]), ("kb_pieces", total))
        stamp = meta_path.stat().st_mtime_ns
        self.assertEqual(store.sync_table(PID), "lancedb")
        self.assertEqual(meta_path.stat().st_mtime_ns, stamp)  # unchanged ledger: the table is kept
        write_glossary(PID, [])
        backfill.refresh_pieces(PID, now=LATER)
        self.assertEqual(store.sync_table(PID), "lancedb")
        self.assertNotEqual(read_json(meta_path, {})["fingerprint"], meta["fingerprint"])
        rows = store._connect(PID).open_table("kb_pieces").to_arrow().to_pylist()
        self.assertEqual({r["piece_id"] for r in rows}, {p["piece_id"] for p in
                         read_json(layout.artifact_path(workspace_path(PID), "kb_pieces_json"), {})["pieces"]})
        row = next(r for r in rows if r["piece_id"] == "decision:GAP-SCOPE")
        self.assertEqual((row["kind"], row["lens"], row["status"], row["certainty"], row["change_id"]),
                         ("decision", "interactions", "current", "confirmed", ""))
        self.assertIsInstance(row["entity_keys"], list)
        self.assertNotIn("vector", row)  # search never read it: no column, no embedding cost

    def test_the_prefilter_narrows_but_never_decides(self):
        found = store.candidates(PID, KBQuery("x", kinds=("term",), statuses=("current",)))
        self.assertEqual({c["kind"] for c in found}, {"term"})
        everything = store.candidates(PID, KBQuery("x", statuses=()))
        self.assertGreater(len(everything), len(found))

    def test_a_missing_table_is_rebuilt_from_the_ledger(self):
        store.sync_table(PID)
        store._connect(PID).drop_table("kb_pieces")
        before = search.search(PID, QUERIES[0], backend="json")
        read = search.search(PID, QUERIES[0])
        self.assertEqual((read["backend"], read["hits"]), ("json", before["hits"]))  # a read never rebuilds the table
        self.assertNotIn("kb_pieces", store.memory.lancedb_table_names(store._connect(PID)))
        self.assertEqual(store.sync_table(PID), "lancedb")
        self.assertEqual(search.search(PID, QUERIES[0])["backend"], "lancedb")

    def test_a_stale_table_is_not_written_by_a_search(self):
        meta_path = layout.artifact_path(workspace_path(PID), "kb_pieces_table_json")
        write_glossary(PID, [])
        backfill.refresh_pieces(PID, now=LATER)
        stamp = meta_path.stat().st_mtime_ns
        result = search.search(PID, QUERIES[1])
        self.assertEqual(result["backend"], "json")
        self.assertEqual(result["hits"], search.search(PID, QUERIES[1], backend="json")["hits"])
        self.assertEqual(meta_path.stat().st_mtime_ns, stamp)


if __name__ == "__main__":
    unittest.main()
