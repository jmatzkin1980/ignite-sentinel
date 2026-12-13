"""KB golden set (REL-053 R1): the fixture is well formed, the eval runner is deterministic,
and retrieval quality stays above the floors measured after the R1 fixes.

H29b R2 adds `kb_items` (typed pieces through `knowledge.search`): recall in the top 5, the evidence flag on
abstain and weak items, and identical results on both backends. The R1 floors below are untouched: rendering the
pieces into ba_memory must not move them.

Floors = AFTER value measured by tests/evals/run_kb_evals.py (24 scored items) minus 0.05,
per backend; stale@5 and duplicate@5 must stay at 0, and every as_of / include_history
item must reach its expected sources in the top 5.
"""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "evals"))
import run_kb_evals as kb  # noqa: E402

HAS_LANCEDB = importlib.util.find_spec("lancedb") is not None
RATIO_METRICS = ("recall@5", "recall@20", "mrr", "ndcg@10")
# AFTER (REL-053 R1, 24 scored items, final review: Q15/Q15-es also expect the prototype
# that states the rule, M-1; table pieces repeat their header, M-6):
# json .8958 / 1.0 / .8924 / .9026; lancedb .9375 / 1.0 / .8972 / .9062.
FLOORS = {
    "json": {"recall@5": 0.8458, "recall@20": 0.95, "mrr": 0.8424, "ndcg@10": 0.8526},
    "lancedb": {"recall@5": 0.8875, "recall@20": 0.95, "mrr": 0.8472, "ndcg@10": 0.8562},
}


class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.layout = kb.load_layout()
        cls.golden = kb.load_golden()
        cls.dests = {entry["dest"] for entry in cls.layout["sources"]}

    def test_every_copied_source_exists(self) -> None:
        for entry in self.layout["sources"]:
            self.assertTrue((kb.FIXTURE / entry["file"]).is_file(), entry["file"])

    def test_golden_references_known_files(self) -> None:
        ids = [item["id"] for item in self.golden]
        self.assertEqual(len(ids), len(set(ids)))
        for item in self.golden:
            for key in ("expected_sources", "stale_sources"):
                for path in item.get(key, []):
                    self.assertIn(path, self.dests, f"{item['id']}: {path}")
            if not item.get("expect_abstain"):
                self.assertTrue(item["expected_sources"], item["id"])

    def test_golden_covers_the_required_shapes(self) -> None:
        by_id = {item["id"]: item for item in self.golden}
        for number in range(1, 17):
            self.assertIn(f"Q{number:02d}", by_id)
        self.assertGreaterEqual(sum(item["lang"] == "es" for item in self.golden), 4)
        self.assertGreaterEqual(sum(bool(item.get("as_of")) for item in self.golden), 2)
        self.assertGreaterEqual(sum(bool(item.get("include_history")) for item in self.golden), 1)
        self.assertGreaterEqual(sum(bool(item.get("expect_abstain")) for item in self.golden), 2)

    def test_default_queries_never_expect_replaced_sources(self) -> None:
        validity = {e["dest"]: e["registry"]["validity"] for e in self.layout["sources"] if e.get("registry")}
        for item in self.golden:
            expected = set(item.get("expected_sources") or [])
            self.assertFalse(expected & set(item.get("stale_sources") or []), item["id"])
            if item.get("include_history") or item.get("as_of"):
                continue
            replaced = sorted(p for p in expected if validity.get(p) in {"superseded", "retired"})
            self.assertEqual(replaced, [], item["id"])

    def test_lifecycle_is_seeded(self) -> None:
        rows = {e["registry"]["id"]: e["registry"] for e in self.layout["sources"] if e.get("registry")}
        self.assertEqual(rows["F-10"]["validity"], "superseded")
        self.assertEqual(rows["F-10"]["superseded_by"], "F-13")
        self.assertEqual(rows["F-14"]["superseded_by"], "F-15")
        self.assertEqual([r["id"] for r in rows.values() if r["validity"] == "retired"], ["F-11"])
        for row in rows.values():
            self.assertRegex(row["registered_at"], r"^\d{4}-\d{2}-\d{2}T")


