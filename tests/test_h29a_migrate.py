"""H29a R-a (0.55.0): `/migrate` moves a 0.5x workspace to the new layout once, and nothing is lost (spec section 9).

The input is `tests/fixtures/h28_2d/legacy_047/` (a real 0.47.0 workspace: project with backlog and one change, CHG-002),
copied to `workspaces/PROV_LEG` of a temporary folder; the fixture is never edited. `/migrate PROJECT` is a dry run (B1);
`--apply` moves. Destinations are literal v2 paths: they are the specification, not a call to `core/layout.py`.

- H29-22 the dry run writes only the report and lists every file of the fixture with its destination;
- H29-23 the real run: ids resolve, every old source path resolves through its alias (`source_registry.row_for_path(manifest, path)`,
  the helper Task 12 adds), `/validate` VALID, `/health` as 0.47.0 said, `/status` as the legacy state said, second run a no-op;
- Review Focus 1-3: an old Windows citation, an interrupted apply, and the user's files that were never registered.
"""
from __future__ import annotations

import json
import os
import re
import unittest
from pathlib import Path

from tests.guide_paths import ROOT, expected_defect
from tests.h29a_support import (
    LEGACY, JsonBackend, cli, files_under, load_json, ok, sha256, tree, unpack_legacy_as, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

PID = "PROV_LEG"
EXPECTED = json.loads((ROOT / "tests" / "fixtures" / "h28_2d" / "expected.json").read_text(encoding="utf-8"))
CHANGE = EXPECTED["printed_ids"]["change"]  # CHG-002

DESTINATIONS = {  # spec section 9, old -> new, for the files whose destination does not depend on a row's authority
    "00_raw/request_alta_en.md": "1_sources/request/request_alta_en.md",
    "00_raw/09_request/change_modify_request_en.md": "4_changes/CHG-002/1_sources/request/change_modify_request_en.md",
    "00_raw/source_manifest.json": ".sentinel/state/source_manifest.json",
    "01_discovery/gaps.md": "2_work/gaps.md",
    "01_discovery/decisions.md": "2_work/decisions.md",
    "01_discovery/gap_elicitation.json": ".sentinel/state/discovery/gap_elicitation.json",
    "01_discovery/CHG-002/gaps.md": "4_changes/CHG-002/2_work/gaps.md",
    "02_requirements/project-brief.md": "3_deliverables/brief/project-brief.md",
    "02_requirements/CHG-002/project-brief.md": "4_changes/CHG-002/3_deliverables/brief/project-brief.md",
    "03_specs/prd.md": "3_deliverables/prd/prd.md",
    "03_specs/units/SPEC-U-001.md": "3_deliverables/specs/units/SPEC-U-001.md",
    "03_specs/CHG-002/units/SPEC-U-003.md": "4_changes/CHG-002/3_deliverables/specs/units/SPEC-U-003.md",
    "04_backlog/US-001.md": "3_deliverables/backlog/US-001.md",
    "04_backlog/US-003.md": "3_deliverables/backlog/US-003.md",
    "04_backlog/CHG-002/SLICE-PLAN.md": "4_changes/CHG-002/3_deliverables/backlog/SLICE-PLAN.md",
    "05_quality/TC-001.md": "3_deliverables/tests/TC-001.md",
    "05_quality/backlog_readiness_audit.md": "2_work/quality/backlog_readiness_audit.md",
    "06_traceability/traceability_graph.json": ".sentinel/state/traceability_graph.json",
    "06_traceability/traceability_matrix.md": "3_deliverables/traceability/traceability_matrix.md",
    "06_traceability/health_report.md": "2_work/health/health_report.md",
    "07_changes/00_client_responses/answers_alta_en.md": "1_sources/answers/answers_alta_en.md",
    "07_changes/00_client_responses/change_modify_answers_en.md": "4_changes/CHG-002/1_sources/answers/change_modify_answers_en.md",
    "07_changes/00_client_responses/answers_alta_en_gap_resolution_report.md": "2_work/answer_reports/answers_alta_en_gap_resolution_report.md",
    "07_changes/03_domain_updates/sync_note_board_en_impact_report.md": "2_work/sync_reports/sync_note_board_en_impact_report.md",
    "07_changes/04_regeneration/regen-001-spec-units-delta.md": ".sentinel/state/regeneration/regen-001-spec-units-delta.md",
    "07_changes/source_log.md": "2_work/sources/source_log.md",
    "08_context_packs/discovery_focus.json": ".sentinel/cache/packs/discovery_focus.json",
    "state.json": ".sentinel/state/state.json",
}


def legacy_files() -> list[str]:
    return sorted(p.relative_to(LEGACY).as_posix() for p in LEGACY.rglob("*") if p.is_file())


def snapshot(base: Path) -> dict[str, str]:
    return {p.relative_to(base).as_posix(): sha256(p) for p in base.rglob("*") if p.is_file()}


class _Legacy(unittest.TestCase):
    """A fresh copy of the 0.47.0 fixture as `workspaces/PROV_LEG` in a temporary folder."""

    def setUp(self) -> None:
        self._cm = workdir()
        self.dir = self._cm.__enter__()
        self.addCleanup(self._cm.__exit__, None, None, None)
        self.base = unpack_legacy_as(self.dir, PID)
        self.new_base = self.dir / "workspaces" / "_own" / "projects" / PID


class TestMigrateDryRun(_Legacy):
    @expected_defect("H29-22")
    def test_dry_run_moves_nothing_and_the_report_lists_every_file_with_its_destination(self) -> None:
        before = snapshot(self.base)
        res = ok("migrate", PID)  # dry run by default (B1); `--dry-run` is the same
        self.assertEqual(res.json.get("moved", 0), 0)
        after = snapshot(self.base)
        self.assertEqual({k: v for k, v in after.items() if k in before}, before)  # nothing moved, nothing edited
        report_md = next(p for p in self.dir.rglob("migration_report.md")).read_text(encoding="utf-8").replace("\\", "/")
        self.assertTrue(list(self.dir.rglob("migration_report.json")))
        self.assertFalse(self.new_base.joinpath("1_sources").exists() and files_under(self.new_base / "1_sources"))
        listed = [name for name in legacy_files() if name not in report_md]
        self.assertEqual(listed, [], "files missing from the report")
        lines = report_md.splitlines()
        for old, new in DESTINATIONS.items():
            self.assertTrue(any(old in line and new in line for line in lines), f"{old} -> {new}")

    @expected_defect("H29-22")
    def test_dry_run_flag_is_the_same_as_the_default(self) -> None:
        before = snapshot(self.base)
        ok("migrate", PID, "--dry-run")
        self.assertEqual({k: v for k, v in snapshot(self.base).items() if k in before}, before)


def graph_nodes(project_id: str) -> dict[str, dict]:
    from sentinel.core.graph import load_graph

    return {str(n["id"]): n for n in load_graph(project_id)["nodes"]}


class TestMigrateApply(_Legacy):
    def migrate(self) -> dict:
        return ok("migrate", PID, "--apply").json

    @expected_defect("H29-23")
    def test_apply_moves_the_workspace_into_the_client_tree_and_keeps_every_file(self) -> None:
        before = snapshot(self.base)
        result = self.migrate()
        self.assertGreater(result["moved"], 0)
        self.assertFalse(self.base.exists() and any(self.base.iterdir()), "the flat folder still holds files")
        self.assertTrue((self.new_base / ".sentinel" / "state" / "state.json").is_file())
        self.assertEqual(load_json(self.new_base / ".sentinel" / "state" / "state.json").get("layout_version"), 2)
        self.assertTrue((self.new_base / ".sentinel" / "cache" / "migration_backup.zip").is_file())
        self.assertTrue((self.new_base / "README.md").is_file())
        # nothing deleted: every byte of the fixture is somewhere in the new tree (rewritten text files aside)
        now = {sha256(p) for p in self.new_base.rglob("*") if p.is_file()}
        sources = {name: digest for name, digest in before.items() if name.startswith("00_raw/") and not name.endswith(".json")}
        self.assertTrue(sources)
        for name, digest in sources.items():
            self.assertIn(digest, now, name)
        for new in DESTINATIONS.values():
            self.assertTrue((self.new_base / new).is_file(), new)
        self.assertEqual([p for p in tree(self.new_base) if re.match(r"^(0\d_|memory\.lancedb|\.series_work)", p)], [])

    @expected_defect("H29-23")
    def test_validate_and_health_say_what_0_47_0_said_and_every_id_resolves(self) -> None:
        self.migrate()
        validate = cli("validate", PID)
        self.assertEqual((validate.code, validate.json["verdict"]), (0, "VALID"), validate.json.get("findings"))
        health = cli("health", PID)
        first = lambda findings: [line.split(". ")[0] for line in findings]  # noqa: E731
        self.assertEqual(health.json["verdict"], EXPECTED["health"]["verdict"])
        self.assertEqual(first(health.json["findings"]), first(EXPECTED["health"]["findings"]))
        nodes = graph_nodes(PID)
        self.assertEqual({k: nodes[k]["type"] for k in EXPECTED["nodes"]}, EXPECTED["nodes"])  # ids never change
        for node_id, node in nodes.items():
            path = Path(str(node["path"]))
            found = path if path.is_absolute() else self.new_base / path
            self.assertTrue(found.exists(), f"{node_id}: {node['path']}")
            self.assertIsNone(re.match(r"^(0\d_|00_raw)", str(node["path"]).replace("\\", "/")), f"{node_id}: {node['path']}")

    @expected_defect("H29-23")
    def test_every_old_source_path_resolves_through_its_alias(self) -> None:
        from sentinel.source_registry import row_for_path

        manifest = load_json(self.base / "00_raw" / "source_manifest.json")
        old = {key: entry["source_id"] for key, entry in manifest["sources"].items() if entry.get("source_id")}
        self.assertTrue(old)
        self.migrate()
        moved = load_json(self.new_base / ".sentinel" / "state" / "source_manifest.json")
        for key, source_id in old.items():
            row = row_for_path(moved, key)
            self.assertIsNotNone(row, key)
            self.assertEqual(row["id"], source_id, key)
        for key in ("workspaces/PROV_LEG/00_raw/request_alta_en.md", "00_raw/request_alta_en.md"):
            self.assertEqual(row_for_path(moved, key)["id"], "F-01", key)

    @expected_defect("H29-23")
    def test_status_is_the_same_before_and_after_apart_from_paths(self) -> None:
        from sentinel.gaps import parse_gap_rows

        legacy_state = load_json(self.base / "state.json")
        rows = [r for r in parse_gap_rows((self.base / "01_discovery" / "gaps.md").read_text(encoding="utf-8")) if r.get("id") != "NONE"]
        self.migrate()
        status = ok("status", PID, "--full").json
        self.assertEqual(status["phase"], legacy_state["phase"])
        self.assertEqual(status["project_language"], legacy_state.get("project_language", status["project_language"]))
        self.assertEqual(status["gap_counts"]["total"], len(rows))
        self.assertEqual(status["gap_counts"]["closed"], len([r for r in rows if str(r["status"]).strip("`").upper() == "CLOSED"]))
        self.assertEqual(status["layout"]["layout_version"], 2)
        self.assertIn("last_event_id", status)

    @expected_defect("H29-23")
    def test_the_second_run_is_a_no_op(self) -> None:
        self.migrate()
        before = snapshot(self.new_base)
        again = self.migrate()
        self.assertEqual(again["moved"], 0)
        self.assertEqual({k: v for k, v in snapshot(self.new_base).items() if not k.startswith((".sentinel/", "2_work/migration_report"))},
                         {k: v for k, v in before.items() if not k.startswith((".sentinel/", "2_work/migration_report"))})

    @expected_defect("H29-23")
    def test_the_old_workspace_is_found_by_its_project_id_afterwards(self) -> None:
        self.migrate()
        self.assertEqual(cli("gaps", PID).code, 0)  # no "run /migrate" any more: the guard sees a v2 workspace
        self.assertNotIn("/migrate", cli("next", PID).out)


class TestMigrateReviewFocus(_Legacy):
    @expected_defect("H29-23")
    def test_old_windows_citation_resolves_through_alias(self) -> None:
        """Review Focus 1: backslashes and other capitals in a citation written long ago reach the same row as the posix form."""
        from sentinel.source_registry import row_for_path

        self.assertEqual(ok("migrate", PID, "--apply").json["moved"] > 0, True)
        moved = load_json(self.new_base / ".sentinel" / "state" / "source_manifest.json")
        posix = row_for_path(moved, "workspaces/PROV_LEG/00_raw/request_alta_en.md")
        self.assertIsNotNone(posix)
        for cited in (r"workspaces\PROV_LEG\00_raw\request_alta_en.md", r"Workspaces\Prov_Leg\00_Raw\Request_Alta_EN.md",
                      "workspaces/prov_leg/00_raw/REQUEST_ALTA_EN.md"):
            row = row_for_path(moved, cited)
            self.assertIsNotNone(row, cited)
            self.assertEqual(row["id"], posix["id"], cited)

    @expected_defect("H29-23")
    @unittest.skipUnless(os.name == "nt", "an open file blocks os.replace on Windows only")
    def test_interrupted_apply_resumes(self) -> None:
        """Review Focus 2: a file the antivirus or OneDrive holds open stops the move; nothing is lost and the next run finishes."""
        clean = self.dir / "clean"
        clean.mkdir()
        unpack_legacy_as(clean, PID)
        expected = None
        old = Path.cwd()
        os.chdir(clean)
        try:
            self.assertEqual(cli("migrate", PID, "--apply").code, 0)
            expected = {k: v for k, v in snapshot(clean / "workspaces" / "_own" / "projects" / PID).items() if not k.startswith(".sentinel/")}
        finally:
            os.chdir(old)
        held = self.base / "07_changes" / "00_client_responses" / "answers_alta_en.md"
        before_bytes = {name: digest for name, digest in snapshot(self.base).items()}
        with open(held, "rb"):  # holds the file open: os.replace on it fails with PermissionError on Windows
            interrupted = cli("migrate", PID, "--apply")
            self.assertNotEqual(interrupted.code, 0, interrupted.out[-300:])
            every_file = {sha256(p) for root in (self.base, self.new_base) if root.exists() for p in root.rglob("*") if p.is_file()}
            for name, digest in before_bytes.items():
                if name.startswith("00_raw/") and not name.endswith(".json"):
                    self.assertIn(digest, every_file, f"{name} lost after the interruption")
        resumed = ok("migrate", PID, "--apply")
        self.assertGreaterEqual(resumed.json["moved"], 1)
        now = {k: v for k, v in snapshot(self.new_base).items() if not k.startswith(".sentinel/")}
        self.assertEqual(now.keys(), expected.keys())
        self.assertEqual(ok("migrate", PID, "--apply").json["moved"], 0)

    @expected_defect("H29-23")
    def test_unregistered_user_files_are_moved_reported_and_registered_by_the_next_sync(self) -> None:
        """Review Focus 3: a loose note in an old context folder is not lost, and says it was never registered."""
        note = self.base / "00_raw" / "02_technology_context" / "nota-suelta.md"
        note.parent.mkdir(parents=True)
        note.write_text("Nota del equipo: el padron de proveedores se actualiza cada noche.\n", encoding="utf-8")
        digest = sha256(note)
        ok("migrate", PID, "--apply")
        target = self.new_base / "1_sources" / "technology" / "nota-suelta.md"
        self.assertEqual(sha256(target), digest)
        report = (self.new_base / "2_work" / "migration_report.md").read_text(encoding="utf-8").replace("\\", "/")
        line = next((ln for ln in report.splitlines() if "nota-suelta.md" in ln), "")
        self.assertIn("not registered", line.lower())
        self.assertIn("1_sources/technology/nota-suelta.md", line)
        rows = ok("sources", PID).json["registry"]
        self.assertFalse([r for r in rows if any(str(p).replace("\\", "/").endswith("nota-suelta.md") for p in r.get("paths", []))])
        ok("sync", PID)
        rows = ok("sources", PID).json["registry"]
        found = [r for r in rows if any(str(p).replace("\\", "/").endswith("1_sources/technology/nota-suelta.md") for p in r.get("paths", []))]
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["kind"], found[0]["authority"]), ("technology", "tech_lead"))


