"""IMP-448 (H28 axis 1, written first; Task 3 owns `sentinel/health_text.py`): the finding lines in the language of the workspace.

`render_line(code, key, language)` returns the canonical English line for `en` (byte for byte: English screens do not move) and,
for `es`, the template of the code over the data of the line. Ids, paths and commands stay verbatim; no English phrase stays.
The module does not exist yet: the tests import it inside the test, so each fails for that reason.
Fields only: no byte of a Spanish text is pinned, only what must stay and what must be gone.
"""
from __future__ import annotations

import re
import unittest

from sentinel.health_catalog import BY_CODE, CATALOG, classify
from sentinel.core import layout

SAMPLES = {  # code -> (kind, a real line of that code)
    "story_no_parent_trace": ("finding", "US-001 has no parent trace."),
    "criteria_no_parent_story": ("finding", "AC-001 has no parent user story."),
    "blocking_gaps_open": ("finding", "Blocking gaps remain open."),
    "metric_without_source": ("finding", "Metric without explicit source detected in note.md."),
    "coverage_question_open": ("finding", "Coverage question GAP-COV-1A2B3C4D is open: rules REQ-EARS-003, REQ-EARS-004 are pending its decision."),
    "node_not_indexed": ("finding", "PRD-001 is not indexed in memory."),
    "path_outside_workspace": ("finding", "NOTE-001 points outside the workspace: C:/elsewhere/x.md. Move the file into the workspace and regenerate it."),
    "path_missing": ("finding", f"NOTE-002 points to a path that does not exist: {layout.rel('specs_dir', name='gone.md.')}"),
    "raw_without_seeds": ("finding", "Raw input exists without identity seeds."),
    "raw_without_log": ("finding", "Raw input exists without discovery log."),
    "raw_without_lens_review": ("finding", "Raw input exists without multi-lens critical review."),
    "requirement_no_downstream": ("finding", "REQ-001 has no downstream trace."),
    "story_not_in_epic": ("finding", "US-001 is not linked to an epic."),
    "project_stale_stories": ("finding", "Backlog contains Stale stories after source changes: US-001, US-002."),
    "knowledge_changed": ("finding", "Knowledge changed after downstream artifacts were generated; refresh affected brief/PRD/spec/backlog "
                                     "before implementation handoff. Impacted knowledge units: RU-001."),
    "semantic_change_review": ("finding", "Semantic change may invalidate downstream trace links for EVT-003; BA review required before "
                                          "implementation handoff. Review the targets, then run /specs, /backlog; or, if nothing downstream "
                                          "has to change, record the review with /trace ALTA_PROV --reviewed EVT-003."),
    "backlog_privacy_blocked": ("finding", f"Backlog privacy scan finding in {layout.rel('backlog_item', name='US-001')}:3 (email)."),
    "implementation_feedback_open": ("finding", "Open implementation feedback blocks DoD for US-001 (1)."),
    "kb_lookup_strict": ("finding", "2 OPEN gap(s) opened without a knowledge-base lookup: GAP-A, GAP-B. "
                                    "Run /reindex PROV_ALTA to record the lookup before asking the client."),
    "needs_context_strict": ("finding", "Project holds 90 indexed chunks but no focus context pack (08_context_packs/*_focus.json); consult "
                                        "focused retrieval instead of reading whole artifacts. /ingest and /sync write one; run "
                                        "/retrieve ALTA_PROV --query \"...\" --workflow <name>_focus --write-pack."),
    "domain_context_changed": ("warning", "Domain context changed after backlog generation; run /reindex and retrieve focused context before "
                                          "implementation handoff. Changed domains: product."),
    "hand_edit_outside_cli": ("warning", "Governed artifact edited outside the CLI: 02_requirements/project-brief.md. Its bytes differ from "
                                         "the last command-produced version; revert the edit, or carry the change through the owning "
                                         "Sentinel command or /sync instead of hand-editing."),
    "hand_edit_kept": ("warning", "Hand edit of 03_specs/specs.md was changed by a later command; the edited text is kept at "
                                  ".sentinel/hand_edits/specs.md. Carry the change through the owning Sentinel command or /sync, then "
                                  "delete that copy to clear this warning."),
    "derived_unverifiable": ("warning", "Derived artifact `specs` cannot be verified: no source fingerprint was recorded."),
    "derived_unverifiable_strict": ("strict_warning", "Derived artifact `specs` cannot be verified: no source fingerprint was recorded."),
    "derived_drifted": ("warning", "Derived artifact `specs` may have DRIFTED: its source(s) changed since generation: "
                                   "02_requirements/project-brief.md. Reconcile by regenerating /specs through the CLI."),
    "derived_drifted_strict": ("strict_warning", "Derived artifact `specs` may have DRIFTED: its source(s) changed since generation: "
                                                 "02_requirements/project-brief.md. Reconcile by regenerating /specs through the CLI."),
    "foundation_drift_strict": ("strict_warning", "Foundation for /backlog may be STALE: `specs` was generated before its source(s) "
                                                  "changed (02_requirements/project-brief.md). Regenerate /specs."),
    "story_replaced_in_progress": ("warning", "US-002 fue reemplazada por US-003 y está en curso: revisá el reemplazo."),
    "change_stale_stories": ("warning", "CHG-001 tiene historias Stale: US-009. No frenan al proyecto."),
    "source_candidate_version": ("warning", "F-03 tiene una posible versión nueva: 1_sources/technology/api.md cambió después de "
                                            "registrarse. No se registró nada; para registrarla como versión nueva de F-03: "
                                            "/sync PROV_ALTA --source 1_sources/technology/api.md"),
    "source_link_missing": ("warning", "F-03 (vinculada a L-01) no tiene su archivo en la biblioteca: library/api.md no está. Su evidencia quedó fuera de lectura; restaurá el archivo en la biblioteca"),
    "unsorted_sources": ("warning", "1 fuente(s) en la raíz de 1_sources/ sin kind: F-02. Darle su kind a cada una: /sources PROV_ALTA --id F-NN --kind KIND."),
    "sentinel_file_in_sources": ("warning", "Sentinel escribió un archivo en 1_sources/: 1_sources/technology/x_impact_report.md. 1_sources/ es solo tuyo; los reportes van a 2_work/."),
    "backlog_privacy_warned": ("warning", f"Backlog privacy scan finding in {layout.rel('backlog_item', name='US-001')}:3 (email)."),
    "kb_lookup_soft": ("warning", "2 OPEN gap(s) opened without a knowledge-base lookup: GAP-A, GAP-B, +1 more. "
                                  "Run /reindex PROV_ALTA to record the lookup before asking the client."),
    "needs_context_soft": ("warning", "Project holds 90 indexed chunks but no focus context pack (08_context_packs/*_focus.json); consult "
                                      "focused retrieval instead of reading whole artifacts."),
}
SPANISH_ALREADY = {"story_replaced_in_progress", "change_stale_stories", "source_candidate_version",
                   "unsorted_sources", "sentinel_file_in_sources", "source_link_missing"}  # the producer writes es/en itself