class KBItemFixtureTests(unittest.TestCase):
    def test_kb_items_shape(self):
        items = kb.load_kb_items()
        self.assertEqual(len({i["id"] for i in items}), len(items))
        recall = [i for i in items if i.get("expected_pieces")]
        abstain = [i for i in items if i.get("expect_abstain")]
        self.assertGreaterEqual(len(recall), 5)
        self.assertGreaterEqual(len(abstain), 3)
        for group in (recall, abstain):
            self.assertEqual({i["lang"] for i in group}, {"es", "en"})
        for item in items:
            self.assertEqual(sum(bool(item.get(k)) for k in ("expected_pieces", "expect_abstain", "expect_evidence")), 1, item["id"])

    def test_fixture_state_is_synthetic_compras(self):
        state = kb.load_kb_state()
        self.assertEqual({"glossary", "klu", "harvest"}, set(state))
        self.assertTrue(all(unit["status"] in {"CONFIRMED", "ASSUMED"} for unit in state["klu"]))


class _RunnerChecks:
    backend = ""

    @classmethod
    def setUpClass(cls) -> None:
        layout, golden = kb.load_layout(), kb.load_golden()
        cls.first = kb.run_backend(cls.backend, layout, golden)
        cls.second = kb.run_backend(cls.backend, layout, golden)

    def test_metrics_are_ratios(self) -> None:
        agg = self.first["aggregate"]
        self.assertGreater(agg["scored"], 0)
        for name in RATIO_METRICS:
            self.assertGreaterEqual(agg[name], 0.0, name)
            self.assertLessEqual(agg[name], 1.0, name)
        self.assertGreaterEqual(agg["stale@5"], 0)
        self.assertGreaterEqual(agg["duplicate@5"], 0)
        for item in self.first["items"]:
            if item["status"] == "scored":
                for name in RATIO_METRICS:
                    self.assertTrue(0.0 <= item[name] <= 1.0, (item["id"], name))

    def test_every_item_is_accounted_for(self) -> None:
        self.assertEqual([i["id"] for i in self.first["items"]], [g["id"] for g in kb.load_golden()])
        for item in self.first["items"]:
            self.assertIn(item["status"], {"scored", "abstain", "not supported"})

    def test_runner_is_deterministic(self) -> None:
        self.assertEqual(self.first, self.second)

    def test_metric_floors(self) -> None:
        agg = self.first["aggregate"]
        self.assertEqual(agg["not_supported"], 0)
        for name, floor in FLOORS[self.backend].items():
            self.assertGreaterEqual(agg[name], floor, name)

    def test_no_stale_or_duplicate_hits_in_top5(self) -> None:
        agg = self.first["aggregate"]
        self.assertEqual(agg["stale@5"], 0, [(i["id"], i["top5"]) for i in self.first["items"] if i.get("stale@5")])
        self.assertEqual(agg["duplicate@5"], 0, [(i["id"], i["top5"]) for i in self.first["items"] if i.get("duplicate@5")])

    def test_as_of_and_history_items_reach_their_sources(self) -> None:
        temporal = {g["id"] for g in kb.load_golden() if g.get("as_of") or g.get("include_history")}
        results = {i["id"]: i for i in self.first["items"] if i["id"] in temporal}
        self.assertEqual(set(results), temporal)
        for item_id, item in results.items():
            self.assertEqual(item["status"], "scored", item_id)
            self.assertEqual(item["recall@5"], 1.0, (item_id, item["top5"]))
            self.assertEqual(item["first_relevant_rank"], 1, (item_id, item["top5"]))


    def test_kb_expect_abstain_gives_evidence_none(self):
        rows = [i for i in self.first["kb"]["items"] if i["status"] == "abstain"]
        self.assertGreaterEqual(len(rows), 3)
        for row in rows:
            self.assertEqual((row["evidence"], row["top5"]), ("none", []), row["id"])

    def test_kb_items_recall(self):
        rows = [i for i in self.first["kb"]["items"] if i["status"] == "scored"]
        self.assertGreaterEqual(len(rows), 5)
        for row in rows:
            self.assertEqual(row["recall@5"], 1.0, (row["id"], row["top5"]))
            self.assertEqual(row["evidence"], "present", row["id"])
        agg = self.first["kb"]["aggregate"]
        self.assertGreaterEqual(agg["mrr"], 0.85)
        self.assertEqual(agg["evidence_none_on_recall_items"], 0)

    def test_kb_shared_domain_words_are_weak_not_present(self):
        rows = [i for i in self.first["kb"]["items"] if i["status"] == "graded"]
        self.assertGreaterEqual(len(rows), 3)
        for row in rows:
            self.assertTrue(row["passed"], (row["id"], row["evidence"]))

    def test_kb_search_used_the_requested_backend(self):
        used = {i["search_backend"] for i in self.first["kb"]["items"] if i["evidence"] != "none"}
        self.assertEqual(used, {self.search_backend})

    def test_r1_floors_hold_with_pieces_rendered_into_memory(self):
        # the workspace holds typed pieces (ledger + KB- documents); the chunk ranking the floors measure ignores them
        self.assertGreater(self.first["kb"]["aggregate"]["scored"], 0)
        self.test_metric_floors()


