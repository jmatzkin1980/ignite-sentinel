"""H29a R-a (0.55.0) Task 11, spec section 8: the memory domain of a source comes from its row's kind, never its path.

One workspace per backend (JSON index, and LanceDB when it is installed), built once per class with real commands on
the synthetic Compras / supplier registration project: a request, an API contract in `technology/`, workshop minutes in
`meetings/`, a prior plan loaded with the role `plan_previo` and a change `CHG-001` with a prototype in its `design/`.
"""
from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from tests.h29a_support import INPUTS, OWN, PA, SharedBuild, cli, drop, ingest_request, init_project, ok, registry, row_with_path

PROTOTYPE = "4_changes/CHG-001/1_sources/design/prototipo-cola.md"
PEDIDO = (
    "# Pedido de cambio de Compras (synthetic)\n\n"
    "Agregar una cola de aprobaciones de proveedores: la Jefatura de Compras aprueba cada alta antes de activarla.\n"
)
PROTOTYPE_TEXT = (
    "# Prototipo de la cola de aprobaciones (synthetic)\n\n"
    "La pantalla lista las altas pendientes con CUIT, razon social y un boton aprobar o rechazar.\n"
)


def _has_lancedb() -> bool:
    try:
        import lancedb  # noqa: F401
    except ImportError:
        return False
    return True


def slash(text: object) -> str:
    return str(text or "").replace("\\", "/")


def path_of(chunk: dict) -> str:
    return slash(chunk.get("source_path") or chunk.get("file_path"))


class _MemoryByKind(SharedBuild):
    BACKEND = "json"

    @classmethod
    def _env(cls):
        patch = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"} if cls.BACKEND == "json" else {})
        return patch

    @classmethod
    def build(cls) -> None:
        with cls._env():
            if cls.BACKEND != "json":
                os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
            base = init_project()
            ingest_request(base)
            drop(base, "1_sources/technology/api-contract-proveedores.yaml.md", INPUTS / "api-contract-proveedores.yaml.md")
            drop(base, "1_sources/meetings/minuta-taller.md", INPUTS / "minuta-taller.md")
            outside = Path.cwd() / "outside"
            outside.mkdir()
            prior = drop(outside, "plan-previo-alta.md", INPUTS / "plan-previo-alta.md")
            pedido = drop(outside, "pedido.md", PEDIDO)
            ok("sources", PA, "--load", str(prior), "--role", "plan_previo")
            ok("ingest", PA, "--source", str(pedido), "--change")
            drop(base, PROTOTYPE, PROTOTYPE_TEXT)
            ok("sync", PA)
            ok("reindex", PA, "--full")

    def setUp(self) -> None:
        if self.BACKEND != "json" and not _has_lancedb():
            self.skipTest("lancedb is not installed (dual-mode runs only the JSON backend)")
        self.shared()
        patch = self._env()
        patch.start()
        self.addCleanup(patch.stop)
        if self.BACKEND != "json":
            os.environ.pop("SENTINEL_MEMORY_BACKEND", None)

    def retrieve(self, query: str, *options: str) -> list[dict]:
        return ok("retrieve", PA, "--query", query, "--workflow", "discovery", "--limit", "20", *options).json

    def hits(self, chunks: list[dict], tail: str) -> list[dict]:
        return [chunk for chunk in chunks if tail in path_of(chunk)]

    # --- the domain comes from the kind ---------------------------------------------------------------------------
    def test_api_contract_in_technology_is_technical(self) -> None:
        """H29-21 (Q07/Q08): an API contract dropped in `technology/` is found by the technical domain (synced, it is a
        graph node of type `change`: the node keeps its id and type, the domain is its kind's)."""
        chunks = self.retrieve("endpoint proveedores CUIT", "--domain", "technical")
        hits = self.hits(chunks, "1_sources/technology/api-contract-proveedores")
        self.assertTrue(hits, [path_of(c) for c in chunks])
        for chunk in hits:
            self.assertEqual((chunk["domain"], chunk["kind"]), ("technical", "technology"))

    def test_a_role_does_not_change_the_domain_of_the_kind(self) -> None:
        """A prior plan loaded with `plan_previo` lands in `product/`: domain business (the kind), role on the chunk."""
        chunks = self.retrieve("Release 1 formulario de alta cola de aprobaciones")
        hits = self.hits(chunks, "1_sources/product/plan-previo-alta")
        self.assertTrue(hits, [path_of(c) for c in chunks])
        for chunk in hits:
            self.assertEqual((chunk["kind"], chunk["role"], chunk["domain"]), ("product", "plan_previo", "business"))

    def test_change_material_takes_its_kind_and_carries_the_change(self) -> None:
        """No `change_context` domain any more: the prototype of CHG-001 is design material with `change_id`."""
        chunks = self.retrieve("pantalla altas pendientes aprobar rechazar")
        hits = self.hits(chunks, PROTOTYPE)
        self.assertTrue(hits, [path_of(c) for c in chunks])
        for chunk in hits:
            self.assertEqual((chunk["kind"], chunk["domain"], chunk["change_id"]), ("design", "design", "CHG-001"))
        self.assertNotIn("change_context", {c["artifact_type"] for c in self.retrieve("Compras proveedores alta")})

    # --- what each chunk says about where it came from -------------------------------------------------------------
    def test_chunk_metadata(self) -> None:
        rows = registry()
        cases = {
            "1_sources/technology/api-contract-proveedores.yaml.md": ("technology", None, None),
            "1_sources/meetings/minuta-taller.md": ("meetings", None, None),
            "1_sources/product/plan-previo-alta.md": ("product", "plan_previo", None),
            PROTOTYPE: ("design", row_with_path(rows, PROTOTYPE).get("role"), "CHG-001"),
        }
        chunks = self.retrieve("Compras proveedores alta CUIT aprobaciones endpoint plan taller pantalla", "--limit", "60")
        for tail, (kind, role, change) in cases.items():
            with self.subTest(source=tail):
                row = row_with_path(rows, tail)
                self.assertIsNotNone(row, tail)
                hits = self.hits(chunks, tail)
                self.assertTrue(hits, [path_of(c) for c in chunks])
                for chunk in hits:
                    for key in ("source_id", "kind", "role", "change_id", "client_id", "linked"):
                        self.assertIn(key, chunk)
                    self.assertEqual(
                        (chunk["source_id"], chunk["kind"], chunk["role"], chunk["change_id"], chunk["client_id"],
                         chunk["linked"]),
                        (row["id"], kind, role, change, OWN, False),
                    )

    def test_sentinel_outputs_carry_the_keys_without_a_source(self) -> None:
        """A graph node (a Sentinel output) is no source row: no source id nor kind; still the client and `linked`."""
        chunks = self.retrieve("Compras proveedores alta", "--limit", "60")
        outputs = [c for c in chunks if not c["artifact_id"].startswith("CTX-")]
        self.assertTrue(outputs)
        for chunk in outputs:
            self.assertEqual((chunk["client_id"], chunk["linked"]), (OWN, False))
            self.assertIn("source_id", chunk)
            self.assertIn("kind", chunk)

    # --- /retrieve --kind --change --client --------------------------------------------------------------------------
    def test_retrieve_filters_kind_change_client(self) -> None:
        query = ("Compras proveedores alta CUIT aprobaciones endpoint plan taller pantalla",)
        meetings = self.retrieve(*query, "--kind", "meetings")
        self.assertTrue(self.hits(meetings, "1_sources/meetings/minuta-taller.md"))
        self.assertEqual({c["kind"] for c in meetings}, {"meetings"})
        change = self.retrieve(*query, "--change", "chg-001")
        self.assertTrue(self.hits(change, PROTOTYPE))
        self.assertEqual({c["change_id"] for c in change}, {"CHG-001"})
        both = self.retrieve(*query, "--change", "CHG-001", "--kind", "design")
        self.assertEqual({path_of(c).split("4_changes/", 1)[-1] for c in both}, {PROTOTYPE.split("4_changes/", 1)[-1]})
        self.assertTrue(self.retrieve(*query, "--client", OWN))
        self.assertEqual(self.retrieve(*query, "--client", "COMPRAS"), [])
        pack = ok("retrieve", PA, "--query", query[0], "--workflow", "discovery", "--kind", "meetings", "--write-pack").json
        self.assertIn("minuta-taller", slash(pack))

    def test_retrieve_refuses_an_unknown_kind_or_change(self) -> None:
        res = cli("retrieve", PA, "--query", "alta", "--workflow", "discovery", "--kind", "minutes")
        self.assertNotEqual(res.code, 0)
        self.assertIn("meetings", res.err)
        res = cli("retrieve", PA, "--query", "alta", "--workflow", "discovery", "--change", "CHANGE-1")
        self.assertNotEqual(res.code, 0)
        self.assertIn("CHG-", res.err)

    # --- episodic timeline -------------------------------------------------------------------------------------------
    def test_episodic_types_by_kind(self) -> None:
        from sentinel.core import layout
        from sentinel.memory import EPISODIC_ARTIFACT_TYPES

        interactions = {layout.kinds()[kind].item_type for kind in ("answers", "meetings", "conversations")}
        self.assertEqual(EPISODIC_ARTIFACT_TYPES, {"change", "impact_report", "gap_resolution_report", "metabolism_log",
                                                   *interactions})
        self.assertNotIn("change_context", EPISODIC_ARTIFACT_TYPES)
        timeline = ok("retrieve", PA, "--timeline", "--limit", "50").json
        self.assertIn("minuta-taller", slash(timeline))


