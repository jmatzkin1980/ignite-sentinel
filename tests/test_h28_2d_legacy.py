"""IMP-451 (0.50.0, H28 2d, H28-26): a workspace written by 0.47.0 is read by today's commands as it is.

`tests/fixtures/h28_2d/legacy_047/` was produced by the real commands of release 0.47.0
(`tests/fixtures/h28_2d/build_legacy.py`, run once by hand): the Compras / supplier registration project with its backlog,
then a change answered with `Affects`, derived and refined. 0.47.0 numbered four kinds of events `CHG-nnn`: the acceptance
criteria delta (`CHG-001`), the answer records of the change (`CHG-003..005`), its refinement (`CHG-006`) and a story marked
Stale (`CHG-007`); the change itself is `CHG-002`. A `/sync` note left a semantic review pending (`EVT-006`).
`expected.json` holds what 0.47.0 printed and its `/health` and `/validate` verdicts.

Decisions of Jose (2026-12-04): nothing saved is renumbered (P3), so the old `CHG` events stay, the workspace stays VALID
and the next change takes the number after the highest `CHG` (ghosts included): no number is reused. What 0.50.0 changes is
only what comes next: new events are `EVT-nnn`, and `/status --full` names the last event `last_event_id` (`last_change_id` was removed in 0.51.0).
Steps that pass today carry no mark; the ones that need 0.50.0 carry `@expected_defect("H28-26")`.
"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

from sentinel.core.graph import load_graph
from tests.guide_paths import ROOT, expected_defect
from tests.inc9d_support import P, JsonBackend, cli, ok, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

FIXTURE = ROOT / "tests" / "fixtures" / "h28_2d"
EXPECTED = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
INC9B = ROOT / "tests" / "fixtures" / "inc9b"
CHANGE = EXPECTED["printed_ids"]["change"]  # CHG-002
PENDING_REVIEW = EXPECTED["printed_ids"]["sync_unit"]  # EVT-006
PLACEHOLDER = "{WORK}"


def unpack_legacy(folder: Path) -> Path:
    """Put the 0.47.0 workspace under `folder/workspaces/ALTA_PROV`, as if the user had moved the folder there.

    The build folder of 0.47.0 is stored as `{WORK}` in the files that quote absolute paths; it is replaced by `folder`
    in every text file alike. This is the move of a real workspace, not an edit of its state: no value changes but the
    folder it lives in.
    """
    base = folder / "workspaces" / P
    legacy = FIXTURE / "legacy_047"
    for source in sorted(legacy.rglob("*")):
        if not source.is_file():
            continue
        target = base / source.relative_to(legacy)
        target.parent.mkdir(parents=True, exist_ok=True)
        data = source.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            target.write_bytes(data)
            continue
        target.write_bytes(text.replace(PLACEHOLDER, folder.resolve().as_posix()).encode("utf-8"))
    return base


def event_and_change_nodes() -> dict[str, str]:
    return {str(n["id"]): str(n["type"]) for n in load_graph(P)["nodes"] if str(n["id"]).startswith(("CHG-", "EVT-"))}


class TestLegacyWorkspaceOf047(unittest.TestCase):
    def setUp(self) -> None:
        self._cm = workdir()
        self.dir = self._cm.__enter__()
        self.addCleanup(self._cm.__exit__, None, None, None)
        unpack_legacy(self.dir)
        Path("input").mkdir(exist_ok=True)

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_the_fixture_holds_the_four_ghost_events(self) -> None:
        """Control: the 0.47.0 graph is what the build recorded (four kinds of events numbered CHG)."""
        self.assertEqual(event_and_change_nodes(), EXPECTED["nodes"])
        ghosts = {node_type for node_id, node_type in EXPECTED["nodes"].items() if node_id.startswith("CHG-") and node_id != CHANGE}
        self.assertEqual(ghosts, {"change", "backlog_refinement", "story_staleness", "acceptance_criteria_delta"})

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_validate_reads_old_chg_events_as_valid(self) -> None:
        res = cli("validate", P)
        self.assertEqual((res.code, res.json["verdict"]), (0, "VALID"), res.json.get("findings"))

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_health_is_what_0_47_0_said(self) -> None:
        """Same verdict and the same findings, read by their first sentence (0.48.0 reworded the next step of a semantic
        review; 2d changes no finding)."""
        res = cli("health", P)
        self.assertEqual(res.json["verdict"], EXPECTED["health"]["verdict"])
        first = lambda findings: [line.split(". ")[0] for line in findings]  # noqa: E731
        self.assertEqual(first(res.json["findings"]), first(EXPECTED["health"]["findings"]))

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_the_pending_review_of_0_47_0_is_recorded_by_its_id(self) -> None:
        ok("trace", P, "--reviewed", PENDING_REVIEW, "--reason", "checked: the quarterly review changes no story")
        findings = " ".join(cli("health", P).json["findings"])
        self.assertNotIn(PENDING_REVIEW, findings)

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_an_old_ghost_number_is_not_a_change(self) -> None:
        """`CHG-003` was an answer record of 0.47.0: asking for it as a change is refused and lists the real change."""
        res = cli("status", P, "--change", "CHG-003")
        self.assertEqual(res.code, 4, res.out[-400:])
        self.assertIn(CHANGE, res.err)

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_the_next_change_does_not_reuse_a_number(self) -> None:
        """P3: nothing renumbered; the next change is the highest CHG + 1, ghosts included (CHG-007 -> CHG-008)."""
        shutil.copy(INC9B / "change_request_en.md", "input/new-change.md")
        highest = max(int(node_id.split("-")[1]) for node_id in EXPECTED["nodes"] if node_id.startswith("CHG-"))
        res = ok("ingest", P, "--source", "input/new-change.md", "--change")
        self.assertEqual(res.json["change_id"], f"CHG-{highest + 1:03d}")

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_a_story_status_after_the_upgrade_is_an_event(self) -> None:
        res = ok("story-status", P, "--story", "US-001", "--set", "Ready")  # US-001 is Stale since 0.47.0
        self.assertRegex(res.json["event_id"], r"^EVT-\d{3}$")
        self.assertEqual([n for n in event_and_change_nodes() if n.startswith("CHG-") and n not in EXPECTED["nodes"]], [])

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_an_answer_to_the_old_change_after_the_upgrade_is_an_event(self) -> None:
        """The next `/resolve-gaps --change` of the 0.47.0 change records an EVT event; `change_id` is still the change."""
        shutil.copy(INC9B / "change_modify_answers_en.md", "input/again.md")
        res = ok("resolve-gaps", P, "--source", "input/again.md", "--change", CHANGE)
        self.assertEqual(res.json["change_id"], CHANGE)
        self.assertRegex(str(res.json.get("event_id")), r"^EVT-\d{3}$")
        self.assertNotIn("resolution_id", res.json)
        self.assertEqual([n for n, t in event_and_change_nodes().items() if n.startswith("CHG-") and n not in EXPECTED["nodes"]], [])

    @expected_defect("H29-23")  # reads legacy_047 as is; Task 12 migrates it first
    def test_status_names_the_last_event(self) -> None:
        """`last_event_id` (the value may be an old id); `last_change_id` was removed in 0.51.0."""
        status = ok("status", P, "--full").json
        self.assertIn("last_event_id", status)
        self.assertNotIn("last_change_id", status)


if __name__ == "__main__":
    unittest.main()
