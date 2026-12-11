"""IMP-441 (D-38, D-39): a story says "when" once, and a change's benefit is the change's own objective (never the project's)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sentinel.compilers.backlog import render_story_narrative
from sentinel.compilers.slicing import confirmed_story_answers, story_statement_fields, story_statement_parts, story_voice
from sentinel.core import layout

TABLE = "| # | Gap | Status | Statement | Source |\n|---|---|---|---|---|\n"


def _row(gap: str, statement: str, source: str, n: int = 1) -> str:
    return f"| {n} | {gap} | CONFIRMED | {statement} | {source} |\n"


class TestTrigger(unittest.TestCase):
    def test_trigger_keeps_one_when(self) -> None:
        en = story_statement_parts("When when the amount exceeds 1,000,000, the system shall block it.")
        self.assertEqual(en["trigger"], "the amount exceeds 1,000,000")
        es = story_statement_parts("Cuando cuando el monto supera 1.000.000, el sistema debe bloquearlo.")
        self.assertEqual(es["trigger"], "el monto supera 1.000.000")
        unit = {"id": "SPEC-U-001", "statement": "When when the amount exceeds 1,000,000, the system shall block it."}
        fields = story_statement_fields(unit, "en", {"actor": "", "benefit": ""})
        story = render_story_narrative({"language": "en", **fields}, "user", inline=True)
        self.assertNotIn("when when", story.lower())
        self.assertEqual(story.lower().count("when"), 1, story)

    def test_trigger_nested_condition_kept(self) -> None:
        en = story_statement_parts("While the form is open, when the amount exceeds 1,000, the system shall block it.")
        self.assertEqual(en["trigger"], "the form is open, when the amount exceeds 1,000")
        es = story_statement_parts("Mientras el formulario esta abierto, cuando el monto supera 1.000, el sistema debe bloquearlo.")
        self.assertEqual(es["trigger"], "el formulario esta abierto, cuando el monto supera 1.000")

    def test_plain_trigger_is_unchanged(self) -> None:
        self.assertEqual(story_statement_parts("When the head opens the inbox, the system shall list it.")["trigger"], "the head opens the inbox")
        self.assertEqual(story_statement_parts("The system shall list it.")["trigger"], "")


class TestBenefit(unittest.TestCase):
    def _workspace(self, rows: str):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = layout.artifact_path(Path(tmp.name), "discovery_dir")
        base.mkdir()
        (base / "decisions.md").write_text(TABLE + rows, encoding="utf-8")
        return mock.patch("sentinel.compilers.slicing.workspace_path", return_value=Path(tmp.name))

    def test_change_story_benefit_is_the_changes_own_objective(self) -> None:
        rows = _row("GAP-OBJECTIVE", "Reduce paper signatures.", "DISCOVERY") + _row("GAP-OBJECTIVE", "Approved registrations leave paper.", "CHG-001", 2)
        with self._workspace(rows):
            self.assertEqual(confirmed_story_answers("P", "CHG-001")["GAP-OBJECTIVE"], "Approved registrations leave paper.")
            self.assertEqual(story_voice("P", "en", "CHG-001")["benefit"], "Approved registrations leave paper")

    def test_change_objective_is_read_from_the_changes_closed_answers(self) -> None:
        rows = _row("GAP-OBJECTIVE", "Reduce paper signatures.", "DISCOVERY")
        closed = [{"id": "GAP-OBJECTIVE", "answer": "That approvals happen inside the system, not on paper."}]
        with self._workspace(rows), mock.patch("sentinel.decision_memory.closed_decisions", return_value=closed):
            voice = story_voice("P", "en", "CHG-001")
            self.assertEqual(voice["benefit"], "That approvals happen inside the system, not on paper")
            fields = story_statement_fields({"id": "U", "statement": "The system shall list it."}, "en", voice)
        self.assertEqual(fields["benefit"], "approvals happen inside the system, not on paper")
        self.assertNotIn("benefit_is_goal", fields)
        story = render_story_narrative({"language": "en", **fields}, "user", inline=True)
        self.assertTrue(story.endswith("so that approvals happen inside the system, not on paper"), story)

    def test_change_without_own_objective_has_no_benefit_clause(self) -> None:
        rows = _row("GAP-OBJECTIVE", "Reduce paper signatures.", "DISCOVERY") + _row("GAP-USERS", "The Purchasing head approves.", "DISCOVERY", 2)
        with self._workspace(rows), mock.patch("sentinel.decision_memory.closed_decisions", return_value=[]):
            voice = story_voice("P", "en", "CHG-001")
            self.assertEqual(voice["benefit"], "")
            self.assertEqual(voice["actor"], "the Purchasing head")  # the users fallback is unchanged

    def test_project_story_unchanged(self) -> None:
        rows = _row("GAP-OBJECTIVE", "Reduce paper signatures.", "DISCOVERY") + _row("GAP-USERS", "The Purchasing head approves.", "DISCOVERY", 2)
        with self._workspace(rows):
            self.assertEqual(story_voice("P", "en"), {"actor": "the Purchasing head", "benefit": "Reduce paper signatures"})

    def test_stored_story_renders_as_stored(self) -> None:
        story = {"language": "en", "goal": "list it", "trigger": "when the head opens the inbox", "actor": "the head", "benefit": ""}
        self.assertEqual(render_story_narrative(story, "user", inline=True), render_story_narrative(dict(story), "user", inline=True))


if __name__ == "__main__":
    unittest.main()
