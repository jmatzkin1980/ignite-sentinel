"""H29-04 (0.52.0, SC-07): a rule retired with `Delta: REMOVED` (or replaced by an answer A) is marked everywhere it is derived.

Compras / supplier registration. Answers v1 (`/sync`) give GAP-BUSINESS-RULES three rules; the backlog is generated. Answers
v2 (`/sync`) carry `- Delta: REMOVED REQ-EARS-003` (or a quote of it) and `/sources --id F-v1 --superseded-by F-v2` says v2
is the new version of v1: the rule is retired without asking (`rules_retired`). Before 0.52.0 the unit was marked
`retired_by` and its story went Stale, but `specs.md`, `prd.md` and `requirements.md` still listed the rule as confirmed.

The fix: specs.md and the PRD list a retired or replaced rule under "Retired or replaced EARS rules" (who did it), never in
"Confirmed EARS Requirements"; the spec-units index marks its unit; `requirements.md` keeps its EARS table untouched and a
regenerated section names each retired or replaced id and the question that did it (refreshed at `/specs`; `/health` stays
CLEAN). Fields, ids and statuses only.
"""
from __future__ import annotations

import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from sentinel.generation import parse_ears_requirements
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX, FX_ES, P, JsonBackend, coverage_gaps, ok, stage, workdir
from tests.test_guide_scenarios_inc9d_coverage import coverage_answer
from tests.test_h29_reanswer_sync import RULES, V1 as REANSWER_V1, V2 as REANSWER_V2, acceptance
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

TEXT = {
    "en": {
        "users": "The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold.",
        "users_v2": "The Purchasing analysts enter the registrations and the Head of Purchasing approves and audits those above "
                    "the threshold.",
        "acceptance": "When an analyst submits a supplier registration above the approval threshold, the system shall send it "
                      "to the approvals queue of the Head of Purchasing.",
        "rules": ("When an analyst enters a tax id that is already registered, the system shall reject the registration and "
                  "show the existing supplier.",
                  "When an analyst enters a supplier without a bank account, the system shall keep the registration as a draft.",
                  "When a registration stays as a draft for 30 days, the system shall notify the Purchasing analyst who "
                  "created it."),
        "quote": '"notify the Purchasing analyst who created it"',
        "heading": "Retired or replaced EARS rules",
    },
    "es": {
        "users": "Los analistas de Compras cargan las altas y la Jefa de Compras aprueba las que superan el umbral.",
        "users_v2": "Los analistas de Compras cargan las altas y la Jefa de Compras aprueba y audita las que superan el umbral.",
        "acceptance": "Cuando un analista envía un alta de proveedor por encima del umbral de aprobación, el sistema deberá "
                      "enviarla a la bandeja de aprobaciones de la Jefa de Compras.",
        "rules": ("Cuando un analista ingresa un CUIT que ya está registrado, el sistema deberá rechazar el alta y mostrar el "
                  "proveedor existente.",
                  "Cuando un analista ingresa un proveedor sin cuenta bancaria, el sistema deberá guardar el alta como borrador.",
                  "Cuando un alta queda como borrador durante 30 días, el sistema deberá avisar al analista de Compras que "
                  "la creó."),
        "quote": "«avisar al analista de Compras que la creó»",
        "heading": "Reglas EARS retiradas o reemplazadas",
    },
}


def answer_block(gap: str, answer: str, evidence: str) -> str:
    return (f"### {gap}\n- Answer: {answer}\n- Owner / source: Head of Purchasing (L. O.)\n"
            f"- Evidence or reference: {evidence}\n- Decision status: confirmed\n")


