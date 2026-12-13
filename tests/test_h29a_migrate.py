"""H29a R-a (0.55.0): `/migrate` moves a 0.5x workspace to the new layout once, and nothing is lost (spec section 9).

The input is `tests/fixtures/h28_2d/legacy_047/` (a real 0.47.0 workspace: project with backlog and one change, CHG-002),
copied to `workspaces/PROV_LEG` of a temporary folder; the fixture is never edited. `/migrate PROJECT` is a dry run (B1);
`--apply` moves. Destinations are literal v2 paths: they are the specification, not a call to `core/layout.py`.

- the dry run writes only the report and lists every file of the fixture with its destination;
- the real run: ids resolve, every old source path resolves through its alias (`source_registry.row_for_path`),
  `/validate` VALID, `/health` as 0.47.0 said, `/status` as the legacy state said, second run a no-op;
- Review Focus 1-3: an old Windows citation, an interrupted apply, and the user's files that were never registered;
- the user's own files (`--client COMPRAS`): a name collision, an unknown file, a harvest, a cross, agent payloads.

The class-level builds (`SharedBuild`) run one `/migrate --apply` per class and the tests only read what it left, so the
module stays in the fast tier.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.guide_paths import ROOT
from tests.h29a_support import (
    LEGACY, JsonBackend, SharedBuild, cli, drop, files_under, load_json, make_docx, ok, row_hash, sha256, tree,
    unpack_legacy_as, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

PID = "PROV_LEG"
EXPECTED = json.loads((ROOT / "tests" / "fixtures" / "h28_2d" / "expected.json").read_text(encoding="utf-8"))
CHANGE = EXPECTED["printed_ids"]["change"]  # CHG-002
REPORT_FILES = (".sentinel/state/migration_report.json", "2_work/migration_report.md")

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


# R-b (0.56.0): the same --apply moves the stories of an open change into its change folder (layout 3)
OPEN_CHANGE_STORIES = {"3_deliverables/backlog/US-003.md": "4_changes/CHG-002/3_deliverables/backlog/US-003.md"}


def legacy_files() -> list[str]:
    return sorted(p.relative_to(LEGACY).as_posix() for p in LEGACY.rglob("*") if p.is_file())


def snapshot(base: Path) -> dict[str, str]:
    return {p.relative_to(base).as_posix(): sha256(p) for p in base.rglob("*") if p.is_file()}


def new_base_in(folder: Path, client: str = "_own") -> Path:
    return folder / "workspaces" / client / "projects" / PID


def graph_nodes(project_id: str) -> dict[str, dict]:
    from sentinel.core.graph import load_graph

    return {str(n["id"]): n for n in load_graph(project_id)["nodes"]}


def report_line(base: Path, name: str) -> str:
    report = (base / "2_work" / "migration_report.md").read_text(encoding="utf-8").replace("\\", "/")
    return next((ln for ln in report.splitlines() if name in ln), "")


class _Legacy(unittest.TestCase):
    """A fresh copy of the 0.47.0 fixture as `workspaces/PROV_LEG` in a temporary folder (tests that change it)."""

    def setUp(self) -> None:
        self._cm = workdir()
        self.dir = self._cm.__enter__()
        self.addCleanup(self._cm.__exit__, None, None, None)
        self.base = unpack_legacy_as(self.dir, PID)
        self.new_base = new_base_in(self.dir)


class TestMigrateDryRun(SharedBuild):
    """`/migrate PROJECT` (the default) and `--dry-run`: the report and nothing else."""

    @classmethod
    def build(cls) -> None:
        cls.base = unpack_legacy_as(Path.cwd(), PID)
        cls.before = snapshot(cls.base)
        cls.result = ok("migrate", PID).json
        cls.after = snapshot(cls.base)
        cls.flagged = ok("migrate", PID, "--dry-run").json
        cls.after_flag = snapshot(cls.base)

    def test_dry_run_moves_nothing_and_the_report_lists_every_file_with_its_destination(self) -> None:
        folder = self.shared()
        self.assertEqual(self.result.get("moved", 0), 0)
        self.assertEqual({k: v for k, v in self.after.items() if k in self.before}, self.before)  # nothing moved or edited
        report_md = (self.base / "2_work" / "migration_report.md").read_text(encoding="utf-8").replace("\\", "/")
        self.assertTrue((self.base / ".sentinel" / "state" / "migration_report.json").is_file())
        new_base = new_base_in(folder)
        self.assertFalse(new_base.joinpath("1_sources").exists() and files_under(new_base / "1_sources"))
        self.assertEqual([name for name in legacy_files() if name not in report_md], [], "files missing from the report")
        lines = report_md.splitlines()
        for old, new in DESTINATIONS.items():
            self.assertTrue(any(old in line and new in line for line in lines), f"{old} -> {new}")

    def test_flat_dry_run_writes_only_the_report(self) -> None:
        self.shared()
        written = sorted(set(self.after) - set(self.before))
        self.assertEqual([name for name in written if name not in REPORT_FILES and name != ".sentinel/cache/lock"], [])
        self.assertTrue(set(REPORT_FILES) <= set(self.after))
        self.assertFalse((self.base / ".sentinel" / "state" / "migration_journal.json").exists())  # a dry run has no journal
        self.assertGreater(self.result["moves"], 0)
        self.assertEqual(self.result["conflicts"], [])

    def test_dry_run_flag_is_the_same_as_the_default(self) -> None:
        self.shared()
        self.assertEqual({k: v for k, v in self.after_flag.items() if k in self.before}, self.before)
        self.assertEqual({k: v for k, v in self.flagged.items() if k != "report"}, {k: v for k, v in self.result.items() if k != "report"})


class TestMigrateApply(SharedBuild):
    """One `--apply` of the fixture; everything the tests compare is read in the build, before any later command."""

    @classmethod
    def build(cls) -> None:
        from sentinel.gaps import parse_gap_rows
        from sentinel.source_registry import row_for_path

        folder = Path.cwd()
        base = unpack_legacy_as(folder, PID)
        cls.base, cls.new_base = base, new_base_in(folder)
        cls.before = snapshot(base)
        cls.legacy_manifest = load_json(base / "00_raw" / "source_manifest.json")
        cls.legacy_state = load_json(base / "state.json")
        cls.gap_rows = [r for r in parse_gap_rows((base / "01_discovery" / "gaps.md").read_text(encoding="utf-8")) if r.get("id") != "NONE"]
        cls.result = ok("migrate", PID, "--apply").json
        cls.flat_left = sorted(p.relative_to(base).as_posix() for p in base.rglob("*")) if base.exists() else []
        cls.after = snapshot(cls.new_base)
        cls.state = load_json(cls.new_base / ".sentinel" / "state" / "state.json")
        cls.manifest = load_json(cls.new_base / ".sentinel" / "state" / "source_manifest.json")
        cls.alias_of = row_for_path
        cls.again = ok("migrate", PID, "--apply").json  # the second run
        cls.after_again = snapshot(cls.new_base)
        cls.validate = cli("validate", PID)
        cls.health = cli("health", PID)
        cls.nodes = graph_nodes(PID)
        cls.status = ok("status", PID, "--full").json
        cls.gaps = cli("gaps", PID)  # last: it regenerates the gaps
        cls.next = cli("next", PID)

    def test_apply_moves_the_workspace_into_the_client_tree_and_keeps_every_file(self) -> None:
        self.shared()
        self.assertGreater(self.result["moved"], 0)
        self.assertEqual(self.flat_left, [], "the flat folder still holds files")
        self.assertEqual(self.state.get("layout_version"), 3)  # R-b: the same --apply ends at layout 3
        self.assertIn(".sentinel/cache/migration_backup.zip", self.after)
        now = set(self.after.values())  # nothing deleted: every source byte is somewhere in the new tree
        sources = {name: digest for name, digest in self.before.items() if name.startswith("00_raw/") and not name.endswith(".json")}
        self.assertTrue(sources)
        for name, digest in sources.items():
            self.assertIn(digest, now, name)
        for new in DESTINATIONS.values():
            new = OPEN_CHANGE_STORIES.get(new, new)
            self.assertIn(new, self.after, new)
        self.assertEqual([p for p in tree(self.new_base) if re.match(r"^(0\d_|memory\.lancedb|\.series_work)", p)], [])
        self.assertNotIn(".sentinel/state/migration_journal.json", self.after)  # the journal goes once the run ends
        self.assertTrue(set(REPORT_FILES) <= set(self.after))

    def test_runtime_leftovers_are_not_migrated(self) -> None:
        """Critical 1 (review): the 0.5x lock and an orphan temp file are Sentinel's runtime files. They are not a
        conflict and are not moved; they are removed and kept in the backup zip."""
        import zipfile

        self.shared()
        for rel in (".sentinel/lock", "01_discovery/.gaps.md.k3j2x9.tmp"):
            self.assertIn(rel, self.result["runtime_files"])
        self.assertEqual([k for k in self.after if k == ".sentinel/lock" or k.endswith(".tmp")], [])
        with zipfile.ZipFile(self.new_base / ".sentinel" / "cache" / "migration_backup.zip") as archive:
            names = set(archive.namelist())
        self.assertTrue({".sentinel/lock", "01_discovery/.gaps.md.k3j2x9.tmp"} <= names)
        self.assertIn(".tmp", report_line(self.new_base, ".gaps.md.k3j2x9.tmp"))

    def test_validate_and_health_say_what_0_47_0_said_and_every_id_resolves(self) -> None:
        self.shared()
        self.assertEqual((self.validate.code, self.validate.json["verdict"]), (0, "VALID"), self.validate.json.get("findings"))
        first = lambda findings: [line.split(". ")[0] for line in findings]  # noqa: E731
        self.assertEqual(self.health.json["verdict"], EXPECTED["health"]["verdict"])
        self.assertEqual(first(self.health.json["findings"]), first(EXPECTED["health"]["findings"]))
        self.assertEqual({k: self.nodes[k]["type"] for k in EXPECTED["nodes"]}, EXPECTED["nodes"])  # ids never change
        for node_id, node in self.nodes.items():
            path = Path(str(node["path"]))
            found = path if path.is_absolute() else self.new_base / path
            self.assertTrue(found.exists(), f"{node_id}: {node['path']}")
            self.assertIsNone(re.match(r"^(0\d_|00_raw)", str(node["path"]).replace("\\", "/")), f"{node_id}: {node['path']}")

    def test_every_old_source_path_resolves_through_its_alias(self) -> None:
        self.shared()
        old = {key: entry["source_id"] for key, entry in self.legacy_manifest["sources"].items() if entry.get("source_id")}
        self.assertTrue(old)
        for key, source_id in old.items():
            key = key.replace("ALTA_PROV", PID)  # the fixture's project id, renamed by unpack_legacy_as
            row = type(self).alias_of(self.manifest, key)
            self.assertIsNotNone(row, key)
            self.assertEqual(row["id"], source_id, key)
        for key in ("workspaces/PROV_LEG/00_raw/request_alta_en.md", "00_raw/request_alta_en.md"):
            self.assertEqual(type(self).alias_of(self.manifest, key)["id"], "F-01", key)

    def test_old_windows_citation_resolves_through_alias(self) -> None:
        """Review Focus 1: backslashes and other capitals in a citation written long ago reach the same row as the posix form."""
        self.shared()
        posix = type(self).alias_of(self.manifest, "workspaces/PROV_LEG/00_raw/request_alta_en.md")
        self.assertIsNotNone(posix)
        for cited in (r"workspaces\PROV_LEG\00_raw\request_alta_en.md", r"Workspaces\Prov_Leg\00_Raw\Request_Alta_EN.md",
                      "workspaces/prov_leg/00_raw/REQUEST_ALTA_EN.md"):
            row = type(self).alias_of(self.manifest, cited)
            self.assertIsNotNone(row, cited)
            self.assertEqual(row["id"], posix["id"], cited)

    def test_rows_point_at_the_new_tree_and_keep_role_and_authority(self) -> None:
        """Spec §9: the file in the new tree is the row's path, `copies` is empty, the 0.5x kind becomes a v2 kind; the
        role the 0.5x folder implied stays (addendum 6) and the outside original gets an `outside_origin` record."""
        self.shared()
        rows = {row["id"]: row for row in self.manifest["registry"]}
        legacy = {row["id"]: row for row in self.legacy_manifest["registry"]}
        from sentinel.core import layout

        for row_id, row in rows.items():
            self.assertTrue(str(row["paths"][0]).startswith(f"workspaces/_own/projects/{PID}/"), row_id)
            self.assertTrue((Path(self._folder) / row["paths"][0]).is_file(), row_id)
            self.assertEqual(row.get("copies") or [], [], row_id)
            self.assertIn(row["kind"], layout.kinds(), row_id)
            self.assertEqual((row.get("authority"), row.get("role")), (legacy[row_id].get("authority"), legacy[row_id].get("role")), row_id)
        self.assertEqual(rows["F-05"]["role"], "pedido")
        self.assertEqual(rows["F-05"]["paths"][0], f"workspaces/_own/projects/{PID}/4_changes/CHG-002/1_sources/request/change_modify_request_en.md")
        origin = self.manifest["sources"]["input/change_modify_request_en.md"]
        self.assertEqual((origin["status"], origin["source_id"]), ("outside_origin", "F-05"))

    def test_every_json_file_still_parses(self) -> None:
        """E2 (round 2): step 5 rewrites JSON on its decoded strings. The text rewrite turned the nested-escaped
        `"04_backlog/\\"` of a context pack into `"3_deliverables/backlog/"` + a stray quote: invalid JSON."""
        self.shared()
        broken = []
        for path in self.new_base.rglob("*.json"):
            try:
                json.loads(path.read_text(encoding="utf-8"))
            except ValueError as exc:
                broken.append(f"{path.relative_to(self.new_base).as_posix()}: {exc}")
        self.assertEqual(broken, [])

    def test_derived_source_fingerprints_follow_the_move(self) -> None:
        """Addendum 5: the fingerprints of /specs and /backlog are keyed by the v2 paths and name files that exist."""
        self.shared()
        recorded = self.state["derived_source_fingerprints"]
        self.assertEqual(set(recorded), {"specs", "backlog"})
        for derived, files in recorded.items():
            for rel in files:
                self.assertIsNone(re.match(r"^0\d_", rel), f"{derived}: {rel}")
                self.assertTrue((self.new_base / rel).is_file(), f"{derived}: {rel}")

    def test_status_is_the_same_before_and_after_apart_from_paths(self) -> None:
        self.shared()
        self.assertEqual(self.status["phase"], self.legacy_state["phase"])
        self.assertEqual(self.status["project_language"], self.legacy_state.get("project_language", self.status["project_language"]))
        self.assertEqual(self.status["gap_counts"]["total"], len(self.gap_rows))
        closed = [r for r in self.gap_rows if str(r["status"]).strip("`").upper() == "CLOSED"]
        self.assertEqual(self.status["gap_counts"]["closed"], len(closed))
        self.assertIn("last_event_id", self.status)

    def test_second_apply_is_noop(self) -> None:
        self.shared()
        self.assertEqual((self.again["moved"], self.again.get("already_v2")), (0, True))
        skip = (".sentinel/", "2_work/migration_report")
        self.assertEqual({k: v for k, v in self.after_again.items() if not k.startswith(skip)},
                         {k: v for k, v in self.after.items() if not k.startswith(skip)})

    def test_the_old_workspace_is_found_by_its_project_id_afterwards(self) -> None:
        self.shared()
        self.assertEqual(self.gaps.code, 0, self.gaps.err[-300:])  # no "run /migrate" any more: the guard sees a v2 workspace
        self.assertNotIn("/migrate", self.next.out)


class TestMigrateIndexes(SharedBuild):
    """Ruling R37: step 6 calls the index hook; once Task 13b is merged it writes README.md and /status reports the layout."""

    @classmethod
    def build(cls) -> None:
        unpack_legacy_as(Path.cwd(), PID)
        ok("migrate", PID, "--apply")
        cls.status = ok("status", PID, "--full").json

    def test_readme_and_status_layout_after_apply(self) -> None:
        folder = self.shared()
        self.assertTrue((new_base_in(folder) / "README.md").is_file())
        self.assertEqual(self.status["layout"]["layout_version"], 3)


IGNORED = ("confidential", "draft", "docx_design", "docx_baseline", "docx_change")


def _ignored(git: str, repo: Path, path: Path) -> bool:
    return subprocess.run([git, "check-ignore", "-q", path.relative_to(repo).as_posix()], cwd=repo).returncode == 0


def write_series(base: Path, sha: str, change: str | None = None) -> None:
    """A confirmed 0.5x release series (proposal, partition, map, assessment) recording the brief hash `sha`. The map
    is written with indent 4 and no trailing newline, to check that a followed hash keeps the file's form."""
    folder = f"02_requirements/{change}/series" if change else "02_requirements/series"
    assessment = f"01_discovery/{change}/split_assessment.json" if change else "01_discovery/split_assessment.json"
    proposal = "a" * 64
    drop(base, f"{folder}/proposal.json", json.dumps({"brief_sha256": sha, "proposal_sha256": proposal}, indent=2) + "\n")
    drop(base, f"{folder}/partition.json", json.dumps({"status": "confirmed", "brief_sha256": sha, "proposal_sha256": proposal,
                                                      "releases": ["r1", "r2"], "confirmed_by": {"ba": "Ana", "technical_team": "Equipo"}},
                                                     indent=2) + "\n")
    drop(base, f"{folder}/series_map.json", json.dumps({"proposal_sha256": proposal, "brief_sha256": sha, "releases": {}}, indent=4))
    drop(base, assessment, json.dumps({"brief_sha256": sha, "recommendation": "split"}, indent=2) + "\n")
    drop(base, f"{folder}/series_report.json", json.dumps({"status": "compiled", "brief_sha256": sha, "releases": ["r1", "r2"]}, indent=2) + "\n")


