"""IMP-439 (task 1a): the guide's project-side scenarios as executable tests.

Each class runs the sequence of a guide page in a temporary folder (JSON memory index) and compares key fields
and numbers, never paths or bytes. Every comparison is double: the CLI value against the expected value, and the
expected text against the page section that shows it, so a guide/CLI split fails from either side.

`EXPECT` holds the values the guide shows: {scenario: {field: (value, page key, heading, needle)}}. A deliberate
behaviour change is one line there. Steps that contradict the desired behaviour (D-nn) are written with the
desired behaviour and `@expected_defect`; their page assertion reads the documented limit and runs first, so the
task that fixes the defect changes both at once.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

from sentinel.cli import main
from tests.guide_paths import ROOT, expected_defect, page_text
from tests.helpers import SnapshotWorkspaceCase
from sentinel.core import layout
from sentinel.core.paths import workspace_citation
from sentinel.core.paths import workspace_path

FX = ROOT / "tests" / "fixtures" / "inc9b"
FX_ES = ROOT / "tests" / "fixtures" / "inc9a"
P = "ALTA_PROV"

_OLD_BACKEND = None


def setUpModule() -> None:
    global _OLD_BACKEND
    _OLD_BACKEND = os.environ.get("SENTINEL_MEMORY_BACKEND")
    os.environ["SENTINEL_MEMORY_BACKEND"] = "json"


def tearDownModule() -> None:
    if _OLD_BACKEND is None:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    else:
        os.environ["SENTINEL_MEMORY_BACKEND"] = _OLD_BACKEND


class Res:
    def __init__(self, code: int, out: str, err: str) -> None:
        self.code, self.out, self.err = code, out, err

    @property
    def json(self):
        return json.loads(self.out)


def cli(*argv: str) -> Res:
    """Run one command in-process, keeping stdout and stderr (a refusal is written to stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as stop:  # argparse exits 2 on an unknown choice
            code = stop.code if isinstance(stop.code, int) else 1
    return Res(code, out.getvalue(), err.getvalue())


def stage(names, source: Path = FX) -> None:
    """Copy fixture files into ./input, where the guide tells the reader to save them."""
    Path("input").mkdir(exist_ok=True)
    for name in names:
        shutil.copy(source / name, Path("input") / name)


@contextmanager
def workdir():
    old = Path.cwd()
    tmp = Path(tempfile.mkdtemp(prefix="sentinel_guide1a_"))
    os.chdir(tmp)
    try:
        yield tmp
    finally:
        os.chdir(old)
        shutil.rmtree(tmp, ignore_errors=True)


def ok(*argv: str) -> Res:
    res = cli(*argv)
    if res.code != 0:
        raise AssertionError(f"{' '.join(argv)} exited {res.code}:\n{res.err[-1500:]}")
    return res


def section(key: str, heading: str) -> str:
    """The text of the page section whose heading contains `heading` (code fences do not end a section)."""
    lines = page_text(key).splitlines()
    for i, line in enumerate(lines):
        if line.startswith("#") and heading in line:
            level = len(line) - len(line.lstrip("#"))
            fence, body = False, [line]
            for nxt in lines[i + 1:]:
                if nxt.strip().startswith("```"):
                    fence = not fence
                elif not fence and nxt.startswith("#") and len(nxt) - len(nxt.lstrip("#")) <= level:
                    break
                body.append(nxt)
            return "\n".join(body)
    raise AssertionError(f"no heading containing {heading!r} in page {key!r}")


FIRST = "first_project"
THIN = "request_to_brief"
WRONG = "when_wrong"
DELIVER = "deliver"
S1, S2, S3, S4, S5 = ("2. Load the request", "3. Confirm the brief settings", "4. Ask for the next step",
                      "5. Plan a question round", "6. Process the answers")
S7, S8, S9, S10, S11 = ("7. Check maturity", "8. Generate the PRD", "9. Generate the backlog", "10. Check quality",
                        "11. Audit and hand off")
THIN_H = "The request is only a few lines long"
DOWN = "Handing off to the delivery team"
GAP_COUNTS_2 = {"open": 28, "answered": 0, "partially_closed": 0, "closed": 2, "blocking_open": 0, "total": 30}

EXPECT = {
    "journey": {
        "ingest_units": (["RU-001", "RU-002", "RU-003", "RU-004"], FIRST, S1,
                         '"requirement_unit_ids": ["RU-001", "RU-002", "RU-003", "RU-004"]'),
        "gaps_after_ingest": ((25, 2), FIRST, S1, "25 gaps, 2 of them blocking"),
        "next_brief_key": ("brief_settings", FIRST, S2, '"key": "brief_settings"'),
        "next_brief_command": ("/brief ALTA_PROV --profile UI --genesis greenfield", FIRST, S2,
                               '"command": "/brief ALTA_PROV --profile UI --genesis greenfield"'),
        "brief_sections_total": (6, FIRST, S2, '"sections_total": 6'),
        "brief_blocked": (False, FIRST, S2, '"blocked": false'),
        "next_waiting_key": ("resolve_blocking", FIRST, S3, '"key": "resolve_blocking"'),
        "status_stage": ("CLIENT_RESPONSE_NEEDED", FIRST, S3, '"readiness_stage": "CLIENT_RESPONSE_NEEDED"'),
        "status_health": ("DIRTY", FIRST, S3, '"health": "DIRTY"'),
        "status_verdict": ("NOT_READY", FIRST, S3, '"verdict": "NOT_READY"'),
        "blocking_ids": (["GAP-ACCEPTANCE", "GAP-USERS"], FIRST, S3, '"blocking_open": ["GAP-ACCEPTANCE", "GAP-USERS"]'),
        "round_ids": (["GAP-USERS", "GAP-ACCEPTANCE", "GAP-BACKLOG-SLICING-READINESS", "GAP-BRIEF-S1", "GAP-BRIEF-S2"],
                      FIRST, S4, "`GAP-USERS`, `GAP-ACCEPTANCE`, `GAP-BACKLOG-SLICING-READINESS`, `GAP-BRIEF-S1` and `GAP-BRIEF-S2`"),
        "round_open_total": (30, FIRST, S4, '"open_total": 30'),
        "round_remaining": (25, FIRST, S4, '"remaining": 25'),
        "interview_deliverable": ("working", FIRST, S4, '"deliverable": "working"'),
        "interview_pending": (0, FIRST, S4, '"pending_marks": 0'),
        "resolve_closed": (["GAP-USERS", "GAP-ACCEPTANCE"], FIRST, S5, '"closed": ["GAP-USERS", "GAP-ACCEPTANCE"]'),
        "resolve_counts": (GAP_COUNTS_2, FIRST, S5,
                           '"gap_counts": { "open": 28, "answered": 0, "partially_closed": 0, "closed": 2, "blocking_open": 0, "total": 30 }'),
        "rewritten": (["1.5", "2.1"], FIRST, S5, '"rewritten_places": ["1.5", "2.1"]'),
        "brief_summary": ({"covered": 7, "pending_client": 15, "pending_domain": 56, "na": 7, "applicable": 78}, FIRST, S5,
                          '"summary": { "covered": 7, "pending_client": 15, "pending_domain": 56, "na": 7, "applicable": 78 }'),
        "maturity": ("READY_FOR_SPECS", FIRST, S7, '"readiness": "READY_FOR_SPECS"'),
        "maturity_gap_total": (30, FIRST, S7, '"gap_total": 30'),
        "maturity_closed": (2, FIRST, S7, '"gaps_closed": 2'),
        "maturity_quality": (0.75, FIRST, S7, '"requirement_quality_score": 0.75'),
        "next_specs_key": ("specs", FIRST, S7, '"key": "specs"'),
        "specs_ids": (("PRD-001", "SPEC-001"), FIRST, S8, '"prd_id": "PRD-001"'),
        "specs_readiness": ((0.385, 5, 13), FIRST, S8, '"coverage_score": 0.385, "sections_populated": 5, "sections_total": 13'),
        "specs_gate": ((0.75, False, True), FIRST, S8, '"specs_gate": { "threshold": 0.75, "strict": false, "below_threshold": true }'),
        "backlog_ids": (("EPIC-001", "US-001", "AC-001", "1", "1"), FIRST, S9, '"story_count": "1"'),
        "backlog_status": ((1, 1, 0.6, 1), FIRST, S9, '"stories_total": 1, "epics_total": 1'),
        "gate_verdict": ("WARN", FIRST, S9, '"verdict": "WARN"'),
        "quality": (("PARTIAL", ["TC-001"], 1), FIRST, S10, '"verdict": "PARTIAL"'),
        "story_score": (0.833, FIRST, S10, '"score": 0.833'),
        "health": ("CLEAN", FIRST, S11, '"verdict": "CLEAN"'),
        "validate": ("VALID", FIRST, S11, '"verdict": "VALID"'),
        "ready_line": ("Ready to build: no. 15 pending marks block (§7).", FIRST, S11,
                       '"line": "Ready to build: no. 15 pending marks block (§7)."'),
        "final_stage": ("READY_FOR_BACKLOG", FIRST, S11, '"readiness_stage": "READY_FOR_BACKLOG"'),
    },
    "thin": {
        "no_brief_round": ((25, 20, "GAP-BACKLOG-SLICING-READINESS"), THIN, THIN_H,
                           "25 open and 20 remaining, and the fifth question is `GAP-BACKLOG-SLICING-READINESS`"),
        "round1": (["GAP-SCOPE", "GAP-OBJECTIVE", "GAP-USERS", "GAP-ACCEPTANCE", "GAP-BACKLOG-SLICING-READINESS"], THIN, THIN_H,
                   "`GAP-SCOPE`, `GAP-OBJECTIVE`, `GAP-USERS`, `GAP-ACCEPTANCE` and `GAP-BACKLOG-SLICING-READINESS`"),
        "round1_counts": ((31, 26), THIN, THIN_H, '"open_total": 31'),
        "blocking_after_brief": (4, THIN, THIN_H, "31 gaps, 4 of them blocking"),
        "round1_closed": (["GAP-OBJECTIVE", "GAP-USERS", "GAP-SCOPE"], THIN, THIN_H, "round 1 closed `GAP-SCOPE`, `GAP-OBJECTIVE` and `GAP-USERS`"),
        "blocked_by": (["GAP-ACCEPTANCE"], THIN, THIN_H, "`/maturity` said `BLOCKED` with `GAP-ACCEPTANCE`"),
        "round2": (["GAP-ACCEPTANCE", "GAP-BACKLOG-SLICING-READINESS", "GAP-BRIEF-S1", "GAP-BRIEF-S2", "GAP-BRIEF-S3"], THIN, THIN_H,
                   "`GAP-BACKLOG-SLICING-READINESS`, `GAP-BRIEF-S1` to `S3`; 23 remaining"),
        "round2_remaining": (23, THIN, THIN_H, "23 remaining"),
        "ready": ("READY_FOR_SPECS", THIN, THIN_H, "`/maturity` said `READY_FOR_SPECS`"),
        "score": (0.065, THIN, THIN_H, "maturity score of 0.065"),
    },
}


def guide_form(text: str) -> str:
    """The text as the user guide still writes it: the 0.5x paths, until Task 14b rewrites the pages for v2.

    The CLI side of every comparison stays the v2 text; only the page side goes through this."""
    if layout.ACTIVE != "v2":
        return text
    text = re.sub(r"workspaces/[^/\s]+/projects/", "workspaces/", text)
    pairs: dict[str, str] = {}
    for key in layout.CATALOG:
        try:
            new = layout.rel(key)
            with layout.active("legacy"):
                old = layout.rel(key)
        except layout.LayoutError:
            continue
        pairs.setdefault(new, old)
    pattern = "|".join(re.escape(new) for new in sorted(pairs, key=len, reverse=True))
    return re.sub(pattern, lambda m: pairs[m.group(0)], text)


class GuideCase(unittest.TestCase):
    """The double comparison against EXPECT."""

    def check(self, scenario: str, field: str, actual) -> None:
        value, page, heading, needle = EXPECT[scenario][field]
        self.assertEqual(actual, value, f"{scenario}.{field}: the CLI disagrees with the expected value")
        self.assertIn(guide_form(needle), section(page, heading), f"{scenario}.{field}: the guide no longer shows {needle!r}")

    def refused(self, res: Res, code: int, needle: str, page: str, heading: str) -> None:
        self.assertEqual(res.code, code, res.err)
        self.assertIn(needle, res.err)
        self.assertIn(guide_form(needle), section(page, heading), "the guide no longer shows this refusal")


class _Folder(GuideCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._old = Path.cwd()
        cls._dir = Path(tempfile.mkdtemp(prefix=f"sentinel_{cls.__name__}_"))
        os.chdir(cls._dir)

    @classmethod
    def tearDownClass(cls) -> None:
        os.chdir(cls._old)
        shutil.rmtree(cls._dir, ignore_errors=True)
        super().tearDownClass()


def build_to_backlog(request: str = "request_alta_en.md", answers: str = "answers_alta_en.md", source: Path = FX) -> None:
    stage([request, answers], source)
    ok("init", P)
    ok("ingest", P, "--source", f"input/{request}")
    ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
    ok("resolve-gaps", P, "--source", f"input/{answers}")
    ok("specs", P)
    ok("backlog", P)


class TestProjectJourney(_Folder):
    """Pages 03 to 06: /init to /validate on the made-up ALTA_PROV project."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        stage(["request_alta_en.md", "answers_alta_en.md"])
        r = cls.r = {}
        steps = [
            ("init", ["init", P]), ("ingest", ["ingest", P, "--source", "input/request_alta_en.md"]),
            ("status0", ["status", P]), ("next0", ["next", P]),
            ("brief", ["brief", P, "--profile", "UI", "--genesis", "greenfield"]), ("next1", ["next", P]),
            ("status1", ["status", P]), ("round", ["gaps", P, "--top", "5"]),
            ("interview", ["export", P, "--artifact", "gaps", "--format", "interview"]),
            ("resolve", ["resolve-gaps", P, "--source", "input/answers_alta_en.md"]),
            ("maturity", ["maturity", P]), ("next2", ["next", P]), ("specs", ["specs", P]), ("next3", ["next", P]),
            ("status2", ["status", P]), ("backlog", ["backlog", P]), ("bstatus", ["backlog-status", P]),
            ("quality", ["quality", P]), ("trace", ["trace", P]), ("health", ["health", P]),
            ("validate", ["validate", P]), ("next4", ["next", P]), ("status3", ["status", P]),
        ]
        for name, argv in steps:
            r[name] = cli(*argv)
        cls.ws = workspace_path(P, cls._dir)

    def test_every_step_exits_zero(self) -> None:
        for name, res in self.r.items():
            self.assertEqual(res.code, 0, f"{name}: {res.err[-400:]}")

    def test_init_and_ingest(self) -> None:
        self.assertTrue((self.ws / layout.rel("state")).is_file())
        self.assertTrue((self.ws / layout.rel("config")).is_file())
        self.assertTrue((layout.artifact_path(self.ws, "raw_input", name="request_alta_en.md")).is_file())
        self.assertTrue((layout.artifact_path(self.ws, "gaps")).is_file())
        self.check("journey", "ingest_units", self.r["ingest"].json["requirement_unit_ids"])
        counts = self.r["status0"].json["gap_counts"]
        self.check("journey", "gaps_after_ingest", (counts["open"], counts["blocking_open"]))

    def test_next_asks_for_brief_settings_then_waits_for_answers(self) -> None:
        nxt = self.r["next0"].json
        self.check("journey", "next_brief_key", nxt["key"])
        self.check("journey", "next_brief_command", nxt["command"])
        brief = self.r["brief"].json
        self.check("journey", "brief_sections_total", brief["brief_section_readiness"]["sections_total"])
        self.check("journey", "brief_blocked", brief["blocked"])
        self.check("journey", "next_waiting_key", self.r["next1"].json["key"])

    def test_status_before_answers(self) -> None:
        status = self.r["status1"].json
        self.check("journey", "status_stage", status["readiness_stage"])
        self.check("journey", "status_health", status["health"])
        self.check("journey", "status_verdict", status["verdict"]["verdict"])
        self.check("journey", "blocking_ids", status["verdict"]["blocking_open"])

    def test_question_round_and_interview(self) -> None:
        rnd = self.r["round"].json
        self.check("journey", "round_ids", [g["id"] for g in rnd["round"]])
        self.check("journey", "round_open_total", rnd["open_total"])
        self.check("journey", "round_remaining", rnd["remaining"])
        self.assertTrue((layout.artifact_path(self.ws, "gap_round")).is_file())
        iv = self.r["interview"].json
        self.check("journey", "interview_deliverable", iv["deliverable"])
        self.check("journey", "interview_pending", iv["pending_marks"])
        self.assertTrue((layout.artifact_path(self.ws, "exports_dir", name="gaps-interview.md")).is_file())

    def test_resolve_gaps_closes_both_blocking_gaps(self) -> None:
        res = self.r["resolve"].json
        self.check("journey", "resolve_closed", res["closed"])
        self.check("journey", "resolve_counts", res["gap_counts"])
        self.check("journey", "rewritten", res["brief_v2"]["rewritten_places"])
        summary = res["brief_v2"]["summary"]
        self.check("journey", "brief_summary", {k: summary[k] for k in ("covered", "pending_client", "pending_domain", "na", "applicable")})
        self.assertTrue((layout.artifact_path(self.ws, "answer_report", name="answers_alta_en_gap_resolution_report.md")).is_file())

    def test_maturity_then_specs(self) -> None:
        mat = self.r["maturity"].json
        self.check("journey", "maturity", mat["readiness"])
        self.assertEqual(mat["blocking_gaps"], [])
        self.check("journey", "maturity_gap_total", mat["metrics"]["gap_total"])
        self.check("journey", "maturity_closed", mat["metrics"]["gaps_closed"])
        self.check("journey", "maturity_quality", mat["metrics"]["requirement_quality_score"])
        self.check("journey", "next_specs_key", self.r["next2"].json["key"])
        specs = self.r["specs"].json
        self.check("journey", "specs_ids", (specs["prd_id"], specs["spec_id"]))
        sr = specs["prd_section_readiness"]
        self.check("journey", "specs_readiness", (sr["coverage_score"], sr["sections_populated"], sr["sections_total"]))
        gate = specs["specs_gate"]
        self.check("journey", "specs_gate", (gate["threshold"], gate["strict"], gate["below_threshold"]))
        self.assertEqual(self.r["next3"].json["key"], "backlog")
        self.assertTrue((layout.artifact_path(self.ws, "units_dir", name="SPEC-U-001.md")).is_file())

    def test_backlog_and_quality(self) -> None:
        b = self.r["backlog"].json
        self.check("journey", "backlog_ids", (b["epic_id"], b["story_id"], b["acceptance_id"], b["story_count"], b["epic_count"]))
        bs = self.r["bstatus"].json
        s = bs["summary"]
        self.check("journey", "backlog_status", (s["stories_total"], s["epics_total"], s["avg_readiness_score"], s["blocker_count"]))
        self.check("journey", "gate_verdict", bs["gate"]["verdict"])
        q = self.r["quality"].json
        self.check("journey", "quality", (q["verdict"], q["test_cases"], q["count"]))
        self.check("journey", "story_score", q["story_quality"]["US-001"]["score"])
        self.assertTrue((layout.artifact_path(self.ws, "test_case", name="TC-001")).is_file())

    def test_audit_and_handoff(self) -> None:
        self.check("journey", "health", self.r["health"].json["verdict"])
        val = self.r["validate"].json
        self.check("journey", "validate", val["verdict"])
        self.assertEqual(val["findings"], [])
        self.assertTrue(any("15 pending markers" in w for w in val["warnings"]), val["warnings"])
        self.assertEqual(self.r["next4"].json["key"], "handoff")
        status = self.r["status3"].json
        self.check("journey", "final_stage", status["readiness_stage"])
        self.check("journey", "ready_line", status["verdict"]["ready_to_build"]["line"])
        self.assertEqual(status["verdict"]["verdict"], "NOT_READY")
        self.assertEqual(status["gap_counts"]["total"], 30)

    def test_story_title_cut_is_documented(self) -> None:
        """The page says the cut title ends at a whole word with an ellipsis (D-09 fixed in 0.43.0)."""
        text = section(FIRST, S9)
        self.assertNotIn("cut in the middle of a word", text)
        self.assertIn("a whole word", text)

    def test_story_title_is_cut_at_a_word_boundary(self) -> None:
        """D-09: the title of the story ends at a whole word (or with an ellipsis), never in the middle of one."""
        text = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        title = next(line for line in text.splitlines() if line.startswith("# US-001"))
        unit = (layout.artifact_path(self.ws, "units_dir", name="SPEC-U-001.md")).read_text(encoding="utf-8")
        last = title.rstrip(".… ").split()[-1]
        self.assertTrue(title.endswith(("…", "...")) or re.search(rf"\b{re.escape(last)}\b", unit), title)
        self.assertTrue(title.endswith("…"), title)

    def test_story_has_no_pronoun_without_antecedent(self) -> None:
        """D-09: the story names the supplier registration instead of 'it'."""
        self.assertIn("I want to send the supplier registration to the approvals queue", section(FIRST, S9))
        story = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"I want to \w+ it\b", story))
        self.assertIn("I want to send the supplier registration to the approvals queue", story)

    def test_story_has_no_filler_benefit(self) -> None:
        """D-09: a story without a stated benefit omits 'so that ...' instead of inventing one."""
        self.assertNotIn("so that the confirmed capability can be planned", section(FIRST, S9))
        self.assertIn("no \"so that ...\" clause", section(FIRST, S9))
        story = (layout.artifact_path(self.ws, "backlog_item", name="US-001")).read_text(encoding="utf-8")
        self.assertNotIn("so that the confirmed capability can be planned", story)

    def test_english_workspace_brief_report_has_english_section_titles(self) -> None:
        """D-10: an English workspace shows no fixed Spanish section title in what /brief reports."""
        self.assertNotIn("stay in Spanish", section(FIRST, "First run end to end"))
        self.assertIn("Section 2 (Business Lens)", section(FIRST, S2))
        warnings = " ".join(self.r["brief"].json["warnings"])
        self.assertNotIn("Identidad y Valor", warnings)
        self.assertNotIn("Lente de Negocio", warnings)


class TestThinNoteRounds(_Folder):
    """Page 04: a two-line note, two rounds of /gaps --top 5."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        stage(["note_short_alta_en.md", "answers_thin_round1_en.md", "answers_thin_round2_en.md"])
        ok("init", P)
        ok("ingest", P, "--source", "input/note_short_alta_en.md")
        cls.no_brief = ok("gaps", P, "--top", "5").json
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        cls.status = ok("status", P).json
        cls.r1 = ok("gaps", P, "--top", "5").json
        cls.res1 = ok("resolve-gaps", P, "--source", "input/answers_thin_round1_en.md").json
        cls.mat1 = ok("maturity", P).json
        cls.r2 = ok("gaps", P, "--top", "5").json
        cls.res2 = ok("resolve-gaps", P, "--source", "input/answers_thin_round2_en.md").json
        cls.mat2 = ok("maturity", P).json
        cls.next2 = ok("next", P).json

    def test_round_before_the_brief(self) -> None:
        ids = [g["id"] for g in self.no_brief["round"]]
        self.check("thin", "no_brief_round", (self.no_brief["open_total"], self.no_brief["remaining"], ids[4]))

    def test_first_round(self) -> None:
        self.check("thin", "round1", [g["id"] for g in self.r1["round"]])
        self.check("thin", "round1_counts", (self.r1["open_total"], self.r1["remaining"]))
        self.check("thin", "blocking_after_brief", self.status["gap_counts"]["blocking_open"])
        self.assertLessEqual(len(self.r1["round"]), 5)

    def test_first_answers_leave_one_blocking_gap(self) -> None:
        self.check("thin", "round1_closed", self.res1["closed"])
        self.assertEqual(self.res1["gap_counts"]["blocking_open"], 1)
        self.check("thin", "blocked_by", self.mat1["blocking_gaps"])
        self.assertEqual(self.mat1["readiness"], "BLOCKED")

    def test_second_round_and_ready(self) -> None:
        self.check("thin", "round2", [g["id"] for g in self.r2["round"]])
        self.check("thin", "round2_remaining", self.r2["remaining"])
        self.assertEqual(self.res2["closed"], ["GAP-ACCEPTANCE"])
        self.check("thin", "ready", self.mat2["readiness"])
        self.check("thin", "score", self.mat2["metrics"]["maturity_score"])
        self.assertEqual(self.next2["key"], "specs")

    def test_round_lists_every_blocking_question(self) -> None:
        """D-03: the first round holds GAP-ACCEPTANCE, which blocks, and the page no longer says it was left out."""
        self.assertNotIn("was not in it", section(THIN, THIN_H))
        self.assertIn("GAP-ACCEPTANCE", [g["id"] for g in self.r1["round"]])


class TestRefusalsAndRecovery(SnapshotWorkspaceCase):
    """Pages 13 and 16: each refusal with its exit code and next step, then the recovery paths."""

    guide = GuideCase("check")

    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        stage(["request_alta_en.md", "answers_alta_en.md", "reopen_users_en.md", "minutes_committee_en.md",
               "annotate_bad_quote_en.json", "change_request_en.md"])
        stage(["pedido_alta.md", "respuestas_alta.md"], FX_ES)
        ok("init", P)
        ok("ingest", P, "--source", "input/request_alta_en.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("resolve-gaps", P, "--source", "input/answers_alta_en.md")
        ok("specs", P)
        ok("backlog", P)

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        old = Path.cwd()
        cls._es_work = cls._class_dir / "es_work"
        cls._es_snapshot = cls._class_dir / "es_snapshot"
        cls._es_work.mkdir()
        os.chdir(cls._es_work)
        try:
            build_to_backlog("pedido_alta.md", "respuestas_alta.md", FX_ES)
            stage(["pedido_alta.md"], FX_ES)
        finally:
            os.chdir(old)
        shutil.copytree(cls._es_work, cls._es_snapshot)

    def use_spanish(self) -> None:
        os.chdir(self.old_cwd)
        shutil.rmtree(self._es_work, ignore_errors=True)
        shutil.copytree(self._es_snapshot, self._es_work)
        os.chdir(self._es_work)

    def refused(self, res: Res, code: int, needle: str, heading: str, page: str = WRONG) -> None:
        self.guide.refused(res, code, needle, page, heading)

    # nothing there yet, before and after /init and /ingest
    def test_nothing_is_there_yet(self) -> None:
        with workdir():
            res = cli("status", P)
            self.refused(res, 4, "Workspace not found: ALTA_PROV. Run /init ALTA_PROV first.", "Nothing is there yet")
            self.assertIn("next step: Run /init ALTA_PROV first.", res.err)
            ok("init", P)
            self.refused(cli("specs", P), 4, "Cannot generate downstream artifacts before /ingest creates discovery artifacts.",
                         "Nothing is there yet")
            res = cli("export", P, "--artifact", "gaps", "--format", "interview")
            self.refused(res, 4, layout.rel("discovery_dir", name="gaps.md is missing, so gaps cannot be exported: it was not generated yet."),
                         "Nothing is there yet")
            self.assertIn("next step: /ingest ALTA_PROV --source PATH", res.err)
            res = cli("gaps", P, "--top", "5")
            self.assertEqual(res.code, 4)
            self.assertIn(f"Cannot plan a round before /ingest creates {layout.rel('discovery_dir', name='gaps.md.')}", res.err)
            self.assertIn(guide_form(f"Cannot plan a round before /ingest creates {layout.rel('discovery_dir', name='gaps.md.')}"), section(THIN, THIN_H))
            mat = ok("maturity", P).json
            self.assertEqual((mat["readiness"], mat["blocking_gaps"]), ("BLOCKED", []))

    def test_second_ingest_is_refused(self) -> None:
        res = cli("ingest", P, "--source", "input/request_alta_en.md")
        self.refused(res, 4, "already has its primary requirement (request_alta_en.md); a second /ingest would replace it "
                     "and reopen every answered gap.", "Nothing is there yet")
        # R34a: a file from outside the workspace needs --kind on /sync, so the hint carries it
        self.assertIn("/sync ALTA_PROV --source input/request_alta_en.md --kind KIND (kinds: request, answers,", res.err)
        self.assertIn("--replace", res.err)
        # a file dropped in a kind folder of 1_sources/ is registered in place: no --kind in the hint
        dropped = layout.sources_dir(workspace_path(P), "request") / "second_request.md"
        dropped.parent.mkdir(parents=True, exist_ok=True)
        dropped.write_text(Path("input/request_alta_en.md").read_text(encoding="utf-8") + "\nOne more line.\n",
                           encoding="utf-8")
        res = cli("ingest", P, "--source", dropped.as_posix())
        self.assertEqual(res.code, 4)
        self.assertIn(f"/sync ALTA_PROV --source {dropped.as_posix()}. ", res.err)
        self.assertNotIn("--kind", res.err)

    def test_specs_refuse_while_blocking_gaps_and_unconfirmed_settings(self) -> None:
        with workdir():
            stage(["request_alta_en.md"])
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            res = cli("specs", P)
            self.refused(res, 4, "Cannot generate specs while requirement maturity is BLOCKED by GAP-USERS, GAP-ACCEPTANCE, "
                         "GAP-BRIEF-PROFILE.", "The specs refuse because questions are still blocking")
            self.assertIn("next step: Run /brief ALTA_PROV --profile UI --genesis greenfield, then /resolve-gaps ALTA_PROV "
                          "--source ANSWERS, then /specs ALTA_PROV. (skill: sentinel-project-brief)", res.err)
            self.assertEqual(cli("view", P, "--artifact", "diagrams").code, 4)
            res = cli("view", P, "--artifact", "diagrams")
            self.refused(res, 4, f"/view diagrams needs the brief: {workspace_citation(P, layout.rel('brief'))} does "
                         "not exist.", "Another prerequisite is missing")
            self.assertIn("Run /brief ALTA_PROV first.", res.err)

    def test_specs_refusal_in_spanish_follows_the_workspace_language(self) -> None:
        with workdir():
            stage(["pedido_alta.md"], FX_ES)
            ok("init", P)
            ok("ingest", P, "--source", "input/pedido_alta.md")
            res = cli("specs", P)
            self.assertEqual(res.code, 4)
            first = res.err.splitlines()[0]
            self.assertIn("No se puede generar specs mientras la madurez de los requisitos está BLOQUEADA por GAP-USERS, "
                          "GAP-ACCEPTANCE, GAP-BRIEF-PROFILE.", first)
            self.assertIn(first, section(WRONG, "The refusals follow the language of the workspace"))
            self.assertEqual(ok("status", P).json["project_language"], "es")

    def test_spanish_workspace_refuses_story_moves_in_spanish(self) -> None:
        """D-11: a Spanish workspace refuses an illegal story move in Spanish."""
        self.assertNotIn("a few messages are still in English in a Spanish workspace",
                         section(WRONG, "The refusals follow the language of the workspace"))
        self.use_spanish()
        res = cli("story-status", P, "--story", "US-001", "--set", "Done")
        self.assertEqual(res.code, 3)
        self.assertNotIn("Illegal story transition", res.err)

    def test_story_move_and_story_id_refusals_in_both_languages(self) -> None:
        h = "A story move or a story id is refused"
        self.refused(cli("story-status", P, "--story", "US-001", "--set", "Done"), 3, "Illegal story transition: Draft -> Done.", h)
        res = cli("story-status", P, "--story", "US-009", "--set", "Ready")
        self.refused(res, 3, "Story does not exist: US-009. Known stories: US-001.", h)
        self.assertIn("next step: /backlog-status ALTA_PROV (skill: sentinel-backlog)", res.err)
        self.refused(cli("story-status", P, "--story", "US-001", "--set", "Banana"), 3,
                     "Invalid story status 'Banana'. Allowed: Draft, Ready, In Progress, In Review, Done, Blocked, Stale.", h)
        self.use_spanish()
        self.assertEqual(cli("story-status", P, "--story", "US-001", "--set", "Done").code, 3)
        res = cli("story-status", P, "--story", "US-009", "--set", "Ready")
        self.assertEqual(res.code, 3)
        self.assertIn("US-009", res.err)

    def test_story_status_before_backlog_is_a_missing_step(self) -> None:
        with workdir():
            stage(["request_alta_en.md"])
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            self.refused(cli("story-status", P, "--story", "US-009", "--set", "Ready"), 4,
                         "Story does not exist: US-009. Run /backlog before /story-status.", "A story move or a story id is refused")

    def test_agent_file_rejected(self) -> None:
        self.refused(cli("annotate", P, "--source", "input/annotate_bad_quote_en.json"), 3,
                     "GAP-SUPPLIER-DUPLICATES: the evidence quote is not found verbatim in the raw input. "
                     "An agent must cite real text, never invent it.", "A file the agent wrote was rejected")

    def test_other_missing_prerequisites(self) -> None:
        h = "Another prerequisite is missing"
        self.refused(cli("split", P, "--confirm", "--ba", "A", "--tech", "T"), 4,
                     "/split --confirm needs a stored proposal; run /split --propose first", h)
        res = cli("export", P, "--artifact", "context-request", "--domain", "design", "--format", "md")
        self.refused(res, 4, f"{layout.rel('requests_dir', name='design_context_request.md')} is missing, so context-request cannot be "
                     "exported: it was not generated yet.", h)
        self.assertIn("next step: /context-request ALTA_PROV --domain design (skill: sentinel-domain-request)", res.err)
        self.refused(cli("export", P, "--artifact", "prd", "--final"), 4,
                     "/export --final refused: 17 pending marks remain in the prd.", h)
        res = cli("ingest", P, "--source", "input", "--replace")
        self.refused(res, 3, "--source must be a file, not a folder: input", h)
        self.assertIn("next step: Pass the file itself.", res.err)
        res = cli("sync", P, "--source", "input")
        self.refused(res, 3, "--source must be a file, not a folder: input", h)
        # R34b: the hint names the v2 way, never the input folders that are gone
        self.assertIn("Pass one file at a time (a file from outside the workspace with --kind KIND), or drop the files "
                      "in 1_sources/<kind>/ and run /sync without --source", res.err)
        self.assertNotIn("input and context folders", res.err)
        res = cli("validate", P, "--override", "input/nofile.json")
        self.refused(res, 3, "--override file not found: input/nofile.json", h)
        self.assertIn("Check the path; it is read relative to the folder you run Sentinel from", res.err)
        self.refused(cli("prototype", P, "--trace"), 3, "/prototype --trace needs --source TRACE.json", h)

    def test_validate_is_invalid_until_the_quality_check_ran(self) -> None:
        res = cli("validate", P)
        self.assertEqual(res.code, 5)
        self.assertEqual(res.json["verdict"], "INVALID")
        self.assertEqual(res.json["findings"], ["Backlog exists without backlog_readiness_audit."])
        section_text = section(WRONG, "The validation or the installation check is not green")
        self.assertIn("verdict: INVALID", section_text)
        self.assertIn("Backlog exists without backlog_readiness_audit.", section_text)
        ok("quality", P)
        self.assertEqual(ok("validate", P).json["verdict"], "VALID")

    def test_workspace_that_only_holds_a_change(self) -> None:
        h = "The workspace only holds a change"
        with workdir():
            stage(["change_request_en.md"])
            ok("init", P)
            ok("ingest", P, "--source", "input/change_request_en.md", "--change")
            res = cli("specs", P)
            self.assertEqual(res.code, 4)
            self.assertIn(f"ALTA_PROV only has changes: there is no project {layout.rel('requirements')} for /specs", res.err)
            self.assertIn("next step: /specs ALTA_PROV --change CHG-001", res.err)
            for name in ("backlog", "quality", "brief", "maturity"):
                self.assertEqual(cli(name, P).code, 4, name)
            self.assertEqual(cli("view", P, "--artifact", "brief").code, 4)
            res = cli("split", P, "--move", "--unit", "X", "--from", "r1", "--to", "r2", "--reason", "r", "--ba", "a", "--tech",
                      "t", "--change", "CHG-001")
            self.refused(res, 4, "/split --move needs a confirmed series; run /split --confirm first", h)

    def test_gaps_top_in_change_only_workspace_points_at_the_change(self) -> None:
        """D-03: /gaps --top in a workspace that only has a change names the change form, not '/ingest first'."""
        self.assertIn("/gaps --top does not apply to the change, which has no round planner; use /next --change", section(THIN, THIN_H))
        with workdir():
            stage(["change_request_en.md"])
            ok("init", P)
            ok("ingest", P, "--source", "input/change_request_en.md", "--change")
            res = cli("gaps", P, "--top", "5")
            self.assertEqual(res.code, 4)
            self.assertIn("--change", res.err)

    def test_status_next_and_health_agree_on_a_stale_story(self) -> None:
        """D-06: with a Stale story /status, /next and /health tell the same story (today /status says CLEAN)."""
        self.assertNotIn("`/status` can show `CLEAN` while `/health` already says `DIRTY`", section(FIRST, S11))
        ok("quality", P)
        ok("story-status", P, "--story", "US-001", "--set", "Stale")
        status = ok("status", P).json  # before /health has recorded the finding
        nxt = ok("next", P).json
        health = ok("health", P).json
        self.assertEqual(health["verdict"], "DIRTY")
        self.assertEqual(health["findings"], ["Backlog contains Stale stories after source changes: US-001."])
        self.assertEqual(nxt["key"], "health")
        self.assertEqual(status["health"], "DIRTY")
        self.assertEqual(status["next_action"]["key"], nxt["key"])

    def test_stale_story_blocks_backlog_after_health_and_clears_with_draft(self) -> None:
        h = "refuse while health is DIRTY"
        ok("quality", P)
        ok("story-status", P, "--story", "US-001", "--set", "Stale")
        self.assertEqual(ok("health", P).json["verdict"], "DIRTY")
        self.assertIn("Backlog contains Stale stories after source changes: US-001.", section(WRONG, h))
        res = cli("backlog", P)
        self.assertEqual(res.code, 4)
        self.assertIn("next step: Run /story-status ALTA_PROV --story US-001 --set Draft, then /backlog.", res.err)
        ok("story-status", P, "--story", "US-001", "--set", "Draft")
        self.assertEqual(ok("health", P).json["verdict"], "CLEAN")

    def test_semantic_change_blocks_until_reviewed(self) -> None:
        h = "refuse while health is DIRTY"
        ok("quality", P)
        sync = ok("sync", P, "--source", "input/minutes_committee_en.md", "--kind", "meetings").json
        chg = sync["event_id"]
        self.assertRegex(chg, r"^EVT-\d{3}$")
        health = ok("health", P).json
        self.assertEqual(health["verdict"], "DIRTY")
        self.assertIn(f"Semantic change may invalidate downstream trace links for {chg}", health["findings"][0])
        res = cli("backlog", P)
        self.assertEqual(res.code, 4)
        self.assertIn(f"Cannot run /backlog while project health is DIRTY: Semantic change {chg} may invalidate downstream "
                      "trace links", res.err)
        self.assertIn("Semantic change EVT-", section(WRONG, h))
        self.assertIn(f"/trace ALTA_PROV --reviewed {chg}", res.err)
        wrong = cli("trace", P, "--reviewed", "CHG-001")
        self.assertEqual(wrong.code, 3)
        self.assertIn(f"/health names {chg}", wrong.err)
        review = ok("trace", P, "--reviewed", chg, "--reason", "Checked with the Product Owner: nothing downstream changes.").json
        self.assertEqual((review["event_id"], review["health"]), (chg, "CLEAN"))
        self.assertGreater(review["reviewed_links"], 0)
        self.assertIn('"health": "CLEAN"', section(WRONG, h))
        self.assertEqual(ok("health", P).json["verdict"], "CLEAN")

    def test_wrong_answer_is_reopened_through_resolve_gaps(self) -> None:
        h = "A wrong answer was applied"
        res = ok("resolve-gaps", P, "--source", "input/reopen_users_en.md").json
        self.assertIn("GAP-USERS", res["open"])
        self.assertEqual(res["gap_counts"]["blocking_open"], 1)
        self.assertIn("reopened_false_premise", section(WRONG, h))
        mat = ok("maturity", P).json
        self.assertEqual((mat["readiness"], mat["blocking_gaps"]), ("BLOCKED", ["GAP-USERS"]))
        nxt = ok("next", P).json
        self.assertEqual(nxt["key"], "resolve_blocking")
        self.assertIn('key `resolve_blocking`', section(WRONG, h))
        gaps = (layout.artifact_path(workspace_path(P), "gaps")).read_text(encoding="utf-8")
        block = gaps.split("### GAP-USERS", 1)[1].split("### GAP-", 1)[0] if "### GAP-USERS" in gaps else gaps
        self.assertIn("OPEN", block.upper())

    def test_replace_reopens_answered_gaps(self) -> None:
        res = ok("ingest", P, "--source", "input/request_alta_en.md", "--replace").json
        self.assertEqual(res["replaced"]["previous_raw_input"], layout.rel("raw_input", name="request_alta_en.md"))
        # IMP-450 (final review M-3): only the answered gaps open again are counted (a gap whose rules are kept stays closed)
        self.assertEqual(res["replaced"]["answered_gaps_reopened"], len(res["replaced"]["gaps_reopened"]))
        self.assertEqual(res["replaced"]["gaps_reopened"], ["GAP-USERS"])
        self.assertTrue(res["replaced"]["saved_answers"])
        self.assertIn('"answered_gaps_reopened"', section(WRONG, "A wrong file was ingested"))

    def test_hand_edit_is_a_warning_only(self) -> None:
        h = "Someone edited a generated file by hand"
        brief = layout.artifact_path(workspace_path(P), "brief")
        brief.write_text(brief.read_text(encoding="utf-8") + "\nhand edit\n", encoding="utf-8")
        health = ok("health", P).json
        self.assertEqual(health["verdict"], "CLEAN")
        self.assertEqual(health["findings"], [])
        self.assertTrue(any(f"Governed artifact edited outside the CLI: {layout.rel('requirements_dir', name='project-brief.md.')}" in w
                            for w in health["warnings"]), health["warnings"])
        self.assertIn(guide_form(f"Governed artifact edited outside the CLI: {layout.rel('requirements_dir', name='project-brief.md.')}"), section(WRONG, h))

    def test_deleted_brief_is_regenerated_by_its_command(self) -> None:
        h = "A file was deleted or is corrupted"
        brief = layout.artifact_path(workspace_path(P), "brief")
        brief.unlink()
        health = ok("health", P).json
        self.assertEqual(health["verdict"], "DIRTY")
        needle = f"REQ-002 points to a path that does not exist: {layout.rel('requirements_dir', name='project-brief.md.')}"
        self.assertIn(needle, health["findings"])
        self.assertIn(guide_form(needle), section(WRONG, h))
        val = cli("validate", P)
        self.assertEqual(val.code, 5)
        self.assertTrue(any("REQ-002 points to missing artifact" in f for f in val.json["findings"]))
        self.assertIn("REQ-002 points to missing artifact", section(WRONG, h))
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        self.assertTrue(brief.is_file())
        self.assertEqual(ok("health", P).json["verdict"], "CLEAN")
        self.assertEqual(ok("next", P).json["command"], "/specs ALTA_PROV")

    def test_broken_or_missing_state_names_the_backup(self) -> None:
        h = "A file was deleted or is corrupted"
        state = workspace_path(P) / layout.rel("state")
        good = state.read_text(encoding="utf-8")
        state.write_text(good + "x", encoding="utf-8")
        res = cli("status", P)
        self.assertEqual(res.code, 3)
        cite = workspace_citation(P, state)
        self.assertIn(f"{cite} is not valid JSON:", res.err)
        self.assertIn(f"The state before the last update is in {workspace_citation(P, layout.artifact_path(workspace_path(P), 'state_backup'))}.", res.err)
        self.assertIn("is not valid JSON", section(WRONG, h))
        state.unlink()
        res = cli("status", P)
        self.assertEqual(res.code, 3)
        self.assertIn("state.json is missing. Sentinel will not rebuild it", res.err)
        self.assertIn("state.json is missing. Sentinel will not rebuild it", section(WRONG, h))
        shutil.copy(layout.artifact_path(workspace_path(P), "state_backup"), state)
        self.assertEqual(ok("status", P).json["project_id"], P)


class TestViewsAndExports(SnapshotWorkspaceCase):
    """Pages 06 and 14: /view, /export (draft and final), file names and the `deliverable` field."""

    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        build_to_backlog()
        ok("quality", P)

    def exports(self) -> Path:
        return layout.artifact_path(workspace_path(P), "exports_dir")

    def test_brief_draft_then_final_refusal(self) -> None:
        res = ok("export", P, "--artifact", "brief", "--format", "md").json
        self.assertEqual((res["deliverable"], res["pending_marks"], res["deferred_marks"]), ("draft", 15, 56))
        text = section(DELIVER, DOWN)
        self.assertIn('"deliverable": "draft"', text)
        self.assertIn('"pending_marks": 15', text)
        self.assertTrue((self.exports() / "project-brief.md").is_file())
        refusal = cli("export", P, "--artifact", "brief", "--final")
        self.assertEqual(refusal.code, 4)
        needle = "/export --final refused: 15 pending marks remain in the brief (56 deferred marks do not block). Close them " \
                 "(or export without --final to get a marked draft)."
        self.assertIn(needle, refusal.err)
        self.assertIn(needle, section(DELIVER, DOWN))

    def test_interview_and_faq_names(self) -> None:
        iv = ok("export", P, "--artifact", "gaps", "--format", "interview").json
        self.assertEqual((iv["deliverable"], iv["pending_marks"]), ("working", 0))
        self.assertTrue((self.exports() / "gaps-interview.md").is_file())
        faq = ok("export", P, "--artifact", "gaps", "--format", "faq").json
        self.assertEqual(faq["deliverable"], "working")
        self.assertTrue((self.exports() / "gaps-faq.md").is_file())
        text = section(DELIVER, DOWN)
        self.assertIn("exports/gaps-faq.md", text)

    def test_prd_mdx_folder(self) -> None:
        ok("export", P, "--artifact", "prd", "--format", "mdx")
        folder = self.exports() / "prd-mdx"
        for name in ("index.mdx", "blocks.json", "README.md"):
            self.assertTrue((folder / name).is_file(), name)
        self.assertIn("`exports/prd-mdx/` (`index.mdx`, `blocks.json`, `README.md`)", section(DELIVER, DOWN))

    def test_context_request_has_to_exist_before_it_is_exported(self) -> None:
        self.assertEqual(cli("export", P, "--artifact", "context-request", "--domain", "design", "--format", "md").code, 4)
        ok("context-request", P, "--domain", "design")
        res = ok("export", P, "--artifact", "context-request", "--domain", "design", "--format", "md").json
        self.assertEqual(res["deliverable"], "final")
        self.assertTrue((self.exports() / "design_context_request.md").is_file())
        self.assertIn("exports/design_context_request.md", section(DELIVER, DOWN))

    def test_export_choices_and_combinations(self) -> None:
        res = cli("export", P, "--artifact", "backlog")
        self.assertEqual(res.code, 2)
        choices = "(choose from 'gaps', 'brief', 'context-request', 'prd', 'borde', 'decisiones', 'release-guide')"
        self.assertIn(choices, res.err)
        self.assertIn(choices, section(DELIVER, DOWN))
        self.assertEqual(cli("export", P, "--artifact", "brief", "--format", "interview").code, 3)
        self.assertEqual(cli("export", P, "--artifact", "gaps", "--format", "mdx").code, 3)
        res = cli("export", P, "--artifact", "context-request", "--format", "md")
        self.assertEqual(res.code, 3)
        self.assertIn("--domain is required when exporting context-request.", res.err)

    def test_views_land_in_views_folder(self) -> None:
        views = layout.artifact_path(workspace_path(P), "views_dir")
        for name in ("prd", "brief", "backlog", "specs", "gaps"):
            res = ok("view", P, "--artifact", name).json
            self.assertEqual(res["artifact"], name)
            self.assertEqual(res["theme"], "neutral")
            self.assertTrue((views / f"{name}.html").is_file(), name)
        self.assertIn(guide_form(f"workspaces/<PROJECT_ID>/{layout.rel('views_dir')}/<artifact>.html"), section(DELIVER, "Build a view"))

    def test_view_is_read_only_deterministic_and_has_no_absolute_paths(self) -> None:
        governed = [layout.artifact_path(workspace_path(P), "prd"), layout.artifact_path(workspace_path(P), "brief")]
        before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in governed]
        ok("view", P, "--artifact", "prd")
        page = layout.artifact_path(workspace_path(P), "views_dir", name="prd.html")
        first = page.read_bytes()
        ok("view", P, "--artifact", "prd")
        self.assertEqual(first, page.read_bytes())
        self.assertEqual(before, [hashlib.sha256(p.read_bytes()).hexdigest() for p in governed])
        self.assertNotIn(str(Path.cwd()).encode(), first)
        self.assertNotIn(str(Path.cwd()).replace("\\", "/").encode(), first)
        text = section(DELIVER, "Artifact views")
        self.assertIn("Two runs over the same workspace produce identical HTML", text)
        self.assertIn("`/view` is read-only", text)

    def test_readiness_view_has_one_card_per_workspace_story_and_wave(self) -> None:
        res = ok("view", P, "--artifact", "readiness").json
        self.assertEqual(res["verdict"], "NOT_READY")
        self.assertEqual(res["items"], 3)
        self.assertIn("One card for the workspace, one per backlog story and one per SLICE-PLAN wave", section(DELIVER, "Readiness"))

    def test_view_refusals(self) -> None:
        res = cli("view", P, "--artifact", "quality")
        self.assertEqual(res.code, 2)
        self.assertIn("invalid choice: 'quality'", res.err)
        self.assertIn("An unknown name, such as `quality`, is refused with exit 2", section(DELIVER, "Artifact views"))
        res = cli("view", P, "--artifact", "borde")
        self.assertEqual(res.code, 3)
        self.assertIn("/view --artifact borde goes with --change CHG-NNN", res.err)
        res = cli("view", P, "--artifact", "release-guide")
        self.assertEqual(res.code, 4)
        self.assertIn(f"Artifact not generated yet for /view: {workspace_citation(P, layout.rel('release_guide'))}", res.err)
        self.assertIn("next step: /next ALTA_PROV", res.err)  # IMP-441 (D-21): the generic step is the bare command
        self.assertIn("Artifact not generated yet for /view", section(DELIVER, "Artifact views"))

    def test_dashboard_covers_every_workspace_of_the_folder(self) -> None:
        res = ok("dashboard").json
        self.assertEqual((res["count"], res["workspaces"], res["language"]), (1, [P], "en"))
        self.assertTrue(Path("dashboard.html").is_file())
        self.assertIn("dashboard.html", section("first_project", "Organizing folders"))


if __name__ == "__main__":
    unittest.main()
