"""IMP-400 (H26 inc 2): by_baseline closes only from a source registered as the baseline."""
from __future__ import annotations

import json
import shutil
import sys
import unittest
from pathlib import Path
from sentinel.core import layout

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, run_ok  # noqa: E402
import io  # noqa: E402
from contextlib import redirect_stderr, redirect_stdout  # noqa: E402

from sentinel.changes import list_changes  # noqa: E402
from sentinel.cli import main  # noqa: E402
from sentinel.workspace import update_state  # noqa: E402

from sentinel.changes import change_gaps_path  # noqa: E402
from sentinel.gaps import parse_gap_rows  # noqa: E402
from sentinel.sources import load_source_manifest, open_source_row  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402
from test_change_baseline_closure import QUOTE, SAD_TEXT, SCOPE_ANSWER, answer  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
HARVEST = """# Harvest

## B0 Inventory
- repo: compras-api — services/compras

## B6 Pantallas
- [HECHO compras-api:services/compras/alta.py] El servicio de compras responde en menos de dos segundos al percentil 95 en horario pico.
"""
PROJECT = "RBL"


def run_err(argv: list[str]) -> tuple[int, str]:
    """Run one command in-process; return (exit code, stderr)."""
    err = io.StringIO()
    with redirect_stdout(io.StringIO()), redirect_stderr(err):
        code = main(list(argv))
    return code, err.getvalue()


def cite(path: str) -> str:
    return f'`{path}` "{QUOTE}"'



def _harvest_rejection() -> str:
    """Why a harvest copy cannot close by_baseline: v2 keeps it in `2_work/` (outside `1_sources/`), 0.5x in the raw folder."""
    harvest, sources = layout.rel("raw_harvest_dir", name="x"), layout.rel("sources_root")
    return "lectura de Sentinel" if harvest.startswith(sources + "/") else f"no está bajo {sources}/"


HARVEST_REJECTION = _harvest_rejection()

