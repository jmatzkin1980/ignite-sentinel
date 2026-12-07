"""H29a R-a (Task 5 fix round): the paths of the discovery and requirements group resolve through the catalog in v2.

Pure path computation (no CLI): a writer and its reader share one key, change-mode folders use the keys of the
project mode with `change=`, dotted release ids render, and scans over a change's folders find them in v2.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sentinel.core import layout

BASE = Path("ws")
CHG = "CHG-001"


class TestReleaseIds(unittest.TestCase):
    def test_a_dotted_release_renders_in_both_layouts(self) -> None:
        self.assertEqual(layout.rel("specs_dir", change=CHG, release="r1.1"), "03_specs/CHG-001/r1.1")
        self.assertEqual(layout.rel("release_stories", change=CHG, release="r2"), "04_backlog/CHG-001/r2/stories.md")
        with layout.active("v2"):
            self.assertEqual(layout.rel("specs_dir", change=CHG, release="r1.1"),
                             "4_changes/CHG-001/3_deliverables/releases/R1.1/specs")
            self.assertEqual(layout.rel("release_stories", change=CHG, release="r1.1"),
                             "4_changes/CHG-001/3_deliverables/releases/R1.1/backlog/stories.md")

    def test_a_dotted_release_inverts_from_the_legacy_path(self) -> None:
        found = layout.key_for_legacy("03_specs/CHG-001/r1.1/specs.md")
        self.assertIsNotNone(found)

    def test_a_malformed_release_is_refused(self) -> None:
        with self.assertRaises(layout.LayoutError):
            layout.rel("specs_dir", change=CHG, release="r1.")

    def test_the_release_messages_name_the_layout_folders(self) -> None:
        from sentinel.change_validation import TEXT

        for language in ("es", "en"):
            self.assertIn("{specs_dir}/", TEXT[language]["release_specs_old"])
            self.assertIn("{stories}", TEXT[language]["release_backlog_old"])


class TestOutermost(unittest.TestCase):
    def test_nested_and_repeated_roots_drop_out(self) -> None:
        roots = [Path("a"), Path("a/b"), Path("c"), Path("a"), Path("c/d/e")]
        self.assertEqual(layout.outermost(roots), [Path("a"), Path("c")])

    def test_apart_roots_stay(self) -> None:
        self.assertEqual(layout.outermost([Path("2_work"), Path("4_changes/CHG-001/2_work")]),
                         [Path("2_work"), Path("4_changes/CHG-001/2_work")])


class TestWriterAndReaderShareAKey(unittest.TestCase):
    def test_extraction_files(self) -> None:
        from sentinel.extraction.confirm import sections_path
        from sentinel.extraction.consolidation import consolidation_path
        from sentinel.extraction.inventory import inventory_path, worksheet_path
        from sentinel.extraction.proposals import _proposals_path as proposals_path
        from sentinel.extraction.reading_plan import reading_plan_paths
        from sentinel.extraction.verify import verification_path

        pairs = [(inventory_path, "extraction_inventory"), (worksheet_path, "extraction_proposals_template"),
                 (sections_path, "extraction_sections"), (consolidation_path, "extraction_consolidation"),
                 (proposals_path, "extraction_proposals"), (verification_path, "extraction_verification")]
        for mode in ("legacy", "v2"):
            with layout.active(mode):
                for function, key in pairs:
                    self.assertEqual(function(BASE, CHG), layout.artifact_path(BASE, key, change=CHG), (mode, key))
                self.assertEqual(reading_plan_paths(BASE, CHG),
                                 (layout.artifact_path(BASE, "extraction_reading_plan_json", change=CHG),
                                  layout.artifact_path(BASE, "extraction_reading_plan_md", change=CHG)))

    def test_channel_folders_of_a_change_use_the_project_keys(self) -> None:
        from sentinel.discovery.change_scope import change_channel_paths

        for mode in ("legacy", "v2"):
            with layout.active(mode):
                paths = change_channel_paths(BASE, CHG)
                for name, key in (("annotations", "annotations_dir"), ("challenges", "challenges_dir"),
                                  ("scrutiny", "scrutiny_dir"), ("scrutiny_report", "scrutiny_report"),
                                  ("sweep_log", "agent_sweep_log")):
                    self.assertEqual(paths[name], layout.artifact_path(BASE, key, change=CHG), (mode, name))
        with layout.active("v2"):
            self.assertIn(".sentinel/cache/changes/CHG-001", change_channel_paths(BASE, CHG)["annotations"].as_posix())


class TestScansOverChangeFolders(unittest.TestCase):
    def _workspace(self, root: Path) -> None:
        def put(rel_path: str, text: str) -> None:
            path = root / rel_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

        put(layout.rel("state"), json.dumps({"changes": {CHG: {}}}))
        put(layout.rel("requirements", change=CHG), "| REQ-EARS-007 | x |\n")
        put(layout.rel("gaps", change=CHG), "GAP-CHANGE-ONLY-TEXT\n")
        put(layout.rel("answers_dir", change=CHG) + "/kept.md", "KEPT-ANSWER-TEXT\n")

    def test_next_ears_index_sees_the_change_requirements(self) -> None:
        from sentinel.change_requirements import known_change_ids, next_ears_index

        for mode in ("legacy", "v2"):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._workspace(root)
                self.assertEqual(known_change_ids(root), [CHG], mode)
                self.assertEqual(next_ears_index(root), 8, mode)

    def test_the_grounding_text_reads_the_change_folders_once(self) -> None:
        from sentinel.assumptions import assumption_grounding_text

        for mode in ("legacy", "v2"):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._workspace(root)
                text = assumption_grounding_text(root)
                self.assertEqual(text.count("GAP-CHANGE-ONLY-TEXT"), 1, mode)
                self.assertEqual(text.count("KEPT-ANSWER-TEXT"), 1, mode)
                skipped = assumption_grounding_text(root, layout.artifact_path(root, "answers_dir", change=CHG))
                self.assertNotIn("KEPT-ANSWER-TEXT", skipped, mode)

    def test_the_coherence_stamp_moves_with_the_change_gaps(self) -> None:
        from sentinel.change_coherence import _inputs_stamp
        from unittest import mock

        for mode in ("legacy", "v2"):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._workspace(root)
                with mock.patch("sentinel.change_coherence.workspace_path", return_value=root), \
                        mock.patch("sentinel.core.paths.state_path", return_value=root / layout.rel("state")):
                    before = _inputs_stamp("P", CHG)
                    gaps = layout.artifact_path(root, "gaps", change=CHG)
                    gaps.write_text("GAP-CHANGE-ONLY-TEXT and more\n", encoding="utf-8")
                    self.assertNotEqual(before, _inputs_stamp("P", CHG), mode)


if __name__ == "__main__":
    unittest.main()
