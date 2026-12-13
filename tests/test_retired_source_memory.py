"""IMP-341 — a retired source stops feeding memory.

`/sources --retire` used to change only the F-NN row: the raw or change copy
stayed in memory, `/retrieve` kept returning it and `/reindex` indexed it again.
0.53.0 (D2): retiring marks its rows `retired` (kept, never deleted), `/reindex`
(incremental and `--full`) keeps them marked, a default `/retrieve` and context
packs do not serve them (`--include-history` does), the copy stays on disk for
audit, and `--current` marks them active again.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from sentinel.cli import main
from sentinel.memory import ContextBroker, reindex_workspace
from sentinel.sources import load_source_manifest, save_source_manifest
from sentinel.core import layout
from sentinel.core.paths import workspace_path

RAW = (
    "# Reporting Portal\n\n"
    "We need a reporting portal for the operations team. The objective is to "
    "reduce manual work. Data is stored in the legacy billing system.\n"
)
# A word no other workspace file carries, so a hit can only come from this source.
MARKER = "quokkaledger"
WRONG = (
    "# Wrong file\n\n"
    f"- The {MARKER} module settles invoices every night.\n"
    f"- The {MARKER} export keeps twelve months of data.\n"
)


def _run(argv: list[str]) -> dict:
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(argv)
    if code != 0:
        raise AssertionError(f"{argv} exited {code}: {out.getvalue()}")
    return json.loads(out.getvalue())


class RetiredSourceMemoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        raw = self.temp / "raw.md"
        raw.write_text(RAW, encoding="utf-8")
        _run(["init", "RET", "--brief-version", "1"])
        _run(["ingest", "RET", "--source", str(raw)])
        wrong = self.temp / "wrong.md"
        wrong.write_text(WRONG, encoding="utf-8")
        self.source_id = _run(["sync", "RET", "--source", str(wrong), "--kind", "answers"])["source_id"]
        self.ws = workspace_path("RET", self.temp)

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def _hits(self) -> list[dict]:
        rows = ContextBroker("RET").retrieve(MARKER, "imp341", limit=20)
        return [row for row in rows if MARKER in str(row.get("text", ""))]

    def _stored(self) -> list[dict]:
        data = json.loads((layout.artifact_path(self.ws, "memory_json")).read_text(encoding="utf-8"))
        return [chunk for chunk in data["chunks"] if MARKER in chunk.get("text", "")]

    def _stored_statuses(self) -> set[str]:
        return {chunk["status"] for chunk in self._stored()}

    def _copy(self) -> Path:
        row = next(row for row in load_source_manifest("RET")["registry"] if row["id"] == self.source_id)
        return self.temp / (row["copies"] or row["paths"])[0]  # H29a: an outside file's copy is the row's path

    def test_before_retiring_the_source_feeds_memory(self) -> None:
        self.assertTrue(self._hits())

    def test_retire_marks_it_in_memory_and_keeps_the_copy(self) -> None:
        result = _run(["sources", "RET", "--id", self.source_id, "--retire", "--reason", "wrong file loaded by mistake"])
        self.assertTrue(result["memory_removed"])  # compatible key: the ids it marked
        self.assertEqual(self._hits(), [])
        self.assertTrue(self._stored())  # rows kept, marked
        self.assertEqual(self._stored_statuses(), {"retired"})
        history = ContextBroker("RET").retrieve(MARKER, "imp341", limit=20, include_history=True)
        self.assertTrue([row for row in history if MARKER in str(row.get("text", "")) and row["status"] == "retired"])
        self.assertTrue(self._copy().exists())  # kept for audit, never deleted
        # The rest of memory is untouched.
        self.assertTrue(ContextBroker("RET").retrieve("reporting portal", "imp341", limit=5))

    def test_reindex_keeps_a_retired_source_marked(self) -> None:
        _run(["sources", "RET", "--id", self.source_id, "--retire", "--reason", "wrong file loaded by mistake"])
        for full in (False, True):
            with self.subTest(full=full):
                result = reindex_workspace("RET", full=full)
                self.assertTrue(result["retired_skipped"])  # compatible key: the retired ids
                self.assertEqual(self._hits(), [])
                self.assertEqual(self._stored_statuses(), {"retired"})

    def test_retrieve_filters_rows_left_from_before(self) -> None:
        broker = ContextBroker("RET")  # loaded while the source was still current
        _run(["sources", "RET", "--id", self.source_id, "--retire", "--reason", "wrong file loaded by mistake"])
        rows = broker.retrieve(MARKER, "imp341", limit=20)
        self.assertFalse([row for row in rows if MARKER in str(row.get("text", ""))])
        pack = broker.build_context_pack(MARKER, "imp341", limit=20)
        self.assertFalse([row for row in pack["results"] if MARKER in str(row.get("text", ""))])

    def test_invalid_at_is_the_registry_event_time_and_survives_a_full_rebuild(self) -> None:
        """Final review: `/sources --retire` records when; `invalid_at` comes from it, not from the rebuild."""
        _run(["sources", "RET", "--id", self.source_id, "--retire", "--reason", "wrong file loaded by mistake"])
        manifest = load_source_manifest("RET")
        row = next(row for row in manifest["registry"] if row["id"] == self.source_id)
        events = [event for event in row["events"] if event.get("via") == "validity:retired"]
        self.assertEqual(len(events), 1)
        self.assertTrue(events[0]["at"])
        self.assertEqual({chunk["invalid_at"] for chunk in self._stored()}, {events[0]["at"]})
        # Move the recorded time far from now, so a rebuild time could not match it.
        events[0]["at"] = "2020-01-02T03:04:05+00:00"
        save_source_manifest("RET", manifest)
        (layout.artifact_path(self.ws, "memory_json")).unlink()
        _run(["reindex", "RET", "--full"])
        self.assertEqual(self._stored_statuses(), {"retired"})
        self.assertEqual({chunk["invalid_at"] for chunk in self._stored()}, {"2020-01-02T03:04:05+00:00"})

    def test_current_brings_it_back_at_once(self) -> None:
        _run(["sources", "RET", "--id", self.source_id, "--retire", "--reason", "wrong file loaded by mistake"])
        _run(["sources", "RET", "--id", self.source_id, "--current", "--reason", "it was the right file after all"])
        self.assertTrue(self._hits())  # marked active again, no /reindex needed
        self.assertEqual(self._stored_statuses(), {"active"})
        reindex_workspace("RET")
        self.assertTrue(self._hits())


if __name__ == "__main__":
    unittest.main()
