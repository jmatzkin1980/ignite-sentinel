"""H29a R-a (0.55.0), Task 10c: agent working files are never sources (spec 3.4, SC-14) and the Sentinel readings group.

- The analyses an agent submits (annotate, challenge, scrutinize, extract, compose, refine-backlog) never get an F-NN row
  and are kept under `.sentinel/` (cache, or state when a later command re-reads them: B9).
- A cross-read keeps its `crossed` row; its file lives in `2_work/crosses/`, the claims an agent drafts in
  `.sentinel/cache/crosses/`. The harvest keeps its `harvested` row in `2_work/harvest/` and the scan never registers it.
- `/sources` and `/status` list those rows in a `sentinel_readings` group, apart from `client_evidence`.
- Review Focus 5: after a clean clone (the cache is ignored, so it is gone) the commands that re-read a payload still work.

Expected paths are v2 literals (`workspaces/_own/projects/PROV_ALTA/...`); synthetic Compras domain only.
"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

from tests.guide_paths import ROOT
from tests.h29a_support import PA, JsonBackend, files_under, ok, project_dir, row_paths, row_with_path
from tests.helpers import IDS_SCOPE_ANSWER, SnapshotWorkspaceCase, build_matured_workspace, complete_extraction, gap_acceptance_answer

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

RAW = """# Alta de proveedores

Objective: let the purchasing team register new suppliers before the first purchase order.

Users: purchasing analysts.

In scope: supplier registration form with tax id validation. Out of scope: payments to suppliers.

Metric: reduce supplier onboarding time by 30 percent in the first release month.
"""
EARS = "When a purchasing analyst submits a supplier with a valid tax id, the system shall register the supplier."
OBJECTIVE = "Objective: let the purchasing team register new suppliers before the first purchase order."

HARVEST = """# Harvest

## B0 Inventory
- repo: compras-api — services/compras

