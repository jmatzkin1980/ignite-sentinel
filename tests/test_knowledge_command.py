"""H29b R2 task 4: the read-only /knowledge command (--list, --show, --history, --search)."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_cli, run_ok  # noqa: E402
from test_kb_backfill import LATER, NOW, PID, BackfillCase  # noqa: E402

from sentinel.glossary import write_glossary  # noqa: E402
from sentinel.knowledge import backfill, pieces  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

THEN = "2026-12-13T12:00:00+00:00"  # between NOW and LATER


class KnowledgeCommandCase(BackfillCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        patcher.start()
        self.addCleanup(patcher.stop)
        backfill.refresh_pieces(PID, now=NOW)

    def call(self, *argv):
        return json.loads(run_ok(["knowledge", PID, *argv]))


class ListShowHistorySearchTests(KnowledgeCommandCase):
    def test_list_is_concise_and_filtered(self):
        result = self.call("--list")
        self.assertGreater(result["total"], 3)
        row = result["pieces"][0]
        self.assertEqual(set(row), {"piece_id", "kind", "lens", "status", "certainty", "title", "snippet"})
        self.assertTrue({r["status"] for r in result["pieces"]} <= {"current", "contradicted"})
        terms = self.call("--list", "--kind", "term")
        self.assertTrue(terms["pieces"])
        self.assertEqual({r["kind"] for r in terms["pieces"]}, {"term"})
        self.assertEqual(len(self.call("--list", "--limit", "2")["pieces"]), 2)
        detailed = self.call("--list", "--kind", "term", "--format", "detailed")
        self.assertIn("citations", detailed["pieces"][0])

    def test_list_include_history_adds_superseded(self):
        write_glossary(PID, [])
        backfill.refresh_pieces(PID, now=LATER)
        self.assertNotIn("term:cuit", [r["piece_id"] for r in self.call("--list", "--limit", "0")["pieces"]])
        with_history = self.call("--list", "--include-history", "--limit", "0")
        cuit = [r for r in with_history["pieces"] if r["piece_id"] == "term:cuit"]
        self.assertEqual([r["status"] for r in cuit], ["superseded"])

    def test_show_history_and_as_of(self):
        shown = self.call("--show", "term:cuit")
        self.assertEqual(shown["piece"]["piece_id"], "term:cuit")
        self.assertIn("neighbors", shown)
        write_glossary(PID, [])
        backfill.refresh_pieces(PID, now=LATER)
        old = self.call("--show", "term:cuit", "--as-of", THEN)
        self.assertEqual(old["piece"]["status"], "current")
        versions = self.call("--history", "term:cuit")["versions"]
        self.assertTrue(versions)
        self.assertEqual([v["version"] for v in versions], sorted(v["version"] for v in versions))

    def test_unknown_piece_exits_3(self):
        for flag in ("--show", "--history"):
            code, _ = run_cli(["knowledge", PID, flag, "term:inexistente"])
            self.assertEqual(code, 3)

    def test_search_returns_evidence_coverage_hits(self):
        result = self.call("--search", "proveedor CUIT razón social", "--kind", "term")
        self.assertIn(result["evidence"], ("present", "weak"))
        self.assertTrue(result["hits"])
        self.assertEqual({h["kind"] for h in result["hits"]}, {"term"})
        none = self.call("--search", "blockchain quantum")
        self.assertEqual(none["evidence"], "none")
        self.assertEqual(none["hits"], [])

    def test_modes_are_exclusive_and_required(self):
        for argv in (["knowledge", PID], ["knowledge", PID, "--list", "--show", "x"]):
            with self.assertRaises(SystemExit) as caught:
                run_cli(argv)
            self.assertEqual(caught.exception.code, 2)


class NoLedgerTests(KnowledgeCommandCase):
    def test_missing_ledger_answers_empty_and_never_builds_it(self):
        ledger = pieces._path(PID)
        ledger.unlink()
        for mode in (["--list"], ["--search", "proveedor"], ["--show", "term:cuit"]):
            out = self.call(*mode)
            self.assertEqual(out["pieces" if "--search" not in mode else "hits"], [])
            self.assertEqual(out["next_step"], f"/reindex {PID}")
        self.assertFalse(ledger.exists())
        self.assertTrue(workspace_path(PID).exists())


if __name__ == "__main__":
    unittest.main()
