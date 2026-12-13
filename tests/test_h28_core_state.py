"""IMP-448 (H28 axis 1, written first; Task 2 owns `sentinel/workspace_state.py`): the one result of the state of a workspace.

`workspace_state(project_id, scope=..., change_id=..., release=...)` classifies every line `collect_health` produces with the
table of `sentinel/health_catalog.py` (`blocks`, `transient`, `warns`) and says `DIRTY` if and only if a line blocks. The module does
not exist yet: the API tests import it inside the test, so each fails for that reason; the CLI tests fail for the defect they name.
Fields (`health`, groups of lines, `/health` keys) only.
"""
from __future__ import annotations

import shutil
import unittest
from unittest.mock import patch

from sentinel.health import collect_health
from tests.guide_paths import ROOT
from tests.h28_support import (
    P, BuiltProject, JsonBackend, as_text, expected_health, hand_edit, lose_memory, metric_without_source, ok, payload,
    strict_drift, unindexed_node, update_state, workdir, workspace_path,
)
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def workspace_state(*args, **kwargs):
    from sentinel.workspace_state import workspace_state as compute  # the module is Task 2's: absent today

    return compute(*args, **kwargs)


def groups(state) -> dict[str, dict[str, str]]:
    """`{group: {code: cls}}` of the lines of a result."""
    return {name: {line.code: line.cls for line in getattr(state, name)} for name in ("blockers", "pending", "warnings")}


class TestClassOfEachLine(BuiltProject):
    def test_every_line_goes_to_the_group_of_its_class_and_only_blockers_make_it_dirty(self) -> None:
        metric_without_source()
        unindexed_node()
        hand_edit()
        state = workspace_state(P)
        got = groups(state)
        self.assertEqual(got["blockers"], {"metric_without_source": "blocks"})
        self.assertEqual(got["pending"], {"node_not_indexed": "transient"})
        # a hand edit of specs.md also makes the backlog derived from it drift: two warnings, both `warns`
        self.assertEqual(got["warnings"], {"hand_edit_outside_cli": "warns", "derived_drifted": "warns"})
        self.assertEqual(state.health, "DIRTY")

    def test_a_transient_line_alone_is_clean_and_the_json_carries_pending_only_then(self) -> None:
        clean = workspace_state(P)
        self.assertEqual((clean.health, clean.blockers, clean.pending), ("CLEAN", (), ()))
        self.assertNotIn("pending", clean.as_json())
        unindexed_node()
        state = workspace_state(P)
        self.assertEqual((state.health, state.blockers), ("CLEAN", ()))
        self.assertIn("NOTE-003", as_text(state.as_json()["pending"]))
        self.assertEqual(state.as_json()["findings"], [])

    def test_strict_drift_is_a_blocker_and_not_also_a_warning(self) -> None:
        strict_drift()
        got = groups(workspace_state(P))
        self.assertEqual(got["blockers"], {"derived_drifted_strict": "blocks"})
        self.assertNotIn("derived_drifted", got["warnings"])
        self.assertEqual(workspace_state(P).health, "DIRTY")

    def test_strict_drift_blocks_an_unverifiable_artifact_too(self) -> None:
        """Ruling: before 0.47.0 `drift_gate.strict` blocked `derived_unverifiable`; it still does, and without strict it is a warning."""
        line = "Derived artifact `specs` cannot be verified: no source fingerprint was recorded. Regenerate /specs through the CLI to record it."
        real = collect_health(P, read_only=True)
        fake = {**real, "warnings": [*real["warnings"], line]}
        with patch("sentinel.workspace_state.collect_health", return_value=fake):
            self.assertEqual(groups(workspace_state(P))["warnings"].get("derived_unverifiable"), "warns")
            strict_drift()
            state = workspace_state(P)
        self.assertEqual(groups(state)["blockers"].get("derived_unverifiable_strict"), "blocks")
        self.assertEqual(state.health, "DIRTY")

    def test_a_line_nobody_classified_blocks(self) -> None:
        """Fail safe: a finding without an entry in the table counts as `blocks` with the code `unclassified`."""
        import sentinel.workspace_state  # noqa: F401  (the module is Task 2's: absent today)

        real = collect_health(P, read_only=True)
        fake = {**real, "findings": [*real["findings"], "Something nobody classified."]}
        with patch("sentinel.health.collect_health", return_value=fake), patch("sentinel.workspace_state.collect_health", return_value=fake, create=True):
            state = workspace_state(P)
        self.assertEqual(groups(state)["blockers"], {"unclassified": "blocks"})
        self.assertEqual(state.health, "DIRTY")

    def test_the_release_scope_does_not_see_the_project_index(self) -> None:
        unindexed_node()
        self.assertEqual(groups(workspace_state(P))["pending"], {"node_not_indexed": "transient"})
        release = workspace_state(P, scope="release", release="r1")
        self.assertEqual(groups(release), {"blockers": {}, "pending": {}, "warnings": {}})
        self.assertEqual(release.scope, "release")


