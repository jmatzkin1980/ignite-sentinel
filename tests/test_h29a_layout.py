"""H29a R-a (Task 1): `sentinel/core/layout.py`, the one resolver of workspace paths, and the kind registry.

The resolver speaks v2 since the flip (Task 9); the 0.5x cases switch it with `layout.active("legacy")`.
Task 3: the workspace resolution of `core/paths.py` (flat 0.5x or under a client), and the lists derived from the table.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sentinel.core import layout
from sentinel.core.io import InvalidJsonFile
from sentinel.core.paths import (InvalidProjectId, client_path, forget_workspace, project_client, validate_project_id,
                                 workspace_absolute, workspace_citation, workspace_path, workspace_path_for,
                                 workspace_relative)

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "h28_2d" / "legacy_047"

# spec §3.1 (Global Constraints): kind -> (authority, memory domain, default change role)
SPEC_KINDS = {
    "request": ("client_document", "product", "pedido"),
    "answers": ("client_document", "product", None),
    "meetings": ("minutes", "product", None),
    "conversations": ("interaction", "product", None),
    "design": ("prototype", "design", "diseno_nuevo"),
    "technology": ("tech_lead", "technical", None),
    "regulations": ("norm", "compliance", None),
    "product": ("client_document", "business", None),
    "quality": ("spec", "quality", None),
    "unsorted": ("unclassified", "product", None),
}


def _sample_kwargs(entry: layout.Entry) -> list[dict]:
    """Every qualifier combination an entry takes, with sample values."""
    allows_change, allows_release = {"project": (False, False), "change": (True, False),
                                     "release": (False, True), "both": (True, True)}[entry.scope]
    sample = "SAMPLE_media/img.png" if entry.name_rule else "SAMPLE" + (entry.suffixes[0] if entry.suffixes else "")
    name = {"name": sample} if "{name}" in entry.legacy else {}
    base = {**name, **({"change": "CHG-002"} if entry.needs_change else {})}
    variants = [base]
    if allows_change and not entry.needs_change and entry.legacy_change == "insert":
        variants.append({**base, "change": "CHG-002"})
    if allows_release:
        variants.append({**base, "release": "r1"})
        if allows_change and entry.legacy_change == "insert":
            variants.append({**base, "change": "CHG-002", "release": "r1"})
    return variants


class TestKinds(unittest.TestCase):
    def test_every_kind_has_the_spec_values(self) -> None:
        kinds = layout.kinds()
        self.assertEqual(set(kinds), set(SPEC_KINDS))
        for kind, (authority, domain, role) in SPEC_KINDS.items():
            with self.subTest(kind=kind):
                spec = kinds[kind]
                self.assertEqual((spec.authority, spec.domain, spec.default_role), (authority, domain, role))
                self.assertEqual(spec.folder, "" if kind == "unsorted" else kind)
                self.assertTrue(spec.description["es"] and spec.description["en"])
                self.assertTrue(spec.example["es"] and spec.example["en"])

    def test_role_defaults_name_kinds(self) -> None:
        self.assertEqual(layout.DEFAULT_KIND_BY_ROLE, {"pedido": "request", "linea_de_base": "technology",
                                                       "plan_previo": "product", "diseno_nuevo": "design"})
        self.assertTrue(set(layout.DEFAULT_KIND_BY_ROLE.values()) <= set(layout.kinds()))

    def test_sources_dir(self) -> None:
        base = Path("ws")
        with layout.active("v2"):
            self.assertEqual(layout.sources_dir(base, "technology"), base / "1_sources" / "technology")
            self.assertEqual(layout.sources_dir(base, "unsorted"), base / "1_sources")
            self.assertEqual(layout.sources_dir(base, "request", change="CHG-001"),
                             base / "4_changes" / "CHG-001" / "1_sources" / "request")
        with layout.active("legacy"):
            self.assertEqual(layout.sources_dir(base, "technology"), base / "00_raw" / "02_technology_context")
            self.assertEqual(layout.sources_dir(base, "request", change="CHG-001"), base / "00_raw" / "09_request")
        with self.assertRaises(layout.LayoutError):
            layout.sources_dir(base, "nope")


class TestRel(unittest.TestCase):
    def test_active_is_v2(self) -> None:
        self.assertEqual(layout.ACTIVE, "v2")

    def test_rel_legacy_is_the_0_5x_path(self) -> None:
        with layout.active("legacy"):
            self._legacy_paths()

    def _legacy_paths(self) -> None:
        self.assertEqual(layout.rel("gaps"), "01_discovery/gaps.md")
        self.assertEqual(layout.rel("gaps", change="CHG-002"), "01_discovery/CHG-002/gaps.md")
        self.assertEqual(layout.rel("source_manifest"), "00_raw/source_manifest.json")
        self.assertEqual(layout.rel("specs_dir", release="r2"), "03_specs/r2")
        self.assertEqual(layout.rel("state"), "state.json")
        self.assertEqual(layout.rel("backlog_item", name="US-001"), "04_backlog/US-001.md")
        self.assertEqual(layout.rel("units_dir", change="CHG-002", release="r1"), "03_specs/CHG-002/r1/units")
        self.assertEqual(layout.rel("feedback_report", release="r1"),
                         "07_changes/05_implementation_feedback/r1/feedback_report.md")
        self.assertEqual(layout.rel("feedback_dir"), "07_changes/05_implementation_feedback")
        self.assertEqual(layout.rel("consolidation_control_md", change="CHG-002"),
                         "01_discovery/CHG-002/consolidation_control.md")
        self.assertEqual(layout.rel("answers_dir", change="CHG-002"), "07_changes/00_client_responses")
        self.assertEqual(layout.artifact_path(Path("ws"), "gaps"), Path("ws") / "01_discovery" / "gaps.md")

    def test_rel_v2_paths(self) -> None:
        with layout.active("v2"):
            self.assertEqual(layout.rel("gaps"), "2_work/gaps.md")
            self.assertEqual(layout.rel("gaps", change="CHG-002"), "4_changes/CHG-002/2_work/gaps.md")
            self.assertEqual(layout.rel("brief"), "3_deliverables/brief/project-brief.md")
            self.assertEqual(layout.rel("state"), ".sentinel/state/state.json")
            self.assertEqual(layout.rel("memory_dir"), ".sentinel/cache/memory")
            self.assertEqual(layout.rel("brief", release="r1"), "3_deliverables/releases/R1/project-brief.md")
            self.assertEqual(layout.rel("sealed_change_brief", change="CHG-002"),
                             "4_changes/CHG-002/3_deliverables/brief/sealed/CHG-002-project-brief.md")
            self.assertEqual(layout.rel("specs_dir", release="r2"), "3_deliverables/releases/R2/specs")
            self.assertEqual(layout.rel("gap_elicitation", change="CHG-002"),
                             ".sentinel/state/changes/CHG-002/discovery/gap_elicitation.json")
            self.assertEqual(layout.rel("implementation_readiness", release="r1"),
                             ".sentinel/state/releases/r1/backlog/implementation_readiness.json")
            self.assertEqual(layout.rel("change_index", change="CHG-001"), "4_changes/CHG-001/CHANGE.md")
            self.assertEqual(layout.rel("discovery_dir", name="x.json"), ".sentinel/state/discovery/x.json")
            self.assertEqual(layout.change_root(Path("ws"), "CHG-001"), Path("ws") / "4_changes" / "CHG-001")
        self.assertEqual(layout.ACTIVE, "v2")

    def test_rel_refusals(self) -> None:
        for call in (lambda: layout.rel("nope"), lambda: layout.rel("decisions", change="CHG-002"),
                     lambda: layout.rel("gaps", release="r1"), lambda: layout.rel("consolidation_control_md"),
                     lambda: layout.rel("backlog_item"), lambda: layout.rel("gaps", change="X-1"),
                     lambda: layout.rel("project_readme"), lambda: layout.change_root(Path("ws"), "CHG-001")):
            with self.subTest(call=call), layout.active("legacy"), self.assertRaises(layout.LayoutError):
                call()
        for call in (lambda: layout.rel("nope"), lambda: layout.rel("decisions", change="CHG-002"),
                     lambda: layout.rel("gaps", release="r1"), lambda: layout.rel("consolidation_control_md"),
                     lambda: layout.rel("backlog_item"), lambda: layout.rel("gaps", change="X-1")):
            with self.subTest(v2=call), self.assertRaises(layout.LayoutError):
                call()

    def test_catalog_shapes(self) -> None:
        legacy_forms: dict[tuple, str] = {}
        for entry in layout.CATALOG.values():
            with self.subTest(key=entry.key):
                self.assertIn(entry.scope, ("project", "change", "release", "both"))
                self.assertTrue(entry.v2.startswith((*layout.DOORS, ".sentinel/state", ".sentinel/cache"))
                                or entry.v2 in ("sentinel.config.yaml", ".gitignore", "README.md", "CHANGE.md", ".sentinel"),
                                entry.v2)
                if entry.legacy and entry.invertible:
                    form = (entry.legacy, entry.name_rule, entry.suffixes)  # a name rule or suffix tells two forms apart
                    self.assertNotIn(form, legacy_forms, f"same legacy form as {legacy_forms.get(form)}")
                    legacy_forms[form] = entry.key


class TestInverse(unittest.TestCase):
    def test_key_for_legacy_inverts_rel(self) -> None:
        for entry in layout.CATALOG.values():
            if not entry.legacy or not entry.invertible:
                continue
            for kwargs in _sample_kwargs(entry):
                with self.subTest(key=entry.key, **kwargs):
                    with layout.active("legacy"):
                        path = layout.rel(entry.key, **kwargs)
                    found = layout.key_for_legacy(path)
                    self.assertIsNotNone(found, path)
                    key, change, release, name = found
                    self.assertEqual(key, entry.key, path)
                    self.assertEqual(change, kwargs.get("change"), path)
                    self.assertEqual(release, kwargs.get("release"), path)
                    self.assertEqual(name, kwargs.get("name"), path)

    def test_key_for_legacy_reads_windows_forms(self) -> None:
        self.assertEqual(layout.key_for_legacy("00_raw\\02_Technology_Context\\sad.md"),
                         ("raw_technology_context", None, None, "sad.md"))
        self.assertEqual(layout.key_for_legacy("./01_discovery/CHG-002/gaps.md"), ("gaps", "CHG-002", None, None))
        self.assertIsNone(layout.key_for_legacy("00_raw/99_misc/x.md"))
        self.assertIsNone(layout.key_for_legacy(""))

    def test_legacy_to_new_spec_rows(self) -> None:
        cases = [
            ("00_raw/06_baseline/x.md", None, None, "1_sources/technology/x.md"),
            ("07_changes/03_domain_updates/x.md", {"authority": "norm"}, None, "1_sources/regulations/x.md"),
            ("07_changes/03_domain_updates/x.md", {"authority": "prototype_signoff"}, None, "1_sources/design/x.md"),
            ("07_changes/03_domain_updates/x.md", {"authority": "built"}, None, "1_sources/technology/x.md"),
            ("07_changes/03_domain_updates/x.md", {"authority": "whatever"}, None, "1_sources/x.md"),
            ("07_changes/03_domain_updates/x.md", None, None, "1_sources/x.md"),
            ("07_changes/00_client_responses/a.md", None, lambda p: "CHG-002", "4_changes/CHG-002/1_sources/answers/a.md"),
            ("07_changes/00_client_responses/a.md", None, lambda p: None, "1_sources/answers/a.md"),
            ("00_raw/09_request/r.md", None, lambda p: "CHG-002", "4_changes/CHG-002/1_sources/request/r.md"),
            ("00_raw/09_request/r.md", {"change": "chg-002"}, None, "4_changes/CHG-002/1_sources/request/r.md"),
            ("00_raw/acta.md", None, None, "1_sources/request/acta.md"),
            ("00_raw/acta_media/img1.png", None, None, "1_sources/request/acta_media/img1.png"),
            ("00_raw/02_technology_context/sad_media/fig.png", None, None, "1_sources/technology/sad_media/fig.png"),
            ("00_raw/02_technology_context/harvest/harvest_sad.md", None, None, "2_work/harvest/harvest_sad.md"),
            ("01_discovery/crosses/submitted/cross_baseline.json", None, None, "2_work/crosses/cross_baseline.json"),
            ("01_discovery/CHG-002/crosses/submitted/cross_design.json", None, None,
             "4_changes/CHG-002/2_work/crosses/cross_design.json"),
            ("01_discovery/CHG-002/crosses/linea_de_base.json", None, None,
             ".sentinel/state/changes/CHG-002/crosses/linea_de_base.json"),
            ("01_discovery/chg-002/gaps.md", None, None, "4_changes/CHG-002/2_work/gaps.md"),
            ("00_raw/request_alta.md", None, None, "1_sources/request/request_alta.md"),
            ("00_raw/00_client_requirement/r.md", None, None, "1_sources/request/r.md"),
            ("00_raw/05_interactions/n.md", {"events": [{"via": "gap_resolved"}]}, None, "1_sources/answers/n.md"),
            ("00_raw/05_interactions/n.md", {"events": [{"via": "synced"}]}, None, "1_sources/conversations/n.md"),
            ("00_raw/07_prior_plan/b.md", None, None, "1_sources/product/b.md"),
            ("00_raw/08_new_design/p.html", None, None, "1_sources/design/p.html"),
            ("00_raw/source_manifest.json", None, None, ".sentinel/state/source_manifest.json"),
            ("07_changes/01_meetings/x_impact_report.md", None, None, "2_work/sync_reports/x_impact_report.md"),
            ("07_changes/02_mail_slack/m_interaction_digest.md", None, None, "2_work/sync_reports/m_interaction_digest.md"),
            ("07_changes/00_client_responses/a_gap_resolution_report.md", None, None,
             "2_work/answer_reports/a_gap_resolution_report.md"),
            ("07_changes/01_meetings/m.md", None, None, "1_sources/meetings/m.md"),
            ("07_changes/02_mail_slack/m.md", None, None, "1_sources/conversations/m.md"),
            ("07_changes/04_regeneration/regen-001.md", None, None, ".sentinel/state/regeneration/regen-001.md"),
            ("07_changes/source_log.md", None, None, "2_work/sources/source_log.md"),
            ("07_changes/metabolism_log.md", None, None, "2_work/sync_reports/metabolism_log.md"),
            ("01_discovery/contradictions.md", None, None, "2_work/contradictions.md"),
            ("01_discovery/glossary.json", None, None, ".sentinel/state/discovery/glossary.json"),
            ("01_discovery/change_analyses/a.json", None, None, ".sentinel/state/discovery/change_analyses/a.json"),
            ("01_discovery/CHG-002/gaps.md", None, None, "4_changes/CHG-002/2_work/gaps.md"),
            ("02_requirements/project-brief.md", None, None, "3_deliverables/brief/project-brief.md"),
            ("02_requirements/brief_compile_report.json", None, None, ".sentinel/state/brief/brief_compile_report.json"),
            ("02_requirements/CHG-002/project-brief.md", None, None, "4_changes/CHG-002/3_deliverables/brief/project-brief.md"),
            ("03_specs/prd.md", None, None, "3_deliverables/prd/prd.md"),
            ("03_specs/units/SPEC-U-001.md", None, None, "3_deliverables/specs/units/SPEC-U-001.md"),
            ("03_specs/self_review/r.md", None, None, "2_work/self_review/r.md"),
            ("03_specs/CHG-002/specs.md", None, None, "4_changes/CHG-002/3_deliverables/specs/specs.md"),
            ("04_backlog/US-001.md", None, None, "3_deliverables/backlog/US-001.md"),
            ("04_backlog/refinements/r.md", None, None, "2_work/refinements/r.md"),
            ("04_backlog/refinements/r.json", None, None, ".sentinel/state/refinements/r.json"),
            ("04_backlog/CHG-002/SLICE-PLAN.md", None, None, "4_changes/CHG-002/3_deliverables/backlog/SLICE-PLAN.md"),
            ("05_quality/TC-001.md", None, None, "3_deliverables/tests/TC-001.md"),
            ("05_quality/backlog_readiness_audit.md", None, None, "2_work/quality/backlog_readiness_audit.md"),
            ("06_traceability/traceability_matrix.md", None, None, "3_deliverables/traceability/traceability_matrix.md"),
            ("06_traceability/id_registry.json", None, None, ".sentinel/state/id_registry.json"),
            ("06_traceability/command_protocol_log.md", None, None, ".sentinel/state/command_protocol_log.md"),
            ("06_traceability/health_report.md", None, None, "2_work/health/health_report.md"),
            ("08_context_packs/views/gaps.html", None, None, "3_deliverables/views/gaps.html"),
            ("08_context_packs/exports/gaps-interview.md", None, None, "3_deliverables/exports/gaps-interview.md"),
            ("08_context_packs/exports/CHG-002-project-brief.md", None, None,
             "4_changes/CHG-002/3_deliverables/brief/sealed/CHG-002-project-brief.md"),
            ("08_context_packs/requests/technology_context_request.md", None, None,
             "2_work/context_requests/technology_context_request.md"),
            ("08_context_packs/synthetic/d.csv", None, None, "3_deliverables/synthetic/d.csv"),
            ("08_context_packs/discovery_focus.json", None, None, ".sentinel/cache/packs/discovery_focus.json"),
            ("08_context_packs/CHG-002/backlog_report.json", None, None,
             ".sentinel/state/changes/CHG-002/backlog/backlog_report.json"),
            ("memory.lancedb/memory.json", None, None, ".sentinel/cache/memory/memory.json"),
            ("state.json", None, None, ".sentinel/state/state.json"),
            (".sentinel/themes/x.css", None, None, ".sentinel/cache/themes/x.css"),
            (".sentinel/state.json.bak", None, None, ".sentinel/state/state.json.bak"),
            (".series_work/r1/x", None, None, ".sentinel/cache/series/r1/x"),
            ("04_backlog/r1/US-001.md", None, None, "3_deliverables/releases/R1/backlog/US-001.md"),
        ]
        for path, row, change_of, expected in cases:
            with self.subTest(path=path, row=row):
                self.assertEqual(layout.legacy_to_new(path, row, change_of), expected)
        self.assertIsNone(layout.legacy_to_new("07_changes/odd.md"))
        # spec §9: a change request goes to the row's change; with no change known it is unmapped (reported), never guessed
        self.assertIsNone(layout.legacy_to_new("00_raw/09_request/r.md"))
        self.assertIsNone(layout.legacy_to_new("00_raw/09_request/r.md", None, lambda p: None))
        self.assertEqual(layout.unmapped_path("07_changes/odd.md"), "2_work/unmapped/07_changes/odd.md")

    def test_legacy_to_new_covers_legacy_047(self) -> None:
        manifest = json.loads((FIXTURE / "00_raw" / "source_manifest.json").read_text(encoding="utf-8"))
        state = json.loads((FIXTURE / "state.json").read_text(encoding="utf-8"))
        prefix = f"workspaces/{state['project_id']}/"
        rows = {copy[len(prefix):]: row for row in manifest["registry"] for copy in row.get("copies", [])
                if copy.startswith(prefix)}
        owner = {}
        for change_id, change in (state.get("changes") or {}).items():
            for path in [change.get("source"), *(change.get("responses") or [])]:
                if path:
                    owner[path] = change_id
        files = sorted(p.relative_to(FIXTURE).as_posix() for p in FIXTURE.rglob("*") if p.is_file())
        self.assertGreater(len(files), 90)
        for path in files:
            with self.subTest(path=path):
                new = layout.legacy_to_new(path, rows.get(path), owner.get)
                self.assertIsNotNone(new)
                self.assertFalse(new.startswith(layout.UNMAPPED_DIR), new)
                self.assertFalse(layout._LEGACY_TOP_RE.match(new), new)
        self.assertEqual(layout.legacy_to_new("00_raw/09_request/change_modify_request_en.md",
                                              rows.get("00_raw/09_request/change_modify_request_en.md"), owner.get),
                         "4_changes/CHG-002/1_sources/request/change_modify_request_en.md")
        self.assertEqual(layout.legacy_to_new("07_changes/00_client_responses/answers_alta_en.md",
                                              rows.get("07_changes/00_client_responses/answers_alta_en.md"), owner.get),
                         "1_sources/answers/answers_alta_en.md")
        self.assertEqual(layout.legacy_to_new("07_changes/00_client_responses/change_modify_scope_en.md", None, owner.get),
                         "4_changes/CHG-002/1_sources/answers/change_modify_scope_en.md")


class TestV2Paths(unittest.TestCase):
    def test_the_change_prefix_matches_in_any_letter_case(self) -> None:
        """Task 1 minor: `4_Changes/chg-001/` (a Windows citation) is a change folder for every path helper."""
        path = "4_Changes/chg-001/1_Sources/Technology/x.md"
        self.assertEqual(layout.kind_for_path(path), "technology")
        self.assertEqual(layout.change_for_path(path), "CHG-001")
        self.assertTrue(layout.is_own_artifact("4_CHANGES/CHG-001/2_Work/gaps.md"))
        self.assertFalse(layout.is_own_artifact("4_CHANGES/CHG-001/1_sources/request/r.md"))

    def test_kind_for_path(self) -> None:
        self.assertEqual(layout.kind_for_path("1_sources/technology/api.yaml"), "technology")
        self.assertEqual(layout.kind_for_path("1_sources/notes.md"), "unsorted")
        self.assertEqual(layout.kind_for_path("1_sources/foo/x.md"), "unsorted")
        self.assertEqual(layout.kind_for_path("4_changes/CHG-001/1_sources/request/r.md"), "request")
        self.assertEqual(layout.kind_for_path("workspaces/COMPRAS/projects/PROV_ALTA/1_sources/design/p.html"), "design")
        self.assertEqual(layout.kind_for_path("1_sources\\regulations\\norma.md"), "regulations")
        self.assertEqual(layout.kind_for_path("1_Sources/Technology/x.md"), "technology")
        self.assertEqual(layout.kind_for_path("4_changes/chg-001/1_sources/Request/r.md"), "request")
        self.assertIsNone(layout.kind_for_path("2_work/gaps.md"))

    def test_is_own_artifact(self) -> None:
        for path in ("2_work/gaps.md", "3_deliverables/brief/project-brief.md", "4_changes/CHG-001/2_work/gaps.md",
                     "4_changes/CHG-001/3_deliverables/specs/specs.md", ".sentinel/state/state.json",
                     "workspaces/_own/projects/PROV_ALTA/2_work/decisions.md", "4_changes/chg-001/2_Work/gaps.md",
                     ".Sentinel/State/state.json"):
            with self.subTest(path=path):
                self.assertTrue(layout.is_own_artifact(path))
        for path in ("1_sources/technology/sad.md", "4_changes/CHG-001/1_sources/request/r.md", "1_sources/notes.md"):
            with self.subTest(path=path):
                self.assertFalse(layout.is_own_artifact(path))

    def test_rewrite_paths_forms(self) -> None:
        text = ("see workspaces/PROV_ALTA/01_discovery/gaps.md, workspaces\\PROV_ALTA\\01_discovery\\gaps.md and "
                "C:/x/workspaces/PROV_ALTA/03_specs/prd.md; also `01_discovery/gaps.md` and "
                "`02_requirements/requirements.md#normalized-requirements-ears`. Lost: 00_raw/99_misc/x.md.")
        out, unmapped = layout.rewrite_paths(text, layout.legacy_to_new, "PROV_ALTA", "_own")
        self.assertIn("see workspaces/_own/projects/PROV_ALTA/2_work/gaps.md,", out)
        self.assertEqual(out.count("workspaces/_own/projects/PROV_ALTA/2_work/gaps.md"), 2)
        self.assertIn("C:/x/workspaces/_own/projects/PROV_ALTA/3_deliverables/prd/prd.md;", out)
        self.assertIn("`2_work/gaps.md`", out)
        self.assertIn("`3_deliverables/brief/requirements.md#normalized-requirements-ears`.", out)
        self.assertIn("00_raw/99_misc/x.md.", out)
        self.assertEqual(unmapped, ["00_raw/99_misc/x.md"])

    def test_rewrite_paths_keeps_other_projects_and_json_escapes(self) -> None:
        text = json.dumps({"a": "C:\\w\\workspaces\\PROV_ALTA\\00_raw\\02_Technology_Context\\sad.md",
                           "b": "workspaces/PROV_PORTAL/01_discovery/gaps.md",
                           "c": "workspaces/COMPRAS/projects/PROV_ALTA/state.json"})
        out, unmapped = layout.rewrite_paths(text, layout.legacy_to_new, "PROV_ALTA", "COMPRAS")
        data = json.loads(out)
        self.assertEqual(data["a"], "C:/w/workspaces/COMPRAS/projects/PROV_ALTA/1_sources/technology/sad.md")
        self.assertEqual(data["b"], "workspaces/PROV_PORTAL/01_discovery/gaps.md")
        self.assertEqual(data["c"], "workspaces/COMPRAS/projects/PROV_ALTA/.sentinel/state/state.json")
        self.assertEqual(unmapped, [])

    def test_rewrite_paths_boundary_and_case(self) -> None:
        text = ("myworkspaces/PROV_ALTA/01_discovery/gaps.md | C:\\x\\Workspaces\\prov_alta\\01_discovery\\gaps.md | "
                "D:/y/workspaces/PROV_ALTA/04_backlog/US-001.md")
        out, unmapped = layout.rewrite_paths(text, layout.legacy_to_new, "PROV_ALTA", "_own")
        self.assertEqual(out, "myworkspaces/PROV_ALTA/01_discovery/gaps.md | "
                              "C:/x/workspaces/_own/projects/PROV_ALTA/2_work/gaps.md | "
                              "D:/y/workspaces/_own/projects/PROV_ALTA/3_deliverables/backlog/US-001.md")
        self.assertEqual(unmapped, [])

    def test_change_ids_in_any_case(self) -> None:
        with layout.active("legacy"):
            self.assertEqual(layout.rel("gaps", change="chg-002"), "01_discovery/CHG-002/gaps.md")
        self.assertEqual(layout.key_for_legacy("03_specs/chg-002/specs.md"), ("specs", "CHG-002", None, None))
        with layout.active("v2"):
            self.assertEqual(layout.rel("gaps", change="chg-002"), "4_changes/CHG-002/2_work/gaps.md")
        with self.assertRaises(layout.LayoutError):
            layout.rel("raw_input_media", name="acta.md")

    def test_is_legacy_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspaces"
            flat = root / "PROV_ALTA"
            flat.mkdir(parents=True)
            self.assertFalse(layout.is_legacy_workspace(flat))  # nothing there yet
            (flat / "state.json").write_text("{}", encoding="utf-8")  # injects: no command writes v2 state yet
            self.assertTrue(layout.is_legacy_workspace(flat))
            v2 = root / "_own" / "projects" / "PROV_PORTAL"
            (v2 / ".sentinel" / "state").mkdir(parents=True)
            state = v2 / ".sentinel" / "state" / "state.json"
            state.write_text(json.dumps({"layout_version": 3}), encoding="utf-8")  # injects: no command writes v2 state yet
            self.assertFalse(layout.is_legacy_workspace(v2))
            # another size than before: read_json caches by mtime and size
            state.write_text(json.dumps({"layout_version": 1, "project_id": "PROV_PORTAL"}), encoding="utf-8")  # injects: no command writes v2 state yet
            self.assertTrue(layout.is_legacy_workspace(v2))
            state.write_text(json.dumps({"layout_version": 2, "project_id": "PROV_PORTAL", "x": 1}), encoding="utf-8")  # injects: no command writes layout 2 any more
            self.assertTrue(layout.is_legacy_workspace(v2))  # R-b: layout 2 runs only what leads to /migrate
            self.assertEqual(layout.workspace_layout_version(v2), 2)
            moved = root / "LAB"
            (moved / ".sentinel" / "state").mkdir(parents=True)
            (moved / ".sentinel" / "state" / "state.json").write_text(json.dumps({"layout_version": 3}), encoding="utf-8")  # injects: no command writes v2 state yet
            self.assertTrue(layout.is_legacy_workspace(moved))  # a v2 project straight under workspaces/
            self.assertTrue(layout.is_legacy_workspace(FIXTURE))


def _client(root: Path, name: str) -> Path:
    """A client folder with its marker (what `/init --client` will write; no command writes it in R-a yet)."""
    marker = root / "workspaces" / name / layout.CLIENT_MARKER
    marker.parent.mkdir(parents=True)
    marker.write_text(json.dumps({"client": name}), encoding="utf-8")
    return root / "workspaces" / name


class TestWorkspaceResolution(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        forget_workspace()
        self._tmp.cleanup()

    def test_flat_workspace_in_legacy(self) -> None:
        from sentinel.workspace import ensure_workspace

        with layout.active("legacy"):
            base = ensure_workspace("PROV_ALTA", self.root)
        self.assertEqual(base, self.root / "workspaces" / "PROV_ALTA")
        self.assertEqual(workspace_path("PROV_ALTA", self.root), base)
        self.assertEqual(project_client("PROV_ALTA", self.root), layout.DEFAULT_CLIENT)

    def test_creation_path_follows_the_active_layout(self) -> None:
        with layout.active("legacy"):
            self.assertEqual(workspace_path("PROV_ALTA", self.root), self.root / "workspaces" / "PROV_ALTA")
        with layout.active("v2"):
            self.assertEqual(workspace_path("PROV_ALTA", self.root),
                             self.root / "workspaces" / "_own" / "projects" / "PROV_ALTA")
        # a miss is not cached: the project found later wins
        nested = self.root / "workspaces" / "_own" / "projects" / "PROV_ALTA"
        nested.mkdir(parents=True)
        self.assertEqual(workspace_path("PROV_ALTA", self.root), nested)

    def test_project_under_a_client(self) -> None:
        client = _client(self.root, "COMPRAS")
        project = client / "projects" / "PROV_PORTAL"
        project.mkdir(parents=True)
        self.assertEqual(workspace_path("PROV_PORTAL", self.root), project)
        self.assertEqual(project_client("PROV_PORTAL", self.root), "COMPRAS")
        self.assertEqual(client_path("COMPRAS", self.root), client)
        self.assertEqual(workspace_path_for("PROV_PORTAL", "COMPRAS", self.root), project)

    def test_a_folder_without_the_marker_is_not_a_client(self) -> None:
        (self.root / "workspaces" / "OTRO" / "projects" / "PROV_PORTAL").mkdir(parents=True)
        self.assertEqual(workspace_path("PROV_PORTAL", self.root),
                         self.root / "workspaces" / layout.DEFAULT_CLIENT / "projects" / "PROV_PORTAL")
        self.assertEqual(project_client("PROV_PORTAL", self.root), layout.DEFAULT_CLIENT)

    def test_a_client_project_wins_over_a_flat_folder(self) -> None:
        from sentinel.workspace import ensure_workspace

        with layout.active("legacy"):
            ensure_workspace("PROV_ALTA", self.root)  # a flat 0.5x folder
        forget_workspace("PROV_ALTA")
        project = _client(self.root, "COMPRAS") / "projects" / "PROV_ALTA"
        project.mkdir(parents=True)
        self.assertEqual(workspace_path("PROV_ALTA", self.root), project)

    def test_hits_are_cached_until_forget_workspace(self) -> None:
        old = self.root / "workspaces" / "_own" / "projects" / "PROV_ALTA"
        old.mkdir(parents=True)
        self.assertEqual(workspace_path("PROV_ALTA", self.root), old)
        new = _client(self.root, "COMPRAS") / "projects" / "PROV_ALTA"
        new.parent.mkdir(parents=True, exist_ok=True)
        old.rename(new)
        self.assertEqual(workspace_path("PROV_ALTA", self.root), old)  # a hit stays until the mover forgets it
        forget_workspace("PROV_ALTA")
        self.assertEqual(workspace_path("PROV_ALTA", self.root), new)

    def test_validate_project_id_across_clients(self) -> None:
        from sentinel.workspace import ensure_workspace

        project = _client(self.root, "COMPRAS") / "projects" / "PROV_PORTAL"
        project.mkdir(parents=True)
        ensure_workspace("PROV_ALTA", self.root)
        self.assertEqual(validate_project_id("PROV_PORTAL", self.root), "PROV_PORTAL")
        self.assertEqual(validate_project_id("PROV_ALTA", self.root), "PROV_ALTA")
        with self.assertRaisesRegex(InvalidProjectId, "letter case"):
            validate_project_id("prov_portal", self.root)  # an id is unique across clients, in letter case too
        with self.assertRaisesRegex(InvalidProjectId, "letter case"):
            validate_project_id("prov_alta", self.root)
        self.assertEqual(validate_project_id("NUEVO", self.root), "NUEVO")

    def test_relative_and_citation_read_both_prefixes(self) -> None:
        from sentinel.workspace import ensure_workspace

        project = _client(self.root, "COMPRAS") / "projects" / "PROV_PORTAL"
        project.mkdir(parents=True)
        with layout.active("legacy"):
            ensure_workspace("PROV_ALTA", self.root)  # a flat 0.5x folder
        forget_workspace("PROV_ALTA")
        nested_cite = "workspaces/COMPRAS/projects/PROV_PORTAL"
        for value in (f"{nested_cite}/2_work/gaps.md", "workspaces/PROV_PORTAL/2_work/gaps.md",
                      (project / "2_work" / "gaps.md").as_posix(), "D:/old/workspaces/PROV_PORTAL/2_work/gaps.md",
                      "D:\\other\\workspaces\\COMPRAS\\projects\\PROV_PORTAL\\2_work\\gaps.md", "2_work/gaps.md"):
            self.assertEqual(workspace_relative("PROV_PORTAL", value, self.root), "2_work/gaps.md", value)
            self.assertEqual(workspace_citation("PROV_PORTAL", value, self.root), f"{nested_cite}/2_work/gaps.md", value)
        self.assertEqual(workspace_absolute("PROV_PORTAL", "workspaces/PROV_PORTAL/2_work/gaps.md", self.root),
                         (project / "2_work" / "gaps.md").as_posix())
        # a flat 0.5x project reads a citation under a client too, and cites itself flat
        for value in ("workspaces/PROV_ALTA/01_discovery/gaps.md",
                      "workspaces/COMPRAS/projects/PROV_ALTA/01_discovery/gaps.md",
                      "C:/x/workspaces/COMPRAS/projects/PROV_ALTA/01_discovery/gaps.md"):
            self.assertEqual(workspace_citation("PROV_ALTA", value, self.root), "workspaces/PROV_ALTA/01_discovery/gaps.md")
        # another project's citation is not stripped
        self.assertEqual(workspace_relative("PROV_PORTAL", "workspaces/COMPRAS/projects/PROV_ALTA/x.md", self.root),
                         "workspaces/COMPRAS/projects/PROV_ALTA/x.md")

    def test_a_relative_root_does_not_follow_chdir(self) -> None:
        import os

        first, second = self.root / "a", self.root / "b"
        for base in (first, second):
            (base / "workspaces" / "_own" / "projects" / "PROV_ALTA").mkdir(parents=True)
        (second / "workspaces" / "_own").rename(second / "workspaces" / "_moved")
        _client(second, "COMPRAS")
        (second / "workspaces" / "_moved" / "projects").rename(second / "workspaces" / "COMPRAS" / "projects")
        old = Path.cwd()
        try:
            os.chdir(first)
            self.assertEqual(workspace_path("PROV_ALTA", Path(".")), Path(".") / "workspaces" / "_own" / "projects" / "PROV_ALTA")
            os.chdir(second)
            self.assertEqual(project_client("PROV_ALTA", Path(".")), "COMPRAS")
        finally:
            os.chdir(old)

    def test_nested_release_mirror_last_segment_wins(self) -> None:
        mirror = "D:/a/workspaces/COMPRAS/projects/PROV_PORTAL/.series_work/r1/workspaces/COMPRAS/projects/PROV_PORTAL/x/b.md"
        self.assertEqual(workspace_relative("PROV_PORTAL", mirror, self.root), "x/b.md")

    def test_invalid_json_names_the_project_under_a_client(self) -> None:
        state = self.root / "workspaces" / "COMPRAS" / "projects" / "PROV_PORTAL" / layout.rel("state")
        error = InvalidJsonFile(state, ValueError("boom"))
        self.assertIn("in workspace PROV_PORTAL", str(error))
        self.assertIn("workspaces/COMPRAS/projects/PROV_PORTAL/", error.next_step)


class TestDerivedFromTheTable(unittest.TestCase):
    def test_workspace_dirs_come_from_layout(self) -> None:
        from sentinel.workspace import WORKSPACE_DIRS

        self.assertEqual(WORKSPACE_DIRS, layout.init_dirs())
        self.assertTrue(all(not layout._LEGACY_TOP_RE.match(path) for path in layout.init_dirs()))
        with layout.active("legacy"):
            self.assertEqual(layout.init_dirs(), list(dict.fromkeys(layout.rel(key) for key in layout.INIT_DIR_KEYS)))

    def test_governed_globs_match_layout(self) -> None:
        """R2: governed_artifacts keeps literal globs (the deny hook loads it without the package); they must be the
        layout's own paths in v2 (Task 9), plus the same artifacts in the 0.5x layout until /migrate."""
        from sentinel.governed_artifacts import LEGACY_GOVERNED_ARTIFACTS, WORKSPACE_GLOBS

        expected = (layout.rel("gaps"), layout.rel("requirements"), layout.rel("brief"), layout.rel("prd").rsplit("/", 1)[0] + "/*.md",
                    layout.rel("specs_dir") + "/*.md", layout.rel("backlog_dir") + "/*.md",
                    layout.rel("backlog_dir", change="CHG-001").replace("CHG-001", "CHG-*") + "/*.md",  # R-b: an open change's stories
                    # rel-061 D-6: a change's gaps, brief, PRD and specs
                    *(path.replace("CHG-001", "CHG-*") for path in (
                        layout.rel("gaps", change="CHG-001"), layout.rel("brief", change="CHG-001"),
                        layout.rel("prd", change="CHG-001").rsplit("/", 1)[0] + "/*.md",
                        layout.rel("specs_dir", change="CHG-001") + "/*.md")))
        self.assertEqual(WORKSPACE_GLOBS, expected)
        with layout.active("legacy"):
            legacy = (layout.rel("gaps"), layout.rel("requirements"), layout.rel("brief"),
                      layout.rel("specs_dir") + "/*.md", layout.rel("backlog_dir") + "/*.md")
        self.assertEqual(tuple(glob for glob, _ in LEGACY_GOVERNED_ARTIFACTS), legacy)

    def test_language_sensitive_dirs_match_layout(self) -> None:
        """R2 again: the hook's language reminder folders are literals in governed_artifacts (no sentinel.core import)."""
        from sentinel.governed_artifacts import LANGUAGE_SENSITIVE_DIRS

        expected = (layout.rel("discovery_dir"), layout.rel("requirements_dir"), layout.DOORS[3])
        self.assertEqual(LANGUAGE_SENSITIVE_DIRS, expected)

    def test_hooks_logic_does_not_import_core(self) -> None:
        import ast

        source = (Path(__file__).resolve().parent.parent / "sentinel" / "hooks_logic.py").read_text(encoding="utf-8")
        modules = [node.module or "" for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom)]
        self.assertFalse([module for module in modules if module == "core" or module.startswith("core.")], modules)