class TestLegacyGuard(_Legacy):
    """H29-24: only `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next` run on a workspace that is not migrated (B10)."""

    @expected_defect("H29-24")
    def test_other_commands_stop_with_exit_3_and_say_migrate(self) -> None:
        for command in ("gaps", "sources", "brief", "validate", "health", "maturity"):
            res = cli(command, PID)
            self.assertEqual(res.code, 3, command)
            self.assertIn("/migrate", res.err, command)
            self.assertIn("0.5x layout", res.err, command)

    @expected_defect("H29-24")
    def test_status_and_next_return_only_the_legacy_notice_and_the_migrate_step(self) -> None:
        status = cli("status", PID)
        self.assertEqual(status.code, 0, status.err[-300:])
        self.assertIn("/migrate", status.out)
        self.assertNotIn("gap_counts", status.out)  # no artifact was read
        step = cli("next", PID)
        self.assertEqual(step.code, 0, step.err[-300:])
        self.assertIn("/migrate", step.out)
        self.assertNotIn("gap_counts", step.out)
        self.assertEqual(sorted(p.name for p in self.base.iterdir() if p.is_dir() and re.match(r"^\d\d_", p.name)),
                         sorted(p.name for p in LEGACY.iterdir() if p.is_dir() and re.match(r"^\d\d_", p.name)))  # nothing moved


if __name__ == "__main__":
    unittest.main()
