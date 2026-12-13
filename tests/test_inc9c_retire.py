"""IMP-439 (D-02) - a retired source stops being asked for.

`/health` used to flag the change copy of a retired `/sync` source as "not indexed in
memory" and name `/reindex`, which skips retired sources: a dead end. Health now uses the
same notion of "retired" as `/reindex`; `--current` + `/reindex` still brings the source back.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from sentinel.cli import main

RAW = "# Reporting Portal\n\nWe need a reporting portal for the operations team. Data is stored in the legacy billing system.\n"
MINUTES = "# Minutes\n\n- The quokkaledger module settles invoices every night.\n"
PID = "RET"


def _run(argv: list[str], code: int = 0) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        got = main(argv)
    if got != code:
        raise AssertionError(f"{argv} exited {got}, wanted {code}: {out.getvalue()[-800:]} {err.getvalue()[-800:]}")
    return got, out.getvalue(), err.getvalue()


def _json(argv: list[str]) -> dict:
    return json.loads(_run(argv)[1])


class RetiredSyncedSourceHealthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.old_backend = os.environ.get("SENTINEL_MEMORY_BACKEND")
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        (self.temp / "raw.md").write_text(RAW, encoding="utf-8")
        (self.temp / "minutes.md").write_text(MINUTES, encoding="utf-8")
        _run(["init", PID, "--brief-version", "1"])
        _run(["ingest", PID, "--source", "raw.md"])
        sync = _json(["sync", PID, "--source", "minutes.md", "--kind", "meetings"])
        self.source, self.event = sync["source_id"], sync["event_id"]

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        if self.old_backend is None:
            os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
        else:
            os.environ["SENTINEL_MEMORY_BACKEND"] = self.old_backend
        shutil.rmtree(self.temp, ignore_errors=True)

    def _retire(self) -> dict:
        return _json(["sources", PID, "--id", self.source, "--retire", "--reason", "wrong file, loaded by mistake"])

    def _not_indexed(self) -> list[str]:
        health = _json(["health", PID])  # IMP-448: a node not yet indexed is pending (transient), never a finding
        return [f for f in [*health["findings"], *health.get("pending", [])] if "is not indexed in memory" in f]

    def test_retired_synced_source_leaves_health_clean(self) -> None:
        self.assertEqual(self._not_indexed(), [])  # indexed after /sync
        self._retire()
        self.assertEqual(self._not_indexed(), [])
        self.assertNotIn(self.event, json.dumps(_json(["health", PID])["findings"]))

    def test_retire_then_reindex_noop_is_not_required(self) -> None:
        from sentinel.health import collect_health, health_fixes

        self._retire()
        for entry in health_fixes(PID, collect_health(PID)):
            self.assertNotIn(f"/reindex {PID}", entry["steps"], entry)
        _json(["reindex", PID])
        self.assertEqual(self._not_indexed(), [])

    def test_unretire_current_needs_no_reindex(self) -> None:
        # 0.53.0 (D2): retiring marks the rows (kept), so `--current` only marks them active again.
        self._retire()
        _json(["sources", PID, "--id", self.source, "--current", "--reason", "it was the right file after all"])
        self.assertEqual(self._not_indexed(), [])
        _json(["reindex", PID])
        self.assertEqual(self._not_indexed(), [])

    def test_memory_removed_reports_what_was_marked(self) -> None:
        result = self._retire()
        self.assertIn(self.event, result["memory_removed"])
        # 0.53.0 (KB-07): the synced copy is indexed once, as its change node; no CTX twin to mark.
        self.assertFalse(any(item.startswith("CTX-07-CHANGES") for item in result["memory_removed"]), result["memory_removed"])


if __name__ == "__main__":
    unittest.main()
