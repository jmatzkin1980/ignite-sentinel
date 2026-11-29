"""IMP-441 (task 1, serves Task 7): the commands of a project do not label an event as a change, `saved_answers` lists only answers.

D-40: `/resolve-gaps` and `/refine-backlog` of a project print `EVT-nnn`, never `CHG-nnn` (a change that does not exist).
D-31: `/ingest --replace` lists the answer files, not Sentinel's reports about them.
D-23: a `GAP-FEEDBACK-nnn` block handed to `/resolve-gaps` is told where it is answered.
Fields and ids only.
"""
from __future__ import annotations

import json
import os
import re
import unittest
from pathlib import Path

from tests.guide_paths import expected_defect
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import P, JsonBackend, build_to_backlog, cli, ok, stage, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

CHANGE_ID = re.compile(r"\bCHG-\d{3}\b")
FEEDBACK_ANSWER = """### GAP-FEEDBACK-001
- Answer: Scanned tax certificates up to 20 MB are accepted by the approvals queue.
- Owner / source: Backend team
- Evidence or reference: Build note of the backend team, 2026-11-21
- Decision status: confirmed
"""


class TestIdsOfProjectCommands(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage(["answers_alta_round2_en.md", "refinement_alta_en.json", "feedback_alta_en.json"])
        Path("input/feedback-answer.md").write_text(FEEDBACK_ANSWER, encoding="utf-8")
        build_to_backlog()
        ok("quality", P)

    @expected_defect("D-40")
    def test_resolve_gaps_of_a_project_prints_an_event_not_a_change(self) -> None:
        res = ok("resolve-gaps", P, "--source", "input/answers_alta_round2_en.md")
        self.assertEqual(res.json["closed"], ["GAP-BUSINESS-RULES"])
        self.assertEqual(CHANGE_ID.findall(res.out), [], "a project /resolve-gaps names a change that does not exist")
        self.assertRegex(str(res.json.get("event_id", "")), r"^EVT-\d{3}$")

    @expected_defect("D-40")
    def test_refine_backlog_of_a_project_prints_no_change_id(self) -> None:
        res = ok("refine-backlog", P, "--source", "input/refinement_alta_en.json")
        self.assertEqual(CHANGE_ID.findall(res.out), [], "a project /refine-backlog names a change that does not exist")

    @expected_defect("D-31")
    def test_saved_answers_list_only_the_answer_files(self) -> None:
        ok("resolve-gaps", P, "--source", "input/answers_alta_round2_en.md")
        saved = ok("ingest", P, "--source", "input/request_alta_en.md", "--replace").json["replaced"]["saved_answers"]
        names = sorted(Path(item).name for item in saved)
        self.assertEqual(names, ["answers_alta_en.md", "answers_alta_round2_en.md"], "`saved_answers` lists reports as well")

    @expected_defect("D-23")
    def test_an_answer_to_a_feedback_gap_is_told_where_it_goes(self) -> None:
        ok("implementation-feedback", P, "--source", "input/feedback_alta_en.json")
        res = cli("resolve-gaps", P, "--source", "input/feedback-answer.md")
        self.assertEqual(res.code, 0, res.err)
        self.assertEqual(res.json["closed"], [])
        self.assertIn("/implementation-feedback", res.out, "a GAP-FEEDBACK answer is only called 'not in gaps.md'")


class TestChangeCommandsKeepTheirChangeId(unittest.TestCase):
    def test_resolve_gaps_of_a_change_still_prints_the_change(self) -> None:
        """Control, green today and after Task 7: with `--change` the id printed is the change's own."""
        with workdir():
            stage(["change_modify_request_en.md", "change_modify_scope_en.md"])
            ok("init", P)
            cid = ok("ingest", P, "--source", "input/change_modify_request_en.md", "--change").json["change_id"]
            res = ok("resolve-gaps", P, "--source", "input/change_modify_scope_en.md", "--change", cid)
            self.assertEqual(res.json["change_id"], cid)


if __name__ == "__main__":
    unittest.main()
