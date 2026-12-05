"""KB golden set (REL-053 R1): the fixture is well formed and the eval runner is deterministic.

No metric floors here: the baseline is recorded by tests/evals/run_kb_evals.py and floors
land with the retrieval changes that earn them.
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

    def test_lifecycle_is_seeded(self) -> None:
        rows = {e["registry"]["id"]: e["registry"] for e in self.layout["sources"] if e.get("registry")}
        self.assertEqual(rows["F-10"]["validity"], "superseded")
        self.assertEqual(rows["F-10"]["superseded_by"], "F-13")
        self.assertEqual(rows["F-14"]["superseded_by"], "F-15")
        self.assertEqual([r["id"] for r in rows.values() if r["validity"] == "retired"], ["F-11"])
        for row in rows.values():
            self.assertRegex(row["registered_at"], r"^\d{4}-\d{2}-\d{2}T")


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


class JsonBackendEvalTests(_RunnerChecks, unittest.TestCase):
    backend = "json"

    def test_uses_the_json_index(self) -> None:
        self.assertEqual(self.first["retrieval_backend"], "json-hybrid")


@unittest.skipUnless(HAS_LANCEDB, "lancedb not installed")
class LanceDBBackendEvalTests(_RunnerChecks, unittest.TestCase):
    backend = "lancedb"

    def test_uses_lancedb(self) -> None:
        self.assertEqual(self.first["retrieval_backend"], "lancedb-hybrid")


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


if __name__ == "__main__":
    unittest.main()
