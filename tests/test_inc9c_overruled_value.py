"""IMP-439 (task 3, D-01): a value a decision overruled must not stand in what was derived, and `/validate --change` says so.

The control case is the guide change with the OLD wording of the BR-02 proposal (it keeps the request value 5,000,000 while the
decision says 1,000,000): the rows, the specs, the story and the test case carry the loser. The healthy case is the guide own.
"""
from __future__ import annotations

import json
import os
import shutil
import unittest
from pathlib import Path

from tests import test_guide_scenarios_change as C
from tests.change_inc8b_flow import isolated_flow
from sentinel.core import layout

LOSING, DECIDED = C.LOSING, C.DECIDED
_OLD_BACKEND = None
_COPIES: list[Path] = []


def setUpModule() -> None:
    global _OLD_BACKEND
    _OLD_BACKEND = os.environ.get("SENTINEL_MEMORY_BACKEND")
    os.environ["SENTINEL_MEMORY_BACKEND"] = "json"


def tearDownModule() -> None:
    if _OLD_BACKEND is None:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    else:
        os.environ["SENTINEL_MEMORY_BACKEND"] = _OLD_BACKEND
    for path in _COPIES:
        shutil.rmtree(path, ignore_errors=True)
    _COPIES.clear()
    C.tearDownModule()


def copy_of_control(name: str) -> tuple[Path, str]:
    """A private copy of the workspace of the control run, after `/validate` (the shared run stays untouched)."""
    control = C.control()
    cid = C.chain().facts["cid"]
    target = C.tmp_root() / name
    shutil.copytree(C.tmp_root() / "work", target)
    _COPIES.append(target)
    assert control["validate"].code == 5
    return target, cid


def fix_proposal(work: Path, cid: str) -> str:
    text = (C.FIX / "change_proposals_en.md").read_text(encoding="utf-8")
    body = text[text.index("### BR-02"):text.index("### BR-03")]
    path = work / "input" / "fix.md"
    path.write_text(f"# Proposals for {cid}: how each element of the request is treated\n\n{body}", encoding="utf-8")
    return str(path)


