"""H29a R-a (Task 5 fix round): the paths of the discovery and requirements group resolve through the catalog in v2.

Pure path computation (no CLI): a writer and its reader share one key, change-mode folders use the keys of the
project mode with `change=`, dotted release ids render, and scans over a change's folders find them in v2.
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from sentinel.core import layout

BASE = Path("ws")
CHG = "CHG-001"


class TestReleaseIds(unittest.TestCase):
    def test_a_dotted_release_renders_in_both_layouts(self) -> None:
        with layout.active("legacy"):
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
                self.assertEqual(text.count("REQ-EARS-007"), 1, mode)
                self.assertEqual(text.count("KEPT-ANSWER-TEXT"), 1, mode)
                self.assertNotIn("GAP-CHANGE-ONLY-TEXT", text, mode)  # R36: a gap is a question, never evidence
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

        with layout.active("legacy"):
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

        with layout.active("legacy"):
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
        with layout.active("legacy"):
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

    def test_the_domain_snapshot_kinds_are_kinds_of_the_registry(self) -> None:
        from sentinel.compilers.slicing import domain_kinds

        for kinds in domain_kinds().values():
            for kind in kinds:
                self.assertIn(kind, layout.kinds())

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
                    self.assertNotIn("GAP-TEXT", text, mode)  # R36: a gap is a question, never evidence
                    if mode == "v2":
                        self.assertNotIn(invented, text)


class TestReleasesSeriesAndViewsPaths(unittest.TestCase):
    """H29a R-a (Task 7): releases, series, views, exports, packs and the prototype resolve through the catalog in v2."""

    def _put(self, root: Path, rel_path: str, text: str = "x\n") -> Path:
        path = root / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    VIEW_LEGACY = {
        "gaps": "01_discovery/gaps.md", "brief": "02_requirements/project-brief.md", "prd": "03_specs/prd.md",
        "specs": "03_specs/specs.md", "backlog": "04_backlog/BACKLOG.md",
        "release-guide": "02_requirements/series/release-guide.md",
        "prototype": "02_requirements/prototype/inventory.md", "prototype-trace": "02_requirements/prototype/trace.md",
        "borde": "02_requirements/review/borde.md", "decisiones": "02_requirements/review/decisiones.md",
        "prototype-manual": "02_requirements/prototype/manual.md"}

    def test_the_series_files_each_use_their_own_key(self) -> None:
        from sentinel.series_scope import series_file

        wanted = {
            "series_partition": ("02_requirements/series/partition.json", ".sentinel/state/series/partition.json"),
            "series_proposal": ("02_requirements/series/proposal.json", ".sentinel/state/series/proposal.json"),
            "series_map": ("02_requirements/series/series_map.json", ".sentinel/state/series/series_map.json"),
            "scope_changes_md": ("02_requirements/series/scope_changes.md", "2_work/series/scope_changes.md"),
            "series_index": ("02_requirements/series/index.md", "3_deliverables/releases/index.md"),
            "release_guide": ("02_requirements/series/release-guide.md", "3_deliverables/releases/release-guide.md"),
            "split_assessment_json": ("01_discovery/split_assessment.json", ".sentinel/state/series/split_assessment.json"),
        }
        for key, (legacy, v2) in wanted.items():
            with layout.active("legacy"):
                self.assertEqual(series_file(BASE, key).as_posix(), f"ws/{legacy}", key)
            with layout.active("v2"):
                self.assertEqual(series_file(BASE, key).as_posix(), f"ws/{v2}", key)
        with layout.active("v2"):  # the series of a change: state under .sentinel/state/changes, the rest in its folder
            self.assertEqual(series_file(BASE, "series_partition", CHG).as_posix(),
                             f"ws/.sentinel/state/changes/{CHG}/series/partition.json")
            self.assertEqual(series_file(BASE, "series_index", CHG).as_posix(),
                             f"ws/4_changes/{CHG}/3_deliverables/releases/index.md")

    def test_a_release_brief_is_the_release_form_of_the_brief(self) -> None:
        from sentinel.series_scope import SeriesScope

        def scope(change: str | None) -> SeriesScope:
            return SeriesScope(project_id="P", change_id=change, base=BASE, brief_text="", brief_sha256="", brief_label="",
                               series_dir=BASE, assessment_dir=BASE, gaps_path=BASE, language="en")

        with layout.active("legacy"):
            self.assertEqual(scope(None).release_brief("r2").as_posix(), "ws/02_requirements/r2/project-brief.md")
            self.assertEqual(scope(CHG).release_brief("r2").as_posix(), f"ws/02_requirements/{CHG}/r2/project-brief.md")
        with layout.active("v2"):
            self.assertEqual(scope(None).release_brief("r2").as_posix(), "ws/3_deliverables/releases/R2/project-brief.md")
            self.assertEqual(scope(CHG).release_brief("r2").as_posix(),
                             f"ws/4_changes/{CHG}/3_deliverables/releases/R2/project-brief.md")
            self.assertEqual(scope(None).file("series_map").as_posix(), "ws/.sentinel/state/series/series_map.json")

    def test_the_release_outputs_pair_the_mirror_with_the_release_form(self) -> None:
        from sentinel.release_scope import output_pairs

        with layout.active("legacy"):
            self.assertEqual([(a, b) for a, b, _ in output_pairs("r2")],
                             [("03_specs", "03_specs/r2"), ("04_backlog", "04_backlog/r2"), ("05_quality", "05_quality/r2"),
                              ("06_traceability", "06_traceability/r2"), ("08_context_packs", "08_context_packs/r2")])
        with layout.active("v2"):
            pairs = {a: b for a, b, _ in output_pairs("r2")}
            self.assertEqual(pairs["3_deliverables/specs"], "3_deliverables/releases/R2/specs")
            self.assertEqual(pairs[".sentinel/state/specs"], ".sentinel/state/releases/r2/specs")
            self.assertEqual(pairs["3_deliverables/prd/prd.md"], "3_deliverables/releases/R2/prd/prd.md")
            self.assertEqual(pairs[".sentinel/state/traceability_graph.json"],
                             ".sentinel/state/releases/r2/traceability_graph.json")
            self.assertEqual(pairs[".sentinel/cache/packs"], ".sentinel/cache/releases/r2/packs")
            # R19: the outputs that sat inside those folders in the 0.5x layout have their own release form
            self.assertEqual(pairs["2_work/compositions"], "2_work/releases/R2/compositions")
            self.assertEqual(pairs[".sentinel/state/compositions"], ".sentinel/state/releases/r2/compositions")
            self.assertEqual(pairs["2_work/refinements"], "2_work/releases/R2/refinements")
            self.assertEqual(pairs["2_work/self_review"], "2_work/releases/R2/self_review")
            self.assertEqual(pairs["2_work/context_requests"], "2_work/releases/R2/context_requests")
            self.assertEqual(pairs[".sentinel/state/context_requests/ctx_lifecycle.json"],
                             ".sentinel/state/releases/r2/context_requests/ctx_lifecycle.json")
            self.assertEqual(pairs["3_deliverables/exports"], "3_deliverables/releases/R2/exports")
            self.assertEqual(pairs["3_deliverables/synthetic"], "3_deliverables/releases/R2/synthetic")
            self.assertEqual(layout.rel("acceptance_evidence_dir", release="r2"),
                             "3_deliverables/releases/R2/backlog/acceptance_evidence")  # inside the backlog folder
            self.assertNotIn(".sentinel/state", pairs)  # the state root holds the project's own files
            for source in pairs:  # no output sits inside another
                self.assertFalse([other for other in pairs if other != source and source.startswith(other + "/")], source)

    R22_PROJECT_KEYS = ("id_registry", "retired_ids", "command_protocol_log", "gate_overrides_dir", "assumptions_projection")
    R22_CHANGE_KEYS = ("change_specs_report", "sealed_change_brief", "release_stories")

    def test_the_r22_outputs_go_back_to_their_release_form_in_both_layouts(self) -> None:
        """R22: the outputs the 0.5x mirror carried back inside its folders (`06_traceability/rN/id_registry.json`)
        have a v2 release form, and the mirror-back of each lands on `rel(key, release=)` in both layouts."""
        from sentinel.release_scope import change_output_pairs, output_pairs

        def back(pairs, relative):
            for source, target, is_dir in pairs:
                if relative == source:
                    return target
                if is_dir and relative.startswith(source + "/"):
                    return target + relative[len(source):]
            return None

        for mode in ("legacy", "v2"):
            with layout.active(mode), self.subTest(mode=mode):
                pairs = output_pairs("r2")
                for key in self.R22_PROJECT_KEYS:
                    self.assertEqual(back(pairs, layout.rel(key)), layout.rel(key, release="r2"), key)
                for key in ("change_specs_report", "sealed_change_brief"):
                    if mode == "legacy":  # the change's files sat inside the output folders
                        change_pairs = pairs
                    else:
                        with tempfile.TemporaryDirectory() as tmp:
                            mirror = Path(tmp)
                            (mirror / layout.rel(key, change=CHG)).parent.mkdir(parents=True)
                            change_pairs = change_output_pairs(mirror, "r2")
                    self.assertEqual(back(change_pairs, layout.rel(key, change=CHG)),
                                     layout.rel(key, change=CHG, release="r2"), key)
        with layout.active("v2"):  # release_stories is a release file already; every key has a v2 release form
            for key in self.R22_PROJECT_KEYS:
                self.assertIn("/releases/r2/", layout.rel(key, release="r2"), key)
            for key in self.R22_CHANGE_KEYS:
                self.assertRegex(layout.rel(key, change=CHG, release="r2"), rf"(^|/){CHG}/.*releases/[Rr]2/")

    def test_the_mirror_nests_the_workspace_of_the_project(self) -> None:
        from sentinel.release_scope import mirror_workspace

        with layout.active("legacy"):
            self.assertEqual(mirror_workspace(BASE, "P", "r1").as_posix(), "ws/.series_work/r1/workspaces/P")
        with layout.active("v2"):
            self.assertEqual(mirror_workspace(BASE, "P", "r1").as_posix(),
                             "ws/.sentinel/cache/series/r1/workspaces/_own/projects/P")

    def test_remap_points_to_the_release_form_in_both_layouts(self) -> None:
        from sentinel.release_scope import remap

        root = Path("C:/repo") if os.name == "nt" else Path("/repo")
        text = ("`03_specs/specs.md` · 04_backlog/US-001.md · 02_requirements/project-brief.md · "
                "07_changes/05_implementation_feedback/x.md")
        with layout.active("legacy"):
            out = remap(text, "P", "r2", root)
        self.assertEqual(out, "`03_specs/r2/specs.md` · 04_backlog/r2/US-001.md · 02_requirements/r2/project-brief.md · "
                              "07_changes/05_implementation_feedback/r2/x.md")
        with layout.active("v2"):
            v2_text = ("3_deliverables/specs/specs.md · 3_deliverables/backlog/US-001.md · "
                       "3_deliverables/brief/project-brief.md · 3_deliverables/prd/prd.md · "
                       ".sentinel/state/specs/specs_generation.json · 2_work/implementation_feedback_gaps.md · "
                       "2_work/health/health_report.md")
            out = remap(v2_text, "P", "r2", root)
            self.assertEqual(out, "3_deliverables/releases/R2/specs/specs.md · 3_deliverables/releases/R2/backlog/US-001.md · "
                                  "3_deliverables/releases/R2/project-brief.md · 3_deliverables/releases/R2/prd/prd.md · "
                                  ".sentinel/state/releases/r2/specs/specs_generation.json · "
                                  "2_work/releases/R2/implementation_feedback_gaps.md · "
                                  "2_work/releases/R2/health/health_report.md")
            self.assertEqual(remap(out, "P", "r2", root), out)  # idempotent
            main = (root / "workspaces/_own/projects/P").resolve()
            mirror = (main / ".sentinel/cache/series/r2/workspaces/_own/projects/P").resolve()
            self.assertEqual(remap(f"{mirror.as_posix()}/3_deliverables/specs/a.md", "P", "r2", root),
                             f"{main.as_posix()}/3_deliverables/releases/R2/specs/a.md")

    def test_a_v2_mirror_is_prepared_and_its_outputs_go_back_to_the_release_form(self) -> None:
        from sentinel.core.io import write_json
        from sentinel.release_scope import mirror_outputs, mirror_workspace, prepare_mirror

        with layout.active("v2"), tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            main = root / "workspaces" / "_own" / "projects" / "P"
            self._put(main, layout.rel("state"), json.dumps({"project_id": "P", "phase": "x"}))
            self._put(main, layout.rel("series_partition"), json.dumps({"status": "confirmed", "releases": ["r1"]}))
            self._put(main, layout.rel("series_map"), json.dumps({"releases": ["r1"]}))
            self._put(main, layout.rel("brief", release="r1"), "# release brief\n")
            self._put(main, layout.rel("brief"), "# whole brief\n")
            self._put(main, layout.rel("requirements"), "# requirements\n\n## Normalized Requirements (EARS)\n\n- row\n")
            self._put(main, layout.rel("raw_client_requirement") + "/need.md", "REAL\n")
            self._put(main, layout.rel("source_manifest"), "{}")
            self._put(main, layout.rel("gaps"), "gaps\n")
            self._put(main, layout.rel("specs"), "project specs\n")  # an output of the project: not copied
            self._put(main, layout.rel("specs", release="r1"), "another release output\n")  # a release form: not copied
            self._put(main, layout.rel("feedback_gaps"), "project feedback\n")  # the project's own feedback: not copied
            # what the 0.5x layout kept out of the mirror (outputs folders and the requirements folder): not copied
            excluded = [layout.rel("series_partition"), layout.rel("series_map"), layout.rel("series_proposal"),
                        layout.rel("scope_changes_md"), layout.rel("scope_changes_json"), layout.rel("split_assessment_json"),
                        layout.rel("prototype_inventory_json"), layout.rel("prototype_inventory_md"),
                        layout.rel("compositions_dir") + "/c.md", layout.rel("refinements_dir") + "/r.md",
                        layout.rel("self_review_dir") + "/s.md", layout.rel("requests_dir") + "/q.md",
                        layout.rel("exports_dir") + "/e.md", layout.rel("synthetic_dir") + "/d.csv",
                        layout.rel("brief", change=CHG), layout.rel("specs", change=CHG),
                        layout.rel("series_partition", change=CHG),
                        layout.rel("id_registry"), layout.rel("retired_ids"), layout.rel("command_protocol_log"),
                        layout.rel("assumptions_projection"), layout.rel("extraction_inventory"),
                        layout.rel("extraction_review"), layout.rel("gate_overrides_dir") + "/DEC-1.json"]
            for relative in excluded[3:]:
                self._put(main, relative, "{}" if relative.endswith(".json") else "x\n")
            mirror_root = prepare_mirror("P", "r1", root)
            self.assertEqual(mirror_root, main / ".sentinel/cache/series/r1")
            mirror = mirror_workspace(main, "P", "r1")
            self.assertEqual(mirror, mirror_root / "workspaces/_own/projects/P")
            self.assertEqual((mirror / layout.rel("brief")).read_text(encoding="utf-8"), "# release brief\n")
            self.assertNotIn("- row", (mirror / layout.rel("requirements")).read_text(encoding="utf-8"))
            self.assertTrue((mirror / layout.rel("raw_client_requirement") / "need.md").is_file())
            self.assertTrue((mirror / layout.rel("gaps")).is_file())
            self.assertTrue((mirror / layout.rel("source_manifest")).is_file())
            self.assertFalse((mirror / layout.rel("specs")).exists())
            self.assertFalse((mirror / "3_deliverables" / "releases").exists())
            self.assertFalse((mirror / layout.rel("feedback_gaps")).exists())
            for relative in excluded:  # a confirmed partition in the mirror would make the release split itself again
                self.assertFalse((mirror / relative).exists(), relative)
            self.assertFalse((mirror / "4_changes").exists())
            state = json.loads((mirror / layout.rel("state")).read_text(encoding="utf-8"))
            self.assertEqual(state["release_scope"], "r1")
            self.assertFalse((mirror / ".sentinel/cache/series").exists())  # no mirror of the mirrors
            # the command writes inside the mirror; the outputs go back to the release form of the project
            self._put(mirror, layout.rel("specs"), "see 3_deliverables/specs/units/SPEC-U-001.md\n")
            self._put(mirror, layout.rel("units_dir", name="SPEC-U-001.md"), "unit\n")
            write_json(mirror / layout.rel("specs_generation"), {"a": 1})
            self._put(mirror, layout.rel("feedback_gaps"), "release feedback\n")
            self._put(mirror, layout.rel("compositions_dir") + "/c.md", "release composition\n")
            self._put(mirror, layout.rel("requests_dir") + "/q.md", "release request\n")
            self._put(mirror, layout.rel("exports_dir") + "/e.md", "release export\n")
            write_json(mirror / layout.rel("id_registry"), {"ids": ["US-001"]})  # R22: the release's own registry
            written = mirror_outputs("P", "r1", root)
            self.assertEqual((main / "3_deliverables/releases/R1/specs/specs.md").read_text(encoding="utf-8"),
                             "see 3_deliverables/releases/R1/specs/units/SPEC-U-001.md\n")
            self.assertTrue((main / "3_deliverables/releases/R1/specs/units/SPEC-U-001.md").is_file())
            self.assertTrue((main / ".sentinel/state/releases/r1/specs/specs_generation.json").is_file())
            self.assertEqual((main / "2_work/releases/R1/implementation_feedback_gaps.md").read_text(encoding="utf-8"),
                             "release feedback\n")
            self.assertEqual((main / layout.rel("specs")).read_text(encoding="utf-8"), "project specs\n")  # untouched
            self.assertTrue((main / ".sentinel/state/releases/r1/traceability_graph.json").is_file())  # the mirror's own graph
            self.assertEqual((main / "2_work/releases/R1/compositions/c.md").read_text(encoding="utf-8"),
                             "release composition\n")  # R19: mirrored back as in the 0.5x layout
            self.assertTrue((main / "2_work/releases/R1/context_requests/q.md").is_file())
            self.assertTrue((main / "3_deliverables/releases/R1/exports/e.md").is_file())
            self.assertEqual((main / layout.rel("compositions_dir") / "c.md").read_text(encoding="utf-8"), "x\n")
            self.assertEqual(json.loads((main / ".sentinel/state/releases/r1/id_registry.json").read_text(encoding="utf-8")),
                             {"ids": ["US-001"]})
            self.assertEqual(len(written), 9)

    def test_the_v2_mirror_in_keeps_out_exactly_what_the_0_5x_one_kept_out(self) -> None:
        from sentinel.release_scope import _key_probe, _legacy_kept_out, _not_copied_filter, _not_copied_roots, _under

        # the documented differences: the split assessment (copied in 0.5x, deleted from the mirror at refresh), the compile
        # report (rewritten from the release brief, never copied first: IMP-435) and the folders of the changes (the 0.5x
        # layout copied the discovery of a change; H29a keeps every change out of the mirror, as the controller ruled)
        documented = {"split_assessment_json", "split_assessment_md", "brief_compile_report"}
        with layout.active("legacy"):
            legacy = {key: _legacy_kept_out(layout.rel(key, **_key_probe(key)), entry.dir)
                      for key, entry in layout.CATALOG.items() if entry.legacy}
        with layout.active("v2"):
            roots, kept_out = _not_copied_roots(), _not_copied_filter()
            requirements = layout.rel("requirements_dir")
            mismatched = {}
            for key, was_kept_out in legacy.items():
                path = layout.rel(key, **_key_probe(key))
                is_top_file = (not layout.CATALOG[key].dir and _under(path, requirements)
                               and path.count("/") == requirements.count("/") + 1)
                now = not is_top_file and (any(_under(path, root) for root in roots) or kept_out(path))
                if now != was_kept_out and key not in documented and "change" not in _key_probe(key):
                    mismatched[key] = (was_kept_out, path)
            self.maxDiff = None
            self.assertEqual(mismatched, {})
            self.assertTrue(any(_under(".sentinel/state/id_registry.json", root) for root in roots))

    def test_the_change_release_folders_and_story_index_resolve_in_both_layouts(self) -> None:
        from sentinel.change_release import release_dir, release_story_ids, write_release_stories

        for mode, folder, index in (
                ("legacy", "03_specs/CHG-001/r1", "04_backlog/CHG-001/r1/stories.md"),
                ("v2", "4_changes/CHG-001/3_deliverables/releases/R1/specs",
                 "4_changes/CHG-001/3_deliverables/releases/R1/backlog/stories.md")):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                old = os.getcwd()
                os.chdir(tmp)
                try:
                    base = Path.cwd() / ("workspaces/_own/projects/P" if mode == "v2" else "workspaces/P")
                    self._put(base, layout.rel("state"), json.dumps({"project_id": "P", "changes": {CHG: {"language": "en"}}}))
                    self.assertEqual(release_dir("P", CHG, "r1", "specs_dir").relative_to(base).as_posix(), folder)
                    path = write_release_stories("P", CHG, "r1", [{"id": "US-001", "title": "One"},
                                                                   {"id": "US-002", "title": "Two"}])
                    self.assertEqual(path.relative_to(base).as_posix(), index)
                    text = path.read_text(encoding="utf-8")
                    # R-b: the stories of a change live in the change's folder (v2) while it is open; the 0.5x layout never had one
                    where = {"change": CHG} if mode == "v2" else {}
                    self.assertIn(layout.rel("backlog_item", name="US-NNN", **where), text)  # the intro names where a story lives
                    link = os.path.normpath(path.parent / text.split("[US-001](")[1].split(")")[0])
                    self.assertEqual(link, os.path.normpath(base / layout.rel("backlog_item", name="US-001", **where)))
                    self.assertEqual(release_story_ids(base, CHG, "r1"), ["US-001", "US-002"], mode)
                finally:
                    os.chdir(old)

    def test_views_exports_and_requests_live_in_their_folders(self) -> None:
        from sentinel.export import _export_file, artifact_source
        from sentinel.view import ARTIFACTS

        for mode, views, exports in (("legacy", "08_context_packs/views", "08_context_packs/exports"),
                                     ("v2", "3_deliverables/views", "3_deliverables/exports")):
            with layout.active(mode):
                self.assertEqual(layout.rel("views_dir"), views)
                self.assertEqual(_export_file(BASE, "gaps-faq.md").as_posix(), f"ws/{exports}/gaps-faq.md")
                self.assertEqual(artifact_source(BASE, "context-request", "design").as_posix(),
                                 f"ws/{layout.rel('requests_dir')}/design_context_request.md")
                for artifact, config in ARTIFACTS.items():  # every view artifact resolves in the mode
                    path = layout.rel(config["key"], name=config.get("name"))
                    if mode == "legacy":
                        self.assertEqual(path, self.VIEW_LEGACY[artifact], artifact)
                    else:
                        self.assertTrue(path.endswith(".md") and not path.startswith(("0", "02")), (artifact, path))
        with layout.active("v2"):
            self.assertEqual(_export_file(BASE, "gaps-faq.md", CHG).as_posix(),
                             f"ws/4_changes/{CHG}/3_deliverables/exports/gaps-faq.md")  # in the change's folder: no CHG prefix
            self.assertEqual(artifact_source(BASE, "release-guide", None, CHG).as_posix(),
                             f"ws/4_changes/{CHG}/3_deliverables/releases/release-guide.md")
            self.assertEqual(artifact_source(BASE, "prototype-manual", None, CHG).as_posix(),
                             f"ws/4_changes/{CHG}/3_deliverables/prototype/manual.md")

    def test_the_context_request_lifecycle_is_state_and_its_packs_are_work(self) -> None:
        from sentinel import context_requests

        with layout.active("v2"), tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            os.chdir(tmp)
            try:
                base = Path.cwd() / "workspaces/_own/projects/P"
                self._put(base, layout.rel("state"), "{}")
                self.assertEqual(context_requests._lifecycle_path("P").relative_to(base).as_posix(),
                                 ".sentinel/state/context_requests/ctx_lifecycle.json")
            finally:
                os.chdir(old)
            self.assertEqual(layout.rel("requests_dir"), "2_work/context_requests")
        with layout.active("legacy"):
            self.assertEqual(layout.rel("requests_dir"), "08_context_packs/requests")

    def test_the_synthetic_area_follows_the_layout(self) -> None:
        from sentinel.synthetic_datasets import references_synthetic, synthetic_dir

        with layout.active("legacy"):
            self.assertEqual(synthetic_dir(BASE).as_posix(), "ws/08_context_packs/synthetic")
        with layout.active("v2"):
            self.assertEqual(synthetic_dir(BASE).as_posix(), "ws/3_deliverables/synthetic")
        self.assertTrue(references_synthetic("see 3_deliverables/synthetic/x.csv"))

    def test_the_synthetic_guard_scans_the_prd_and_the_release_deliverables_in_v2(self) -> None:
        from sentinel.synthetic_datasets import governed_lifecycle_dirs, in_synthetic_area

        with layout.active("v2"):
            dirs = governed_lifecycle_dirs()
            self.assertIn("3_deliverables/prd", dirs)
            self.assertIn("3_deliverables/releases", dirs)
            self.assertNotIn("3_deliverables", dirs)
            self.assertNotIn("3_deliverables/synthetic", dirs)
            self.assertFalse(in_synthetic_area("3_deliverables/releases/R1/specs/specs.md"))
            self.assertTrue(in_synthetic_area("3_deliverables/releases/R1/synthetic/manifest.md"))
        with layout.active("legacy"):
            self.assertNotIn("3_deliverables/prd", governed_lifecycle_dirs())
            self.assertFalse(in_synthetic_area("03_specs/synthetic/x.md"))  # the 0.5x layout scanned everything it listed

    def test_the_prototype_files_read_and_write_the_same_keys(self) -> None:
        from sentinel.prototype import PrototypeError, load_inventory

        for mode, inventory in (("legacy", "02_requirements/prototype/inventory.json"),
                                ("v2", ".sentinel/state/prototype/inventory.json")):
            with layout.active(mode), tempfile.TemporaryDirectory() as tmp:
                old = os.getcwd()
                os.chdir(tmp)
                try:
                    base = Path.cwd() / ("workspaces/_own/projects/P" if mode == "v2" else "workspaces/P")
                    self._put(base, layout.rel("state"), "{}")
                    with self.assertRaises(PrototypeError):
                        load_inventory("P")
                    self._put(base, inventory, json.dumps({"prototypes": []}))
                    self.assertEqual(load_inventory("P"), {"prototypes": []}, mode)
                finally:
                    os.chdir(old)
        with layout.active("v2"):
            self.assertEqual(layout.rel("prototype_trace_md"), "2_work/prototype/trace.md")
            self.assertEqual(layout.rel("prototype_trace_dir"), ".sentinel/state/prototype/trace")
            self.assertEqual(layout.rel("prototype_manual_md", change=CHG),
                             f"4_changes/{CHG}/3_deliverables/prototype/manual.md")


if __name__ == "__main__":
    unittest.main()
