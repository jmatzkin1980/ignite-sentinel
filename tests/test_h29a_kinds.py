"""H29a Task 10a (spec §3.1-§3.3, §3.6, §5, §8): the kind of a source comes from its folder, is stored on its row at
registration, and nothing routes by substrings of a path (FO-01, FO-02, FO-03).

One workspace per class (the synthetic Compras / supplier registration project PROV_ALTA), built once with real commands;
the tests read it. Expected paths are v2 literals.
"""
from __future__ import annotations

import ast
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.guide_paths import ROOT
from tests.h29a_support import FX, INPUTS, PA, JsonBackend, drop, ingest_request, init_project, ok, registry, row_paths

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

SAD = "# SAD as-is del alta de proveedores\n\nEl sistema actual valida el CUIT del proveedor contra el padron antes del alta.\n"
CHANGE_REQUEST = "change_modify_request_en.md"
CHANGE_ANSWERS = "change_modify_scope_en.md"


def _row(rows: list[dict], tail: str) -> dict:
    found = [r for r in rows if any(p.endswith(tail) for p in row_paths(r))]
    assert len(found) == 1, (tail, [row_paths(r) for r in rows])
    return found[0]


class KindsWorkspace(unittest.TestCase):
    """PROV_ALTA with a request dropped and ingested in place, an as-is SAD dropped and passed again from outside, a
    change CHG-001 with an outside baseline, two dropped change files and outside answers, and a dropped regulation."""

    folder: Path
    outside: Path

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.folder = Path(tempfile.mkdtemp(prefix="sentinel_h29a_kinds_"))
        cls.outside = Path(tempfile.mkdtemp(prefix="sentinel_h29a_kinds_out_"))
        cls._old = Path.cwd()
        os.chdir(cls.folder)
        try:
            cls.build()
        except BaseException:
            os.chdir(cls._old)
            shutil.rmtree(cls.folder, ignore_errors=True)
            shutil.rmtree(cls.outside, ignore_errors=True)
            raise

    @classmethod
    def tearDownClass(cls) -> None:
        os.chdir(cls._old)
        shutil.rmtree(cls.folder, ignore_errors=True)
        shutil.rmtree(cls.outside, ignore_errors=True)
        super().tearDownClass()

    @classmethod
    def build(cls) -> None:
        base = cls.base = init_project()
        cls.request = ingest_request(base)
        drop(base, "1_sources/technology/sad-asis.md", SAD)
        drop(base, "1_sources/regulations/norma-alta-proveedor.md", INPUTS / "norma-alta-proveedor.md")
        ok("sync", PA)
        (cls.outside / "sad-asis-copia.md").write_text(SAD, encoding="utf-8")  # the same SAD, passed from outside
        cls.reloaded = ok("sources", PA, "--load", str(cls.outside / "sad-asis-copia.md"), "--role", "linea_de_base").json
        shutil.copy(FX / CHANGE_REQUEST, cls.outside / CHANGE_REQUEST)
        cls.change = ok("ingest", PA, "--source", str(cls.outside / CHANGE_REQUEST), "--change").json["change_id"]
        (cls.outside / "relevamiento.md").write_text("# Relevamiento\n\nEl alta se registra hoy en el ERP de Compras.\n",
                                                     encoding="utf-8")
        cls.baseline = ok("sources", PA, "--load", str(cls.outside / "relevamiento.md"), "--role", "linea_de_base",
                          "--change", cls.change).json
        home = f"4_changes/{cls.change}/1_sources"
        drop(base, f"{home}/design/prototipo-alta.md", "# Prototipo del alta\n\nPantalla de alta con CUIT y razon social.\n")
        drop(base, f"{home}/technology/arquitectura.md", "# Arquitectura\n\nEl portal llama al servicio de proveedores.\n")
        drop(base, f"{home}/design/mockup-erp.md", "# Captura del ERP\n\nAsi se ve hoy la pantalla de alta en el ERP.\n")
        ok("sync", PA)
        cls.override = ok("sources", PA, "--load", str(base / home / "design" / "mockup-erp.md"), "--role", "linea_de_base",
                          "--change", cls.change).json
        shutil.copy(FX / CHANGE_ANSWERS, cls.outside / CHANGE_ANSWERS)
        ok("resolve-gaps", PA, "--source", str(cls.outside / CHANGE_ANSWERS), "--change", cls.change)
        cls.rows = registry()


