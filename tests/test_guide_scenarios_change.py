"""IMP-439 (H27 inc 9c) task 1, change side: the guide's change scenarios as executable tests.

Each class runs the sequence of its guide pages as written (in a temp folder, JSON memory index) and compares the key fields
and numbers the pages show (counts, verdicts, `/next` keys, ids, exit codes), never paths or bytes. Every comparison is double:
the CLI value is checked against `EXPECT`, and the same value must still be written in the section of the page, so a guide
and a CLI that drift apart fail from either side. `EXPECT` is the single table: a deliberate behaviour change is one line.

The change id always comes from `/ingest`, never a fixed CHG-001. A step that today contradicts the right behaviour (a D-nn
of the inc 9c plan) is written with the behaviour wanted and `@expected_defect("D-nn")`; the guide still documents the limit,
and the task that fixes the defect removes the mark and rewrites the page at once.

Pages: 07 `workflows`, 08 `consolidate`, 09 `releases`, 10 `new_source`, 12 `scenarios_change`, 13 `when_wrong`.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from sentinel.core import layout

sys.path.insert(0, str(Path(__file__).resolve().parent))
from change_inc8b_flow import isolated_flow  # noqa: E402
from guide_paths import expected_defect, page_text  # noqa: E402

from sentinel.cli import main  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "inc9b"
PID = "ALTA_PROV"
LOSING, DECIDED = "5,000,000", "1,000,000"

# fixture -> the short name the pages use under `input/`; F-REQ / F-DES are the placeholders of the cross-read fixtures
CHANGE_INPUT = {
    "change_request_en.md": "change-request.md", "change_scope_en.md": "scope.md",
    "change_baseline_sad_en.md": "sad.md", "change_baseline_manual_en.md": "manual.md",
    "change_baseline_answers_en.md": "baseline-answers.md", "change_answers_en.md": "answers.md",
    "change_harvest_en.md": "harvest.md", "change_prototype_en.html": "prototype.html",
    "change_cross_design_en.md": "cross-design.md", "change_answers_crosses_en.md": "answers-crosses.md",
    "change_cross_contradictions_en.md": "cross-contradictions.md", "change_coherence_en.json": "coherence.json",
    "change_proposals_en.md": "proposals.md", "change_consolidation_en.md": "consolidation.md",
    "series_change_proposal_en.json": "series-proposal.json", "series_change_late_row_en.md": "late-row.md",
    "series_change_late_row_2_en.md": "late-row-2.md", "series_change_r1_closing_check_en.md": "r1-closing-check.md",
    "series_change_r2_closing_check_en.md": "r2-closing-check.md", "series_change_r3_closing_check_en.md": "r3-closing-check.md",
}
PROJECT_SERIES_INPUT = {
    "series_request_en.md": "request.md", "series_answers_en.md": "answers.md", "series_proposal_en.json": "proposal.json",
    "series_r1_closing_check_en.md": "r1-closing-check.md", "series_client_confirms_en.md": "client-confirms-series.md",
}
RETIRE_INPUT = {
    "request_alta_en.md": "request.md", "answers_alta_en.md": "answers.md", "minutes_committee_en.md": "minutes.md",
}
BA = ["--ba", "Ana Ruiz", "--tech", "Platform Team"]


def run_all(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


@dataclass
class Step:
    code: int
    out: str
    err: str

    @property
    def json(self) -> dict:
        return json.loads(self.out)


@dataclass
class Run:
    """The recorded steps of one scripted sequence, in the folder `work` (the current folder while it runs)."""
    work: Path
    steps: dict[str, Step] = field(default_factory=dict)
    facts: dict = field(default_factory=dict)

    def do(self, key: str, *argv: str, code: int | None = 0) -> Step:
        step = Step(*run_all(list(argv)))
        self.steps[key] = step
        if code is not None and step.code != code:
            raise AssertionError(f"{key}: {' '.join(argv)} exited {step.code}, wanted {code}:\n{step.out[-1500:]}\n{step.err[-1500:]}")
        return step

    def __getitem__(self, key: str) -> Step:
        return self.steps[key]


def write_inputs(work: Path, mapping: dict[str, str]) -> Path:
    folder = work / "input"
    folder.mkdir(exist_ok=True)
    for source, name in mapping.items():
        text = (FIX / source).read_text(encoding="utf-8")
        (folder / name).write_text(text.replace("F-REQ", "F-01").replace("F-DES", "F-08"), encoding="utf-8")
    return folder


def snapshot(work: Path, target: Path) -> None:
    shutil.copytree(work, target)


def restore(snap: Path, work: Path) -> None:
    """Put the workspace back as it was at `snap`, at the same path (generated files quote absolute paths)."""
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(snap, work)


def derived_folders(cid: str) -> list[str]:
    """The folders of the derived pieces (PRD, specs, stories, test cases): the project's and, in v2, the change's own."""
    keys = ("specs_dir", "backlog_dir", "quality_dir")
    found = [layout.rel(key) for key in keys] + [layout.rel(key, change=cid) for key in keys]
    found += [str(Path(layout.rel("prd", change=cid)).parent.as_posix())]
    return [f for f in dict.fromkeys(found) if not any(f != o and f.startswith(o + "/") for o in found)]


def files_with(needle: str, *folders: str) -> list[str]:
    """Relative paths, under the workspace (current folder), of the files in `folders` that contain `needle`."""
    base = workspace_path(PID)
    found = []
    for folder in folders:
        for path in sorted((base / folder).rglob("*")):
            if path.is_file() and needle in path.read_text(encoding="utf-8", errors="replace"):
                found.append(path.relative_to(base).as_posix())
    return found


# ---------------------------------------------------------------------------------------------------------------------
# What the pages show. field: (value, page key, heading of the section, text that must be in the section)
# The text is what the page writes for the value; it is checked with assertIn on the section, the value with assertEqual.
# ---------------------------------------------------------------------------------------------------------------------
EXPECT = {
    "open": {
        "change_id_first": ("CHG-001", "workflows", "## 1. Open the change", "CHG-001"),
        "gaps_after_ingest": ({"open": 3, "closed": 0, "blocking_open": 2, "total": 3}, "workflows", "## 1. Open the change",
                              '"gap_counts": { "open": 3, "closed": 0, "blocking_open": 2, "total": 3 }'),
        "round_after_ingest": ("scope", "workflows", "## 1. Open the change", '"round": "scope"'),
        "next_after_ingest": ("scope", "workflows", "## 1. Open the change", '"key": "scope"'),
        "gaps_after_scope": ({"open": 15, "closed": 1, "blocking_open": 1, "total": 16}, "workflows",
                             "## 2. Answer the scope with a border",
                             '"gap_counts": { "open": 15, "closed": 1, "blocking_open": 1, "total": 16 }'),
        "border_after_scope": (6, "workflows", "## 2. Answer the scope with a border", "preserved | rule | Tax ID check"),
        "next_after_scope": ("baseline", "workflows", "## 3. Load what the system already says", "linea_de_base"),
        "baseline_ids": (["F-03", "F-04"], "workflows", "## 5. Cross-read the request", '"linea_de_base": ["F-03", "F-04"]'),
        "gaps_after_baseline_answers": ({"open": 9, "closed": 7, "blocking_open": 1, "total": 16}, "workflows",
                                        "## 3. Load what the system already says", "open 9, closed 7, blocking_open 1, total 16"),
        "closed_by_baseline": (6, "workflows", "## 3. Load what the system already says", "six questions close"),
        "gaps_after_answers": ({"open": 7, "closed": 9, "blocking_open": 0}, "workflows", "## 4. Answer the rest",
                               "closed 9, open 7, blocking_open 0"),
        "next_after_answers": ("crosses", "workflows", "## If something goes wrong", "`crosses`"),
        "harvest_coverage": ({"fact": 1, "inferred": 0, "not_found": 2, "out_of_code": 0, "divergence": 0}, "workflows",
                             "### The existing system: the harvest",
                             '"coverage": { "fact": 1, "inferred": 0, "not_found": 2, "out_of_code": 0, "divergence": 0 }'),
        "harvest_source_id": ("F-07", "workflows", "### The existing system: the harvest", '"source_id": "F-07"'),
        "design_source_id": ("F-08", "workflows", "### The new design and the request itself", '"diseno_nuevo": ["F-08"]'),
        "cross_design_counts": ({"respaldado": 2, "sin_respaldo": 1, "solo_en_diseno": 1, "divergencia": 1}, "workflows",
                                "### The new design and the request itself",
                                '"counts": { "respaldado": 2, "sin_respaldo": 1, "solo_en_diseno": 1, "divergencia": 1 }'),
        "cross_design_gaps": (["GAP-SRD-E040490D", "GAP-SED-9C72B2D6", "GAP-DIS-23156935"], "workflows",
                              "### The new design and the request itself",
                              '"gaps_opened": ["GAP-SRD-E040490D", "GAP-SED-9C72B2D6", "GAP-DIS-23156935"]'),
        "contradiction_gap": ("GAP-CON-214484BC", "workflows", "### The new design and the request itself", "GAP-CON-214484BC"),
        "accepted_surface": ({"zone": "nuevo", "type": "pantalla", "name": "Approval history"}, "workflows",
                             "### The answers to the cross-reads, and the new surfaces",
                             '"name": "Approval history"'),
        "next_after_crosses": ("coherence", "workflows", "### Do the lenses agree?", "(`coherence`)"),
        "coherence_empty_state": ("done", "workflows", "### Do the lenses agree?", '"state": "done"'),
        "next_after_coherence": ("extract_inventory", "workflows", "### Do the lenses agree?", "`extract_inventory`"),
    },
    "extract": {
        "inventory_total": (23, "workflows", "## 6. Extract the request element by element", '"total": 23'),
        "inventory_by_kind": ({"rule": 6, "criterion": 5, "story": 3, "decision": 3, "section": 6}, "workflows",
                              "## 6. Extract the request element by element",
                              '"by_kind": { "rule": 6, "criterion": 5, "story": 3, "decision": 3, "section": 6 }'),
        "proposals_recorded": (23, "workflows", "## 6. Extract the request element by element", "23 proposal(s) recorded"),
        "proposals_flagged": (["Story 3"], "workflows", "## 6. Extract the request element by element", '"flagged": ["Story 3"]'),
        "confirmed_all": (22, "workflows", "## 6. Extract the request element by element", "confirms 22"),
        "held": (["Story 3"], "workflows", "## 6. Extract the request element by element", '"held": ["Story 3"]'),
        "story3_row": ("REQ-EARS-009", "workflows", "## 6. Extract the request element by element", "`REQ-EARS-009` is added"),
        "next_after_extract": ("brief", "workflows", "## 6. Extract the request element by element", "`/next --change` then says `brief`"),
    },
    "consolidate": {
        "pending_marks": (9, "consolidate", "### Compile the brief of the change", '"summary": { "pending": 9, "blocking_open": 0 }'),
        "next_after_brief": ("consolidate", "consolidate", "### Compile the brief of the change", "now says `consolidate`"),
        "final_refused_elements": (["BR-02", "Decision 1", "Decision 3"], "consolidate", "### Apply the decisions to the brief text",
                                   "3 element(s) of CHG-001 not consolidated (BR-02, Decision 1, Decision 3)"),
        "recorded": (["BR-02", "Decision 1", "Decision 3"], "consolidate", "### Apply the decisions to the brief text",
                     '"recorded": ["BR-02", "Decision 1", "Decision 3"]'),
        "next_after_consolidate": ("consolidate_confirm", "consolidate", "### Apply the decisions to the brief text",
                                   "`consolidate_confirm`"),
        "next_before_classing": ("export_final", "consolidate", "## 2. Consolidate the brief", "`export_final`"),
        "deferred_items": (9, "consolidate", "### Class the questions that are left", "In the example there are nine such questions"),
        "verdict_after_ninth": ("READY_WITH_WARNINGS", "consolidate", "### Class the questions that are left",
                                "the ninth makes it `READY_WITH_WARNINGS`"),
        "export_deferred_marks": (9, "consolidate", "### Export the final brief", '"deferred_marks": 9'),
        "next_after_final": ("specs", "consolidate", "### Export the final brief", "goes on to the specs"),
    },
    "derive": {
        "units": (["SPEC-U-001", "SPEC-U-002", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006", "SPEC-U-007"], "consolidate",
                  "## 3. Specs and PRD of the change",
                  '"units": ["SPEC-U-001", "SPEC-U-002", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006", "SPEC-U-007"]'),
        "functionalities": (["FUN-01", "FUN-02", "FUN-03", "FUN-04"], "consolidate", "## 3. Specs and PRD of the change",
                            '"functionalities": ["FUN-01", "FUN-02", "FUN-03", "FUN-04"]'),
        "preserved": (["REQ-EARS-003", "REQ-EARS-008"], "consolidate", "## 3. Specs and PRD of the change",
                      '"preserved": ["REQ-EARS-003", "REQ-EARS-008"]'),
        "stories": (["US-001", "US-002", "US-003", "US-004", "US-005"], "consolidate", "## 4. Stories of the change",
                    '"stories": ["US-001", "US-002", "US-003", "US-004", "US-005"]'),
        "epic": ("EPIC-CHG-001", "consolidate", "## 4. Stories of the change", '"epic": "EPIC-CHG-001"'),
        "test_cases": (["TC-001", "TC-002", "TC-003", "TC-004", "TC-005"], "consolidate", "## 5. Quality of the change stories",
                       '"test_cases": ["TC-001", "TC-002", "TC-003", "TC-004", "TC-005"]'),
        "quality_verdict": ("PARTIAL", "consolidate", "## 5. Quality of the change stories", '"verdict": "PARTIAL"'),
        "next_done": ("close", "consolidate", "## 5. Quality of the change stories", '"key": "close"'),
        "validate_verdict": ("VALID", "consolidate", "## 5. Quality of the change stories", '"verdict": "VALID"'),
        "validate_checks": (["unit_citations", "preserved_pass_to_pass", "rows_have_surfaces", "stories_inside_border"], "consolidate",
                            "## 5. Quality of the change stories",
                            "`unit_citations`, `preserved_pass_to_pass`, `rows_have_surfaces`"),
    },
    "value": {
        "decided": (DECIDED, "consolidate", "### Apply the decisions to the brief text",
                    "1,000,000 against the request's 5,000,000"),
        "losing": (LOSING, "consolidate", "### Apply the decisions to the brief text",
                   "1,000,000 against the request's 5,000,000"),
        "limit_text": ("`/validate --change` then says `INVALID`", "consolidate",
                       "### Apply the decisions to the brief text", "`/validate --change` then says `INVALID`"),
        "statement_rule": ("The statement carries the value that was decided", "workflows",
                           "## 6. Extract the request element by element", "**The statement carries the value that was decided.**"),
    },
}


def section(page_key: str, heading: str) -> str:
    """The text of a page from `heading` to the next heading of the same or a higher level."""
    lines = page_text(page_key).splitlines()
    level = len(heading) - len(heading.lstrip("#"))
    collected: list[str] = []
    inside = False
    fenced = False
    for line in lines:
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("#"):
            if line.startswith(heading) and not inside:
                inside = True
            elif inside and len(line) - len(line.lstrip("#")) <= level:
                break
        if inside:
            collected.append(line)
    if not collected:
        raise AssertionError(f"page {page_key} has no heading {heading!r}")
    return "\n".join(collected)


class ScenarioCase(unittest.TestCase):
    """`check` is the double comparison of the module: CLI value against EXPECT, and the value written in the page."""

    def check(self, scenario: str, name: str, actual) -> None:
        value, page, heading, needle = EXPECT[scenario][name]
        self.assertEqual(actual, value, f"{scenario}.{name}: the CLI says {actual!r}, the guide says {value!r}")
        self.assertIn(needle, section(page, heading), f"{scenario}.{name}: the page `{page}` no longer says {needle!r} under {heading!r}")


# ---------------------------------------------------------------------------------------------------------------------
# The shared change run (pages 07 and 08, in the real order): built once, snapshots taken for the classes that go on from it
# ---------------------------------------------------------------------------------------------------------------------
_TMP: Path | None = None
_CHAIN: Run | None = None


def tmp_root() -> Path:
    global _TMP
    if _TMP is None:
        _TMP = Path(tempfile.mkdtemp(prefix="sentinel_guide_change_"))
    return _TMP


def tearDownModule() -> None:
    global _TMP, _CHAIN, _SERIES, _RETIRE, _PSERIES, _CONTROL
    if _TMP is not None:
        shutil.rmtree(_TMP, ignore_errors=True)
    # the cached runs point into the folder just removed: another module that shares them (tests.test_consistency) rebuilds
    _TMP = _CHAIN = _SERIES = _RETIRE = _PSERIES = _CONTROL = None


def scope_to_inventory(run: Run, work: Path) -> str:
    """Pages 07 steps 1 to 6 up to the inventory (`/init` to `/extract`). Returns the change id read from `/ingest`."""
    inp = write_inputs(work, CHANGE_INPUT)
    f = lambda name: str(inp / name)  # noqa: E731
    run.do("ingest_no_workspace", "ingest", PID, "--source", f("change-request.md"), "--change", code=4)
    run.do("init", "init", PID)
    ingest = run.do("ingest", "ingest", PID, "--source", f("change-request.md"), "--change")
    cid = ingest.json["change_id"]
    c = ["--change", cid]
    run.do("gaps_regen", "gaps", PID, *c)
    run.do("scope", "resolve-gaps", PID, "--source", f("scope.md"), *c)
    run.do("sad", "sources", PID, "--load", f("sad.md"), "--role", "linea_de_base", *c)
    run.do("manual", "sources", PID, "--load", f("manual.md"), "--role", "linea_de_base", *c)
    run.do("baseline_answers", "resolve-gaps", PID, "--source", f("baseline-answers.md"), *c)
    run.do("answers", "resolve-gaps", PID, "--source", f("answers.md"), *c)
    run.do("next_after_answers", "next", PID, *c)
    run.do("harvest", "harvest", PID, "--source", f("harvest.md"), *c)
    run.do("prototype", "sources", PID, "--load", f("prototype.html"), "--role", "diseno_nuevo", *c)
    run.do("status_sources", "status", PID, *c)
    run.do("cross_design", "cross", PID, *c, "--kind", "diseno", "--claims", f("cross-design.md"))
    run.do("answers_crosses_1", "resolve-gaps", PID, "--source", f("answers-crosses.md"), *c)
    run.do("cross_contradictions", "cross", PID, *c, "--kind", "contradicciones", "--claims", f("cross-contradictions.md"))
    run.do("answers_crosses_2", "resolve-gaps", PID, "--source", f("answers-crosses.md"), *c)
    run.do("next_new_surfaces", "next", PID, *c)
    run.do("decline_new", "cross", PID, *c, "--decline-new", "NEW-B2EECD", "--reason", "it is already in the border as Approval inbox")
    run.do("accept_new", "cross", PID, *c, "--accept-new", "NEW-44DEE9", "--type", "pantalla", "--name", "Approval history")
    run.do("next_after_crosses", "next", PID, *c)
    run.do("coherence_view", "self-review", PID, "--crosses", *c)
    run.do("coherence_done", "self-review", PID, "--crosses", *c, "--source", f("coherence.json"))
    run.do("next_after_coherence", "next", PID, *c)
    run.do("inventory", "extract", PID, *c)
    return cid


def inventory_to_final(run: Run, work: Path, cid: str) -> None:
    """From the proposals to the sealed final brief (page 07 step 6, page 08 up to `/export --final`)."""
    inp = work / "input"
    f = lambda name: str(inp / name)  # noqa: E731
    c = ["--change", cid]
    run.do("proposals", "extract", PID, *c, "--proposals", f("proposals.md"))
    run.do("confirm_all", "extract", PID, *c, "--confirm", "all")
    run.do("confirm_item", "extract", PID, *c, "--confirm-item", "Story 3")
    run.do("next_after_extract", "next", PID, *c)
    run.do("brief", "brief", PID, *c)
    run.do("next_after_brief", "next", PID, *c)
    run.do("export_draft", "export", PID, "--artifact", "brief", *c)
    run.facts["draft_text"] = layout.artifact_path(workspace_path(PID), "change_export", change=cid, name="project-brief.md").read_text(encoding="utf-8")
    run.do("final_refused", "export", PID, "--artifact", "brief", *c, "--final", code=4)
    run.do("consolidate", "extract", PID, *c, "--consolidate", f("consolidation.md"))
    run.do("next_after_consolidate", "next", PID, *c)
    for element in ("BR-02", "Decision 1", "Decision 3"):
        run.do(f"confirm_{element}", "extract", PID, *c, "--confirm-replacement", element)
    run.do("next_before_classing", "next", PID, *c)
    run.do("final_refused_verdict", "export", PID, "--artifact", "brief", *c, "--final", code=4)
    deferred = run["final_refused_verdict"].err
    ids = re.findall(r"GAP-[A-Z0-9-]+", deferred.split("Items that hold back the build:")[1].split(".")[0])
    run.facts["deferred_ids"] = list(dict.fromkeys(ids))
    for index, gap in enumerate(run.facts["deferred_ids"]):
        run.do(f"impact_{index}", "gaps", PID, *c, "--id", gap, "--impact", "operativo",
               "--reason", "Purchasing resolves it in the staging review; it does not stop the build")
    run.do("next_before_final", "next", PID, *c)
    run.do("export_final", "export", PID, "--artifact", "brief", *c, "--final")
    run.do("next_after_final", "next", PID, *c)


def derive(run: Run, cid: str, validate_code: int | None = 0) -> None:
    c = ["--change", cid]
    run.do("specs", "specs", PID, *c)
    run.do("backlog", "backlog", PID, *c)
    run.do("quality", "quality", PID, *c)
    run.do("next_done", "next", PID, *c)
    run.do("validate", "validate", PID, *c, code=validate_code)


def chain() -> Run:
    """The change of pages 07 and 08, once per test run. Snapshots: `inventory`, `final`, `done` (under the temp root)."""
    global _CHAIN
    if _CHAIN is not None:
        return _CHAIN
    work = tmp_root() / "work"
    work.mkdir()
    run = Run(work)
    with isolated_flow(work):
        cid = scope_to_inventory(run, work)
        run.facts["cid"] = cid
        snapshot(work, tmp_root() / "snap_inventory")
        inventory_to_final(run, work, cid)
        run.facts["final_text"] = layout.artifact_path(workspace_path(PID), "sealed_change_brief", change=cid).read_text(encoding="utf-8")
        run.facts["working_brief"] = (layout.artifact_path(workspace_path(PID), "brief", change=cid)).read_text(encoding="utf-8")
        snapshot(work, tmp_root() / "snap_final")
        derive(run, cid)
        run.do("export_draft_after_final", "export", PID, "--artifact", "brief", "--change", cid)
        run.do("next_after_draft_export", "next", PID, "--change", cid)
        run.facts["with_losing"] = files_with(LOSING, *derived_folders(cid))
        run.facts["with_decided"] = files_with(DECIDED, *derived_folders(cid))
        snapshot(work, tmp_root() / "snap_done")
    _CHAIN = run
    return run

def stories_to_done(run: Run, prefix: str, stories: list[str], evidence: str) -> None:
    """Move each story through Ready, In Progress, In Review and Done (Done needs the closing-check evidence)."""
    for story in stories:
        for status in ("Ready", "In Progress", "In Review"):
            run.do(f"{prefix}_{story}_{status}", "story-status", PID, "--story", story, "--set", status)
        run.do(f"{prefix}_{story}_Done", "story-status", PID, "--story", story, "--set", "Done", "--evidence", evidence)


_SERIES: Run | None = None


def change_series() -> Run:
    """Page 09 section 8 and 9: the sealed change cut in three releases, r1 to r3 closed, a late row routed and a second one with no open release."""
    global _SERIES
    if _SERIES is not None:
        return _SERIES
    good = chain()
    cid = good.facts["cid"]
    work = tmp_root() / "work"
    restore(tmp_root() / "snap_final", work)
    run = Run(work)
    c = ["--change", cid]
    inp = work / "input"
    f = lambda name: str(inp / name)  # noqa: E731
    with isolated_flow(work):
        run.do("specs_without_series", "specs", PID, *c, "--release", "r1", code=4)
        run.do("assess", "split", PID, "--assess", *c)
        run.do("keep_single", "sources", PID, *c, "--keep-single", "--reason", "the release ships together", code=3)
        run.do("propose", "split", PID, "--propose", "--source", f("series-proposal.json"), *c)
        run.do("confirm", "split", PID, "--confirm", *BA_ARGS, *c)
        run.do("next_after_confirm", "next", PID, *c)
        run.do("guide_view", "view", PID, "--artifact", "release-guide", *c)
        run.do("specs_r1", "specs", PID, *c, "--release", "r1")
        run.do("backlog_r1", "backlog", PID, *c, "--release", "r1")
        run.do("close_without_names", "split", PID, "--close", "r1", *c, code=3)
        stories_to_done(run, "r1", ["US-001", "US-002"], f("r1-closing-check.md"))
        run.do("close_r1", "split", PID, "--close", "r1", "--evidence", f("r1-closing-check.md"), *BA_ARGS, *c)
        run.do("next_after_r1", "next", PID, *c)
        # a late answer adds a requirement on a surface r1 owns
        run.do("late_row", "resolve-gaps", PID, "--source", f("late-row.md"), *c)
        run.do("late_brief", "brief", PID, *c)
        run.do("late_final", "export", PID, "--artifact", "brief", *c, "--final")
        run.do("late_specs", "specs", PID, *c)
        run.do("next_closed_units", "next", PID, *c)
        run.do("status_closed_units", "status", PID, *c)
        run.do("move_late", "split", PID, *c, "--move", "--unit", "SPEC-U-008", "--from", "r1", "--to", "r2",
               "--reason", "the late row belongs to the approval, which r1 already delivered", *BA_ARGS)
        run.do("next_after_move", "next", PID, *c)
        run.do("move_again", "split", PID, "--move", *c, "--unit", "SPEC-U-008", "--from", "r2", "--to", "r3", "--reason", "x",
               "--ba", "a", "--tech", "t", code=4)
        run.do("specs_r2", "specs", PID, *c, "--release", "r2")
        run.do("backlog_r2", "backlog", PID, *c, "--release", "r2")
        stories_to_done(run, "r2", ["US-003", "US-004"], f("r2-closing-check.md"))
        run.do("close_r2", "split", PID, "--close", "r2", "--evidence", f("r2-closing-check.md"), *BA_ARGS, *c)
        run.do("specs_r3", "specs", PID, *c, "--release", "r3")
        run.do("backlog_r3", "backlog", PID, *c, "--release", "r3")
        stories_to_done(run, "r3", ["US-005", "US-006"], f("r3-closing-check.md"))
        run.do("close_r3", "split", PID, "--close", "r3", "--evidence", f("r3-closing-check.md"), *BA_ARGS, *c)
        run.do("specs_r3_again", "specs", PID, *c, "--release", "r3", code=3)
        run.do("next_all_closed", "next", PID, *c)
        # every release is closed and another unit lands on r3
        run.do("late_row_2", "resolve-gaps", PID, "--source", f("late-row-2.md"), *c)
        run.do("late2_brief", "brief", PID, *c)
        run.do("late2_final", "export", PID, "--artifact", "brief", *c, "--final")
        run.do("late2_specs", "specs", PID, *c)
        run.do("next_no_open_release", "next", PID, *c)
        run.do("validate_no_open_release", "validate", PID, *c, code=None)
        snapshot(work, tmp_root() / "snap_series_end")  # checkpoint for tests.test_consistency
    _SERIES = run
    return run


BA_ARGS = ["--ba", "Ana Ruiz", "--tech", "Platform Team"]

_RETIRE: Run | None = None


def retire_and_stale() -> Run:
    """Pages 10 (retire a source, a Stale story) and 13 (a wrong file was ingested): `/sync`, `/sources --retire`, `/health`."""
    global _RETIRE
    if _RETIRE is not None:
        return _RETIRE
    work = tmp_root() / "retire"
    work.mkdir()
    run = Run(work)
    inp = write_inputs(work, RETIRE_INPUT)
    f = lambda name: str(inp / name)  # noqa: E731
    with isolated_flow(work):
        run.do("init", "init", PID)
        run.do("ingest", "ingest", PID, "--source", f("request.md"))
        run.do("answers", "resolve-gaps", PID, "--source", f("answers.md"))
        run.do("brief", "brief", PID, "--profile", "UI", "--genesis", "greenfield")
        run.do("specs", "specs", PID)
        run.do("backlog", "backlog", PID)
        run.do("health_before", "health", PID)
        sync = run.do("sync", "sync", PID, "--source", f("minutes.md"), "--kind", "meetings")
        source, change = sync.json["source_id"], sync.json["event_id"]
        run.facts.update(source=source, change=change)
        run.do("health_after_sync", "health", PID)
        run.do("retire", "sources", PID, "--id", source, "--retire", "--reason", "wrong file, loaded by mistake")
        run.do("review", "trace", PID, "--reviewed", change, "--reason", "Minutes loaded by mistake and retired; nothing downstream changes.")
        run.do("health_after_retire", "health", PID)
        run.do("status_after_retire", "status", PID)
        run.do("backlog_after_retire", "backlog", PID, code=None)
        run.do("reindex_after_retire", "reindex", PID)
        run.do("health_after_reindex", "health", PID)
        run.do("current", "sources", PID, "--id", source, "--current")
        run.do("reindex_after_current", "reindex", PID)
        run.do("health_after_current", "health", PID)
        run.do("backlog_after_current", "backlog", PID)
        # a Stale story
        run.do("stale", "story-status", PID, "--story", "US-001", "--set", "Stale")
        run.do("status_after_stale", "status", PID)
        run.do("backlog_after_stale", "backlog", PID, code=None)
        run.do("health_after_stale", "health", PID)
        run.do("status_after_health", "status", PID)
        run.do("next_after_health", "next", PID)
        run.do("backlog_refused", "backlog", PID, code=None)
        run.do("draft", "story-status", PID, "--story", "US-001", "--set", "Draft")
        run.do("health_after_draft", "health", PID)
        run.do("backlog_after_draft", "backlog", PID)
    _RETIRE = run
    return run


_PSERIES: Run | None = None


def project_series() -> Run:
    """Page 09 steps 1 to 7 and scenario 5 of page 12: a project cut in releases, r1 closed, scope moved, the client confirms."""
    global _PSERIES
    if _PSERIES is not None:
        return _PSERIES
    work = tmp_root() / "pseries"
    work.mkdir()
    run = Run(work)
    inp = write_inputs(work, PROJECT_SERIES_INPUT)
    f = lambda name: str(inp / name)  # noqa: E731
    with isolated_flow(work):
        run.do("init", "init", PID)
        run.do("ingest", "ingest", PID, "--source", f("request.md"))
        run.do("answers", "resolve-gaps", PID, "--source", f("answers.md"))
        run.do("assess_without_brief", "split", PID, "--assess", code=4)
        run.do("brief", "brief", PID, "--profile", "UI", "--genesis", "greenfield")
        run.do("assess", "split", PID, "--assess")
        run.do("propose", "split", PID, "--propose", "--source", f("proposal.json"))
        run.do("confirm", "split", PID, "--confirm", *BA_ARGS)
        run.do("specs_r1", "specs", PID, "--release", "r1")
        run.do("backlog_r1", "backlog", PID, "--release", "r1")
        run.do("next_r1", "next", PID, "--release", "r1")
        run.do("close_r1_before_done", "split", PID, "--close", "r1", "--evidence", f("r1-closing-check.md"), *BA_ARGS, code=4)
        for status in ("Ready", "In Progress", "In Review"):
            run.do(f"US-001_{status}", "story-status", PID, "--release", "r1", "--story", "US-001", "--set", status)
        run.do("US-001_Done", "story-status", PID, "--release", "r1", "--story", "US-001", "--set", "Done",
               "--evidence", f("r1-closing-check.md"))
        run.do("close_r1", "split", PID, "--close", "r1", "--evidence", f("r1-closing-check.md"), *BA_ARGS)
        run.do("next_r2", "next", PID, "--release", "r2")
        run.do("move", "split", PID, "--move", "--unit", "C-03", "--from", "r3", "--to", "r2",
               "--reason", "the client asked for payment setup together with approval", *BA_ARGS)
        run.do("move_back", "split", PID, "--move", "--unit", "C-03", "--from", "r2", "--to", "r3", "--reason", "changed our mind",
               *BA_ARGS, code=3)
        run.do("client_confirms", "resolve-gaps", PID, "--source", f("client-confirms-series.md"))
        run.do("move_with_criterion", "split", PID, "--move", "--unit", "C-03", "--from", "r2", "--to", "r3",
               "--reason", "payment setup waits for the treasury contract", "--criterion", "C1", *BA_ARGS, code=None)
        run.do("unknown_release", "specs", PID, "--release", "r9", code=3)
        snapshot(work, tmp_root() / "snap_pseries_end")  # checkpoint for tests.test_consistency
    _PSERIES = run
    return run

_CONTROL: Run | None = None


def control() -> Run:
    """The same change with the OLD proposal wording: the statement of BR-02 keeps the request's value (5,000,000)."""
    global _CONTROL
    if _CONTROL is not None:
        return _CONTROL
    good = chain()
    work = tmp_root() / "work"
    restore(tmp_root() / "snap_inventory", work)
    proposals = work / "input" / "proposals.md"
    text = proposals.read_text(encoding="utf-8")
    old = text.replace(f"is above {DECIDED}, the system shall require approval", f"is above {LOSING}, the system shall require approval")
    assert old != text, "the proposals fixture no longer carries the decided value in the statement of BR-02"
    proposals.write_text(old, encoding="utf-8")
    run = Run(work)
    cid = good.facts["cid"]
    with isolated_flow(work):
        inventory_to_final(run, work, cid)
        derive(run, cid, validate_code=None)
        run.facts["with_losing"] = files_with(LOSING, *derived_folders(cid))
        run.facts["with_decided"] = files_with(DECIDED, *derived_folders(cid))
        run.facts["final_text"] = layout.artifact_path(workspace_path(PID), "sealed_change_brief", change=cid).read_text(encoding="utf-8")
    _CONTROL = run
    return run


