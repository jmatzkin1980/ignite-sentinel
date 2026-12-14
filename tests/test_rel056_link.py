"""R-b (0.56.0), Task 6: `/sources PROJECT --link L-NN` (spec section 6).

A project follows a document of its client's library through its own F-NN row, pinned by hash. The row is cited, crossed
and indexed like an own source; a library file the project did not link is out of evidence scope; a hand-edited linked
file is a candidate version, never silent evidence; `/export` bundles the linked files (the redacted file only).
Synthetic Compras domain only: client COMPRAS, projects PROV_ALTA and PROV_PORTAL. The canary secret is assembled at run time.
"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

from tests.h29a_support import (
    CLIENT, FX, PA, PORTAL, JsonBackend, cli, ingest_request, init_project, ok, project_dir, registry, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

CANARY = "-".join(("Qx9", "Proveedores", "42"))
CHANGE_REQUEST = "change_modify_request_en.md"
SAD = "# SAD del alta\n\nEl alta de proveedores valida el CUIT contra el padron fiscal antes de registrar.\n"
SAD_V2 = SAD + "\nVersion 2: el alta tambien valida el rubro comercial del proveedor.\n"
OTHER = "# Politica de rubros\n\nLos rubros regulados exigen una habilitacion municipal vigente.\n"
EDITED = "# SAD del alta\n\nEl alta de proveedores NO valida nada: texto editado a mano sin confirmar.\n"
LIBRARY = Path("workspaces") / CLIENT / "library"


def _write(name: str, text: str) -> Path:
    path = Path("outside") / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path.resolve()


def _setup(*extra: str) -> Path:
    base = init_project(PA, "--client", CLIENT, client=CLIENT)
    ingest_request(base, PA)
    for project in extra:
        ingest_request(init_project(project, "--client", CLIENT, client=CLIENT), project)
    return base


def _add(name: str, text: str, kind: str = "technology") -> dict:
    return ok("library", CLIENT, "--add", str(_write(name, text)), "--kind", kind).json["library_row"]


def _manifest(project: str) -> dict:
    return json.loads((project_dir(project, CLIENT) / ".sentinel" / "state" / "source_manifest.json").read_text(encoding="utf-8"))


def _assume(project: str, quote: str) -> int:
    payload = {"assumptions": [{"id": "ASM-LINK-1", "lens": "technical", "statement": "El alta valida contra el padron.",
                                "owner": "Technology Lead", "risk": "med", "justification": quote}]}
    path = Path("outside") / "assume.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return cli("assume", project, "--source", str(path.resolve())).code


class TestLink(unittest.TestCase):
    def test_link_opens_F_row_with_link_and_kind(self) -> None:
        with workdir():
            _setup()
            lrow = _add("sad.md", SAD)
            res = ok("sources", PA, "--link", "L-01")
            row = res.json["row"]
            self.assertEqual(res.json["source_id"], row["id"])
            self.assertEqual(row["kind"], "technology")
            self.assertEqual(row["hash"], lrow["hash"])
            self.assertEqual(row["paths"], lrow["paths"])
            self.assertEqual(row["link"], {"client_id": CLIENT, "library_id": "L-01", "path": lrow["paths"][0], "sha256": lrow["hash"]})
            self.assertEqual(row["events"][-1]["via"], "link")
            self.assertEqual(row["validity"], "current")
            self.assertFalse(res.json["reused"])
            # the library keeps its file where it is: the project got a row, not a copy
            self.assertFalse(list((project_dir(PA, CLIENT) / "1_sources" / "technology").glob("sad*")))
            self.assertEqual(sorted(p.name for p in (LIBRARY / "1_sources" / "technology").glob("*.md")), ["sad.md"])

    def test_link_twice_returns_same_row(self) -> None:
        with workdir():
            _setup()
            _add("sad.md", SAD)
            first = ok("sources", PA, "--link", "L-01").json
            again = ok("sources", PA, "--link", "L-01").json
            self.assertEqual(again["source_id"], first["source_id"])
            self.assertTrue(again["reused"])
            self.assertEqual(len([r for r in registry(PA) if r.get("link")]), 1)

    def test_link_superseded_L_refused_names_current(self) -> None:
        with workdir():
            _setup()
            _add("sad.md", SAD)
            ok("library", CLIENT, "--version", "L-01", str(_write("sad.md", SAD_V2)))
            before = _manifest(PA)
            res = cli("sources", PA, "--link", "L-01")
            self.assertEqual(res.code, 3)
            self.assertIn("L-02", res.err + res.out)
            self.assertEqual(_manifest(PA), before)
            self.assertEqual(cli("sources", PA, "--link", "L-09").code, 3)
            self.assertEqual(cli("sources", PA, "--link", "F-01").code, 3)
            self.assertEqual(ok("sources", PA, "--link", "L-02").json["library_id"], "L-02")

    def test_document_linked_by_two_projects_exists_once(self) -> None:
        with workdir():
            _setup(PORTAL)
            _add("sad.md", SAD)
            a = ok("sources", PA, "--link", "L-01").json["row"]
            b = ok("sources", PORTAL, "--link", "L-01").json["row"]
            self.assertEqual(a["link"]["sha256"], b["link"]["sha256"])
            self.assertEqual(a["link"]["path"], b["link"]["path"])
            self.assertEqual([p.name for p in (LIBRARY / "1_sources").rglob("*.md")], ["sad.md"])
            self.assertEqual(list(project_dir(PORTAL, CLIENT).rglob("sad*.md")), [])
            self.assertEqual(list(project_dir(PA, CLIENT).rglob("sad*.md")), [])

    def test_version_candidate_in_both_confirm_one_leaves_other_pending(self) -> None:
        with workdir():
            _setup(PORTAL)
            _add("sad.md", SAD)
            old_a = ok("sources", PA, "--link", "L-01").json["source_id"]
            old_b = ok("sources", PORTAL, "--link", "L-01").json["source_id"]
            res = ok("library", CLIENT, "--version", "L-01", str(_write("sad.md", SAD_V2)))
            cand_a, cand_b = res.json["candidates"][PA], res.json["candidates"][PORTAL]
            for project, old, cand in ((PA, old_a, cand_a), (PORTAL, old_b, cand_b)):
                rows = {r["id"]: r for r in registry(project)}
                self.assertEqual(rows[cand]["pending_version_of"], old)
                self.assertEqual(rows[cand]["link"]["library_id"], "L-02")
                self.assertEqual(rows[old]["validity"], "current")
            ok("sources", PA, "--id", old_a, "--superseded-by", cand_a)
            rows_a = {r["id"]: r for r in registry(PA)}
            self.assertEqual(rows_a[old_a]["validity"], "superseded")
            self.assertIsNone(rows_a[cand_a]["pending_version_of"])
            rows_b = {r["id"]: r for r in registry(PORTAL)}
            self.assertEqual(rows_b[old_b]["validity"], "current")
            self.assertEqual(rows_b[cand_b]["pending_version_of"], old_b)
            self.assertIn("L-02", (Path("workspaces") / CLIENT / "CLIENT.md").read_text(encoding="utf-8"))

    def test_link_with_change_and_role(self) -> None:
        with workdir():
            base = _setup()
            _add("sad.md", SAD)
            Path("outside").mkdir(exist_ok=True)
            shutil.copy(FX / CHANGE_REQUEST, Path("outside") / CHANGE_REQUEST)
            change = ok("ingest", PA, "--source", str(Path("outside").resolve() / CHANGE_REQUEST), "--change").json["change_id"]
            res = ok("sources", PA, "--link", "L-01", "--change", change, "--role", "baseline")
            self.assertEqual(res.json["role"], "linea_de_base")
            self.assertEqual(res.json["change_id"], change)
            state = json.loads((base / ".sentinel" / "state" / "state.json").read_text(encoding="utf-8"))
            self.assertIn(res.json["source_id"], state["changes"][change]["sources"])
            self.assertEqual(cli("sources", PA, "--link", "L-01", "--role", "request").code, 3)  # a request needs a change
            self.assertNotEqual(cli("sources", PA, "--link", "L-01", "--kind", "product").code, 0)  # --link takes only --change and --role

    def test_link_never_reuses_a_change_row_with_the_same_bytes(self) -> None:
        """R29: a library link is project scope; a change's row with identical text keeps its role and is not linked."""
        with workdir():
            _setup()
            Path("outside").mkdir(exist_ok=True)
            shutil.copy(FX / CHANGE_REQUEST, Path("outside") / CHANGE_REQUEST)
            change = ok("ingest", PA, "--source", str(Path("outside").resolve() / CHANGE_REQUEST), "--change").json["change_id"]
            change_row = next(r for r in registry(PA) if any(f"4_changes/{change}/" in p for p in r.get("paths") or []))
            _add("same.md", (FX / CHANGE_REQUEST).read_text(encoding="utf-8"), kind="product")
            res = ok("sources", PA, "--link", "L-01")
            self.assertNotEqual(res.json["source_id"], change_row["id"])
            after = next(r for r in registry(PA) if r["id"] == change_row["id"])
            self.assertFalse(after.get("link"))
            self.assertEqual(after.get("role"), change_row.get("role"))
            self.assertEqual(after.get("paths"), change_row.get("paths"))