class TestKindsByFolder(KindsWorkspace):
    def test_drop_registers_in_place(self) -> None:
        """A file dropped in `1_sources/<kind>/` is the source: no Sentinel copy, its row has that one path."""
        row = _row(self.rows, "1_sources/technology/sad-asis.md")
        self.assertEqual([p.replace("\\", "/").rsplit("/", 3)[-3:] for p in row["paths"]],
                         [["1_sources", "technology", "sad-asis.md"]])
        self.assertEqual(row["copies"], [])
        self.assertEqual((row["kind"], self.base.joinpath("1_sources", "technology").is_dir()), ("technology", True))
        request = _row(self.rows, "1_sources/request/request_alta_en.md")
        self.assertEqual(len(request["paths"]), 1)
        self.assertEqual(request["copies"], [])
        self.assertEqual(sorted(p.name for p in (self.base / "1_sources" / "request").iterdir()), ["request_alta_en.md"])

    def test_outside_copy_of_dropped_file_reuses_row(self) -> None:
        """Review Focus 4: the same content passed from outside is the dropped file's row; no second copy."""
        row = _row(self.rows, "1_sources/technology/sad-asis.md")
        self.assertEqual(self.reloaded["source_id"], row["id"])
        self.assertTrue(self.reloaded["reused"])
        self.assertNotIn("sad-asis-copia.md", [p.name for p in (self.base / "1_sources" / "technology").iterdir()])
        self.assertFalse(any("sad-asis-copia" in p for r in self.rows for p in row_paths(r)))

    def test_role_defaults_kind_for_outside_file(self) -> None:
        """`--load x --role linea_de_base --change CHG-001` from outside: copied once into `1_sources/technology/` (the
        as-is baseline is project context shared by every change, spec §5; the role is the change's)."""
        self.assertTrue(self.baseline["path"].endswith(f"projects/{PA}/1_sources/technology/relevamiento.md"),
                        self.baseline["path"])
        row = next(r for r in self.rows if r["id"] == self.baseline["source_id"])
        self.assertEqual((row["kind"], row["role"], row["authority"]), ("technology", "linea_de_base", "built"))
        self.assertEqual(row["paths"], [self.baseline["path"]])
        self.assertFalse((self.base / "4_changes" / self.change / "1_sources" / "technology" / "relevamiento.md").exists())

    def test_change_folder_default_role(self) -> None:
        """In `4_changes/CHG-001/1_sources/design/` a file gets `diseno_nuevo`; in `technology/` it gets no role."""
        design = _row(self.rows, f"4_changes/{self.change}/1_sources/design/prototipo-alta.md")
        self.assertEqual((design["kind"], design.get("role")), ("design", "diseno_nuevo"))
        tech = _row(self.rows, f"4_changes/{self.change}/1_sources/technology/arquitectura.md")
        self.assertEqual((tech["kind"], tech.get("role")), ("technology", None))
        project_tech = _row(self.rows, "1_sources/technology/sad-asis.md")
        self.assertEqual(project_tech["kind"], "technology")

    def test_kind_and_role_are_orthogonal(self) -> None:
        """`--role` overrides the folder's default role; the kind stays the folder's."""
        row = _row(self.rows, f"4_changes/{self.change}/1_sources/design/mockup-erp.md")
        self.assertEqual(self.override["source_id"], row["id"])
        self.assertEqual((row["kind"], row["role"]), ("design", "linea_de_base"))
        self.assertNotIn("role_origin", row)

    def test_change_request_and_answers_live_in_the_change(self) -> None:
        """Deferred to 10a (H29-30): the change's request copy and its answers are the change's own sources."""
        home = self.base / "4_changes" / self.change / "1_sources"
        self.assertEqual([p.name for p in (home / "request").iterdir()], [CHANGE_REQUEST])
        self.assertEqual([p.name for p in (home / "answers").iterdir()], [CHANGE_ANSWERS])
        self.assertFalse((self.base / "1_sources" / "answers").exists() and any((self.base / "1_sources" / "answers").iterdir()))
        self.assertEqual(sorted(p.name for p in (self.base / "1_sources" / "request").iterdir()), ["request_alta_en.md"])
        answers = _row(self.rows, f"4_changes/{self.change}/1_sources/answers/{CHANGE_ANSWERS}")
        self.assertEqual((answers["kind"], answers["events"][0]["via"]), ("answers", "gap_resolved"))

    def test_regulations_and_the_ingested_request_count_in_product(self) -> None:
        """Deferred to 10a: `regulations` feeds Product (a ruling, see slicing.py), and a request dropped in place and
        ingested still counts in the Product snapshot (0.5x counted the original, the copy was apart)."""
        from sentinel.compilers.slicing import domain_context_snapshot

        snapshot = domain_context_snapshot(PA)["domains"]
        product = [item["path"] for item in snapshot["Product"]["files"]]
        self.assertIn("1_sources/regulations/norma-alta-proveedor.md", product)
        self.assertIn("1_sources/request/request_alta_en.md", product)
        # the as-is SAD plays a change role (linea_de_base): kept out of every domain by role, never by folder
        self.assertFalse(any(item["path"] == "1_sources/technology/sad-asis.md"
                             for domain in snapshot.values() for item in domain["files"]))

    def test_by_baseline_accepts_1_sources_and_aliased_legacy_path(self) -> None:
        """Ruling R1: a by_baseline citation names a file under `1_sources/` (project or change), or a 0.5x path that
        `/migrate` kept as the alias of a registered row."""
        from sentinel.changes import validate_baseline_citation
        from sentinel.core.paths import workspace_path
        from sentinel.source_registry import attach_alias, find_row
        from sentinel.sources import load_source_manifest, save_source_manifest

        base = workspace_path(PA)
        quote = '"El alta se registra hoy en el ERP de Compras."'
        relative = "1_sources/technology/relevamiento.md"
        self.assertIsNone(validate_baseline_citation(base, PA, self.change, f"`{relative}` {quote}"))
        outside = validate_baseline_citation(base, PA, self.change, f"`2_work/gaps.md` {quote}")
        self.assertIn("1_sources/", outside or "")
        legacy = "00_raw/06_baseline/relevamiento.md"
        manifest = load_source_manifest(PA)
        attach_alias(find_row(manifest, self.baseline["source_id"]), f"workspaces/{PA}/{legacy}")  # what /migrate keeps
        save_source_manifest(PA, manifest)
        self.assertIsNone(validate_baseline_citation(base, PA, self.change, f"`{legacy}` {quote}"))
        self.assertIsNotNone(validate_baseline_citation(base, PA, self.change, f"`00_raw/06_baseline/otro.md` {quote}"))


