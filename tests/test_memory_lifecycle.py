"""0.53.0 Task 4 (KB-01, D2) - memory rows are marked, never deleted.

A retired or superseded source keeps its rows in `memory.json` (and the LanceDB table),
marked `retired` / `superseded` with `invalid_at` (and `superseded_by`). A default
`/retrieve` returns only current rows (`active`, `contradicted`); `--status`,
`--include-history` and `--as-of` show the rest. One Python filter
(`chunk_passes_filters`) decides for the JSON scan and the LanceDB candidates alike.

The workspace is built once per class (init + ingest + two /sync) and copied per test,
so the LanceDB class creates one table in all.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
from sentinel.core import layout
from sentinel.core.paths import workspace_path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import capture_stderr_fd  # noqa: E402

from sentinel.cli import main  # noqa: E402
from sentinel.memory import (  # noqa: E402
    ContextBroker,
    chunk_passes_filters,
    lancedb_where,
    reindex_workspace,
    retrieve_filters,
)
from sentinel.sources import load_source_manifest  # noqa: E402

HAS_LANCEDB = importlib.util.find_spec("lancedb") is not None
PID = "LIFE"
RAW = (
    "# Reporting Portal\n\n"
    "We need a reporting portal for the operations team. The objective is to "
    "reduce manual work. Data is stored in the legacy billing system.\n"
)
# Both versions share MARKER; each carries a word of its own.
MARKER = "quokkaledger"
OLD = f"# Settlement v1\n\n- The {MARKER} module settles invoices every night (zebrafinch rule).\n"
NEW = f"# Settlement v2\n\n- The {MARKER} module settles invoices every week (kestrelwing rule).\n"


def _run(argv: list[str]) -> dict:
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(argv)
    if code != 0:
        raise AssertionError(f"{argv} exited {code}: {out.getvalue()}")
    return json.loads(out.getvalue())



class LifecycleMixin:
    backend = "json"

    @classmethod
    def setUpClass(cls) -> None:
        cls.env = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": cls.backend})
        cls.env.start()
        cls.old_cwd = Path.cwd()
        cls.template = Path(tempfile.mkdtemp())
        os.chdir(cls.template)
        try:
            (cls.template / "raw.md").write_text(RAW, encoding="utf-8")
            (cls.template / "old.md").write_text(OLD, encoding="utf-8")
            (cls.template / "new.md").write_text(NEW, encoding="utf-8")
            _run(["init", PID, "--brief-version", "1"])
            _run(["ingest", PID, "--source", str(cls.template / "raw.md")])
            cls.old_id = _run(["sync", PID, "--source", str(cls.template / "old.md"), "--kind", "answers"])["source_id"]
            cls.new_id = _run(["sync", PID, "--source", str(cls.template / "new.md"), "--kind", "answers"])["source_id"]
        finally:
            os.chdir(cls.old_cwd)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.env.stop()
        shutil.rmtree(cls.template, ignore_errors=True)

    def setUp(self) -> None:
        self.temp = Path(tempfile.mkdtemp())
        shutil.copytree(self.template / "workspaces", self.temp / "workspaces")
        os.chdir(self.temp)
        self.ws = workspace_path(PID, self.temp)

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    # --- helpers -----------------------------------------------------------------
    def _broker(self) -> ContextBroker:
        broker = ContextBroker(PID)
        if self.backend == "lancedb":
            self.assertEqual(broker.backend, "lancedb-hybrid", broker.lancedb_degraded_reason)
        return broker

    def _hits(self, broker: ContextBroker | None = None, **kwargs) -> list[dict]:
        rows = (broker or self._broker()).retrieve(f"{MARKER} settles invoices", "lifecycle", limit=20, **kwargs)
        return [row for row in rows if MARKER in str(row.get("text", ""))]

    @staticmethod
    def _words(rows: list[dict]) -> set[str]:
        return {word for row in rows for word in ("zebrafinch", "kestrelwing") if word in row["text"]}

    def _stored(self) -> list[dict]:
        data = json.loads((layout.artifact_path(self.ws, "memory_json")).read_text(encoding="utf-8"))
        return [chunk for chunk in data["chunks"] if MARKER in chunk.get("text", "")]

    def _stored_status(self, word: str) -> set[str]:
        return {chunk["status"] for chunk in self._stored() if word in chunk["text"]}

    def _supersede(self) -> dict:
        return _run(["sources", PID, "--id", self.old_id, "--superseded-by", self.new_id, "--reason", "v2 replaces v1"])

    def _retire_old(self) -> dict:
        return _run(["sources", PID, "--id", self.old_id, "--retire", "--reason", "wrong file loaded by mistake"])

    # --- before any change --------------------------------------------------------
    def test_both_versions_are_current_before_any_change(self) -> None:
        hits = self._hits()
        self.assertEqual(self._words(hits), {"zebrafinch", "kestrelwing"})
        for hit in hits:
            self.assertEqual(hit["status"], "active")
            for key in ("valid_from", "invalid_at", "superseded_by"):
                self.assertIn(key, hit)

    # --- retire -------------------------------------------------------------------
    def test_retire_marks_rows_and_keeps_them(self) -> None:
        result = self._retire_old()
        self.assertTrue(result["memory_removed"])  # compatible key: the ids it marked
        self.assertEqual(self._stored_status("zebrafinch"), {"retired"})
        old = [chunk for chunk in self._stored() if "zebrafinch" in chunk["text"]]
        self.assertTrue(all(chunk["invalid_at"] for chunk in old))
        self.assertEqual(self._stored_status("kestrelwing"), {"active"})
        self.assertEqual(self._words(self._hits()), {"kestrelwing"})
        history = self._hits(include_history=True)
        self.assertEqual(self._words(history), {"zebrafinch", "kestrelwing"})
        retired = [hit for hit in history if "zebrafinch" in hit["text"]]
        self.assertEqual({hit["status"] for hit in retired}, {"retired"})
        self.assertTrue(all("retired" in hit["why_retrieved"] for hit in retired))
        self.assertEqual(self._words(self._hits(status="retired")), {"zebrafinch"})

    def test_current_restores_a_retired_source(self) -> None:
        self._retire_old()
        _run(["sources", PID, "--id", self.old_id, "--current", "--reason", "it was the right file after all"])
        self.assertEqual(self._stored_status("zebrafinch"), {"active"})
        self.assertTrue(all(chunk["invalid_at"] is None for chunk in self._stored()))
        self.assertEqual(self._words(self._hits()), {"zebrafinch", "kestrelwing"})

    # --- supersede ----------------------------------------------------------------
    def test_superseded_by_marks_and_points_at_the_new_row(self) -> None:
        self._supersede()
        old = [chunk for chunk in self._stored() if "zebrafinch" in chunk["text"]]
        self.assertTrue(old)
        self.assertEqual({chunk["status"] for chunk in old}, {"superseded"})
        self.assertEqual({chunk["superseded_by"] for chunk in old}, {self.new_id})
        self.assertTrue(all(chunk["invalid_at"] for chunk in old))
        self.assertEqual(self._words(self._hits()), {"kestrelwing"})
        superseded = self._hits(status="superseded")
        self.assertEqual(self._words(superseded), {"zebrafinch"})
        self.assertTrue(all(f"superseded by {self.new_id}" in hit["why_retrieved"] for hit in superseded))
        self.assertEqual({hit["superseded_by"] for hit in superseded}, {self.new_id})

    def test_current_restores_a_superseded_source(self) -> None:
        self._supersede()
        _run(["sources", PID, "--id", self.old_id, "--current", "--reason", "both versions apply"])
        self.assertEqual(self._stored_status("zebrafinch"), {"active"})
        self.assertEqual({chunk["superseded_by"] for chunk in self._stored()}, {None})
        self.assertEqual(self._words(self._hits()), {"zebrafinch", "kestrelwing"})

    # --- as_of --------------------------------------------------------------------
    def _set_window(self) -> None:
        """v1 valid from Nov 1 until Nov 20, when v2 (valid from Nov 20) supersedes it."""
        self._supersede()
        broker = self._broker()
        for chunk in broker.data["chunks"]:
            if "zebrafinch" in chunk["text"]:
                chunk.update(valid_from="2026-11-01T00:00:00+00:00", invalid_at="2026-11-20T00:00:00+00:00")
            elif "kestrelwing" in chunk["text"]:
                chunk["valid_from"] = "2026-11-20T00:00:00+00:00"
        broker._save()
        for artifact_id in {c["artifact_id"] for c in broker.data["chunks"] if MARKER in c["text"]}:
            broker._upsert_lancedb_chunks(artifact_id)

    def test_as_of_before_and_after_the_supersession(self) -> None:
        self._set_window()
        broker = self._broker()
        before = self._hits(broker, as_of="2026-11-10")
        self.assertEqual(self._words(before), {"zebrafinch"})
        self.assertEqual({hit["status"] for hit in before}, {"superseded"})
        self.assertEqual(self._words(self._hits(broker, as_of="2026-11-25")), {"kestrelwing"})
        # A bare date means the end of that day (UTC): on Nov 20 v2 is already current.
        self.assertEqual(self._words(self._hits(broker, as_of="2026-11-20")), {"kestrelwing"})
        self.assertEqual(self._words(self._hits(broker, as_of="2026-11-19T23:00:00Z")), {"zebrafinch"})

    # --- parity -------------------------------------------------------------------
    def test_json_and_lancedb_return_the_same_chunks(self) -> None:
        self._set_window()
        lance = self._broker()
        plain = ContextBroker(PID)
        plain._table = None  # the JSON full scan
        for kwargs in ({}, {"include_history": True}, {"status": "superseded"}, {"as_of": "2026-11-10"},
                       {"as_of": "2026-11-25"}):
            with self.subTest(**kwargs):
                got = [row["chunk_id"] for row in self._hits(lance, **kwargs)]
                want = [row["chunk_id"] for row in self._hits(plain, **kwargs)]
                self.assertEqual(got, want)
                self.assertTrue(got)

    # --- reindex ------------------------------------------------------------------
    def test_reindex_full_reproduces_the_marks(self) -> None:
        self._supersede()
        (layout.artifact_path(self.ws, "memory_json")).unlink()
        result = reindex_workspace(PID, full=True)
        self.assertEqual(self._stored_status("zebrafinch"), {"superseded"})
        self.assertEqual({c["superseded_by"] for c in self._stored() if "zebrafinch" in c["text"]}, {self.new_id})
        self.assertTrue(result["retired_removed"])  # compatible key: the ids marked non-current
        self.assertEqual(result["retired_skipped"], [])  # nothing is retired, nothing skipped
        self.assertEqual(self._words(self._hits()), {"kestrelwing"})

    def test_reindex_keeps_a_retired_source_marked(self) -> None:
        self._retire_old()
        result = reindex_workspace(PID, full=False)
        self.assertTrue(result["retired_skipped"])  # compatible key: the retired ids (marked, not served)
        self.assertEqual(self._stored_status("zebrafinch"), {"retired"})
        self.assertEqual(self._words(self._hits()), {"kestrelwing"})

    # --- 0.53.0 Task 5 follow-ups ----------------------------------------------------
    def _edit_manifest(self, edit) -> None:
        path = layout.artifact_path(self.ws, "source_manifest")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        rows = {row["id"]: row for row in manifest["registry"]}
        edit(rows)
        path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    def test_superseded_row_keeps_its_window_through_full_reindex(self) -> None:
        self._supersede()

        def dates(rows: dict) -> None:
            rows[self.old_id]["registered_at"] = "2026-11-01T00:00:00+00:00"
            rows[self.old_id].setdefault("events", []).append({"via": "superseded", "at": "2026-11-20T00:00:00+00:00"})
            rows[self.new_id]["registered_at"] = "2026-11-20T00:00:00+00:00"

        self._edit_manifest(dates)
        (layout.artifact_path(self.ws, "memory_json")).unlink()
        reindex_workspace(PID, full=True)
        # The registry date changes again: an unchanged file keeps the window it was indexed with.
        self._edit_manifest(lambda rows: rows[self.old_id].update(registered_at="2026-10-01T00:00:00+00:00"))
        reindex_workspace(PID, full=True)
        old = [chunk for chunk in self._stored() if "zebrafinch" in chunk["text"]]
        self.assertTrue(old)
        for chunk in old:
            self.assertEqual(chunk["status"], "superseded")
            self.assertEqual(chunk["valid_from"], "2026-11-01T00:00:00+00:00")
            self.assertEqual(chunk["invalid_at"], "2026-11-20T00:00:00+00:00")
            self.assertLess(chunk["valid_from"], chunk["invalid_at"])
        broker = self._broker()
        self.assertEqual(self._words(self._hits(broker, as_of="2026-11-10")), {"zebrafinch"})
        self.assertEqual(self._words(self._hits(broker, as_of="2026-11-25")), {"kestrelwing"})

    def test_expire_re_marks_memory(self) -> None:
        self._supersede()
        self.assertEqual(self._stored_status("zebrafinch"), {"superseded"})
        result = _run(["sources", PID, "--id", self.old_id, "--expire", "2026-12-31", "--reason", "valid until year end"])
        self.assertIn("memory_removed", result)
        self.assertEqual(self._stored_status("zebrafinch"), {"active"})
        self.assertEqual({c["superseded_by"] for c in self._stored()}, {None})
        self.assertEqual(self._words(self._hits()), {"zebrafinch", "kestrelwing"})

    def test_legacy_unmarked_rows_of_a_superseded_source_are_hidden(self) -> None:
        # An upgraded workspace: the registry says superseded, the rows were never marked.
        def supersede(rows: dict) -> None:
            rows[self.old_id].update(validity="superseded", superseded_by=self.new_id)

        self._edit_manifest(supersede)
        self.assertEqual(self._stored_status("zebrafinch"), {"active"})
        broker = self._broker()
        self.assertEqual(self._words(self._hits(broker)), {"kestrelwing"})
        superseded = self._hits(broker, status="superseded")
        self.assertEqual(self._words(superseded), {"zebrafinch"})
        self.assertEqual({hit["status"] for hit in superseded}, {"superseded"})
        history = self._hits(broker, include_history=True)
        self.assertEqual(self._words(history), {"zebrafinch", "kestrelwing"})
        # Starvation: every Lance candidate is a legacy row the Python filter drops.
        starved = self._broker()
        legacy = [c["chunk_id"] for c in starved.data["chunks"] if "zebrafinch" in c["text"]]
        starved._table = starved._table if starved._table is not None else object()
        starved._lancedb_candidates = lambda *a, **k: {cid: {"score": 0.5, "vector_rank": 1} for cid in legacy}
        self.assertEqual(self._words(self._hits(starved)), {"kestrelwing"})
        self.assertEqual(starved.last_candidate_source, "json-fullscan")
        plain = ContextBroker(PID)
        plain._table = None
        for kwargs in ({}, {"status": "superseded"}, {"include_history": True}):
            with self.subTest(**kwargs):
                self.assertEqual([r["chunk_id"] for r in self._hits(broker, **kwargs)],
                                 [r["chunk_id"] for r in self._hits(plain, **kwargs)])

    def test_starved_lance_candidates_fall_back_to_the_full_scan(self) -> None:
        self._set_window()
        broker = self._broker()
        current = [c["chunk_id"] for c in broker.data["chunks"] if "kestrelwing" in c["text"]]
        # Every Lance candidate falls outside the as_of window (only the current version).
        broker._table = broker._table if broker._table is not None else object()
        broker._lancedb_candidates = lambda *a, **k: {cid: {"score": 0.5, "vector_rank": 1} for cid in current}
        self.assertEqual(self._words(self._hits(broker, as_of="2026-11-10")), {"zebrafinch"})
        self.assertEqual(broker.last_candidate_source, "json-fullscan")
        self.assertEqual(self._words(self._hits(broker, status="superseded")), {"zebrafinch"})

    def test_marking_and_full_reindex_print_no_panic(self) -> None:
        """lancedb 0.33: optimize() after in-place updates printed a Rust panic to stderr."""
        broker_reason: list[str] = []

        def flow() -> None:
            self._supersede()
            for _ in range(2):
                reindex_workspace(PID, full=True)
            broker_reason.append(self._broker().lancedb_degraded_reason)

        captured = capture_stderr_fd(flow)
        self.assertNotIn("panicked", captured)
        self.assertNotIn("optimize unavailable", broker_reason[0])
        self.assertEqual(self._words(self._hits()), {"kestrelwing"})

    # --- CLI ----------------------------------------------------------------------
    def test_cli_flags_reach_retrieve(self) -> None:
        self._set_window()
        base = ["retrieve", PID, "--query", f"{MARKER} settles invoices", "--workflow", "lifecycle", "--limit", "20"]
        self.assertEqual(self._words(_run(base)), {"kestrelwing"})
        self.assertEqual(self._words(_run([*base, "--include-history"])), {"zebrafinch", "kestrelwing"})
        self.assertEqual(self._words(_run([*base, "--as-of", "2026-11-10"])), {"zebrafinch"})
        pack = _run([*base, "--write-pack", "--include-history"])
        self.assertEqual(self._words(pack["results"]), {"zebrafinch", "kestrelwing"})
        self.assertTrue(pack["filters"]["include_history"])
        timeline = _run(["retrieve", PID, "--timeline", "--include-history"])
        self.assertIn("events", timeline)


class JsonLifecycleTests(LifecycleMixin, unittest.TestCase):
    backend = "json"


@unittest.skipUnless(HAS_LANCEDB, "lancedb not installed")
class LanceLifecycleTests(LifecycleMixin, unittest.TestCase):
    backend = "lancedb"


class FilterFunctionTests(unittest.TestCase):
    """The one filter, without a workspace."""

    def _chunk(self, **fields) -> dict:
        base = {"status": "active", "valid_from": "2026-11-01T00:00:00+00:00", "invalid_at": None,
                "artifact_type": "change", "domain": "product", "trace_ids": ["X"], "iteration": 1,
                "language": "en", "sensitivity": "internal", "section_path": "A > B", "source_path": "a.md"}
        return {**base, **fields}

    def test_default_is_current_only(self) -> None:
        filters = retrieve_filters("P")
        self.assertTrue(chunk_passes_filters(self._chunk(), filters))
        self.assertTrue(chunk_passes_filters(self._chunk(status="contradicted"), filters))
        self.assertFalse(chunk_passes_filters(self._chunk(status="superseded"), filters))
        self.assertFalse(chunk_passes_filters(self._chunk(status="retired"), filters))

    def test_explicit_status_and_history(self) -> None:
        self.assertTrue(chunk_passes_filters(self._chunk(status="superseded"), retrieve_filters("P", status="superseded")))
        self.assertFalse(chunk_passes_filters(self._chunk(), retrieve_filters("P", status="superseded")))
        history = retrieve_filters("P", include_history=True)
        for status in ("active", "contradicted", "superseded", "retired"):
            self.assertTrue(chunk_passes_filters(self._chunk(status=status), history), status)

    def test_as_of_window(self) -> None:
        old = self._chunk(status="superseded", invalid_at="2026-11-20T00:00:00+00:00")
        self.assertTrue(chunk_passes_filters(old, retrieve_filters("P", as_of="2026-11-19")))
        self.assertFalse(chunk_passes_filters(old, retrieve_filters("P", as_of="2026-11-20")))
        self.assertFalse(chunk_passes_filters(old, retrieve_filters("P", as_of="2026-10-31")))
        self.assertTrue(chunk_passes_filters(self._chunk(), retrieve_filters("P", as_of="2026-12-01T10:00:00Z")))

    def test_other_filters(self) -> None:
        chunk = self._chunk()
        self.assertFalse(chunk_passes_filters(chunk, retrieve_filters("P", artifact_type="gap")))
        self.assertFalse(chunk_passes_filters(chunk, retrieve_filters("P", domain="design")))
        self.assertFalse(chunk_passes_filters(chunk, retrieve_filters("P", trace_id="Y")))
        self.assertFalse(chunk_passes_filters(chunk, retrieve_filters("P", iteration_min=2)))
        self.assertFalse(chunk_passes_filters(chunk, retrieve_filters("P", language="es")))
        self.assertFalse(chunk_passes_filters(chunk, retrieve_filters("P", sensitivity="secret")))
        self.assertFalse(chunk_passes_filters(chunk, retrieve_filters("P", section="zzz")))
        self.assertTrue(chunk_passes_filters(chunk, retrieve_filters("P", section="b", trace_id="X", language="EN")))

    def test_legacy_unmarked_row_of_a_retired_source_is_not_current(self) -> None:
        legacy = self._chunk()  # status still active: indexed before rows were marked
        retired = {"a.md"}
        self.assertFalse(chunk_passes_filters(legacy, retrieve_filters("P", retired_keys=retired, key=lambda v: str(v))))
        history = retrieve_filters("P", include_history=True, retired_keys=retired, key=lambda v: str(v))
        self.assertTrue(chunk_passes_filters(legacy, history))
        self.assertTrue(chunk_passes_filters(legacy, retrieve_filters("P", status="retired", retired_keys=retired,
                                                                      key=lambda v: str(v))))
        # The prefilter for an explicit `retired` cannot use the stored status then.
        self.assertNotIn("status", lancedb_where("P", status="retired", legacy_retired=True))

    def test_lance_where_is_never_stricter(self) -> None:
        self.assertIn("status IN ('active', 'contradicted')", lancedb_where("P"))
        self.assertIn("status = 'superseded'", lancedb_where("P", status="superseded"))
        self.assertNotIn("status", lancedb_where("P", include_history=True))
        self.assertNotIn("status", lancedb_where("P", as_of="2026-11-10"))


if __name__ == "__main__":
    unittest.main()