def section_of(text: str, heading: str) -> str:
    """The body of the first `## `/`### ` section whose heading contains `heading` ('' when absent)."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("#") and heading in line:
            level = len(line) - len(line.lstrip("#"))
            body = []
            for nxt in lines[index + 1:]:
                if nxt.startswith("#") and len(nxt) - len(nxt.lstrip("#")) <= level:
                    break
                body.append(nxt)
            return "\n".join(body)
    return ""


class _RetiredBySupersededSource:
    """v1 with three business rules, backlog, then v2 retires the third one explicitly and supersedes v1."""

    language = "en"
    request: tuple[str, Path] = ("request_alta_en.md", FX)
    retire = "id"  # "id": `Delta: REMOVED REQ-EARS-003`; "quote": `Delta: REMOVED "<quote of the rule>"`
    backlog = True  # final review I-1: False walks the same answers with no /backlog at all

    @classmethod
    def build_workspace(cls) -> None:
        t = TEXT[cls.language]
        stage([cls.request[0]], cls.request[1])
        Path("input/answers").mkdir()
        v1 = "\n".join([answer_block("GAP-USERS", t["users"], "workshop 2026-11-22"),
                        answer_block("GAP-ACCEPTANCE", t["acceptance"], "workshop 2026-11-22"),
                        answer_block("GAP-BUSINESS-RULES", " ".join(t["rules"]), "workshop 2026-11-22")])
        Path("input/answers/workshop-v1.md").write_text(v1, encoding="utf-8")
        ok("init", P)
        ok("ingest", P, "--source", f"input/{cls.request[0]}")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        ok("sync", P, "--source", "input/answers/workshop-v1.md", "--kind", "meetings")
        ok("specs", P)
        if cls.backlog:
            ok("backlog", P)
        text = (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")
        retired = next(str(r["id"]) for r in parse_ears_requirements(text) if r["statement"] == t["rules"][2])
        marker = retired if cls.retire == "id" else t["quote"]
        v2 = (f"Version 2 of the Purchasing workshop answers.\n\n- Delta: REMOVED {marker} (the draft reminder is dropped)\n\n"
              + answer_block("GAP-USERS", t["users_v2"], "workshop 2026-11-29"))
        Path("input/answers/workshop-v2.md").write_text(v2, encoding="utf-8")
        ok("sync", P, "--source", "input/answers/workshop-v2.md", "--kind", "meetings")
        rows = ok("sources", P).json["registry"]
        ids = {Path(path).name: str(row["id"]) for row in rows for path in row["paths"]}
        result = ok("sources", P, "--id", ids["workshop-v1.md"], "--superseded-by", ids["workshop-v2.md"],
                    "--reason", "version 2 of the workshop answers").json
        Path("input/answers/retired.txt").write_text(f"{retired}\n{','.join(result.get('rules_retired') or [])}\n",
                                                     encoding="utf-8")
        ok("brief", P)
        ok("specs", P)
        if cls.backlog:
            ok("backlog", P)

    # --- helpers -----------------------------------------------------------------------------------------------------
    @property
    def ws(self) -> Path:
        return workspace_path(P)

    @property
    def retired(self) -> str:
        return Path("input/answers/retired.txt").read_text(encoding="utf-8").splitlines()[0]

    def read(self, rel: str) -> str:
        return (self.ws / rel).read_text(encoding="utf-8")

    def unit_of(self, rule: str) -> tuple[str, str]:
        found = [(path.stem, text) for path in sorted((layout.artifact_path(self.ws, "units_dir")).glob("SPEC-U-*.md"))
                 if f"- {rule}" in (text := path.read_text(encoding="utf-8")) or f"`{rule}`" in text]
        self.assertEqual(len(found), 1, f"expected one unit citing {rule}, found {[u for u, _ in found]}")
        return found[0]

    def in_force_ids(self) -> list[str]:
        return [str(r["id"]) for r in parse_ears_requirements(self.read(layout.rel("requirements")))
                if str(r["id"]) != self.retired]

    # --- the scenario ------------------------------------------------------------------------------------------------
    def test_the_rule_is_retired_and_its_unit_marked(self) -> None:
        recorded = Path("input/answers/retired.txt").read_text(encoding="utf-8").splitlines()[1]
        self.assertEqual(recorded, self.retired, "rules_retired does not name the rule v2 removed")
        _, unit = self.unit_of(self.retired)
        self.assertIn("retired_by: GAP-COV-", unit)
        self.assertEqual(ok("health", P).json["verdict"], "CLEAN")

    def test_specs_no_longer_list_the_rule_as_confirmed(self) -> None:
        specs = self.read(layout.rel("specs"))
        confirmed = section_of(specs, "## Confirmed EARS Requirements")
        self.assertNotIn(self.retired, confirmed, "specs.md lists the retired rule as confirmed")
        for rule in self.in_force_ids():
            self.assertIn(rule, confirmed, f"{rule} is in force and missing from Confirmed EARS Requirements")
        note = section_of(specs, "Retired or replaced EARS rules")
        self.assertIn(self.retired, note, "specs.md does not say the rule was retired")
        unit_id, unit = self.unit_of(self.retired)
        gap = next(line.split(":", 1)[1].strip() for line in unit.splitlines() if line.startswith("retired_by:"))
        self.assertIn(gap, note, "specs.md does not name the question that retired the rule")
        index_row = next(line for line in section_of(specs, "## Spec Units").splitlines() if f"`{unit_id}`" in line)
        self.assertIn("Retired", index_row, "the spec-units index does not mark the retired unit")
        self.assertIn(gap, index_row)
        seeds = section_of(specs, "## Backlog Seeds")
        self.assertNotIn(f"`{unit_id}`", seeds, "the retired unit is still a backlog seed")
        trace = next(line for line in specs.splitlines() if line.startswith("- EARS requirements:"))
        self.assertNotIn(self.retired, trace, "the trace ids of in-force rows still cite the retired rule")

    def test_prd_no_longer_lists_the_rule_as_confirmed(self) -> None:
        prd = self.read(layout.rel("prd"))
        heading = "Confirmed EARS Requirements" if self.language == "en" else "Requerimientos EARS confirmados"
        self.assertNotIn(self.retired, section_of(prd, heading), "prd.md lists the retired rule as confirmed")
        functional = section_of(prd, "## 4.")
        self.assertNotIn(f"`{self.retired}` |", functional.split("###")[0], "a functional requirement still cites the rule")
        self.assertIn(self.retired, section_of(prd, TEXT[self.language]["heading"]), "prd.md does not say the rule was retired")

    def test_backlog_epics_no_longer_list_the_rule_as_confirmed(self) -> None:
        """Fix round 1: the backlog is derived too; no epic lists the rule as confirmed or traces it."""
        epics = sorted((layout.artifact_path(self.ws, "backlog_dir")).glob("EPIC-*.md"))
        self.assertTrue(epics, "no epic was generated")
        for path in epics:
            text = path.read_text(encoding="utf-8")
            confirmed = section_of(text, "## Confirmed EARS Requirements")
            self.assertNotIn(self.retired, confirmed, f"{path.name} lists the retired rule as confirmed")
            trace = text.split("\n---", 1)[0]  # the frontmatter
            trace_ids = [line.strip()[2:] for line in trace.split("trace:", 1)[-1].splitlines() if line.strip().startswith("- ")]
            self.assertNotIn(self.retired, trace_ids, f"{path.name} traces the retired rule")
        epic = (layout.artifact_path(self.ws, "backlog_item", name="EPIC-001")).read_text(encoding="utf-8")
        for rule in self.in_force_ids():
            self.assertIn(rule, section_of(epic, "## Confirmed EARS Requirements"), f"{rule} is in force and missing")
        self.assertIn(self.retired, section_of(epic, "Retired or replaced EARS rules"), "EPIC-001 does not say the rule was retired")

    def test_requirements_keep_the_row_and_name_it_retired(self) -> None:
        text = self.read(layout.rel("requirements"))
        ids = [str(r["id"]) for r in parse_ears_requirements(text)]
        self.assertIn(self.retired, ids, "the EARS table lost the retired row (it is the source of truth)")
        self.assertEqual(len(ids), len(set(ids)))
        section = section_of(text, f"## {TEXT[self.language]['heading']}")
        self.assertIn(self.retired, section, "requirements.md does not name the retired rule")
        self.assertIn("GAP-COV-", section, "requirements.md does not name the question that retired it")
        self.assertEqual(ok("health", P).json["verdict"], "CLEAN")
        ok("specs", P)  # idempotent: a second /specs writes the same section
        self.assertEqual(self.read(layout.rel("requirements")), text)

    def test_the_section_is_not_read_as_requirement_text(self) -> None:
        """Release review m-6: text-wide readers of requirements.md read it without the regenerated section. Its heading
        says "replaced" ("reemplazadas"), a migration cue: the brief settings proposal must not turn MIG / brownfield."""
        from sentinel.brief_schema import brief_settings_proposal, propose_brief_settings
        from sentinel.compilers.specs import strip_out_of_force_section
        from sentinel.validation import requirement_quality_validation

        text = self.read(layout.rel("requirements"))
        self.assertIn(f"## {TEXT[self.language]['heading']}", text)
        self.assertEqual(brief_settings_proposal(P), propose_brief_settings(strip_out_of_force_section(text)))
        report, _ = requirement_quality_validation(workspace_path(P))
        self.assertFalse([s for s in report["statements"] if TEXT[self.language]["heading"] in str(s["statement"])])

    def test_traceability_matrix_no_longer_calls_the_rule_confirmed(self) -> None:
        """Fix round 2 (I-1): the graph node of the retired rule says `retired`, so the matrix no longer calls it confirmed."""
        ok("trace", P)
        matrix = self.read(layout.rel("traceability_matrix"))
        rows = [line for line in matrix.splitlines() if f"`{self.retired}` | ears_requirement |" in line]
        node_rows = [line for line in rows if line.count("|") == 6]  # Artifact Registry: 5 cells
        edges = [line for line in rows if line.count("|") == 8]  # Edge Matrix: 7 cells, the target status last
        self.assertTrue(node_rows and edges, "the matrix has no node or edge row for the retired rule")
        for line in node_rows:
            self.assertNotIn("| confirmed |", line, "the matrix still calls the retired rule confirmed")
            self.assertIn("| retired |", line)
        for line in edges:
            self.assertTrue(line.rstrip().endswith("| retired |"), f"an edge to the retired rule shows it confirmed: {line}")
        self.assertEqual(ok("health", P).json["verdict"], "CLEAN")

    def test_the_next_rule_takes_the_next_id_after_the_section_exists(self) -> None:
        """Fix round 2 (M-3): the section names ids again; the next EARS row still takes max + 1, inside the table."""
        before = [str(r["id"]) for r in parse_ears_requirements(self.read(layout.rel("requirements")))]
        rule = ("When a supplier registration is approved, the system shall send a confirmation to the Purchasing analyst."
                if self.language == "en" else
                "Cuando se aprueba un alta de proveedor, el sistema deberá enviar una confirmación al analista de Compras.")
        Path("input/answers/new-rule.md").write_text(answer_block("GAP-DESIGN-STATES", rule, "workshop 2026-12-01"),
                                                     encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/answers/new-rule.md")
        after = parse_ears_requirements(self.read(layout.rel("requirements")))
        newest = max(int(i.rsplit("-", 1)[1]) for i in before)
        added = [r for r in after if str(r["id"]) not in before]
        self.assertEqual([str(r["id"]) for r in added], [f"REQ-EARS-{newest + 1:03d}"], "the next EARS id was skipped or the row was lost")

    def test_specs_prd_and_epics_are_stable_on_a_second_run(self) -> None:
        """Fix round 2 (M-3): a second /specs and /backlog write the same specs.md, prd.md and epics."""
        names = [layout.rel("specs"), layout.rel("prd"), *(layout.rel("backlog_dir", name=p.name) for p in sorted((layout.artifact_path(self.ws, "backlog_dir")).glob("EPIC-*.md")))]
        first = {name: self.read(name) for name in names}
        ok("specs", P)
        ok("backlog", P)
        self.assertEqual({name: self.read(name) for name in names}, first)


class TestRetiredById(_RetiredBySupersededSource, SnapshotWorkspaceCase):
    """`- Delta: REMOVED REQ-EARS-003`."""


class TestRetiredByQuote(_RetiredBySupersededSource, SnapshotWorkspaceCase):
    """`- Delta: REMOVED "<quote of the rule>"`."""

    retire = "quote"


class TestRetiredEs(_RetiredBySupersededSource, SnapshotWorkspaceCase):
    """Spanish workspace: the section headings in Spanish."""

    language = "es"
    request = ("pedido_alta.md", FX_ES)
    retire = "quote"


class TestRetiredBeforeTheBacklog(_RetiredBySupersededSource, SnapshotWorkspaceCase):
    """Final review I-1: the same walk with no /backlog at all. A `Delta: REMOVED` retires the rule before the first backlog
    too (`rules_retired`), and specs.md, the PRD and requirements.md mark it retired."""

    backlog = False
    test_backlog_epics_no_longer_list_the_rule_as_confirmed = None  # no backlog, no epic
    test_specs_prd_and_epics_are_stable_on_a_second_run = None  # it runs /backlog


class TestReplacedAndDrafts(unittest.TestCase):
    """The same marks for a rule an answer A replaced (H29-02 walk) and for a draft A retired (fix round 1 walk)."""

    def begin(self) -> None:
        stage(["request_alta_en.md"], FX)
        Path("input/answers").mkdir()
        ok("init", P)
        ok("ingest", P, "--source", "input/request_alta_en.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")

    def answer_a(self) -> None:
        (question, _status), = coverage_gaps()
        Path("input/coverage-answer.md").write_text(coverage_answer("en", question, "A"), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/coverage-answer.md")
        ok("specs", P)

    def rule_id(self, words: str) -> str:
        text = (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")
        return next(str(r["id"]) for r in parse_ears_requirements(text) if words in r["statement"])

    def confirmed(self, rel: str, heading: str) -> str:
        return section_of((workspace_path(P) / rel).read_text(encoding="utf-8"), heading)

    def reanswer(self, option: str) -> None:
        """The H29-02 walk: GAP-DESIGN-STATES answered (3 working days) and answered again (5), then the question answered."""
        from tests.inc9d_support import FX9D
        import shutil

        self.begin()
        shutil.copy(FX9D / "coverage_answers_en.md", "input/answers/blocking.md")
        ok("resolve-gaps", P, "--source", "input/answers/blocking.md")
        Path("input/answers/v1.md").write_text(REANSWER_V1, encoding="utf-8")
        Path("input/answers/v2.md").write_text(REANSWER_V2, encoding="utf-8")
        ok("sync", P, "--source", "input/answers/v1.md", "--kind", "answers")
        ok("sync", P, "--source", "input/answers/v2.md", "--kind", "answers")
        (question, _status), = coverage_gaps()
        Path("input/coverage-answer.md").write_text(coverage_answer("en", question, option), encoding="utf-8")
        ok("resolve-gaps", P, "--source", "input/coverage-answer.md")
        ok("specs", P)

    def test_option_b_keeps_both_rules_confirmed(self) -> None:
        """Fix round 2 (M-3): B keeps both rules in force: both confirmed, no retired-or-replaced note anywhere."""
        with workdir():
            self.reanswer("B")
            ok("backlog", P)
            kept = [self.rule_id("3 working days"), self.rule_id("5 working days")]
            for rel, heading in ((layout.rel("specs"), "## Confirmed EARS Requirements"),
                                 (layout.rel("prd"), "### Confirmed EARS Requirements"),
                                 (layout.rel("backlog_item", name="EPIC-001"), "## Confirmed EARS Requirements")):
                for rule in kept:
                    self.assertIn(rule, self.confirmed(rel, heading), f"{rel} dropped {rule}, which B keeps")
                self.assertNotIn("Retired or replaced EARS rules", (workspace_path(P) / rel).read_text(encoding="utf-8"))
            requirements = (layout.artifact_path(workspace_path(P), "requirements")).read_text(encoding="utf-8")
            self.assertNotIn("## Retired or replaced EARS rules", requirements)

    def test_a_replaced_rule_is_not_confirmed(self) -> None:
        with workdir():
            self.reanswer("A")
            old, new = self.rule_id("3 working days"), self.rule_id("5 working days")
            for rel, heading in ((layout.rel("specs"), "## Confirmed EARS Requirements"),
                                 (layout.rel("prd"), "### Confirmed EARS Requirements")):
                self.assertNotIn(old, self.confirmed(rel, heading), f"{rel} lists the replaced rule as confirmed")
                self.assertIn(new, self.confirmed(rel, heading))
                note = self.confirmed(rel, "Retired or replaced EARS rules")
                self.assertIn(old, note)
                self.assertIn(new, note, f"{rel} does not say which rule replaced it")
            section = self.confirmed(layout.rel("requirements"), "## Retired or replaced EARS rules")
            self.assertIn(old, section)
            self.assertIn("GAP-COV-", section)
            self.assertEqual(ok("health", P).json["verdict"], "CLEAN")

    def test_a_draft_retired_by_a_is_not_confirmed(self) -> None:
        with workdir():
            self.begin()
            from tests.inc9d_support import FX9D

            users = (FX9D / "coverage_answers_en.md").read_text(encoding="utf-8").split("### GAP-ACCEPTANCE")[0]
            Path("input/answers/users.md").write_text(users, encoding="utf-8")
            ok("resolve-gaps", P, "--source", "input/answers/users.md")
            for index, rule in enumerate(RULES, start=1):
                Path(f"input/answers/rule-{index}.md").write_text(acceptance(rule), encoding="utf-8")
                ok("resolve-gaps", P, "--source", f"input/answers/rule-{index}.md")
            self.answer_a()
            draft = self.rule_id(RULES[1].rstrip("."))
            units = layout.artifact_path(workspace_path(P), "units_dir")
            unit = next(p.read_text(encoding="utf-8") for p in sorted(units.glob("SPEC-U-*.md"))
                        if f"`{draft}`" in p.read_text(encoding="utf-8") or f"- {draft}" in p.read_text(encoding="utf-8"))
            self.assertIn("retired_by: GAP-COV-", unit, "the draft A retired is not marked on its unit")
            self.assertNotIn(draft, self.confirmed(layout.rel("specs"), "## Confirmed EARS Requirements"))
            self.assertIn(draft, self.confirmed(layout.rel("specs"), "Retired or replaced EARS rules"))


if __name__ == "__main__":
    unittest.main()
