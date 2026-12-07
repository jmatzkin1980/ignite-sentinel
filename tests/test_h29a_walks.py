"""H29a R-a (0.55.0): the new workspace layout as an executable specification (spec 2026-12-05, sections 2, 3, 5, 7).

Each scenario runs real commands in a temporary folder (JSON memory index unless it says otherwise) and asserts the v2
paths as literals: `workspaces/_own/projects/PROV_ALTA/{1_sources,2_work,3_deliverables,4_changes,.sentinel}`. The domain
is the synthetic Compras / supplier registration project (client COMPRAS, projects PROV_ALTA and PROV_PORTAL).

Every class names its ledger id (`H29-15..H29-30`, `tests/guide_paths.py`) in `@expected_defect`: today the layout is the
0.5x one, so each scenario fails at the first v2 path it meets. The task that makes it pass removes the mark and sets the
ledger entry to `fixed` in the same commit. `/migrate` (H29-22, H29-23) lives in `tests/test_h29a_migrate.py`.

Names the scenarios had to choose where the spec says only "dated" or "a report" (later tasks align with them):
- the answer snapshot of `/resolve-gaps --source 2_work/X.md` is `1_sources/answers/<YYYY-MM-DD>-X.md` (stem kept);
- its report is `2_work/answer_reports/<YYYY-MM-DD>-X_gap_resolution_report.md` (named after the registered snapshot);
- the group of cross-reads in `/sources`, `/status` and README is headed `Sentinel readings`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.guide_paths import ROOT, expected_defect
from tests.h29a_support import (
    CLIENT, DATE_NAME, FX, INPUTS, KINDS, OWN, PA, PORTAL, REQUEST, SharedBuild, JsonBackend, cli, drop, fill_answers, files_under,
    ingest_request, init_project, json_text, load_json, make_docx, ok, outside_dir, project_dir, registry, row_paths, row_with_path, sha256, tree,
)
from tests.helpers import IDS_SCOPE_ANSWER, complete_extraction
from tests.inc9d_support import workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

EXPECTED_TREE = ROOT / "tests" / "fixtures" / "h29a" / "expected_tree.txt"
# Synthetic, assembled at run time so no credential-shaped literal is committed (R14, /doctor secret scan). The
# fixture `inputs/sad-asis.md` carries the `{{SECRET}}` placeholder; `sad_asis()` puts this value in its place.
SECRET = "-".join(("Zq7", "Compras", "81"))


def sad_asis() -> bytes:
    """The as-is SAD fixture with the synthetic secret in it, as the user would drop it."""
    return (INPUTS / "sad-asis.md").read_bytes().replace(b"{{SECRET}}", SECRET.encode("ascii"))
AUTHORITY = {  # spec 3.1: kind -> default authority (and the memory domain of its chunks)
    "request": "client_document", "answers": "client_document", "meetings": "minutes", "conversations": "interaction",
    "design": "prototype", "technology": "tech_lead", "regulations": "norm", "product": "client_document", "quality": "spec",
}


def via(row: dict) -> list[str]:
    return [str(event.get("via")) for event in row.get("events") or []]


def slash(text: str) -> str:
    return text.replace("\\", "/")


# --- H29-15 ----------------------------------------------------------------------------------------------------------
class TestInitDoors(unittest.TestCase):
    @expected_defect("H29-15")
    def test_init_creates_the_four_doors_and_the_nine_kind_folders(self) -> None:
        """`/init PROV_ALTA`: a project under `_own`, the user sees where to drop and no old numbered folder."""
        with workdir():
            ok("init", PA)
            base = project_dir()
            for folder in ("2_work", "3_deliverables", "4_changes", ".sentinel/state", *[f"1_sources/{k}" for k in KINDS]):
                self.assertTrue((base / folder).is_dir(), folder)
            for name in ("README.md", ".sentinel/state/state.json"):
                self.assertTrue((base / name).is_file(), name)
            self.assertEqual(load_json(base / ".sentinel" / "state" / "state.json").get("layout_version"), 2)
            self.assertEqual([p.name for p in base.iterdir() if re.match(r"^0\d_", p.name)], [])
            self.assertFalse((Path("workspaces") / PA).exists())


class TestGoldenWalkTree(SharedBuild):
    """`/init` + the whole walk leaves exactly the tree of `tests/fixtures/h29a/expected_tree.txt` (spec section 2)."""

    @classmethod
    def build(cls) -> None:
        base = init_project()
        ingest_request(base)
        ok("gaps", PA)
        gaps = base / "2_work" / "gaps.md"
        fill_answers(gaps)  # the BA answers inside the working file
        ok("resolve-gaps", PA, "--source", str(gaps))
        ok("brief", PA, "--profile", "UI", "--genesis", "greenfield")
        for command in ("specs", "backlog", "quality", "trace"):
            ok(command, PA)
        for artifact in ("gaps", "backlog"):
            ok("view", PA, "--artifact", artifact)
        ok("export", PA, "--artifact", "gaps", "--format", "interview")
        ok("export", PA, "--artifact", "brief", "--format", "md")

    @expected_defect("H29-15")
    def test_the_tree_is_the_golden_one(self) -> None:
        self.shared()
        expected = [line for line in EXPECTED_TREE.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
        actual = [re.sub(r"\d{4}-\d{2}-\d{2}-gaps", "{DATE}-gaps", line) for line in tree(project_dir())]
        self.assertEqual(sorted(actual), sorted(expected))

    @expected_defect("H29-15")
    def test_sources_hold_only_what_the_test_dropped_and_the_answer_snapshot(self) -> None:
        self.shared()
        found = files_under(project_dir() / "1_sources")
        self.assertEqual(len(found), 2, found)
        self.assertIn(f"request/{REQUEST}", found)
        snapshot = next(name for name in found if name.startswith("answers/"))
        self.assertRegex(snapshot, r"^answers/\d{4}-\d{2}-\d{2}-gaps\.md$")
        self.assertIn("Purchasing analysts enter the registrations", (project_dir() / "1_sources" / snapshot).read_text(encoding="utf-8"))


# --- H29-16 ----------------------------------------------------------------------------------------------------------
class TestKindByFolder(unittest.TestCase):
    @expected_defect("H29-16")
    def test_each_kind_folder_declares_kind_and_authority_and_sources_lists_nine_rows(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            drop(base, "1_sources/answers/respuesta-cliente.md", "Los analistas de Compras cargan las altas de proveedores.\n")
            drop(base, "1_sources/meetings/minuta-taller.md", INPUTS / "minuta-taller.md")
            drop(base, "1_sources/conversations/nota-ba.md", INPUTS / "nota-ba.md")
            drop(base, "1_sources/design/journey-alta.md", "# Journey del alta\n\nEl analista abre el formulario, carga el CUIT y envia el alta.\n")
            drop(base, "1_sources/technology/api-contract-proveedores.yaml.md", INPUTS / "api-contract-proveedores.yaml.md")
            drop(base, "1_sources/regulations/norma-alta-proveedor.md", INPUTS / "norma-alta-proveedor.md")
            drop(base, "1_sources/product/plan-previo-alta.md", INPUTS / "plan-previo-alta.md")
            drop(base, "1_sources/quality/estrategia-pruebas.md", INPUTS / "estrategia-pruebas.md")
            ok("sync", PA)
            rows = registry()
            self.assertEqual(len(rows), 9, [row_paths(r) for r in rows])
            for kind in KINDS:
                folder = f"1_sources/{kind}/"
                row = next((r for r in rows if any(folder in p for p in row_paths(r))), None)
                self.assertIsNotNone(row, kind)
                self.assertEqual((row["kind"], row["authority"]), (kind, AUTHORITY[kind]), kind)


# --- H29-17 ----------------------------------------------------------------------------------------------------------
class TestUnsortedSources(unittest.TestCase):
    @expected_defect("H29-17")
    def test_a_root_file_is_unsorted_asked_for_and_moved_by_kind(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            drop(base, "1_sources/nota.md", INPUTS / "nota-ba.md")
            ok("sync", PA)
            row = row_with_path(registry(), "1_sources/nota.md")
            self.assertIsNotNone(row, "the root file was not registered")
            source_id = row["id"]
            self.assertEqual((row["kind"], row["authority"]), ("unsorted", "unclassified"))
            # out of precedence: against the request row it is excluded and the request wins alone
            request_id = row_with_path(registry(), f"1_sources/request/{REQUEST}")["id"]
            ruling = ok("sources", PA, "--precedence", "business", "--between", f"{request_id},{source_id}").json
            self.assertEqual(ruling["winner"], request_id)
            self.assertIn(source_id, [c["id"] for c in ruling["excluded"]])
            self.assertEqual(row["authority"], "unclassified")
            # out of cross-reads: a prototype-looking file at the root of a change is offered to no cross (read in /cross's result)
            outside = outside_dir(self)
            shutil.copy(ROOT / "tests" / "fixtures" / "change_crosses" / "pedido_contradiccion.md", outside / "pedido.md")
            ok("ingest", PA, "--source", str(outside / "pedido.md"), "--change")
            drop(base, "4_changes/CHG-001/1_sources/prototipo-aprobaciones.html", ROOT / "tests" / "fixtures" / "change_crosses" / "prototipo-aprobaciones.html")
            ok("sync", PA)
            loose_row = row_with_path(registry(), "4_changes/CHG-001/1_sources/prototipo-aprobaciones.html")
            self.assertIsNotNone(loose_row)
            self.assertEqual((loose_row["kind"], loose_row["authority"]), ("unsorted", "unclassified"))
            crosses = ok("cross", PA, "--change", "CHG-001").json["crosses"]
            self.assertEqual(crosses.get("design_sources", []), [])
            self.assertEqual(crosses["kinds"]["diseno"]["state"], "no_aplica")
            self.assertNotIn(loose_row["id"], json.dumps(crosses))
            # /next asks for the kind before the pipeline step
            step = ok("next", PA).json
            self.assertTrue(step["command"].startswith(f"/sources {PA} --id {source_id} --kind"), step["command"])
            # /sources --id --kind moves the file and the row keeps the old path as an alias
            ok("sources", PA, "--id", source_id, "--kind", "conversations")
            self.assertTrue((base / "1_sources" / "conversations" / "nota.md").is_file())
            self.assertFalse((base / "1_sources" / "nota.md").exists())
            moved = next(r for r in registry() if r["id"] == source_id)
            self.assertEqual((moved["kind"], moved["authority"]), ("conversations", "interaction"))
            paths = row_paths(moved)
            self.assertTrue(any(p.endswith("1_sources/conversations/nota.md") for p in paths), paths)
            self.assertTrue(any(p.endswith("1_sources/nota.md") for p in paths), paths)  # the old path, as alias
            self.assertEqual(len([r for r in registry() if r["id"] == source_id]), 1)


# --- H29-18 ----------------------------------------------------------------------------------------------------------
class TestOutsideFileNeedsKind(unittest.TestCase):
    @expected_defect("H29-18")
    def test_an_outside_file_without_kind_is_refused_and_with_kind_is_copied_once(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            outside = Path(tempfile.mkdtemp(prefix="sentinel_outside_"))
            self.addCleanup(shutil.rmtree, outside, True)
            source = outside / "x.md"
            source.write_text("# Minuta externa\n\nSe acordo que el alta pide CUIT.\n", encoding="utf-8")
            before = len(registry())
            refused = cli("sync", PA, "--source", str(source))
            self.assertEqual(refused.code, 2, refused.err[-400:])
            for kind in KINDS:
                self.assertIn(kind, refused.err)
            self.assertEqual(len(registry()), before)
            self.assertEqual(files_under(base / "1_sources" / "meetings"), [])
            ok("sync", PA, "--source", str(source), "--kind", "meetings")
            ok("sync", PA, "--source", str(source), "--kind", "meetings")  # again: still one copy, one row
            self.assertEqual(files_under(base / "1_sources" / "meetings"), ["x.md"])
            self.assertEqual(len([r for r in registry() if any(p.endswith("1_sources/meetings/x.md") for p in row_paths(r))]), 1)
            self.assertTrue(source.is_file())


# --- H29-19 ----------------------------------------------------------------------------------------------------------
class TestAgentWorkIsNeverASource(unittest.TestCase):
    @expected_defect("H29-19")
    def test_cross_and_extract_payloads_get_no_row_apart_from_the_cross_reading(self) -> None:
        """SC-14: the cross-read keeps its F-NN row (`via: crossed`) in the readings group; payloads leave no row and no file."""
        with workdir():
            base = init_project()
            outside = outside_dir(self)
            shutil.copy(ROOT / "tests" / "fixtures" / "change_crosses" / "pedido_contradiccion.md", outside / "pedido.md")
            ok("ingest", PA, "--source", str(outside / "pedido.md"), "--change")
            (outside / "scope.md").write_text(IDS_SCOPE_ANSWER, encoding="utf-8")
            ok("resolve-gaps", PA, "--source", str(outside / "scope.md"), "--change", "CHG-001")
            request_row = row_with_path(registry(), "4_changes/CHG-001/1_sources/request/pedido.md")
            self.assertIsNotNone(request_row, [row_paths(r) for r in registry()])
            claims = (ROOT / "tests" / "fixtures" / "change_crosses" / "cruce_contradicciones.md").read_text(encoding="utf-8")
            (outside / "cruce.md").write_text(claims.replace("F-PED", request_row["id"]), encoding="utf-8")
            before = {r["id"] for r in registry()}
            ok("cross", PA, "--change", "CHG-001", "--kind", "contradicciones", "--claims", str(outside / "cruce.md"))
            after = registry()
            new = [r for r in after if r["id"] not in before]
            self.assertEqual(len(new), 1, [(r["id"], via(r)) for r in new])
            self.assertEqual(via(new[0]), ["crossed"])
            self.assertTrue(any("2_work/crosses/" in p for p in row_paths(new[0])), row_paths(new[0]))
            complete_extraction(PA, "CHG-001")  # /extract with its proposals payload (a file outside the workspace)
            self.assertEqual({r["id"] for r in registry()}, before | {new[0]["id"]})
            for door in base.rglob("1_sources"):
                names = files_under(door)
                self.assertFalse([n for n in names if n.endswith(("cruce.md", "proposals.md"))], names)
            for res in (ok("sources", PA), ok("status", PA)):
                self.assertIn("Sentinel readings", res.out)
                self.assertGreater(res.out.index(new[0]["id"], res.out.index("Sentinel readings")), 0)


# --- H29-20 ----------------------------------------------------------------------------------------------------------
class TestHandEditedSource(unittest.TestCase):
    @expected_defect("H29-20")
    def test_a_hand_edit_is_a_candidate_version_of_the_same_row_and_a_bare_sync_registers_nothing(self) -> None:
        """SC-15: editing a registered file never makes a new source."""
        with workdir():
            base = init_project()
            ingest_request(base)
            target = drop(base, "1_sources/technology/api-contract-proveedores.yaml.md", INPUTS / "api-contract-proveedores.yaml.md")
            ok("sync", PA)
            row = row_with_path(registry(), "1_sources/technology/api-contract-proveedores.yaml.md")
            self.assertIsNotNone(row)
            rows_before = len(registry())
            target.write_text(target.read_text(encoding="utf-8") + "\nThe endpoint also answers 409 for a duplicate CUIT.\n", encoding="utf-8")
            for command in ("status", "health"):
                text = ok(command, PA).out
                rid = row["id"].lower()
                self.assertRegex(text.lower(), rf"{rid}[^\n]*new version|new version[^\n]*{rid}", command)
            ok("sync", PA)  # no --source: it registers nothing new
            self.assertEqual(len(registry()), rows_before)


# --- H29-21 ----------------------------------------------------------------------------------------------------------
def _backends() -> list[str]:
    found = ["json"]
    try:
        import lancedb  # noqa: F401
    except ImportError:
        return found
    return found + ["lancedb"]


class TestRetrievalByKind(unittest.TestCase):
    @expected_defect("H29-21")
    def test_an_api_contract_in_technology_is_found_by_the_technical_domain(self) -> None:
        """Q07/Q08: the domain comes from the row's kind, and each chunk says where it came from."""
        for backend in _backends():
            with self.subTest(backend=backend), workdir():
                env = {"SENTINEL_MEMORY_BACKEND": "json"} if backend == "json" else {}
                with mock.patch.dict(os.environ, env):
                    if backend != "json":
                        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
                    base = init_project()
                    ingest_request(base)
                    drop(base, "1_sources/technology/api-contract-proveedores.yaml.md", INPUTS / "api-contract-proveedores.yaml.md")
                    ok("sync", PA)
                    ok("reindex", PA, "--full")
                    chunks = ok("retrieve", PA, "--domain", "technical", "--query", "endpoint", "--workflow", "discovery").json
                    hits = [c for c in chunks if "api-contract-proveedores" in slash(str(c.get("source_path") or c.get("file_path")))]
                    self.assertTrue(hits, [c.get("source_path") for c in chunks])
                    row = row_with_path(registry(), "1_sources/technology/api-contract-proveedores.yaml.md")
                    for chunk in hits:
                        found = {**chunk.get("metadata", {}), **chunk.get("scope", {}), **chunk}
                        for key in ("source_id", "kind", "role", "change_id", "client_id", "linked"):
                            self.assertIn(key, found, f"{key} missing in a chunk ({backend})")
                        self.assertEqual((found["source_id"], found["kind"], found["client_id"], found["linked"]),
                                         (row["id"], "technology", OWN, False))
                        self.assertIsNone(found["change_id"])


