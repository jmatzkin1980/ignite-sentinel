"""0.61.0 (D-2): a closed project release is frozen like a closed change: its writers are refused (exit 4)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from sentinel.cli import main
from sentinel.core import layout
from sentinel.core.paths import workspace_path

ROOT = Path(__file__).resolve().parent
VALID = json.loads((ROOT / "fixtures" / "evals" / "partition" / "valid-partition.json").read_text(encoding="utf-8"))


def _tree(base: Path) -> dict[str, str]:
    return {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(base.rglob("*")) if p.is_file()}


class ClosedReleaseIsFrozen(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.old = os.getcwd()
        cls.tmp = tempfile.TemporaryDirectory()
        os.chdir(cls.tmp.name)
        cls.base = workspace_path("NOVA", Path("."))
        cls.cli("init", "NOVA", "--brief-version", "1")
        cls.cli("ingest", "NOVA", "--source", str(ROOT / "fixtures" / "complete_requirement.md"))
        cls.cli("maturity", "NOVA")
        layout.artifact_path(cls.base, "brief").write_text(VALID["brief"], encoding="utf-8")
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
        assert cls.cli("specs", "NOVA", "--release", "r1")[0] == 0  # open: the writer works
        part = layout.artifact_path(cls.base, "series_partition")
        data = json.loads(part.read_text(encoding="utf-8"))
        data["closed"] = {"r1": {"date": "2026-12-01", "evidence": "e.md", "closed_by": {"ba": "A", "technical_team": "T"}}}
        part.write_text(json.dumps(data), encoding="utf-8")  # what `/split --close r1` records

    @classmethod
    def tearDownClass(cls) -> None:
        os.chdir(cls.old)
        cls.tmp.cleanup()

    @staticmethod
    def cli(*argv: str) -> tuple[int, str]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = main(list(argv))
        return code, buf.getvalue()

    def test_every_writer_of_a_closed_release_is_refused_and_writes_nothing(self) -> None:
        before = _tree(self.base)
        for argv in (("specs", "NOVA", "--release", "r1"), ("backlog", "NOVA", "--release", "r1"),
                     ("story-status", "NOVA", "--story", "US-001", "--set", "Ready", "--release", "r1"), ("quality", "NOVA", "--release", "r1"),
                     ("trace", "NOVA", "--release", "r1"), ("implementation-feedback", "NOVA", "--source", "f.md", "--release", "r1")):
            code, out = self.cli(*argv)
            self.assertEqual(code, 4, (argv, out))
            self.assertIn("r1 is closed", out)
            self.assertIn("next step", out.lower())
        self.assertEqual(before, _tree(self.base))

    def test_read_only_views_and_other_releases_keep_working(self) -> None:
        self.assertEqual(self.cli("status", "NOVA", "--release", "r1")[0], 0)
        self.assertEqual(self.cli("view", "NOVA", "--release", "r1", "--artifact", "prd")[0], 0)
        self.assertEqual(self.cli("specs", "NOVA", "--release", "r2")[0], 0)  # r2 is not closed

    def test_project_level_commands_without_release_are_unaffected(self) -> None:
        self.assertEqual(self.cli("status", "NOVA")[0], 0)
        self.assertNotIn("r1 is closed", self.cli("specs", "NOVA")[1])


if __name__ == "__main__":
    unittest.main()
