"""IMP-439 (D-09): a story reads as a story: no pronoun without antecedent, no filler benefit, no title cut in a word,
and a change story is told for a role of its request."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from sentinel.core import layout

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, run_ok  # noqa: E402
from sentinel.compilers.backlog import render_story_narrative  # noqa: E402
from sentinel.compilers.slicing import resolve_pronoun, story_statement_fields, trigger_actor  # noqa: E402
from sentinel.core.io import forget_read_snapshots  # noqa: E402
from sentinel.core.markdown import word_cut  # noqa: E402
from sentinel.workspace import read_state, update_state, workspace_path  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures" / "inc9a"
TRIGGER_EN = "an analyst submits a supplier registration above the approval threshold"
TRIGGER_ES = "un analista envía un alta de proveedor por encima del umbral de aprobación"
NO_VOICE = {"actor": "", "benefit": ""}


class TestPronoun(unittest.TestCase):
    def test_story_has_no_dangling_pronoun_en_es(self) -> None:
        self.assertEqual(resolve_pronoun("send it to the approvals queue", TRIGGER_EN, "en"),
                         "send the supplier registration to the approvals queue")
        self.assertEqual(resolve_pronoun("enviarla a la cola de aprobaciones", TRIGGER_ES, "es"),
                         "enviar el alta de proveedor a la cola de aprobaciones")
        self.assertEqual(resolve_pronoun("send it to the queue", "the system starts", "en"), "send the request to the queue")
        self.assertEqual(resolve_pronoun("enviarlos a la cola", "el sistema arranca", "es"), "enviar los pedidos a la cola")
        self.assertEqual(resolve_pronoun("show the history", TRIGGER_EN, "en"), "show the history")

    def test_statement_fields_carry_the_resolved_goal(self) -> None:
        unit = {"id": "SPEC-U-001", "statement": f"When {TRIGGER_EN}, the system shall send it to the approvals queue."}
        fields = story_statement_fields(unit, "en", NO_VOICE)
        self.assertEqual(fields["goal"], "send the supplier registration to the approvals queue")
        self.assertEqual(fields["trigger"], TRIGGER_EN)


class TestBenefit(unittest.TestCase):
    story = {"language": "en", "goal": "send the registration", "trigger": "", "actor": "an analyst", "benefit": ""}

    def test_story_omits_benefit_when_none_confirmed(self) -> None:
        self.assertEqual(render_story_narrative(self.story, "user", inline=True), "As an analyst, I want to send the registration")
        es = {**self.story, "language": "es", "actor": "un analista", "trigger": "se envía"}
        self.assertEqual(render_story_narrative(es, "user"), "Como un analista,\nquiero send the registration cuando se envía")
        self.assertEqual(render_story_narrative(self.story, "job", inline=True).count("so I can"), 0)

    def test_story_keeps_confirmed_benefit(self) -> None:
        story = {**self.story, "benefit": "Reduce paper signatures", "benefit_is_goal": True}
        self.assertTrue(render_story_narrative(story, "user", inline=True).endswith("to reduce paper signatures"))
        story = {**self.story, "benefit": "nobody waits", "benefit_is_goal": False}
        self.assertTrue(render_story_narrative(story, "user", inline=True).endswith("so that nobody waits"))
        es = {**story, "language": "es"}
        self.assertTrue(render_story_narrative(es, "user", inline=True).endswith("para que nobody waits"))


class TestTitle(unittest.TestCase):
    def test_title_cut_on_word_boundary(self) -> None:
        text = f"{TRIGGER_EN}, the system shall send it to the approvals queue of the Head of Purchasing"
        cut = word_cut(text, 96)
        self.assertTrue(cut.endswith("…"))
        self.assertLessEqual(len(cut), 97)
        self.assertTrue(text.startswith(cut[:-1]))
        self.assertEqual(text[len(cut) - 1], " ")  # the cut fell on a space, never inside a word
        self.assertEqual(word_cut("short title", 96), "short title")
        self.assertEqual(word_cut("exactly ten", 11), "exactly ten")
        self.assertEqual(word_cut("oneverylongwordwithoutspaces", 10), "oneverylon…")


class TestChangeActor(unittest.TestCase):
    ROLES = ["Purchasing analyst", "Purchasing head", "Internal auditor"]

    def test_change_story_uses_confirmed_actor(self) -> None:
        """The change's own GAP-USERS (the voice) wins; without it, the trigger subject when the request names that role."""
        voice = {"actor": "the Purchasing head", "benefit": ""}
        unit = {"id": "SPEC-U-001", "statement": "When an internal auditor opens an approved registration, the system shall show it."}
        self.assertEqual(story_statement_fields(unit, "en", voice, self.ROLES)["actor"], "the Purchasing head")
        self.assertEqual(story_statement_fields(unit, "en", NO_VOICE, self.ROLES)["actor"], "an internal auditor")
        self.assertEqual(story_statement_fields(unit, "en", NO_VOICE, None)["actor"], "")  # no roles: the placeholder stays
        self.assertEqual(trigger_actor("a registration is rejected", "en", self.ROLES), "")  # not a role of the request
        self.assertEqual(trigger_actor("the Purchasing head rejects a registration", "en", self.ROLES), "the Purchasing head")