class TestEvidence(unittest.TestCase):
    def test_linked_file_citation_resolves_and_unlinked_library_file_does_not(self) -> None:
        with workdir():
            _setup()
            _add("sad.md", SAD)
            _add("rubros.md", OTHER, "regulations")
            quote_linked = "El alta de proveedores valida el CUIT contra el padron fiscal antes de registrar."
            quote_unlinked = "Los rubros regulados exigen una habilitacion municipal vigente."
            self.assertEqual(_assume(PA, quote_linked), 3, "not linked yet: the library file is out of scope")
            ok("sources", PA, "--link", "L-01")
            self.assertEqual(_assume(PA, quote_linked), 0)
            self.assertEqual(_assume(PA, quote_unlinked), 3, "L-02 was never linked by this project")

    def test_a_library_file_linked_by_another_project_is_not_evidence_here(self) -> None:
        with workdir():
            _setup(PORTAL)
            _add("sad.md", SAD)
            ok("sources", PORTAL, "--link", "L-01")
            self.assertEqual(_assume(PA, "El alta de proveedores valida el CUIT contra el padron fiscal antes de registrar."), 3)
            self.assertEqual(_assume(PORTAL, "El alta de proveedores valida el CUIT contra el padron fiscal antes de registrar."), 0)

    def test_a_forged_link_to_a_file_outside_the_library_is_no_evidence(self) -> None:
        from sentinel.evidence_scope import linked_evidence_files
        from sentinel.workspace import workspace_path

        with workdir():
            base = _setup()
            _add("sad.md", SAD)
            ok("sources", PA, "--link", "L-01")
            secret = _write("privado.md", "# Privado\n\nTexto que no es de la biblioteca.\n")
            path = base / ".sentinel" / "state" / "source_manifest.json"
            manifest = json.loads(path.read_text(encoding="utf-8"))
            row = next(r for r in manifest["registry"] if r.get("link"))
            row["link"]["path"] = secret.as_posix()
            path.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(linked_evidence_files(workspace_path(PA)), [])
            row["link"].update(path=f"workspaces/{CLIENT}/library/.sentinel/state/library_manifest.json")
            path.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual(linked_evidence_files(workspace_path(PA)), [])

    def test_bare_sync_does_not_register_unlinked_library_files(self) -> None:
        with workdir():
            _setup()
            _add("sad.md", SAD)
            lrow = _add("rubros.md", OTHER, "regulations")
            ok("sources", PA, "--link", "L-01")
            before = {r["id"] for r in registry(PA)}
            ok("sync", PA)
            rows = registry(PA)
            self.assertEqual({r["id"] for r in rows}, before)
            self.assertFalse([r for r in rows if lrow["hash"] == r["hash"] or any("rubros" in p for p in r["paths"])])
            self.assertFalse([k for k in _manifest(PA)["sources"] if "rubros" in k])

    def test_hand_edited_library_file_is_a_candidate_not_evidence(self) -> None:
        with workdir():
            _setup()
            lrow = _add("sad.md", SAD)
            linked = ok("sources", PA, "--link", "L-01").json["row"]
            quote = "El alta de proveedores valida el CUIT contra el padron fiscal antes de registrar."
            from sentinel.evidence_scope import linked_evidence_files
            from sentinel.workspace import workspace_path

            library_file = Path(lrow["paths"][0])
            self.assertEqual([p.name for p in linked_evidence_files(workspace_path(PA))], ["sad.md"])
            library_file.write_text(EDITED, encoding="utf-8", newline="\n")
            self.assertEqual(linked_evidence_files(workspace_path(PA)), [])
            status = ok("status", PA)
            self.assertIn("candidate new version", json.dumps(status.json))
            self.assertIn(linked["id"], json.dumps(status.json))
            before = [r["id"] for r in registry(PA)]
            sync = ok("sync", PA)
            self.assertEqual([r["id"] for r in registry(PA)], before, "an edited library file opens no row")
            self.assertIn("candidate", json.dumps(sync.json).lower())
            row = next(r for r in registry(PA) if r["id"] == linked["id"])
            self.assertEqual(row["link"]["sha256"], lrow["hash"], "the pinned hash is what the row says")
            self.assertEqual(row["validity"], "current")
            # neither the pinned text nor the edited text is evidence until the BA confirms
            self.assertEqual(_assume(PA, quote), 3)
            self.assertEqual(_assume(PA, "NO valida nada: texto editado a mano sin confirmar."), 3)
            # restoring the file brings the evidence back
            library_file.write_text(SAD, encoding="utf-8", newline="\n")
            self.assertEqual(_assume(PA, quote), 0)

    def test_memory_chunk_of_linked_source_is_marked_linked(self) -> None:
        from sentinel.workspace import memory_path, read_json

        with workdir():
            _setup()
            _add("sad.md", SAD)
            row = ok("sources", PA, "--link", "L-01").json["row"]
            ok("reindex", PA)
            data = read_json(memory_path(PA), {})
            chunks = [c for c in data.get("chunks", []) if c.get("source_id") == row["id"]]
            self.assertTrue(chunks, "the linked row is indexed")
            for chunk in chunks:
                self.assertTrue(chunk["linked"])
                self.assertEqual(chunk["client_id"], CLIENT)
                self.assertEqual(chunk["kind"], "technology")
            own = [c for c in data.get("chunks", []) if c.get("source_id") and c["source_id"] != row["id"]]
            self.assertTrue(own)
            self.assertFalse(any(c.get("linked") for c in own))
            # a library file this project did not link is never indexed
            _add("rubros.md", OTHER, "regulations")
            ok("reindex", PA)
            texts = json.dumps(read_json(memory_path(PA), {}))
            self.assertNotIn("habilitacion municipal", texts)
            self.assertNotIn(str(Path.cwd().as_posix()), texts.replace("\\\\", "/"), "memory keeps no machine path of the library")


