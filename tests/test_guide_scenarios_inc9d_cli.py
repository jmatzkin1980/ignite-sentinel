"""IMP-441 (task 1, serves Task 2): every refusal of 0.44.0 with its command, exit code and `next step`, in es and en.

Written before the fixes: a check that contradicts the desired behaviour is marked `@expected_defect("D-nn")`, and the task
that fixes the defect removes the mark. Fields, counts and exit codes only; never paths or bytes.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX_ES, P, JsonBackend, build_to_backlog, cli, next_step, ok, stage, workdir
from tests.test_guide_scenarios_project import FX

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class _SentinelHome:
    """A throw-away `SENTINEL_HOME`, so `/setup` never looks at (or writes to) the real one."""

    def __enter__(self) -> None:
        self.home = tempfile.mkdtemp(prefix="sentinel_home_")
        self.old = os.environ.get("SENTINEL_HOME")
        os.environ["SENTINEL_HOME"] = self.home

    def __exit__(self, *_exc) -> None:
        shutil.rmtree(self.home, ignore_errors=True)
        if self.old is None:
            os.environ.pop("SENTINEL_HOME", None)
        else:
            os.environ["SENTINEL_HOME"] = self.old


class TestRefusalsInc9d(SnapshotWorkspaceCase):
    """The English workspace is built to the backlog once; the Spanish one is a second snapshot of the same chain."""

    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage(["assumptions_alta_en.json"])
        build_to_backlog()

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        old = Path.cwd()
        cls._es_work, cls._es_snapshot = cls._class_dir / "es_work", cls._class_dir / "es_snapshot"
        cls._es_work.mkdir()
        os.chdir(cls._es_work)
        try:
            stage(["assumptions_alta_en.json"])
            build_to_backlog("pedido_alta.md", "respuestas_alta.md", FX_ES)
        finally:
            os.chdir(old)
        shutil.copytree(cls._es_work, cls._es_snapshot)

    def use_spanish(self) -> None:
        os.chdir(self.old_cwd)
        shutil.rmtree(self._es_work, ignore_errors=True)
        shutil.copytree(self._es_snapshot, self._es_work)
        os.chdir(self._es_work)

    def refused(self, res, code: int, command_in_step: str) -> None:
        """A refusal: this exit code, and a `next step` that names the command to run."""
        self.assertEqual(res.code, code, res.err)
        self.assertIn(command_in_step, next_step(res.err), f"the refusal has no executable next step:\n{res.err}")
        self.assertNotIn("|", next_step(res.err))
        self.assertNotIn("PROJECT_ID", next_step(res.err))

    def test_setup_status_alone_is_an_alias_and_bare_setup_names_both_flags(self) -> None:
        with _SentinelHome():
            alone = cli("setup", "--status")
            self.assertNotEqual(alone.code, 2, "`/setup --status` is a usage error: it should be the alias of --semantic-memory --status")
            bare = cli("setup")
            self.assertEqual(bare.code, 3, bare.err)
            step = next_step(bare.err)
            self.assertTrue("--semantic-memory" in step and "--status" in step, f"the next step names both flags:\n{bare.err}")

    @unittest.skipIf(importlib.util.find_spec("model2vec") is not None, "with model2vec installed the folder check already comes first")
    def test_offline_folder_is_checked_before_the_package(self) -> None:
        with _SentinelHome():
            res = cli("setup", "--semantic-memory", "--offline-from", "no_such_folder")
            self.assertEqual(res.code, 3, res.err)
            self.assertIn("no_such_folder", res.err)
            self.assertNotIn("model2vec", res.err.splitlines()[0])

    def test_illegal_story_move_has_a_next_step_in_both_languages(self) -> None:
        for language in ("en", "es"):
            if language == "es":
                self.use_spanish()
            res = cli("story-status", P, "--story", "US-001", "--set", "Done")
            self.refused(res, 3, "/story-status")
            self.assertIn("Ready", next_step(res.err), f"[{language}] the next step names a legal state from Draft")

    def test_view_of_an_ungenerated_artifact_names_the_command_that_makes_it(self) -> None:
        for language in ("en", "es"):
            if language == "es":
                self.use_spanish()
            res = cli("view", P, "--artifact", "prototype-trace")
            self.refused(res, 4, "/prototype")
            self.assertIn("--trace", next_step(res.err), f"[{language}]")

    def test_split_assess_without_a_brief_names_brief_in_both_languages(self) -> None:
        for language, request, source in (("en", "request_alta_en.md", FX), ("es", "pedido_alta.md", FX_ES)):
            with workdir():
                stage([request], source)
                ok("init", P)
                ok("ingest", P, "--source", f"input/{request}")
                res = cli("split", P, "--assess")
                self.refused(res, 4, "/brief")
                self.assertTrue(next_step(res.err).startswith("/brief"), f"[{language}] {res.err}")

    def test_invalid_project_id_message_uses_a_neutral_example(self) -> None:
        res = cli("init", "bad id")
        self.assertEqual(res.code, 3, res.err)
        self.assertIn("for example", res.err)
        self.assertNotIn("ACME", res.err)

    def test_help_texts_carry_no_internal_ids(self) -> None:
        import argparse

        from sentinel.commands import build_parser

        leaks: list[str] = []

        def walk(parser: argparse.ArgumentParser, name: str) -> None:
            for action in parser._actions:
                if re.search(r"\bIMP-\d|\bH\d+ inc\b|\bT\d+-\d+:", str(action.help or "")):
                    leaks.append(f"{name} {action.option_strings or action.dest}")
                if isinstance(action, argparse._SubParsersAction):
                    for sub_name, sub in action.choices.items():
                        walk(sub, f"{name} {sub_name}".strip())

        walk(build_parser(), "")
        self.assertEqual(leaks, [], "internal ids in the --help texts")

    def test_assume_refuses_to_close_a_gap_that_is_already_closed(self) -> None:
        for language in ("en", "es"):
            if language == "es":
                self.use_spanish()
            source = "input/assumptions_alta_en.json"  # `closes_gap` is GAP-USERS, closed by the answers
            if language == "es":  # the quote of the justification has to be in the Spanish evidence
                source = "input/assumptions_alta_es.json"
                Path(source).write_text(Path("input/assumptions_alta_en.json").read_text(encoding="utf-8").replace(
                    "The analyst enters the supplier's tax and bank details", "Los analistas de Compras cargan las altas"), encoding="utf-8")
            res = cli("assume", P, "--source", source)
            self.refused(res, 3, "/")
            self.assertIn("GAP-USERS", res.err, f"[{language}]")

    def test_digest_reports_the_closed_gap_it_would_have_matched(self) -> None:
        from sentinel.interaction_digest import gap_answer_candidates

        line = "The target users or personas are explicit now: the Purchasing analysts are the target users of the form."
        closed = [{"id": "GAP-USERS", "description": "Target users or personas are not explicit."}]
        self.assertTrue(gap_answer_candidates(closed, [(1, line)]), "the line has to match the description for this check to mean something")
        Path("input/minutes_users.md").write_text(f"# Follow-up minutes\n\n{line}\n", encoding="utf-8")
        digest = ok("sync", P, "--source", "input/minutes_users.md", "--kind", "meetings", "--digest").json["interaction_digest"]
        self.assertEqual(digest["gap_answer_candidates"], [], "a closed gap is never a candidate answer")
        matches = digest.get("closed_gap_matches") or []
        self.assertIn("GAP-USERS", [m["gap_id"] for m in matches])
        self.assertEqual({m["reason"] for m in matches if m["gap_id"] == "GAP-USERS"}, {"already closed"})


class TestHarvestRefusalNamesWhatIsLoaded(unittest.TestCase):
    def test_harvest_doc_with_another_name_lists_the_loaded_files(self) -> None:
        with workdir():
            stage(["change_request_en.md", "change_baseline_sad_en.md", "change_harvest_missing_doc_en.md"])
            ok("init", P)
            cid = ok("ingest", P, "--source", "input/change_request_en.md", "--change").json["change_id"]
            ok("sources", P, "--load", "input/change_baseline_sad_en.md", "--role", "linea_de_base", "--change", cid)
            res = cli("harvest", P, "--source", "input/change_harvest_missing_doc_en.md", "--change", cid)
            self.assertEqual(res.code, 3, res.err)
            self.assertIn("/sources", next_step(res.err))
            self.assertIn("change_baseline_sad_en.md", res.err, "the refusal does not say which baseline file is loaded")


if __name__ == "__main__":
    unittest.main()
