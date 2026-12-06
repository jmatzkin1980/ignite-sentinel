"""0.53.0 Task 3 - the shape of the LanceDB index behind the per-workspace memory.

JSON (`memory.json`) is the authority; the LanceDB table is a rebuildable accelerator
with an explicit schema (list `trace_ids`, `client_id`, `valid_from`, `invalid_at`,
`superseded_by`), merge_insert upserts that leave no orphan rows, BITMAP / LABEL_LIST
scalar indexes, an accent-folded FTS index, one optimize() per bulk block, and a
rebuild from JSON when an existing table has an older schema.

LanceDB tables are slow to create on Windows: the LanceDB class shares one workspace
and creates two tables in all (one per project).
"""

from __future__ import annotations

import importlib.util
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import capture_stderr_fd  # noqa: E402

from sentinel.cli import main  # noqa: E402
from sentinel import memory as memory_module  # noqa: E402
from sentinel.memory import (  # noqa: E402
    LANCE_FTS_OPTIONS,
    ContextBroker,
    lance_optimize_threshold,
    lance_schema_matches,
    lancedb_needs_fts_rebuild,
    lancedb_where,
    memory_schema,
)

HAS_LANCEDB = importlib.util.find_spec("lancedb") is not None

LONG_TEXT = "\n\n".join(
    f"## Section {n}\n\n" + " ".join(f"paragraph{n} word{k} enrollment rules" for k in range(60)) for n in range(1, 5)
)


class LanceWhereTests(unittest.TestCase):
    def test_trace_id_filters_in_lance_too(self) -> None:
        where = lancedb_where("P", trace_id="RU-001")
        self.assertIn("array_has_any(trace_ids, ['RU-001'])", where)

    def test_trace_id_literal_is_escaped(self) -> None:
        self.assertIn("['O''Neil']", lancedb_where("P", trace_id="O'Neil"))

    def test_no_trace_clause_without_trace_id(self) -> None:
        self.assertNotIn("trace_ids", lancedb_where("P"))


@unittest.skipUnless(importlib.util.find_spec("pyarrow"), "pyarrow not installed")
class SchemaFunctionTests(unittest.TestCase):
    def test_schema_columns_and_types(self) -> None:
        import pyarrow as pa

        schema = memory_schema(8)
        self.assertTrue(pa.types.is_list(schema.field("trace_ids").type))
        self.assertEqual(schema.field("trace_ids").type.value_type, pa.string())
        for name in ("client_id", "valid_from", "invalid_at", "superseded_by"):
            self.assertEqual(schema.field(name).type, pa.string(), name)
            self.assertTrue(schema.field(name).nullable, name)
        self.assertEqual(schema.field("vector").type.list_size, 8)


    def test_large_types_match_their_plain_types(self) -> None:
        """A lancedb that returns large_string / large_list must not rebuild the table on every connect."""
        import pyarrow as pa

        expected = memory_schema(8)
        large = pa.schema(
            [
                pa.field(
                    field.name,
                    pa.large_string()
                    if field.type == pa.string()
                    else pa.large_list(pa.large_string())
                    if pa.types.is_list(field.type)
                    else field.type,
                )
                for field in expected
            ]
        )
        self.assertTrue(lance_schema_matches(large, expected))
        wrong_value = pa.schema([pa.field(f.name, pa.list_(pa.int64()) if f.name == "trace_ids" else f.type) for f in expected])
        self.assertFalse(lance_schema_matches(wrong_value, expected))
        wrong_kind = pa.schema([pa.field(f.name, pa.string() if f.name == "trace_ids" else f.type) for f in expected])
        self.assertFalse(lance_schema_matches(wrong_kind, expected))


class _FakeIndexTable:
    """Records the index calls; `list_indices` may raise."""

    def __init__(self, raise_on_list: bool = False) -> None:
        self.raise_on_list = raise_on_list
        self.fts_calls: list[tuple[tuple, dict]] = []
        self.scalar_calls: list[tuple[tuple, dict]] = []

    def list_indices(self):
        if self.raise_on_list:
            raise RuntimeError("list_indices unavailable")
        return []

    def create_fts_index(self, *args, **kwargs) -> None:
        self.fts_calls.append((args, kwargs))

    def create_scalar_index(self, *args, **kwargs) -> None:
        self.scalar_calls.append((args, kwargs))


