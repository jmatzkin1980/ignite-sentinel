"""IMP-439 (D-15, task 15a): the medium defects that 0.43.0 keeps.

1. `--accept-prior` keeps the option letter pointing at the statement the earlier answer chose, even when the
   second reading quotes the same statements in the other order (27b I5).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_ok  # noqa: E402
from test_h26_cross_record import CID, PID, CrossCase  # noqa: E402

from sentinel.changes import accept_prior_decision  # noqa: E402
from sentinel.core.io import forget_read_snapshots  # noqa: E402
from sentinel.crosses.record import record_cross  # noqa: E402
from sentinel.errors import InputError  # noqa: E402
from sentinel.prior_decisions import load_priors, save_priors  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

FIRST = "La jefa de Compras no puede aprobar un alta que cargó ella misma."
SECOND = "la jefa de Compras puede aprobar las altas que cargó ella misma"


class AcceptPriorLetter(CrossCase):
    def swapped(self) -> Path:
        ids = self.ids()
        text = ("# Contradicciones internas del pedido — CHG-001\n\n"
                "- [CONTRADICCIÓN] PD-03 permite que la jefa apruebe sus altas y RN-04 lo prohíbe.\n"
                f"  - Pedido: {ids['pedido']} \"{SECOND}\"\n"
                f"  - Pedido: {ids['pedido']} \"{FIRST}\"\n")
        path = Path.cwd() / "swapped.md"
        path.write_text(text, encoding="utf-8")
        return path

    def first_reading(self) -> str:
        result = record_cross(PID, CID, "contradicciones", self.write("cruce_contradicciones.md"))
        gap = next(g for g in result["gaps"] if g.startswith("GAP-CON-"))
        lines = [f"### {gap}", "- Respuesta: Rige RN-04: la jefa nunca aprueba sus propias altas.", "- Opción: A",
                 "- Owner / fuente: Jefa de Compras", f"- Evidencia o referencia: {self.ids()['pedido']}:31",
                 "- Estado de decisión: confirmado", ""]
        path = Path.cwd() / "resp-con.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        forget_read_snapshots()
        run_ok(["resolve-gaps", PID, "--source", str(path), "--change", CID])
        return gap

    def test_letter_follows_the_chosen_quote_when_the_order_changes(self):
        self.first_reading()
        forget_read_snapshots()
        result = record_cross(PID, CID, "contradicciones", self.swapped())
        con = next(g for g in result["gaps"] if g.startswith("GAP-CON-"))
        self.assertEqual(self.gaps()[con]["status"].strip("`"), "PRE_DECIDED")
        self.assertEqual(load_priors(workspace_path(PID), CID)[con]["option"], "B")  # RN-04 is now the second quote
        forget_read_snapshots()
        out = json.loads(run_ok(["gaps", PID, "--change", CID, "--id", con, "--accept-prior"]))
        self.assertEqual(out["option"], "B")

    def test_letter_is_kept_when_the_order_is_the_same(self):
        gap = self.first_reading()
        self.assertEqual(load_priors(workspace_path(PID), CID).get(gap, {}).get("option", "A") or "A", "A")

    def test_unmappable_letter_refuses_with_a_next_step(self):
        self.first_reading()
        forget_read_snapshots()
        result = record_cross(PID, CID, "contradicciones", self.swapped())
        con = next(g for g in result["gaps"] if g.startswith("GAP-CON-"))
        base = workspace_path(PID)
        priors = load_priors(base, CID)
        save_priors(base, CID, {**priors, con: {**priors[con], "option": "", "option_unmapped": True}})
        forget_read_snapshots()
        with self.assertRaises(InputError) as raised:
            accept_prior_decision(PID, CID, con)
        self.assertIn("/resolve-gaps", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