class TestReclassifyKeepsReferences(unittest.TestCase):
    """Review 10a (Important 1): `/sources --id F-NN --kind K` moves the file; the graph and the state follow it."""

    def test_moved_files_leave_no_dangling_reference(self) -> None:
        from sentinel.discovery.channels import raw_input_text
        from tests.test_guide_scenarios_project import cli, workdir

        with workdir():
            base = init_project()
            ingest_request(base)
            drop(base, "1_sources/nota.md", "# Nota\n\nEl alta pide el CUIT del proveedor.\n")
            ok("sync", PA)
            rows = registry()
            note = _row(rows, "1_sources/nota.md")["id"]
            request = _row(rows, "1_sources/request/request_alta_en.md")["id"]
            ok("sources", PA, "--id", note, "--kind", "conversations")
            ok("sources", PA, "--id", request, "--kind", "product")
            self.assertTrue((base / "1_sources" / "conversations" / "nota.md").is_file())
            self.assertTrue((base / "1_sources" / "product" / "request_alta_en.md").is_file())
            findings = json.loads(cli("health", PA).out)["findings"]
            self.assertFalse([f for f in findings if "does not exist" in f], findings)
            self.assertIn((FX / "request_alta_en.md").read_text(encoding="utf-8").splitlines()[0], raw_input_text(base))
            moved = next(r for r in registry() if r["id"] == request)
            self.assertTrue(moved["paths"][0].endswith("1_sources/product/request_alta_en.md"), moved["paths"])


