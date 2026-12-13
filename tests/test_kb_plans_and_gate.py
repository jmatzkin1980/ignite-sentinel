"""H29b R4 task 7: retrieval plans gain `kb` sections; the needs-context gate warns on OPEN gaps with no KB lookup."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_cli  # noqa: E402
from test_kb_backfill import CID, NOW, PID, BackfillCase  # noqa: E402

from sentinel.core import layout  # noqa: E402
from sentinel.generation import build_specs_generation_context  # noqa: E402
from sentinel.gaps import parse_gap_rows  # noqa: E402
from sentinel.health import collect_health  # noqa: E402
from sentinel.health_catalog import BY_CODE, classify  # noqa: E402
from sentinel.health_text import line_text  # noqa: E402
from sentinel.knowledge import backfill, candidates, pieces  # noqa: E402
from sentinel.protocols import evaluate_needs_context, kb_lookup_missing  # noqa: E402
from sentinel.retrieval_plans import load_retrieval_plan, normalize_plan  # noqa: E402
from sentinel.workspace import config_path, update_state, workspace_path  # noqa: E402

POINTER = {"piece_id", "title", "kind", "status", "snippet", "resource_link"}
PLAN = {"workflow": "specs_generation", "sections": {
    "terms": {"query": "razón social nombre legal proveedor", "kb": {"kinds": ["term"], "limit": 2}},
    "plain": {"query": "alcance del alta"}}}


class PlanNormalizationTests(unittest.TestCase):
    def test_normalize_keeps_kb(self):
        plan = normalize_plan("x", PLAN)
        self.assertEqual(plan["sections"]["terms"]["kb"], {"kinds": ["term"], "limit": 2})
        self.assertNotIn("kb", plan["sections"]["plain"])

    def test_kb_must_be_an_object(self):
        with self.assertRaises(ValueError):
            normalize_plan("x", {"sections": {"a": {"query": "q", "kb": ["term"]}}})

    def test_shipped_plans_declare_kb_kinds(self):
        for name, wanted in (("specs_generation", "business_rule"), ("backlog_generation", "screen")):
            kinds = {k for s in load_retrieval_plan(name)["sections"].values() for k in s.get("kb", {}).get("kinds", [])}
            self.assertIn(wanted, kinds, name)
            self.assertIn("system_fact", kinds, name)


class KBCase(BackfillCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        patcher.start()
        self.addCleanup(patcher.stop)
        backfill.refresh_pieces(PID, now=NOW)
        self.base = workspace_path(PID)

    def drop_lookups(self):
        path = candidates.candidates_path(self.base, None)
        if path and path.exists():
            path.unlink()

    def open_gaps(self):
        text = layout.artifact_path(self.base, "gaps").read_text(encoding="utf-8")
        return [g["id"].strip("`") for g in parse_gap_rows(text) if g["status"].strip("`").upper() == "OPEN"]


class GenerationContextTests(KBCase):
    def test_section_carries_pointer_only_kb_hits(self):
        pack = build_specs_generation_context(PID, "Alta de proveedores con razón social.", plan_override=PLAN)
        kb = pack["sections"]["terms"]["kb"]
        self.assertIn(kb["evidence"], {"none", "weak", "present"})
        self.assertTrue(kb["hits"])
        for hit in kb["hits"]:
            self.assertEqual(set(hit), POINTER)
            self.assertEqual(hit["kind"], "term")
        self.assertNotIn("kb", pack["sections"]["plain"])
        self.assertIn("results", pack["sections"]["terms"])  # chunk results are untouched

    def test_query_is_composed_with_the_requirement_text(self):
        from sentinel.knowledge import search as kb_search
        plan = {"workflow": "specs_generation", "sections": {"terms": {
            "query": "proveedor", "source_sections": ["Alcance"], "kb": {"kinds": ["term"], "limit": 2}}}}
        seen = []
        real = kb_search.search

        def spy(project_id, q, **kw):
            seen.append(q.query)
            return real(project_id, q, **kw)

        with mock.patch.object(kb_search, "search", spy):
            build_specs_generation_context(PID, "# Alcance\nregistrar la razon social del proveedor", plan_override=plan)
            build_specs_generation_context(PID, "# Otro\nnada", plan_override=plan)
        self.assertIn("razon social", seen[0])
        self.assertNotEqual(seen[0], seen[1])

    def test_no_ledger_no_kb_key(self):
        pieces._path(PID).unlink()
        pack = build_specs_generation_context(PID, "Alta de proveedores.", plan_override=PLAN)
        self.assertTrue(all("kb" not in s for s in pack["sections"].values()))


class GateTests(KBCase):
    def test_gap_without_lookup_warns_with_ids(self):
        self.drop_lookups()
        wanted = self.open_gaps()
        self.assertTrue(wanted)
        self.assertEqual(set(kb_lookup_missing(PID)), set(wanted))
        gate = evaluate_needs_context(PID, 0)
        self.assertFalse(gate["kb_strict"])
        for gap_id in wanted[:8]:
            self.assertIn(gap_id, gate["kb_message"])
        health = collect_health(PID)
        self.assertIn(gate["kb_message"], health["warnings"])
        self.assertNotIn(gate["kb_message"], health["findings"])
        self.assertIs(classify(gate["kb_message"], "warning"), BY_CODE["kb_lookup_soft"])
        self.assertIn("base de conocimiento", line_text(gate["kb_message"], "es"))

    def test_message_lists_at_most_eight_ids(self):
        from sentinel.protocols import _kb_lookup_message
        ids = [f"GAP-{n}" for n in range(11)]
        message = _kb_lookup_message(PID, ids)
        self.assertIn("GAP-7, +3 more", message)
        self.assertNotIn("GAP-8", message)
        self.assertEqual(BY_CODE["kb_lookup_soft"].groups(message)["count"], "11")

    def test_silent_without_current_pieces(self):
        self.drop_lookups()
        pieces._path(PID).unlink()
        self.assertEqual(kb_lookup_missing(PID), [])
        self.assertIsNone(evaluate_needs_context(PID, 0)["kb_message"])

    def test_recorded_lookups_silence_the_gate(self):
        self.drop_lookups()
        gaps = parse_gap_rows(layout.artifact_path(self.base, "gaps").read_text(encoding="utf-8"))
        candidates.record_lookups(PID, gaps)
        self.assertEqual(kb_lookup_missing(PID), [])

    def test_strict_escalates_to_a_finding(self):
        self.drop_lookups()
        path = config_path(PID)
        path.write_text(path.read_text(encoding="utf-8") + "\nneeds_context_gate:\n  kb_strict: true\n", encoding="utf-8")
        gate = evaluate_needs_context(PID, 0)
        self.assertTrue(gate["kb_strict"])
        health = collect_health(PID)
        self.assertIn(gate["kb_message"], health["findings"])
        self.assertIs(classify(gate["kb_message"], "finding"), BY_CODE["kb_lookup_strict"])


class ScopeTests(KBCase):
    def only_project_recorded(self):
        """Project lookups recorded; the change's side file gone (its open gaps have no lookup)."""
        for scope in (None, CID):
            path = candidates.candidates_path(self.base, scope)
            if path and path.exists():
                path.unlink()
        gaps = parse_gap_rows(layout.artifact_path(self.base, "gaps").read_text(encoding="utf-8"))
        candidates.record_lookups(PID, gaps)

    def test_open_change_gap_warns_and_gaps_command_clears_it(self):
        self.only_project_recorded()
        self.assertTrue(kb_lookup_missing(PID))  # the change's open gaps
        code, out = run_cli(["gaps", PID])  # not the change's command
        self.assertEqual(code, 0, out)
        self.assertEqual(kb_lookup_missing(PID), [])
        self.assertTrue(candidates.load_lookups(self.base, CID))

    def test_gate_advises_reindex_and_reindex_records_the_lookups(self):
        from sentinel.memory import reindex_workspace
        self.only_project_recorded()
        self.assertIn(f"Run /reindex {PID} to record", evaluate_needs_context(PID, 0)["kb_message"])
        reindex_workspace(PID)
        self.assertEqual(kb_lookup_missing(PID), [])
        self.assertTrue(candidates.load_lookups(self.base, CID))

    def test_closed_change_gaps_never_warn_nor_get_recorded(self):
        self.only_project_recorded()
        from sentinel.changes import list_changes
        changes = {k: dict(v) for k, v in list_changes(PID).items()}
        changes[CID]["status"] = "closed"
        update_state(PID, changes=changes)  # injects: marks the change closed to test that closed changes never warn
        self.assertEqual(kb_lookup_missing(PID), [])
        code, out = run_cli(["gaps", PID])
        self.assertEqual(code, 0, out)
        self.assertEqual(candidates.load_lookups(self.base, CID), {})


class PostflightTests(KBCase):
    def test_kb_command_records_missing_lookups_without_researching(self):
        self.drop_lookups()
        gaps = parse_gap_rows(layout.artifact_path(self.base, "gaps").read_text(encoding="utf-8"))
        keep = next(g for g in gaps if g["status"].strip("`").upper() == "OPEN")
        keep_id = keep["id"].strip("`")
        marker = {"gap_id": keep_id, "query": "marker", "evidence": "none", "pieces": [], "snippets": {}, "at": "MARK"}
        path = candidates.candidates_path(self.base, None)
        path.write_text(json.dumps({keep_id: marker}), encoding="utf-8")
        code, out = run_cli(["gaps", PID])
        self.assertEqual(code, 0, out)
        stored = candidates.load_lookups(self.base)
        self.assertEqual(stored[keep_id], marker)  # an existing entry is never re-searched
        self.assertEqual(kb_lookup_missing(PID), [])
        self.assertTrue(set(self.open_gaps()) <= set(stored))


if __name__ == "__main__":
    unittest.main()
