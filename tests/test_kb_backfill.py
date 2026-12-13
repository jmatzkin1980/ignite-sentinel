"""H29b R2 task 2: deterministic backfill of the pieces ledger (synthetic Compras supplier-registration workspace)."""
from __future__ import annotations

import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import IDS_SCOPE_ANSWER, SnapshotWorkspaceCase, run_ok  # noqa: E402

from sentinel.core import layout  # noqa: E402
from sentinel.core.io import forget_read_snapshots, read_json, write_json  # noqa: E402
from sentinel.glossary import write_glossary  # noqa: E402
from sentinel.knowledge import backfill, pieces  # noqa: E402
from sentinel.sources import load_source_manifest, save_source_manifest  # noqa: E402
from sentinel.workspace import workspace_path  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
PID, CID = "KBP", "CHG-001"
NOW = "2026-12-13T10:00:00+00:00"
LATER = "2026-12-14T10:00:00+00:00"
PROJECT_ANSWER = "\n".join([
    "### GAP-SCOPE",
    "- Respuesta: El alta de proveedores con aprobación por monto.",
    "- Owner / fuente: Jefa de Compras",
    "- Evidencia o referencia: F-01:3",
    "- Estado de decisión: confirmado",
    "",
])
HARVEST = "\n".join([
    "# Harvest del backoffice de Compras", "", "## B0 Inventario", "- doc: sad-compras — 1_sources/technology/sad-compras.md", "",
    "## B2 Datos", "- [INFERIDO sad-compras:sad-compras.md] El proveedor se identifica por CUIT.", "",
    "## B8 Reglas y roles", "- [HECHO sad-compras:sad-compras.md] Solo la jefa de Compras aprueba altas de monto alto.",
    "- [NO ENCONTRADO sad-compras:sad-compras.md] No existe un historial de aprobaciones por alta.", "",
])


def ids() -> dict[str, str]:
    rows = load_source_manifest(PID)["registry"]
    return {"pedido": next(r["id"] for r in rows if r["kind"] == "request" and "4_changes" in r["paths"][0]),
            "project_pedido": next(r["id"] for r in rows if r["kind"] == "request" and "4_changes" not in r["paths"][0]),
            "design": next(r["id"] for r in rows if r["kind"] == "design"),
            "sad": next(r["id"] for r in rows if r["kind"] == "technology")}