def _open_change(base: Path) -> str:
    Path("outside").mkdir(exist_ok=True)
    shutil.copy(FX / CHANGE_REQUEST, Path("outside") / CHANGE_REQUEST)
    return ok("ingest", PA, "--source", str(Path("outside").resolve() / CHANGE_REQUEST), "--change").json["change_id"]


class TestStaleLinkedReaders(unittest.TestCase):
    TOKEN = "".join(("TOKEN", "EDITADO", "SIN", "CONFIRMAR"))  # assembled at run time: the scanner reads the source

    def test_edited_linked_request_reaches_no_extraction_output_or_reader(self) -> None:
        from sentinel.extraction.inventory import _read_text
        from sentinel.source_versions import _read_row_text
        from sentinel.workspace import workspace_path

        with workdir():
            base = _setup()
            lrow = _add("pedido.md", "# Pedido compartido\n\nEl alta de proveedores exige validar el CUIT.\n", "request")
            change = _open_change(base)
            linked = ok("sources", PA, "--link", "L-01", "--change", change, "--role", "request").json["row"]
            key = linked["link"]["path"]
            ws = workspace_path(PA)
            self.assertIn("validar el CUIT", _read_text(ws, key) or "")
            Path(lrow["paths"][0]).write_text(f"# Pedido\n\nEl alta debe cumplir {self.TOKEN} siempre.\n", encoding="utf-8", newline="\n")
            self.assertIsNone(_read_text(ws, key))
            self.assertEqual(_read_row_text(linked), "")
            cli("extract", PA, "--change", change)
            seen = [p for p in ws.rglob("*") if p.is_file() and ".sentinel/cache" not in p.as_posix()
                    and self.TOKEN in p.read_bytes().decode("utf-8", "ignore")]
            self.assertEqual(seen, [])
            Path(lrow["paths"][0]).write_text("# Pedido compartido\n\nEl alta de proveedores exige validar el CUIT.\n", encoding="utf-8", newline="\n")
            self.assertIn("validar el CUIT", _read_text(ws, key) or "")

    def test_by_baseline_target_resolves_only_a_valid_link(self) -> None:
        from sentinel.changes import _baseline_target
        from sentinel.workspace import workspace_path

        with workdir():
            _setup()
            lrow = _add("sad.md", SAD)
            _add("rubros.md", OTHER, "regulations")
            ws = workspace_path(PA)
            key, other = lrow["paths"][0], _add("sad2.md", SAD_V2)["paths"][0]
            self.assertIsNone(_baseline_target(PA, ws, key), "not linked yet")
            ok("sources", PA, "--link", "L-01")
            found = _baseline_target(PA, ws, key)
            self.assertIsNotNone(found)
            self.assertTrue(found.is_file())
            self.assertIsNone(_baseline_target(PA, ws, other), "another library file the project did not link")
            Path(key).write_text(EDITED, encoding="utf-8", newline="\n")
            self.assertIsNone(_baseline_target(PA, ws, key), "stale")


