"""rel-061 D-6 (owner ruling A): the gaps, brief, PRD and specs of a change are governed like the project's own.

A hand edit inside an open change is flagged by `/health` with the project's finding (`hand_edit_outside_cli`) and
`/change --close` refuses it (exit 4) naming the owning command; what Sentinel's own commands write is never flagged.
The fixture is the change walk of tests/test_rel056_change_close.py (a closeable change).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import SnapshotWorkspaceCase, run_ok  # noqa: E402
from sentinel import change_close  # noqa: E402
from sentinel.health import run_health  # noqa: E402
from sentinel.health_text import render_line  # noqa: E402
from sentinel.protocols import hand_edited_artifacts  # noqa: E402
from test_rel056_change_close import BY, CID, PROJECT, base, change, cli, mark_cells_reviewed, walk_to_done  # noqa: E402

GAPS = f"4_changes/{CID}/2_work/gaps.md"
BRIEF = f"4_changes/{CID}/3_deliverables/brief/project-brief.md"
SPECS = f"4_changes/{CID}/3_deliverables/specs/specs.md"
# the file, the owning command that re-writes it (the next step of the refusal)
OWNERS = ((GAPS, "gaps"), (BRIEF, "brief"), (SPECS, "specs"))


def hand_edit(rel: str) -> None:
    path = base() / rel
    path.write_text(path.read_text(encoding="utf-8") + "\n<!-- hand edit -->\n", encoding="utf-8")


def edit_warnings() -> list[str]:
    return [w for w in run_health(PROJECT)["warnings"] if "edited outside the CLI" in w]


class ChangeGovernance(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        walk_to_done()
        mark_cells_reviewed()

    def setUp(self) -> None:
        super().setUp()
        from sentinel.core.io import forget_read_snapshots

        forget_read_snapshots()  # the workspace was restored from the snapshot: no stale optimistic-write memory

    def test_what_sentinel_wrote_is_registered_and_not_flagged(self):
        from sentinel.core.state import read_state

        registered = read_state(PROJECT).get("artifact_hashes", {})
        for rel, _command in OWNERS:
            self.assertIn(rel, registered)
        self.assertEqual(hand_edited_artifacts(PROJECT), [])
        self.assertEqual(edit_warnings(), [])
        self.assertEqual(change_close.close_gates(PROJECT, CID), [])

    def test_a_sentinel_rewrite_is_not_flagged(self):
        for command in ("gaps", "brief", "specs"):
            code, _out, err = cli([command, PROJECT, "--change", CID])
            self.assertEqual(code, 0, err)
            self.assertEqual(hand_edited_artifacts(PROJECT), [], command)
            self.assertEqual(edit_warnings(), [], command)

    def check_hand_edit(self, rel: str, command: str) -> None:
        hand_edit(rel)
        self.assertTrue([w for w in edit_warnings() if rel in w])  # health names the change file
        self.assertEqual(hand_edited_artifacts(PROJECT), [rel])
        code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 4, err)
        self.assertIn("hand_edit", err)
        self.assertIn(rel, err)
        self.assertIn(f"/{command} {PROJECT} --change {CID}", err)  # the next step: the owning command
        self.assertFalse(change().get("status"))  # nothing closed
        # the owning command re-writes the file (the edit is kept in a copy, as for the project): no gate left
        code, _out, err = cli([command, PROJECT, "--change", CID])
        self.assertEqual(code, 0, err)
        self.assertEqual(hand_edited_artifacts(PROJECT), [])
        self.assertEqual(change_close.close_gates(PROJECT, CID), [])

    def test_a_hand_edit_of_the_change_gaps(self):
        self.check_hand_edit(GAPS, "gaps")

    def test_a_hand_edit_of_the_change_brief(self):
        self.check_hand_edit(BRIEF, "brief")

    def test_a_hand_edit_of_the_change_specs(self):
        self.check_hand_edit(SPECS, "specs")

    def test_after_the_owning_command_the_close_proceeds(self):
        hand_edit(GAPS)
        self.assertEqual(cli(["gaps", PROJECT, "--change", CID])[0], 0)
        code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 0, err)
        self.assertTrue(change().get("status") == "closed" or change().get("close"))

    def test_the_finding_is_the_projects_and_reads_in_es_and_en(self):
        hand_edit(BRIEF)
        line = edit_warnings()[0]
        self.assertIn(f"Governed artifact edited outside the CLI: {BRIEF}.", line)
        self.assertIn("Artefacto gobernado editado fuera del CLI", render_line("hand_edit_outside_cli", line, "es"))
        self.assertIn(BRIEF, render_line("hand_edit_outside_cli", line, "es"))
        self.assertEqual(render_line("hand_edit_outside_cli", line, "en"), line)

    def test_the_refusal_reads_in_both_languages(self):
        hand_edit(SPECS)
        for language, word in (("es", "editados fuera del CLI"), ("en", "edited outside the CLI")):
            with mock.patch.object(change_close, "_language", return_value=language):  # injects: both languages of one refusal without a second change walk
                text = str(change_close._refusal(PROJECT, CID, change_close.close_gates(PROJECT, CID)))
            self.assertIn(word, text)
            self.assertIn(SPECS, text)


if __name__ == "__main__":
    unittest.main()
