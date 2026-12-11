"""H29a ruling R17: the folder -> kind/type tables derived from the layout stay unambiguous in v2.

In v2 several layout keys share one folder (the role folders of a change live in the kind folders of `1_sources/`;
`changes_root` and the domain-updates folder are `1_sources` itself). Each table is built from ordered
`(layout key, value)` pairs where the first pair of a folder wins; these tests pin which pair that is.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from sentinel.core import layout
from sentinel.compilers.slicing import domain_context_keys
from sentinel.memory import CONTEXT_FOLDER_KEYS
from sentinel.source_registry import KIND_BY_ROLE, SOURCE_KIND_KEYS, kind_by_folder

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
            self.assertEqual(collisions(SOURCE_KIND_KEYS), {})
            self.assertEqual(collisions(CONTEXT_FOLDER_KEYS), {})

    def test_v2_collisions_are_only_role_and_catch_all_keys(self):
        with layout.active("v2"):
            for pairs in (SOURCE_KIND_KEYS, CONTEXT_FOLDER_KEYS):
                for folder, keys in collisions(pairs).items():
                    # the first key of a shared folder is a project kind; the rest are roles or catch-alls
                    self.assertNotIn(keys[0], ROLE_KEYS | {"changes_root", "mail_slack_dir"}, (folder, keys))
                    self.assertTrue(set(keys[1:]) <= ROLE_KEYS | {"mail_slack_dir"}, (folder, keys))

    def test_v2_kind_by_folder_gives_the_project_kind(self):
        with layout.active("v2"):
            table = kind_by_folder()
        self.assertEqual(table["technology"], "technology_context")
        self.assertEqual(table["product"], "business_context")
        self.assertEqual(table["design"], "design_context")
        self.assertEqual(table["request"], "client_requirement")
        self.assertEqual(table["conversations"], "interaction")
        self.assertEqual(table["1_sources"], "domain_update")
        self.assertEqual(KIND_BY_ROLE["linea_de_base"], "baseline")

    def test_legacy_kind_by_folder_is_the_0_5x_table(self):
        with layout.active("legacy"):
            table = kind_by_folder()
        self.assertEqual(table["06_baseline"], "baseline")
        self.assertEqual(table["02_mail_slack"], "mail_slack")
        self.assertEqual(table["interactions"], "interaction")

    def test_v2_context_folders_index_each_folder_once(self):
        with layout.active("v2"):
            table = layout.folder_table(CONTEXT_FOLDER_KEYS, bare=False)
        self.assertEqual(table["1_sources/technology"][0], "technology_context")
        self.assertEqual(table["1_sources/product"][0], "business_context")
        self.assertEqual(table["1_sources/request"][0], "raw_context")
        self.assertEqual(table["1_sources"][0], "change_context")

    def test_domain_snapshot_keys_do_not_overlap_in_v2(self):
        """No domain reads `1_sources` whole: Product never sees the technology folder."""
        with layout.active("v2"):
            keys = domain_context_keys()
            self.assertNotIn("changes_root", {k for ks in keys.values() for k in ks})
            product = {layout.rel(k) for k in keys["Product"]}
            self.assertNotIn(layout.rel("raw_technology_context"), product)
        with layout.active("legacy"):
            self.assertIn("changes_root", domain_context_keys()["Delivery"])

    def test_routed_kind_is_by_routing_key(self):
        from sentinel.sync import routed_source_kind

        with layout.active("v2"):
            self.assertEqual(routed_source_kind(Path("notes/mail_thread.md")), "mail_slack")
            self.assertEqual(routed_source_kind(Path("notes/minuta.md")), "meeting")
            self.assertIsNone(routed_source_kind(Path("notes/random.md")))


if __name__ == "__main__":
    unittest.main()
