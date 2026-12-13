"""H29a ruling R17: the folder -> kind tables derived from the layout stay unambiguous in v2.

The memory table (`memory.CONTEXT_FOLDERS`) is gone in Task 11: memory indexes each source by its row's kind
(`tests/test_h29a_memory.py`); the source kind tables are gone in Task 10a (the kind comes from `layout.kind_for_path`).
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from sentinel.core import layout
from sentinel.compilers.slicing import domain_kinds


class TestFolderTables(unittest.TestCase):
    def test_domain_snapshot_reads_each_kind_by_its_memory_domain(self):
        """Task 10a: the snapshot groups by kind; `regulations` (memory domain compliance) feeds Product; no domain reads
        the technology kind but Technology."""
        kinds = domain_kinds()
        self.assertEqual(set(kinds), {"Product", "Technology", "Design", "Quality", "Delivery"})
        self.assertIn("regulations", kinds["Product"])
        self.assertEqual(kinds["Technology"], ("technology",))
        self.assertEqual(set(kinds["Delivery"]), {"answers", "meetings", "conversations", layout.UNSORTED})
        self.assertNotIn("technology", kinds["Product"])

    def test_v2_role_files_name_the_role_not_the_folder(self):
        """A baseline shares `1_sources/technology` in v2; the registry's role keeps it apart (0.5x: `00_raw/06_baseline`)."""
        from unittest.mock import patch
        from sentinel.source_registry import declared_role_files

        base = Path("workspaces/_own/projects/P")
        registry = {"registry": [
            {"id": "F-01", "role": "linea_de_base", "paths": ["C:/x/sad.md"],
             "copies": ["workspaces/_own/projects/P/1_sources/technology/sad.md"], "events": [{"via": "loaded"}]},
            {"id": "F-02", "paths": ["pedido.md"], "copies": ["workspaces/_own/projects/P/1_sources/request/pedido.md"],
             "events": [{"via": "initial_ingested"}]},
            {"id": "F-03", "paths": ["workspaces/_own/projects/P/1_sources/technology/arq.md"], "copies": [],
             "events": [{"via": "loaded"}]},
        ]}
        with layout.active("v2"), patch("sentinel.sources.load_source_manifest", return_value=registry):
            # the project's own request (/ingest without --change) plays no change role: it stays Product context
            self.assertEqual(declared_role_files("P", base), {"1_sources/technology/sad.md": "linea_de_base"})

class TestWriterReaderKeys(unittest.TestCase):
    """A JSON file under a folder key whose JSON goes elsewhere in v2 (`v2_json`) is named with `name=`, never joined by
    hand: a hand join writes beside the Markdown while the reader looks in `.sentinel/state` (the Task 9 flip bugs)."""

    JOIN = re.compile(r'artifact_path\([^()]*"(\w+)"[^()]*\)\)?\s*/\s*f?"[^"]*\.jsonl?"')
    BESIDE = re.compile(r'\.with_name\(\s*f?"[^"]*\.jsonl?"')
    ALLOWED_BESIDE = {"render.py"}  # gaps/render.py: the fallback for a gaps.md outside any workspace

    def test_no_hand_join_of_json_under_a_v2_json_folder(self):
        root = Path(__file__).resolve().parents[1] / "sentinel"
        found = []
        for path in sorted(root.rglob("*.py")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for match in self.JOIN.finditer(line):
                    entry = layout.CATALOG.get(match.group(1))
                    if entry is not None and entry.v2_json:
                        found.append(f"{path.name}:{number}")
                if self.BESIDE.search(line) and path.name not in self.ALLOWED_BESIDE:
                    found.append(f"{path.name}:{number}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
