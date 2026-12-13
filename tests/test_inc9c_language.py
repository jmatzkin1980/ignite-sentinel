"""IMP-439 (H27 inc 9c) task 11, D-10 and D-11: one language per workspace.

A workspace shows, refuses and prompts in its own language: brief section titles, refusals, the `/next --change`
placeholders and the harvest question. The fixed Spanish titles stay the internal key (the parsers read both).
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from sentinel.core import layout
from sentinel.core.paths import workspace_path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, build_matured_workspace, gap_acceptance_answer, run_ok  # noqa: E402

from sentinel import brief_model  # noqa: E402
from sentinel.cli import main  # noqa: E402

RAW = """# Vendor onboarding

Objective: let purchasing register vendors with an approval step by amount.

Users: purchasing analysts.

In scope: vendor registration with approval by amount.
"""
EARS = "When a vendor is registered, the system shall send it to the approval queue."
SPANISH_TITLES = ("Identidad y Valor", "Lente de Negocio", "Lente de Producto", "Lente de Diseno", "Lente Tecnico",
                  "Gobernanza y Restricciones", "Decisiones, Seeds", "Radar de Incertidumbres", "Preparacion para PRD",
                  "Seeds Confirmadas", "Supuestos Gobernados", "Cobertura Multi-Lente", "Inferencias Controladas",
                  "No-Objetivos")


def cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def set_language(project_id: str, language: str) -> None:
    path = workspace_path(project_id) / layout.rel("state")
    state = json.loads(path.read_text(encoding="utf-8"))
    state["project_language"] = language
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


class LanguageTests(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace("LANG", RAW, gap_acceptance_answer(EARS))

    def test_en_workspace_brief_has_no_spanish_section_titles(self) -> None:
        text = (layout.artifact_path(workspace_path("LANG", self.temp), "brief")).read_text(encoding="utf-8")
        self.assertIn("## 1. Identity and Value", text)
        for title in SPANISH_TITLES:
            self.assertNotIn(title, text)

    def test_es_workspace_brief_keeps_spanish_titles(self) -> None:
        set_language("LANG", "es")
        run_ok(["brief", "LANG"])
        text = (layout.artifact_path(workspace_path("LANG", self.temp), "brief")).read_text(encoding="utf-8")
        self.assertIn("## 1. Identidad y Valor", text)
        self.assertIn("## 4. Lente de Diseno: Flujos y Resiliencia UX", text)

    def test_en_brief_titles_parse_back_and_spanish_still_parse(self) -> None:
        en = (layout.artifact_path(workspace_path("LANG", self.temp), "brief")).read_text(encoding="utf-8")
        set_language("LANG", "es")
        run_ok(["brief", "LANG"])
        es = (layout.artifact_path(workspace_path("LANG", self.temp), "brief")).read_text(encoding="utf-8")
        for text in (en, es):
            model = brief_model.parse_brief(text)
            self.assertEqual(set(brief_model.LENSES), {lens for lens in brief_model.LENSES if model.lens_body(lens).strip()})
        for lens in brief_model.LENSES:
            self.assertTrue(brief_model.display_title(lens, "en"))
            self.assertNotEqual(brief_model.display_title(lens, "en"), brief_model.display_title(lens, "es"))

    def test_unknown_change_refusal_in_workspace_language(self) -> None:
        code, _, err = cli(["status", "LANG", "--change", "CHG-099"])
        self.assertEqual(code, 4)
        self.assertIn("CHG-099 is not an open change of LANG", err)
        self.assertNotIn("no es un cambio abierto", err)
        set_language("LANG", "es")
        code, _, err = cli(["status", "LANG", "--change", "CHG-099"])
        self.assertIn("CHG-099 no es un cambio abierto de LANG", err)

    def test_story_status_unknown_id_in_workspace_language(self) -> None:
        set_language("LANG", "es")
        code, _, err = cli(["story-status", "LANG", "--story", "US-099", "--set", "Ready"])
        self.assertEqual(code, 3)
        self.assertIn("La historia no existe: US-099", err)
        self.assertNotIn("Story does not exist", err)
        code, _, err = cli(["story-status", "LANG", "--story", "US-001", "--set", "Done"])
        self.assertIn("Transición de historia no permitida", err)

    def test_ingest_folder_refusal_in_workspace_language(self) -> None:
        (self.temp / "a_folder").mkdir()
        set_language("LANG", "es")
        code, _, err = cli(["ingest", "LANG", "--source", "a_folder"])
        self.assertEqual(code, 3)
        self.assertIn("Pasá el archivo", err)
        self.assertNotIn("Pass the file itself", err)
        set_language("LANG", "en")
        code, _, err = cli(["ingest", "LANG", "--source", "a_folder"])
        self.assertIn("Pass the file itself", err)

    def test_release_guide_change_refusal_language(self) -> None:
        code, _, err = cli(["export", "LANG", "--artifact", "release-guide", "--change", "CHG-099"])
        self.assertNotEqual(code, 0)
        self.assertNotIn("no es un cambio", err)
        self.assertNotIn("sólo", err)
        set_language("LANG", "es")
        code, _, err = cli(["export", "LANG", "--artifact", "release-guide", "--change", "CHG-099"])
        self.assertNotIn("is not", err)


ENGLISH_SCOPE = """### GAP-SCOPE
- Answer: Supplier registration in the Purchasing backoffice, with approval by amount.
- Border:
  - new | screen | Approval inbox
  - new | rule | Approval by amount
  - adjacent | endpoint | Supplier registration
  - adjacent | data | Suppliers table
  - preserved | process | Low-amount registration