ENGLISH = ("has no ", " is not ", "remain", "Run /", " points ", "does not exist", "Raw input", "Metric without", "Open implementation",
           "Backlog contains", "Knowledge changed", "Semantic change", "Domain context", "Governed artifact", "Hand edit",
           "Derived artifact", "Foundation for", "Project holds", "Blocking gaps", "Move the file", "Coverage question", "pending its")
DATA = re.compile(r"`[^`]+`|\b[A-Z][A-Z0-9]*-\d+\b|(?<![\w/:])/[a-z][\w-]*|[\w./-]+\.(?:md|json|html)\b|\d{2}_\w+/[\w./*-]+")


def data_of(line: str) -> set[str]:
    """What a translation must keep: ids, backticked names, commands and paths."""
    return {token.strip("`.,;") for token in DATA.findall(line)}


def render_line(code: str, key: str, language: str) -> str:
    from sentinel.health_text import render_line as render  # the module is Task 3's: absent today

    return render(code, key, language)


class TestSamplesAreReal(unittest.TestCase):
    def test_there_is_one_sample_per_line_the_table_can_classify(self) -> None:
        """Control, green today: a code added to the table without a sample (and so without a template test) fails here."""
        self.assertEqual(set(SAMPLES), {entry.code for entry in CATALOG if entry.kind != "state"})

    def test_each_sample_is_matched_by_its_own_entry(self) -> None:
        for code, (kind, line) in SAMPLES.items():
            with self.subTest(code=code):
                self.assertEqual(BY_CODE[code].kind, kind)
                self.assertTrue(BY_CODE[code].matches(line), line)
                self.assertIn(code, {entry.code for entry in CATALOG if entry.kind == kind and entry.matches(line)})
        self.assertIs(classify(SAMPLES["story_no_parent_trace"][1]), BY_CODE["story_no_parent_trace"])


class TestRenderLine(unittest.TestCase):
    def test_english_is_the_canonical_line_byte_for_byte(self) -> None:
        for code, (_, line) in SAMPLES.items():
            with self.subTest(code=code):
                self.assertEqual(render_line(code, line, "en"), line)

    def test_spanish_has_no_english_phrase_and_keeps_every_id_path_and_command(self) -> None:
        for code, (_, line) in SAMPLES.items():
            with self.subTest(code=code):
                text = render_line(code, line, "es")
                self.assertEqual([phrase for phrase in ENGLISH if phrase in text], [], text)
                self.assertEqual([token for token in sorted(data_of(line)) if token not in text], [],
                                 f"the Spanish line lost data of the canonical one: {text}")
                if code not in SPANISH_ALREADY:
                    self.assertNotEqual(text, line, "no template: the line comes out in English")

    def test_the_patterns_of_the_table_name_the_data_their_template_needs(self) -> None:
        """The templates fill in the named groups of the pattern (Task 2 adds them): a line with data needs at least one."""
        for code, (_, line) in SAMPLES.items():
            if data_of(line) and code not in SPANISH_ALREADY:
                with self.subTest(code=code):
                    self.assertTrue(re.compile(BY_CODE[code].pattern).groupindex, f"{code}: the pattern has no named group")


if __name__ == "__main__":
    unittest.main()
