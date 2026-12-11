"""H29a ruling R17: the folder -> kind/type tables derived from the layout stay unambiguous in v2 (the memory table, until
Task 11 indexes by row kind; the source kind tables are gone in Task 10a: the kind comes from `layout.kind_for_path`).

In v2 several layout keys share one folder (the role folders of a change live in the kind folders of `1_sources/`;
`changes_root` and the domain-updates folder are `1_sources` itself). Each table is built from ordered
`(layout key, value)` pairs where the first pair of a folder wins; these tests pin which pair that is.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from sentinel.core import layout
from sentinel.compilers.slicing import domain_kinds
from sentinel.memory import CONTEXT_FOLDER_KEYS

ROLE_KEYS = {"raw_baseline", "raw_prior_plan", "raw_new_design", "raw_change_request"}


def collisions(pairs) -> dict[str, list[str]]:
    """Folder -> the keys that share it, for the folders more than one key names."""
    by_folder: dict[str, list[str]] = {}
    for key, _value in pairs:
        by_folder.setdefault(layout.rel(key), []).append(key)
    return {folder: keys for folder, keys in by_folder.items() if len(keys) > 1}


class TestFolderTables(unittest.TestCase):
    def test_legacy_tables_have_no_shared_folders(self):
        with layout.active("legacy"):
            self.assertEqual(collisions(CONTEXT_FOLDER_KEYS), {})

    def test_v2_collisions_are_only_role_and_catch_all_keys(self):
        with layout.active("v2"):
            for pairs in (CONTEXT_FOLDER_KEYS,):
                for folder, keys in collisions(pairs).items():
                    # the first key of a shared folder is a project kind; the rest are roles or catch-alls
                    self.assertNotIn(keys[0], ROLE_KEYS | {"changes_root", "mail_slack_dir"}, (folder, keys))
                    self.assertTrue(set(keys[1:]) <= ROLE_KEYS | {"mail_slack_dir"}, (folder, keys))

    def test_v2_context_folders_index_each_folder_once(self):
        with layout.active("v2"):
            table = layout.folder_table(CONTEXT_FOLDER_KEYS, bare=False)
        self.assertEqual(table["1_sources/technology"][0], "technology_context")
        self.assertEqual(table["1_sources/product"][0], "business_context")
        self.assertEqual(table["1_sources/request"][0], "raw_context")
        self.assertEqual(table["1_sources"][0], "change_context")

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