- Owner / source: Head of Purchasing
- Evidence or reference: Purchasing workshop notes, 2026-11-18
- Decision status: confirmed
"""


class EnglishBorderTests(SnapshotWorkspaceCase):
    """Owner decision: in an English workspace `Border:` and the English zone and type words mean `Borde:` and its Spanish words."""

    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace("LANG", RAW, gap_acceptance_answer(EARS))

    def test_english_border_is_confirmed(self) -> None:
        fixtures = Path(__file__).resolve().parent / "fixtures" / "inc9b"
        request = self.temp / "request.md"
        request.write_text((fixtures / "change_request_en.md").read_text(encoding="utf-8"), encoding="utf-8")
        change = json.loads(run_ok(["ingest", "LANG", "--source", str(request), "--change"]))["change_id"]
        scope = self.temp / "scope.md"
        scope.write_text(ENGLISH_SCOPE, encoding="utf-8")
        run_ok(["resolve-gaps", "LANG", "--source", str(scope), "--change", change])
        from sentinel.changes import list_changes

        border = list_changes("LANG")[change]["border"]
        self.assertEqual([(i["zone"], i["type"]) for i in border],
                         [("nuevo", "pantalla"), ("nuevo", "regla"), ("adyacente", "endpoint"),
                          ("adyacente", "dato"), ("preservado", "proceso")])

    def test_bad_english_border_is_refused_in_english(self) -> None:
        from sentinel.changes import parse_border
        from sentinel.errors import InputError

        with self.assertRaises(InputError) as caught:
            parse_border("- Border:\n  - brand new | screen | Inbox", "", "en")
        self.assertIn("Invalid border zone", str(caught.exception))
        self.assertIn("new, adjacent, preserved", str(caught.exception))
        self.assertEqual(parse_border("- Borde:\n  - nuevo | pantalla | Bandeja", "", "es")[0]["type"], "pantalla")


class HarvestQuestionTests(unittest.TestCase):
    def test_harvest_question_wording(self) -> None:
        from sentinel.harvest import _gap

        entry = {"kind": "out_of_code", "ref": "owners", "block": "B1", "line": "1",
                 "text": "Who owns the tax authority integration."}
        self.assertEqual(_gap(entry, "en")["question"], "Who confirms: the owner of the tax authority integration?")
        spanish = dict(entry, text="Quién es el dueño de la integración con el organismo fiscal.")
        self.assertEqual(_gap(spanish, "es")["question"], "¿Quién confirma: el responsable de la integración con el organismo fiscal?")
        plain = dict(entry, text="Timeout policy of the ledger client.")
        self.assertEqual(_gap(plain, "en")["question"], "Who confirms: Timeout policy of the ledger client?")


class Utf8Tests(unittest.TestCase):
    def test_stderr_is_utf8_on_windows_console(self) -> None:
        """The em dash of `- repo: name — path` must not reach a narrow console code page as `?`."""
        env = dict(os.environ, PYTHONIOENCODING="cp1252:strict", PYTHONUTF8="0")
        code = ("import sys; from sentinel.__main__ import main; "
                "import sentinel.errors as e; e.utf8_stderr(); "
                "sys.stderr.write('- repo: name \\u2014 path\\n')")
        done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                              cwd=str(Path(__file__).resolve().parents[1]))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("—".encode("utf-8"), done.stderr)

    def test_stdout_is_utf8_too(self) -> None:
        env = dict(os.environ, PYTHONIOENCODING="cp1252:strict", PYTHONUTF8="0")
        code = ("import sentinel.errors as e; e.utf8_streams(); print('a \\u2014 b')")
        done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                              cwd=str(Path(__file__).resolve().parents[1]))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("—".encode("utf-8"), done.stdout)


if __name__ == "__main__":
    unittest.main()
