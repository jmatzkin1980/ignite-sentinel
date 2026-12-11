"""IMP-439 (D-04, D-05): the series follows the owner's decisions Q3 and Q4.

Q3: `GAP-SPLIT-CLIENT` is operational. Answering it is recorded and rebuilds no brief, so the next `/split --move` is
accepted; a real change of the brief after `--confirm` still refuses it, and a closed release is never in
`stale_derivations`.
Q4: every release closed and a unit lands on one of them: `/next --change` asks for `/split --propose` and `/validate --change`
names the unit, in es and en; with a release still open, `/next` keeps routing the unit with `--move`.
"""
from __future__ import annotations

import hashlib
import json
import os
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from tests import test_guide_scenarios_change as C
from tests.test_guide_scenarios_project import FX, P, cli, ok, stage, workdir
from sentinel.core import layout

_OLD = None


def setUpModule() -> None:
    global _OLD
    _OLD = os.environ.get("SENTINEL_MEMORY_BACKEND")
    os.environ["SENTINEL_MEMORY_BACKEND"] = "json"


def tearDownModule() -> None:
    if _OLD is None:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    else:
        os.environ["SENTINEL_MEMORY_BACKEND"] = _OLD
    C.tearDownModule()


BA = ["--ba", "Ana Ruiz", "--tech", "Platform Team"]
FILES = ["series_request_en.md", "series_answers_en.md", "series_proposal_en.json", "series_client_confirms_en.md"]
OTHER_ANSWER = """### GAP-BUSINESS-RULES
- Answer: A supplier registration above 10,000 USD needs a second approval by a Compliance reviewer.
- Owner / source: Client workshop
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed
"""


def brief_bytes() -> bytes:
    return (layout.artifact_path(workspace_path(P), "brief")).read_bytes()


def confirmed_series() -> None:
    """A project cut in three releases and confirmed, nothing closed yet (the folder is the current one)."""
    stage(FILES)
    Path("input").joinpath("other-answer.md").write_text(OTHER_ANSWER, encoding="utf-8")
    ok("init", P)
    ok("ingest", P, "--source", "input/series_request_en.md")
    ok("resolve-gaps", P, "--source", "input/series_answers_en.md")
    ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
    ok("split", P, "--propose", "--source", "input/series_proposal_en.json")
    ok("split", P, "--confirm", *BA)


MOVE = ["split", P, "--move", "--unit", "C-03", "--from", "r3", "--to", "r2", "--reason", "payment setup goes with approval", *BA]


class TestQ3SplitClientIsOperational(unittest.TestCase):
    def test_q3_answering_split_client_does_not_hold_next_move(self) -> None:
        with workdir():
            confirmed_series()
            before = brief_bytes()
            answered = ok("resolve-gaps", P, "--source", "input/series_client_confirms_en.md").json
            self.assertEqual(answered["closed"], ["GAP-SPLIT-CLIENT"])
            self.assertNotIn("brief_v2", answered)
            self.assertEqual(brief_bytes(), before, "answering the client's gap rebuilt the brief the series was confirmed on")
            moved = cli(*MOVE)
            self.assertEqual(moved.code, 0, moved.err)
            self.assertEqual(moved.json["status"], "moved")

    def test_q3_split_client_does_not_block_r1_derivation(self) -> None:
        with workdir():
            confirmed_series()
            ok("resolve-gaps", P, "--source", "input/series_client_confirms_en.md")
            derived = cli("specs", P, "--release", "r1")
            self.assertEqual(derived.code, 0, derived.err)
            self.assertEqual(ok("next", P, "--release", "r1").json["key"], "backlog")

    def test_other_brief_changes_still_refuse_move(self) -> None:
        """The guard was not loosened: a real change of the brief after `--confirm` refuses `--move`."""
        with workdir():
            confirmed_series()
            before = brief_bytes()
            ok("resolve-gaps", P, "--source", "input/other-answer.md")
            self.assertNotEqual(brief_bytes(), before, "the answer to a business gap must rewrite the brief")
            moved = cli(*MOVE)
            self.assertEqual(moved.code, 4, moved.out)
            self.assertIn("the brief changed since the series was confirmed; run /split --propose again", moved.err)

    def test_move_stale_derivations_exclude_closed_release(self) -> None:
        """Page 12, scenario 5: r1 is closed when scope moves; it is not derived again, so it is not in the list."""
        project = C.project_series()
        self.assertEqual(project["move"].json["status"], "moved")
        self.assertEqual(project["move"].json["stale_derivations"], [])
        self.assertNotIn("r1", project["move_with_criterion"].json["stale_derivations"])


class TestQ4LateUnitWithNoOpenRelease(unittest.TestCase):
    def test_q4_closed_release_no_open_next_asks_split_propose(self) -> None:
        nxt = C.change_series()["next_no_open_release"].json
        self.assertEqual(nxt["key"], "series_closed_units")
        self.assertIn("SPEC-U-009 (r3)", nxt["text"])
        self.assertTrue(nxt["command"].startswith(f"/split {C.PID} --change {C.chain().facts['cid']} --propose"), nxt["command"])
        self.assertNotIn("--move", nxt["command"])

    def test_q4_validate_names_unit_and_propose(self) -> None:
        validate = C.change_series()["validate_no_open_release"]
        self.assertEqual(validate.code, 5)
        cid = C.chain().facts["cid"]
        self.assertIn(f"SPEC-U-009 lands on r3, which is closed: propose a new release with /split {C.PID} --change {cid} --propose",
                      json.dumps(validate.json["findings"]))
        self.assertEqual([c["status"] for c in validate.json["checks"] if c["id"] == "release_series"], ["FAIL"])

    def test_q4_validate_names_unit_and_propose_in_spanish(self) -> None:
        from sentinel.change_validation import TEXT

        message = TEXT["es"]["series_closed_unit"].format(unit="SPEC-U-009", rid="r3", change="CHG-001", project=P)
        self.assertEqual(message, f"SPEC-U-009 llega a r3, cerrada: proponé una release nueva con /split {P} --change CHG-001 --propose")

    def test_q4_next_without_open_release_in_spanish(self) -> None:
        from sentinel.readiness_verdict import CHANGE_COMMANDS, CHANGE_TEXT

        es, en = CHANGE_TEXT["es"]["series_closed_units_none"], CHANGE_TEXT["en"]["series_closed_units_none"]
        for title, text in (es, en):
            self.assertTrue(title and "{units}" in text and "--propose" in text)
        self.assertIn("--propose", CHANGE_COMMANDS["series_closed_units_none"])

    def test_q4_with_open_release_still_routes_move(self) -> None:
        nxt = C.change_series()["next_closed_units"].json
        self.assertEqual(nxt["key"], "series_closed_units")
        self.assertIn("--move --unit SPEC-U-008 --from r1 --to r2", nxt["command"])


if __name__ == "__main__":
    unittest.main()