class TestReviewEdges(unittest.TestCase):
    """Review 10a, minors 4-7: each in its own small workspace."""

    def setUp(self) -> None:
        from tests.test_guide_scenarios_project import workdir

        self._work = workdir()
        self._work.__enter__()
        self.addCleanup(self._work.__exit__, None, None, None)
        self.base = init_project()
        self.outside = Path(tempfile.mkdtemp(prefix="sentinel_h29a_edges_out_"))
        self.addCleanup(shutil.rmtree, self.outside, True)

    def open_change(self) -> str:
        shutil.copy(FX / CHANGE_REQUEST, self.outside / CHANGE_REQUEST)
        return ok("ingest", PA, "--source", str(self.outside / CHANGE_REQUEST), "--change").json["change_id"]

    def test_a_kind_for_a_file_already_in_1_sources_is_reported_not_applied(self) -> None:
        from tests.test_guide_scenarios_project import cli

        ingest_request(self.base)
        note = drop(self.base, "1_sources/meetings/acta.md", "# Acta\n\nSe acordo validar el CUIT.\n")
        res = cli("sync", PA, "--source", str(note), "--kind", "conversations")
        self.assertEqual(res.code, 0, res.err)
        self.assertIn("--kind conversations", res.err)
        self.assertIn("--kind conversations", json.loads(res.out)["kind_notice"])
        self.assertIn(f"/sources {PA} --id", res.err)
        self.assertEqual(_row(registry(), "1_sources/meetings/acta.md")["kind"], "meetings")

    def test_an_unsorted_source_is_cited_by_no_cross(self) -> None:
        from sentinel.crosses.claims import cross_sources

        change = self.open_change()
        loose = drop(self.base, "1_sources/prototipo-suelto.md", "# Prototipo\n\nPantalla de alta.\n")
        placed = drop(self.base, f"4_changes/{change}/1_sources/design/prototipo.md", "# Prototipo\n\nPantalla de alta v2.\n")
        unsorted_id = ok("sources", PA, "--load", str(loose), "--role", "diseno_nuevo", "--change", change).json["source_id"]
        design_id = ok("sources", PA, "--load", str(placed), "--role", "diseno_nuevo", "--change", change).json["source_id"]
        self.assertEqual(next(r for r in registry() if r["id"] == unsorted_id)["kind"], "unsorted")
        diseno = cross_sources(PA, change)["diseno"]
        self.assertIn(design_id, diseno)
        self.assertNotIn(unsorted_id, diseno)

    def test_project_reuse_never_lands_on_a_change_file(self) -> None:
        from sentinel.core.state import read_state

        change = self.open_change()
        shutil.copy(FX / CHANGE_REQUEST, self.outside / "pedido-proyecto.md")  # the same text, as the project's request
        ok("ingest", PA, "--source", str(self.outside / "pedido-proyecto.md"))
        raw = str(read_state(PA)["artifacts"]["raw_input"])
        self.assertNotIn("4_changes", raw)
        self.assertTrue((self.base / "1_sources" / "request" / "pedido-proyecto.md").is_file(), raw)
        self.assertEqual([p.name for p in (self.base / "4_changes" / change / "1_sources" / "request").iterdir()],
                         [CHANGE_REQUEST])

    def test_a_request_dropped_in_another_change_folder_is_refused(self) -> None:
        from tests.test_guide_scenarios_project import cli

        dropped = drop(self.base, f"4_changes/CHG-002/1_sources/request/{CHANGE_REQUEST}", FX / CHANGE_REQUEST)
        res = cli("ingest", PA, "--source", str(dropped), "--change")
        self.assertEqual(res.code, 4, res.err)
        self.assertIn("CHG-002", res.err)
        self.assertIn("CHG-001", res.err)
        self.assertFalse((self.base / "4_changes" / "CHG-001").exists() and any((self.base / "4_changes" / "CHG-001").rglob("*.md")))
        self.assertEqual(registry(), [])


class TestNoSubstringRouting(unittest.TestCase):
    def test_no_substring_routing_left(self) -> None:
        """The path-guessing tables and functions of 0.5x are gone from `sentinel/` (spec §3.2.4)."""
        gone = {"change_route", "change_target_dir", "routed_source_kind", "KIND_BY_FOLDER", "ROLE_FOLDERS", "_ROLE_BY_KIND",
                "REPO_INPUT_DIRS", "WORKSPACE_INPUT_DIRS"}
        found = []
        for path in sorted((ROOT / "sentinel").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                name = (node.name if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else node.id if isinstance(node, ast.Name)
                        else node.attr if isinstance(node, ast.Attribute) else None)
                if name in gone:
                    found.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno} {name}")
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