class _Alta(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls) -> None:
        for argv in (["init", "ALTA"], ["ingest", "ALTA", "--source", str(FX / "pedido_alta.md")],
                     ["resolve-gaps", "ALTA", "--source", str(FX / "respuestas_alta.md")],
                     ["brief", "ALTA", "--profile", "UI", "--genesis", "greenfield"],
                     ["specs", "ALTA"], ["backlog", "ALTA"]):
            run_ok(argv)

    def setUp(self) -> None:
        super().setUp()
        forget_read_snapshots()
        self.base = workspace_path("ALTA")
        self.story = layout.artifact_path(self.base, "backlog_item", name="US-001")


class TestStoriesOfTheRun(_Alta):
    def test_the_story_of_the_run_reads_whole(self) -> None:
        text = self.story.read_text(encoding="utf-8")
        title = next(line for line in text.splitlines() if line.startswith("# US-001"))
        self.assertTrue(title.endswith("…") or len(title) < 110, title)
        self.assertIsNone(re.search(r"quiero \w+ it\b", text))
        self.assertNotIn("para que la capacidad confirmada", text)

    def test_refinements_still_reapply(self) -> None:
        proposal = {"kind": "reslice", "target_stories": ["US-001"], "source_units": ["SPEC-U-001"],
                    "recommendation": "Keep the registration story focused on the approvals queue.",
                    "rationale": "The unit names the queue as the observable response.",
                    "citations": ["When an analyst submits a supplier registration above the approval threshold"]}
        Path("refine.json").write_text(json.dumps({"proposals": [proposal]}), encoding="utf-8")
        run_ok(["refine-backlog", "ALTA", "--source", "refine.json"])
        run_ok(["specs", "ALTA"])
        run_ok(["backlog", "ALTA"])
        text = self.story.read_text(encoding="utf-8")
        self.assertEqual(text.count("## Agent Backlog Refinements"), 1)
        self.assertIn("BREF-001", text)

    def test_done_story_not_restaled_by_wording(self) -> None:
        """A story Done with the old wording stays Done when /backlog writes the new wording."""
        lifecycle = dict(read_state("ALTA").get("story_lifecycle") or {})
        lifecycle["US-001"] = {"status": "Done", "owner": "ana"}
        update_state("ALTA", story_lifecycle=lifecycle)
        old = self.story.read_text(encoding="utf-8").replace("send the supplier registration to", "send it to")
        self.story.write_text(old, encoding="utf-8")
        forget_read_snapshots()
        run_ok(["backlog", "ALTA"])
        self.assertEqual(read_state("ALTA")["story_lifecycle"]["US-001"]["status"], "Done")
        self.assertNotIn("Stale", self.story.read_text(encoding="utf-8").split("\n---", 2)[1])

    def test_quality_accepts_story_without_benefit(self) -> None:
        text = self.story.read_text(encoding="utf-8")
        self.assertNotRegex(text.split("## User Story", 1)[1].split("\n## ", 1)[0], r"para que|so that")
        run_ok(["quality", "ALTA"])
        report = "\n".join(path.read_text(encoding="utf-8") for path in (layout.artifact_path(self.base, "quality_dir")).rglob("*.md"))
        self.assertNotRegex(report, r"(?i)(benefit|para que|so that)[^\n]*(missing|falta|rejected|rechaz)")


if __name__ == "__main__":
    unittest.main()