class LanceIndexRecipeTests(unittest.TestCase):
    """The index recipe and the ensure path, against a fake table (no LanceDB needed)."""

    def _broker(self, table: _FakeIndexTable) -> ContextBroker:
        broker = ContextBroker.__new__(ContextBroker)  # injects: a bare broker whose only state is the fake table
        broker._table = table
        broker.fts_ready = False
        broker.lancedb_degraded_reason = ""
        return broker

    def test_fts_index_uses_the_bilingual_recipe(self) -> None:
        table = _FakeIndexTable()
        self._broker(table)._ensure_indexes(replace=True)
        self.assertEqual(len(table.fts_calls), 1)
        args, kwargs = table.fts_calls[0]
        self.assertEqual(args, ("text",))
        for key, value in LANCE_FTS_OPTIONS.items():
            self.assertEqual(kwargs.get(key), value, key)
        self.assertIs(kwargs["ascii_folding"], True)
        self.assertIs(kwargs["stem"], False)
        self.assertIs(kwargs["remove_stop_words"], False)
        # 0.53.0: no positions (no phrase queries; lancedb 0.33 optimize() panicked on updated rows with them).
        self.assertFalse(kwargs.get("with_position", False))

    def test_unreadable_index_list_skips_index_creation(self) -> None:
        table = _FakeIndexTable(raise_on_list=True)
        broker = self._broker(table)
        broker._ensure_indexes(replace=False)
        self.assertEqual(table.fts_calls, [])
        self.assertEqual(table.scalar_calls, [])
        self.assertIn("list_indices", broker.lancedb_degraded_reason)

class _FakeOptimizeTable:
    """A table with an FTS index on `text` whose first rebuild fails; records drop/optimize/create."""

    def __init__(self) -> None:
        self.indexes = {"text_idx": ["text"]}
        self.calls: list[str] = []
        self.fts_failures = 1

    def list_indices(self):
        return [SimpleNamespace(name=name, columns=columns) for name, columns in self.indexes.items()]

    def drop_index(self, name: str) -> None:
        self.calls.append(f"drop:{name}")
        self.indexes.pop(name)

    def optimize(self) -> None:
        self.calls.append("optimize")

    def create_fts_index(self, column: str, **kwargs) -> None:
        self.calls.append("create_fts")
        if self.fts_failures:
            self.fts_failures -= 1
            raise RuntimeError("fts build failed")
        self.indexes["text_idx"] = [column]

    def create_scalar_index(self, column: str, **kwargs) -> None:
        self.indexes[f"{column}_idx"] = [column]

    def search(self, *args, **kwargs):
        raise RuntimeError("no search on the fake table")


class FtsRebuildFailureTests(unittest.TestCase):
    """0.53.0: the FTS rebuild after optimize() fails -> degraded, JSON still serves, next connect heals."""

    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        self.env = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        self.env.start()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["init", "LFTS", "--brief-version", "1"]), 0)

    def tearDown(self) -> None:
        self.env.stop()
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def test_failed_fts_rebuild_degrades_and_heals(self) -> None:
        broker = ContextBroker("LFTS")
        broker.index_artifact("F1", "requirements", Path("F1.md"), "supplier onboarding checklist for buyers")
        table = _FakeOptimizeTable()
        broker._table = table
        broker.fts_ready = True
        broker.lancedb_degraded_reason = ""
        with mock.patch.object(memory_module, "lancedb_needs_fts_rebuild", return_value=True):  # injects: the < 0.40 path
            broker._optimize_lancedb()
        self.assertEqual(table.calls, ["drop:text_idx", "optimize", "create_fts"])
        self.assertFalse(broker.fts_ready)
        self.assertIn("FTS index unavailable", broker.lancedb_degraded_reason)
        hits = broker.retrieve("supplier onboarding checklist", "specs", limit=5)
        self.assertEqual([hit["artifact_id"] for hit in hits], ["F1"])
        self.assertEqual(broker.last_candidate_source, "json-fullscan")
        broker._ensure_indexes(replace=False)  # what the next connect runs
        self.assertTrue(broker.fts_ready)
        self.assertIn("text_idx", table.indexes)
        self.assertEqual(table.calls[-1], "create_fts")


