"""0.61 intake code defects (H29a, docs scenario matrix D1-D15): refusals before /ingest, kind validation on a
loaded source, /setup --status, /migrate --client, candidate versions in /next, /ingest --replace over an edited file,
and the workspace language of the intake texts. Synthetic Compras domain, no network."""
from __future__ import annotations

import contextlib
import io
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from helpers import SnapshotWorkspaceCase, run_ok  # noqa: E402

from sentinel.cli import build_parser, main  # noqa: E402
from sentinel.core.paths import workspace_path  # noqa: E402

INC9B = ROOT / "fixtures" / "inc9b"
P = "ALTA_PROV"


def run_all(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def next_step_of(err: str) -> str:
    found = re.search(r"^next step: (.*?)(?: \(skill: [^)]*\))?$", err, re.M)
    return found.group(1) if found else ""


def drop(project_id: str, kind: str, fixture: str, name: str | None = None) -> Path:
    folder = workspace_path(project_id) / "1_sources" / kind
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (name or fixture)
    shutil.copyfile(INC9B / fixture, target)
    return target


class BeforeIngest(SnapshotWorkspaceCase):
    """A project that only has `/init` and a request file waiting in 1_sources/request/."""

    @classmethod
    def build_workspace(cls):
        run_ok(["init", P])
        drop(P, "request", "request_alta_en.md")

    def test_a1_harvest_before_ingest_is_a_gate(self):
        harvest = shutil.copyfile(INC9B / "harvest_project_alta_en.md", self.temp / "harvest.md")
        code, _, err = run_all(["harvest", P, "--source", str(harvest)])
        self.assertEqual(code, 4, err)
        self.assertTrue(next_step_of(err).startswith(f"/ingest {P} --source"), err)
        self.assertFalse((workspace_path(P) / "1_sources" / "harvest").exists() and any((workspace_path(P) / "1_sources" / "harvest").iterdir()))

    def test_a2_sync_source_before_ingest_registers_nothing(self):
        note = drop(P, "request", "request_alta_en.md", "other.md")
        manifest = workspace_path(P) / "1_sources" / "source_manifest.json"
        before = manifest.read_text(encoding="utf-8") if manifest.exists() else None
        code, _, err = run_all(["sync", P, "--source", str(note)])
        self.assertEqual(code, 4, err)
        self.assertEqual(next_step_of(err), f"/ingest {P} --source {note.resolve().relative_to(workspace_path(P).resolve()).as_posix()}")
        self.assertEqual(manifest.read_text(encoding="utf-8") if manifest.exists() else None, before)

    def test_a3_the_suggested_ingest_command_works(self):
        code, _, err = run_all(["sync", P])
        self.assertEqual(code, 4, err)
        step = next_step_of(err)
        self.assertTrue(step.startswith(f"/ingest {P} --source 1_sources/request/"), step)
        self.assertNotIn("<file>", step)
        args = build_parser().parse_args(step[1:].split())
        code, out, err = run_all(["ingest", args.project_id, "--source", args.source])
        self.assertEqual(code, 0, err)


class Ingested(SnapshotWorkspaceCase):
    """A project with its request ingested and one meeting note already synced."""

    @classmethod
    def build_workspace(cls):
        run_ok(["init", P])
        request = drop(P, "request", "request_alta_en.md")
        run_ok(["ingest", P, "--source", str(request)])
        note = drop(P, "meetings", "sync_note_meeting_en.md")
        run_ok(["sync", P, "--source", str(note)])

    def test_a4_kind_is_validated_and_ignored_options_are_said_when_already_loaded(self):
        note = workspace_path(P) / "1_sources" / "meetings" / "sync_note_meeting_en.md"
        code, _, err = run_all(["sync", P, "--source", str(note), "--kind", "bogus"])
        self.assertEqual(code, 3, err)
        code, out, err = run_all(["sync", P, "--source", str(note), "--note", "again", "--digest"])
        self.assertEqual(code, 0, err)
        self.assertIn("--note and --digest not applied", err)
        self.assertRegex(err, r"F-\d+")

    def candidate(self) -> None:
        """An outside note registered twice with different content: the second row is a candidate new version of the first."""
        outside = self.temp / "minuta_comite.md"
        outside.write_text("# Committee minutes\n\nThe approval threshold is reviewed monthly.\n", encoding="utf-8")
        run_ok(["sync", P, "--source", str(outside), "--kind", "meetings"])
        outside.write_text("# Committee minutes\n\nThe approval threshold is reviewed quarterly.\n", encoding="utf-8")
        run_ok(["sync", P, "--source", str(outside), "--kind", "meetings"])

    def test_a7_next_asks_to_confirm_a_candidate_version(self):
        import json

        self.candidate()
        code, out, err = run_all(["next", P])
        self.assertEqual(code, 0, err)
        step = json.loads(out)
        self.assertEqual(step["key"], "hand_edit", step)
        self.assertRegex(step["command"], rf"^/sources {P} --id F-\d+ --superseded-by F-\d+$")
        code, _, err = run_all(step["command"][1:].split())
        self.assertEqual(code, 0, err)
        self.assertNotEqual(json.loads(run_all(["next", P])[1])["key"], "hand_edit")

    def test_a8_replace_over_a_hand_edited_primary_supersedes_the_old_row(self):
        from sentinel.sources import load_source_manifest

        request = workspace_path(P) / "1_sources" / "request" / "request_alta_en.md"
        request.write_text(request.read_text(encoding="utf-8") + "\nThe approval threshold is 5000.\n", encoding="utf-8")
        run_ok(["ingest", P, "--source", str(request), "--replace"])
        rows = {r["id"]: r for r in load_source_manifest(P)["registry"] if "request" in " ".join(r.get("paths") or [])}
        self.assertTrue(rows, load_source_manifest(P)["registry"])
        old, new = min(rows.values(), key=lambda r: r["id"]), max(rows.values(), key=lambda r: r["id"])
        self.assertNotEqual(old["id"], new["id"], rows)
        self.assertEqual(old.get("superseded_by"), new["id"], rows)
        self.assertEqual(old.get("validity"), "superseded", rows)
        self.assertEqual(new.get("validity", "current"), "current")
        self.assertFalse(new.get("pending_version_of"), rows)

    def set_language(self, language: str) -> None:
        import json

        path = workspace_path(P) / ".sentinel" / "state.json"
        if not path.exists():
            from sentinel.core import layout

            path = workspace_path(P) / layout.rel("state")
        state = json.loads(path.read_text(encoding="utf-8"))
        state["project_language"] = language
        path.write_text(json.dumps(state, indent=2), encoding="utf-8")  # injects: the workspace language, to test both languages on one built workspace

    def test_a9_intake_texts_follow_the_workspace_language(self):
        import json

        request = workspace_path(P) / "1_sources" / "request" / "request_alta_en.md"
        outcomes: dict[str, dict[str, str]] = {}
        for language in ("es", "en"):
            self.set_language(language)
            got = outcomes[language] = {}
            got["replace_change"] = run_all(["ingest", P, "--source", str(request), "--change", "--replace"])[2]
            got["close_id"] = run_all(["change", P, "--close", "bad", "--by", "Ana"])[2]
            got["next"] = json.loads(run_all(["next", P])[1])["text"]
            body = workspace_path(P) / "1_sources" / "meetings" / f"nota_{language}.md"
            body.write_text(f"Compras revisa el umbral ({language}).\nOtra linea de prosa sin respuesta.\n", encoding="utf-8")
            run_ok(["sync", P, "--source", str(body)])
            got["next_after_prose"] = json.loads(run_all(["next", P])[1])["text"]
            change = shutil.copyfile(INC9B / "change_request_en.md", self.temp / f"cambio_{language}.md")
            run_ok(["ingest", P, "--source", str(change), "--change"])
            got["already_open"] = run_all(["ingest", P, "--source", str(change), "--change"])[2]
        # Spanish workspace: Spanish words; English workspace: no Spanish ones (and the other way round)
        self.assertIn("no van juntos", outcomes["es"]["replace_change"])
        self.assertIn("do not go together", outcomes["en"]["replace_change"])
        self.assertIn("recibe un id de cambio", outcomes["es"]["close_id"])
        self.assertIn("takes a change id", outcomes["en"]["close_id"])
        self.assertIn("ya está abierto como", outcomes["es"]["already_open"])
        self.assertIn("is already open as", outcomes["en"]["already_open"])
        self.assertNotIn("Prose is stored", outcomes["es"]["next_after_prose"])
        self.assertNotRegex(outcomes["es"]["next"], r"\b(Run|Confirm|Send|Close)\b")
        self.assertNotRegex(outcomes["en"]["next"], r"\b(Corré|Confirmá|Mandale|Cerrá)\b")
        self.assertNotRegex(outcomes["es"]["next_after_prose"], r"\b(Run|Prose|Rewrite)\b")
        self.assertNotRegex(outcomes["en"]["next_after_prose"], r"\b(Corré|prosa|Reescribilas)\b")


class NextStepsLanguage(unittest.TestCase):
    def test_every_next_step_has_a_spanish_text_or_its_own_localisation(self):
        from sentinel import readiness_verdict as rv

        own = {"coverage_question", "overlap_question", "unsorted_source", "hand_edit", "health"}  # localised by their own tables
        self.assertEqual(set(rv.NEXT_STEPS) - own - set(rv.NEXT_STEPS_ES), set())
        for key, (title, text) in rv.NEXT_STEPS_ES.items():
            self.assertEqual(rv.NEXT_STEPS[key][1].count("{"), text.count("{"), key)  # the same placeholders


class Extras(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        run_ok(["init", P])

    def test_format_refusal_has_a_next_step(self):
        pdf = self.temp / "norma.pdf"
        pdf.write_bytes(b"%PDF-1.4 synthetic")
        code, _, err = run_all(["ingest", P, "--source", str(pdf)])
        self.assertEqual(code, 3, err)
        self.assertIn("Markdown", next_step_of(err))

    def test_request_in_another_kinds_folder_is_warned(self):
        misplaced = drop(P, "meetings", "request_alta_en.md")
        code, out, err = run_all(["ingest", P, "--source", str(misplaced)])
        self.assertEqual(code, 0, err)
        self.assertIn(f"/sources {P} --id F-", err)
        self.assertIn("--kind request", err)


class LibraryOwnWithoutProjects(unittest.TestCase):
    def test_unknown_own_client_does_not_suggest_the_reserved_name(self):
        import os
        import tempfile

        old = Path.cwd()
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            try:
                code, _, err = run_all(["library", "_own", "--add", str(INC9B / "data_rules_v1_en.md"), "--kind", "regulations"])
            finally:
                os.chdir(old)
        self.assertEqual(code, 3, err)
        self.assertNotIn("--client _own", next_step_of(err))
        self.assertTrue(next_step_of(err), err)


class SetupStatus(unittest.TestCase):
    def test_a5_status_mismatch_is_a_gate_with_the_install_as_next_step(self):
        from unittest import mock

        fake = {"status": "mismatch", "path": "model", "files": [{"name": "model.safetensors", "ok": False}]}
        with mock.patch("sentinel.semantic_setup.semantic_status", return_value=fake):
            code, _, err = run_all(["setup", "--status"])
        self.assertEqual(code, 4, err)
        self.assertIn("model.safetensors", err)
        self.assertEqual(next_step_of(err), "/setup --semantic-memory")


class MigratedClient(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        run_ok(["init", P, "--client", "ACME"])

    def test_a6_migrate_with_another_client_is_refused_and_the_same_is_a_noop(self):
        code, _, err = run_all(["migrate", P, "--client", "OTRO"])
        self.assertEqual(code, 3, err)
        self.assertIn("ACME", err)
        code, out, err = run_all(["migrate", P, "--client", "ACME"])
        self.assertEqual(code, 0, err)


if __name__ == "__main__":
    unittest.main()
