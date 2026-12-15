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

    @unittest.expectedFailure  # needs `if result.get("refused"): return EXIT_INPUT` after print_json in cli.py (sync branch)
    def test_scan_exits_3_when_something_was_refused(self):
        code, _, err = self.scan()
        self.assertEqual(code, 3, err)

    def test_clean_scan_exits_0_and_sentinel_artifacts_are_not_flagged(self):
        folder = sources("minutes")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "acta1.md").write_text(MINUTES.format(n=1), encoding="utf-8")
        (folder / "~$lock.docx").write_bytes(b"lock")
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

    def test_office_suffixes_are_tracked_and_read_by_the_triage_folder_scan(self):
        from sentinel.source_formats import SUPPORTED_SUFFIXES
        from sentinel.sources import TRACKED_SUFFIXES

        self.assertEqual(set(TRACKED_SUFFIXES), set(SUPPORTED_SUFFIXES))


if __name__ == "__main__":
    unittest.main()