class TestMemoryByKindJson(_MemoryByKind):
    BACKEND = "json"


@unittest.skipUnless(_has_lancedb(), "lancedb is not installed (dual-mode runs only the JSON backend)")
class TestMemoryByKindLancedb(_MemoryByKind):
    BACKEND = "lancedb"


del _MemoryByKind  # only its subclasses run


class TestKindSpec(unittest.TestCase):
    def test_context_kind_spec_reads_the_kind_registry(self) -> None:
        from sentinel.core import layout
        from sentinel.memory import context_kind_spec

        self.assertEqual(context_kind_spec("technology"), ("technology_context", "technical"))
        self.assertEqual(context_kind_spec("product"), ("business_context", "business"))
        self.assertEqual(context_kind_spec("regulations"), ("compliance_context", "compliance"))
        for kind, spec in layout.kinds().items():
            self.assertEqual(context_kind_spec(kind), (spec.item_type, spec.domain))
        unsorted = layout.kinds()[layout.UNSORTED]
        self.assertEqual(context_kind_spec(None), (unsorted.item_type, unsorted.domain))
        self.assertEqual(context_kind_spec("not-a-kind"), (unsorted.item_type, unsorted.domain))

    def test_default_config_has_no_context_folders(self) -> None:
        """B5: the kind table replaces `memory.context_folders`, in either layout."""
        from sentinel.core import layout
        from sentinel.workspace import default_config

        for name in ("v2", "legacy"):
            with self.subTest(layout=name), layout.active(name):
                config = default_config("PROV_ALTA")
                self.assertNotIn("context_folders", config)
                self.assertIn("embedding: local-hash", config)


if __name__ == "__main__":
    unittest.main()