class TestProjectAudit(unittest.TestCase):
    """IMP-431: only the project's audit counts as the project audit; a change's audit (its change form) does not."""

    def _has(self, path: str) -> bool:
        from sentinel.validation import _project_has_audit

        with tempfile.TemporaryDirectory() as tmp:
            graph = {"nodes": [{"type": "backlog_readiness_audit", "path": path}]}
            return _project_has_audit("PROV_ALTA", Path(tmp) / "workspaces" / "PROV_ALTA", graph)

    def test_legacy(self) -> None:
        with layout.active("legacy"):
            self.assertTrue(self._has(layout.rel("readiness_audit")))
            self.assertTrue(self._has("D:/old/workspaces/PROV_ALTA/" + layout.rel("readiness_audit")))
            self.assertFalse(self._has(layout.rel("readiness_audit", change="CHG-001")))

    def test_v2_change_audit_is_not_the_project_audit(self) -> None:
        with layout.active("v2"):
            self.assertEqual(layout.rel("readiness_audit", change="CHG-001"),
                             "4_changes/CHG-001/2_work/quality/backlog_readiness_audit.md")
            self.assertTrue(self._has("2_work/quality/backlog_readiness_audit.md"))
            self.assertFalse(self._has("4_changes/CHG-001/2_work/quality/backlog_readiness_audit.md"))
            self.assertFalse(self._has("workspaces/PROV_ALTA/4_changes/CHG-001/2_work/quality/backlog_readiness_audit.md"))


class TestFolderName(unittest.TestCase):
    def test_last_segment_of_the_active_form(self) -> None:
        with layout.active("legacy"):
            self.assertEqual(layout.folder_name("raw_baseline"), "06_baseline")
            self.assertEqual(layout.folder_name("meetings_dir"), "01_meetings")
        with layout.active("v2"):
            self.assertEqual(layout.folder_name("meetings_dir"), "meetings")


if __name__ == "__main__":
    unittest.main()
