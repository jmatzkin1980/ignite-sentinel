"""IMP-441 (Task 2): refusals with a next step and CLI texts without internal ids, one test per row (D-18..D-22, D-26, D-28, D-34..D-36)."""
from __future__ import annotations

import argparse
import os
import re
import tempfile
import unittest
from pathlib import Path

from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX, P, JsonBackend, build_to_backlog, cli, next_step, ok, stage, workdir
from sentinel.core import layout
from sentinel.core.paths import workspace_path

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


class TestCliTextsInc9d(unittest.TestCase):
    def test_d18_setup_status_parses_alone_and_bare_setup_names_both_flags(self) -> None:
        from sentinel.commands import build_parser

        args = build_parser().parse_args(["setup", "--status"])
        self.assertTrue(args.status and not args.semantic_memory)
        bare = cli("setup")
        self.assertEqual(bare.code, 3, bare.err)
        step = next_step(bare.err)
        self.assertIn("--semantic-memory", step)
        self.assertIn("--status", step)

    def test_d19_offline_folder_is_validated_before_the_package(self) -> None:
        from sentinel.semantic_setup import SetupError, install_semantic_memory, load_manifest

        manifest = load_manifest()
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(SetupError) as gone:
                install_semantic_memory(home=Path(home), offline_from=Path(home) / "nope")
            self.assertIn("nope", str(gone.exception))
            self.assertEqual(gone.exception.kind, "input")
            with self.assertRaises(SetupError) as partial:
                install_semantic_memory(home=Path(home), offline_from=Path(empty))
            self.assertEqual(partial.exception.kind, "input")
            self.assertNotIn("model2vec", str(partial.exception))
            from sentinel.semantic_setup import _model

            names = [str(entry["name"]) for entry in _model(manifest)["files"]]
            self.assertTrue(any(name in str(partial.exception) for name in names), str(partial.exception))

    def test_d21_view_names_the_command_that_makes_each_artifact(self) -> None:
        with workdir():
            ok("init", P)
            for artifact, token in (("prototype-trace", "--trace"), ("prototype", "--inventory"), ("prototype-manual", "--manual")):
                res = cli("view", P, "--artifact", artifact)
                self.assertEqual(res.code, 4, res.err)
                self.assertIn(token, next_step(res.err), artifact)
            res = cli("view", P, "--artifact", "brief")
            self.assertEqual(res.code, 4, res.err)
            self.assertTrue(next_step(res.err).startswith("/"), res.err)

    def test_d22_split_assess_without_a_brief_is_a_gate_with_a_brief_step(self) -> None:
        with workdir():
            stage(["request_alta_en.md"], FX)
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            res = cli("split", P, "--assess")
            self.assertEqual(res.code, 4, res.err)
            self.assertTrue(next_step(res.err).startswith(f"/brief {P} --profile UI --genesis greenfield"), res.err)

    def test_d26_no_help_text_carries_an_internal_id(self) -> None:
        from sentinel.commands import build_parser

        leaks: list[str] = []

        def walk(parser: argparse.ArgumentParser, name: str) -> None:
            for action in parser._actions:
                if re.search(r"IMP-\d|H\d+ inc|T\d+-\d+", str(action.help or "")):
                    leaks.append(f"{name} {action.dest}")
                if isinstance(action, argparse._SubParsersAction):
                    for sub_name, sub in action.choices.items():
                        walk(sub, f"{name} {sub_name}".strip())

        walk(build_parser(), "")
        self.assertEqual(leaks, [])

    def test_d28_invalid_id_example_is_neutral(self) -> None:
        from sentinel.core.paths import PROJECT_ID_EXAMPLE

        self.assertEqual(PROJECT_ID_EXAMPLE, "ALTA_PROV")
        self.assertIn("ALTA_PROV", cli("init", "bad id").err)

    def test_d35_harvest_rejection_lists_the_loaded_files(self) -> None:
        with workdir():
            stage(["change_request_en.md", "change_baseline_sad_en.md", "change_harvest_missing_doc_en.md"])
            ok("init", P)
            cid = ok("ingest", P, "--source", "input/change_request_en.md", "--change").json["change_id"]
            ok("sources", P, "--load", "input/change_baseline_sad_en.md", "--role", "linea_de_base", "--change", cid)
            res = cli("harvest", P, "--source", "input/change_harvest_missing_doc_en.md", "--change", cid)
            self.assertEqual(res.code, 3, res.err)
            self.assertRegex(res.err, r"loaded as .*change_baseline_sad_en")
            self.assertIn("/sources", next_step(res.err))


class TestBacklogRefusalsInc9d(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage(["assumptions_alta_en.json"])
        build_to_backlog()

    def test_d20_illegal_move_lists_each_legal_state_as_a_command(self) -> None:
        res = cli("story-status", P, "--story", "US-001", "--set", "Done")
        self.assertEqual(res.code, 3, res.err)
        step = next_step(res.err)
        for state in ("Ready", "Blocked", "Stale"):  # LEGAL_TRANSITIONS["Draft"]
            self.assertIn(f"/story-status {P} --story US-001 --set {state}", step)
        self.assertNotIn("--set In Progress", step)

    def test_d34_closed_gap_refusal_leaves_the_register_untouched(self) -> None:
        res = cli("assume", P, "--source", "input/assumptions_alta_en.json")
        self.assertEqual(res.code, 3, res.err)
        self.assertIn(f"/resolve-gaps {P} --source ANSWERS", next_step(res.err))  # rel-061 B1: the /gaps disposition was refused
        self.assertIn("reopened_false_premise", next_step(res.err))
        register = layout.artifact_path(workspace_path(P), "assumptions")
        self.assertFalse(register.exists() and "ASM-USERS-SCOPE" in register.read_text(encoding="utf-8"))

    def test_d36_digest_text_names_the_closed_gap(self) -> None:
        line = "The target users or personas are explicit now: the Purchasing analysts are the target users of the form."
        Path("input/minutes_users.md").write_text(f"# Follow-up minutes\n\n{line}\n", encoding="utf-8")
        digest = ok("sync", P, "--source", "input/minutes_users.md", "--kind", "meetings", "--digest").json["interaction_digest"]
        text = Path(digest["digest_path"]).read_text(encoding="utf-8")
        self.assertIn("already closed", text)
        self.assertIn("GAP-USERS", text)
        self.assertEqual(digest["gap_answer_candidates"], [])


if __name__ == "__main__":
    unittest.main()