## B1 Architecture
- [HECHO compras-api:src/app.py] La API de compras es una app Flask.
"""

FIXTURES = ROOT / "tests" / "fixtures" / "change_crosses"


def registry() -> list[dict]:
    return ok("sources", PA).json["registry"]


def via(row: dict) -> list[str]:
    return [str(event.get("via")) for event in row.get("events") or []]


def wipe_cache(base: Path) -> None:
    """What a clean clone leaves: `.sentinel/cache/` is git-ignored, so it is not there."""
    shutil.rmtree(base / ".sentinel" / "cache", ignore_errors=True)
    assert not (base / ".sentinel" / "cache").exists()


def write_json(path: Path, payload: dict) -> Path:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def compose_payload(text: str) -> dict:
    return {"blocks": [{"section": "1", "paragraphs": [{"text": text, "citations": [OBJECTIVE]}]}]}


def refine_payload(proposal_id: str, recommendation: str) -> dict:
    return {"proposals": [{
        "id": proposal_id, "kind": "reslice", "target_stories": ["US-001"], "source_units": ["SPEC-U-001"],
        "slicing_pattern": "Data / External Dependency", "recommendation": recommendation,
        "rationale": "The Spec Unit names the tax id validation as the observable trigger and response.",
        "citations": [EARS],
    }]}


def gap(gap_id: str, lens: str, **extra: str) -> dict:
    return {"id": gap_id, "lens": lens, "severity": "medium", "evidence": "tax id validation",
            "question": "Which tax id formats must the supplier registration accept?", **extra}


class MaturedProject(SnapshotWorkspaceCase):
    """PROV_ALTA built once to its backlog; each test gets a fresh copy."""

    @classmethod
    def build_workspace(cls) -> None:
        build_matured_workspace(PA, RAW, gap_acceptance_answer(EARS))

    @property
    def base(self) -> Path:
        return project_dir(PA)

    def test_agent_payloads_never_get_rows(self) -> None:
        """annotate, challenge, scrutinize, compose, refine-backlog: same rows before and after, payload under `.sentinel/`."""
        base = self.base
        cache = base / ".sentinel" / "cache"
        runs = (  # compose and refine first: the open questions the others add could block them
            ("compose", write_json(self.temp / "compose-a.json", compose_payload(
                "The registration is meant to have each new supplier ready before the first purchase order.")),
             cache / "compositions" / "compose-a.json"),
            ("refine-backlog", write_json(self.temp / "refine-a.json", refine_payload(
                "PROV_ALTA-001", "Keep this story focused on the tax id validation of a new supplier.")),
             cache / "refinements" / "refine-a.json"),
            ("annotate", write_json(self.temp / "annotate-a.json", {"gaps": [gap("GAP-TAX-ID-FORMATS", "technical")]}),
             cache / "annotations" / "annotate-a.json"),
            ("challenge", write_json(self.temp / "challenge-a.json", {"gaps": [gap(
                "GAP-SUPPLIER-AUDIT", "compliance", technique="pre-mortem",
                question="Which audit trail must a rejected supplier registration keep?")]}),
             cache / "challenges" / "challenge-a.json"),
            ("scrutinize", write_json(self.temp / "scrutiny-a.json", {"gaps": [gap(
                "GAP-SCRUTINY-TAX-ID", "technical", finding_type="unstated-assumption",
                description="The raw requirement names a tax id validation without its rules.",
                question="Which rules decide that a supplier tax id is valid?")]}),
             cache / "scrutiny" / "scrutiny-a.json"),
        )
        for command, payload, stored in runs:
            with self.subTest(command=command):
                before = registry()
                ok(command, PA, "--source", str(payload))
                self.assertEqual(len(registry()), len(before), command)
                self.assertTrue(stored.is_file(), (command, files_under(base / ".sentinel")))
                self.assertIsNone(row_with_path(registry(), payload.name), command)
        work = files_under(base / "2_work")
        self.assertFalse([n for n in work if n.endswith(("compose-a.json", "refine-a.json"))], work)
        self.assertFalse(list((base / ".sentinel" / "state").rglob("compose-a.json")))
        self.assertFalse(list((base / ".sentinel" / "state").rglob("refine-a.json")))

    def test_self_review_and_feedback_payloads_stay_in_the_cache(self) -> None:
        """The other agent channels follow the same rule (B9: re-read by no command)."""
        base = self.base
        before = len(registry())
        review = write_json(self.temp / "review-a.json", {"gaps": [gap("GAP-SELF-TAX-ID", "technical")], "decisions": []})
        ok("self-review", PA, "--source", str(review))
        self.assertTrue((base / ".sentinel" / "cache" / "self_review" / "review-a.json").is_file())
        self.assertFalse((base / "2_work" / "self_review" / "review-a.json").exists())
        feedback = write_json(self.temp / "feedback-a.json", {"findings": [{
            "id": "IFB-001", "type": "gap", "gap_id": "GAP-FEEDBACK-TAX-ID-SANDBOX", "story": "US-001",
            "acceptance_criteria": "AC-001-01", "source_units": ["SPEC-U-001"],
            "summary": "Implementation found that the tax id service needs a sandbox account the story does not name.",
            "evidence": "The tax id validation test fails because the service rejects calls without a sandbox account.",
            "source": "implementation test run", "mark_stale": False,
        }]})
        ok("implementation-feedback", PA, "--source", str(feedback))
        self.assertTrue((base / ".sentinel" / "cache" / "implementation_feedback" / "feedback-a.json").is_file())
        self.assertFalse(list((base / ".sentinel" / "state").rglob("feedback-a.json")))
        self.assertFalse(list((base / "2_work").rglob("feedback-a.json")))
        self.assertEqual(len(registry()), before)

    def test_rerun_after_cache_wiped_compose_and_refine(self) -> None:
        """Review Focus 5: the accepted blocks and refinements are state; a second run after a clean clone merges with them."""
        base = self.base
        ok("compose", PA, "--source", str(write_json(self.temp / "c1.json", compose_payload(
            "The registration is meant to have each new supplier ready before the first purchase order."))))
        ok("refine-backlog", PA, "--source", str(write_json(self.temp / "r1.json", refine_payload(
            "PROV_ALTA-001", "Keep this story focused on the tax id validation of a new supplier."))))
        wipe_cache(base)
        ok("compose", PA, "--source", str(write_json(self.temp / "c2.json", compose_payload(
            "Purchasing analysts register the supplier so the first purchase order does not wait."))))
        ok("refine-backlog", PA, "--source", str(write_json(self.temp / "r2.json", refine_payload(
            "PROV_ALTA-002", "Split the tax id validation from the supplier contact data."))))
        blocks = json.loads((base / ".sentinel" / "state" / "compositions" / "accepted_blocks.json").read_text(encoding="utf-8"))
        self.assertEqual(len(blocks), 2, blocks)
        refinements = json.loads((base / ".sentinel" / "state" / "refinements" / "accepted_refinements.json").read_text(encoding="utf-8"))
        self.assertEqual({r["id"] for r in refinements}, {"PROV_ALTA-001", "PROV_ALTA-002"})
        prd = (base / "3_deliverables" / "prd" / "prd.md").read_text(encoding="utf-8")
        self.assertIn("ready before the first purchase order", prd)
        self.assertIn("does not wait", prd)


class ChangeReadings(SnapshotWorkspaceCase):
    """PROV_ALTA with a change request CHG-001 whose scope is answered, ready for its cross-reads."""

    @classmethod
    def build_workspace(cls) -> None:
        shutil.copy(FIXTURES / "pedido_contradiccion.md", Path.cwd() / "pedido.md")
        Path("scope.md").write_text(IDS_SCOPE_ANSWER, encoding="utf-8")
        ok("init", PA)
        ok("ingest", PA, "--source", "pedido.md", "--change")
        ok("resolve-gaps", PA, "--source", "scope.md", "--change", "CHG-001")

    @property
    def base(self) -> Path:
        return project_dir(PA)

    def request_row(self) -> dict:
        row = row_with_path(registry(), "4_changes/CHG-001/1_sources/request/pedido.md")
        self.assertIsNotNone(row, [row_paths(r) for r in registry()])
        return row

    def draft_claims(self) -> Path:
        """The agent drafts its claims in the cache scratch folder of the change's cross-reads."""
        scratch = self.base / ".sentinel" / "cache" / "changes" / "CHG-001" / "crosses"
        scratch.mkdir(parents=True, exist_ok=True)
        text = (FIXTURES / "cruce_contradicciones.md").read_text(encoding="utf-8").replace("F-PED", self.request_row()["id"])
        path = scratch / "cruce.md"
        path.write_text(text, encoding="utf-8")
        return path

    def cross(self) -> dict:
        before = {r["id"] for r in registry()}
        ok("cross", PA, "--change", "CHG-001", "--kind", "contradicciones", "--claims", str(self.draft_claims()))
        new = [r for r in registry() if r["id"] not in before]
        self.assertEqual(len(new), 1, [(r["id"], via(r)) for r in new])
        return new[0]

    def harvest(self) -> dict:
        before = {r["id"] for r in registry()}
        (self.temp / "harvest.md").write_text(HARVEST, encoding="utf-8")
        ok("harvest", PA, "--source", str(self.temp / "harvest.md"), "--change", "CHG-001")
        new = [r for r in registry() if r["id"] not in before]
        self.assertEqual(len(new), 1, [(r["id"], via(r)) for r in new])
        return new[0]

    def test_cross_file_in_2_work_claims_in_cache(self) -> None:
        """The `crossed` row points at `2_work/crosses/`; the claims scratch stays in `.sentinel/cache/crosses/`, unregistered."""
        row = self.cross()
        self.assertEqual(via(row)[0], "crossed")
        self.assertTrue(any("4_changes/CHG-001/2_work/crosses/001-cruce.md" in p for p in row_paths(row)), row_paths(row))
        self.assertTrue((self.base / "4_changes" / "CHG-001" / "2_work" / "crosses" / "001-cruce.md").is_file())
        self.assertTrue((self.base / ".sentinel" / "cache" / "changes" / "CHG-001" / "crosses" / "cruce.md").is_file())
        self.assertFalse(list((self.base / ".sentinel" / "state").rglob("*cruce.md")))
        self.assertTrue((self.base / ".sentinel" / "state" / "changes" / "CHG-001" / "crosses" / "contradicciones.json").is_file())
        rows = len(registry())
        ok("sync", PA)  # the scan reads 1_sources/ only: neither the reading nor the scratch becomes a source
        self.assertEqual(len(registry()), rows)

    def test_harvest_in_2_work(self) -> None:
        """The `harvested` row lives in `2_work/harvest/`; a bare `/sync` never registers it again."""
        row = self.harvest()
        self.assertEqual(via(row)[0], "harvested")
        self.assertTrue(any(p.endswith("2_work/harvest/harvest.md") for p in row_paths(row)), row_paths(row))
        self.assertTrue((self.base / "2_work" / "harvest" / "harvest.md").is_file())
        self.assertFalse([n for n in files_under(self.base / "1_sources") if n.endswith("harvest.md")])
        rows = len(registry())
        ok("sync", PA)
        self.assertEqual(len(registry()), rows)

    def test_sentinel_readings_listed_apart(self) -> None:
        """`/sources` and `/status`: the `crossed` and `harvested` rows in `sentinel_readings`, never in `client_evidence`."""
        readings = {self.cross()["id"], self.harvest()["id"]}
        request = self.request_row()["id"]
        for command in ("sources", "status"):
            with self.subTest(command=command):
                result = ok(command, PA).json
                groups = result if command == "sources" else result["sources"]  # /status: inside `sources`, keys stay
                self.assertIn("registry" if command == "sources" else "rows", groups)
                self.assertEqual(set(groups["sentinel_readings"]["ids"]), readings)
                self.assertEqual(groups["sentinel_readings"]["heading"], "Sentinel readings")
                self.assertFalse(readings & set(groups["client_evidence"]["ids"]))
                self.assertIn(request, groups["client_evidence"]["ids"])
        status = ok("status", PA, "--change", "CHG-001").json
        self.assertEqual(set(status["sources"]["sentinel_readings"]), readings)  # the change's own readings
        log = (self.base / "2_work" / "sources" / "source_log.md").read_text(encoding="utf-8")
        head = log.index("Sentinel readings")
        for source_id in readings:
            self.assertGreater(log.index(f"| {source_id} |"), head)
        self.assertLess(log.index(f"| {request} |"), head)

    def test_extract_payload_gets_no_row(self) -> None:
        """`/extract`: the proposals worksheet is kept in `.sentinel/state/extraction/submitted/`, never as a source."""
        self.cross()
        before = {r["id"] for r in registry()}
        complete_extraction(PA, "CHG-001")
        self.assertEqual({r["id"] for r in registry()}, before)
        submitted = self.base / ".sentinel" / "state" / "changes" / "CHG-001" / "extraction" / "submitted"
        self.assertTrue([p.name for p in submitted.iterdir() if p.name.endswith("proposals.md")], submitted)
        self.assertFalse([n for n in files_under(self.base / "4_changes") if n.endswith("proposals.md")])

    def test_rerun_after_cache_wiped(self) -> None:
        """Review Focus 5: after a clean clone the cross-read and the extraction still answer from `.sentinel/state/`."""
        from sentinel.extraction.inventory import build_inventory, load_inventory
        from sentinel.extraction.proposals import record_proposals
        from sentinel.workspace import workspace_path
        from tests.helpers import waive_crosses

        crossed = self.cross()
        waive_crosses(PA, "CHG-001")
        build_inventory(PA, "CHG-001")
        elements = (load_inventory(workspace_path(PA), "CHG-001") or {}).get("elements", [])
        self.assertTrue(elements)
        first = elements[0]

        def propose(name: str) -> dict:
            lines = first.get("lines") or [1, 1]
            text = "\n".join([f"### {first['id']}", "- Tratamiento: seccion", f"- Líneas: {lines[0]}-{lines[-1]}",
                              "- Seccion: reglas"]) + "\n"
            path = self.temp / name
            path.write_text(text, encoding="utf-8")
            return record_proposals(PA, "CHG-001", path)

        first_run = propose("p.md")
        wipe_cache(self.base)
        second_run = propose("p.md")
        self.assertTrue(str(first_run["submitted"]).endswith("001-p.md"), first_run["submitted"])
        self.assertTrue(str(second_run["submitted"]).endswith("002-p.md"), second_run["submitted"])
        status = ok("cross", PA, "--change", "CHG-001").json
        self.assertIn("contradicciones", json.dumps(status, ensure_ascii=False))
        self.assertIn(crossed["id"], ok("sources", PA).json["sentinel_readings"]["ids"])
        self.assertIn(crossed["id"], ok("status", PA).json["sources"]["sentinel_readings"]["ids"])


if __name__ == "__main__":
    unittest.main()
