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



class TestSpecsBacklogAndQualityPaths(unittest.TestCase):
    """H29a R-a (Task 6): specs, backlog and quality resolve through the catalog in v2, and writer and reader share a key."""

    def _put(self, root: Path, rel_path: str, text: str = "x\n") -> Path:
        path = root / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_the_change_specs_paths_follow_the_release(self) -> None:
        from sentinel.compilers.change_backlog import _specs_path, _units_path

        self.assertEqual(_specs_path(CHG), "03_specs/CHG-001/specs.md")
        self.assertEqual(_specs_path(CHG, "r1"), "03_specs/CHG-001/r1/specs.md")
        self.assertEqual(_units_path(CHG, "r1"), "03_specs/CHG-001/r1/units")
        with layout.active("v2"):
            self.assertEqual(_specs_path(CHG), "4_changes/CHG-001/3_deliverables/specs/specs.md")
            self.assertEqual(_specs_path(CHG, "r1"), "4_changes/CHG-001/3_deliverables/releases/R1/specs/specs.md")
            self.assertEqual(_units_path(CHG, "r1.1"), "4_changes/CHG-001/3_deliverables/releases/R1.1/specs/units")

    def test_the_releases_of_a_change_come_from_its_state_not_from_a_glob(self) -> None:
        from sentinel.compilers.change_backlog import _derived_release_ids

        for mode in ("legacy", "v2"):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._put(root, layout.rel("state"), json.dumps(
                    {"changes": {CHG: {"backlog_releases": {"r1": {}, "r1.1": {}}}}}))
                self.assertEqual(_derived_release_ids(root, CHG), ["r1", "r1.1"], mode)
        with layout.active("legacy"), tempfile.TemporaryDirectory() as tmp:  # a 0.5x folder of a release the state does not know
            root = Path(tmp)
            self._put(root, layout.rel("state"), json.dumps({"changes": {CHG: {"backlog_releases": {"r1": {}}}}}))
            self._put(root, layout.rel("slice_plan_md", change=CHG, release="r2"))
            self.assertEqual(_derived_release_ids(root, CHG), ["r1", "r2"])

    def test_the_change_units_of_every_change_are_found(self) -> None:
        from sentinel.compilers.specs import _change_unit_files

        for mode in ("legacy", "v2"):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._put(root, layout.rel("state"), json.dumps({"changes": {CHG: {}, "CHG-002": {}}}))
                first = self._put(root, layout.rel("units_dir", change=CHG, name="SPEC-U-001.md"))
                second = self._put(root, layout.rel("units_dir", change="CHG-002", name="SPEC-U-002.md"))
                self._put(root, layout.rel("units_dir", name="SPEC-U-003.md"))  # the project's own unit is not a change's
                self.assertEqual(_change_unit_files(root), [first, second], mode)

    def test_the_project_units_snapshot_reads_the_units_folder(self) -> None:
        from sentinel.compilers.specs import spec_unit_snapshot

        for mode in ("legacy", "v2"):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._put(root, layout.rel("units_dir", name="SPEC-U-001.md"), "---\nid: SPEC-U-001\n---\n")
                self.assertEqual(list(spec_unit_snapshot(root)), ["SPEC-U-001"], mode)

    def test_retired_ids_are_written_and_read_through_one_key(self) -> None:
        from sentinel.ids import load_retired_ids, retire_id, retired_ids_path

        for mode, tail in (("legacy", "06_traceability/retired_ids.json"), ("v2", ".sentinel/state/retired_ids.json")):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                retire_id(root, "US-003", "merged into US-001", "US-001")
                self.assertEqual(retired_ids_path(root), root / tail)
                self.assertTrue((root / tail).is_file(), mode)
                self.assertEqual(load_retired_ids(root)["US-003"]["replacement"], "US-001", mode)

    def test_the_requirements_source_of_a_change_is_in_the_change_folder(self) -> None:
        from sentinel.compilers.prd import requirements_source_ref

        self.assertEqual(requirements_source_ref("requirements.md"), "02_requirements/requirements.md")
        self.assertEqual(requirements_source_ref("CHG-001/project-brief.md"), "02_requirements/CHG-001/project-brief.md")
        with layout.active("v2"):
            self.assertEqual(requirements_source_ref("requirements.md"), "3_deliverables/brief/requirements.md")
            self.assertEqual(requirements_source_ref("CHG-001/project-brief.md"),
                             "4_changes/CHG-001/3_deliverables/brief/project-brief.md")

    def test_the_agent_payload_archives_and_their_readers_share_keys(self) -> None:
        # refinements, compositions and feedback: the archived JSON payload and the record a later command re-reads are state,
        # the report a person reads stays with the work; a change's own copies are rooted in the change
        with layout.active("v2"):
            self.assertEqual(layout.rel("refinements_dir", change=CHG, name="p.json"),
                             ".sentinel/state/changes/CHG-001/refinements/p.json")
            self.assertEqual(layout.rel("accepted_refinements", change=CHG),
                             ".sentinel/state/changes/CHG-001/refinements/accepted_refinements.json")
            self.assertEqual(layout.rel("refinement_report", change=CHG), "4_changes/CHG-001/2_work/refinements/refinement_report.md")
            self.assertEqual(layout.rel("compositions_dir", name="c.json"), ".sentinel/state/compositions/c.json")
            self.assertEqual(layout.rel("accepted_blocks"), ".sentinel/state/compositions/accepted_blocks.json")
            self.assertEqual(layout.rel("feedback_dir", name="f.json"), ".sentinel/state/implementation_feedback/f.json")
            self.assertEqual(layout.rel("feedback_report"), "2_work/implementation_feedback/feedback_report.md")

    def test_the_default_slice_plan_names_the_active_layout(self) -> None:
        from sentinel.slice_plan import render_slice_plan

        plan = {"phases": {"enabler_phase": [], "implementation_waves": []}, "checkpoints": [], "pre_handoff_gate": {},
                "summary": {"stories_total": 0, "enablers_total": 0, "value_stories_total": 0, "waves_total": 0}}
        legacy = render_slice_plan("P", plan)
        self.assertIn("`04_backlog/US-NNN.md`", legacy)
        self.assertIn("`08_context_packs/implementation_readiness.json`", legacy)
        with layout.active("v2"):
            text = render_slice_plan("P", plan)
        self.assertIn("`3_deliverables/backlog/US-NNN.md`", text)
        self.assertIn("`.sentinel/state/backlog/implementation_readiness.json`", text)
        self.assertIn(".sentinel/state/backlog/slice_plan.json#handoff_packs", text)

    def test_the_domain_packs_are_the_source_kind_folders(self) -> None:
        from sentinel.deliverables import domain_pack_warnings

        for mode, folder in (("legacy", "00_raw/02_technology_context"), ("v2", "1_sources/technology")):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._put(root, f"{folder}/sad.md", "no frontmatter\n")
                warnings = domain_pack_warnings(root)
                self.assertEqual(len(warnings), 1, mode)
                self.assertTrue(warnings[0].startswith(f"{folder}/sad.md:"), warnings)

    def test_the_domain_snapshot_folders_resolve_in_both_layouts(self) -> None:
        from sentinel.compilers.slicing import DOMAIN_CONTEXT_KEYS

        for mode in ("legacy", "v2"):
            with layout.active(mode):
                for keys in DOMAIN_CONTEXT_KEYS.values():
                    for key in keys:
                        self.assertTrue(layout.rel(key), (mode, key))

    def test_a_rejected_quote_in_our_own_report_is_not_evidence(self) -> None:
        from sentinel.backlog.refinement import backlog_refinement_evidence_text
        from sentinel.prd import composition_evidence_text

        invented = "INVENTED-QUOTE-FROM-A-REJECTED-BLOCK"
        for mode in ("legacy", "v2"):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self._put(root, layout.rel("raw_client_requirement") + "/need.md", "REAL-CLIENT-TEXT\n")
                self._put(root, layout.rel("gaps"), "GAP-TEXT\n")
                self._put(root, layout.rel("composition_report"), f"| X | 4 | {invented} |\n")
                self._put(root, layout.rel("self_review_dir", name="self_review_report.md"), invented + "\n")
                self._put(root, layout.rel("feedback_report"), invented + "\n")
                for text in (composition_evidence_text(root), backlog_refinement_evidence_text(root)):
                    self.assertIn("REAL-CLIENT-TEXT", text, mode)
                    self.assertIn("GAP-TEXT", text, mode)
                    if mode == "v2":
                        self.assertNotIn(invented, text)


if __name__ == "__main__":
    unittest.main()