class PanicException(BaseException):
    """Stands in for pyo3's PanicException: a BaseException, not an Exception."""


class _PanickingOptimizeTable(_FakeOptimizeTable):
    """`panic_on` names the Lance calls that raise a Rust-style panic."""

    def __init__(self, panic_on: tuple[str, ...]) -> None:
        super().__init__()
        self.fts_failures = 0
        self.panic_on = panic_on

    def drop_index(self, name: str) -> None:
        if "drop" in self.panic_on:
            self.calls.append(f"drop:{name}")
            raise PanicException("index out of bounds")
        super().drop_index(name)

    def optimize(self) -> None:
        super().optimize()
        if "optimize" in self.panic_on:
            raise PanicException("builder.rs:856 index out of bounds")

    def create_fts_index(self, column: str, **kwargs) -> None:
        if "create_fts" in self.panic_on:
            self.calls.append("create_fts")
            raise PanicException("fts build panicked")
        super().create_fts_index(column, **kwargs)


class OptimizePanicTests(unittest.TestCase):
    """Final review I-1: a Rust panic (pyo3 PanicException, a BaseException) in the
    drop / optimize / rebuild sequence never aborts the bulk pass."""

    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        self.env = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        self.env.start()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["init", "LPANIC", "--brief-version", "1"]), 0)
        self.broker = ContextBroker("LPANIC")
        self.broker.index_artifact("F1", "requirements", Path("F1.md"), "supplier onboarding checklist for buyers")

    def tearDown(self) -> None:
        self.env.stop()
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def _run_bulk_block(self, table: _FakeOptimizeTable) -> None:
        self.broker._table = table
        self.broker.fts_ready = True
        self.broker.lancedb_degraded_reason = ""
        with self.broker.deferred_saves(optimize=True):
            self.broker._lance_writes_pending = True  # injects: the block wrote LanceDB rows

    def test_optimize_panic_is_caught_and_fts_is_rebuilt(self) -> None:
        table = _PanickingOptimizeTable(panic_on=("optimize",))
        self._run_bulk_block(table)  # completes: the panic does not escape
        self.assertEqual(table.calls, ["drop:text_idx", "optimize", "create_fts"])
        self.assertIn("PanicException", self.broker.lancedb_degraded_reason)
        self.assertIn("optimize", self.broker.lancedb_degraded_reason)
        self.assertTrue(self.broker.fts_ready)
        self.assertIn("text_idx", table.indexes)
        hits = self.broker.retrieve("supplier onboarding checklist", "specs", limit=5)
        self.assertEqual([hit["artifact_id"] for hit in hits], ["F1"])

    def test_drop_panic_is_caught_and_the_sequence_goes_on(self) -> None:
        table = _PanickingOptimizeTable(panic_on=("drop",))
        self._run_bulk_block(table)
        self.assertEqual(table.calls, ["drop:text_idx", "optimize", "create_fts"])
        self.assertIn("PanicException", self.broker.lancedb_degraded_reason)
        self.assertTrue(self.broker.fts_ready)

    def test_rebuild_panic_degrades_fts_and_next_connect_heals(self) -> None:
        table = _PanickingOptimizeTable(panic_on=("create_fts",))
        self._run_bulk_block(table)
        self.assertFalse(self.broker.fts_ready)
        self.assertIn("PanicException", self.broker.lancedb_degraded_reason)
        hits = self.broker.retrieve("supplier onboarding checklist", "specs", limit=5)
        self.assertEqual([hit["artifact_id"] for hit in hits], ["F1"])
        table.panic_on = ()
        self.broker._ensure_indexes(replace=False)  # what the next connect runs
        self.assertTrue(self.broker.fts_ready)

    def test_plain_optimize_path_also_survives_a_panic(self) -> None:
        table = _PanickingOptimizeTable(panic_on=("optimize",))
        with mock.patch.object(memory_module, "lancedb_needs_fts_rebuild", return_value=False):  # injects: the plain path
            self._run_bulk_block(table)
        self.assertEqual(table.calls, ["optimize"])
        self.assertIn("PanicException", self.broker.lancedb_degraded_reason)

    def test_index_stats_panic_does_not_abort_the_pass(self) -> None:
        table = _FakeOptimizeTable()
        self.broker._table = table
        self.broker.lancedb_degraded_reason = ""
        with mock.patch.object(table, "count_rows", side_effect=PanicException("stats panicked"), create=True):
            with self.broker.deferred_saves():  # not forced: the due check reads the stats
                self.broker._lance_writes_pending = True  # injects: the block wrote LanceDB rows
        self.assertIn("PanicException", self.broker.lancedb_degraded_reason)
        hits = self.broker.retrieve("supplier onboarding checklist", "specs", limit=5)
        self.assertEqual([hit["artifact_id"] for hit in hits], ["F1"])

    def test_keyboard_interrupt_is_not_swallowed(self) -> None:
        table = _FakeOptimizeTable()
        table.fts_failures = 0
        with mock.patch.object(table, "optimize", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self._run_bulk_block(table)

    def test_panic_detection(self) -> None:
        self.assertTrue(memory_module.is_lance_panic(PanicException("x")))
        self.assertFalse(memory_module.is_lance_panic(KeyboardInterrupt()))
        self.assertFalse(memory_module.is_lance_panic(SystemExit(1)))
        self.assertFalse(memory_module.is_lance_panic(GeneratorExit()))


class OptimizePolicyTests(unittest.TestCase):
    """Final review: optimize only past a write threshold (or when forced); the FTS
    drop/rebuild workaround on every lancedb version until 0.40 is proven safe (I-1)."""

    def test_threshold_is_a_share_of_the_table_capped_and_floored(self) -> None:
        self.assertEqual(lance_optimize_threshold(0), memory_module.LANCE_OPTIMIZE_FLOOR_ROWS)
        self.assertEqual(lance_optimize_threshold(100), memory_module.LANCE_OPTIMIZE_FLOOR_ROWS)
        self.assertEqual(lance_optimize_threshold(2_000), 200)
        self.assertEqual(lance_optimize_threshold(100_000), memory_module.LANCE_OPTIMIZE_MIN_ROWS)

    def test_fts_rebuild_workaround_runs_on_every_version(self) -> None:
        """I-1 owner's ruling: the plain-optimize path is disabled, including on the 0.40.0 pin."""
        self.assertIsNone(memory_module.LANCE_PLAIN_OPTIMIZE_VERSION)
        for version in ("0.33.0", "0.39.9", "0.40.0", "1.2.0", "not-a-version"):
            self.assertTrue(lancedb_needs_fts_rebuild(version), version)

    def test_version_gate_mechanism_still_works_when_enabled(self) -> None:
        with mock.patch.object(memory_module, "LANCE_PLAIN_OPTIMIZE_VERSION", (0, 40)):
            self.assertTrue(lancedb_needs_fts_rebuild("0.33.0"))
            self.assertTrue(lancedb_needs_fts_rebuild("0.39.9"))
            self.assertFalse(lancedb_needs_fts_rebuild("0.40.0"))
            self.assertFalse(lancedb_needs_fts_rebuild("1.2.0"))
            self.assertTrue(lancedb_needs_fts_rebuild("not-a-version"))  # unknown: keep the safe path

    def test_plain_optimize_on_lancedb_040(self) -> None:
        broker = ContextBroker.__new__(ContextBroker)  # injects: a bare broker whose only state is the fake table
        table = _FakeOptimizeTable()
        table.fts_failures = 0
        broker._table = table
        broker.fts_ready = True
        broker.lancedb_degraded_reason = ""
        broker._lance_writes_pending = True
        broker._lance_rows_written = 3
        with mock.patch.object(memory_module, "lancedb_needs_fts_rebuild", return_value=False):  # injects: the >= 0.40 path
            broker._optimize_lancedb()
        self.assertEqual(table.calls, ["optimize"])
        self.assertTrue(broker.fts_ready)
        self.assertFalse(broker._lance_writes_pending)
        self.assertEqual(broker._lance_rows_written, 0)


class SmallWriteRecallJsonTests(unittest.TestCase):
    """A small write (below the optimize threshold) is retrievable at once (JSON backend)."""

    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        self.env = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        self.env.start()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["init", "LSWJ", "--brief-version", "1"]), 0)

    def tearDown(self) -> None:
        self.env.stop()
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def test_small_write_is_found_by_its_only_term(self) -> None:
        broker = ContextBroker("LSWJ")
        with broker.deferred_saves():
            for n in range(1, 6):
                broker.index_artifact(f"B{n}", "requirements", Path(f"B{n}.md"), f"baseline approval note {n}")
        with broker.deferred_saves():
            broker.index_artifact("NEW", "requirements", Path("NEW.md"), "the zanzibarquux ledger rule")
        hits = ContextBroker("LSWJ").retrieve("zanzibarquux", "specs", limit=3)
        self.assertEqual(hits[0]["artifact_id"], "NEW")


class JsonScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        self.env = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        self.env.start()
        self.assertEqual(main(["init", "LSCOPE", "--brief-version", "1"]), 0)

    def tearDown(self) -> None:
        self.env.stop()
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def test_records_carry_scope_and_validity(self) -> None:
        broker = ContextBroker("LSCOPE")
        broker.index_artifact("S1", "requirements", Path("S1.md"), "scope check text for the memory")
        artifact = next(a for a in broker.data["artifacts"] if a["artifact_id"] == "S1")
        chunks = [c for c in broker.data["chunks"] if c["artifact_id"] == "S1"]
        self.assertTrue(chunks)
        for record in (artifact, *chunks):
            self.assertEqual(record["scope"], {"client_id": None})
            self.assertEqual(record["valid_from"], record["indexed_at"])
            self.assertIsNone(record["invalid_at"])
            self.assertIsNone(record["superseded_by"])
        # Persisted, not only in memory.
        stored = ContextBroker("LSCOPE")
        self.assertEqual(stored.data["chunks"][-1]["scope"], {"client_id": None})

    def test_client_id_is_stored_when_given(self) -> None:
        broker = ContextBroker("LSCOPE")
        broker.index_artifact("S2", "requirements", Path("S2.md"), "client scoped text", client_id="CL-1")
        chunk = next(c for c in broker.data["chunks"] if c["artifact_id"] == "S2")
        self.assertEqual(chunk["scope"], {"client_id": "CL-1"})