# --- H29-25 ----------------------------------------------------------------------------------------------------------
class TestAnswerSnapshot(unittest.TestCase):
    @expected_defect("H29-25")
    def test_answers_filled_in_2_work_are_snapshotted_into_1_sources_answers(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            ok("gaps", PA)
            gaps = base / "2_work" / "gaps.md"
            fill_answers(gaps)
            res = ok("resolve-gaps", PA, "--source", str(gaps))
            self.assertEqual(sorted(res.json["closed"]), ["GAP-ACCEPTANCE", "GAP-USERS"])
            names = files_under(base / "1_sources" / "answers")
            self.assertEqual(len(names), 1, names)
            self.assertRegex(names[0], r"^\d{4}-\d{2}-\d{2}-gaps\.md$")
            rows = registry()
            row = row_with_path(rows, f"1_sources/answers/{names[0]}")
            self.assertIsNotNone(row, [row_paths(r) for r in rows])
            self.assertIn("gap_resolved", via(row))
            self.assertEqual([p for r in rows for p in row_paths(r) if "2_work/" in p], [])  # a file under 2_work is never a row

    @expected_defect("H29-25")
    def test_with_change_the_snapshot_goes_to_the_change_answers(self) -> None:
        with workdir():
            base = init_project()
            outside = outside_dir(self)
            shutil.copy(ROOT / "tests" / "fixtures" / "change_crosses" / "pedido_contradiccion.md", outside / "pedido.md")
            ok("ingest", PA, "--source", str(outside / "pedido.md"), "--change")
            answer = drop(base, "4_changes/CHG-001/2_work/scope-answers.md", IDS_SCOPE_ANSWER)
            ok("resolve-gaps", PA, "--source", str(answer), "--change", "CHG-001")
            names = files_under(base / "4_changes" / "CHG-001" / "1_sources" / "answers")
            self.assertEqual(len(names), 1, names)
            self.assertRegex(names[0], r"^\d{4}-\d{2}-\d{2}-scope-answers\.md$")
            self.assertEqual(files_under(base / "1_sources" / "answers"), [])
            rows = registry()
            self.assertEqual([p for r in rows for p in row_paths(r) if "2_work/" in p], [])


# --- H29-26 ----------------------------------------------------------------------------------------------------------
class TestRedactionInPlace(unittest.TestCase):
    @expected_defect("H29-26")
    def test_a_secret_is_redacted_in_place_and_the_original_goes_to_the_cache(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            target = drop(base, "1_sources/technology/sad-asis.md", sad_asis())
            res = ok("sync", PA)
            row = row_with_path(registry(), "1_sources/technology/sad-asis.md")
            self.assertIsNotNone(row)
            self.assertNotIn(SECRET, target.read_text(encoding="utf-8"))
            original = base / ".sentinel" / "cache" / "originals" / row["id"] / "sad-asis.md"
            self.assertIn(SECRET, original.read_text(encoding="utf-8"))
            self.assertEqual(row["hash"], sha256(target))  # the row hash is the hash of the redacted content
            printed = slash(json_text(res))
            self.assertIn("redact", printed.lower())
            self.assertIn(f".sentinel/cache/originals/{row['id']}", printed)

    @expected_defect("H29-26")
    def test_a_docx_keeps_its_hash_and_its_extraction_is_state(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            docx = make_docx(base / "1_sources" / "technology" / "relevamiento.docx", ["Relevamiento del alta", "El alta valida el CUIT contra el padron."])
            ok("sync", PA)
            row = row_with_path(registry(), "1_sources/technology/relevamiento.docx")
            self.assertIsNotNone(row)
            self.assertEqual(row["hash"], sha256(docx))  # the hash of the binary
            extracted = base / ".sentinel" / "state" / "extracted" / f"{row['id']}.md"
            self.assertIn("valida el CUIT", extracted.read_text(encoding="utf-8"))

    @expected_defect("H29-26")
    def test_a_docx_with_a_secret_is_replaced_by_its_redacted_extraction(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            make_docx(base / "1_sources" / "technology" / "conexion.docx", ["Conexion del batch", f"password={SECRET}"])
            res = ok("sync", PA)
            rows = registry()
            row = row_with_path(rows, "1_sources/technology/conexion.md")
            self.assertIsNotNone(row, [row_paths(r) for r in rows])
            self.assertEqual(files_under(base / "1_sources" / "technology"), ["conexion.md"])
            self.assertNotIn(SECRET, (base / "1_sources" / "technology" / "conexion.md").read_text(encoding="utf-8"))
            self.assertTrue((base / ".sentinel" / "cache" / "originals" / row["id"] / "conexion.docx").is_file())
            self.assertTrue(any(p.endswith("conexion.docx") for p in row_paths(row)))  # the old path, as alias
            self.assertIn("originals", slash(json_text(res)))


# --- H29-27 ----------------------------------------------------------------------------------------------------------
class TestClientAndOwn(unittest.TestCase):
    @expected_defect("H29-27")
    def test_init_with_client_nests_the_project_and_the_dashboard_groups_by_client(self) -> None:
        with workdir():
            ok("init", PORTAL, "--client", CLIENT)
            client = Path("workspaces") / CLIENT
            self.assertIn(CLIENT, (client / ".sentinel" / "state" / "client.json").read_text(encoding="utf-8"))
            self.assertTrue((client / "CLIENT.md").is_file())
            project = client / "projects" / PORTAL
            for kind in KINDS:
                self.assertTrue((project / "1_sources" / kind).is_dir(), kind)
            self.assertIn(CLIENT, (project / ".sentinel" / "state" / "state.json").read_text(encoding="utf-8"))
            ok("init", PA)
            self.assertTrue((Path("workspaces") / OWN / "projects" / PA / "README.md").is_file())
            shown = cli("init", PORTAL.lower())  # a case clash across clients: PROV_PORTAL lives under COMPRAS
            self.assertNotEqual(shown.code, 0)
            self.assertIn(PORTAL, shown.err)
            self.assertFalse((Path("workspaces") / OWN / "projects" / PORTAL.lower()).exists())
            for reserved in ("_own", "_template"):
                self.assertNotEqual(cli("init", "PROV_X", "--client", reserved).code, 0, reserved)
            html = Path(ok("dashboard").json["path"]).read_text(encoding="utf-8")
            heading = lambda name: re.search(rf"<h[1-6][^>]*>[^<]*{re.escape(name)}", html)  # noqa: E731
            self.assertIsNotNone(heading(CLIENT), "no client heading for COMPRAS")
            self.assertIsNotNone(heading(OWN), "no client heading for _own")
            self.assertLess(heading(CLIENT).start(), html.index(PORTAL))


# --- H29-28 ----------------------------------------------------------------------------------------------------------
class TestIndexesAndLayoutBlock(unittest.TestCase):
    @expected_defect("H29-28")
    def test_status_carries_the_layout_block_and_the_readme_agrees_with_next(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            drop(base, "1_sources/technology/api-contract-proveedores.yaml.md", INPUTS / "api-contract-proveedores.yaml.md")
            drop(base, "1_sources/technology/sad-asis.md", sad_asis())
            ok("sync", PA)
            status = ok("status", PA)
            block = status.json["layout"]
            self.assertEqual(block["layout_version"], 2)
            self.assertTrue(slash(str(block["readme"])).endswith("README.md"))
            self.assertIn("unsorted_sources", block)
            self.assertIn("open_changes", block)
            self.assertIn("see README.md", status.out.replace("See README.md", "see README.md"))
            step = ok("next", PA)
            self.assertIn("see README.md", step.out.replace("See README.md", "see README.md"))
            readme = (base / "README.md").read_text(encoding="utf-8")
            self.assertIn("Generated by Sentinel — do not edit", readme)
            for kind in KINDS:
                self.assertIn(f"{kind}/", readme)
            counts = [line for line in readme.splitlines() if "technology/" in line and re.search(r"(?<!\d)2(?!\d)", line)]
            self.assertTrue(counts, "README does not show 2 registered sources in technology/")
            self.assertIn(step.json["command"], readme)  # the next step of the README is the one /next gives


# --- H29-29 ----------------------------------------------------------------------------------------------------------
def doctor_checks() -> list[dict]:
    res = cli("doctor")
    return json.loads(res.out)["checks"]


class TestDoctorLayoutChecks(unittest.TestCase):
    @expected_defect("H29-29")
    def test_a_leftover_input_folder_is_a_warning_that_points_to_sources_load(self) -> None:
        with workdir():
            init_project()
            Path("input").mkdir()
            Path("input", "nota.md").write_text("Pendiente de cargar.\n", encoding="utf-8")
            found = [c for c in doctor_checks() if "input" in c["name"].lower() and c["status"] == "WARN"]
            self.assertTrue(found, [c for c in doctor_checks() if c["status"] != "PASS"])
            detail = found[0]["detail"]
            self.assertIn("/sources --load", detail)
            self.assertIn("--kind", detail)

    @expected_defect("H29-29")
    def test_a_file_sentinel_wrote_under_1_sources_fails_in_strict_layout_and_warns_otherwise(self) -> None:
        with workdir():
            base = init_project()
            drop(base, "1_sources/technology/sync_note_impact_report.md", "# Impact report written by Sentinel\n")
            with mock.patch.dict(os.environ, {"SENTINEL_STRICT_LAYOUT": "1"}):
                strict = cli("doctor")
                failed = [c for c in json.loads(strict.out)["checks"] if c["status"] == "FAIL" and "impact_report" in c["detail"]]
                self.assertTrue(failed, strict.out[-600:])
                self.assertEqual(json.loads(strict.out)["verdict"], "FAIL")
            with mock.patch.dict(os.environ):
                os.environ.pop("SENTINEL_STRICT_LAYOUT", None)
                soft = [c for c in doctor_checks() if "impact_report" in c["detail"]]
                self.assertEqual([c["status"] for c in soft], ["WARN"], soft)


# --- H29-30 ----------------------------------------------------------------------------------------------------------
CHANGE_FILES = ["change_modify_request_en.md", "change_modify_scope_en.md", "change_modify_answers_en.md", "change_modify_rules_affects_en.md"]


class TestChangeMaterialLivesInTheChange(unittest.TestCase):
    @expected_defect("H29-30")
    def test_a_change_keeps_its_sources_work_and_deliverables_in_4_changes(self) -> None:
        from tests.inc9d_support import P

        with workdir():
            outside = outside_dir(self)
            for name in ("request_alta_en.md", "answers_alta_en.md", *CHANGE_FILES):
                shutil.copy(FX / name, outside / name)
            ok("init", P)
            ok("ingest", P, "--source", str(outside / "request_alta_en.md"))
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            ok("resolve-gaps", P, "--source", str(outside / "answers_alta_en.md"))
            ok("specs", P)
            ok("backlog", P)
            change = ok("ingest", P, "--source", str(outside / CHANGE_FILES[0]), "--change").json["change_id"]
            for name in CHANGE_FILES[1:]:
                ok("resolve-gaps", P, "--source", str(outside / name), "--change", change)
            for command in ("brief", "specs"):
                ok(command, P, "--change", change)
            ok("backlog", P, "--change", change)
            self.assertEqual(change, "CHG-001")
            base = project_dir(P)
            home = base / "4_changes" / change
            self.assertRegex((home / "CHANGE.md").read_text(encoding="utf-8"), r"(?im)^[-*#\s]*status\W+open\b")
            for name in ("1_sources/request", "2_work/gaps.md", "3_deliverables/brief/project-brief.md", "3_deliverables/specs/specs.md"):
                self.assertTrue((home / name).exists(), name)
            self.assertTrue(files_under(home / "1_sources" / "request"))
            self.assertTrue(files_under(home / "1_sources" / "answers"))
            # nothing of the change is spread over the project's own folders (only the stories, tagged, and the state under .sentinel)
            allowed = ("4_changes/CHG-001/", ".sentinel/")
            stray = [p for p in tree(base) if change in p and not p.startswith(allowed)
                     and p != f"3_deliverables/backlog/EPIC-{change}.md"]  # the change's epic stays with its stories in R-a
            self.assertEqual(stray, [])
            stories = [p for p in files_under(base / "3_deliverables" / "backlog") if re.match(r"US-\d+\.md$", p)]
            tagged = [p for p in stories if re.search(rf"(?m)^[-*\s]*change\W+{change}\b", (base / "3_deliverables" / "backlog" / p).read_text(encoding="utf-8"))]
            self.assertTrue(tagged, "no story of the change is tagged `change: CHG-001` in the project backlog")


if __name__ == "__main__":
    unittest.main()
