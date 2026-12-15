"""H29a R-a Task 15 fix round (rulings R45-R47): the confirm command of a hand edit runs as printed, /migrate tells a git
user what the repo .gitignore needs, a bare /sync before /ingest refuses up front, and the smaller review findings.

Synthetic Compras fixtures only. The git tests use a throwaway repository in the temp folder (no network) and skip when
git is missing.
"""
from __future__ import annotations

import json
import shlex
import shutil
import subprocess
import unittest
from pathlib import Path

from sentinel.core import layout
from sentinel.core.paths import InvalidClientId, validate_client_id
from tests.h29a_support import (
    INPUTS, PA, JsonBackend, cli, drop, ingest_request, init_project, ok, registry, row_with_path, unpack_legacy_as, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

PID = "PROV_LEG"


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.test", *args], cwd=cwd,
                          capture_output=True, text=True, timeout=60)


class TestConfirmCommandRuns(unittest.TestCase):
    """I1 (R45): the command Sentinel prints for a hand edit works from the repo root, and so does a project path."""

    def _edited(self) -> tuple[Path, dict]:
        base = init_project()
        ingest_request(base)
        target = drop(base, "1_sources/technology/api-contract-proveedores.yaml.md", INPUTS / "api-contract-proveedores.yaml.md")
        ok("sync", PA)
        row = row_with_path(registry(), "1_sources/technology/api-contract-proveedores.yaml.md")
        target.write_text(target.read_text(encoding="utf-8") + "\nTambien responde 409 por CUIT duplicado.\n", encoding="utf-8")
        return target, row

    def test_emitted_commands_run_verbatim_from_the_repo_root(self) -> None:
        for where in ("sync", "next"):
            with workdir():
                _target, row = self._edited()
                if where == "sync":
                    command = ok("sync", PA).json["candidate_versions"][0]["message"].rsplit(": ", 1)[1]
                else:
                    command = ok("next", PA).json["command"]
                parts = shlex.split(command)
                self.assertEqual(parts[0], "/sync", command)
                res = cli(parts[0].lstrip("/"), *parts[1:])
                self.assertEqual(res.code, 0, (command, res.err[-300:]))
                self.assertNotEqual(res.json["source_id"], row["id"])

    def test_a_project_relative_source_also_works(self) -> None:
        with workdir():
            _target, row = self._edited()
            res = ok("sync", PA, "--source", "1_sources/technology/api-contract-proveedores.yaml.md")
            self.assertNotEqual(res.json["source_id"], row["id"])

    def test_project_relative_fallback_stays_inside_the_project(self) -> None:
        with workdir() as root:
            base = init_project()
            ingest_request(base)
            (Path(root) / "workspaces" / "_own" / "fuera.md").write_text("Nota de compras fuera del proyecto.\n", encoding="utf-8")
            before = len(registry())
            res = cli("sync", PA, "--source", "../../fuera.md", "--kind", "meetings")  # resolves above the project
            self.assertEqual(res.code, 3, res.err[-300:])
            self.assertEqual(len(registry()), before)

    def test_next_step_names_the_repo_relative_path(self) -> None:
        with workdir():
            self._edited()
            text = json.dumps(ok("next", PA).json)
            self.assertIn("workspaces/_own/projects/PROV_ALTA/1_sources/technology/api-contract-proveedores.yaml.md", text)


class TestSyncBeforeIngest(unittest.TestCase):
    def test_bare_sync_before_ingest_refuses_before_any_row_is_opened(self) -> None:
        with workdir():
            base = init_project()
            drop(base, "1_sources/meetings/kickoff.md", "# Kickoff\n\nCompras revisa el alta de proveedores.\n")
            res = cli("sync", PA)
            self.assertEqual(res.code, 4, res.err[-300:])  # rel-061 A1: a missing prerequisite is a gate (4), like /harvest and /sync --source
            self.assertIn("/ingest PROV_ALTA --source 1_sources/request/", res.err + res.out)
            self.assertEqual(registry(), [])


