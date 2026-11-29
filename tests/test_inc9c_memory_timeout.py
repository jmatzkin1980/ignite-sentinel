"""IMP-439 (D-13): the first LanceDB ingest must not print lance's own WARN to stderr (the BA reads it as a failure)."""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / "tests" / "fixtures" / "inc9b" / "request_alta_en.md"


@unittest.skipUnless(importlib.util.find_spec("lancedb"), "lancedb not installed")
class TestFirstIngestStderr(unittest.TestCase):
    def test_first_ingest_stderr_has_no_lance_warn(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("SENTINEL_MEMORY_BACKEND", "LANCEDB_LOG")}
        env["PYTHONPATH"] = str(ROOT)
        tmp = Path(tempfile.mkdtemp(prefix="sentinel_t13_"))
        try:
            (tmp / "input").mkdir()
            shutil.copy(FX, tmp / "input" / FX.name)
            for argv in (["init", "ALTA_PROV"], ["ingest", "ALTA_PROV", "--source", "input/request_alta_en.md"]):
                done = subprocess.run([sys.executable, "-m", "sentinel", *argv], cwd=tmp, env=env,
                                      capture_output=True, text=True, timeout=180)
                self.assertEqual(done.returncode, 0, done.stderr[-500:])
            self.assertNotIn("WARN", done.stderr)
            self.assertNotIn("lance::", done.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