class TestLibraryPathHelpers(unittest.TestCase):
    def test_workspace_relative_and_absolute_library_branches(self) -> None:
        from sentinel.core.paths import workspace_absolute, workspace_relative

        with workdir():
            _setup()
            key = f"workspaces/{CLIENT}/library/1_sources/technology/sad.md"
            absolute = (Path.cwd() / key).as_posix()
            self.assertEqual(workspace_relative(PA, absolute), key)
            self.assertEqual(workspace_relative(PA, "C:/other/checkout/" + key), key)
            self.assertEqual(workspace_relative(PA, key), key)
            self.assertEqual(workspace_absolute(PA, key), absolute)
            other = "workspaces/OTROCLIENTE/library/1_sources/product/x.md"
            self.assertEqual(workspace_relative(PA, other), other)
            self.assertEqual(workspace_absolute(PA, other), (Path.cwd() / other).as_posix())
            # a project path is untouched
            own = f"workspaces/{CLIENT}/projects/{PA}/1_sources/request/a.md"
            self.assertEqual(workspace_relative(PA, own), "1_sources/request/a.md")


class TestExport(unittest.TestCase):
    def test_export_bundles_linked_files_without_originals(self) -> None:
        with workdir():
            base = _setup()
            note = f"# Conexion\n\nEl batch lee el padron.\npassword={CANARY}\nLa validacion del CUIT va antes del alta.\n"
            _add("conexion.md", note)
            ok("sources", PA, "--link", "L-01")
            res = ok("export", PA, "--artifact", "gaps")
            exports = base / "3_deliverables" / "exports"
            bundled = exports / "linked" / "technology" / "conexion.md"
            self.assertTrue(bundled.is_file())
            self.assertNotIn(CANARY, bundled.read_text(encoding="utf-8"))
            index = (exports / "linked" / "LINKED.md").read_text(encoding="utf-8")
            row = next(r for r in registry(PA) if r.get("link"))
            for fragment in (row["id"], "L-01", row["link"]["sha256"], row["link"]["path"]):
                self.assertIn(fragment, index)
            listed = {Path(p).as_posix() for p in res.json["linked"]}
            self.assertIn(bundled.as_posix(), listed)
            for path in exports.rglob("*"):
                if path.is_file():
                    self.assertNotIn(CANARY, path.read_bytes().decode("utf-8", "ignore"), path.as_posix())
                    self.assertNotIn("originals", path.as_posix())

    def test_a_secret_in_a_linked_file_refuses_before_the_main_export_is_written(self) -> None:
        from unittest import mock

        from sentinel import export
        from sentinel.errors import GateRefusal

        real = export.assert_no_leaks

        def leaky(project_id, text, workspace, what):
            if what.startswith("export bundle of"):
                raise GateRefusal("a secret in a linked file")
            return real(project_id, text, workspace, what)

        with workdir():
            base = _setup()
            _add("sad.md", SAD)
            ok("sources", PA, "--link", "L-01")
            with mock.patch.object(export, "assert_no_leaks", leaky):
                res = cli("export", PA, "--artifact", "gaps")
            self.assertNotEqual(res.code, 0)
            exports = base / "3_deliverables" / "exports"
            self.assertEqual([p for p in exports.rglob("*") if p.is_file()], [], "nothing was written")

    def test_export_without_linked_rows_has_no_linked_folder(self) -> None:
        with workdir():
            base = _setup()
            res = ok("export", PA, "--artifact", "gaps")
            self.assertNotIn("linked", res.json)
            self.assertFalse((base / "3_deliverables" / "exports" / "linked").exists())

    def test_a_hand_edited_linked_file_is_not_bundled(self) -> None:
        with workdir():
            base = _setup()
            lrow = _add("sad.md", SAD)
            ok("sources", PA, "--link", "L-01")
            Path(lrow["paths"][0]).write_text(EDITED, encoding="utf-8", newline="\n")
            ok("export", PA, "--artifact", "gaps")
            exports = base / "3_deliverables" / "exports" / "linked"
            self.assertFalse((exports / "technology" / "sad.md").exists())
            self.assertIn("not bundled (stale)", (exports / "LINKED.md").read_text(encoding="utf-8"))


