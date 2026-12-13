"""IMP-267b (H17a): derivations by release (`--release rN`).

The pipeline runs unchanged inside a mirror workspace whose brief is the release
brief, and its outputs land in `03_specs/<rN>/`, `04_backlog/<rN>/`,
`06_traceability/<rN>/` and `08_context_packs/<rN>/`. The project's state and its
own derived artifacts are never touched; without `--release` nothing changes.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from sentinel.cli import main
from sentinel.release_scope import mirror_workspace, remap, scoped_argv
from sentinel.core import layout
from sentinel.core.paths import workspace_path

ROOT = Path(__file__).resolve().parent
VALID = json.loads((ROOT / "fixtures" / "evals" / "partition" / "valid-partition.json").read_text(encoding="utf-8"))


class PureTests(unittest.TestCase):
    def test_scoped_argv_drops_release_and_absolutizes_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            evidence = Path(tmp) / "e.md"
            evidence.write_text("x", encoding="utf-8")
            old = os.getcwd()
            os.chdir(tmp)
            try:
                release, argv = scoped_argv(["story-status", "P", "--release", "r2", "--story", "US-001",
                                             "--set", "Ready", "--evidence", "e.md"])
            finally:
                os.chdir(old)
        self.assertEqual(release, "r2")
        self.assertNotIn("--release", argv)
        self.assertTrue(Path(argv[argv.index("--evidence") + 1]).is_absolute())
        self.assertEqual(scoped_argv(["specs", "P", "--release=r2.1"])[0], "r2.1")

    def test_remap_points_to_the_release_folders(self) -> None:
        root = Path("C:/repo") if os.name == "nt" else Path("/repo")
        mirror = mirror_workspace(workspace_path("P", root), "P", "r2").resolve()
        text = (f"{mirror.as_posix()}/{layout.rel('prd')} · `{layout.rel('specs')}` · {layout.rel('backlog_item', name='US-001')} · "
                f"{layout.rel('brief')}")
        out = remap(text, "P", "r2", root)
        self.assertIn((workspace_path("P", root)).resolve().as_posix() + "/" + layout.rel("prd", release="r2"), out)
        self.assertIn(f"`{layout.rel('specs', release='r2')}`", out)
        self.assertIn(layout.rel("backlog_item", release="r2", name="US-001"), out)
        self.assertIn(layout.rel("brief", release="r2"), out)
        self.assertEqual(remap(out, "P", "r2", root), out)  # idempotent


class ReleaseScopeFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.old = os.getcwd()
        cls.tmp = tempfile.TemporaryDirectory()
        os.chdir(cls.tmp.name)
        cls.base = workspace_path("NOVA", Path("."))
        cls.out = {}
        cls.cli("init", "NOVA", "--brief-version", "1")
        cls.cli("ingest", "NOVA", "--source", str(ROOT / "fixtures" / "complete_requirement.md"))
        cls.cli("maturity", "NOVA")
        (layout.artifact_path(cls.base, "brief")).write_text(VALID["brief"], encoding="utf-8")
        from sentinel.discovery import parse_gap_rows, render_gaps

        gaps = layout.artifact_path(cls.base, "gaps")
        rows = [r for r in parse_gap_rows(gaps.read_text(encoding="utf-8")) if r.get("id") != "NONE"]
        rows += [{"id": g, "lens": "business", "severity": "low", "status": "OPEN", "description": "synthetic gap",
                  "question": "Which?", "evidence_mention": "x", "origin": "agent", "resolution_note": ""}
                 for g in VALID["open_gaps"]]
        gaps.write_text(render_gaps("NOVA", rows, "REQ-001", "en"), encoding="utf-8")
        Path("proposal.json").write_text(json.dumps(VALID["payload"]), encoding="utf-8")
        cls.cli("split", "NOVA", "--propose", "--source", "proposal.json")
        cls.cli("split", "NOVA", "--confirm", "--ba", "Ana", "--tech", "Core")
        cls.state_before = (cls.base / layout.rel("state")).read_bytes()
        cls.codes = {name: cls.cli(*argv) for name, argv in {
            "specs": ("specs", "NOVA", "--release", "r1"),
            "backlog": ("backlog", "NOVA", "--release", "r1"),
            "status": ("status", "NOVA", "--release", "r1"),
            "view": ("view", "NOVA", "--release", "r1", "--artifact", "prd"),
            "trace": ("trace", "NOVA", "--release", "r1"),
        }.items()}
        cls.state_after = (cls.base / layout.rel("state")).read_bytes()

    @classmethod
    def tearDownClass(cls) -> None:
        os.chdir(cls.old)
        cls.tmp.cleanup()

    @classmethod
    def cli(cls, *argv: str) -> int:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = main(list(argv))
        cls.out[" ".join(argv[:1] + argv[2:])] = buf.getvalue()
        return code

    def test_commands_succeed(self) -> None:
        self.assertEqual(self.codes, {"specs": 0, "backlog": 0, "status": 0, "view": 0, "trace": 0}, self.out)

    def test_outputs_land_in_the_release_folders(self) -> None:
        for rel in (layout.rel("prd", release="r1"), layout.rel("specs", release="r1"), layout.rel("backlog_item", release="r1", name="EPIC-001"), layout.rel("backlog_item", release="r1", name="US-001"),
                    layout.rel("slice_plan_md", release="r1"), layout.rel("slice_plan_json", release="r1"), layout.rel("views_dir", release="r1", name="prd.html"),
                    layout.rel("traceability_matrix", release="r1")):
            self.assertTrue((self.base / rel).is_file(), rel)
        prd = (layout.artifact_path(self.base, "prd", release="r1")).read_text(encoding="utf-8")
        self.assertIn(f"`{layout.rel('brief', release='r1')}`", prd)
        self.assertIn(f"`{layout.rel('specs_generation', release='r1')}`", prd)
        self.assertNotIn(layout.rel("series_work_dir"), prd)

    def test_the_project_is_untouched(self) -> None:
        self.assertEqual(self.state_before, self.state_after)
        self.assertFalse((layout.artifact_path(self.base, "prd")).exists())
        self.assertFalse((layout.artifact_path(self.base, "backlog_item", name="EPIC-001")).exists())

    def test_the_verdict_covers_the_release(self) -> None:
        status = json.loads(self.out["status --release r1"])
        verdict = status.get("readiness_verdict") or status.get("verdict") or {}
        text = json.dumps(status)
        self.assertIn('"release": "r1"', text)
        self.assertNotIn("named outside its scope", text)
        self.assertIsInstance(verdict, (dict, str))

    def test_next_keeps_the_release_in_its_command(self) -> None:
        # IMP-370: /next --release r1 suggested `/quality NOVA`, which runs over the whole workspace.
        self.assertEqual(self.cli("next", "NOVA", "--release", "r1"), 0)
        step = json.loads(self.out["next --release r1"])
        verb = step["command"].split(" ", 1)[0].lstrip("/")
        from sentinel.commands import RELEASE_COMMANDS

        if verb in RELEASE_COMMANDS:
            self.assertTrue(step["command"].endswith("--release r1"), step)
        self.assertEqual(self.cli("next", "NOVA"), 0)
        self.assertNotIn("--release", json.loads(self.out["next"])["command"])

    def test_release_scoped_command_only_scopes_release_commands(self) -> None:
        from sentinel import release_scope
        from sentinel.readiness_verdict import release_scoped_command

        self.assertEqual(release_scoped_command("/validate P"), "/validate P")
        release_scope._ACTIVE["release"] = "r2"
        try:
            self.assertEqual(release_scoped_command("/validate P"), "/validate P --release r2")
            self.assertEqual(release_scoped_command("/resolve-gaps P --source PATH"), "/resolve-gaps P --source PATH")
        finally:
            release_scope._ACTIVE.pop("release", None)

    def test_printed_paths_point_to_the_release(self) -> None:
        printed = self.out["backlog --release r1"].replace("\\\\", "/")  # JSON-escaped Windows paths
        self.assertIn(layout.rel("backlog_dir", release="r1"), printed)
        self.assertNotIn(layout.rel("series_work_dir"), printed)

    def test_acceptance_freeze_stays_in_the_release(self) -> None:
        code = self.cli("story-status", "NOVA", "--release", "r1", "--story", "US-001", "--set", "Ready")
        mirror_state = json.loads((mirror_workspace(self.base, "NOVA", "r1") / layout.rel("state")).read_text(encoding="utf-8"))
        main_state = json.loads((self.base / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertEqual(code, 0, self.out["story-status --release r1 --story US-001 --set Ready"])
        self.assertNotIn("US-001", main_state.get("acceptance_criteria_freezes", {}))
        self.assertIn("US-001", mirror_state.get("acceptance_criteria_freezes", {}))

    def test_unknown_release_and_no_series_are_refused(self) -> None:
        self.assertNotEqual(self.cli("specs", "NOVA", "--release", "r9"), 0)
        self.assertIn("not a release of the confirmed series", self.out["specs --release r9"])
        self.cli("init", "BARE", "--brief-version", "1")
        self.assertNotEqual(self.cli("specs", "BARE", "--release", "r1"), 0)
        self.assertIn("confirmed release series", self.out["specs --release r1"])


if __name__ == "__main__":
    unittest.main()
