import os
import shutil
import tempfile
import unittest
from pathlib import Path

from sentinel.cli import main
from sentinel.core.state import read_state
from sentinel.core import layout
from sentinel.core.paths import workspace_path


class SourceSynthesisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp)

    def write_source(self, name: str, text: str) -> Path:
        path = self.temp / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_single_ingest_writes_source_synthesis_without_changing_core_contract(self):
        source = self.write_source(
            "single.md",
            "Need a read-only dashboard for support leads. Acceptance: leads see queue risk before standup.",
        )

        self.assertEqual(main(["init", "SYNTH", "--brief-version", "1"]), 0)
        self.assertEqual(main(["ingest", "SYNTH", "--source", str(source)]), 0)

        workspace = workspace_path("SYNTH", self.temp)
        synthesis = layout.artifact_path(workspace, "source_synthesis")
        requirements = layout.artifact_path(workspace, "requirements")
        gaps = layout.artifact_path(workspace, "gaps")
        state = read_state("SYNTH")

        self.assertTrue(synthesis.exists())
        self.assertTrue(requirements.exists())
        self.assertTrue(gaps.exists())
        self.assertIn("source_synthesis", state["artifacts"])
        self.assertIn(layout.rel("raw_input", name="single.md"), synthesis.read_text(encoding="utf-8"))

    def test_two_ingests_preserve_divergent_source_citations_separately(self):
        first = self.write_source(
            "ops.md",
            "Need a dashboard for support leads. Metric source is the ticket queue and baseline is last month.",
        )
        second = self.write_source(
            "finance.md",
            "Need a dashboard for finance reviewers. Metric source is the billing queue and baseline is last quarter.",
        )

        self.assertEqual(main(["init", "DIVERGE", "--brief-version", "1"]), 0)
        self.assertEqual(main(["ingest", "DIVERGE", "--source", str(first)]), 0)
        self.assertEqual(main(["ingest", "DIVERGE", "--source", str(second), "--replace"]), 0)

        synthesis = (
            layout.artifact_path(workspace_path("DIVERGE", self.temp), "source_synthesis")
        ).read_text(encoding="utf-8")

        self.assertIn(layout.rel("raw_input", name="ops.md"), synthesis)
        self.assertIn(layout.rel("raw_input", name="finance.md"), synthesis)
        self.assertIn("Metric source is the ticket queue and baseline is last month.", synthesis)
        self.assertIn("Metric source is the billing queue and baseline is last quarter.", synthesis)
        self.assertIn(f"| `{layout.rel('raw_input', name='ops.md')}` |", synthesis)
        self.assertIn(f"| `{layout.rel('raw_input', name='finance.md')}` |", synthesis)

    def test_source_synthesis_is_never_indexed_into_memory(self):
        # IMP-160: the synthesis is verbatim citations of already-indexed raw
        # sources; indexing it would duplicate evidence and displace the real
        # source in the retrieval shortlist. Ingest and reindex must both skip it.
        from sentinel.core.io import read_json

        source = self.write_source(
            "single.md",
            "Need a read-only dashboard for support leads. Acceptance: leads see queue risk before standup.",
        )
        self.assertEqual(main(["init", "MEM", "--brief-version", "1"]), 0)
        self.assertEqual(main(["ingest", "MEM", "--source", str(source)]), 0)
        self.assertEqual(main(["reindex", "MEM", "--full"]), 0)
        memory = read_json(workspace_path("MEM", self.temp) / "memory.json", {"chunks": []})
        synthesis_chunks = [
            chunk for chunk in memory.get("chunks", []) if chunk.get("type") == "source_synthesis"
        ]
        self.assertEqual(synthesis_chunks, [])


if __name__ == "__main__":
    unittest.main()