@unittest.skipUnless(HAS_LANCEDB, "lancedb not installed")
class LanceIndexTests(unittest.TestCase):
    project = "LIX"

    @classmethod
    def setUpClass(cls) -> None:
        cls.old_cwd = Path.cwd()
        cls.temp = Path(tempfile.mkdtemp())
        os.chdir(cls.temp)
        cls.env = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "lancedb"})
        cls.env.start()
        assert main(["init", cls.project, "--brief-version", "1"]) == 0
        cls.broker = ContextBroker(cls.project)
        assert cls.broker.backend == "lancedb-hybrid", cls.broker.lancedb_degraded_reason
        with cls.broker.deferred_saves():
            cls._index("ACC", "La Inscripción del alumno se confirma por correo.", trace_ids=["ACC", "RU-010"])
            cls._index("T1", "approval workflow for invoices", trace_ids=["T1", "RU-001"])
            cls._index("T2", "approval workflow for refunds", trace_ids=["T2", "RU-002"])
            cls._index("T3", "approval workflow for payments", trace_ids=["T3", "RU-001", "RU-002"])

    @classmethod
    def tearDownClass(cls) -> None:
        cls.env.stop()
        os.chdir(cls.old_cwd)
        shutil.rmtree(cls.temp, ignore_errors=True)

    @classmethod
    def _index(cls, artifact_id: str, text: str, broker: ContextBroker | None = None, **kwargs) -> bool:
        return (broker or cls.broker).index_artifact(
            artifact_id=artifact_id,
            artifact_type="requirements",
            source_path=Path(f"{artifact_id}.md"),
            text=text,
            **kwargs,
        )

    def _lance_chunk_ids(self, broker: ContextBroker, artifact_id: str) -> list[str]:
        rows = broker._table.search().where(f"artifact_id = '{artifact_id}'").select(["chunk_id"]).limit(None).to_list()
        return sorted(row["chunk_id"] for row in rows)

    def test_schema_has_list_trace_ids_and_new_columns(self) -> None:
        import pyarrow as pa

        schema = self.broker._table.schema
        self.assertTrue(pa.types.is_list(schema.field("trace_ids").type))
        for name in ("client_id", "valid_from", "invalid_at", "superseded_by"):
            self.assertIn(name, schema.names)

    def test_current_schema_table_is_opened_not_rebuilt(self) -> None:
        with mock.patch.object(ContextBroker, "_create_lance_table") as rebuild:  # injects: spy, no state; asserts no rebuild
            again = ContextBroker(self.project)
        rebuild.assert_not_called()
        self.assertEqual(again.backend, "lancedb-hybrid")
        self.assertTrue(again.fts_ready)

    def test_reindex_with_fewer_chunks_leaves_no_orphans(self) -> None:
        self._index("SHRINK", LONG_TEXT)
        self.assertGreater(len(self._lance_chunk_ids(self.broker, "SHRINK")), 1)
        self._index("SHRINK", "now a single short chunk")
        json_ids = sorted(c["chunk_id"] for c in self.broker.data["chunks"] if c["artifact_id"] == "SHRINK")
        self.assertEqual(len(json_ids), 1)
        self.assertEqual(self._lance_chunk_ids(self.broker, "SHRINK"), json_ids)

    def test_indexes_exist(self) -> None:
        kinds = {}
        for index in self.broker._table.list_indices():
            for column in index.columns:
                kinds[column] = str(index.index_type).lower()
        self.assertIn("fts", kinds.get("text", ""))
        for column in ("status", "artifact_type", "domain", "language"):
            self.assertIn("bitmap", kinds.get(column, ""), column)
        self.assertIn("label", kinds.get("trace_ids", ""))

    def test_accent_folded_fts(self) -> None:
        rows = self.broker._table.search("inscripcion", query_type="fts").limit(5).to_list()
        self.assertIn("ACC", {row["artifact_id"] for row in rows})

    def test_trace_id_filter_parity_json_and_lance(self) -> None:
        lance = sorted(r["chunk_id"] for r in self.broker.retrieve("approval workflow", "specs", limit=10, trace_id="RU-001"))
        self.assertEqual(self.broker.last_candidate_source, "lancedb-ann")
        candidates = self.broker._lancedb_candidates("approval workflow", limit=20, trace_id="RU-001")
        self.assertEqual({cid.split("::")[0] for cid in candidates}, {"T1", "T3"})
        json_broker = ContextBroker(self.project)
        json_broker._table = None
        json_ids = sorted(r["chunk_id"] for r in json_broker.retrieve("approval workflow", "specs", limit=10, trace_id="RU-001"))
        self.assertEqual(lance, json_ids)
        self.assertEqual({cid.split("::")[0] for cid in lance}, {"T1", "T3"})

    def test_optimize_once_per_forced_bulk_block(self) -> None:
        with mock.patch.object(self.broker._table, "optimize") as spy:
            with self.broker.deferred_saves(optimize=True):
                with self.broker.deferred_saves():
                    self._index("OPT1", "first bulk artifact")
                self._index("OPT2", "second bulk artifact")
                spy.assert_not_called()
            self.assertEqual(spy.call_count, 1)
            self._index("OPT3", "single write outside a bulk block")
            self.assertEqual(spy.call_count, 1)
            with self.broker.deferred_saves():
                pass  # no LanceDB rows written: no optimize
            self.assertEqual(spy.call_count, 1)

    def test_small_block_skips_optimize_large_block_runs_it(self) -> None:
        with mock.patch.object(self.broker._table, "optimize") as spy:
            with self.broker.deferred_saves():
                self._index("SMALL1", "a small write below the threshold")
            spy.assert_not_called()
            with mock.patch.object(memory_module, "LANCE_OPTIMIZE_FLOOR_ROWS", 2), \
                    mock.patch.object(memory_module, "LANCE_OPTIMIZE_MIN_ROWS", 2):  # injects: a tiny threshold
                with self.broker.deferred_saves():
                    self._index("BIG1", "first write of a block past the threshold")
                    self._index("BIG2", "second write of a block past the threshold")
            self.assertEqual(spy.call_count, 1)

    def test_small_write_without_optimize_is_found_by_fts(self) -> None:
        """Recall: rows written after the last FTS build are still searched (lance flat-scans unindexed rows)."""
        with mock.patch.object(self.broker._table, "optimize") as spy:
            with self.broker.deferred_saves():
                self._index("ZQX", "the quokkavelluto ledger rule for small writes")
            spy.assert_not_called()
        rows = self.broker._table.search("quokkavelluto", query_type="fts").limit(5).to_list()
        self.assertEqual({row["artifact_id"] for row in rows}, {"ZQX"})
        fresh = ContextBroker(self.project)
        hits = fresh.retrieve("quokkavelluto", "specs", limit=3)
        self.assertEqual(fresh.last_candidate_source, "lancedb-ann")
        self.assertEqual(hits[0]["artifact_id"], "ZQX")
        self.assertIn("fts", hits[0]["why_retrieved"].lower())

    def test_bulk_rewrites_do_not_panic_optimize(self) -> None:
        """0.53.0: in-place updates then a bulk-pass optimize must not print a Rust panic.

        What prevents it is `_optimize_lancedb` dropping the FTS index, running optimize()
        and rebuilding FTS (lance-index 7.0.0 panics merging updated rows into the inverted
        index, with or without positions); FTS without positions is part of the recipe.
        """
        # A fresh table: on lancedb 0.33 with positions this flow panicked every time (lance-index 7.0.0).
        self.assertEqual(main(["init", "LPAN", "--brief-version", "1"]), 0)
        broker = ContextBroker("LPAN")
        texts = {f"PAN{i}": f"panic check artifact {i} about supplier invoices and approvals" for i in range(1, 10)}
        with broker.deferred_saves():
            for artifact_id, text in texts.items():
                self._index(artifact_id, text, broker=broker)

        def rewrite() -> None:
            with broker.deferred_saves(optimize=True):  # forced: a small block would skip optimize
                for artifact_id in list(texts)[:5]:
                    self._index(artifact_id, texts[artifact_id] + " rewritten in place", broker=broker)

        broker.lancedb_degraded_reason = ""
        captured = capture_stderr_fd(rewrite)
        self.assertNotIn("panicked", captured)
        self.assertNotIn("optimize unavailable", broker.lancedb_degraded_reason)
        hits = broker.retrieve("rewritten in place supplier invoices", "specs", limit=10)
        self.assertTrue({h["artifact_id"] for h in hits} & set(list(texts)[:5]))

    def test_old_schema_table_is_migrated_from_json(self) -> None:
        import lancedb  # type: ignore

        project = "LMIG"
        self.assertEqual(main(["init", project, "--brief-version", "1"]), 0)
        first = ContextBroker(project)
        self._index("M1", "legacy widget catalogue for the migration check", broker=first, trace_ids=["M1", "RU-007"])
        # Rewrite the table with the 0.52 shape: comma-string trace_ids, none of the new columns.
        old_rows = []
        for row in first._table.search().limit(None).to_list():
            row = {k: v for k, v in row.items() if k not in {"client_id", "valid_from", "invalid_at", "superseded_by", "_distance"}}
            row["trace_ids"] = ",".join(row["trace_ids"] or [])
            old_rows.append(row)
        db = lancedb.connect(str(first.lance_dir))
        db.create_table(first.table_name, data=old_rows, mode="overwrite")
        self.assertEqual(str(db.open_table(first.table_name).schema.field("trace_ids").type), "string")

        migrated = ContextBroker(project)
        self.assertEqual(migrated.backend, "lancedb-hybrid", migrated.lancedb_degraded_reason)
        import pyarrow as pa

        self.assertTrue(pa.types.is_list(migrated._table.schema.field("trace_ids").type))
        json_ids = sorted(c["chunk_id"] for c in migrated.data["chunks"] if c["artifact_id"] == "M1")
        self.assertEqual(self._lance_chunk_ids(migrated, "M1"), json_ids)
        hits = migrated.retrieve("widget catalogue", "specs", trace_id="RU-007")
        self.assertTrue(hits)
        self.assertEqual(migrated.last_candidate_source, "lancedb-ann")
        self.assertEqual(hits[0]["artifact_id"], "M1")


if __name__ == "__main__":
    unittest.main()
