"""H29-01 (0.52.0): a metric in client evidence (a `/sync` copy, a retired source) does not keep the project DIRTY.

Compras / supplier registration. The review's walk: the workshop minutes say "30% of the payment incidents"; the metric
gap is answered and the project stays DIRTY because the copy under `07_changes/` is scanned like a generated artifact.
Generated artifacts (`03_specs/`...) keep the check.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from tests.guide_paths import expected_defect
from tests.inc9d_support import FX, JsonBackend, P, cli, ok, stage, workdir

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
    ok("sync", P, "--source", "input/meetings/workshop-minutes.md")


class TestMetricInClientEvidence(unittest.TestCase):
    @expected_defect("H29-01")
    def test_answered_metric_gap_clears_the_finding_in_the_sync_copy(self) -> None:
        with workdir():
            start()
            ok("resolve-gaps", P, "--source", "input/answers/metric.md")
            self.assertEqual(metric_findings(), [])

    @expected_defect("H29-01")
    def test_a_retired_source_is_never_scanned(self) -> None:
        with workdir():
            start()
            source_id = next(r["id"] for r in ok("sources", P).json["registry"] if r["paths"] == ["input/meetings/workshop-minutes.md"])
            ok("sources", P, "--id", source_id, "--retire", "--reason", "the workshop was cancelled")
            self.assertEqual(metric_findings(), [])

    def test_control_unsourced_metric_in_a_generated_artifact_stays_dirty(self) -> None:
        with workdir():
            start()
            ok("resolve-gaps", P, "--source", "input/answers/metric.md")
            (Path("workspaces") / P / "03_specs").mkdir(exist_ok=True)
            (Path("workspaces") / P / "03_specs" / "note.md").write_text("Reach 99% of suppliers.\n", encoding="utf-8")
            self.assertTrue(any("note.md" in f for f in metric_findings()))


if __name__ == "__main__":
    unittest.main()
