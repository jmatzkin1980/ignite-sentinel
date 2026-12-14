"""H29a R-a Task 10b (spec §3.3, §3.5): a file dropped in `1_sources/` is the source, so Sentinel works on it in place.

- Secrets are redacted in the file itself; the unredacted original moves to `.sentinel/cache/originals/<F-NN>/`.
- A non-text source keeps its own hash, and its extraction is versioned state (`.sentinel/state/extracted/<F-NN>.md`).
- A binary with secrets is replaced by its redacted extraction (`<stem>.md`); the binary's path stays on the row as an alias.
- A hand edit of a registered file is a candidate new version of the same row (SC-15). A bare /sync registers nothing.
- Answers filled in `2_work/` are snapshotted into `1_sources/answers/<YYYY-MM-DD>-<stem>.md` (H29-25).
- Originals safety: the cached original is git-ignored, never indexed, never exported or packaged, and /doctor fails if
  it is ever tracked.

Synthetic Compras / supplier-registration fixtures only. The secret is assembled at run time (R14).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from sentinel.core.hashing import file_content_hash
from tests.guide_paths import ROOT
from tests.h29a_support import (
    INPUTS, PA, JsonBackend, cli, drop, fill_answers, files_under, ingest_request, init_project, make_docx, ok, registry,
    row_hash, row_paths, row_with_path, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

CANARY = "-".join(("Qx9", "Proveedores", "42"))
NOTE = ("# Conexion del alta de proveedores\n\nEl batch de Compras lee el padron de proveedores.\n"
        f"password={CANARY}\nLa validacion del CUIT ocurre antes del alta.\n")


def _text(result) -> str:
    return json.dumps(result.json, ensure_ascii=False).replace("\\\\", "/").replace("\\", "/")


def _manifest(base: Path) -> dict:
    return json.loads((base / ".sentinel" / "state" / "source_manifest.json").read_text(encoding="utf-8"))


def _git_available() -> bool:
    try:
        return subprocess.run(["git", "--version"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60)


def _backends() -> list[str]:
    try:
        import lancedb  # noqa: F401
    except ImportError:
        return ["json"]
    return ["json", "lancedb"]


class TestInPlace(unittest.TestCase):
    def test_secret_redacted_in_place_original_in_cache(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            target = drop(base, "1_sources/technology/conexion-batch.md", NOTE)
            res = ok("sync", PA)
            row = row_with_path(registry(), "1_sources/technology/conexion-batch.md")
            self.assertIsNotNone(row)
            redacted = target.read_text(encoding="utf-8")
            self.assertNotIn(CANARY, redacted)
            self.assertIn("<SECRETO:credential>", redacted)
            self.assertIn("La validacion del CUIT", redacted)  # only the value goes
            self.assertEqual(row["hash"], file_content_hash(target))  # the row hash is the hash of the redacted content
            original = base / ".sentinel" / "cache" / "originals" / row["id"] / "conexion-batch.md"
            self.assertEqual(original.read_text(encoding="utf-8"), NOTE)
            printed = _text(res)
            self.assertIn(f".sentinel/cache/originals/{row['id']}", printed)
            self.assertIn("redacted in place", printed)
            ok("sync", PA)  # the redacted file is the registered one: nothing new, no candidate version
            self.assertEqual(len([r for r in registry() if any("conexion-batch" in p for p in row_paths(r))]), 1)
            self.assertNotIn("new version", ok("status", PA).out)

    def test_binary_extraction_is_versioned_state(self) -> None:
        from sentinel.discovery.channels import scrutiny_grounding_text
        from sentinel.secrets_scan import read_extraction

        with workdir():
            base = init_project()
            ingest_request(base)
            docx = make_docx(base / "1_sources" / "technology" / "relevamiento.docx",
                             ["Relevamiento del alta", "El alta valida el CUIT contra el padron de Compras."])
            ok("sync", PA)
            row = row_with_path(registry(), "1_sources/technology/relevamiento.docx")
            self.assertIsNotNone(row)
            self.assertEqual(row["hash"], row_hash(docx))  # the hash of the binary
            extracted = base / ".sentinel" / "state" / "extracted" / f"{row['id']}.md"
            stored = extracted.read_text(encoding="utf-8")
            self.assertIn(f'"from_hash": "{row["hash"]}"', stored.splitlines()[0])
            self.assertTrue(docx.is_file())  # the binary stays where the user dropped it
            shutil.rmtree(base / ".sentinel" / "cache")  # a fresh clone has no cache
            self.assertIn("valida el CUIT contra el padron", read_extraction(base, row["id"], docx))
            self.assertIn("valida el CUIT contra el padron", scrutiny_grounding_text(base))
            # the grounding text is the stored extraction, not a live read of the binary
            header = stored.splitlines(keepends=True)[0]
            extracted.write_text(header + "Texto guardado de la extraccion versionada.\n", encoding="utf-8")
            grounding = scrutiny_grounding_text(base)
            self.assertIn("Texto guardado de la extraccion versionada.", grounding)
            self.assertNotIn("valida el CUIT contra el padron", grounding)
            docx.write_bytes(docx.read_bytes() + b"\0")  # other bytes: the stored extraction no longer applies
            self.assertIsNone(read_extraction(base, row["id"], docx))

    def test_binary_with_secret_replaced_by_redacted_md(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            make_docx(base / "1_sources" / "technology" / "conexion.docx", ["Conexion del batch", f"password={CANARY}"])
            res = ok("sync", PA)
            row = row_with_path(registry(), "1_sources/technology/conexion.md")
            self.assertIsNotNone(row)
            self.assertEqual(files_under(base / "1_sources" / "technology"), ["conexion.md"])
            md = base / "1_sources" / "technology" / "conexion.md"
            self.assertNotIn(CANARY, md.read_text(encoding="utf-8"))
            self.assertEqual(row["hash"], file_content_hash(md))
            self.assertTrue((base / ".sentinel" / "cache" / "originals" / row["id"] / "conexion.docx").is_file())
            paths = row_paths(row)
            self.assertTrue(paths[0].endswith("1_sources/technology/conexion.md"), paths)  # the new path first
            self.assertTrue(any(p.endswith("1_sources/technology/conexion.docx") for p in paths), paths)  # the old one, alias
            printed = _text(res)
            self.assertIn(f".sentinel/cache/originals/{row['id']}", printed)
            self.assertIn("conexion.docx", printed)

    def test_hand_edit_is_candidate_version(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            target = drop(base, "1_sources/technology/api-contract-proveedores.yaml.md", INPUTS / "api-contract-proveedores.yaml.md")
            ok("sync", PA)
            row = row_with_path(registry(), "1_sources/technology/api-contract-proveedores.yaml.md")
            rows_before = len(registry())
            target.write_text(target.read_text(encoding="utf-8") + "\nThe endpoint also answers 409 for a duplicate CUIT.\n",
                              encoding="utf-8")
            warnings = ok("status", PA).json.get("warnings", [])
            candidate = [w for w in warnings if w["trigger"] == "source_candidate_version"]
            self.assertEqual(len(candidate), 1, warnings)
            self.assertIn(f"{row['id']} has a candidate new version", candidate[0]["message"])
            self.assertTrue(any(row["id"] in w and "new version" in w for w in ok("health", PA).json["warnings"]))
            res = ok("sync", PA)  # bare: no new row, no cross
            self.assertEqual(len(registry()), rows_before)
            self.assertEqual(res.json["processed"], 0)
            self.assertEqual([c["source_id"] for c in res.json["candidate_versions"]], [row["id"]])
            record = next(r for k, r in _manifest(base)["sources"].items() if k.endswith("api-contract-proveedores.yaml.md"))
            self.assertEqual(record["pending_version_of"], row["id"])  # the mark_pending_version flow, on the same row
            # `/sync --source` registers the edit: the existing flow, a new row that may replace the old one
            new = ok("sync", PA, "--source", str(target)).json["source_id"]
            self.assertNotEqual(new, row["id"])
            self.assertEqual(next(r for r in registry() if r["id"] == new)["pending_version_of"], row["id"])
            self.assertNotIn("source_candidate_version", json.dumps(ok("status", PA).json.get("warnings", [])))

    def test_answers_from_2_work_snapshot(self) -> None:
        with workdir():
            base = init_project()
            ingest_request(base)
            ok("gaps", PA)
            gaps = base / "2_work" / "gaps.md"
            fill_answers(gaps)
            answered = gaps.read_bytes()  # /resolve-gaps rewrites gaps.md afterwards; the snapshot is what the BA wrote
            res = ok("resolve-gaps", PA, "--source", str(gaps))
            names = files_under(base / "1_sources" / "answers")
            self.assertEqual(len(names), 1, names)
            self.assertRegex(names[0], r"^\d{4}-\d{2}-\d{2}-gaps\.md$")
            self.assertEqual((base / "1_sources" / "answers" / names[0]).read_bytes(), answered)
            row = row_with_path(registry(), f"1_sources/answers/{names[0]}")
            self.assertIsNotNone(row)
            self.assertEqual([p for r in registry() for p in row_paths(r) if "2_work/" in p], [])
            self.assertTrue(res.json["path"].replace("\\", "/").endswith(f"2_work/answer_reports/{names[0][:-3]}_gap_resolution_report.md"))
            record = next(r for k, r in _manifest(base)["sources"].items() if k.replace("\\", "/").endswith("2_work/gaps.md"))
            self.assertEqual(record["status"], "snapshot_origin")  # never offered for deletion as an outside original


    def test_new_version_reads_the_newest_extraction(self) -> None:
        from sentinel.discovery.intake import load_domain_context

        with workdir():
            base = init_project()
            ingest_request(base)
            docx = make_docx(base / "1_sources" / "technology" / "relevamiento.docx", ["Primera version del relevamiento"])
            ok("sync", PA)
            first = row_with_path(registry(), "1_sources/technology/relevamiento.docx")["id"]
            make_docx(docx, ["Segunda version del relevamiento"])
            second = ok("sync", PA, "--source", str(docx)).json["source_id"]
            self.assertNotEqual(first, second)
            stored = base / ".sentinel" / "state" / "extracted" / f"{second}.md"
            header = stored.read_text(encoding="utf-8").splitlines(keepends=True)[0]
            stored.write_text(header + "Cuerpo guardado de la version nueva.\n", encoding="utf-8")
            self.assertIn("Cuerpo guardado de la version nueva.", load_domain_context(base)["technical"])

    def test_planned_id_is_the_id_opened(self) -> None:
        from sentinel.sources import check_planned_id

        check_planned_id({"planned_id": "F-03"}, "F-03")
        check_planned_id({}, "F-07")  # nothing filed under a planned id
        with self.assertRaisesRegex(RuntimeError, "planned F-09 but the row is F-03"):
            check_planned_id({"planned_id": "F-09"}, "F-03")
        with workdir():
            base = init_project()
            ingest_request(base)
            drop(base, "1_sources/technology/conexion-batch.md", NOTE)
            with mock.patch("sentinel.sources.planned_source_id", return_value="F-99"):
                res = cli("sync", PA)
            self.assertNotEqual(res.code, 0)
            self.assertIn("planned F-99", res.err + res.out)
            # the real prediction matches: the original sits under the id of the row that was opened
            base2_note = drop(base, "1_sources/technology/conexion-otra.md", NOTE.replace("batch", "proceso"))
            res = ok("sync", PA, "--source", str(base2_note))
            self.assertEqual(res.json["redaction"]["source_id"], res.json["source_id"])



class TestScopedRows(unittest.TestCase):
    """R29 (0.58.0): the same text registered in the project and in a change is two rows, each with its own role and
    first event; the scope comes from the path (`4_changes/CHG-NNN/...` is that change, the rest is the project)."""

    def test_same_text_in_project_and_change_is_two_rows(self) -> None:
        from tests.h29a_support import FX, REQUEST

        with workdir():
            base = init_project()
            ingest_request(base)
            outside = Path.cwd() / "pedido-cambio.md"
            shutil.copy(FX / REQUEST, outside)
            res = ok("ingest", PA, "--source", str(outside), "--change")
            change_id = res.json["change_id"]
            rows = registry()
            self.assertEqual(len(rows), 2, [r["id"] for r in rows])
            project_row = row_with_path(rows, f"1_sources/request/{REQUEST}")
            change_row = row_with_path(rows, f"4_changes/{change_id}/1_sources/request/pedido-cambio.md")
            self.assertNotEqual(project_row["id"], change_row["id"])
            self.assertEqual(project_row["hash"], change_row["hash"])
            self.assertTrue(all("4_changes/" not in p for p in row_paths(project_row)), row_paths(project_row))
            self.assertTrue(all(f"4_changes/{change_id}/" in p for p in row_paths(change_row) if "workspaces/" in p))
            self.assertEqual(project_row["events"][0]["via"], "initial_ingested")
            self.assertEqual(change_row["events"][0]["via"], "change_ingested")
            self.assertTrue(all(e["via"] != "change_ingested" for e in project_row["events"]))
            self.assertEqual(change_row["role"], "pedido")
            self.assertIsNone(change_row.get("pending_version_of"))  # one scope's row is never a version of the other's
            self.assertIsNone(project_row.get("pending_version_of"))
            from sentinel.changes import list_changes
            self.assertEqual(list_changes(PA)[change_id]["sources"], [change_row["id"]])

            # a re-sync in the same scope stays one row
            ok("sync", PA)
            ok("sync", PA, "--source", str(base / "1_sources" / "request" / REQUEST))
            self.assertEqual(len(registry()), 2)
            # the same text dropped again in the project joins the project row; in the change, the change row
            drop(base, "1_sources/meetings/pedido-copia.md", FX / REQUEST)
            drop(base, f"4_changes/{change_id}/1_sources/design/pedido-copia.md", FX / REQUEST)
            ok("sync", PA)
            rows = registry()
            self.assertEqual(len(rows), 2, [(r["id"], row_paths(r)) for r in rows])
            self.assertEqual(row_with_path(rows, "1_sources/meetings/pedido-copia.md")["id"], project_row["id"])
            self.assertEqual(row_with_path(rows, f"4_changes/{change_id}/1_sources/design/pedido-copia.md")["id"],
                             change_row["id"])

    def test_project_kind_loaded_with_change_dedupes_with_the_project_row(self) -> None:
        sad = "# SAD del alta de proveedores\n\nEl padron de proveedores se valida contra el CUIT antes del alta.\n"
        with workdir():
            base = init_project()
            ingest_request(base)
            drop(base, "1_sources/technology/sad.md", sad)
            ok("sync", PA)
            project_row = row_with_path(registry(), "1_sources/technology/sad.md")
            outside = Path.cwd() / "pedido-cambio.md"
            outside.write_text("# Cambio\n\nAgregar la validacion del padron de proveedores en el alta.\n", encoding="utf-8")
            change_id = ok("ingest", PA, "--source", str(outside), "--change").json["change_id"]
            before = len(registry())
            copy = Path.cwd() / "sad-afuera.md"
            copy.write_text(sad, encoding="utf-8")
            res = ok("sources", PA, "--load", str(copy), "--role", "linea_de_base", "--change", change_id)
            # R28: a baseline is project context, copied (here: found) in the project folder, so project scope
            self.assertEqual(res.json["source_id"], project_row["id"])
            self.assertTrue(res.json["reused"])
            self.assertEqual(len(registry()), before)


class TestOriginalsSafety(unittest.TestCase):
    """The unredacted original kept in the cache never leaves the machine and never reaches memory."""

    def _redacted_project(self) -> tuple[Path, Path]:
        base = init_project()
        ingest_request(base)
        drop(base, "1_sources/technology/conexion-batch.md", NOTE)
        ok("sync", PA)
        row = row_with_path(registry(), "1_sources/technology/conexion-batch.md")
        original = base / ".sentinel" / "cache" / "originals" / row["id"] / "conexion-batch.md"
        self.assertIn(CANARY, original.read_text(encoding="utf-8"))
        return base, original

    @unittest.skipUnless(_git_available(), "git is not installed")
    def test_original_is_git_ignored_by_the_workspace_and_the_root_gitignore(self) -> None:
        with workdir():
            base, original = self._redacted_project()
            repo = Path.cwd()
            self.assertEqual(_git(repo, "init", "-q").returncode, 0)
            relative = original.relative_to(repo).as_posix()
            # the workspace's own .gitignore alone (a private repo that versions its workspaces)
            self.assertEqual(_git(repo, "check-ignore", "-q", "--no-index", relative).returncode, 0)
            # the root .gitignore alone, even with the client folder un-ignored
            (base / ".gitignore").unlink()
            (repo / ".gitignore").write_text((ROOT / ".gitignore").read_text(encoding="utf-8") + "\n!workspaces/_own/\n",
                                             encoding="utf-8")
            self.assertEqual(_git(repo, "check-ignore", "-q", "--no-index", relative).returncode, 0)

    def test_original_is_never_indexed_in_memory(self) -> None:
        """Memory redacts secrets everywhere, so a secret proves nothing here: the original gets a line of plain text only
        it holds (no secret pattern), and no indexed record may carry that text, the original's hash or its path."""
        from sentinel.core.hashing import file_content_hash as content_hash_of
        from sentinel.memory import ContextBroker

        marker = "Linea exclusiva del original guardado en la cache de Compras"

        def leaks(base: Path, original: Path) -> list[str]:
            found: list[str] = []
            digest = content_hash_of(original)
            # memory (JSON and LanceDB metadata) and, since 0.58.0, the KB pieces ledger derived from it
            ledger = base / ".sentinel" / "state" / "discovery" / "knowledge_pieces.json"
            for path in [*(base / ".sentinel" / "cache" / "memory").rglob("*"), ledger]:
                if path.is_file() and path.suffix in (".json", ".jsonl"):
                    text = path.read_text(encoding="utf-8", errors="replace")
                    flat = text.replace("\\\\", "/").replace("\\", "/")
                    found += [f"{path.name}: {what}" for what, hit in
                              (("text", marker in text), ("hash", digest in text), ("path", "/originals/" in flat)) if hit]
            return found

        for backend in _backends():
            with self.subTest(backend=backend), workdir():
                env = {"SENTINEL_MEMORY_BACKEND": "json"} if backend == "json" else {}
                with mock.patch.dict(os.environ, env):
                    if backend != "json":
                        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
                    base, original = self._redacted_project()
                    original.write_text(original.read_text(encoding="utf-8") + marker + "\n", encoding="utf-8")
                    ok("reindex", PA, "--full")
                    chunks = ok("retrieve", PA, "--query", marker, "--workflow", "discovery").json
                    self.assertFalse([c for c in chunks if marker in json.dumps(c, ensure_ascii=False)
                                      or "originals" in json.dumps(c).replace("\\\\", "/")])
                    self.assertEqual(leaks(base, original), [])
                    # control: were the originals folder indexed, the same check would see it
                    ContextBroker(PA).index_artifact("CTX-PROBE", "context", original, original.read_text(encoding="utf-8"))
                    self.assertTrue(leaks(base, original))

    def test_live_binary_read_is_redacted(self) -> None:
        """A .docx with no stored extraction (not registered yet, or a candidate version) is read live: redacted too."""
        from sentinel.discovery.intake import load_domain_context

        with workdir():
            base = init_project()
            ingest_request(base)
            make_docx(base / "1_sources" / "technology" / "acceso.docx", ["Acceso al padron", f"password={CANARY}"])
            context = load_domain_context(base)["technical"]
            self.assertIn("Acceso al padron", context)
            self.assertIn("<SECRETO:credential>", context)
            self.assertNotIn(CANARY, context)
            ok("reindex", PA, "--full")
            for path in (base / ".sentinel" / "cache" / "memory").rglob("*"):
                if path.is_file() and path.suffix in (".json", ".jsonl"):
                    self.assertNotIn(CANARY, path.read_text(encoding="utf-8", errors="replace"), path.name)

    def test_series_mirror_never_copies_originals(self) -> None:
        from sentinel.release_scope import _not_copied_roots, _project_files

        with workdir():
            base, original = self._redacted_project()
            relative = original.relative_to(base).as_posix()
            self.assertIn(relative, [rel for _path, rel in _project_files(base, [])])  # control: the walk would find it
            copied = [rel for _path, rel in _project_files(base, _not_copied_roots())]
            self.assertEqual([rel for rel in copied if "/originals/" in "/" + rel], [])

    def test_original_is_never_exported_or_packaged(self) -> None:
        from sentinel.adapters import render_skills
        from sentinel.build import _ignore_build_artifacts
        from sentinel.plugin_package import _package_files, expected_plugin_files

        with workdir():
            base, original = self._redacted_project()
            ok("gaps", PA)
            for fmt in ("md", "interview", "faq"):
                ok("export", PA, "--artifact", "gaps", "--format", fmt)
            for path in base.rglob("*"):
                if path.is_file() and path != original and not path.is_relative_to(base / ".sentinel" / "cache"):
                    if path.suffix.lower() in (".md", ".mdx", ".json", ".html", ".txt", ".jsonl"):
                        self.assertNotIn(CANARY, path.read_text(encoding="utf-8", errors="replace"), path.as_posix())
        # the packages read the runtime and the skills only; a stray workspace or cache inside the package never ships
        for key in [*expected_plugin_files(ROOT), *render_skills(ROOT, "claude-plugin")]:
            self.assertNotIn(".sentinel/", key)
            self.assertNotIn("workspaces/", key)
        with tempfile.TemporaryDirectory() as temp:
            fake = Path(temp)
            (fake / "sentinel" / ".sentinel" / "cache" / "originals" / "F-01").mkdir(parents=True)
            (fake / "sentinel" / "__init__.py").write_text("", encoding="utf-8")
            (fake / "sentinel" / ".sentinel" / "cache" / "originals" / "F-01" / "x.md").write_text(CANARY, encoding="utf-8")
            (fake / "sentinel" / "workspaces").mkdir()
            self.assertEqual(sorted(_package_files(fake)), ["__init__.py"])
        self.assertEqual(_ignore_build_artifacts("x/sentinel", [".sentinel", "workspaces", "cli.py"]), {".sentinel", "workspaces"})

    @unittest.skipUnless(_git_available(), "git is not installed")
    def test_doctor_fails_when_an_original_is_tracked(self) -> None:
        from sentinel.doctor import cache_tracked_check

        with workdir():
            base, original = self._redacted_project()
            repo = Path.cwd()
            _git(repo, "init", "-q")
            self.assertEqual(cache_tracked_check(repo)["status"], "PASS")
            self.assertEqual(_git(repo, "add", "-f", original.relative_to(repo).as_posix()).returncode, 0)
            check = cache_tracked_check(repo)
            self.assertEqual(check["status"], "FAIL")
            self.assertIn("conexion-batch.md", check["detail"])
            res = cli("doctor")
            self.assertNotEqual(res.code, 0)
            doctor = json.loads(res.out)
            self.assertIn(check["name"], [c["name"] for c in doctor["checks"] if c["status"] == "FAIL"])


if __name__ == "__main__":
    unittest.main()