class BaselineRole(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        root = Path.cwd()
        shutil.copy(FIXTURES / "change_borrador.md", root / "pedido.md")
        (root / "scope.md").write_text(SCOPE_ANSWER, encoding="utf-8")
        run_ok(["init", PROJECT])
        run_ok(["ingest", PROJECT, "--source", "pedido.md", "--change"])
        run_ok(["resolve-gaps", PROJECT, "--source", "scope.md", "--change", "CHG-001"])

    def load(self, name: str, role: str, text: str = SAD_TEXT) -> dict:
        folder = Path("in")
        folder.mkdir(exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")
        return json.loads(run_ok(["sources", PROJECT, "--load", str(folder / name), "--role", role, "--change", "CHG-001"]))

    def resolve(self, evidence: str) -> tuple[dict, list[str]]:
        Path("resp.md").write_text(answer(evidence), encoding="utf-8")
        out = json.loads(run_ok(["resolve-gaps", PROJECT, "--source", "resp.md", "--change", "CHG-001"]))
        rows = parse_gap_rows(change_gaps_path(workspace_path(PROJECT), "CHG-001").read_text(encoding="utf-8"))
        return next(r for r in rows if r["id"] == "GAP-TECH-NFR"), out["closure_findings"]

    def assertRejected(self, evidence: str, *needles: str) -> None:
        row, findings = self.resolve(evidence)
        self.assertEqual(row["status"], "ANSWERED")
        self.assertNotEqual(row.get("closure_reason"), "by_baseline")
        text = " ".join(findings)
        for needle in needles:
            self.assertIn(needle, text, findings)

    def test_closes_from_loaded_baseline(self):
        self.load("sad-compras.md", "linea_de_base")
        row, findings = self.resolve(cite(layout.rel("raw_baseline", name="sad-compras.md")))
        self.assertEqual(row["status"], "CLOSED")
        self.assertEqual(row["closure_reason"], "by_baseline")
        self.assertEqual(findings, [])

    def test_rejects_unregistered_hand_copy(self):
        path = layout.artifact_path(workspace_path(PROJECT), "raw_technology_context", name="sad-compras.md")
        path.write_text(SAD_TEXT, encoding="utf-8")
        self.assertRejected(cite(layout.rel("raw_technology_context", name="sad-compras.md")), "--load", "--role linea_de_base")

    def test_rejects_harvest_copy(self):
        Path("h.md").write_text(HARVEST, encoding="utf-8")
        run_ok(["harvest", PROJECT, "--source", "h.md", "--change", "CHG-001"])
        folder = layout.artifact_path(workspace_path(PROJECT), "raw_harvest_dir")
        copies = sorted(p for p in folder.iterdir() if p.is_file())
        self.assertTrue(copies)
        rel = layout.rel("raw_harvest_dir", name=copies[0].name)
        self.assertRejected(f'`{rel}` "responde en menos de dos segundos al percentil 95"', HARVEST_REJECTION)
        row, findings = self.resolve(f'`{rel}` "responde en menos de dos segundos al percentil 95"')
        self.assertNotIn("--load", " ".join(findings))

    def test_rejects_plan_previo(self):
        self.load("plan-previo.md", "plan_previo")
        self.assertRejected(cite(layout.rel("raw_prior_plan", name="plan-previo.md")), "plan_previo")

    def test_rejects_diseno_nuevo(self):
        self.load("diseno.md", "diseno_nuevo")
        # H29a Task 10a: a new design loaded from outside is the change's own source (`4_changes/CHG-001/1_sources/design/`)
        self.assertRejected(cite(f"4_changes/CHG-001/{layout.rel('raw_new_design', name='diseno.md')}"), "diseno_nuevo")

    def test_rejects_superseded_baseline(self):
        old = self.load("sad-vieja.md", "linea_de_base")
        new = self.load("sad-nueva.md", "linea_de_base", SAD_TEXT + "Version nueva.\n")
        run_ok(["sources", PROJECT, "--id", old["source_id"], "--superseded-by", new["source_id"]])
        self.assertRejected(cite(layout.rel("raw_baseline", name="sad-vieja.md")), new["source_id"])

    def _harvest(self) -> tuple[str, str]:
        """Harvest h.md; return the harvest row id and the draft's 00_raw path."""
        Path("h.md").write_text(HARVEST, encoding="utf-8")
        run_ok(["harvest", PROJECT, "--source", "h.md", "--change", "CHG-001"])
        folder = layout.artifact_path(workspace_path(PROJECT), "raw_harvest_dir")
        rel = layout.rel("raw_harvest_dir", name=sorted(p for p in folder.iterdir() if p.is_file())[0].name)
        row = next(r for r in load_source_manifest(PROJECT)["registry"]
                   if any(e.get("via") == "harvested" for e in r.get("events") or []))
        return str(row["id"]), rel

    def test_harvest_original_cannot_be_loaded_as_baseline(self):  # final review 1a
        source_id, rel = self._harvest()
        code, err = run_err(["sources", PROJECT, "--load", "h.md", "--role", "linea_de_base", "--change", "CHG-001"])
        self.assertEqual(code, 3, err)
        self.assertIn("lectura de Sentinel", err)
        row = next(r for r in load_source_manifest(PROJECT)["registry"] if r["id"] == source_id)
        self.assertNotIn("role", row)
        self.assertRejected(f'`{rel}` "responde en menos de dos segundos al percentil 95"', HARVEST_REJECTION)

    def test_harvest_row_role_cannot_be_set_with_id(self):  # final review 1b
        source_id, rel = self._harvest()
        code, err = run_err(["sources", PROJECT, "--id", source_id, "--role", "linea_de_base"])
        self.assertEqual(code, 3, err)
        self.assertIn(source_id, err)
        self.assertTrue("lectura de Sentinel" in err or "reading by Sentinel" in err, err)
        row = next(r for r in load_source_manifest(PROJECT)["registry"] if r["id"] == source_id)
        self.assertNotIn("role", row)
        self.assertRejected(f'`{rel}` "responde en menos de dos segundos al percentil 95"', HARVEST_REJECTION)

    def test_rejects_retired_baseline_with_replacement(self):  # final review 12
        old = self.load("sad-vieja.md", "linea_de_base")
        new = self.load("sad-nueva.md", "linea_de_base", SAD_TEXT + "Version nueva.\n")
        run_ok(["sources", PROJECT, "--id", old["source_id"], "--retire", "--reason", "quedó vieja",
                "--replacement", new["source_id"]])
        self.assertRejected(cite(layout.rel("raw_baseline", name="sad-vieja.md")), f"fue reemplazada por {new['source_id']}")

    def test_rejects_retired_baseline_without_replacement(self):  # final review 12
        old = self.load("sad-vieja.md", "linea_de_base")
        run_ok(["sources", PROJECT, "--id", old["source_id"], "--retire", "--reason", "sistema dado de baja"])
        self.assertRejected(cite(layout.rel("raw_baseline", name="sad-vieja.md")), "fue retirada")

    def test_rejects_expired_baseline(self):  # final review 12
        old = self.load("sad-vieja.md", "linea_de_base")
        run_ok(["sources", PROJECT, "--id", old["source_id"], "--expire", "2026-01-01"])
        self.assertRejected(cite(layout.rel("raw_baseline", name="sad-vieja.md")), "no está vigente (expired)")

    def test_rejection_follows_english_change_language(self):  # final review 12
        old = self.load("sad-vieja.md", "linea_de_base")
        new = self.load("sad-nueva.md", "linea_de_base", SAD_TEXT + "Version nueva.\n")
        run_ok(["sources", PROJECT, "--id", old["source_id"], "--superseded-by", new["source_id"]])
        changes = {k: dict(v) for k, v in list_changes(PROJECT).items()}
        changes["CHG-001"]["language"] = "en"
        update_state(PROJECT, changes=changes)
        row, findings = self.resolve(cite(layout.rel("raw_baseline", name="sad-vieja.md")))
        self.assertNotEqual(row.get("closure_reason"), "by_baseline")
        self.assertIn(f"was replaced by {new['source_id']}: cite the current one", " ".join(findings))

    def test_a_technology_file_without_a_role_is_no_baseline(self):
        """H29a (spec §3.2.5): kind and role are orthogonal. 0.5x inferred `linea_de_base` from the baseline folder; in v2
        that folder is the `technology` kind, which implies no role: the row needs `--role linea_de_base`."""
        folder = layout.artifact_path(workspace_path(PROJECT), "raw_technology_context")
        (folder / "sad-registrada.md").write_text(SAD_TEXT, encoding="utf-8")
        open_source_row(PROJECT, folder / "sad-registrada.md", "synced", fallback_kind="technology_context")
        row = next(r for r in load_source_manifest(PROJECT)["registry"]
                   if any(p.endswith(layout.rel("raw_technology_context", name="sad-registrada.md")) for p in r["paths"]))
        self.assertNotIn("role", row)
        self.assertRejected(cite(layout.rel("raw_technology_context", name="sad-registrada.md")),
                            "no está registrada como línea de base")

    def test_rejects_registered_row_without_a_role(self):
        folder = layout.artifact_path(workspace_path(PROJECT), "raw_quality_context")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "calidad.md").write_text(SAD_TEXT, encoding="utf-8")
        open_source_row(PROJECT, folder / "calidad.md", "synced")
        row, findings = self.resolve(cite(layout.rel("raw_quality_context", name="calidad.md")))
        self.assertEqual(row["status"], "ANSWERED")
        text = " ".join(findings)
        self.assertNotIn("None", text)
        self.assertIn("no está registrada como línea de base", text)

    def test_guide_mentions_role(self):
        text = change_gaps_path(workspace_path(PROJECT), "CHG-001").read_text(encoding="utf-8")
        self.assertIn("--role linea_de_base", text)


if __name__ == "__main__":
    unittest.main()
