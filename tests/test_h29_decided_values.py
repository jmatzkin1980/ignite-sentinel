"""H29-08 (0.54.0, SC-06): a decided value and who decided it reach decisions.md, the brief, the PRD and the specs.

Compras / supplier registration. The review's walk: the request says an alta goes to approval "above the approval threshold";
the steering minutes say 50,000 USD and the client reply 80,000 (`/sync` both opens a `GAP-CTR-*`); the closure "The approval
threshold is 80,000 USD ..." lived only in decisions.md, knowledge_state.md and identity_seeds.md, and decisions.md kept no
"who decided". The rule text is never rewritten (that would be inference): the values are listed under their own heading.
"""
from __future__ import annotations

import re
import shutil
import unittest
from pathlib import Path

from sentinel.anchors import anchor_report
from sentinel.citations import validate_v2_artifact
from sentinel.core.io import read_json
from sentinel.core.paths import workspace_path
from sentinel.decided_values import DecidedValue, decided_values
from tests.guide_paths import ROOT
from tests.inc9d_support import FX, FX9D, JsonBackend, P, cli, gap_rows, ok, stage, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

HV = ROOT / "tests" / "fixtures" / "h29_decided_values"
OWNER = "Head of Purchasing (L. O.)"


def read(relative: str) -> str:
    return (workspace_path(P) / relative).read_text(encoding="utf-8")


def walk_to_contradiction_closed() -> str:
    """Project walk of the review: request, brief settings, blocking answers, two sources that disagree, the closure."""
    stage(["request_alta_en.md"], FX)
    Path("input/answers").mkdir()
    shutil.copy(HV / "minutes_threshold_en.md", "input/minutes_threshold.md")
    shutil.copy(HV / "client_threshold_en.md", "input/client_threshold.md")
    ok("init", P)
    ok("ingest", P, "--source", "input/request_alta_en.md")
    ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
    shutil.copy(FX9D / "coverage_answers_en.md", "input/answers/blocking.md")  # GAP-USERS, GAP-ACCEPTANCE: /specs may run
    ok("resolve-gaps", P, "--source", "input/answers/blocking.md")
    ok("sync", P, "--source", "input/minutes_threshold.md")
    ok("sync", P, "--source", "input/client_threshold.md")
    contradictions = [str(r["id"]) for r in gap_rows() if str(r["id"]).startswith("GAP-CTR-")]
    assert len(contradictions) == 1, contradictions
    gap = contradictions[0]
    answer = (HV / "answers_ctr_en.md").read_text(encoding="utf-8").replace("{GAP}", gap)
    Path("input/answers/ctr.md").write_text(answer, encoding="utf-8")
    ok("resolve-gaps", P, "--source", "input/answers/ctr.md")
    return gap