class TestHealthJson(BuiltProject):
    def test_health_with_an_unindexed_node_is_clean_with_pending(self) -> None:
        unindexed_node()
        health = payload("health", P)
        self.assertEqual((health["verdict"], health["findings"]), ("CLEAN", []))
        self.assertIn("NOTE-003", as_text(health.get("pending")))

    def test_findings_are_the_blockers_and_pending_is_the_rest(self) -> None:
        metric_without_source()
        unindexed_node()
        health = payload("health", P)
        self.assertEqual(health["verdict"], "DIRTY")
        self.assertEqual(health["findings"], ["Metric without explicit source detected in note.md."])
        self.assertIn("NOTE-003", as_text(health.get("pending")))


class TestReadOnlyAndLostMemory(BuiltProject):
    def test_read_only_and_the_broker_read_the_same_findings(self) -> None:
        """Control, green today (H28-10 differs only with LanceDB, which these scenarios do not use): one read, one answer."""
        for prepare in (lambda: None, metric_without_source, unindexed_node, lose_memory):
            self.restore()
            prepare()
            quick, broker = collect_health(P, read_only=True), collect_health(P, read_only=False)
            for key in ("findings", "warnings", "remediated_by_backlog"):
                self.assertEqual(quick[key], broker[key], key)

    def test_a_workspace_that_lost_its_memory_is_clean_with_pending_on_every_screen(self) -> None:
        """A clone with no index: every node is pending, none is a problem of the project (it refreshes with `/reindex`)."""
        lose_memory()
        status, health, valid = payload("status", P), payload("health", P), payload("validate", P)
        self.assertEqual((status["health"], health["verdict"]), ("CLEAN", "CLEAN"))
        self.assertGreater(len(health.get("pending", [])), 0)
        self.assertEqual(valid["verdict"], "VALID")
        self.assertEqual(valid["health_blockers"], [])

    def test_the_expected_health_helper_matches_status_today(self) -> None:
        """Control, green today: with no transient line the catalog's answer and `/status` agree."""
        metric_without_source()
        self.assertEqual((expected_health(), payload("status", P)["health"]), ("DIRTY", "DIRTY"))


class TestChangeScope(unittest.TestCase):
    """A workspace that only holds a change: the project's health is one, the change adds its own lines."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._ctx = workdir()
        cls.tmp = cls._ctx.__enter__()
        shutil.copy(ROOT / "tests" / "fixtures" / "change_extraction" / "pedido_ids.md", cls.tmp / "pedido.md")
        ok("init", "HLTC")
        ok("ingest", "HLTC", "--source", "pedido.md", "--change")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._ctx.__exit__(None, None, None)

    def test_the_change_scope_is_the_project_result_plus_the_change_lines(self) -> None:
        from sentinel.workspace import read_json, state_path

        (layout.artifact_path(workspace_path("HLTC"), "backlog_dir")).mkdir(exist_ok=True)
        (layout.artifact_path(workspace_path("HLTC"), "backlog_item", name="US-CHG")).write_text("---\nchange: CHG-001\n---\n# US-CHG\n", encoding="utf-8")
        lifecycle = read_json(state_path("HLTC"), {}).get("story_lifecycle", {})
        update_state("HLTC", story_lifecycle={**lifecycle, "US-CHG": {"status": "Stale"}})
        project = workspace_state("HLTC", scope="project")
        change = workspace_state("HLTC", scope="change", change_id="CHG-001")
        self.assertEqual((project.health, project.change_lines), ("CLEAN", ()))  # D-46: the change's Stale story waits for its change
        self.assertEqual((change.health, change.blockers), (project.health, project.blockers))
        self.assertIn("US-CHG", as_text([line.text for line in change.change_lines]))
