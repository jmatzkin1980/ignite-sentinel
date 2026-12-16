"""0.61 scan defects (H29a, docs scenario matrix INTAKE D1-D3): `.xlsx`/`.pptx` are sources like `.docx`; a PDF or an image
in `1_sources/` is refused loudly (never silently skipped); one unreadable file does not stop the scan ("follow and
report"). Synthetic Compras domain, no network."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from helpers import SnapshotWorkspaceCase, run_ok  # noqa: E402
from test_rel061_office_formats import make_pptx, make_xlsx  # noqa: E402

from sentinel.cli import main  # noqa: E402
from sentinel.core.paths import workspace_path  # noqa: E402

INC9B = ROOT / "fixtures" / "inc9b"
P = "ALTA_PROV"
MINUTES = "Acta {n}: el alta de proveedores exige CUIT y condicion fiscal.\n"


def run_all(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def sources(*parts: str) -> Path:
    return workspace_path(P).joinpath("1_sources", *parts)


class ScanCase(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        run_ok(["init", P])
        request = sources("request", "request_alta_en.md")
        request.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(INC9B / "request_alta_en.md", request)
        run_ok(["ingest", P, "--source", str(request)])

    def drop_all(self):
        folder = sources("minutes")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "acta1.md").write_text(MINUTES.format(n=1), encoding="utf-8")
        (folder / "acta2.md").write_bytes(b"Acta 2: proveedor \xff\xfe\x80 invalido\n")
        (folder / "acta3.md").write_text(MINUTES.format(n=3), encoding="utf-8")
        (folder / "norma.pdf").write_bytes(b"%PDF-1.4 synthetic")
        (folder / "foto.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        make_xlsx(folder / "plan.xlsx")
        make_pptx(folder / "deck.pptx")
        (folder / "~$plan.xlsx").write_bytes(b"lock")
        (folder / ".hidden.md").write_text("x", encoding="utf-8")
        return folder


class ScanDefects(ScanCase):
    def scan(self):
        self.drop_all()
        code, out, err = run_all(["sync", P])
        return code, json.loads(out) if out.strip().startswith("{") else {}, err

    def test_scan_follows_registers_good_files_and_lists_each_refused(self):
        code, result, err = self.scan()
        names = {Path(c["source"]).name for c in result["changes"]}
        self.assertEqual(names, {"acta1.md", "acta3.md", "plan.xlsx", "deck.pptx"}, err)
        refused = {Path(r["path"]).name: r for r in result["refused"]}
        self.assertEqual(set(refused), {"acta2.md", "norma.pdf", "foto.png"})
        self.assertIn("acta2.md", refused["acta2.md"]["reason"])  # D2: the file is named, no raw codec message
        self.assertNotIn("codec", refused["acta2.md"]["reason"])
        self.assertEqual(refused["norma.pdf"]["status"], "unsupported")
        self.assertIn(".docx/.xlsx/.pptx", refused["norma.pdf"]["next_step"])
        self.assertIn("1_sources/", refused["norma.pdf"]["next_step"])

    def test_scan_exits_3_when_something_was_refused(self):
        code, _, err = self.scan()
        self.assertEqual(code, 3, err)

    def test_clean_scan_exits_0_and_sentinel_artifacts_are_not_flagged(self):
        folder = sources("minutes")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "acta1.md").write_text(MINUTES.format(n=1), encoding="utf-8")
        (folder / "~$lock.docx").write_bytes(b"lock")
        from h29a_support import make_docx

        make_docx(folder / "doc.docx", ["Acta: el alta exige CUIT."])
        (folder / "doc_media").mkdir()
        (folder / "doc_media" / "image1.png").write_bytes(b"\x89PNG")
        code, out, err = run_all(["sync", P])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out).get("refused", []), [])

    def test_second_scan_does_not_lose_the_unregistered_refused_file(self):
        self.scan()
        _, out, _ = run_all(["sync", P])
        names = {Path(r["path"]).name for r in json.loads(out)["refused"]}
        self.assertIn("acta2.md", names)

    def test_doctor_warns_for_unsupported_never_fails(self):
        from sentinel.sources import unsupported_sources

        self.drop_all()
        found = {Path(i["path"]).name for i in unsupported_sources(workspace_path(P))}
        self.assertEqual(found, {"norma.pdf", "foto.png"})
        from sentinel.doctor import unsupported_sources_check

        check = unsupported_sources_check(workspace_path(P).parents[3])
        self.assertEqual(check["status"], "WARN", check)
        self.assertIn("norma.pdf", check["detail"])
        self.assertIn("foto.png", check["detail"])
        self.assertNotIn("acta2.md", check["detail"])  # unreadable text is a /sync matter, not an unsupported format

    def test_refused_scan_settles_its_own_writes(self):
        folder = sources("minutes")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "acta1.md").write_text(MINUTES.format(n=1) + "Ahora el plazo es 5 dias.\n", encoding="utf-8")
        (folder / "norma.pdf").write_bytes(b"%PDF-1.4 synthetic")
        code, _, err = run_all(["sync", P])
        self.assertEqual(code, 3, err)
        from sentinel.core.state import read_state
        from sentinel.protocols import hand_edited_artifacts

        self.assertEqual(read_state(P).get("last_command"), "sync")
        self.assertEqual(hand_edited_artifacts(P), [])
        _, out, _ = run_all(["health", P])
        self.assertNotIn("hand edit", out.lower())

    def test_a_media_folder_hides_only_its_images(self):
        social = sources("social_media")
        social.mkdir(parents=True, exist_ok=True)
        (social / "acta9.md").write_text(MINUTES.format(n=9), encoding="utf-8")
        folder = sources("technology")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "sad_media").mkdir()  # left behind by a promote: its document is in the library now
        (folder / "sad_media" / "image1.png").write_bytes(b"\x89PNG")
        from sentinel.sources import iter_source_files, unsupported_sources

        names = {p.name for p in iter_source_files(sources())}
        self.assertIn("acta9.md", names)  # a client folder that ends in _media is still read
        self.assertFalse([i for i in unsupported_sources(workspace_path(P)) if i["path"].endswith("image1.png")])

    def test_pdf_in_an_open_changes_sources_is_listed_and_the_scan_exits_3(self):
        from sentinel.sources import unsupported_sources

        change = workspace_path(P) / "4_changes" / "CHG-001" / "1_sources" / "minutes"
        change.mkdir(parents=True, exist_ok=True)
        (change / "norma.pdf").write_bytes(b"%PDF-1.4 synthetic")
        run_ok(["ingest", P, "--source", str(INC9B / "request_alta_en.md"), "--change"])  # opens CHG-001 through the command
        found = [i["path"] for i in unsupported_sources(workspace_path(P))]
        self.assertTrue(any(f.endswith("CHG-001/1_sources/minutes/norma.pdf") for f in found), found)
        code, _, err = run_all(["sync", P])
        self.assertEqual(code, 3, err)

    def test_duplicate_of_a_refused_file_is_refused_too(self):
        folder = sources("minutes")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "a.md").write_bytes(b"Acta: proveedor \xff\xfe\x80 invalido\n")
        (folder / "b.md").write_bytes(b"Acta: proveedor \xff\xfe\x80 invalido\n")
        _, out, _ = run_all(["sync", P])
        names = {Path(r["path"]).name for r in json.loads(out)["refused"]}
        self.assertEqual(names, {"a.md", "b.md"})

    def test_refused_reason_is_spanish_in_an_es_project(self):
        from sentinel.sync import refused_source
        from sentinel.source_formats import SourceFormatError
        from unittest import mock

        with mock.patch("sentinel.sync.project_language", return_value="es"):
            item = refused_source(P, sources("minutes", "x.docx"), SourceFormatError("x.docx: not a valid Word document"))
        self.assertIn("x.docx", item["reason"])
        self.assertNotIn("valid Word", item["reason"])

    def test_office_suffixes_are_tracked_and_read_by_the_triage_folder_scan(self):
        from sentinel.source_formats import SUPPORTED_SUFFIXES
        from sentinel.sources import TRACKED_SUFFIXES

        self.assertEqual(set(TRACKED_SUFFIXES), set(SUPPORTED_SUFFIXES))


if __name__ == "__main__":
    unittest.main()
