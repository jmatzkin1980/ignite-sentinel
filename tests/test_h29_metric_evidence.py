"""H29-01 (0.52.0): a metric in client evidence (a `/sync` copy, a retired source) does not keep the project DIRTY.

Compras / supplier registration. The review's walk: the workshop minutes say "30% of the payment incidents"; the metric
gap is answered and the project stays DIRTY because the copy under `07_changes/` is scanned like a generated artifact.
Generated artifacts (`03_specs/`...) keep the check.
"""
from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from tests.inc9d_support import FX, FX9D, JsonBackend, P, cli, gap_rows, ok, stage, workdir
from sentinel.core import layout
from sentinel.workspace import workspace_path

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

MINUTES = (
    "# Minutes: Compras supplier onboarding workshop\n\n"
    "- P. Sosa said that 30% of the payment incidents last year came from bank accounts that did not match the tax id.\n"
)
ANSWER = (
    "### GAP-METRIC-SOURCE\n"
    "- Answer: The 30% of payment incidents comes from the Treasury incident log 2025.\n"
    "- Owner / source: Treasury Lead (P. Sosa)\n"
    "- Evidence or reference: Treasury incident log 2025\n"
    "- Decision status: confirmed\n"
)
FINDING = "Metric without explicit source"


def metric_findings() -> list[str]:
    return [f for f in ok("health", P).json["findings"] if FINDING in f]


def start() -> None:
    stage(["request_alta_en.md"], FX)
    Path("input/meetings").mkdir(parents=True)
    Path("input/meetings/workshop-minutes.md").write_text(MINUTES, encoding="utf-8")
    Path("input/answers").mkdir()
    Path("input/answers/metric.md").write_text(ANSWER, encoding="utf-8")
    ok("init", P)
    ok("ingest", P, "--source", "input/request_alta_en.md")
    ok("sync", P, "--source", "input/meetings/workshop-minutes.md", "--kind", "meetings")


class TestMetricInClientEvidence(unittest.TestCase):
    def test_answered_metric_gap_clears_the_finding_in_the_sync_copy(self) -> None:
        with workdir():
            start()
            ok("resolve-gaps", P, "--source", "input/answers/metric.md")
            self.assertEqual(metric_findings(), [])

    def test_a_retired_source_is_never_scanned(self) -> None:
        with workdir():
            start()
            source_id = next(r["id"] for r in ok("sources", P).json["registry"] if r["paths"][0].endswith("1_sources/meetings/workshop-minutes.md"))
            ok("sources", P, "--id", source_id, "--retire", "--reason", "the workshop was cancelled")
            self.assertEqual(metric_findings(), [])

    def test_control_unsourced_metric_in_a_generated_artifact_stays_dirty(self) -> None:
        with workdir():
            start()
            ok("resolve-gaps", P, "--source", "input/answers/metric.md")
            (layout.artifact_path(workspace_path(P), "specs_dir")).mkdir(exist_ok=True)
            (layout.artifact_path(workspace_path(P), "specs_dir", name="note.md")).write_text("Reach 99% of suppliers.\n", encoding="utf-8")
            self.assertTrue(any("note.md" in f for f in metric_findings()))


CHANGE_REQUEST = (
    "# Change request: draft reminders\n\n"
    "Today 30% of drafts are abandoned before submission. Purchasing wants a reminder for drafts older than 7 days.\n"
)
CHANGE_METRIC_ANSWER = (
    "### GAP-METRIC-SOURCE\n"
    "- Answer: The 30% of abandoned drafts comes from the Purchasing drafts report of 2026-10.\n"
    "- Owner / source: Head of Purchasing (L. O.)\n"
    "- Evidence or reference: Purchasing drafts report 2026-10\n"
    "- Decision status: confirmed\n"
)


class TestMetricInAChangeRequest(unittest.TestCase):
    """0.52.0 release review I-3: a change request with an unsourced metric made the project DIRTY with no command to clear
    it (no metric gap in the project or in the change). The change intake now asks GAP-METRIC-SOURCE in the change's own
    gaps.md; once it is closed, that change's request is governed and the project walks back to CLEAN with real commands."""

    def test_the_change_asks_for_the_metric_source_and_its_answer_cleans_the_project(self) -> None:
        with workdir():
            stage(["request_alta_en.md"], FX)
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            shutil.copy(FX9D / "coverage_answers_en.md", "input/blocking.md")  # the project's blocking gaps: CLEAN before the change
            ok("resolve-gaps", P, "--source", "input/blocking.md")
            self.assertEqual(ok("health", P).json["verdict"], "CLEAN")
            Path("cr.md").write_text(CHANGE_REQUEST, encoding="utf-8")
            cid = ok("ingest", P, "--source", "cr.md", "--change").json["change_id"]
            self.assertTrue(any("cr.md" in f for f in metric_findings()), "control: the unanswered figure is a finding")
            metric = [r for r in gap_rows(P, cid) if str(r["id"]).startswith("GAP-METRIC-SOURCE")]
            self.assertEqual(len(metric), 1, "the change does not ask where the figure comes from")
            self.assertIn("30%", metric[0]["evidence_mention"])
            Path("input/cr-metric.md").write_text(CHANGE_METRIC_ANSWER, encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/cr-metric.md", "--change", cid)
            self.assertEqual(metric_findings(), [])
            self.assertEqual(ok("health", P).json["verdict"], "CLEAN")


if __name__ == "__main__":
    unittest.main()