class BackfillCase(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        root, crosses = Path.cwd(), FIXTURES / "change_crosses"
        shutil.copy(crosses / "pedido_contradiccion.md", root / "pedido_proyecto.md")
        (root / "pedido_cambio.md").write_text(
            (crosses / "pedido_contradiccion.md").read_text(encoding="utf-8") + "\nNota: alcance revisado.\n", encoding="utf-8")
        (root / "respuesta_proyecto.md").write_text(PROJECT_ANSWER, encoding="utf-8")
        (root / "scope.md").write_text(IDS_SCOPE_ANSWER, encoding="utf-8")
        run_ok(["init", PID])
        run_ok(["ingest", PID, "--source", "pedido_proyecto.md"])
        run_ok(["resolve-gaps", PID, "--source", "respuesta_proyecto.md"])
        run_ok(["ingest", PID, "--source", "pedido_cambio.md", "--change"])
        run_ok(["resolve-gaps", PID, "--source", "scope.md", "--change", CID])
        run_ok(["sources", PID, "--load", str(crosses / "prototipo-aprobaciones.html"), "--role", "diseno_nuevo", "--change", CID])
        run_ok(["sources", PID, "--load", str(FIXTURES / "change_baseline" / "sad-compras.md"), "--role", "linea_de_base",
                "--change", CID])
        run_ok(["prototype", PID, "--inventory", "--change", CID])
        run_ok(["extract", PID, "--change", CID])
        found = ids()
        base = workspace_path(PID)
        # harvest: written as the record /harvest leaves (the SAD row is the document it reads)
        write_json(layout.artifact_path(base, "harvest_json"), {
            "artifact": "harvest", "source_id": found["sad"], "source_ids": [found["sad"]], "direction": "built",
            "repos": [], "docs": ["sad-compras"], "coverage": {},
            "entries": [
                {"line": "6", "block": "B2", "kind": "inferred", "ref": "sad-compras:sad-compras.md",
                 "text": "El proveedor se identifica por CUIT.", "source_id": found["sad"]},
                {"line": "9", "block": "B8", "kind": "fact", "ref": "sad-compras:sad-compras.md",
                 "text": "Solo la jefa de Compras aprueba altas de monto alto.", "source_id": found["sad"]},
                {"line": "10", "block": "B1", "kind": "not_found", "ref": "sad-compras:sad-compras.md",
                 "text": "No existe un historial de aprobaciones por alta.", "source_id": found["sad"]},
                {"line": "11", "block": "B1", "kind": "out_of_code", "ref": "sla", "text": "El SLA lo define Operaciones.",
                 "source_id": found["sad"]},
            ]})
        write_glossary(PID, [
            {"term": "Razón social", "definition": "Nombre legal del proveedor registrado.", "canonical": "legal_name",
             "not_confuse": "Nombre de fantasía", "source": found["project_pedido"], "inferred": False},
            {"term": "CUIT", "definition": "Clave Única de Identificación Tributaria", "canonical": "", "not_confuse": "",
             "source": found["project_pedido"], "inferred": True},
        ])
        write_json(layout.artifact_path(base, "knowledge_state_json"), {
            "project_id": PID, "artifact": "knowledge_state", "version": 1, "units": [
                {"id": "KLU-001", "lens": "business", "statement": "El alta de proveedores se aprueba por monto.",
                 "status": "CONFIRMED", "evidence": {"trace_id": found["project_pedido"], "quote": "aprueba las altas de monto alto"},
                 "links": [{"type": "seed", "target": "SEED-001"}], "valid_at": NOW, "invalid_at": None},
                {"id": "KLU-002", "lens": "business", "statement": "El umbral de aprobación es 5.000.000.",
                 "status": "ASSUMED", "evidence": {"trace_id": "ASM-REG", "quote": "umbral vigente"},
                 "links": [{"type": "assumption", "target": "ASM-001"}], "valid_at": NOW, "invalid_at": None},
                {"id": "KLU-003", "lens": "business", "statement": "Falta definir el plazo de aprobación.",
                 "status": "OPEN", "evidence": {"note": "[PENDING INPUT]"}, "links": [{"type": "gap", "target": "GAP-X"}],
                 "valid_at": NOW, "invalid_at": None}],
            "invalidated_units": [], "promotion_events": []})
        # the BA confirmed one rule of the change request against the extraction inventory
        inventory = read_json(layout.artifact_path(base, "extraction_inventory", change=CID), {})
        rule = next(e for e in inventory["elements"] if e["id"] == "RN-02")
        write_json(layout.artifact_path(base, "extraction_proposals", change=CID), {
            "schema_version": 1, "change_id": CID, "rejections": [], "items": {
                "RN-02": {"status": "confirmed", "treatment": "requisito", "element_sha": rule["sha"],
                          "quote": "Un alta con monto anual estimado mayor a 5.000.000 requiere aprobación de la jefa de Compras.",
                          "statements": [], "flags": []},
                "RN-01": {"status": "proposed", "treatment": "requisito", "element_sha": "x", "quote": "pendiente",
                          "statements": [], "flags": []}}})
        # the commands above already refreshed the ledger (postflight, R-7) against a half-built workspace: these tests
        # drive the refresh themselves, from a workspace with no ledger yet
        layout.artifact_path(base, "kb_pieces_json").unlink(missing_ok=True)

    def setUp(self):
        super().setUp()
        forget_read_snapshots()


def by_id(found: list[dict]) -> dict[str, dict]:
    return {p["piece_id"]: p for p in found}


def bare(piece: dict) -> dict:
    return {k: v for k, v in piece.items() if k != "fingerprint"}


def retire(source_id: str, validity: str) -> None:
    manifest = load_source_manifest(PID)
    for row in manifest["registry"]:
        if row["id"] == source_id:
            row["validity"] = validity
    save_source_manifest(PID, manifest)


class Golden(BackfillCase):
    def test_backfill_golden(self):
        found = backfill.extract_all(PID)
        self.assertEqual([(p["piece_id"], p["kind"], p["certainty"], p["status"]) for p in found], [
            ("assumption:ASM-001", "assumption", "inferred", "current"),
            ("business_rule:B8.solo_la_jefa_de_compras_aprueba_altas_de_monto_a", "business_rule", "confirmed", "current"),
            ("business_rule:CHG-001.RN-02", "business_rule", "confirmed", "current"),
            ("component:F-05.S1-E01", "component", "confirmed", "current"),
            ("component:F-05.S1-E02", "component", "confirmed", "current"),
            ("component:F-05.S1-E03", "component", "confirmed", "current"),
            ("component:F-05.S2-E01", "component", "confirmed", "current"),
            ("component:F-05.S2-E02", "component", "confirmed", "current"),
            ("component:F-05.S2-E03", "component", "confirmed", "current"),
            ("component:F-05.S2-E04", "component", "confirmed", "current"),
            ("component:F-05.S3-E01", "component", "confirmed", "current"),
            ("component:F-05.S3-E02", "component", "confirmed", "current"),
            ("decision:CHG-001.GAP-SCOPE", "decision", "confirmed", "current"),
            ("decision:GAP-SCOPE", "decision", "confirmed", "current"),
            ("fact:SEED-001", "fact", "confirmed", "current"),
            ("screen:F-05.S1", "screen", "confirmed", "current"),
            ("screen:F-05.S2", "screen", "confirmed", "current"),
            ("screen:F-05.S3", "screen", "confirmed", "current"),
            ("system_fact:B2.el_proveedor_se_identifica_por_cuit", "system_fact", "inferred", "current"),
            ("term:cuit", "term", "inferred", "current"),
            ("term:razon_social", "term", "confirmed", "current"),
        ])
        for piece in found:
            self.assertEqual(piece["fingerprint"], pieces.fingerprint(
                piece["kind"], piece["attrs"], piece["citations"], piece["narrative"]))
            self.assertEqual((piece["origin"], piece["version"], piece["recorded_at"]), ("deterministic", 1, None))

    def test_decisions_from_project_gap_and_change(self):
        found = by_id(backfill.extract_all(PID))
        question = "¿Qué está explícitamente dentro y fuera del alcance?"
        answer = "El alta de proveedores con aprobación por monto."
        common = {"kind": "decision", "lens": "interactions", "title": question, "narrative": f"{question} — {answer}",
                  "certainty": "confirmed", "origin": "deterministic", "status": "current", "status_reason": None,
                  "valid_from": None, "valid_to": None, "recorded_at": None, "retracted_at": None, "version": 1,
                  "supersedes": [], "superseded_by": None, "invalidated_by": None,
                  "links": [{"rel": "answers", "target": "GAP-SCOPE"}], "entity_keys": ["GAP-SCOPE"], "aliases": [],
                  "klu_id": None}
        attrs = {"question": question, "answer": answer, "decided_by": "Jefa de Compras"}
        self.assertEqual(bare(found["decision:GAP-SCOPE"]), {
            **common, "piece_id": "decision:GAP-SCOPE", "attrs": attrs,
            "scope": {"project_id": PID, "change_id": None, "client_id": "_own"},
            "citations": [{"source_id": "F-02", "path": "1_sources/answers/respuesta_proyecto.md", "line_start": None,
                           "line_end": None, "quote": answer, "match": "normalized", "role": None, "kind": "answers"}]})
        change = found["decision:CHG-001.GAP-SCOPE"]
        self.assertEqual(change["scope"], {"project_id": PID, "change_id": CID, "client_id": "_own"})
        self.assertEqual(change["attrs"], attrs)
        self.assertEqual([(c["source_id"], c["kind"], c["quote"]) for c in change["citations"]],
                         [(change["citations"][0]["source_id"], "answers", answer)])
        self.assertTrue(change["citations"][0]["path"].startswith("4_changes/CHG-001/1_sources/answers/"))

    def test_prototype_screens_and_components(self):
        found = by_id(backfill.extract_all(PID))
        design = ids()["design"]
        cite = {"source_id": design, "path": "4_changes/CHG-001/1_sources/design/prototipo-aprobaciones.html",
                "match": "exact", "role": "diseno_nuevo", "kind": "design"}
        screen = found[f"screen:{design}.S2"]
        self.assertEqual((screen["title"], screen["attrs"], screen["entity_keys"]),
                         ("Detalle del alta", {"key": "detalle"}, ["detalle_del_alta"]))
        self.assertEqual(screen["citations"], [{**cite, "line_start": 11, "line_end": 11, "quote": "Detalle del alta"}])
        button = found[f"component:{design}.S2-E02"]
        self.assertEqual(button["attrs"], {"screen_ref": f"screen:{design}.S2", "kind": "button"})
        self.assertEqual(button["links"], [{"rel": "part_of", "target": f"screen:{design}.S2"}])
        self.assertEqual(button["citations"], [{**cite, "line_start": 13, "line_end": 13, "quote": "Aprobar"}])
        self.assertEqual(button["scope"]["change_id"], CID)

    def test_harvest_blocks_follow_r4(self):
        found = by_id(backfill.extract_all(PID))
        sad = ids()["sad"]
        inferred = found["system_fact:B2.el_proveedor_se_identifica_por_cuit"]
        self.assertEqual(inferred["attrs"], {"block": "B2", "ref": "sad-compras:sad-compras.md", "brief_place": "5.4"})
        self.assertEqual((inferred["certainty"], inferred["lens"], inferred["scope"]["change_id"]), ("inferred", "technical", CID))
        self.assertEqual(inferred["citations"], [{
            "source_id": sad, "path": "1_sources/technology/sad-compras.md", "line_start": 6, "line_end": 6,
            "quote": "El proveedor se identifica por CUIT.", "match": "exact", "role": "linea_de_base", "kind": "technology"}])
        rule = found["business_rule:B8.solo_la_jefa_de_compras_aprueba_altas_de_monto_a"]
        self.assertEqual((rule["certainty"], rule["attrs"], rule["citations"][0]["line_start"]), ("confirmed", {}, 9))

    def test_glossary_klu_and_extraction(self):
        found = by_id(backfill.extract_all(PID))
        term = found["term:razon_social"]
        self.assertEqual((term["title"], term["narrative"], term["attrs"], term["entity_keys"]), (
            "Razón social", "Nombre legal del proveedor registrado.",
            {"canonical": "legal_name", "not_confuse": "Nombre de fantasía"}, ["razon_social"]))
        self.assertEqual(found["term:cuit"]["certainty"], "inferred")
        self.assertEqual(found["term:cuit"]["attrs"], {})
        fact, assumption = found["fact:SEED-001"], found["assumption:ASM-001"]
        self.assertEqual((fact["klu_id"], fact["attrs"], fact["certainty"]), ("KLU-001", {"klu_status": "CONFIRMED"}, "confirmed"))
        self.assertEqual(fact["citations"][0]["source_id"], ids()["project_pedido"])
        self.assertEqual((assumption["klu_id"], assumption["attrs"], assumption["certainty"]),
                         ("KLU-002", {"klu_status": "ASSUMED"}, "inferred"))
        self.assertIsNone(assumption["citations"][0]["source_id"])  # ASM-REG is a trace id, not an F-NN row
        rule = found["business_rule:CHG-001.RN-02"]
        text = "Un alta con monto anual estimado mayor a 5.000.000 requiere aprobación de la jefa de Compras."
        self.assertEqual((rule["narrative"], rule["attrs"], rule["entity_keys"]), (text, {"element_id": "RN-02"}, ["RN-02"]))
        self.assertEqual(rule["citations"], [{
            "source_id": ids()["pedido"], "path": "4_changes/CHG-001/1_sources/request/pedido_cambio.md",
            "line_start": 31, "line_end": 31, "quote": text, "match": "exact", "role": "pedido", "kind": "request"}])

    def test_not_found_never_a_piece(self):
        texts = [p["narrative"] for p in backfill.extract_all(PID)]
        self.assertNotIn("No existe un historial de aprobaciones por alta.", texts)
        self.assertNotIn("El SLA lo define Operaciones.", texts)
        self.assertNotIn("Falta definir el plazo de aprobación.", texts)  # an OPEN KLU unit states nothing

    def test_only_confirmed_current_extraction_is_a_piece(self):
        found = by_id(backfill.extract_all(PID))
        self.assertNotIn("business_rule:CHG-001.RN-01", found)  # proposed, not confirmed
        path = layout.artifact_path(workspace_path(PID), "extraction_proposals", change=CID)
        store = read_json(path, {})
        store["items"]["RN-02"]["element_sha"] = "0000000000000000"  # the request moved after the confirmation
        write_json(path, store)
        self.assertNotIn("business_rule:CHG-001.RN-02", by_id(backfill.extract_all(PID)))

    def test_refresh_twice_is_byte_identical(self):
        first = backfill.refresh_pieces(PID, now=NOW)
        path = Path(first["path"])
        self.assertTrue(first["changed"])
        self.assertEqual((first["total"], first["by_kind"]["component"], first["by_kind"]["decision"]), (21, 9, 2))
        before = path.read_bytes()
        second = backfill.refresh_pieces(PID, now=LATER)
        self.assertFalse(second["changed"])
        self.assertEqual(path.read_bytes(), before)
        ledger = json.loads(before)
        self.assertEqual({p["recorded_at"] for p in ledger["pieces"]}, {NOW})
        self.assertEqual(ledger["history"], [])

    def test_a_changed_statement_is_versioned_by_refresh(self):
        backfill.refresh_pieces(PID, now=NOW)
        write_glossary(PID, [{"term": "Razón social", "definition": "Denominación legal inscripta del proveedor.",
                              "canonical": "legal_name", "not_confuse": "", "source": ids()["project_pedido"], "inferred": False}])
        result = backfill.refresh_pieces(PID, now=LATER)
        ledger = pieces.load_ledger(PID)
        row = by_id(ledger["pieces"])["term:razon_social"]
        self.assertTrue(result["changed"])
        self.assertEqual((row["version"], row["recorded_at"]), (2, LATER))
        self.assertEqual(by_id(ledger["pieces"])["term:cuit"]["status"], "superseded")  # no longer stated
        self.assertEqual(by_id(ledger["pieces"])["term:cuit"]["status_reason"], "no_longer_stated")
        before = pieces.as_of(ledger, "2026-12-13T12:00:00+00:00")
        self.assertEqual(by_id(before)["term:razon_social"]["narrative"], "Nombre legal del proveedor registrado.")

    def test_retired_source_supersedes_piece(self):
        backfill.refresh_pieces(PID, now=NOW)
        design, sad = ids()["design"], ids()["sad"]
        retire(design, "retired")
        retire(sad, "superseded")
        backfill.refresh_pieces(PID, now=LATER)
        ledger = pieces.load_ledger(PID)
        rows = by_id(ledger["pieces"])
        screen = rows[f"screen:{design}.S1"]
        self.assertEqual((screen["status"], screen["status_reason"], screen["retracted_at"], screen["version"]),
                         ("superseded", "source_retired", LATER, 1))
        self.assertEqual(rows[f"component:{design}.S2-E02"]["status_reason"], "source_retired")
        fact = rows["system_fact:B2.el_proveedor_se_identifica_por_cuit"]
        self.assertEqual((fact["status"], fact["status_reason"]), ("superseded", "source_superseded"))
        self.assertEqual(rows["decision:GAP-SCOPE"]["status"], "current")  # its source is untouched
        self.assertEqual(len(ledger["pieces"]), 21)  # superseded, never deleted
        self.assertEqual(by_id(pieces.as_of(ledger, "2026-12-13T12:00:00+00:00"))[screen["piece_id"]]["status"], "current")
        self.assertNotIn(screen["piece_id"], by_id(pieces.as_of(ledger, "2026-12-14T12:00:00+00:00")))
        retire(design, "current")  # the source is back: the piece comes back through history
        backfill.refresh_pieces(PID, now="2026-12-15T10:00:00+00:00")
        back = by_id(pieces.load_ledger(PID)["pieces"])[screen["piece_id"]]
        self.assertEqual((back["status"], back["version"]), ("current", 2))

    def test_a_piece_with_a_live_citation_survives_a_retired_one(self):
        ctx = backfill._ctx(PID)
        piece = pieces.make_piece(kind="term", key="k", title="t", narrative="n", certainty="confirmed", scope=ctx.scope(),
                                  citations=[backfill._cite(ctx, ids()["design"], "q1"), backfill._cite(ctx, ids()["sad"], "q2")])
        retire(ids()["design"], "retired")
        ctx = backfill._ctx(PID)
        self.assertEqual(backfill._apply_source_validity(ctx, [piece])[0]["status"], "current")

    def test_pieces_carry_client_id_and_source_kind(self):
        rows = {r["id"]: r for r in load_source_manifest(PID)["registry"]}
        for piece in backfill.extract_all(PID):
            self.assertEqual(piece["scope"]["client_id"], "_own")
            self.assertEqual(piece["scope"]["project_id"], PID)
            for cite in piece["citations"]:
                if cite["source_id"] in rows:
                    self.assertEqual(cite["kind"], rows[cite["source_id"]]["kind"])
        run_ok(["init", "KBC", "--client", "ACME"])
        write_glossary("KBC", [{"term": "Alta", "definition": "Registro de un proveedor nuevo.", "canonical": "",
                                "not_confuse": "", "source": "", "inferred": False}])
        backfill.refresh_pieces("KBC", now=NOW)
        stored = pieces.load_ledger("KBC")["pieces"]
        self.assertEqual([(p["piece_id"], p["scope"]["client_id"], p["citations"]) for p in stored], [("term:alta", "ACME", [])])

    def test_no_sources_no_ledger(self):
        run_ok(["init", "KBE"])
        result = backfill.refresh_pieces("KBE", now=NOW)
        self.assertEqual((result["changed"], result["total"]), (False, 0))
        self.assertFalse(Path(result["path"]).exists())


class UncitedConfirmedTests(BackfillCase):
    def test_make_piece_downgrades_confirmed_without_a_source_citation(self):
        scope = {"project_id": PID, "change_id": None, "client_id": "_own"}
        for cites in ([], [{"source_id": None, "path": "x.md", "quote": "q"}]):
            piece = pieces.make_piece(kind="term", key="k", title="K", narrative="n", certainty="confirmed", scope=scope,
                                      citations=cites)
            self.assertEqual(piece["certainty"], "inferred")
        cited = pieces.make_piece(kind="term", key="k", title="K", narrative="n", certainty="confirmed", scope=scope,
                                  citations=[{"source_id": "F-01", "path": "1_sources/request/a.md", "quote": "q"}])
        self.assertEqual(cited["certainty"], "confirmed")

    def test_project_decision_with_an_unmapped_event_is_inferred_and_never_a_candidate(self):
        ctx = backfill._ctx(PID)
        ctx.events.clear()  # a pre-0.50 event id maps to no source row
        found = by_id(backfill.from_decisions(PID, ctx))
        self.assertEqual(found["decision:GAP-SCOPE"]["certainty"], "inferred")
        self.assertEqual(found["decision:GAP-SCOPE"]["citations"], [])

    def test_glossary_entry_without_source_is_inferred(self):
        entry = {"term": "Alta", "definition": "Registro de un proveedor.", "canonical": "", "not_confuse": "", "source": "",
                 "inferred": False}
        with mock.patch("sentinel.glossary.load_glossary", return_value=[entry]):
            (piece,) = backfill.from_glossary(PID)
        self.assertEqual(piece["certainty"], "inferred")

    def test_klu_without_a_quote_is_inferred(self):
        unit = {"id": "KLU-9", "status": "CONFIRMED", "statement": "El proveedor tiene CUIT.", "evidence": {}, "links": []}
        with mock.patch("sentinel.core.io.read_json", return_value={"units": [unit]}):
            (piece,) = backfill.from_klu(PID)
        self.assertEqual(piece["certainty"], "inferred")

    def test_change_decision_without_quote_or_answers_file_is_inferred(self):
        item = {"id": "GAP-X", "answer": "Se aprueba.", "question": "¿Se aprueba?", "citations": []}
        with mock.patch("sentinel.decision_memory.closed_decisions", return_value=[item]), \
                mock.patch.object(backfill, "_answer_sources", return_value={}):  # injects: no answers file maps the decision
            found = [p for p in backfill.from_decisions(PID) if p["piece_id"] == f"decision:{CID}.GAP-X"]
        self.assertEqual([p["certainty"] for p in found], ["inferred"])


if __name__ == "__main__":
    unittest.main()
