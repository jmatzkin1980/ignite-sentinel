"""IMP-427 (H27 inc 7c) task 1: `series_scope`, one place for the brief text and the series folder of a project or a change.

The project's series chain reads through it and writes the same bytes as before (RF 3).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from sentinel.core import layout

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from helpers import SyncCase  # noqa: E402
from test_series_e2e import CHAIN, P, _cli  # noqa: E402

from sentinel.changes import change_gaps_path, get_change, list_changes  # noqa: E402
from sentinel.compilers.change_deliverable import render_change_deliverable_parts  # noqa: E402
from sentinel.core.io import forget_read_snapshots  # noqa: E402
from sentinel.errors import GateRefusal  # noqa: E402
from sentinel.memory import ContextBroker  # noqa: E402
from sentinel.series_scope import SeriesScope, normalized_change_text, series_scope  # noqa: E402
from sentinel.split import brief_hash  # noqa: E402
from sentinel.workspace import update_state, workspace_path  # noqa: E402

BASELINE = json.loads((ROOT / "fixtures" / "change_inc7" / "series_project_sha256.json").read_text(encoding="utf-8"))


def normalized_sha256(data: bytes, tokens: list[tuple[str, str]]) -> str:
    """The baseline (taken with the code before IMP-427) masks what depends on the machine:
    line endings, the checkout and temp paths, and the hashes of files that contain those paths."""
    text = data.decode("utf-8", "replace").replace(chr(13) + chr(10), chr(10))
    for value, token in tokens:
        text = text.replace(value, token)
    text = re.sub(r"[0-9a-f]{64}", "<SHA256>", text)
    text = re.sub(r"`[0-9a-f]{12}`", "`<SHA12>`", text)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def series_files(base: Path) -> list[Path]:
    """What the series writes: the assessment, the series folder, the release briefs (v2 adds the series state and the
    deliverable index and guide, which 0.5x kept in the series folder)."""
    files = [layout.artifact_path(base, "split_assessment_md"), layout.artifact_path(base, "split_assessment_json"),
             *layout.artifact_path(base, "series_dir").rglob("*")]
    files += list(base.glob(layout.rel("brief", release="r1").replace("r1", "r*").replace("R1", "R*")))
    if layout.ACTIVE != "legacy":
        files += [*layout.artifact_path(base, "series_partition").parent.glob("*"),
                  layout.artifact_path(base, "series_index"), layout.artifact_path(base, "release_guide")]
    return list(dict.fromkeys(files))


def run_project_flow(work: Path) -> None:
    """The flow of tests/test_series_e2e.py up to `/split --confirm`."""
    fx = CHAIN.fixture
    old = os.getcwd()
    os.chdir(work)
    try:
        with patch.object(ContextBroker, "_connect_lancedb", lambda self: None):
            steps = [["init", P]]
            steps += [["ingest", P, "--source", str(fx / name)] + (["--replace"] if i else [])
                      for i, name in enumerate(CHAIN.sources)]
            steps += [["gaps", P], ["resolve-gaps", P, "--source", str(fx / "gap_responses.md")], ["maturity", P],
                      ["brief", P, "--profile", "UI", "--genesis", "greenfield"],
                      ["split", P, "--assess"], ["split", P, "--propose", "--source", str(fx / "proposal.json")],
                      ["split", P, "--confirm", "--ba", "Synthetic BA", "--tech", "Synthetic team"]]
            for argv in steps:
                code, text = _cli(argv)
                if code:
                    raise AssertionError(f"{argv}: {text[-500:]}")
    finally:
        os.chdir(old)


class ProjectScopeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.work = Path(cls.tmp.name)
        run_project_flow(cls.work)
        cls.old = os.getcwd()
        os.chdir(cls.work)

    @classmethod
    def tearDownClass(cls) -> None:
        os.chdir(cls.old)
        cls.tmp.cleanup()

    def test_project_scope_is_todays_paths(self) -> None:
        base = workspace_path(P)
        scope = series_scope(P)
        self.assertIsInstance(scope, SeriesScope)
        self.assertIsNone(scope.change_id)
        self.assertEqual(scope.base, base)
        self.assertEqual(scope.series_dir, layout.artifact_path(base, "series_dir"))
        self.assertEqual(scope.release_brief("r1"), layout.artifact_path(base, "brief", release="r1"))
        self.assertEqual(scope.assessment_dir, layout.artifact_path(base, "discovery_dir"))
        self.assertEqual(scope.gaps_path, layout.artifact_path(base, "gaps"))
        self.assertEqual(scope.brief_sha256, brief_hash(layout.artifact_path(base, "brief")))
        self.assertEqual(scope.brief_label, layout.rel("brief"))
        self.assertEqual(scope.brief_text, (layout.artifact_path(base, "brief")).read_text(encoding="utf-8"))
        self.assertEqual(scope.language, "en")

    def test_project_without_brief_gives_empty_text(self) -> None:
        with tempfile.TemporaryDirectory() as other:
            old = os.getcwd()
            os.chdir(other)
            try:
                _cli(["init", "NOBR"])
                scope = series_scope("NOBR")
                self.assertEqual(scope.brief_text, "")
                self.assertEqual(scope.brief_sha256, "")
            finally:
                os.chdir(old)

    def test_project_series_bytes_unchanged(self) -> None:
        """RF 3: the same run as Task 0 gives the sha256 recorded before the refactor."""
        base = workspace_path(P)
        found = {}
        files = series_files(base)
        tokens = []
        for root, token in ((ROOT.parent, "<REPO>"), (self.work, "<WORK>"), (base, "<WORK>")):
            for value in {str(root), root.as_posix(), str(root.resolve()), root.resolve().as_posix()}:
                tokens.append((value, token))
        tokens.sort(key=lambda item: -len(item[0]))
        for path in sorted(files):
            if path.is_file():
                found[path.relative_to(base).as_posix()] = normalized_sha256(path.read_bytes(), tokens)
        self.assertEqual(found, BASELINE)


class ChangeScopeTest(SyncCase):
    PID = "SSCO"

    def test_change_scope_paths_and_text(self) -> None:
        base = workspace_path(self.PID)
        scope = series_scope(self.PID, "CHG-001")
        self.assertEqual(scope.change_id, "CHG-001")
        self.assertEqual(scope.series_dir, layout.artifact_path(base, "series_dir", change="CHG-001"))
        self.assertEqual(scope.assessment_dir, layout.artifact_path(base, "discovery_dir", change="CHG-001"))
        self.assertEqual(scope.release_brief("r2"), layout.artifact_path(base, "brief", change="CHG-001", release="r2"))
        self.assertEqual(scope.gaps_path, change_gaps_path(base, "CHG-001"))
        self.assertEqual(scope.brief_text, render_change_deliverable_parts(self.PID, "CHG-001", False, ("GAP-SPLIT-",))[0])
        self.assertEqual(scope.brief_sha256, hashlib.sha256(normalized_change_text(scope.brief_text).encode("utf-8")).hexdigest())
        self.assertIsInstance(scope.compile_report, dict)
        self.assertEqual(scope.language, "es")
        with self.assertRaises(GateRefusal) as caught:
            series_scope(self.PID, "CHG-999")
        with self.assertRaises(GateRefusal) as expected:
            get_change(self.PID, "CHG-999")
        self.assertEqual(str(caught.exception), str(expected.exception))

    def test_sealed_text_wins(self) -> None:
        base = workspace_path(self.PID)
        sealed = layout.artifact_path(base, "packs_dir", name="sealed-brief.md")
        sealed.parent.mkdir(parents=True, exist_ok=True)
        sealed.write_text("# Brief sellado de prueba\n", encoding="utf-8")
        forget_read_snapshots()
        changes = {key: dict(value) for key, value in list_changes(self.PID).items()}
        changes["CHG-001"]["final_export"] = {"path": layout.rel("packs_dir", name="sealed-brief.md"), "brief_sha": "x"}
        update_state(self.PID, changes=changes)
        forget_read_snapshots()
        with patch("sentinel.readiness_verdict._final_export_current", return_value=True):
            scope = series_scope(self.PID, "CHG-001")
        self.assertEqual(scope.brief_text, "# Brief sellado de prueba\n")
        self.assertEqual(scope.brief_sha256, hashlib.sha256(normalized_change_text("# Brief sellado de prueba\n").encode("utf-8")).hexdigest())
        self.assertEqual(scope.compile_report, {})  # the sealed export has no compile report next to it: none, not the draft's
        self.assertEqual(scope.brief_label, layout.rel("packs_dir", name="sealed-brief.md"))


if __name__ == "__main__":
    unittest.main()
