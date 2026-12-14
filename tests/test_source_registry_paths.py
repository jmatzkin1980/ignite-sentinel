"""Rel 0.56.0 M5 (ruling R47): a bare file name that several registry rows end with names none of them."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_cli, run_ok  # noqa: E402
from test_change_baseline_closure import Base, QUOTE, SAD_TEXT, answer  # noqa: E402

from sentinel.changes import change_gaps_path  # noqa: E402
from sentinel.gaps import parse_gap_rows  # noqa: E402
from sentinel.source_registry import ambiguity_message, row_for_path, rows_for_path  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

BASE = "workspaces/COMPRAS/projects/PROV_ALTA"
PROJECT_SAD = f"{BASE}/1_sources/technology/sad.md"
CHANGE_SAD = f"{BASE}/4_changes/CHG-001/1_sources/technology/sad.md"


def manifest(*rows: dict, sources: dict | None = None) -> dict:
    return {"registry": [{"id": f"F-{n:02d}", "paths": list(paths), "copies": []} for n, paths in enumerate(rows, 1)],
            "sources": sources or {}}


class RowForPath(unittest.TestCase):
    def test_exact_key_beats_suffix_match(self):
        data = manifest([CHANGE_SAD], ["sad.md"], [PROJECT_SAD])
        self.assertEqual(row_for_path(data, "sad.md")["id"], "F-02")
        self.assertEqual([r["id"] for r in rows_for_path(data, "SAD.md")], ["F-02"])

    def test_bare_name_matching_two_rows_resolves_to_none(self):
        data = manifest([PROJECT_SAD], [CHANGE_SAD])
        self.assertIsNone(row_for_path(data, "sad.md"))
        self.assertIsNone(row_for_path(data, "technology/sad.md"))
        self.assertEqual([r["id"] for r in rows_for_path(data, "sad.md")], ["F-01", "F-02"])
        self.assertIsNone(row_for_path(data, "1_sources/technology/sad.md"))  # still two rows end with it
        self.assertEqual(row_for_path(data, PROJECT_SAD)["id"], "F-01")

    def test_two_keys_of_one_row_are_one_candidate(self):
        data = manifest([PROJECT_SAD, f"{BASE}/00_raw/06_baseline/sad.md"], [f"{BASE}/1_sources/product/other.md"])
        self.assertEqual(row_for_path(data, "sad.md")["id"], "F-01")

    def test_bare_name_matching_one_row_still_resolves(self):
        alias = f"workspaces/PROV_ALTA/00_raw/06_baseline/sad.md"  # the 0.5x path /migrate kept as an alias
        data = manifest([PROJECT_SAD, alias], [f"{BASE}/1_sources/product/other.md"])
        self.assertEqual(row_for_path(data, "00_raw/06_baseline/sad.md")["id"], "F-01")
        self.assertEqual(row_for_path(data, alias)["id"], "F-01")
        self.assertEqual(row_for_path(data, "SAD.MD")["id"], "F-01")

    def test_record_fallback_follows_the_same_rule(self):
        outside = {"a/original/brief.md": {"source_id": "F-01"}, "b/original/brief.md": {"source_id": "F-02"}}
        data = manifest([f"{BASE}/1_sources/request/one.md"], [f"{BASE}/1_sources/request/two.md"], sources=outside)
        self.assertIsNone(row_for_path(data, "brief.md"))
        self.assertEqual(row_for_path(data, "a/original/brief.md")["id"], "F-01")
        self.assertIsNone(row_for_path(data, "brief.md", records=False))
        self.assertEqual(row_for_path(manifest([f"{BASE}/1_sources/request/one.md"], sources={"a/original/brief.md": {"source_id": "F-01"}}),
                                      "brief.md")["id"], "F-01")

    def test_ambiguity_message_names_the_candidates_in_both_languages(self):
        data = manifest([PROJECT_SAD], [CHANGE_SAD])
        rows = rows_for_path(data, "sad.md")
        for language, word in (("es", "ambigua"), ("en", "ambiguous")):
            text = ambiguity_message("sad.md", rows, language)
            self.assertIn(word, text)
            self.assertIn(PROJECT_SAD, text)
            self.assertIn(CHANGE_SAD, text)

    def test_ambiguity_message_lists_a_row_matched_only_through_its_record(self):
        # 0.56 Minor: a row named only by the outside original it was copied from is counted and listed (by its id)
        outside = {"a/original/brief.md": {"source_id": "F-01"}, "b/original/brief.md": {"source_id": "F-02"}}
        data = manifest([f"{BASE}/1_sources/request/one.md"], [f"{BASE}/1_sources/request/two.md"], sources=outside)
        rows = rows_for_path(data, "brief.md")
        self.assertEqual([r["id"] for r in rows], ["F-01", "F-02"])
        for language in ("es", "en"):
            text = ambiguity_message("brief.md", rows, language)
            self.assertIn("2 ", text)
            self.assertIn("`F-01`", text)
            self.assertIn("`F-02`", text)


def _row(source_id: str, digest: str, *paths: str, origin: str | None = None) -> dict:
    row = {"id": source_id, "hash": digest, "paths": list(paths), "copies": [], "events": [], "impacted": [],
           "lifecycle": "closed", "closed_at": None, "validity": "current"}
    if origin:
        row["origin_hash"] = origin
    return row


PROJECT_REQ = f"{BASE}/1_sources/request/pedido.md"
CHANGE_REQ = f"{BASE}/4_changes/CHG-001/1_sources/request/pedido.md"
CHANGE2_REQ = f"{BASE}/4_changes/CHG-002/1_sources/request/pedido.md"


class ScopedDedupe(unittest.TestCase):
    """R29 (0.58.0): the dedupe key of a source row is (content, scope); the scope comes from the path."""

    def _manifest(self, *rows: dict) -> dict:
        return {"registry": list(rows), "sources": {}, "next_source_number": len(rows) + 1}

    def test_scope_of_a_key(self):
        from sentinel.source_registry import PROJECT_SCOPE, key_scope

        self.assertEqual(key_scope(PROJECT_REQ), PROJECT_SCOPE)
        self.assertEqual(key_scope(CHANGE_REQ), "CHG-001")
        self.assertEqual(key_scope("4_changes/chg-002/1_sources/design/x.md"), "CHG-002")
        self.assertEqual(key_scope("workspaces/COMPRAS/library/1_sources/product/x.md"), PROJECT_SCOPE)

    def test_hash_lookups_match_only_rows_of_the_scope(self):
        from sentinel.source_registry import PROJECT_SCOPE, row_for_content, row_for_hash

        data = self._manifest(_row("F-01", "a" * 64, PROJECT_REQ), _row("F-02", "b" * 64, CHANGE_REQ, origin="c" * 64))
        self.assertEqual(row_for_hash(data, "a" * 64, PROJECT_SCOPE)["id"], "F-01")
        self.assertIsNone(row_for_hash(data, "a" * 64, "CHG-001"))
        self.assertIsNone(row_for_content(data, "c" * 64, PROJECT_SCOPE))
        self.assertEqual(row_for_content(data, "c" * 64, "CHG-001")["id"], "F-02")
        # unscoped (a library manifest): any row, as before
        self.assertEqual(row_for_hash(data, "a" * 64)["id"], "F-01")
        self.assertEqual(row_for_content(data, "c" * 64)["id"], "F-02")

    def test_open_row_in_another_scope_opens_its_own_row(self):
        from sentinel.source_registry import key_scope, open_row

        data = self._manifest(_row("F-01", "a" * 64, PROJECT_REQ))
        row = open_row(data, CHANGE_REQ, "a" * 64, "change_ingested", scope=key_scope(CHANGE_REQ))
        self.assertEqual(row["id"], "F-02")
        self.assertEqual(row["paths"], [CHANGE_REQ])
        self.assertEqual(row["events"][0]["via"], "change_ingested")
        self.assertEqual(data["registry"][0]["paths"], [PROJECT_REQ])  # the project row is untouched
        self.assertEqual(data["registry"][0]["events"], [])
        again = open_row(data, PROJECT_REQ, "a" * 64, "synced", scope=key_scope(PROJECT_REQ))
        self.assertEqual(again["id"], "F-01")
        self.assertEqual(len(data["registry"]), 2)

    def test_unscoped_open_row_reuses_any_row(self):
        from sentinel.source_registry import open_row

        data = self._manifest(_row("F-01", "a" * 64, CHANGE_REQ))
        self.assertEqual(open_row(data, "workspaces/COMPRAS/library/1_sources/product/x.md", "a" * 64, "link")["id"], "F-01")

    def test_legacy_shared_row_stays_readable_in_both_scopes(self):
        from sentinel.source_registry import key_scope, open_row, row_for_hash

        shared = _row("F-01", "a" * 64, PROJECT_REQ, CHANGE_REQ)  # 0.57 and earlier: one row for both scopes
        data = self._manifest(shared)
        self.assertEqual(row_for_hash(data, "a" * 64, key_scope(PROJECT_REQ))["id"], "F-01")
        self.assertEqual(row_for_hash(data, "a" * 64, key_scope(CHANGE_REQ))["id"], "F-01")
        self.assertEqual(open_row(data, PROJECT_REQ, "a" * 64, "synced", scope=key_scope(PROJECT_REQ))["id"], "F-01")
        self.assertEqual(open_row(data, CHANGE_REQ, "a" * 64, "synced", scope=key_scope(CHANGE_REQ))["id"], "F-01")
        self.assertEqual(len(data["registry"]), 1)
        self.assertEqual(shared["paths"], [PROJECT_REQ, CHANGE_REQ])  # no rewrite
        # a scope the shared row never had opens its own
        self.assertEqual(open_row(data, CHANGE2_REQ, "a" * 64, "change_ingested", scope=key_scope(CHANGE2_REQ))["id"], "F-02")


class AmbiguousBaselineCitation(Base):
    def test_by_baseline_answer_with_ambiguous_name_does_not_close_and_names_candidates(self):
        self.load_baseline("sad.md")  # registered as the baseline, in the project's technology folder
        self.put("4_changes/CHG-001/1_sources/technology/sad.md", SAD_TEXT + "Otra versión del documento.\n")
        run_ok(["sync", self.project, "--change", "CHG-001"])  # a second registered file with the same name
        manifest_rows = json.loads((workspace_path(self.project) / ".sentinel/state/source_manifest.json").read_text(encoding="utf-8"))["registry"]
        keys = [k for row in manifest_rows for k in row["paths"] if k.endswith("/sad.md")]
        self.assertEqual(len(keys), 2, keys)
        row = self.resolve_and_row("GAP-TECH-NFR", answer(f'`sad.md` "{QUOTE}"'), load=False)
        self.assertEqual(row["status"], "ANSWERED")
        self.assertNotEqual(row.get("closure_reason"), "by_baseline")
        text = "\n".join(self.findings)
        self.assertIn("ambigua", text)
        for key in keys:
            self.assertIn(key, text)


if __name__ == "__main__":
    unittest.main()