def subset(mapping: dict, *keys: str) -> dict:
    return {key: mapping[key] for key in keys}


class TestChangeChain(ScenarioCase):
    """Pages 07 and 08: one change from `/ingest --change` to the sealed final brief, the specs, the stories and `/validate`."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.run_ = chain()
        cls.cid = cls.run_.facts["cid"]

    def step(self, key: str) -> Step:
        return self.run_[key]

    # -- page 07: open the change -------------------------------------------------------------------------------------
    def test_open_the_change(self) -> None:
        ingest = self.step("ingest").json
        self.assertEqual(self.step("ingest_no_workspace").code, 4)
        self.assertIn("Run /init ALTA_PROV first", self.step("ingest_no_workspace").err)
        self.check("open", "change_id_first", ingest["change_id"])
        self.check("open", "gaps_after_ingest", subset(ingest["gap_counts"], "open", "closed", "blocking_open", "total"))
        self.check("open", "round_after_ingest", ingest["round"])
        self.check("open", "next_after_ingest", ingest["next_step"]["key"])
        self.assertEqual(self.step("gaps_regen").json["gap_counts"], ingest["gap_counts"])

    def test_scope_border_and_baseline(self) -> None:
        scope = self.step("scope").json
        self.check("open", "gaps_after_scope", subset(scope["gap_counts"], "open", "closed", "blocking_open", "total"))
        self.check("open", "border_after_scope", len(scope["border"]))
        self.assertEqual(scope["closed"], ["GAP-SCOPE"])
        self.assertEqual(scope["open"], ["GAP-OBJECTIVE", "GAP-PRODUCT-ASIS-TOBE"])
        self.check("open", "next_after_scope", scope["next_step"]["key"])
        self.assertEqual([self.step("sad").json["source_id"], self.step("manual").json["source_id"]], ["F-03", "F-04"])
        baseline = self.step("baseline_answers").json
        self.check("open", "gaps_after_baseline_answers", subset(baseline["gap_counts"], "open", "closed", "blocking_open", "total"))
        self.check("open", "closed_by_baseline", len(baseline["closed"]))
        self.assertEqual(baseline["next_step"]["key"], "lenses")

    def test_rest_of_the_answers_and_the_next_step(self) -> None:
        answers = self.step("answers").json
        self.check("open", "gaps_after_answers", subset(answers["gap_counts"], "open", "closed", "blocking_open"))
        self.check("open", "next_after_answers", self.step("next_after_answers").json["key"])

    def test_cross_reads_and_new_surfaces(self) -> None:
        harvest = self.step("harvest").json
        self.check("open", "harvest_coverage", harvest["coverage"])
        self.check("open", "harvest_source_id", harvest["source_id"])
        self.check("open", "baseline_ids", self.step("status_sources").json["sources"]["by_role"]["linea_de_base"])
        self.check("open", "design_source_id", self.step("prototype").json["source_id"])
        design = self.step("cross_design").json
        self.check("open", "cross_design_counts", design["counts"])
        self.check("open", "cross_design_gaps", design["gaps_opened"])
        self.check("open", "contradiction_gap", self.step("cross_contradictions").json["gaps_opened"][0])
        self.assertEqual(self.step("answers_crosses_2").json["closed"], ["GAP-DIS-23156935", "GAP-CON-214484BC"])
        self.assertEqual(self.step("next_new_surfaces").json["key"], "cross_new_surfaces")
        self.assertIn("`cross_new_surfaces`", page_text("workflows"))
        self.assertEqual(self.step("decline_new").json["action"], "decline_new")
        accepted = self.step("accept_new").json
        self.check("open", "accepted_surface", subset(accepted["surface"], "zone", "type", "name"))
        self.check("open", "next_after_crosses", self.step("next_after_crosses").json["key"])

    def test_coherence_and_inventory(self) -> None:
        self.assertEqual(self.step("coherence_view").json["state"], "missing")
        self.check("open", "coherence_empty_state", self.step("coherence_done").json["state"])
        self.check("open", "next_after_coherence", self.step("next_after_coherence").json["key"])

    def test_extraction(self) -> None:
        inventory = self.step("inventory").json
        self.check("extract", "inventory_total", inventory["total"])
        self.check("extract", "inventory_by_kind", inventory["by_kind"])
        proposals = self.step("proposals").json
        self.check("extract", "proposals_recorded", len(proposals["recorded"]))
        self.assertEqual(proposals["rejected"], {})
        self.check("extract", "proposals_flagged", proposals["flagged"])
        confirmed = self.step("confirm_all").json
        self.check("extract", "confirmed_all", len(confirmed["confirmed"]))
        self.check("extract", "held", confirmed["held"])
        self.check("extract", "story3_row", self.step("confirm_item").json["rows_added"][0])
        self.check("extract", "next_after_extract", self.step("next_after_extract").json["key"])

    # -- page 08: consolidate and deliver -----------------------------------------------------------------------------
    def test_brief_and_working_draft(self) -> None:
        self.check("consolidate", "pending_marks", self.step("brief").json["summary"]["pending"])
        self.assertEqual(self.step("brief").json["summary"]["blocking_open"], 0)
        self.check("consolidate", "next_after_brief", self.step("next_after_brief").json["key"])
        draft = self.step("export_draft").json
        self.assertEqual(draft["artifact"], "brief")
        self.assertRegex(self.run_.facts["draft_text"], r"> \*\*Status:\*\* draft .*\*\*Verdict:\*\* NOT_READY")
        self.assertIn("`Status: final`", page_text("consolidate"))

    def test_final_is_refused_until_consolidated(self) -> None:
        refused = self.step("final_refused")
        self.assertEqual(refused.code, 4)
        match = re.search(r"\d+ element\(s\) of (CHG-\d+) not consolidated \(([^)]*)\)", refused.err)
        self.assertIsNotNone(match, refused.err)
        self.assertEqual(match.group(1), self.cid)
        self.check("consolidate", "final_refused_elements", match.group(2).split(", "))
        self.assertIn("next step: /extract ALTA_PROV --change", refused.err)
        self.check("consolidate", "recorded", self.step("consolidate").json["recorded"])
        self.check("consolidate", "next_after_consolidate", self.step("next_after_consolidate").json["key"])
        for element in ("BR-02", "Decision 1", "Decision 3"):
            self.assertIn(f"replacement of {element} confirmed", self.step(f"confirm_{element}").json["message"])
        self.check("consolidate", "next_before_classing", self.step("next_before_classing").json["key"])

    def test_final_is_refused_until_the_questions_are_classed(self) -> None:
        refused = self.step("final_refused_verdict")
        self.assertEqual(refused.code, 4)
        self.assertIn(f"the verdict of {self.cid} is NOT_READY (9 deferred item(s) hold back the build", refused.err)
        self.assertIn("the verdict of CHG-001 is NOT_READY (9 deferred item(s) hold back the build", page_text("consolidate"))
        ids = self.run_.facts["deferred_ids"]
        self.check("consolidate", "deferred_items", len(ids))
        verdicts = [self.step(f"impact_{i}").json["verdict"]["verdict"] for i in range(len(ids))]
        self.assertEqual(verdicts[:8], ["NOT_READY"] * 8)
        self.check("consolidate", "verdict_after_ninth", verdicts[8])
        self.assertIn("The first eight leave the verdict `NOT_READY`", page_text("consolidate"))

    def test_final_export(self) -> None:
        final = self.step("export_final").json
        self.check("consolidate", "export_deferred_marks", final["deferred_marks"])
        self.assertEqual((final["deliverable"], final["pending_marks"]), ("final", 0))
        self.check("consolidate", "next_after_final", self.step("next_after_final").json["key"])
        text = self.run_.facts["final_text"]
        self.assertRegex(text, r"> \*\*Status:\*\* final .*\*\*Verdict:\*\* READY_WITH_WARNINGS")
        self.assertIn(f"above {DECIDED}", text)
        self.assertNotIn(LOSING, text)
        working = self.run_.facts["working_brief"]
        self.assertIn(LOSING, working, "the working brief keeps the words of the request (page 08)")
        self.assertIn("so `Decision 1` still reads 5,000,000 there", page_text("consolidate"))

    def test_draft_after_final_goes_to_its_own_file(self) -> None:
        draft = self.step("export_draft_after_final").json
        self.assertTrue(draft["path"].endswith(layout.rel("change_export", change=self.cid, name="project-brief-draft.md")), draft["path"])
        self.assertEqual(draft["deliverable"], "draft")
        self.assertIn("exports/project-brief-draft.md", page_text("consolidate"))
        self.assertEqual(self.step("next_after_draft_export").json["key"], "close")

    def test_specs_stories_quality_validate(self) -> None:
        specs = self.step("specs").json
        self.check("derive", "units", specs["units"])
        self.check("derive", "functionalities", specs["functionalities"])
        self.check("derive", "preserved", specs["preserved"])
        backlog = self.step("backlog").json
        self.check("derive", "stories", backlog["stories"])
        self.check("derive", "epic", backlog["epic"])
        quality = self.step("quality").json
        self.check("derive", "test_cases", quality["test_cases"])
        self.check("derive", "quality_verdict", quality["verdict"])
        self.check("derive", "next_done", self.step("next_done").json["key"])
        validate = self.step("validate").json
        self.check("derive", "validate_verdict", validate["verdict"])
        self.check("derive", "validate_checks", [item["id"] for item in validate["checks"]])
        self.assertTrue(all(item["status"] == "PASS" for item in validate["checks"]))

    def test_the_change_id_is_read_not_fixed(self) -> None:
        for key in ("scope", "answers", "cross_design", "inventory", "brief", "specs", "validate"):
            self.assertEqual(self.step(key).json["change_id"], self.cid, key)


class TestConsolidationValue(ScenarioCase):
    """Pages 07 step 6, 08 and 12: the decided value (1,000,000) against the loser (5,000,000) in every derived piece.

    The fixture of the guide writes the statement of BR-02 with the decided value: that case is green. The control case writes
    it the old way (the request's 5,000,000): the specs, the stories and the test cases then carry the loser while the brief is
    consolidated, and `/validate --change` must say so (D-01, owner decision: INVALID, naming where the value remains).
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.good = chain()
        cls.old = control()

    def test_values_are_the_ones_the_pages_write(self) -> None:
        self.check("value", "decided", DECIDED)
        self.check("value", "losing", LOSING)

    def test_corrected_fixture_has_no_loser_in_anything_derived(self) -> None:
        self.assertEqual(self.good.facts["with_losing"], [])
        decided = self.good.facts["with_decided"]
        for expected in (layout.rel("prd", change="CHG-001"), layout.rel("specs", change="CHG-001"), layout.rel("backlog_item", change="CHG-001", name="US-003"), layout.rel("test_case", change="CHG-001", name="TC-003")):
            self.assertIn(expected, decided)
        self.assertEqual(self.good["validate"].code, 0)
        self.assertEqual(self.good["validate"].json["verdict"], "VALID")

    def test_the_old_wording_carries_the_loser_into_the_derived_files(self) -> None:
        """Control: the defect's shape. The final brief says 1,000,000; the specs, the story and the test case say 5,000,000."""
        losing = self.old.facts["with_losing"]
        for expected in (layout.rel("prd", change="CHG-001"), layout.rel("specs", change="CHG-001"), layout.rel("backlog_item", change="CHG-001", name="US-003"), layout.rel("test_case", change="CHG-001", name="TC-003")):
            self.assertIn(expected, losing)
        self.assertIn(f"above {DECIDED}", self.old.facts["final_text"])
        self.assertNotIn(LOSING, self.old.facts["final_text"])

    def test_validate_is_invalid_and_names_where_the_overruled_value_remains(self) -> None:
        """Owner decision: `/validate --change` fails while a unit, story or test case carries the overruled value."""
        validate = self.old["validate"]
        self.assertEqual(validate.code, 5, "an INVALID verdict exits 5")
        self.assertEqual(validate.json["verdict"], "INVALID")
        findings = json.dumps(validate.json["findings"])
        self.assertIn(LOSING, findings)
        self.assertTrue("US-003" in findings or "TC-003" in findings, findings)

    def test_next_does_not_send_an_invalid_change_back_to_validate(self) -> None:
        """/next names the finding's own next step (propose the element again), not /validate again (circular)."""
        step = self.old["next_done"].json
        self.assertEqual(step["key"], "validate")
        self.assertTrue(step["command"].startswith("/extract "), step)
        self.assertIn("--proposals", step["command"])
        self.assertIn("propose BR-02, Decision 1 again", step["text"])
        self.assertEqual(self.good["next_done"].json["key"], "close")

    def test_the_pages_document_what_validate_does_and_its_limit(self) -> None:
        self.check("value", "limit_text", "`/validate --change` then says `INVALID`")
        self.check("value", "statement_rule", "The statement carries the value that was decided")
        self.assertIn("The value has to be right everywhere, not only in the brief.", page_text("scenarios_change"))
        self.assertIn("A paraphrase with no number", section("consolidate", "### Apply the decisions to the brief text"))


# ---------------------------------------------------------------------------------------------------------------------
# Series (page 09, scenario 5 of page 12) and retire / Stale (pages 10 and 13)
# ---------------------------------------------------------------------------------------------------------------------
SERIES_ASK = "## 1. Ask whether to split"
SERIES_PROPOSE = "## 2. Propose the releases"
SERIES_CONFIRM = "## 3. Confirm it"
SERIES_CLOSE = "## 6. Close a release"
SERIES_MOVE = "## 7. Move scope between releases"
SERIES_CHANGE = "## 8. Split a change"
SERIES_LATE = "## 9. A new unit lands on a closed release"
EXPECT["series_change"] = {
    "assessment": ("no_split", "releases", SERIES_ASK, "answers `no_split`"),
    "keep_single_refusal": ("CHG-001 has no escalation warnings to decide on", "releases", SERIES_ASK,
                            "CHG-001 has no escalation warnings to decide on"),
    "preview_valid": ({"valid": True, "codes": [], "findings": []}, "releases", SERIES_PROPOSE, '"partition_preview": {"valid": true, "codes": [], "findings": []}'),
    "waves": ({"0": ["r1"], "1": ["r2"], "2": ["r3"]}, "releases", SERIES_CONFIRM, '"waves": {"0": ["r1"], "1": ["r2"], "2": ["r3"]}'),
    "client_gap": ("GAP-SPLIT-CLIENT", "releases", SERIES_CONFIRM, '"client_confirmation_gap": "GAP-SPLIT-CLIENT"'),
    "r1_units": (["SPEC-U-001", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006"], "releases", "## 4. Work one release at a time",
                 '"units": ["SPEC-U-001", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006"]'),
    "r1_functionalities": (["FUN-03", "FUN-04"], "releases", "## 4. Work one release at a time", '"functionalities": ["FUN-03", "FUN-04"]'),
    "names_required": ("--ba NAME and --tech NAME are both required", "releases", SERIES_CLOSE,
                       "`/split --close records who closes: --ba NAME and --tech NAME are both required` (exit 3)"),
    "unblocked_r2": (["r2"], "releases", SERIES_CLOSE, '"unblocked": ["r2"]'),
    "closed_units_key": ("series_closed_units", "releases", SERIES_LATE, '"key": "series_closed_units"'),
    "closed_units_command": (
        "/split ALTA_PROV --change CHG-001 --move --unit SPEC-U-008 --from r1 --to r2 --reason TEXT --ba NAME --tech NAME",
        "releases", SERIES_LATE,
        "/split ALTA_PROV --change CHG-001 --move --unit SPEC-U-008 --from r1 --to r2 --reason TEXT --ba NAME --tech NAME"),
    "move_releases_changed": (["r2"], "releases", SERIES_LATE, "`releases_changed` says r2"),
    "already_routed": ("SPEC-U-008 was already routed to r2", "releases", SERIES_LATE, "`SPEC-U-008 was already routed to r2`"),
    "all_closed_next": ("quality", "releases", SERIES_CHANGE, "`/quality ALTA_PROV --change CHG-001`"),
    "no_open_release_finding": (
        "SPEC-U-009 lands on r3, which is closed: propose a new release with /split ALTA_PROV --change CHG-001 --propose",
        "releases", SERIES_LATE,
        "SPEC-U-009 lands on r3, which is closed: propose a new release with /split ALTA_PROV --change CHG-001 --propose"),
}
EXPECT["series_project"] = {
    "cannot_decide": ("cannot_decide", "releases", SERIES_ASK, '"recommendation": "cannot_decide"'),
    "lit": (["S3", "N1"], "releases", SERIES_ASK, '"S3",\n    "N1"'),
    "scope_coverage": ({"covered": 3, "total": 3}, "releases", SERIES_CONFIRM, '"scope_6_1": {"covered": 3, "total": 3}'),
    "not_done_refusal": ("r1 cannot close: stories not Done: US-001", "releases", SERIES_CLOSE,
                         "sentinel error: r1 cannot close: stories not Done: US-001 (/story-status --release r1)"),
    "closed_stories": (["US-001"], "releases", SERIES_CLOSE, '"stories": ["US-001"]'),
    "move_releases_changed": (["r1", "r2", "r3"], "releases", SERIES_MOVE, '"releases_changed": ["r1", "r2", "r3"]'),
    "stale_closed_excluded": ([], "releases", SERIES_MOVE, '"stale_derivations": []'),
    "round_trip": ("GAP-SPLIT-CRITERION is open", "releases", SERIES_MOVE, "GAP-SPLIT-CRITERION is open"),
    "client_closed": (["GAP-SPLIT-CLIENT"], "releases", SERIES_CONFIRM, 'The result lists `GAP-SPLIT-CLIENT` under `"closed"`'),
    "unknown_release": ("r9 is not a release of the confirmed series", "scenarios_change", "## Scenario 5: Splitting a release into r1, r2 and r3",
                        "r9"),
}


class TestSeries(ScenarioCase):
    """Page 09 and scenario 5 of page 12: assess, propose, confirm, derive, close and move, for a project and for a change.

    Q3 (answering `GAP-SPLIT-CLIENT` does not hold the next `--move`; `stale_derivations` never lists a closed release) and Q4
    (with every release closed, a unit that lands late makes `/next --change` ask for `/split --propose`) are the owner's
    decisions; the pages show the behaviour and `test_the_pages_show_q3_and_q4` checks it.
    """

    @classmethod
    def setUpClass(cls) -> None:
        chain()
        cls.change = change_series()
        cls.project = project_series()

    # -- a change in releases -----------------------------------------------------------------------------------------
    def test_change_assess_propose_confirm(self) -> None:
        c = self.change
        self.assertEqual(c["specs_without_series"].code, 4)
        self.assertIn("this needs a confirmed release series; run /split --confirm first", c["specs_without_series"].err)
        self.check("series_change", "assessment", c["assess"].json["recommendation"])
        self.assertEqual((c["assess"].json["lit"], c["assess"].json["undetermined"]), (["N1"], ["S2"]))
        self.assertEqual(c["keep_single"].code, 3)
        self.assertIn(EXPECT["series_change"]["keep_single_refusal"][0], c["keep_single"].err)
        self.check("series_change", "keep_single_refusal", c["keep_single"].err.split("sentinel error: ")[1].split("\n")[0].strip())
        propose = c["propose"].json
        self.assertEqual((propose["status"], propose["assessment"]), ("proposal", "no_split"))
        self.check("series_change", "preview_valid", propose["partition_preview"])
        self.assertEqual([r["id"] for r in propose["releases"]], ["r1", "r2", "r3"])
        confirm = c["confirm"].json
        self.assertEqual(confirm["status"], "confirmed")
        self.check("series_change", "waves", confirm["waves"])
        self.check("series_change", "client_gap", confirm["client_confirmation_gap"])
        self.assertEqual(subset(confirm["coverage"], "scope_6_1", "build_items"),
                         {"scope_6_1": {"covered": 5, "total": 5}, "build_items": {"covered": 5, "total": 5}})
        self.assertIn("has five surfaces and was cut in three", section("releases", SERIES_CHANGE))

    def test_change_derives_one_release_at_a_time(self) -> None:
        c = self.change
        nxt = c["next_after_confirm"].json
        self.assertEqual(nxt["key"], "specs")
        self.assertIn("--release r1", nxt["command"])
        r1 = c["specs_r1"].json
        self.assertEqual(r1["status"], "derived")
        self.check("series_change", "r1_units", r1["units"])
        self.check("series_change", "r1_functionalities", r1["functionalities"])
        self.assertEqual(c["guide_view"].code, 0)

    def test_change_close_and_unblock(self) -> None:
        c = self.change
        self.assertEqual(c["close_without_names"].code, 3)
        self.check("series_change", "names_required", c["close_without_names"].err.split("sentinel error: /split --close records who closes: ")[1].split("\n")[0].strip())
        closed = c["close_r1"].json
        self.assertEqual((closed["status"], closed["release"] if "release" in closed else "r1"), ("closed", "r1"))
        self.assertEqual(closed["closed"]["stories"], ["US-001", "US-002"])
        self.check("series_change", "unblocked_r2", closed["unblocked"])
        self.assertEqual(c["next_after_r1"].json["command"], f"/specs ALTA_PROV --change {chain().facts['cid']} --release r2")

    def test_change_late_unit_is_routed_to_the_open_release(self) -> None:
        c = self.change
        nxt = c["next_closed_units"].json
        self.check("series_change", "closed_units_key", nxt["key"])
        self.check("series_change", "closed_units_command", nxt["command"])
        self.assertIn("SPEC-U-008 (r1)", nxt["text"])
        self.assertIn("series_closed_units", json.dumps(c["status_closed_units"].json))
        moved = c["move_late"].json
        self.check("series_change", "move_releases_changed", moved["releases_changed"])
        self.assertEqual(moved["stale_derivations"], [])
        self.assertEqual(c["next_after_move"].json["command"], f"/specs ALTA_PROV --change {chain().facts['cid']} --release r2")
        self.assertEqual(c["move_again"].code, 4)
        self.check("series_change", "already_routed", c["move_again"].err.split("sentinel error: ")[1].split(" (")[0])
        self.assertEqual(c["specs_r2"].json["units"], ["SPEC-U-002", "SPEC-U-008"])

    def test_change_all_closed_goes_on_with_quality(self) -> None:
        c = self.change
        self.assertEqual(c["specs_r3_again"].code, 3)
        self.assertIn("r3 is already closed in the series of CHG-001: it is not derived again", c["specs_r3_again"].err)
        self.assertEqual(c["close_r3"].json["unblocked"], [])
        self.check("series_change", "all_closed_next", c["next_all_closed"].json["key"])

    def test_change_without_an_open_release_validate_names_the_unit(self) -> None:
        """Green today, and the text the guide shows (page 09, step 9): `/validate --change` fails `release_series`."""
        validate = self.change["validate_no_open_release"]
        self.assertEqual(validate.code, 5)
        self.assertEqual(validate.json["verdict"], "INVALID")
        finding = validate.json["findings"][0]
        self.check("series_change", "no_open_release_finding", finding.split(" Next step:")[0])
        self.assertIn("release_series", json.dumps(validate.json))

    def test_change_without_an_open_release_next_asks_for_split_propose(self) -> None:
        """Q4: every release closed and a unit lands late: `/next --change` says `series_closed_units` with `/split --propose`."""
        nxt = self.change["next_no_open_release"].json
        self.assertEqual(nxt["key"], "series_closed_units")
        self.assertIn("SPEC-U-009", nxt["text"])
        self.assertTrue(nxt["command"].startswith(f"/split ALTA_PROV --change {chain().facts['cid']} --propose"), nxt["command"])

    def test_the_page_shows_next_asking_for_split_propose(self) -> None:
        nxt = self.change["next_no_open_release"].json
        late = section("releases", SERIES_LATE)
        self.assertIn(f'"title": "{nxt["title"]}"', late)
        self.assertIn(f'"command": "{nxt["command"]}"', late)
        self.assertNotIn("still says to check the quality", late)

    # -- a project in releases ----------------------------------------------------------------------------------------
    def test_project_assess_propose_confirm(self) -> None:
        p = self.project
        self.assertEqual(p["assess_without_brief"].code, 4)
        self.assertIn("needs a compiled brief v2", p["assess_without_brief"].err)
        self.assertIn("/split --assess` is refused (exit 4: `/split --assess needs a compiled brief v2", section("releases", SERIES_ASK))
        self.check("series_project", "cannot_decide", p["assess"].json["recommendation"])
        self.assertEqual(p["assess"].json["lit"], ["S3", "N1"])
        self.assertEqual(p["propose"].json["assessment"], "cannot_decide")
        confirm = p["confirm"].json
        self.assertEqual((confirm["status"], confirm["releases"], confirm["client_confirmation_gap"]),
                         ("confirmed", ["r1", "r2", "r3"], "GAP-SPLIT-CLIENT"))
        self.check("series_project", "scope_coverage", confirm["coverage"]["scope_6_1"])

    def test_project_close_r1(self) -> None:
        p = self.project
        self.assertEqual(p["next_r1"].json["command"], "/quality ALTA_PROV --release r1")
        self.assertEqual(p["close_r1_before_done"].code, 4)
        self.check("series_project", "not_done_refusal", p["close_r1_before_done"].err.split("sentinel error: ")[1].split(" (/story")[0] + "")
        closed = p["close_r1"].json
        self.check("series_project", "closed_stories", closed["closed"]["stories"])
        self.assertEqual(closed["unblocked"], ["r2"])

    def test_project_move_and_round_trip(self) -> None:
        p = self.project
        moved = p["move"].json
        self.assertEqual(moved["status"], "moved")
        self.check("series_project", "move_releases_changed", moved["releases_changed"])
        self.assertEqual(p["move_back"].code, 3)
        self.assertIn("round trip: C-03 already went r3", p["move_back"].err)
        self.check("series_project", "round_trip", "GAP-SPLIT-CRITERION is open" if "GAP-SPLIT-CRITERION is open" in p["move_back"].err else "")
        self.assertEqual(p["client_confirms"].json["closed"], ["GAP-SPLIT-CLIENT"])
        self.check("series_project", "client_closed", p["client_confirms"].json["closed"])
        self.assertEqual(p["unknown_release"].code, 3)
        self.assertIn("r9", section("scenarios_change", "## Scenario 5: Splitting a release into r1, r2 and r3"))

    def test_move_does_not_list_a_closed_release_as_stale(self) -> None:
        """`--move` after r1 is closed: r1 is never derived again, so it is not in `stale_derivations` (and `/next` does not ask)."""
        self.assertNotIn("r1", self.project["move"].json["stale_derivations"])

    def test_q3_answering_split_client_does_not_hold_the_next_move(self) -> None:
        """Q3: `GAP-SPLIT-CLIENT` is operational. Answering it rebuilds no source of the series, so the next move is accepted."""
        move = self.project["move_with_criterion"]
        self.assertEqual(move.code, 0, move.err)
        self.assertEqual(move.json["status"], "moved")

    def test_the_pages_show_q3_and_q4(self) -> None:
        """The pages show the empty stale list and no longer say that answering the client's gap holds the next move."""
        self.check("series_project", "stale_closed_excluded", self.project["move"].json["stale_derivations"])
        self.assertEqual(self.project["move_with_criterion"].json["stale_derivations"], [])
        self.assertIn("does not rebuild the brief", page_text("scenarios_change"))
        self.assertNotIn("so do it before a move or propose and confirm again afterwards", page_text("releases"))
        self.assertNotIn("an answer rebuilds the brief, and once the brief has changed", page_text("releases"))


class TestRetireAndStale(ScenarioCase):
    """Pages 10 and 13: retire a source that came in with `/sync`, then a Stale story and `/health`.

    D-02: a retired source must not leave health DIRTY with `CHG-nnn is not indexed in memory`. D-06: `/status` must say the
    same health as `/health`, and a Stale story must stop `/backlog` without a prior `/health`. Both are written with the
    behaviour wanted; the pages (10, 13) document today's limit, checked in `test_the_pages_document_the_limits`.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.run_ = retire_and_stale()

    def step(self, key: str) -> Step:
        return self.run_[key]

    def test_sync_registers_a_source_and_a_change_record(self) -> None:
        self.assertEqual(self.step("health_before").json["verdict"], "CLEAN")
        self.assertRegex(self.run_.facts["source"], r"^F-\d+$")
        self.assertRegex(self.run_.facts["change"], r"^EVT-\d+$")
        retire = self.step("retire").json
        self.assertEqual(retire["row"]["validity"], "retired")
        self.assertIn('"validity": "retired"', section("new_source", "## Several documents disagree") if False else page_text("new_source"))

    def test_reindex_skips_the_retired_source(self) -> None:
        reindex = self.step("reindex_after_retire").json
        self.assertIn(self.run_.facts["change"], reindex["retired_skipped"])
        self.assertIn("`/reindex ALTA_PROV` ran and listed `\"retired_skipped\": [\"EVT-001\", \"CTX-07-CHANGES-01-MEETINGS-MINUTES-MD\"]`", page_text("new_source"))

    def test_the_way_back_is_current_and_reindex(self) -> None:
        """The path both pages give today (and the one that keeps working after the fix): `--current`, `/reindex`, `/health` CLEAN."""
        self.assertEqual(self.step("current").json["row"]["validity"], "current")
        self.assertEqual(self.step("reindex_after_current").json["retired_skipped"], [])
        self.assertEqual(self.step("health_after_current").json["verdict"], "CLEAN")
        self.assertEqual(self.step("backlog_after_current").code, 0)

    def test_retired_synced_source_leaves_health_clean(self) -> None:
        """After `--retire` and the semantic review, `/health` is CLEAN and `/backlog` runs: the source stays retired."""
        self.assertEqual(self.step("health_after_retire").json["verdict"], "CLEAN", self.step("health_after_retire").out[:400])
        self.assertEqual(self.step("backlog_after_retire").code, 0, self.step("backlog_after_retire").err)

    def test_a_retired_source_never_sends_the_reader_to_reindex(self) -> None:
        """No refusal and no `/health` finding names `/reindex` when the only reason is a retired source."""
        self.assertNotIn("is not indexed in memory", json.dumps(self.step("health_after_reindex").json["findings"]))
        self.assertNotIn("/reindex", self.step("backlog_after_retire").err)

    def test_stale_story_after_health_blocks_the_backlog_and_draft_clears_it(self) -> None:
        self.assertEqual(self.step("health_after_stale").json["verdict"], "DIRTY")
        self.assertIn("Backlog contains Stale stories after source changes: US-001.", json.dumps(self.step("health_after_stale").json["findings"]))
        self.assertEqual(self.step("next_after_health").json["key"], "health")
        refused = self.step("backlog_refused")
        self.assertEqual(refused.code, 4)
        self.assertIn("run /story-status ALTA_PROV --story US-001 --set Draft", refused.err)
        self.assertEqual(self.step("health_after_draft").json["verdict"], "CLEAN")
        self.assertEqual(self.step("backlog_after_draft").code, 0)

    def test_a_stale_story_stops_the_backlog_without_a_prior_health(self) -> None:
        """27b I7: `/story-status --set Stale` then `/backlog` is refused at once, no `/health` in between."""
        self.assertEqual(self.step("backlog_after_stale").code, 4)
        self.assertIn("Stale stories", self.step("backlog_after_stale").err)

    def test_status_health_matches_the_health_command(self) -> None:
        """27a I-5: right after the story is marked Stale, `/status` says the same as `/health` (DIRTY)."""
        self.assertEqual(self.step("status_after_stale").json["health"], self.step("health_after_stale").json["verdict"])

    def test_status_follows_health_once_health_has_run(self) -> None:
        self.assertEqual(self.step("status_after_health").json["health"], "DIRTY")
        self.assertEqual(self.step("status_after_retire").json["health"], "CLEAN")  # D-02: a retired source is not asked for

    def test_the_pages_document_the_limits_until_the_defects_are_fixed(self) -> None:
        """D-02 fixed (the retired synced source is not asked for again); D-06 fixed too (a Stale story stops `/backlog` at once; the page says so)."""
        self.assertEqual(self.step("health_after_retire").json["verdict"], "CLEAN")
        self.assertEqual(self.step("backlog_after_retire").code, 0)
        self.assertNotIn("Known limit: a source that came in with `/sync`", page_text("new_source"))
        self.assertNotIn("**Known limit.** When the retired file came in through a change record", page_text("when_wrong"))
        self.assertIn("`/health` does not ask for the index of a retired source's files", page_text("new_source"))
        self.assertNotIn("**Run `/health` first.**", page_text("new_source"))  # D-06 fixed: /backlog refuses at once
        self.assertIn("Marking a story `Stale` stops `/backlog` at once", page_text("new_source"))


if __name__ == "__main__":
    unittest.main()
