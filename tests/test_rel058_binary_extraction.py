"""0.58.0 (T2, owner ruling A2): the text of a non-text source is its stored extraction, and every reader uses it.

- Promoting a binary (`.docx`) into the client library extracts its text (`library/.sentinel/state/extracted/<L-NN>.md`).
  One library-aware reader (`library.linked_text`) serves every linked-file consumer: memory, PRD composition,
  backlog refinement, assumptions, by_baseline and the export bundle. The extraction counts only while its
  `from_hash` is the binary's hash; without a valid one the binary still adds nothing (fail closed).
- The export ships the redacted extraction as text, never the binary.
- A project `.docx` row is indexed through its extraction, keyed to the row's file, so retire follows the row.
- The unredacted originals (`.sentinel/cache/originals`) never reach memory (JSON or LanceDB), the KB ledger or an export.

Synthetic Compras / supplier-registration fixtures only (client COMPRAS, project PROV_ALTA). Secrets assembled at run time.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import unittest
from pathlib import Path
from unittest import mock

from tests.h29a_support import (
    CLIENT, PA, JsonBackend, cli, ingest_request, init_project, make_docx, ok, project_dir, registry, row_with_path,
    workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

CANARY = "-".join(("Qx9", "Proveedores", "42"))
QUOTE = "El relevamiento confirma que Compras valida el CUIT del proveedor contra el padron fiscal."
LIBRARY = Path("workspaces") / CLIENT / "library"


def _backends() -> list[str]:
    try:
        import lancedb  # noqa: F401
    except ImportError:
        return ["json"]
    return ["json", "lancedb"]


def _backend_env(backend: str):
    patch = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"} if backend == "json" else {})
    return patch


def _client_project() -> Path:
    base = init_project(PA, "--client", CLIENT, client=CLIENT)
    ingest_request(base, PA)
    return base


def _promoted_docx(base: Path) -> tuple[dict, dict]:
    """A `.docx` registered in the project, then promoted: (project row, library row)."""
    make_docx(base / "1_sources" / "technology" / "relevamiento.docx", ["Relevamiento del alta", QUOTE])
    ok("sync", PA)
    row = row_with_path(registry(PA), "1_sources/technology/relevamiento.docx")
    res = ok("library", CLIENT, "--promote", PA, row["id"])
    return res.json["project_row"], res.json["library_row"]


def _library_docx() -> dict:
    """A `.docx` dropped in `library/1_sources/technology/` and registered where it is (its text never was the project's)."""
    path = make_docx(LIBRARY / "1_sources" / "technology" / "relevamiento.docx", ["Relevamiento del alta", QUOTE])
    return ok("library", CLIENT, "--add", str(path.resolve()), "--kind", "technology").json["library_row"]


def _linked_docx() -> tuple[dict, dict]:
    """The library `.docx`, linked by the project: (project row, library row)."""
    lrow = _library_docx()
    return ok("sources", PA, "--link", lrow["id"]).json["row"], lrow


def _assume(quote: str) -> int:
    payload = {"assumptions": [{"id": "ASM-DOCX-1", "lens": "technical", "statement": "El alta valida el CUIT.",
                                "owner": "Technology Lead", "risk": "med", "justification": quote}]}
    path = Path("outside") / "assume.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return cli("assume", PA, "--source", str(path.resolve())).code


def _stale(extraction: Path) -> None:
    """The stored extraction now claims to come from other bytes."""
    text = extraction.read_text(encoding="utf-8")
    extraction.write_text(re.sub(r'"from_hash": "[^"]*"', '"from_hash": "0000"', text, count=1), encoding="utf-8")


def _memory_texts(base: Path) -> str:
    """Every file of the memory folder (JSON and the LanceDB table files), read as text."""
    found = []
    for path in (base / ".sentinel" / "cache" / "memory").rglob("*"):
        if path.is_file():
            found.append(path.read_bytes().decode("utf-8", "ignore"))
    return "\n".join(found)


def _retrieved(query: str) -> list[dict]:
    return ok("retrieve", PA, "--query", query, "--workflow", "discovery").json


def _row_chunks(row_id: str) -> list[dict]:
    """The retrieved chunks of the source row itself carrying the quote (Sentinel outputs may quote it too)."""
    return [c for c in _retrieved("padron fiscal CUIT relevamiento proveedor")
            if c.get("source_id") == row_id and QUOTE in str(c.get("text", ""))]


def _stored_row_chunks(row_id: str) -> list[dict]:
    """The chunks memory.json keeps for the row (any status)."""
    from sentinel.workspace import memory_path, read_json

    return [c for c in read_json(memory_path(PA), {}).get("chunks", []) if c.get("source_id") == row_id]


def _docx_chunks() -> list[dict]:
    """The chunks memory.json keeps for the .docx file, whoever indexed it (a /sync node or the source pass)."""
    from sentinel.workspace import memory_path, read_json

    return [c for c in read_json(memory_path(PA), {}).get("chunks", [])
            if str(c.get("source_path", "")).endswith("relevamiento.docx")]


def _rebuild_memory() -> None:
    """Memory is a rebuildable aid: drop it and rebuild it from the workspace."""
    shutil.rmtree(project_dir(PA, CLIENT if (Path("workspaces") / CLIENT).is_dir() else "_own") / ".sentinel" / "cache" / "memory",
                  ignore_errors=True)
    ok("reindex", PA, "--full")


class TestPromotedBinary(unittest.TestCase):
    def test_promote_extracts_the_binary_text_into_the_library(self) -> None:
        from sentinel.library import linked_text
        from sentinel.workspace import workspace_path

        with workdir():
            base = _client_project()
            project_row, lrow = _promoted_docx(base)
            self.assertTrue(lrow["paths"][0].endswith("relevamiento.docx"))  # the binary itself is in the library
            extraction = LIBRARY / ".sentinel" / "state" / "extracted" / f"{lrow['id']}.md"
            self.assertTrue(extraction.is_file())
            row = next(r for r in registry(PA) if r["id"] == project_row["id"])
            self.assertIn(QUOTE, linked_text(workspace_path(PA), row) or "")
            ok("reindex", PA)
            self.assertTrue(_row_chunks(project_row["id"]), "the promoted .docx is retrieved through its extraction")

    def test_linked_docx_is_evidence_for_prd_refinement_and_assumptions(self) -> None:
        from sentinel.assumptions import assumption_grounding_text
        from sentinel.backlog.refinement import backlog_refinement_evidence_text
        from sentinel.prd import composition_evidence_text
        from sentinel.workspace import workspace_path

        with workdir():
            _client_project()
            ws = workspace_path(PA)
            lrow = _library_docx()
            # control: not linked yet, the library document is out of this project's evidence
            self.assertNotIn(QUOTE, assumption_grounding_text(ws))
            self.assertNotIn(QUOTE, composition_evidence_text(ws))
            self.assertNotIn(QUOTE, backlog_refinement_evidence_text(ws))
            self.assertEqual(_assume(QUOTE), 3)
            ok("sources", PA, "--link", lrow["id"])
            self.assertIn(QUOTE, assumption_grounding_text(ws))
            self.assertIn(QUOTE, composition_evidence_text(ws))
            self.assertIn(QUOTE, backlog_refinement_evidence_text(ws))
            self.assertEqual(_assume(QUOTE), 0)

    def test_linked_docx_is_indexed_and_retrieved_in_both_backends(self) -> None:
        for backend in _backends():
            with self.subTest(backend=backend), workdir(), _backend_env(backend):
                if backend != "json":
                    os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
                base = _client_project()
                project_row, _lrow = _linked_docx()
                ok("reindex", PA)
                chunks = _row_chunks(project_row["id"])
                self.assertTrue(chunks, "the linked .docx is retrieved through its extraction")
                self.assertTrue(all(c.get("linked") for c in chunks))
                self.assertNotIn("word/document.xml", _memory_texts(base))  # never the binary's bytes

    def test_stale_library_extraction_is_not_used(self) -> None:
        from sentinel.assumptions import assumption_grounding_text
        from sentinel.workspace import workspace_path

        with workdir():
            _client_project()
            _project_row, lrow = _linked_docx()
            _stale(LIBRARY / ".sentinel" / "state" / "extracted" / f"{lrow['id']}.md")
            self.assertNotIn(QUOTE, assumption_grounding_text(workspace_path(PA)))
            self.assertEqual(_assume(QUOTE), 3)
            _rebuild_memory()
            self.assertEqual(_stored_row_chunks(_project_row["id"]), [])
            self.assertEqual(_docx_chunks(), [])

    def test_promote_rollback_removes_the_extraction(self) -> None:
        from sentinel import sources

        with workdir():
            base = _client_project()
            make_docx(base / "1_sources" / "technology" / "relevamiento.docx", ["Relevamiento del alta", QUOTE])
            ok("sync", PA)
            row = row_with_path(registry(PA), "1_sources/technology/relevamiento.docx")
            real = sources.save_source_manifest
            calls = []

            def flaky(project_id, manifest):
                calls.append(1)
                if len(calls) == 1:
                    raise RuntimeError("boom")
                return real(project_id, manifest)

            with mock.patch.object(sources, "save_source_manifest", flaky):
                self.assertEqual(cli("library", CLIENT, "--promote", PA, row["id"]).code, 1)
            extracted = LIBRARY / ".sentinel" / "state" / "extracted"
            self.assertEqual([p.name for p in extracted.rglob("*")] if extracted.exists() else [], [])
            self.assertTrue((base / "1_sources" / "technology" / "relevamiento.docx").is_file())

    def test_by_baseline_reads_the_linked_extraction(self) -> None:
        from sentinel.changes import validate_baseline_citation
        from sentinel.workspace import workspace_path

        with workdir():
            _client_project()
            _project_row, lrow = _linked_docx()
            ws = workspace_path(PA)
            # the role check is not what this test is about: the content read is
            with mock.patch("sentinel.changes._baseline_row_finding", return_value=None):  # injects: a baseline role, so the test is about the content read
                self.assertIsNone(validate_baseline_citation(ws, PA, "CHG-001", f'`{lrow["paths"][0]}` "{QUOTE}"'))
                missing = validate_baseline_citation(ws, PA, "CHG-001", f'`{lrow["paths"][0]}` "Una frase que el relevamiento no dice nunca."')
                self.assertIn("literal", missing or "")
                _stale(LIBRARY / ".sentinel" / "state" / "extracted" / f"{lrow['id']}.md")
                self.assertIsNotNone(validate_baseline_citation(ws, PA, "CHG-001", f'`{lrow["paths"][0]}` "{QUOTE}"'))


class TestLinkedExport(unittest.TestCase):
    def test_export_carries_the_extraction_text_never_the_binary(self) -> None:
        with workdir():
            base = _client_project()
            _project_row, lrow = _linked_docx()
            # a linked text file with the same stem in the same kind: the two bundled files never collide
            notes = Path("outside") / "relevamiento.md"
            notes.parent.mkdir(exist_ok=True)
            notes.write_text("# Notas del relevamiento\n\nNotas en texto del alta de proveedores.\n", encoding="utf-8")
            text_row = ok("library", CLIENT, "--add", str(notes.resolve()), "--kind", "technology").json["library_row"]
            ok("sources", PA, "--link", text_row["id"])
            res = ok("export", PA, "--artifact", "gaps")
            exports = base / "3_deliverables" / "exports"
            bundled = exports / "linked" / "technology" / f"relevamiento.{lrow['id']}.md"
            self.assertTrue(bundled.is_file())
            self.assertIn(QUOTE, bundled.read_text(encoding="utf-8"))
            self.assertNotIn("sentinel-extraction", bundled.read_text(encoding="utf-8"))  # the header stays in state
            text_copy = exports / "linked" / "technology" / Path(text_row["paths"][0]).name
            self.assertIn("Notas en texto", text_copy.read_text(encoding="utf-8"))
            self.assertNotEqual(text_copy, bundled)
            self.assertEqual([p for p in exports.rglob("*.docx")], [])
            listed = {Path(p).as_posix() for p in res.json["linked"]}
            self.assertIn(bundled.as_posix(), listed)
            self.assertIn(text_copy.as_posix(), listed)
            index = (exports / "linked" / "LINKED.md").read_text(encoding="utf-8")
            self.assertIn("extraction", index)
            self.assertIn(f"linked/technology/relevamiento.{lrow['id']}.md", index)

    def test_a_linked_binary_without_a_valid_extraction_is_not_bundled(self) -> None:
        with workdir():
            base = _client_project()
            _project_row, lrow = _linked_docx()
            _stale(LIBRARY / ".sentinel" / "state" / "extracted" / f"{lrow['id']}.md")
            ok("export", PA, "--artifact", "gaps")
            exports = base / "3_deliverables" / "exports"
            self.assertEqual([p.name for p in (exports / "linked").rglob("relevamiento.*")], [])
            self.assertIn("not bundled", (exports / "linked" / "LINKED.md").read_text(encoding="utf-8"))

    def test_export_skipping_a_non_utf8_linked_file_is_reported(self) -> None:
        with workdir():
            base = _client_project()
            from sentinel.core.hashing import file_content_hash

            source = Path("outside") / "catalogo.txt"
            source.parent.mkdir(exist_ok=True)
            source.write_text("Catalogo de rubros: fabricacion y logistica.\n", encoding="utf-8")
            lrow = ok("library", CLIENT, "--add", str(source.resolve()), "--kind", "product").json["library_row"]
            ok("sources", PA, "--link", lrow["id"])
            # `/library` refuses a non-UTF-8 file, so the pinned file is made one by hand (a legacy encoding) and the
            # pin follows it: the export still cannot check it for secrets, so it is not bundled, and LINKED.md says so
            library_file = Path(lrow["paths"][0])
            library_file.write_bytes("Catalogo de rubros: fabricaci\xf3n y log\xedstica.\n".encode("latin-1"))
            manifest_path = base / ".sentinel" / "state" / "source_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            next(r for r in manifest["registry"] if r.get("link"))["link"]["sha256"] = file_content_hash(library_file)
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            ok("export", PA, "--artifact", "gaps")
            exports = base / "3_deliverables" / "exports"
            index = (exports / "linked" / "LINKED.md").read_text(encoding="utf-8")
            line = next(entry for entry in index.splitlines() if lrow["id"] in entry)
            self.assertIn("not bundled", line)
            self.assertFalse((exports / "linked" / "product" / library_file.name).exists())


class TestProjectBinaryIndexing(unittest.TestCase):
    def _docx_project(self) -> tuple[Path, dict]:
        base = init_project()
        ingest_request(base)
        make_docx(base / "1_sources" / "technology" / "relevamiento.docx", ["Relevamiento del alta", QUOTE])
        ok("sync", PA)
        return base, row_with_path(registry(), "1_sources/technology/relevamiento.docx")

    def test_docx_row_extraction_is_indexed_and_retrieved(self) -> None:
        for backend in _backends():
            with self.subTest(backend=backend), workdir(), _backend_env(backend):
                if backend != "json":
                    os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
                _base, row = self._docx_project()
                ok("reindex", PA)
                chunks = _row_chunks(row["id"])
                self.assertTrue(chunks, "the .docx row is retrieved through its extraction")
                self.assertEqual({c.get("kind") for c in chunks}, {"technology"})
                self.assertTrue(all(str(c.get("source_path", "")).endswith("relevamiento.docx") for c in chunks))

    def test_retired_row_extraction_leaves_memory(self) -> None:
        for backend in _backends():
            with self.subTest(backend=backend), workdir(), _backend_env(backend):
                if backend != "json":
                    os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
                _base, row = self._docx_project()
                ok("reindex", PA)
                self.assertTrue(_row_chunks(row["id"]))
                ok("sources", PA, "--id", row["id"], "--retire", "--reason", "documento cargado por error")
                ok("reindex", PA)
                self.assertFalse(_row_chunks(row["id"]))
                self.assertEqual({c.get("status") for c in _stored_row_chunks(row["id"])}, {"retired"})  # marked, never served
                ok("reindex", PA, "--full")
                self.assertFalse(_row_chunks(row["id"]))

    def test_stale_project_extraction_is_not_indexed(self) -> None:
        from sentinel.secrets_scan import extraction_path

        with workdir():
            base, row = self._docx_project()
            _stale(extraction_path(base, row["id"]))
            _rebuild_memory()
            self.assertEqual(_stored_row_chunks(row["id"]), [])
            self.assertEqual(_docx_chunks(), [])


class TestOriginalsNeverLeak(unittest.TestCase):
    """The extraction readers never open `.sentinel/cache/originals`: a binary with a secret leaves its original in the
    cache, and neither memory (both backends), the KB ledger, a promote nor an export carries it."""

    def test_binary_original_never_reaches_memory_kb_or_export(self) -> None:
        marker = "Linea exclusiva del original binario de Compras"
        for backend in _backends():
            with self.subTest(backend=backend), workdir(), _backend_env(backend):
                if backend != "json":
                    os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
                base = _client_project()
                make_docx(base / "1_sources" / "technology" / "conexion.docx",
                          ["Conexion del batch", f"password={CANARY}", marker])
                make_docx(base / "1_sources" / "technology" / "relevamiento.docx", ["Relevamiento del alta", QUOTE])
                ok("sync", PA)
                originals = base / ".sentinel" / "cache" / "originals"
                self.assertTrue([p for p in originals.rglob("conexion.docx")])  # control: the original is kept
                row = row_with_path(registry(PA), "1_sources/technology/relevamiento.docx")
                ok("library", CLIENT, "--promote", PA, row["id"])
                ok("reindex", PA, "--full")
                memory = _memory_texts(base)
                self.assertTrue(_stored_row_chunks(row["id"]))  # control: the extraction is indexed
                self.assertNotIn(CANARY, memory)
                self.assertNotIn("/originals/", memory.replace("\\\\", "/").replace("\\", "/"))
                kb = base / ".sentinel" / "state" / "discovery" / "knowledge_pieces.json"
                if kb.is_file():
                    self.assertNotIn(CANARY, kb.read_text(encoding="utf-8"))
                    self.assertNotIn("originals", kb.read_text(encoding="utf-8"))
                ok("export", PA, "--artifact", "gaps")
                for path in (base / "3_deliverables").rglob("*"):
                    if path.is_file():
                        self.assertNotIn(CANARY, path.read_bytes().decode("utf-8", "ignore"), path.as_posix())
                        self.assertNotIn("originals", path.as_posix())
                self.assertFalse((LIBRARY / ".sentinel" / "cache" / "originals").exists())


def _library_tree_text() -> str:
    """Every file of the client library, cache included, read as text."""
    return "\n".join(p.read_bytes().decode("utf-8", "ignore") for p in LIBRARY.rglob("*") if p.is_file())


class TestPromoteRedaction(unittest.TestCase):
    """Fix round 1 (security review): what a promote writes to the client-wide library is redacted for every project."""

    def test_a_docx_with_a_secret_is_promoted_only_as_its_redacted_text(self) -> None:
        for backend in _backends():
            with self.subTest(backend=backend), workdir(), _backend_env(backend):
                if backend != "json":
                    os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
                base = _client_project()
                make_docx(base / "1_sources" / "technology" / "conexion.docx", ["Conexion del batch", f"password={CANARY}", QUOTE])
                ok("sync", PA)
                row = row_with_path(registry(PA), "1_sources/technology/conexion.docx")  # the binary's path is an alias
                res = ok("library", CLIENT, "--promote", PA, row["id"])
                self.assertTrue(res.json["library_row"]["paths"][0].endswith("conexion.md"))
                self.assertNotIn(CANARY, _library_tree_text())
                self.assertIn(QUOTE, _library_tree_text())  # control: the document's text did reach the library
                ok("reindex", PA, "--full")
                self.assertTrue(_stored_row_chunks(row["id"]))  # control: indexed
                self.assertNotIn(CANARY, _memory_texts(base))
                ok("export", PA, "--artifact", "gaps")
                bundled = list((base / "3_deliverables" / "exports" / "linked").rglob("*.md"))
                self.assertTrue([p for p in bundled if QUOTE in p.read_text(encoding="utf-8")])
                for path in bundled:
                    self.assertNotIn(CANARY, path.read_text(encoding="utf-8"), path.as_posix())

    def test_a_binary_the_project_allowlisted_a_secret_in_is_refused(self) -> None:
        from sentinel.secrets_scan import fingerprint

        with workdir():
            base = _client_project()
            (base / "secrets_allowlist.txt").write_text(f"{fingerprint(CANARY)}  # vendor sample key\n", encoding="utf-8")
            docx = make_docx(base / "1_sources" / "technology" / "conexion.docx", ["Conexion del batch", f"password={CANARY}", QUOTE])
            ok("sync", PA)
            row = row_with_path(registry(PA), "1_sources/technology/conexion.docx")
            self.assertTrue(docx.is_file(), "the project let the secret through: the binary is its own source")
            before = json.dumps(registry(PA), sort_keys=True)
            res = cli("library", CLIENT, "--promote", PA, row["id"])
            self.assertEqual(res.code, 3)
            self.assertIn("secret", res.err)
            self.assertIn(f"/library {CLIENT} --add", res.err)  # the redaction path to take
            self.assertTrue(docx.is_file())  # nothing moved
            self.assertEqual(json.dumps(registry(PA), sort_keys=True), before)
            self.assertNotIn(CANARY, _library_tree_text())  # no raw extraction, no copy
            self.assertFalse([p for p in (LIBRARY / "1_sources").rglob("*") if p.is_file()] if (LIBRARY / "1_sources").exists() else [])

    def _twin(self) -> tuple[dict, dict, Path]:
        """L-01 is a library .docx registered in place; the project holds the same bytes as its own row."""
        import shutil as _shutil

        base = _client_project()
        lrow = _library_docx()
        _shutil.copy(LIBRARY / "1_sources" / "technology" / "relevamiento.docx", base / "1_sources" / "technology" / "relevamiento.docx")
        ok("sync", PA)
        return row_with_path(registry(PA), "1_sources/technology/relevamiento.docx"), lrow, \
            LIBRARY / ".sentinel" / "state" / "extracted" / f"{lrow['id']}.md"

    def test_a_twin_promote_keeps_the_shared_valid_extraction(self) -> None:
        with workdir():
            row, lrow, extraction = self._twin()
            marked = extraction.read_text(encoding="utf-8") + "\nLinea que solo tiene la extraccion compartida.\n"
            extraction.write_text(marked, encoding="utf-8")  # still valid (same header): a rewrite would drop the line
            res = ok("library", CLIENT, "--promote", PA, row["id"])
            self.assertEqual(res.json["library_row"]["id"], lrow["id"])
            self.assertEqual(extraction.read_text(encoding="utf-8"), marked)

    def test_a_failed_twin_promote_restores_the_previous_extraction(self) -> None:
        from sentinel import sources

        with workdir():
            row, lrow, extraction = self._twin()
            _stale(extraction)  # a stale one is rewritten by the promote...
            stale = extraction.read_bytes()
            real = sources.save_source_manifest
            calls = []

            def flaky(project_id, manifest):
                calls.append(1)
                if len(calls) == 1:
                    raise RuntimeError("boom")
                return real(project_id, manifest)

            with mock.patch.object(sources, "save_source_manifest", flaky):  # injects: a failure after the rewrite
                self.assertEqual(cli("library", CLIENT, "--promote", PA, row["id"]).code, 1)
            self.assertEqual(extraction.read_bytes(), stale)  # ...and a failed promote puts it back
            ok("library", CLIENT, "--promote", PA, row["id"])
            self.assertNotEqual(extraction.read_bytes(), stale)
            self.assertIn(QUOTE, extraction.read_text(encoding="utf-8"))


class TestExtractionIds(unittest.TestCase):
    def test_only_row_ids_name_an_extraction(self) -> None:
        from sentinel.library import linked_text
        from sentinel.secrets_scan import extraction_path, read_extraction, stored_text
        from sentinel.workspace import workspace_path

        with workdir():
            base = _client_project()
            project_row, lrow = _linked_docx()
            docx = Path(lrow["paths"][0])
            for bad in ("../L-01", "L-01/../../x", "L-1", "X-01", "", "L-01.md"):
                with self.assertRaises(ValueError):
                    extraction_path(base, bad)
                self.assertIsNone(read_extraction(LIBRARY, bad, docx))
                self.assertIsNone(stored_text(LIBRARY, bad, docx))
            self.assertIsNotNone(read_extraction(LIBRARY, lrow["id"], docx))  # control
            manifest_path = base / ".sentinel" / "state" / "source_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            forged = next(r for r in manifest["registry"] if r["id"] == project_row["id"])
            forged["link"]["library_id"] = "../extracted/L-01"
            self.assertIsNone(linked_text(workspace_path(PA), forged))


if __name__ == "__main__":
    unittest.main()
