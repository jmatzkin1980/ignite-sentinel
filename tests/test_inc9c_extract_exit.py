"""IMP-439 (H27 inc 9c) task 12, D-12: `/extract --proposals` with every proposal rejected exits 3, as the 0.41.0 CHANGELOG says."""
from __future__ import annotations

import json
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import SnapshotWorkspaceCase, run_ok  # noqa: E402
from test_h26_extract_proposals import CID as ES_CID, PID as ES_PID, ProposalsCase, block  # noqa: E402
from test_inc9a_refusals import next_step_of, run_all  # noqa: E402

from sentinel.extraction.inventory import build_inventory  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures"
EN_PID = "ALTA_PROV"


class RejectedEs(ProposalsCase):
    def test_all_rejected_proposals_exit_3_with_reasons_and_next_step(self):
        quote = '- Cita: "la jefatura aprueba las altas de monto alto"'
        Path("p.md").write_text(block("SEC-objetivo", "- Treatment: section", "- Section: glosario", quote), encoding="utf-8")
        code, out, err = run_all(["extract", ES_PID, "--change", ES_CID, "--proposals", "p.md"])
        self.assertEqual(code, 3, err)
        self.assertIn("SEC-objetivo", err)
        self.assertIn("ninguna propuesta se registró", err)
        self.assertIn("objetivo", err)
        self.assertIn(f"/extract {ES_PID} --change {ES_CID} --proposals ARCHIVO", next_step_of(err))

    def test_partly_rejected_still_exit_0(self):
        good = (FX / "change_extraction" / "propuestas_ejemplo.md").read_text(encoding="utf-8")
        bad = block("SEC-objetivo", "- Treatment: section", "- Section: glosario", '- Cita: "x"')
        Path("p.md").write_text(good + "\n" + bad, encoding="utf-8")
        code, out, err = run_all(["extract", ES_PID, "--change", ES_CID, "--proposals", "p.md"])
        self.assertEqual(code, 0, err)
        result = json.loads(out)
        self.assertTrue(result["recorded"] and result["rejected"], result)


class RejectedEn(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        root = Path.cwd()
        shutil.copy(FX / "inc9b" / "change_request_en.md", root / "request.md")
        shutil.copy(FX / "inc9b" / "change_scope_en.md", root / "scope.md")
        shutil.copy(FX / "inc9b" / "change_proposals_bad_en.md", root / "bad.md")
        run_ok(["init", EN_PID])
        cid = json.loads(run_ok(["ingest", EN_PID, "--source", "request.md", "--change"]))["change_id"]
        run_ok(["resolve-gaps", EN_PID, "--source", "scope.md", "--change", cid])
        build_inventory(EN_PID, cid)
        (root / "cid.txt").write_text(cid, encoding="utf-8")

    def test_all_rejected_en(self):
        cid = Path("cid.txt").read_text(encoding="utf-8")
        code, out, err = run_all(["extract", EN_PID, "--change", cid, "--proposals", "bad.md"])
        self.assertEqual(code, 3, err)
        self.assertIn("no proposal was recorded", err)
        self.assertIn("SEC-objective", err)
        self.assertIn("next step:", err)
        self.assertNotIn("ninguna", err)


if __name__ == "__main__":
    unittest.main()