class TestOverruledValue(unittest.TestCase):
    def test_validate_fails_when_unit_carries_losing_value(self) -> None:
        validate = C.control()["validate"]
        self.assertEqual((validate.code, validate.json["verdict"]), (5, "INVALID"))
        check = next(c for c in validate.json["checks"] if c["id"] == "decided_values")
        self.assertEqual(check["status"], "FAIL")
        findings = json.dumps(validate.json["findings"])
        for named in ("US-003", "TC-003", "SPEC-U-003", LOSING, DECIDED, "BR-02", "GAP-DIS-23156935", "/extract"):
            self.assertIn(named, findings)

    def test_healthy_fixtures_stay_valid(self) -> None:
        good = C.chain()
        self.assertEqual(good["validate"].json["verdict"], "VALID")
        self.assertNotIn("decided_values", [c["id"] for c in good["validate"].json["checks"]])
        # the shared `work` folder now holds the control run: the healthy workspace is the snapshot taken after its /validate
        healthy = C.tmp_root() / "copy_healthy"
        shutil.copytree(C.tmp_root() / "snap_done", healthy)
        _COPIES.append(healthy)
        with isolated_flow(healthy):
            from sentinel.consolidation_control import losing_values

            self.assertEqual(losing_values(C.PID, good.facts["cid"]), [])

    def test_confirm_replacement_stales_derived_rows(self) -> None:
        work, cid = copy_of_control("copy_stale")
        with isolated_flow(work):
            from sentinel.backlog.status import story_lifecycle_state
            from sentinel.core.io import read_json, write_json
            from sentinel.extraction.consolidation import consolidation_path
            from sentinel.workspace import workspace_path

            self.assertNotEqual(story_lifecycle_state(C.PID).get("US-003", {}).get("status"), "Stale")
            path = consolidation_path(workspace_path(C.PID), cid)
            store = read_json(path, {})
            store["replacements"]["BR-02"]["status"] = "proposed"
            write_json(path, store)
            run = C.Run(work)
            run.do("confirm", "extract", C.PID, "--change", cid, "--confirm-replacement", "BR-02")
            self.assertEqual(story_lifecycle_state(C.PID)["US-003"]["status"], "Stale")
            nxt = run.do("next", "next", C.PID, "--change", cid).json
            self.assertNotEqual(nxt["key"], "done")

    def test_regeneration_clears_it(self) -> None:
        work, cid = copy_of_control("copy_clear")
        with isolated_flow(work):
            from sentinel.consolidation_control import losing_values

            run = C.Run(work)
            c = ["--change", cid]
            run.do("p", "extract", C.PID, *c, "--proposals", fix_proposal(work, cid))
            run.do("ci", "extract", C.PID, *c, "--confirm-item", "BR-02")
            run.do("brief", "brief", C.PID, *c)
            run.do("final", "export", C.PID, "--artifact", "brief", *c, "--final")
            for command in ("specs", "backlog", "quality"):
                run.do(command, command, C.PID, *c)
            validate = run.do("validate", "validate", C.PID, *c)
            self.assertEqual(validate.json["verdict"], "VALID")
            self.assertEqual(losing_values(C.PID, cid), [])

    def test_value_in_words_detected(self) -> None:
        from sentinel.consolidation_control import _holds

        self.assertTrue(_holds(LOSING, "above five million the head approves"))
        self.assertTrue(_holds("5.000.000", "por encima de cinco millones se aprueba"))
        self.assertTrue(_holds("5.000.000", "por encima de 5 millones se aprueba"))
        self.assertTrue(_holds("500.000", "quinientos mil"))
        self.assertFalse(_holds(LOSING, "above fifty million, or one million"))
        self.assertFalse(_holds(LOSING, "an amount above 5,000,0001"))
        work, cid = copy_of_control("copy_words")
        with isolated_flow(work):
            from sentinel.consolidation_control import losing_values
            from sentinel.workspace import workspace_path

            for folder in (layout.rel("specs_dir"), layout.rel("backlog_dir"), layout.rel("quality_dir")):
                for path in (workspace_path(C.PID) / folder).rglob("*.md"):
                    text = path.read_text(encoding="utf-8")
                    path.write_text(text.replace(LOSING, "five million"), encoding="utf-8")
            found = losing_values(C.PID, cid)
            self.assertTrue(found and any(p.endswith("US-003.md") for p in found[0]["derived_in"]))

    def test_closed_release_unit_flagged_not_restaled(self) -> None:
        work, cid = copy_of_control("copy_closed")
        with isolated_flow(work):
            from sentinel.consolidation_control import losing_values, stale_losing_stories
            from sentinel.core.io import write_json
            from sentinel.series_scope import series_dir
            from sentinel.workspace import workspace_path

            base = workspace_path(C.PID)
            (layout.artifact_path(base, "specs_dir", change=cid, release="r1")).mkdir(parents=True)
            (layout.artifact_path(base, "specs", change=cid, release="r1")).write_text(f"The threshold is {LOSING}.\n", encoding="utf-8")
            series_dir(base, cid).mkdir(parents=True, exist_ok=True)
            write_json(layout.artifact_path(base, "series_dir", change=cid, name="partition.json"), {"status": "confirmed", "releases": ["r1"], "closed": {"r1": {}}})
            closed = layout.rel("specs", change=cid, release="r1")
            found = losing_values(C.PID, cid)[0]
            self.assertIn(closed, found["review"])
            self.assertNotIn(closed, found["derived_in"])
            marked = stale_losing_stories(C.PID, cid)
            self.assertNotIn("r1", " ".join(marked))


if __name__ == "__main__":
    unittest.main()