class JsonBackendEvalTests(_RunnerChecks, unittest.TestCase):
    backend = "json"
    search_backend = "json"

    def test_uses_the_json_index(self) -> None:
        self.assertEqual(self.first["retrieval_backend"], "json-hybrid")


@unittest.skipUnless(HAS_LANCEDB, "lancedb not installed")
class LanceDBBackendEvalTests(_RunnerChecks, unittest.TestCase):
    backend = "lancedb"
    search_backend = "lancedb"

    def test_uses_lancedb(self) -> None:
        self.assertEqual(self.first["retrieval_backend"], "lancedb-hybrid")

    def test_kb_results_identical_on_both_backends(self) -> None:
        other = kb.run_backend("json", kb.load_layout(), kb.load_golden())["kb"]

        def view(report):
            return [{k: v for k, v in item.items() if k != "search_backend"} for item in report["items"]]

        self.assertEqual(view(self.first["kb"]), view(other))
        self.assertEqual(self.first["kb"]["aggregate"], other["aggregate"])


class ScoringTests(unittest.TestCase):
    def test_score_item_counts_stale_and_duplicates(self) -> None:
        def hit(source, start, end, status="active", section="S"):
            return {"source": source, "section": section, "line_start": start, "line_end": end, "status": status, "score": 1.0}

        item = {"expected_sources": ["a.md"], "stale_sources": ["old.md"]}
        hits = [hit("old.md", 1, 5), hit("a.md", 1, 5), hit("a.md", 3, 8), hit("old.md", 1, 5, status="superseded")]
        result = kb.score_item(item, hits)
        self.assertEqual(result["mrr"], 0.5)
        self.assertEqual(result["stale@5"], 1)  # the superseded-marked hit does not count
        self.assertEqual(result["duplicate@5"], 2)
        self.assertEqual(result["recall@5"], 1.0)

    def test_neighbour_chunks_of_one_artifact_are_not_duplicates(self) -> None:
        def hit(artifact, chunk, start, end):
            return {"source": "p.html", "section": "", "line_start": start, "line_end": end, "status": "active",
                    "score": 1.0, "artifact_id": artifact, "chunk_id": f"{artifact}::chunk-{chunk:03d}"}

        item = {"expected_sources": ["p.html"]}
        # chunk-002 carries the prose overlap of chunk-001: neighbours, not a repeat
        self.assertEqual(kb.score_item(item, [hit("CTX-P", 1, 1, 19), hit("CTX-P", 2, 1, 34)])["duplicate@5"], 0)
        # the same file served by a second index artifact (KB-07) is a duplicate
        self.assertEqual(kb.score_item(item, [hit("CTX-P", 1, 1, 19), hit("RAW-001", 1, 1, 19)])["duplicate@5"], 1)
        # the very same chunk twice is a duplicate
        self.assertEqual(kb.score_item(item, [hit("CTX-P", 1, 1, 19), hit("CTX-P", 1, 1, 19)])["duplicate@5"], 1)


if __name__ == "__main__":
    unittest.main()
