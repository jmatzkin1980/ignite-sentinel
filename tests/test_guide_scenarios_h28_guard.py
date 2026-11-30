"""IMP-448 (H28 axis 1, written first; the guard is Task 6): `/backlog`, `/quality` and `/refine-backlog` refuse live.

Decision of Jose (2026-11-30): the three commands refuse, at that moment, in front of the 17 findings that make health DIRTY
(exit 4 with a next step that starts with `Run /`); a transient line (a node not yet indexed) never stops them; the stored
`health` of state.json is a cache nobody reads; the refusal is whole in the workspace language.
The sweep is the net of that decision: it runs the guide's flows and, before every guarded command, asks what the live guard
would say; a flow the guide shows working must never be refused (a healthy step is never stopped).
Fields and exit codes only.
"""
from __future__ import annotations

import re
import unittest

from tests.guide_paths import expected_defect
from tests.h28_support import (
    BLOCKING_NOT_GUARDED, ES_NEEDLES, FX, FX_ES, P, BuiltProject, JsonBackend, as_text, cli, live_blockers, next_step, ok, stage,
    stale_story, unindexed_node, update_state, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
GUARDED = ("quality", "refine-backlog", "backlog")


class TestEveryInjectionIsItsFinding(BuiltProject):
    """Control, green today: each injection produces the finding it names, so a red guard test fails for the guard."""

    def test_each_injection_is_classified_as_its_code(self) -> None:
        for code, inject in BLOCKING_NOT_GUARDED.items():
            with self.subTest(code=code):
                self.restore()
                inject()
                self.assertIn(code, {found for found, _ in live_blockers()})

    def test_the_clean_project_has_no_blocker(self) -> None:
        self.assertEqual(live_blockers(), [])


class TestGuardsRefuseLive(BuiltProject):
    @expected_defect("H28-01")
    def test_quality_and_refine_backlog_refuse_each_blocking_finding(self) -> None:
        """The 13 findings `/status` calls DIRTY: the stored health says CLEAN and `/quality` still runs (exit 0 today)."""
        for code, inject in BLOCKING_NOT_GUARDED.items():
            for command in ("quality", "refine-backlog"):
                with self.subTest(code=code, command=command):
                    self.restore()
                    inject()
                    res = cli("quality", P) if command == "quality" else self.refine()
                    self.assertEqual(res.code, 4, f"/{command} ran with {code} open: {res.err[-300:]}")
                    self.assertTrue(next_step(res.err).startswith("Run /"), res.err)

    @expected_defect("H28-01")
    def test_backlog_refuses_each_blocking_finding(self) -> None:
        for code, inject in BLOCKING_NOT_GUARDED.items():
            with self.subTest(code=code):
                self.restore()
                inject()
                res = cli("backlog", P)
                self.assertEqual(res.code, 4, f"/backlog ran with {code} open: {res.err[-300:]}")
                self.assertTrue(next_step(res.err).startswith("Run /"), res.err)

    def test_the_four_findings_the_guard_already_reads_still_refuse(self) -> None:
        """Control, green today: a Stale story is read live by the three commands."""
        for command in ("quality", "backlog"):
            self.restore()
            stale_story()
            self.assertEqual(cli(command, P).code, 4, command)


class TestTransientNeverStops(BuiltProject):
    @expected_defect("H28-03")
    def test_health_with_an_unindexed_node_leaves_the_guards_open(self) -> None:
        """`/health` stores DIRTY for a node the flow indexes by itself; `/quality` then refuses (exit 4 today)."""
        unindexed_node()
        ok("health", P)
        for command in ("quality", "refine-backlog"):
            self.restore()
            unindexed_node()
            ok("health", P)
            res = cli("quality", P) if command == "quality" else self.refine()
            self.assertEqual(res.code, 0, f"/{command} stopped on a transient line: {res.err[-300:]}")


class TestCacheIsNotRead(BuiltProject):
    @expected_defect("H28-04")
    def test_a_stored_dirty_without_finding_does_not_stop_a_guard(self) -> None:
        """No finding backs the DIRTY in state.json: `/status` and `/health` say CLEAN, the gate says 'Run /health' (exit 4 today)."""
        update_state(P, health="DIRTY")
        self.assertEqual(live_blockers(), [])
        self.assertEqual(ok("status", P).json["health"], "CLEAN")
        for command in ("quality", "backlog"):
            self.restore()
            update_state(P, health="DIRTY")
            res = cli(command, P)
            self.assertEqual(res.code, 0, f"/{command} read a cache with no finding behind it: {res.err[-300:]}")

    @expected_defect("H28-01")
    def test_a_stored_clean_with_a_finding_does_not_open_a_guard(self) -> None:
        BLOCKING_NOT_GUARDED["metric_without_source"]()
        update_state(P, health="CLEAN")
        self.assertEqual(cli("quality", P).code, 4)


class TestRefusalIsWholeInSpanish(BuiltProject):
    LANGUAGE = "es"

    @expected_defect("H28-11")
    def test_the_refusal_of_a_workspace_in_spanish_has_no_english_finding(self) -> None:
        """A Stale story is already refused live; its line and the head of the refusal come out in English today."""
        self.assertEqual(ok("status", P).json["project_language"], "es")
        stale_story()
        res = cli("quality", P)
        self.assertEqual(res.code, 4, res.err)
        self.assertIn("US-001", res.err)  # ids stay verbatim
        english = [needle for needle in (*ES_NEEDLES, "Cannot run", "while project health") if needle in res.err]
        self.assertEqual(english, [], f"English in a refusal of a workspace in Spanish: {res.err}")


# --- the sweep: the guides' flows, the live guard asked before every guarded command ---------------------------------------
def walk(steps: list[tuple[tuple[str, ...], int]]) -> list[str]:
    """Run each (argv, expected exit); before a guarded command ask the live guard. Returns the broken promises."""
    broken: list[str] = []
    for argv, expected in steps:
        guarded = argv[0] in GUARDED and "--change" not in argv and "--release" not in argv
        blockers = live_blockers(P, argv[0]) if guarded else []
        res = cli(*argv)
        step = " ".join(argv)
        if res.code != expected:
            broken.append(f"{step}: the guide's flow expects exit {expected}, got {res.code}: {res.err[-200:]}")
            continue
        if guarded:
            if expected == 0 and blockers:
                broken.append(f"{step}: a healthy step the live guard would refuse for {[code for code, _ in blockers]}")
            if expected == 4 and not blockers:
                broken.append(f"{step}: refused today with no live blocker behind it: {res.err[-200:]}")
    return broken


class TestGuardSweep(unittest.TestCase):
    """Q2's net: no flow of the guide that works today is refused by the guard that reads the findings live."""

    def test_the_english_journey_and_the_midway_source(self) -> None:
        with workdir():
            stage(["request_alta_en.md", "answers_alta_en.md", "minutes_committee_en.md", "refinement_alta_en.json"], FX)
            first = [
                (("init", P), 0), (("ingest", P, "--source", "input/request_alta_en.md"), 0),
                (("brief", P, "--profile", "UI", "--genesis", "greenfield"), 0), (("gaps", P, "--top", "5"), 0),
                (("backlog", P), 4), (("resolve-gaps", P, "--source", "input/answers_alta_en.md"), 0),
                (("maturity", P), 0), (("specs", P), 0), (("backlog", P), 0), (("quality", P), 0),
                (("refine-backlog", P, "--source", "input/refinement_alta_en.json"), 0), (("quality", P), 0),
                (("trace", P), 0), (("health", P), 0), (("validate", P), 0), (("backlog", P), 0), (("quality", P), 0),
                (("sync", P, "--source", "input/minutes_committee_en.md"), 0),
                (("backlog", P), 4), (("quality", P), 4), (("specs", P), 0), (("backlog", P), 0), (("quality", P), 4),
            ]
            self.assertEqual(walk(first), [])
            event = re.search(r"EVT-\d+", cli("quality", P).err)
            self.assertIsNotNone(event, "the refusal names the semantic change to review")
            rest = [
                (("trace", P, "--reviewed", event.group(0), "--reason", "Checked with the Product Owner: nothing downstream changes."), 0),
                (("quality", P), 0), (("health", P), 0), (("quality", P), 0),
            ]
            self.assertEqual(walk(rest), [])

    def test_the_spanish_journey(self) -> None:
        with workdir():
            stage(["pedido_alta.md", "respuestas_alta.md"], FX_ES)
            steps = [
                (("init", P), 0), (("ingest", P, "--source", "input/pedido_alta.md"), 0),
                (("brief", P, "--profile", "UI", "--genesis", "greenfield"), 0),
                (("resolve-gaps", P, "--source", "input/respuestas_alta.md"), 0),
                (("specs", P), 0), (("backlog", P), 0), (("quality", P), 0), (("trace", P), 0), (("health", P), 0),
                (("validate", P), 0), (("quality", P), 0),
            ]
            self.assertEqual(walk(steps), [])
            self.assertEqual(as_text(live_blockers()), "[]")


if __name__ == "__main__":
    unittest.main()