class TestClientNames(unittest.TestCase):
    def test_layout_words_are_reserved_as_client_names(self) -> None:
        for name in ("projects", "library", "Projects", "_own", "_template"):
            with self.assertRaises(InvalidClientId, msg=name):
                validate_client_id(name)
        self.assertEqual(validate_client_id("COMPRAS"), "COMPRAS")
        with workdir():
            res = cli("init", "PROV_X", "--client", "projects")
            self.assertEqual(res.code, 3, res.err[-300:])


class TestReadmeWrites(unittest.TestCase):
    def test_readme_lists_the_three_writes(self) -> None:
        from sentinel.layout_index import TEXT  # noqa: F401  (the renderer's table)
        for language, needles in (("es", ("redacta", "copia", "respuesta")), ("en", ("redacts", "copies", "snapshot"))):
            door = TEXT[language]["door_sources"]
            for needle in needles:
                self.assertIn(needle, door, (language, door))


class TestMigrateGitignoreNotes(unittest.TestCase):
    """I2 (R46) and M2 (R47)."""

    def test_old_release_rules_are_sentinel_lines(self) -> None:
        from sentinel.migrate import MigrationPlan, _v2_gitignore

        old = layout_legacy_gitignore() + "\n08_context_packs/r*/views/*.html\n.series_work/\nmine/\n"
        plan = MigrationPlan(PID, "_own", [], [], [], [], False)
        new, translated = _v2_gitignore(old, plan)
        self.assertNotIn("08_context_packs/r*/views/*.html", new)
        self.assertNotIn(".series_work/", new)
        self.assertIn("mine/", new)
        self.assertEqual(translated, [])

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_migrate_names_the_line_and_never_edits_the_root_gitignore(self) -> None:
        with workdir() as folder:
            folder = Path(folder)
            unpack_legacy_as(folder, PID)
            root_rules = "workspaces/*\n!workspaces/_template/\n!workspaces/PROV_LEG/\n"
            (folder / ".gitignore").write_text(root_rules, encoding="utf-8")
            self.assertEqual(_git(folder, "init", "-q").returncode, 0)
            _git(folder, "add", "-A")
            _git(folder, "commit", "-q", "-m", "versioned")
            dry = ok("migrate", PID).json
            line = "!workspaces/_own/"
            self.assertTrue(any(line in note for note in dry["notes"]), dry["notes"])
            report = (folder / "workspaces" / PID / "2_work" / "migration_report.md").read_text(encoding="utf-8")
            self.assertIn(line, report)
            applied = ok("migrate", PID, "--apply").json
            self.assertTrue(any(line in note for note in applied["notes"]), applied["notes"])
            self.assertEqual((folder / ".gitignore").read_text(encoding="utf-8"), root_rules)
            from sentinel.doctor import tracked_workspaces_ignored_check

            check = tracked_workspaces_ignored_check(folder)
            self.assertEqual(check["status"], "WARN", check)
            self.assertIn("!workspaces/<client>/", check["detail"])

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_no_note_when_the_new_path_is_versionable_or_there_is_no_git(self) -> None:
        with workdir() as folder:
            folder = Path(folder)
            unpack_legacy_as(folder, PID)
            self.assertEqual(ignore_notes(ok("migrate", PID).json["notes"]), [])  # not a git repo: skipped quietly
            self.assertEqual(_git(folder, "init", "-q").returncode, 0)
            (folder / ".gitignore").write_text("workspaces/*\n!workspaces/_own/\n", encoding="utf-8")
            self.assertEqual(ignore_notes(ok("migrate", PID).json["notes"]), [])  # already covered


def ignore_notes(notes: list[str]) -> list[str]:
    """The dry run of a 0.5x workspace also carries the layout 3 note (R-b); only the gitignore notes matter here."""
    return [note for note in notes if "layout 3" not in note]


def layout_legacy_gitignore() -> str:
    from sentinel.workspace import workspace_gitignore

    with layout.active("legacy"):
        return workspace_gitignore()


if __name__ == "__main__":
    unittest.main()
