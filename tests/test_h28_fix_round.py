"""IMP-448 fix round of the final review (I-1, I-2, M-1, M-2): each test was written first and failed for the defect it names.

- I-1: a finding the catalog does not know counts as a blocker on every screen and never crashes `/status`, `/next` or the verdict.
- I-2: with `drift_gate.strict` a drift line blocks, and its next step regenerates the artifact that drifted (never `/health`,
  which does not clear it); `/backlog` may run to clear its own drift; running the regenerating command clears the line.
- M-1: a governed Markdown file saved in another encoding (cp1252) never stops `collect_health`, so no command fails after it wrote.
- M-2: `/health --release rN` never opens the memory broker (LanceDB) in the release mirror; the memory checks are the project's.
Fields, exit codes and `/next` keys only.
"""
from __future__ import annotations

import json
from unittest.mock import patch

from sentinel.health import collect_health
from sentinel.workspace import config_path
from tests.h28_support import P, BuiltProject, JsonBackend, cli, next_step, ok, payload, strict_drift, workspace_path
from tests.test_guide_scenarios_h28_release import R1, BuiltSeries
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down
UNKNOWN = "Something brand new went wrong."


def _with_unknown_finding():
    real = collect_health(P, read_only=True)
    fake = {**real, "findings": [*real["findings"], UNKNOWN]}
    return patch("sentinel.workspace_state.collect_health", return_value=fake)


class TestUnclassifiedLine(BuiltProject):
    def test_status_and_next_name_it_as_a_blocker_and_do_not_crash(self) -> None:
        with _with_unknown_finding():
            status = cli("status", P)
            step = cli("next", P)
        self.assertEqual(status.code, 0, status.err[-600:])
        self.assertEqual(step.code, 0, step.err[-600:])
        shown = json.loads(status.out)
        self.assertEqual(shown["health"], "DIRTY")
        self.assertIn(UNKNOWN, json.dumps(shown, ensure_ascii=False))
        self.assertEqual(json.loads(step.out)["key"], "health")

    def test_the_readiness_verdict_counts_it_once_as_a_health_blocker(self) -> None:
        from sentinel.readiness_verdict import build_readiness_verdict

        with _with_unknown_finding():
            verdict = build_readiness_verdict(P)
        health_rows = [row for row in verdict["gate_matrix"] if row["gate"] == "health"]
        self.assertEqual(health_rows, [{"gate": "health", "state": "DIRTY", "blocks": True}])
        self.assertEqual(sum(UNKNOWN in line for line in verdict["blockers"]), 1)


class TestStrictDriftIsActionable(BuiltProject):
    def test_the_guard_names_the_regenerating_command_and_running_it_clears_the_drift(self) -> None:
        strict_drift()  # the brief changed after /specs, with drift_gate.strict
        for command in ("quality", "backlog"):
            with self.subTest(command=command):
                res = cli(command, P)
                self.assertEqual(res.code, 4, res.err[-400:])
                self.assertTrue(next_step(res.err).startswith("Run /specs"), res.err)
                self.assertNotIn("/health", next_step(res.err))
        step = payload("next", P)
        self.assertEqual((step["key"], step["command"]), ("health", f"/specs {P}"))
        ok("specs", P)  # the command that regenerates what drifted is not refused by its own drift
        # /specs rewrote specs.md, so the backlog derived from it may drift in turn: /backlog clears that one itself
        res = cli("backlog", P)
        self.assertEqual(res.code, 0, res.err[-600:])
        health = payload("health", P)
        self.assertNotIn("DRIFTED", json.dumps(health))
        self.assertEqual(health["verdict"], "CLEAN", health)
        self.assertEqual(cli("quality", P).code, 0)

    def test_a_drifted_backlog_alone_lets_backlog_run(self) -> None:
        with open(layout.artifact_path(workspace_path(P), "specs"), "a", encoding="utf-8") as handle:
            handle.write("\nA change of the specs.\n")
        path = config_path(P)
        path.write_text(path.read_text(encoding="utf-8") + "\ndrift_gate:\n  strict: true\n", encoding="utf-8")
        refused = cli("quality", P)
        self.assertEqual(refused.code, 4, refused.err[-400:])
        self.assertTrue(next_step(refused.err).startswith("Run /backlog"), refused.err)
        res = cli("backlog", P)
        self.assertEqual(res.code, 0, res.err[-600:])
        self.assertNotIn("DRIFTED", json.dumps(payload("health", P)))


class TestEncodingTolerance(BuiltProject):
    def test_a_cp1252_gaps_file_never_stops_health(self) -> None:
        gaps = layout.artifact_path(workspace_path(P), "gaps")
        gaps.write_bytes(gaps.read_bytes() + "\nNota del BA: atención, revisión pendiente.\n".encode("cp1252"))
        from sentinel.workspace_state import workspace_state, write_health_cache

        # the refresh postflight runs after every mutating command: it must not turn a successful write into a failure
        write_health_cache(P, workspace_state(P))
        for name in ("identity_seeds.md", "decisions.md"):
            path = layout.artifact_path(workspace_path(P), "discovery_dir") / name
            if path.exists():
                path.write_bytes(path.read_bytes() + "\nrevisión\n".encode("cp1252"))
        collect_health(P, read_only=True)


class TestReleaseHealthKeepsTheBrokerClosed(BuiltSeries):
    def test_health_of_a_release_never_opens_the_memory_broker(self) -> None:
        with patch("sentinel.health.ContextBroker", side_effect=AssertionError("the broker opened in the release mirror")):
            health = payload("health", P, *R1)
        self.assertEqual(health["verdict"], "CLEAN")


if __name__ == "__main__":
    import unittest

    unittest.main()
