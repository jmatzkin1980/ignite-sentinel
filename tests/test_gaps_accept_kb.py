"""0.58.0 (owner ruling 5): `/gaps PROJECT --accept-kb GAP-ID --piece PIECE_ID --by WHO`.

The live ledger is checked at accept time (the piece exists, is current and confirmed, keeps an F-NN citation, and is one
of the gap's recorded candidates); on success the gap closes with a decision row naming who and the citation, and the
BA-only interview page drops it. A candidate never closes a gap on its own."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_cli  # noqa: E402
from test_kb_backfill import CID, PID  # noqa: E402
from test_kb_candidates import LEGAL, SCOPE, KBCandidatesCase  # noqa: E402

from sentinel import changes  # noqa: E402
from sentinel.core import layout  # noqa: E402
from sentinel.core.state import read_state, write_state  # noqa: E402
from sentinel.errors import InputError  # noqa: E402
from sentinel.gaps import parse_gap_rows  # noqa: E402
from sentinel.knowledge import accept, candidates  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

PIECE = "term:razon_social"
CHANGE_GAP = {"id": "GAP-APROBADOR-MONTO", "lens": "business", "severity": "high", "status": "OPEN", "origin": "agent",
              "description": "No se sabe quién aprueba el alta de monto alto.",
              "question": "¿Quién aprueba un alta con monto anual estimado mayor a 5.000.000, la jefa de Compras?",
              "evidence_mention": "monto alto"}
CHANGE_PIECE = "business_rule:CHG-001.RN-02"


class AcceptCase(KBCandidatesCase):
    def accept(self, *extra: str, gap: str = "GAP-NOMBRE-LEGAL", piece: str = PIECE, by: str | None = "Ana Compras"):
        argv = ["gaps", PID, "--accept-kb", gap, "--piece", piece] + (["--by", by] if by is not None else []) + list(extra)
        code, out = run_cli(argv)
        return code, (json.loads(out[out.index("{"):]) if code == 0 else out)

    def refused(self, fragment: str, gap: str = "GAP-NOMBRE-LEGAL", piece: str = PIECE, by: str = "Ana Compras",
                change: str | None = None) -> None:
        with self.assertRaises(InputError) as caught:
            accept.accept_kb_candidate(PID, gap, piece, by, change_id=change)
        self.assertIn(fragment, str(caught.exception))
        self.assertEqual(self.accept(*(("--change", change) if change else ()), gap=gap, piece=piece, by=by)[0], 3)
        self.assertNotEqual(self.status(gap, change), "CLOSED")

    def rows(self, change: str | None = None) -> list[dict]:
        base = workspace_path(PID)
        path = changes.change_gaps_path(base, change) if change else layout.artifact_path(base, "gaps")
        return parse_gap_rows(path.read_text(encoding="utf-8"))

    def status(self, gap_id: str, change: str | None = None) -> str:
        return next(g for g in self.rows(change) if g["id"] == gap_id)["status"].strip("`").upper()

    def edit_piece(self, piece_id: str, **fields) -> None:
        ledger = candidates.pieces.load_ledger(PID)
        for row in ledger["pieces"]:
            if row["piece_id"] == piece_id:
                row.update(fields)
        candidates.pieces.save_ledger(PID, ledger)

    def ba_page(self, change: str | None = None) -> Path:
        from sentinel.export import _export_file

        return _export_file(workspace_path(PID), "gaps-interview-ba.md", change)


class AcceptProject(AcceptCase):
    def test_happy_path_closes_with_decision_row_and_updates_the_ba_page(self):
        from sentinel.export import export_interview

        self.annotate(LEGAL, SCOPE)
        export_interview(PID, "gaps")
        page = self.ba_page()
        self.assertIn("GAP-NOMBRE-LEGAL", page.read_text(encoding="utf-8"))
        self.assertIn(f"/gaps {PID} --accept-kb GAP-ID --piece PIECE_ID --by NOMBRE", page.read_text(encoding="utf-8"))

        code, out = self.accept()
        self.assertEqual(code, 0, out)
        self.assertEqual((out["gap_id"], out["piece_id"], out["by"], out["closure_reason"]),
                         ("GAP-NOMBRE-LEGAL", PIECE, "Ana Compras", "kb_accept"))
        self.assertRegex(out["citation"], r"^F-\d+(:\d+(-\d+)?)? «.+»$")
        gap = next(g for g in self.rows() if g["id"] == "GAP-NOMBRE-LEGAL")
        self.assertEqual(gap["status"].strip("`"), "CLOSED")
        self.assertEqual(gap["closure_reason"].strip("`"), "kb_accept")
        note = gap["resolution_note"]
        for word in ("Ana Compras", PIECE, out["citation"]):
            self.assertIn(word, note)
        decisions = layout.artifact_path(workspace_path(PID), "decisions").read_text(encoding="utf-8")
        row = next(line for line in decisions.splitlines() if "`GAP-NOMBRE-LEGAL`" in line and "kb_accept" in line)
        for word in ("CONFIRMED", "Ana Compras", PIECE, out["citation"], out["event_id"]):
            self.assertIn(word, row)
        self.assertEqual(candidates.load_lookups(workspace_path(PID))["GAP-NOMBRE-LEGAL"]["accepted"]["by"], "Ana Compras")
        # the BA page drops the accepted gap and keeps the other one
        text = page.read_text(encoding="utf-8")
        self.assertNotIn("GAP-NOMBRE-LEGAL", text)
        self.assertIn("GAP-ALCANCE-ALTAS", text)
        # accepting the last one removes the page
        code, out = self.accept(gap="GAP-ALCANCE-ALTAS", piece="decision:GAP-SCOPE")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["ba_page"], "removed")
        self.assertFalse(page.exists())

    def test_no_page_is_created_when_none_was_exported(self):
        self.annotate(LEGAL)
        code, out = self.accept()
        self.assertEqual(code, 0, out)
        self.assertNotIn("ba_page", out)
        self.assertFalse(self.ba_page().exists())
        from sentinel.core.graph import load_graph

        node = next(n for n in load_graph(PID)["nodes"] if n["id"] == out["event_id"])
        self.assertEqual(node["type"], "gap_acceptance")  # never `change`: memory would read it as client material
        _, health = run_cli(["health", PID])
        self.assertNotIn(out["event_id"], health)  # the event and its decision row leave no health finding

    def test_ba_page_text_names_accept_kb_in_both_languages(self):
        from sentinel.discovery.elicitation import render_kb_confirmation

        gaps = [{"id": "GAP-A", "severity": "high", "status": "OPEN", "question": "¿Quién aprueba?"}]
        found = {"GAP-A": [{"piece_id": "decision:GAP-A", "snippet": "F-02:3 «La jefa de Compras aprueba»"}]}
        es = render_kb_confirmation("P", gaps, "es", found)
        en = render_kb_confirmation("P", gaps, "en", found, "CHG-002")
        self.assertIn("`/gaps P --accept-kb GAP-ID --piece PIECE_ID --by NOMBRE`", es)
        self.assertIn("`/gaps P --accept-kb GAP-ID --piece PIECE_ID --by NAME --change CHG-002`", en)

    def test_missing_by_is_refused(self):
        self.annotate(LEGAL)
        code, _ = self.accept(by=None)
        self.assertEqual(code, 3)
        self.refused("--by", by="  ")
        self.refused("Claude", by="Claude")  # an agent never signs a decision

    def test_unknown_piece_is_refused(self):
        self.annotate(LEGAL)
        self.refused("knowledge_pieces.json", piece="term:no_existe")

    def test_superseded_piece_is_refused(self):
        self.annotate(LEGAL)
        self.edit_piece(PIECE, status="superseded")
        self.refused("superseded")

    def test_unconfirmed_piece_is_refused(self):
        self.annotate(LEGAL)
        self.edit_piece(PIECE, certainty="inferred")
        self.refused("inferred")

    def test_piece_not_among_the_gap_candidates_is_refused(self):
        self.annotate(LEGAL)
        self.assertNotIn("decision:GAP-SCOPE", candidates.load_lookups(workspace_path(PID))["GAP-NOMBRE-LEGAL"]["pieces"])
        self.refused("GAP-NOMBRE-LEGAL", piece="decision:GAP-SCOPE")
        with self.assertRaises(InputError) as caught:
            accept.accept_kb_candidate(PID, "GAP-NOMBRE-LEGAL", "decision:GAP-SCOPE", "Ana Compras")
        self.assertIn(PIECE, str(caught.exception))  # it says which pieces the lookup proposed
        self.assertIn(f"--piece {PIECE}", caught.exception.next_step)

    def test_piece_that_lost_its_citation_is_refused(self):
        self.annotate(LEGAL)
        self.edit_piece(PIECE, citations=[])
        self.refused("F-NN")

    def test_piece_whose_source_was_retired_is_refused(self):
        self.annotate(LEGAL)
        live = next(r for r in candidates.pieces.load_ledger(PID)["pieces"] if r["piece_id"] == PIECE)
        source_id = live["citations"][0]["source_id"]
        with mock.patch("sentinel.sources.source_row", return_value={"id": source_id, "validity": "retired"}):
            with self.assertRaises(InputError) as caught:
                accept.accept_kb_candidate(PID, "GAP-NOMBRE-LEGAL", PIECE, "Ana Compras")
        self.assertIn("F-NN", str(caught.exception))

    def test_gap_already_closed_is_refused(self):
        self.annotate(LEGAL)
        self.assertEqual(self.accept()[0], 0)
        with self.assertRaises(InputError) as caught:
            accept.accept_kb_candidate(PID, "GAP-NOMBRE-LEGAL", PIECE, "Ana Compras")
        self.assertIn("ya está cerrado", str(caught.exception))
        self.assertEqual(self.accept()[0], 3)

    def test_unknown_gap_is_refused(self):
        with self.assertRaises(InputError) as caught:
            accept.accept_kb_candidate(PID, "GAP-NO-EXISTE", PIECE, "Ana Compras")
        self.assertIn("GAP-NO-EXISTE", str(caught.exception))

    def test_piece_and_by_need_accept_kb(self):
        code, _ = run_cli(["gaps", PID, "--piece", PIECE, "--by", "Ana Compras"])
        self.assertEqual(code, 3)
        code, _ = run_cli(["gaps", PID, "--accept-kb", "GAP-NOMBRE-LEGAL", "--by", "Ana Compras"])
        self.assertEqual(code, 3)

    def test_a_candidate_alone_never_closes(self):
        self.annotate(LEGAL)
        self.assertEqual(self.status("GAP-NOMBRE-LEGAL"), "OPEN")
        run_cli(["gaps", PID])
        self.assertEqual(self.status("GAP-NOMBRE-LEGAL"), "OPEN")


class AcceptChange(AcceptCase):
    def setUp(self):
        super().setUp()
        sunk = changes.merge_change_gaps(PID, CID, [CHANGE_GAP], [])
        self.assertIn(CHANGE_PIECE, sunk["kb_candidates"]["GAP-APROBADOR-MONTO"])

    def test_change_gap_closes(self):
        code, out = self.accept("--change", CID, gap="GAP-APROBADOR-MONTO", piece=CHANGE_PIECE)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["change_id"], CID)
        gap = next(g for g in self.rows(CID) if g["id"] == "GAP-APROBADOR-MONTO")
        self.assertEqual((gap["status"].strip("`"), gap["closure_reason"].strip("`")), ("CLOSED", "kb_accept"))
        self.assertIn("Ana Compras", gap["resolution_note"])
        self.assertIn(CHANGE_PIECE, gap["resolution_note"])

    def test_closed_change_is_refused(self):
        state = read_state(PID)
        state["changes"][CID]["status"] = "closed"
        state["changes"][CID]["closed_at"] = "2026-12-13T10:00:00+00:00"
        write_state(PID, state)
        code, _ = self.accept("--change", CID, gap="GAP-APROBADOR-MONTO", piece=CHANGE_PIECE)
        self.assertEqual(code, 4)  # the closed-change read-only guard of every mutating command
        self.assertEqual(self.status("GAP-APROBADOR-MONTO", CID), "OPEN")


class McpArgs(unittest.TestCase):
    def test_sentinel_gaps_forwards_accept_kb(self):
        from tests.test_mcp_change import _argv

        self.assertEqual(
            ["gaps", "P", "--change", "CHG-001", "--accept-kb", "GAP-A", "--piece", "term:x", "--by", "Ana"],
            _argv("sentinel_gaps", project_id="P", change="CHG-001", accept_kb="GAP-A", piece="term:x", by="Ana"))


def _real_mcp() -> bool:
    import importlib.util

    try:
        return importlib.util.find_spec("mcp.server") is not None
    except ModuleNotFoundError:
        return False


@unittest.skipUnless(_real_mcp(), "needs the real `mcp` package (pip install -e .[mcp])")
class RealMcpAccept(AcceptCase):
    def test_sentinel_gaps_accept_kb_under_the_real_server(self):
        import asyncio

        from sentinel import mcp as sentinel_mcp
        from test_mcp_kb import _structured

        self.annotate(LEGAL)
        server = sentinel_mcp.build_server()
        tool = {t.name: t for t in asyncio.run(server.list_tools())}["sentinel_gaps"]
        schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None)
        self.assertTrue({"accept_kb", "piece", "by"} <= set(schema["properties"]))
        result = asyncio.run(server.call_tool("sentinel_gaps", {"project_id": PID, "accept_kb": "GAP-NOMBRE-LEGAL",
                                                                "piece": PIECE, "by": "Ana Compras"}))
        payload = _structured(result)
        if not isinstance(payload, dict):  # an unstructured result (mcp 2 CallToolResult): its text block is the JSON payload
            self.assertFalse(getattr(payload, "isError", False) or getattr(payload, "is_error", False), payload)
            blocks = getattr(payload, "content", payload)
            payload = json.loads(blocks[0].text)
        self.assertEqual(payload["exit_code"], 0, payload)
        self.assertEqual(self.status("GAP-NOMBRE-LEGAL"), "CLOSED")


if __name__ == "__main__":
    unittest.main()