class TestDecidedValuesReachDeliverables(unittest.TestCase):

    def test_a_decision_reopened_for_a_false_premise_is_no_longer_a_decided_value(self) -> None:
        with workdir():
            gap = walk_to_contradiction_closed()
            ok("brief", P)
            self.assertIn("#### Decided values", read("02_requirements/project-brief.md"))
            reopen = "".join([f"### {gap}\n", "- Answer: The 80,000 figure came from a withdrawn draft.\n",
                              "- Owner / source: Head of Purchasing\n", "- Evidence or reference: Purchasing workshop notes, 2026-12-09\n",
                              "- Decision status: confirmed\n", "- Closure reason: reopened_false_premise\n"])
            Path("input/answers/reopen.md").write_text(reopen, encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/answers/reopen.md")
            row = next(r for r in gap_rows() if r["id"] == gap)
            self.assertEqual(str(row["status"]).upper(), "OPEN")
            ok("brief", P)
            brief = read("02_requirements/project-brief.md")
            self.assertNotIn("#### Decided values", brief)
            self.assertEqual([v for v in decided_values(P) if v.gap_id == gap], [])

    def test_the_closed_threshold_is_in_decisions_brief_prd_and_specs_with_who_decided(self) -> None:
        with workdir():
            gap = walk_to_contradiction_closed()
            ok("brief", P)
            ok("specs", P)
            decisions = read("01_discovery/decisions.md")
            row = next(line for line in decisions.splitlines() if f"`{gap}`" in line and line.startswith("| AUTO-DEC-"))
            cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
            self.assertIn("| Decision ID | Gap ID | Status | Decision | Decided by | Source | Kind |", decisions)
            self.assertEqual(cells[4], OWNER)
            self.assertEqual(decisions.count("## Gap Resolution Decisions"), 1)
            decision_id = cells[0]
            self.assertRegex(decision_id, r"^AUTO-DEC-EVT-\d+-\d+$")
            brief = read("02_requirements/project-brief.md")
            self.assertIn("#### Decided values", brief)
            line = next(line for line in brief.splitlines() if "80,000 USD" in line and decision_id in line)
            self.assertIn(OWNER, line)
            for relative, heading in (("03_specs/prd.md", "### Decided values"), ("03_specs/specs.md", "## Decided values")):
                text = read(relative)
                self.assertIn(heading, text, relative)
                section = text.split(heading, 1)[1].split("\n#", 1)[0]
                self.assertIn("80,000 USD", section, relative)
                self.assertIn(decision_id, section, relative)
                self.assertIn(OWNER, section, relative)
            # the rule text is not rewritten: no substitution into "the approval threshold"
            self.assertIn("above the approval threshold", read("03_specs/prd.md") + read("03_specs/specs.md"))


    def test_the_decided_value_is_anchored_and_one_without_its_anchor_is_still_flagged(self) -> None:
        with workdir():
            walk_to_contradiction_closed()
            ok("brief", P)
            text = read("02_requirements/project-brief.md")
            registry = read_json(workspace_path(P) / "00_raw" / "source_manifest.json", {}).get("registry", [])
            line = next(line for line in text.splitlines() if "80,000 USD" in line and "AUTO-DEC-" in line)
            self.assertIn("[[decisions § Gap Resolution Decisions # GAP-CTR-", line)  # it cites its decision row, like every statement of the brief
            self.assertEqual([f for f in anchor_report(text, registry)["findings"] if f["code"] == "unanchored"], [])
            self.assertEqual(validate_v2_artifact("brief", line, {"decisions": read("01_discovery/decisions.md")}), [])  # it resolves
            bare = text.replace(line, line.split(" [[", 1)[0])  # the same value with no citation of its source
            flagged = [f for f in anchor_report(bare, registry)["findings"] if f["code"] == "unanchored"]
            self.assertEqual(len(flagged), 1)

    def test_running_brief_and_specs_twice_keeps_one_row_each(self) -> None:
        with workdir():
            gap = walk_to_contradiction_closed()
            for _ in range(2):
                ok("brief", P)
                ok("specs", P)
            self.assertEqual(read("01_discovery/decisions.md").count(f"`{gap}`"), 1)
            self.assertEqual(read("02_requirements/project-brief.md").count("(AUTO-DEC-"), 1)
            self.assertEqual(read("03_specs/prd.md").count("(AUTO-DEC-"), 1)
            self.assertEqual(read("03_specs/specs.md").count("(AUTO-DEC-"), 1)
            self.assertEqual([value.gap_id for value in decided_values(P)].count(gap), 1)


    def test_a_gap_decided_twice_yields_its_latest_decision_once(self) -> None:
        with workdir():
            gap = walk_to_contradiction_closed()
            Path("input/answers/ctr_again.md").write_text(
                f"### {gap}\n- Answer: The approval threshold is 90,000 USD.\n- Owner / source: Head of Purchasing (L. O.)\n"
                "- Evidence or reference: steering minutes 2026-12-02\n- Decision status: confirmed\n", encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/answers/ctr_again.md")
            mine = [value for value in decided_values(P) if value.gap_id == gap]
            self.assertEqual(len(mine), 1)
            self.assertIn("90,000", mine[0].text)
            self.assertEqual(mine[0].decided_by, OWNER)

    def test_no_decided_value_no_heading(self) -> None:
        with workdir():
            stage(["request_alta_en.md"], FX)
            Path("input/answers").mkdir()
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            shutil.copy(FX9D / "coverage_answers_en.md", "input/answers/blocking.md")
            ok("resolve-gaps", P, "--source", "input/answers/blocking.md")
            ok("brief", P)
            ok("specs", P)
            self.assertEqual(decided_values(P), [])
            for relative in ("02_requirements/project-brief.md", "03_specs/prd.md", "03_specs/specs.md"):
                self.assertNotIn("Decided values", read(relative), relative)


class TestSpanishWorkspace(unittest.TestCase):

    def test_decided_values_come_out_in_spanish(self) -> None:
        with workdir():
            stage(["request_alta_es.md"], FX)
            Path("input/answers").mkdir()
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_es.md")
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            shutil.copy(FX9D / "coverage_answers_es.md", "input/answers/blocking.md")
            ok("resolve-gaps", P, "--source", "input/answers/blocking.md")
            shutil.copy(HV / "answers_decided_es.md", "input/answers/decided.md")
            ok("resolve-gaps", P, "--source", "input/answers/decided.md")
            ok("brief", P)
            ok("specs", P)
            brief, prd, specs = (read(f) for f in ("02_requirements/project-brief.md", "03_specs/prd.md", "03_specs/specs.md"))
            self.assertIn("#### Valores decididos", brief)
            self.assertIn("### Valores decididos", prd)
            line = r"80\.000 USD\. — Jefa de Compras \(L\. O\.\) \(AUTO-DEC-EVT-\d+-\d+, EVT-\d+\)"
            self.assertRegex(brief, line)
            self.assertRegex(prd, line)
            self.assertIn("80.000 USD", specs)  # specs.md is written in English as a whole


class TestLegacyDecisionsLog(unittest.TestCase):
    def start(self) -> None:
        stage(["request_alta_en.md"], FX)
        Path("input/answers").mkdir()
        ok("init", P)
        ok("ingest", P, "--source", "input/request_alta_en.md")
        shutil.copy(HV / "decisions_legacy.md", workspace_path(P) / "01_discovery" / "decisions.md")  # a 0.53.0-shaped log

    def test_a_row_without_the_column_reads_with_no_one_who_decided(self) -> None:
        with workdir():
            self.start()
            found = decided_values(P)
            self.assertTrue(found)
            self.assertTrue(all(isinstance(value, DecidedValue) and value.decided_by == "" for value in found))
            by_gap = {value.gap_id: value for value in found}
            self.assertEqual(by_gap["GAP-CTR-2DBC01"].text, "The approval threshold is 80,000 USD.")  # the latest of the gap
            self.assertEqual(by_gap["GAP-CTR-2DBC01"].event_id, "EVT-004")
            self.assertNotIn("GAP-ACCEPTANCE", by_gap)  # review I-2: holds a number but its row in gaps.md is still OPEN
            self.assertNotIn("GAP-USERS", by_gap)  # no number, not a contradiction
            self.assertNotIn("GAP-PRODUCT-ASIS-TOBE", by_gap)  # a non-goal is not a decided value
            self.assertEqual([v.gap_id for v in found], ["GAP-CTR-2DBC01"])  # GAP-ACCEPTANCE (a number) is still OPEN in gaps.md


    def test_the_citation_resolves_for_a_decision_in_the_second_of_two_legacy_sections(self) -> None:
        with workdir():
            self.start()
            ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
            ok("brief", P)
            text = read("02_requirements/project-brief.md")
            decisions = read("01_discovery/decisions.md")
            self.assertEqual(decisions.count("## Gap Resolution Decisions"), 2)
            registry = read_json(workspace_path(P) / "00_raw" / "source_manifest.json", {}).get("registry", [])
            line = next(line for line in text.splitlines() if "80,000 USD" in line and "AUTO-DEC-EVT-004-001" in line)
            self.assertEqual(validate_v2_artifact("brief", line, {"decisions": decisions}), [])
            codes = {f["code"] for f in anchor_report(text, registry)["findings"]}
            self.assertFalse(codes & {"unanchored", "unresolved"}, codes)
            self.assertFalse([f for f in cli("validate", P).json["findings"] if "Gap Resolution Decisions" in f])

    def test_the_next_resolution_adds_the_column_to_the_old_tables_and_no_new_header(self) -> None:
        with workdir():
            self.start()
            Path("input/answers/objective.md").write_text(
                "### GAP-TECH-NFR\n- Answer: The registration form answers in under 2 seconds (p95).\n- Owner / source: Head of Purchasing (L. O.)\n"
                "- Evidence or reference: workshop\n- Decision status: confirmed\n", encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/answers/objective.md")
            text = read("01_discovery/decisions.md")
            self.assertEqual(text.count("## Gap Resolution Decisions"), 2)  # the two the old log had; none added
            self.assertNotIn("| Decision | Source | Kind |", text)
            rows = [line for line in text.splitlines() if line.startswith("| AUTO-DEC-")]
            self.assertEqual({len(re.findall(r"(?<!\\)\|", line)) for line in rows}, {8})
            found = {value.gap_id: value for value in decided_values(P)}
            self.assertEqual(found["GAP-CTR-2DBC01"].decided_by, "")
            self.assertEqual(found["GAP-TECH-NFR"].decided_by, OWNER)


class TestLaterDecisionSupersedes(unittest.TestCase):
    HEAD = (
        "# Decision Log - ALTA_PROV\n\n## Gap Resolution Decisions\n\n"
        "| Decision ID | Gap ID | Status | Decision | Decided by | Source | Kind |\n| --- | --- | --- | --- | --- | --- | --- |\n"
    )

    def values(self, *rows: str) -> list[DecidedValue]:
        with workdir():
            stage(["request_alta_en.md"], FX)
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            (workspace_path(P) / "01_discovery" / "decisions.md").write_text(self.HEAD + "\n".join(rows) + "\n", encoding="utf-8")
            return decided_values(P)

    def test_a_later_decision_without_a_value_replaces_the_value(self) -> None:
        found = self.values(
            "| AUTO-DEC-EVT-001-001 | `GAP-ACCEPTANCE` | CONFIRMED | A registration waits at most 3 days. | Head of Purchasing | `EVT-001` | decision |",
            "| AUTO-DEC-EVT-002-001 | `GAP-ACCEPTANCE` | CONFIRMED | A registration is answered as soon as possible. | Head of Purchasing | `EVT-002` | decision |",
        )
        self.assertEqual(found, [])

    def test_a_gap_later_closed_as_non_goal_loses_its_value(self) -> None:
        found = self.values(
            "| AUTO-DEC-EVT-001-001 | `GAP-ACCEPTANCE` | CONFIRMED | A registration waits at most 3 days. | Head of Purchasing | `EVT-001` | decision |",
            "| AUTO-DEC-EVT-002-001 | `GAP-ACCEPTANCE` | CONFIRMED | Not applicable in this release. | Head of Purchasing | `EVT-002` | non-goal |",
        )
        self.assertEqual(found, [])


class TestPipeInAnAnswer(unittest.TestCase):
    def test_a_pipe_in_the_answer_does_not_shift_the_cells(self) -> None:
        with workdir():
            stage(["request_alta_en.md"], FX)
            Path("input/answers").mkdir()
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            Path("input/answers/nfr.md").write_text(
                "### GAP-TECH-NFR\n- Answer: The form answers in under 2 seconds (p95) | measured at the gateway.\n"
                "- Owner / source: Head of Purchasing (L. O.)\n- Evidence or reference: workshop\n- Decision status: confirmed\n",
                encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/answers/nfr.md")
            mine = [v for v in decided_values(P) if v.gap_id == "GAP-TECH-NFR"]
            self.assertEqual(len(mine), 1)
            self.assertIn("| measured at the gateway", mine[0].text)
            self.assertEqual(mine[0].decided_by, OWNER)
            self.assertRegex(mine[0].event_id, r"^EVT-\d+$")


if __name__ == "__main__":
    unittest.main()