class TestMigrateSeries(SharedBuild):
    """R41 (re-review 2): a confirmed series records the hash of the brief that step 5 rewrites. After the migration the
    stored hash is the one the series code computes (no false "the brief changed" gate on /split --move or --confirm)."""

    @classmethod
    def build(cls) -> None:
        import sentinel.migrate as migrate
        from sentinel.split import brief_hash

        folder = Path.cwd()
        probe = folder / "probe"  # the change brief's hash as the series code renders it, before the rewrite of step 5
        probe.mkdir()
        os.chdir(probe)
        old_env = os.environ.get("SENTINEL_TESTING")
        try:
            write_series(unpack_legacy_as(probe, PID), "0" * 64, CHANGE)
            os.environ["SENTINEL_TESTING"], migrate.FAIL_AFTER_REWRITES = "1", 0
            cli("migrate", PID, "--apply")
            journal = load_json(new_base_in(probe) / ".sentinel" / "state" / "migration_journal.json")
            cls.change_before = journal["series_before"][CHANGE]
        finally:
            migrate.FAIL_AFTER_REWRITES = None
            if old_env is None:
                os.environ.pop("SENTINEL_TESTING", None)
            else:
                os.environ["SENTINEL_TESTING"] = old_env
            os.chdir(folder)
        base = unpack_legacy_as(folder, PID)
        cls.project_before = brief_hash(base / "02_requirements" / "project-brief.md")
        write_series(base, cls.project_before)
        write_series(base, cls.change_before, CHANGE)
        specs = drop(base, f"03_specs/{CHANGE}/r1/specs.md",  # a release's specs that cite a 0.5x path: step 5 rewrites them
                     f"# Specs r1\n\nFrom `workspaces/{PID}/02_requirements/{CHANGE}/project-brief.md`.\n")
        cls.specs_before = hashlib.sha256(specs.read_bytes()).hexdigest()
        state_file = base / "state.json"
        state = load_json(state_file)
        state["changes"][CHANGE]["backlog_releases"] = {"r1": {"specs_sha256": cls.specs_before, "stories": []}}
        state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")  # injects: a release backlog record the 0.47 fixture lacks
        ok("migrate", PID, "--apply")
        cls.new_base = new_base_in(folder)
        from sentinel.series_scope import series_scope

        cls.maps = {change: (cls.new_base / ".sentinel" / "state" / ("changes/" + change + "/" if change else "") / "series"
                             / "series_map.json").read_text(encoding="utf-8") for change in (None, CHANGE)}
        cls.scope_now = {None: series_scope(PID).brief_sha256, CHANGE: series_scope(PID, CHANGE).brief_sha256}
        cls.validate_change = cli("validate", PID, "--change", CHANGE)
        cls.health = cli("health", PID)

    def stored(self, key: str, change: str | None) -> dict:
        folder = self.new_base / ".sentinel" / "state" / ("changes/" + change + "/" if change else "") / "series"
        return load_json(folder / {"series_proposal": "proposal.json", "series_partition": "partition.json",
                                   "series_map": "series_map.json", "series_report": "series_report.json", "split_assessment_json": "split_assessment.json"}[key])

    def test_series_brief_hash_follows_the_rewritten_brief(self) -> None:
        self.shared()
        self.assertNotEqual(self.scope_now[CHANGE], self.change_before)  # step 5 did change the change brief
        for change in (None, CHANGE):
            for key in ("series_proposal", "series_partition", "series_map", "series_report", "split_assessment_json"):
                self.assertEqual(self.stored(key, change)["brief_sha256"], self.scope_now[change], f"{change} {key}")

    def test_release_specs_hash_follows_the_rewritten_specs(self) -> None:
        """R41: `backlog_releases.<r>.specs_sha256` (raw sha256 of the release's specs) follows the rewrite, so the
        release's stories do not read as derived from old specs."""
        self.shared()
        specs = self.new_base / "4_changes" / CHANGE / "3_deliverables" / "releases" / "R1" / "specs" / "specs.md"
        now = hashlib.sha256(specs.read_bytes()).hexdigest()
        self.assertNotEqual(now, self.specs_before)
        state = load_json(self.new_base / ".sentinel" / "state" / "state.json")
        self.assertEqual(state["changes"][CHANGE]["backlog_releases"]["r1"]["specs_sha256"], now)

    def test_no_stale_series_gate_after_migration(self) -> None:
        self.shared()
        said = self.validate_change.out + self.validate_change.err + self.health.out
        self.assertNotIn("is stale", said)
        self.assertNotIn("brief changed since", said)

    def test_a_followed_hash_keeps_the_file_form(self) -> None:
        """Item 2 (re-review 2): the map was indent 4 with no trailing newline; only the hash value changed."""
        self.shared()
        for change in (None, CHANGE):
            text = self.maps[change]  # read right after /migrate, before any command rewrites the map
            self.assertEqual(text.replace("\r\n", "\n"), json.dumps(json.loads(text), indent=4))  # drop() wrote it in text mode
            self.assertEqual(list(json.loads(text)), ["proposal_sha256", "brief_sha256", "releases"])


