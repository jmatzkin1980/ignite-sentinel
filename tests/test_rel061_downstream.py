"""REL-061 downstream defects C3, C5, C6 (ALTA_PROV, synthetic Compras domain)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from sentinel.cli import main
from sentinel.core import layout
from sentinel.core.paths import workspace_path
from sentinel.health import run_health

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, build_matured_workspace, run_cli, run_ok  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures" / "inc9b"
PID = "ALTA_PROV"


def tree_hash(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}


class EvidenceGateOrderTests(SnapshotWorkspaceCase):
    """C3: a refused /story-status --evidence records nothing."""

    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace(PID, (FX / "request_alta_en.md").read_text(encoding="utf-8"),
                                (FX / "answers_alta_en.md").read_text(encoding="utf-8"))

    def setUp(self):
        super().setUp()
        self.ws = workspace_path(PID, self.temp)

    def _to_review(self) -> None:
        for status, extra in (("Ready", ["--owner", "Head of Purchasing"]), ("In Progress", []), ("In Review", [])):
            self.assertEqual(run_cli(["story-status", PID, "--story", "US-001", "--set", status, *extra])[0], 0)

    def _strict(self) -> None:
        config = self.ws / layout.rel("config")
        config.write_text(config.read_text(encoding="utf-8") + "\nbacklog_gate:\n  threshold: 1.0\n  strict: true\n", encoding="utf-8")

    def test_refused_done_with_evidence_records_nothing(self):
        self._to_review()
        self._strict()
        # DoR stays red in this workspace (readiness 0.60), so strict DoD refuses even with the evidence
        evidence = self.temp / "acceptance.md"
        evidence.write_text((FX / "evidence_us001_en.md").read_text(encoding="utf-8"), encoding="utf-8")
        before = tree_hash(self.temp)
        code, _ = run_cli(["story-status", PID, "--story", "US-001", "--set", "Done", "--evidence", str(evidence)])
        self.assertEqual(code, 4)
        self.assertEqual(tree_hash(self.temp), before)  # no evidence file, row, graph node or event

    def test_accepted_done_still_records_evidence(self):
        self._to_review()
        evidence = self.temp / "acceptance.md"
        evidence.write_text((FX / "evidence_us001_en.md").read_text(encoding="utf-8"), encoding="utf-8")
        code, _ = run_cli(["story-status", PID, "--story", "US-001", "--set", "Done", "--evidence", str(evidence)])
        self.assertEqual(code, 0)
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        self.assertTrue(state["story_acceptance_evidence"]["US-001"])

    def test_office_evidence_is_stored_as_markdown_and_row_points_to_it(self):
        from h29a_support import make_docx

        self._to_review()
        evidence = make_docx(self.temp / "check.docx", ["Acceptance: the supplier is created with CUIT."])
        code, _ = run_cli(["story-status", PID, "--story", "US-001", "--set", "Done", "--evidence", str(evidence)])
        self.assertEqual(code, 0)
        state = json.loads((self.ws / layout.rel("state")).read_text(encoding="utf-8"))
        stored = state["story_acceptance_evidence"]["US-001"][-1]["path"]
        self.assertTrue(stored.endswith("US-001-check.md"), stored)
        self.assertTrue((self.ws / stored).is_file())
        self.assertFalse(list((self.ws / stored).parent.glob("*.docx")))

    def test_non_utf8_evidence_is_input_error(self):
        self._to_review()
        evidence = self.temp / "acceptance.md"
        evidence.write_bytes(b"\xff\xfe\x00bad evidence \xe9")
        before = tree_hash(self.temp)
        code, _ = run_cli(["story-status", PID, "--story", "US-001", "--set", "Done", "--evidence", str(evidence)])
        self.assertEqual(code, 3)
        self.assertEqual(tree_hash(self.temp), before)


class EmptyBacklogStatusTests(unittest.TestCase):
    """C5: /backlog-status with no stories writes no board; a later /resolve-gaps keeps health clean."""

    def test_no_stories_writes_nothing_and_health_stays_clean(self):
        old = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                build_matured_workspace(PID, (FX / "request_alta_en.md").read_text(encoding="utf-8"),
                                        (FX / "answers_alta_en.md").read_text(encoding="utf-8"), backlog=False)
                ws = workspace_path(PID, Path(tmp))
                code, out = run_cli(["backlog-status", PID])
                self.assertEqual(code, 0)
                result = json.loads(out)
                self.assertEqual(result["next_step"], f"/backlog {PID}")
                self.assertFalse(layout.artifact_path(ws, "backlog_board").exists())
                (Path(tmp) / "answers2.md").write_text((FX / "answers_alta_en.md").read_text(encoding="utf-8"), encoding="utf-8")
                run_cli(["resolve-gaps", PID, "--source", str(Path(tmp) / "answers2.md")])
                report = run_health(PID)
                self.assertFalse([f for f in report["findings"] if "backlog" in json.dumps(f).lower()], report["findings"])
            finally:
                os.chdir(old)


class DashboardRootTests(unittest.TestCase):
    """C6: /dashboard --root <nonexistent> is an input error and creates nothing."""

    def test_missing_root_is_exit_3_and_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "no_such_folder"
            code, _ = run_cli(["dashboard", "--root", str(missing)])
            self.assertEqual(code, 3)
            self.assertFalse(missing.exists())

    def test_existing_empty_root_still_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _ = run_cli(["dashboard", "--root", tmp])
            self.assertEqual(code, 0)
            self.assertTrue((Path(tmp) / "dashboard.html").exists())


if __name__ == "__main__":
    unittest.main()