class TestLinkedNext(unittest.TestCase):
    """Final review I2: a hand-edited or missing library file is never fixed with `/sync --source` of the library path."""

    def test_next_for_a_hand_edited_linked_file_points_to_the_library(self) -> None:
        with workdir():
            _setup()
            lrow = _add("sad.md", SAD)
            ok("sources", PA, "--link", "L-01")
            Path(lrow["paths"][0]).write_text(EDITED, encoding="utf-8", newline="\n")
            step = ok("next", PA).json
            self.assertEqual(step["key"], "hand_edit")
            self.assertTrue(step["command"].startswith(f"/library {CLIENT} --version L-01 "), step["command"])
            self.assertNotIn("/sync", step["command"])
            self.assertNotIn("/sync", step["text"] if "text" in step else json.dumps(step))

    def test_a_missing_library_file_is_reported_by_status_and_next(self) -> None:
        with workdir():
            _setup()
            lrow = _add("sad.md", SAD)
            linked = ok("sources", PA, "--link", "L-01").json["row"]
            Path(lrow["paths"][0]).unlink()
            status = json.dumps(ok("status", PA).json)
            self.assertIn("has no library file", status)
            self.assertIn(linked["id"], status)
            step = ok("next", PA).json
            self.assertEqual(step["key"], "hand_edit")
            self.assertNotIn("/sync", step["command"])
            self.assertIn("missing", json.dumps(step))


if __name__ == "__main__":
    unittest.main()