class TestMigrateUserFiles(SharedBuild):
    """The user's own files in a 0.5x workspace, migrated into the client COMPRAS: nothing is lost, everything is said."""

    NOTE = "Nota del equipo: el padron de proveedores se actualiza cada noche.\n"

    @classmethod
    def build(cls) -> None:
        folder = Path.cwd()
        base = unpack_legacy_as(folder, PID)
        cls.files = {
            "note": drop(base, "00_raw/02_technology_context/nota-suelta.md", cls.NOTE),
            "sad_tech": drop(base, "00_raw/02_technology_context/sad.md", "SAD - vista tecnica del padron de proveedores.\n"),
            "sad_base": drop(base, "00_raw/06_baseline/sad.md", "SAD - linea de base del alta de proveedores.\n"),
            "unknown": drop(base, "notas-viejas.txt", "Pendientes de la reunion con Compras.\n"),
            "harvest": drop(base, "00_raw/02_technology_context/harvest/harvest_alta.md", "# Harvest del alta\n"),
            "cross": drop(base, "01_discovery/crosses/submitted/cross_alta.md", "# Cruce brief vs tecnico\n"),
            "cross_record": drop(base, "01_discovery/crosses/brief_vs_tech.json", "{}\n"),
            "payload": drop(base, "04_backlog/refinements/refinement_alta_en.json", "{}\n"),
        }
        cls.files["confidential"] = drop(base, "00_raw/confidential/secreto.md", "Contrato con el proveedor (confidencial).\n")
        cls.files["draft"] = drop(base, "01_discovery/borrador-privado.md", "Borrador privado del BA.\n")
        for name, rel in (("docx_design", "00_raw/03_design_context/mock.docx"), ("docx_baseline", "00_raw/06_baseline/plano.docx"),
                          ("docx_change", "00_raw/09_request/anexo.docx")):  # originals hidden by a glob rule (I1, re-review)
            cls.files[name] = make_docx(base / rel, [f"Documento {name} del alta de proveedores."])
        cls.files["user_tmp"] = drop(base, "02_requirements/.mynotes.tmp", "Notas del BA.\n")  # N1: the user's, not Sentinel's
        cls.files["user_partial"] = drop(base, "05_quality/export.partial", "Export a medias del BA.\n")
        cls.files["prior_plan"] = drop(base, "00_raw/07_prior_plan/prd_r1.md", base / "03_specs" / "prd.md")  # E1: same bytes as the PRD
        cls.files["spaced"] = drop(base, "07_changes/03_domain_updates/Proveedores \u2014 Alta.md", "Alta de proveedores: formulario y validaciones.\n")
        citation = f"workspaces/{PID}/07_changes/03_domain_updates/Proveedores \u2014 Alta.md"  # E2: cited escaped (ensure_ascii) in a state JSON
        cls.files["citations"] = drop(base, "01_discovery/crosses/citas.json", json.dumps(
            {"source": citation, "relative": "07_changes/03_domain_updates/Proveedores \u2014 Alta.md", "note": f"ver {citation} y el PRD"}, indent=2))
        with (base / ".gitignore").open("a", encoding="utf-8") as handle:  # the user's own rules for legacy folders
            handle.write("00_raw/confidential/\n/01_discovery/borrador-privado.md\n00_raw/**/*.docx\n")
        cls.git = shutil.which("git")
        if cls.git:
            subprocess.run([cls.git, "init", "-q"], cwd=folder, check=True)
            cls.ignored_before = {name: _ignored(cls.git, folder, cls.files[name]) for name in IGNORED}
        cls.digests = {name: sha256(path) for name, path in cls.files.items()}
        manifest_file = base / "00_raw" / "source_manifest.json"  # a baseline copy registered by 0.5x without a role
        manifest = load_json(manifest_file)
        row = json.loads(json.dumps(next(r for r in manifest["registry"] if r["id"] == "F-03")))
        row.update(id="F-10", kind="baseline", authority="tech_lead", role=None, paths=["input/sad_base.md"],
                   copies=[f"workspaces/{PID}/00_raw/06_baseline/sad.md"], hash=cls.digests["sad_base"])
        manifest["registry"].append(row)
        template = json.loads(json.dumps(row))
        for row_id, kind, role, name in (("F-11", "domain_update", None, "spaced"), ("F-12", "prior_plan", "plan_previo", "prior_plan"),
                                         ("F-13", "client_requirement", "pedido", "docx_change")):
            extra = json.loads(json.dumps(template))
            rel = cls.files[name].relative_to(base).as_posix()
            extra.update(id=row_id, kind=kind, authority="tech_lead" if row_id == "F-11" else "client_document", role=role, paths=[f"input/{cls.files[name].name}"],
                         copies=[f"workspaces/{PID}/{rel}"], hash=row_hash(cls.files[name]))
            manifest["registry"].append(extra)
        manifest_file.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        state_file = base / "state.json"  # the change lists its new source, so the anexo belongs to CHG-002
        state = load_json(state_file)
        state["changes"]["CHG-002"]["sources"].append("F-13")
        state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")  # injects: a 0.5x state whose change lists the new source F-13 (the fixture predates it)
        cls.result = ok("migrate", PID, "--client", "COMPRAS", "--apply").json
        cls.new_base = new_base_in(folder, "COMPRAS")
        cls.manifest = load_json(cls.new_base / ".sentinel" / "state" / "source_manifest.json")
        cls.health = cli("health", PID).json
        cls.rows_before_sync = ok("sources", PID).json["registry"]
        moves = {m["old"]: m["new"] for m in load_json(cls.new_base / ".sentinel" / "state" / "migration_report.json")["moves"]}
        cls.landed = {name: cls.new_base / moves[cls.files[name].relative_to(base).as_posix()]
                      for name in (*IGNORED, "prior_plan", "spaced", "citations", "user_tmp", "user_partial")}
        if cls.git:
            cls.ignored_after = {name: _ignored(cls.git, folder, cls.landed[name]) for name in IGNORED}
            cls.gaps_ignored = _ignored(cls.git, folder, cls.new_base / "2_work" / "gaps.md")
        ok("sync", PID)
        cls.rows_after_sync = ok("sources", PID).json["registry"]

    def test_migrate_with_client(self) -> None:
        folder = self.shared()
        self.assertEqual(self.result["client"], "COMPRAS")
        self.assertEqual(self.result["workspace"], f"workspaces/COMPRAS/projects/{PID}")
        marker = load_json(folder / "workspaces" / "COMPRAS" / ".sentinel" / "state" / "client.json")
        self.assertEqual(marker["client"], "COMPRAS")
        self.assertFalse((folder / "workspaces" / "_own" / "projects" / PID).exists())
        self.assertFalse((folder / "workspaces" / PID).exists() and any((folder / "workspaces" / PID).rglob("*")))
        rows = {row["id"]: row for row in self.manifest["registry"]}
        self.assertTrue(rows["F-01"]["paths"][0].startswith(f"workspaces/COMPRAS/projects/{PID}/1_sources/request/"))

    def test_unregistered_user_file_moved_and_listed(self) -> None:
        """Review Focus 3: a loose note in an old context folder is not lost, and says it was never registered."""
        self.shared()
        target = self.new_base / "1_sources" / "technology" / "nota-suelta.md"
        self.assertEqual(sha256(target), self.digests["note"])
        self.assertIn("1_sources/technology/nota-suelta.md", self.result["not_registered"])
        line = report_line(self.new_base, "nota-suelta.md")
        self.assertIn("not registered", line.lower())
        self.assertIn("1_sources/technology/nota-suelta.md", line)
        tail = "1_sources/technology/nota-suelta.md"
        has = lambda rows: [r for r in rows if any(str(p).replace("\\", "/").endswith(tail) for p in r.get("paths", []))]  # noqa: E731
        self.assertEqual(has(self.rows_before_sync), [])
        found = has(self.rows_after_sync)  # the next /sync registers it
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["kind"], found[0]["authority"]), ("technology", "tech_lead"))

    def test_legacy_name_collision_gets_suffix(self) -> None:
        """B2: `06_baseline/sad.md` and `02_technology_context/sad.md` share one v2 place; the second takes `-2`, its old
        path stays an alias of its row, and the row keeps the baseline role its 0.5x folder implied (addendum 6)."""
        from sentinel.source_registry import row_for_path

        self.shared()
        technology = self.new_base / "1_sources" / "technology"
        self.assertEqual(sha256(technology / "sad.md"), self.digests["sad_tech"])
        self.assertEqual(sha256(technology / "sad-2.md"), self.digests["sad_base"])
        line = report_line(self.new_base, "00_raw/06_baseline/sad.md")
        self.assertIn("1_sources/technology/sad-2.md", line)
        self.assertIn("00_raw/02_technology_context/sad.md", line)  # it says which file it collided with
        row = row_for_path(self.manifest, f"workspaces/{PID}/00_raw/06_baseline/sad.md")
        self.assertEqual(row["id"], "F-10")
        self.assertEqual(row["paths"][0], f"workspaces/COMPRAS/projects/{PID}/1_sources/technology/sad-2.md")
        self.assertEqual((row["kind"], row["role"], row["authority"]), ("technology", "linea_de_base", "tech_lead"))

    def test_user_ignore_rules_for_legacy_folders_still_hide_their_files(self) -> None:
        """I1 (review): a user line of the workspace .gitignore that names a 0.5x folder is kept and written again in
        its v2 form, so a file it hid is still ignored after the move (`git check-ignore` in a scratch repo); the report
        says which lines were rewritten."""
        self.shared()
        if not self.git:
            self.skipTest("git is not installed")
        self.assertEqual(self.ignored_before, dict.fromkeys(IGNORED, True))
        for name in IGNORED:
            self.assertEqual(sha256(self.landed[name]), self.digests[name], name)
        self.assertEqual(self.ignored_after, dict.fromkeys(IGNORED, True))
        self.assertFalse(self.gaps_ignored)  # the new rules hide only what the old ones hid
        text = (self.new_base / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("00_raw/confidential/\n", text)  # the user's line is kept as written
        notes = [note for note in self.result["notes"] if "00_raw/confidential/" in note or "borrador-privado" in note]
        self.assertEqual(len(notes), 2, self.result["notes"])
        self.assertIn("00_raw/**/*.docx\n", text)
        self.assertIn("2_work/", notes[0] + notes[1])
        self.assertIn("00_raw/confidential/", report_line(self.new_base, "`00_raw/confidential/`"))

    def test_glob_ignore_rule_covers_every_kind_and_change(self) -> None:
        """I1, glob lines (re-review): `00_raw/**/*.docx` hid originals that now sit in three different v2 folders
        (design, technology, a change's request); each is still ignored, through one line per v2 target."""
        self.shared()
        if not self.git:
            self.skipTest("git is not installed")
        self.assertEqual(self.landed["docx_design"].relative_to(self.new_base).as_posix(), "1_sources/design/mock.docx")
        self.assertEqual(self.landed["docx_baseline"].relative_to(self.new_base).as_posix(), "1_sources/technology/plano.docx")
        self.assertEqual(self.landed["docx_change"].relative_to(self.new_base).as_posix(),
                         "4_changes/CHG-002/1_sources/request/anexo.docx")
        for name in ("docx_design", "docx_baseline", "docx_change"):
            self.assertTrue(self.ignored_before[name] and self.ignored_after[name], name)
        lines = (self.new_base / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("1_sources/**/*.docx", lines)
        self.assertIn("4_changes/*/1_sources/**/*.docx", lines)
        self.assertEqual(lines.count("1_sources/**/*.docx"), 1)

    def test_a_source_with_the_bytes_of_a_rewritten_file_keeps_its_hash(self) -> None:
        """E1 (re-review): the prior plan is byte-identical to the PRD that step 5 rewrites; only the PRD's own recorded
        hashes follow the rewrite. The source row keeps the hash of its file, and /health sees no new version."""
        self.shared()
        rows = {row["id"]: row for row in self.manifest["registry"]}
        self.assertEqual(rows["F-12"]["hash"], row_hash(self.landed["prior_plan"]))
        said = json.dumps(self.health)
        self.assertNotIn("candidate new version", said)
        self.assertNotIn("prd_r1.md", said)
        self.assertNotEqual(row_hash(self.landed["prior_plan"]), row_hash(self.new_base / "3_deliverables" / "prd" / "prd.md"))

    def test_escaped_citation_to_a_non_ascii_source_is_rewritten(self) -> None:
        """E2 (re-review): a state JSON written with ensure_ascii cites `Proveedores — Alta.md` as `\\u2014`; the decoded
        string is rewritten whole (the row decides the folder) and the file stays ASCII-escaped."""
        self.shared()
        landed = self.landed["spaced"].relative_to(self.new_base).as_posix()
        self.assertEqual(landed, "1_sources/technology/Proveedores \u2014 Alta.md")  # the row decides, not the name
        raw = self.landed["citations"].read_text(encoding="utf-8")
        self.assertTrue(raw.isascii(), raw)
        data = json.loads(raw)
        full = f"workspaces/COMPRAS/projects/{PID}/{landed}"
        self.assertEqual(data["source"], full)
        self.assertEqual(data["relative"], landed)
        self.assertEqual(data["note"], f"ver {full} y el PRD")
        self.assertTrue((Path(self._folder) / data["source"]).is_file())
        self.assertFalse([value for value in self.result["unmapped_strings"] if "Proveedores" in value])

    def test_user_files_shaped_like_temp_files_are_migrated(self) -> None:
        """N1 (re-review): only the temp shapes Sentinel writes are runtime files; a user's `.mynotes.tmp` or
        `export.partial` is moved like any file and never removed."""
        self.shared()
        for name in ("user_tmp", "user_partial"):
            self.assertEqual(sha256(self.landed[name]), self.digests[name], name)
            self.assertNotIn(self.files[name].relative_to(self.files[name].parents[1]).as_posix(), self.result["runtime_files"])
        self.assertFalse([rel for rel in self.result["runtime_files"] if "mynotes" in rel or "export" in rel])

    def test_unknown_file_goes_to_unmapped(self) -> None:
        self.shared()
        self.assertEqual(sha256(self.new_base / "2_work" / "unmapped" / "notas-viejas.txt"), self.digests["unknown"])
        self.assertIn("2_work/unmapped/notas-viejas.txt", self.result["unmapped_files"])
        self.assertIn("2_work/unmapped/", report_line(self.new_base, "notas-viejas.txt"))

    def test_readings_and_payloads_go_to_their_v2_place(self) -> None:
        """Addenda 7 and 8: a harvest and a cross reading go to 2_work/, a cross record to the state, an agent payload no
        command re-reads to the cache, the accepted refinements (re-read) to the state."""
        self.shared()
        places = {"harvest": "2_work/harvest/harvest_alta.md", "cross": "2_work/crosses/cross_alta.md",
                  "cross_record": ".sentinel/state/crosses/brief_vs_tech.json",
                  "payload": ".sentinel/cache/refinements/refinement_alta_en.json"}
        for name, rel in places.items():
            self.assertEqual(sha256(self.new_base / rel), self.digests[name], rel)
        self.assertTrue((self.new_base / ".sentinel/state/changes/CHG-002/refinements/accepted_refinements.json").is_file())


class TestMigrateConflict(_Legacy):
    def test_conflict_refuses_before_moving(self) -> None:
        """B2: a file already where the project would land stops `--apply` (exit 2) before anything moves."""
        held = drop(self.new_base, "1_sources/request/otro.md", "Un archivo que ya estaba.\n")
        before = snapshot(self.base)
        res = cli("migrate", PID, "--apply")
        self.assertEqual(res.code, 2, res.out[-300:] + res.err[-300:])
        self.assertIn(f"workspaces/_own/projects/{PID}/1_sources/request/otro.md", res.json["conflicts"])
        self.assertEqual({k: v for k, v in snapshot(self.base).items() if k != ".sentinel/cache/lock"},
                         {k: v for k, v in before.items() if k != ".sentinel/cache/lock"})
        self.assertEqual(files_under(self.new_base), ["1_sources/request/otro.md"])
        self.assertEqual(held.read_text(encoding="utf-8"), "Un archivo que ya estaba.\n")
        self.assertFalse((self.base / ".sentinel" / "state" / "migration_journal.json").exists())


    def test_another_client_holding_the_project_refuses(self) -> None:
        """Minor 7: the project id already lives under another client: refused before anything moves."""
        drop(self.dir / "workspaces" / "OTRO", ".sentinel/state/client.json", '{"client": "OTRO"}\n')
        drop(self.dir / "workspaces" / "OTRO" / "projects" / PID, "2_work/gaps.md", "# otro\n")
        before = snapshot(self.base)
        res = cli("migrate", PID, "--apply")
        self.assertEqual(res.code, 2, res.out[-300:] + res.err[-300:])
        self.assertIn(f"workspaces/OTRO/projects/{PID}/", res.json["conflicts"])
        self.assertEqual({k: v for k, v in snapshot(self.base).items() if k != ".sentinel/cache/lock"},
                         {k: v for k, v in before.items() if k != ".sentinel/cache/lock"})


class TestMigrateClientGuard(_Legacy):
    """I3 (review): `--client` never names a 0.5x project or another folder that is not a client; refused before moving."""

    def everything(self) -> dict[str, str]:
        return {k: v for k, v in snapshot(self.dir / "workspaces").items() if not k.endswith("/.sentinel/cache/lock")}

    def test_client_named_after_a_flat_project_is_refused(self) -> None:
        drop(self.dir / "workspaces" / "COMPRAS", "state.json", '{"project_id": "COMPRAS"}\n')
        drop(self.dir / "workspaces" / "COMPRAS", "01_discovery/gaps.md", "# Gaps de COMPRAS\n")
        before = self.everything()
        for argv in (("--apply",), ()):
            res = cli("migrate", PID, "--client", "COMPRAS", *argv)
            self.assertEqual(res.code, 3, res.out[-300:] + res.err[-300:])
            self.assertIn("not a client", res.err)
        self.assertEqual(self.everything(), before)

    def test_client_named_after_any_other_folder_is_refused(self) -> None:
        drop(self.dir / "workspaces" / "OTRO", "notas.txt", "una carpeta cualquiera\n")
        before = self.everything()
        res = cli("migrate", PID, "--client", "OTRO", "--apply")
        self.assertEqual(res.code, 3, res.out[-300:] + res.err[-300:])
        self.assertEqual(self.everything(), before)


class TestMigrateRestoredBackup(_Legacy):
    def test_restored_backup_migrates_again(self) -> None:
        """I4 (review): the backup holds no journal, so a workspace restored from it is planned anew and moved again;
        the project resolves to the migrated data, never to an empty v2 shell."""
        import shutil
        import zipfile

        ok("migrate", PID, "--apply")
        backup = self.dir / "backup.zip"
        shutil.copy(self.new_base / ".sentinel" / "cache" / "migration_backup.zip", backup)
        with zipfile.ZipFile(backup) as archive:
            names = archive.namelist()
            self.assertNotIn(".sentinel/state/migration_journal.json", names)
            self.assertEqual([n for n in names if "migration_report" in n], [])
            shutil.rmtree(self.new_base)
            archive.extractall(self.base)
        again = ok("migrate", PID, "--apply").json
        self.assertTrue(again["applied"])
        self.assertGreater(again["moved"], 0)
        state = load_json(self.new_base / ".sentinel" / "state" / "state.json")
        self.assertEqual(state["layout_version"], 3)
        self.assertEqual(state["phase"], load_json(LEGACY / "state.json")["phase"])
        self.assertEqual(cli("validate", PID).json["verdict"], "VALID")
        self.assertGreater(ok("status", PID, "--full").json["gap_counts"]["total"], 0)

    def test_a_stale_journal_in_the_flat_folder_is_not_resumed(self) -> None:
        """I4: a journal past the folder move found in the flat folder (an older backup restored) is ignored."""
        drop(self.base, ".sentinel/state/migration_journal.json",
             json.dumps({"version": 1, "project_id": PID, "client": "_own", "step": 2,
                         "plan": {"project_id": PID, "client": "_own", "moves": [], "rewrites": [], "unmapped": [],
                                  "conflicts": [], "already_v2": False}}))
        again = ok("migrate", PID, "--apply").json
        self.assertGreater(again["moved"], 0)
        self.assertTrue((self.new_base / "2_work" / "gaps.md").is_file())
        self.assertEqual(cli("validate", PID).json["verdict"], "VALID")


class TestMigrateMinors(_Legacy):
    """0.55.0 leftovers: the overwrite guard of step 4 and the .gitignore note of step 6."""

    def test_apply_never_overwrites_an_existing_destination(self) -> None:
        """N6: a destination that appears after the plan (another process, an editor) holds its bytes; step 4 refuses."""
        from sentinel.errors import InputError
        from sentinel.migrate import _apply_moves, plan_migration

        plan = plan_migration(PID)
        item = next(m for m in plan.moves if m.old == "00_raw/request_alta_en.md")
        held = drop(self.base, item.new, "Otro contenido que ya estaba.\n")
        before = held.read_bytes()
        with self.assertRaises(InputError) as caught:
            _apply_moves(self.base, plan)
        self.assertIn(item.new, str(caught.exception))
        self.assertEqual(held.read_bytes(), before)
        self.assertTrue((self.base / item.old).is_file())

    def test_gitignore_note_only_when_the_effective_rules_changed(self) -> None:
        """N5: a resumed step 6, or the same rules in another order, adds no "rules v2" note."""
        from sentinel.migrate import _finish_settings, plan_migration

        ok("migrate", PID, "--apply")
        gitignore = self.new_base / ".gitignore"
        plan = plan_migration(PID)
        self.assertEqual(_finish_settings(self.new_base, plan), [])  # a second step 6 on the v2 file
        lines = gitignore.read_text(encoding="utf-8").splitlines()
        gitignore.write_text("\n".join(reversed(lines)) + "\n", encoding="utf-8")  # the same rules, another order
        self.assertEqual(_finish_settings(self.new_base, plan), [])
        gitignore.write_text("", encoding="utf-8")  # the rules are gone: step 6 writes them back and says so
        self.assertTrue(_finish_settings(self.new_base, plan))


class TestMigrateInterrupted(_Legacy):
    def _hook(self, after: int | None) -> None:
        import sentinel.migrate as migrate

        old_env = os.environ.get("SENTINEL_TESTING")
        os.environ["SENTINEL_TESTING"] = "1"
        migrate.FAIL_AFTER_MOVES = after

        def reset() -> None:
            migrate.FAIL_AFTER_MOVES = None
            if old_env is None:
                os.environ.pop("SENTINEL_TESTING", None)
            else:
                os.environ["SENTINEL_TESTING"] = old_env

        self.addCleanup(reset)

    def test_interrupted_apply_resumes(self) -> None:
        """Review Focus 2: step 4 stops after five moves; the journal says where, nothing is lost, the next run finishes."""
        import sentinel.migrate as migrate

        before = snapshot(self.base)
        self._hook(5)
        interrupted = cli("migrate", PID, "--apply")
        self.assertNotEqual(interrupted.code, 0, interrupted.out[-300:])
        self.assertIn("/migrate", interrupted.err)
        journal = load_json(self.new_base / ".sentinel" / "state" / "migration_journal.json")
        self.assertEqual(journal["step"], 3)  # folder moved (2), backup taken (3), moves stopped inside step 4
        every_file = {sha256(p) for p in self.new_base.rglob("*") if p.is_file()}
        for name, digest in before.items():
            if name.startswith("00_raw/") and not name.endswith(".json"):
                self.assertIn(digest, every_file, f"{name} lost after the interruption")
        migrate.FAIL_AFTER_MOVES = None
        resumed = ok("migrate", PID, "--apply").json
        self.assertGreater(resumed["moved"], 5)
        for new in DESTINATIONS.values():
            new = OPEN_CHANGE_STORIES.get(new, new)
            self.assertTrue((self.new_base / new).is_file(), new)
        self.assertFalse((self.new_base / ".sentinel" / "state" / "migration_journal.json").exists())
        self.assertEqual(cli("validate", PID).json["verdict"], "VALID")
        self.assertEqual(ok("migrate", PID, "--apply").json["moved"], 0)

    def test_interrupted_rewrite_resumes_like_a_clean_run(self) -> None:
        """I2 (review): step 5 stops after 25 rewritten files, inside a batch; the resumed run keeps every old -> new hash pair, so
        /health and /status say what a clean run says (no rewrite reads as a hand edit or as drift). The project keeps
        the fixture's own id, so every recorded hash is the real one."""
        import sentinel.migrate as migrate

        project = "ALTA_PROV"

        def run(folder: Path, fail_after: int | None) -> tuple[dict, dict]:
            folder.mkdir()
            unpack_legacy_as(folder, project)
            old = Path.cwd()
            os.chdir(folder)
            try:
                if fail_after is not None:
                    self._hook(None)
                    migrate.FAIL_AFTER_REWRITES = fail_after
                    self.addCleanup(setattr, migrate, "FAIL_AFTER_REWRITES", None)
                    interrupted = cli("migrate", project, "--apply")
                    self.assertNotEqual(interrupted.code, 0, interrupted.out[-300:])
                    self.assertIn("step 5", interrupted.err)
                    journal = load_json(folder / "workspaces" / "_own" / "projects" / project / ".sentinel" / "state" / "migration_journal.json")
                    self.assertEqual(journal["step"], 4)
                    self.assertTrue(journal["file_hashes"])
                    migrate.FAIL_AFTER_REWRITES = None
                ok("migrate", project, "--apply")
                health = cli("health", project).json
                status = ok("status", project, "--full").json
            finally:
                os.chdir(old)
            keep = ("phase", "gap_counts", "verdict", "next_action", "last_event_id")
            return ({k: health.get(k) for k in ("verdict", "findings", "warnings")}, {k: status.get(k) for k in keep})

        clean = run(self.dir / "clean", None)
        resumed = run(self.dir / "resumed", 25)  # mid-batch (batches of 10), past the deliverables
        self.assertEqual(resumed, clean)

    @unittest.skipUnless(os.name == "nt", "an open file blocks os.replace on Windows only")
    def test_interrupted_apply_resumes_after_an_open_file(self) -> None:
        """Review Focus 2 on Windows: a file the antivirus or OneDrive holds open stops the move; the next run finishes."""
        held = self.base / "07_changes" / "00_client_responses" / "answers_alta_en.md"
        before = snapshot(self.base)
        with open(held, "rb"):  # holds the file open: os.replace on it (or its folder) fails on Windows
            interrupted = cli("migrate", PID, "--apply")
            self.assertNotEqual(interrupted.code, 0, interrupted.out[-300:])
            every_file = {sha256(p) for root in (self.base, self.new_base) if root.exists() for p in root.rglob("*") if p.is_file()}
            for name, digest in before.items():
                if name.startswith("00_raw/") and not name.endswith(".json"):
                    self.assertIn(digest, every_file, f"{name} lost after the interruption")
        resumed = ok("migrate", PID, "--apply")
        self.assertGreaterEqual(resumed.json["moved"], 1)
        for new in DESTINATIONS.values():
            new = OPEN_CHANGE_STORIES.get(new, new)
            self.assertTrue((self.new_base / new).is_file(), new)
        self.assertEqual(ok("migrate", PID, "--apply").json["moved"], 0)


class TestRewriteRules(unittest.TestCase):
    """Addenda 2-5, without a workspace: the path rewrite and the flat-path parsing."""

    def setUp(self) -> None:
        from sentinel.core import layout

        self.layout = layout

    def rewrite(self, text: str, json_text: bool = False) -> str:
        new, missed = self.layout.rewrite_paths(text, self.layout.legacy_to_new, PID, "_own", json_text=json_text)
        self.assertEqual(missed, [])
        return new

    def test_a_json_escape_after_a_path_is_not_part_of_it(self) -> None:
        self.assertEqual(self.rewrite('{"a": "workspaces/PROV_LEG/01_discovery/gaps.md\\nnext"}', json_text=True),
                         '{"a": "workspaces/_own/projects/PROV_LEG/2_work/gaps.md\\nnext"}')
        self.assertEqual(self.rewrite('{"a": "workspaces\\\\PROV_LEG\\\\01_discovery\\\\gaps.md"}', json_text=True),
                         '{"a": "workspaces/_own/projects/PROV_LEG/2_work/gaps.md"}')

    def test_a_literal_backslash_n_after_a_markdown_path_is_not_part_of_it(self) -> None:
        """Minor (Task 12): in Markdown `\\n` before a delimiter ends the path; a Windows path through `\\notes` still maps."""
        self.assertEqual(self.rewrite("`workspaces/PROV_LEG/01_discovery/gaps.md\\n` y 01_discovery/gaps.md\\n"),
                         "`workspaces/_own/projects/PROV_LEG/2_work/gaps.md\\n` y 2_work/gaps.md\\n")
        self.assertEqual(self.rewrite("01_discovery\\gaps.md"), "2_work/gaps.md")

    def test_a_non_json_jsonl_line_rewrites_a_spaced_file_name(self) -> None:
        """Minor (Task 12): the `.jsonl` fallback for a line that is not JSON replaces a moved name with a space whole."""
        from sentinel.migrate import _mapper, _rewrite_text

        table = {"00_raw/mi nota.md": "1_sources/technology/mi nota.md"}
        mapper = _mapper(table, lambda rel: None)
        text, missed = _rewrite_text("log.jsonl", "ver workspaces/PROV_LEG/00_raw/Mi Nota.md y listo\n" + '{"a": "00_raw/mi nota.md"}',
                                     mapper, table, PID, "_own")
        self.assertEqual(missed, [])
        self.assertIn("1_sources/technology/mi nota.md y listo", text.split("\n")[0])
        self.assertNotIn("00_raw", text)

    def test_a_folder_keeps_its_trailing_slash_and_09_request_maps(self) -> None:
        self.assertEqual(self.rewrite("see workspaces/PROV_LEG/00_raw/09_request/ now"),
                         "see workspaces/_own/projects/PROV_LEG/1_sources/request/ now")
        self.assertEqual(self.rewrite("see workspaces/PROV_LEG/04_backlog/ now"),
                         "see workspaces/_own/projects/PROV_LEG/3_deliverables/backlog/ now")
        self.assertEqual(self.layout.legacy_to_new("00_raw/09_request"), "1_sources/request")

    def test_a_backslash_after_a_folder_is_not_a_separator_in_a_regex(self) -> None:
        """Item 3 (re-review 2): in a decoded JSON string, `00_raw\\d+` stays as written and is listed as unmapped; a
        backslash path to a moved file or a 0.5x folder still maps."""
        from sentinel.migrate import _mapper, _rewrite_json

        table = {"00_raw/request_alta_en.md": "1_sources/request/request_alta_en.md"}
        mapper = _mapper(table, lambda rel: None)

        def run(value: str) -> tuple[str, list[str]]:
            text, missed = _rewrite_json(json.dumps({"v": value}), mapper, table, PID, "_own")
            return json.loads(text)["v"], missed

        value, missed = run("^00_raw\\d+$")
        self.assertEqual(value, "^00_raw\\d+$")
        self.assertTrue(missed)
        self.assertEqual(run("00_raw\\request_alta_en.md"), ("1_sources/request/request_alta_en.md", []))
        self.assertEqual(run("01_discovery\\"), ("2_work/", []))

    def test_only_memory_context_folders_leave_the_config(self) -> None:
        from sentinel.migrate import _drop_context_folders

        config = ("memory:\n  backend: lancedb\n  context_folders:\n    - 00_raw/02_technology_context\n  top_k: 5\n"
                  "views:\n  context_folders:\n    - mine\n")
        self.assertEqual(_drop_context_folders(config),
                         "memory:\n  backend: lancedb\n  top_k: 5\nviews:\n  context_folders:\n    - mine\n")

    def test_a_flat_projects_folder_is_not_another_project(self) -> None:
        from sentinel.migrate import _flat_relative

        self.assertEqual(_flat_relative("workspaces/PROV_LEG/projects/X/a.md", PID), "projects/X/a.md")
        self.assertIsNone(_flat_relative("workspaces/COMPRAS/projects/PROV_LEG/a.md", PID))
        self.assertEqual(_flat_relative("C:\\repo\\workspaces\\PROV_LEG\\00_raw\\a.md", PID), "00_raw/a.md")


class TestLegacyGuard(_Legacy):
    """H29-24: only `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next` run on a workspace that is not migrated (B10)."""

    def test_other_commands_stop_with_exit_3_and_say_migrate(self) -> None:
        for command in ("gaps", "sources", "brief", "validate", "health", "maturity"):
            res = cli(command, PID)
            self.assertEqual(res.code, 3, command)
            self.assertIn("/migrate", res.err, command)
            self.assertIn("0.5x layout", res.err, command)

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
