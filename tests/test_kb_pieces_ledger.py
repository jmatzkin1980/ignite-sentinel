"""H29b R2 task 1: the piece registry and the versioned pieces ledger (synthetic Compras domain)."""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import run_ok  # noqa: E402

from sentinel.core import layout  # noqa: E402
from sentinel.knowledge import pieces, registry  # noqa: E402

SCOPE = {"project_id": "COMP", "change_id": None, "client_id": "_own"}
T1, T2, T3 = "2026-12-01T10:00:00+00:00", "2026-12-02T10:00:00+00:00", "2026-12-03T10:00:00+00:00"


def term(name="Razón social", narrative="Nombre legal del proveedor.", **extra):
    return pieces.make_piece(
        kind="term", key=pieces.canonical_key(name), title=name, narrative=narrative, certainty="confirmed",
        scope=SCOPE, citations=[{"source_id": "F-01", "path": "1_sources/request/pedido.md", "line_start": 3,
                                 "line_end": 3, "quote": narrative}], **extra)


def ledger(*emitted, previous=None, now=T1):
    return pieces.merge_pieces(previous or pieces.empty_ledger("COMP"), list(emitted), now)


class Registry(unittest.TestCase):
    def test_lenses_and_kinds(self):
        self.assertEqual(registry.KINDS["decision"]["lens"], "interactions")
        self.assertEqual(registry.KINDS["screen"]["lens"], "design")
        self.assertEqual(registry.KINDS["system_fact"]["lens"], "technical")
        self.assertEqual(registry.KINDS["requirement"]["lens"], "business")
        self.assertEqual(registry.KINDS["system_fact"]["attrs"], ("block", "ref", "brief_place"))
        self.assertEqual(registry.KINDS["fact"]["attrs"], ("klu_status",))
        self.assertEqual(registry.STATUSES, ("pending", "current", "superseded", "contradicted"))

    def test_lens_for_source_kind_reads_the_kind_registry(self):
        self.assertEqual(registry.lens_for_source_kind("meetings"), "interactions")
        self.assertEqual(registry.lens_for_source_kind("design"), "design")
        self.assertIsNone(registry.lens_for_source_kind("nope"))

    def test_layout_key_is_v2_state_file(self):
        self.assertTrue(layout.rel("kb_pieces_json").endswith(".sentinel/state/discovery/knowledge_pieces.json"))


class Model(unittest.TestCase):
    def test_piece_id_is_kind_and_canonical_key(self):
        piece = term()
        self.assertEqual(pieces.make_piece(kind="term", key=pieces.canonical_key("Razón social"), title="t",
                                           narrative="n", citations=[], certainty="confirmed", scope=SCOPE)["piece_id"],
                         "term:razon_social")
        self.assertEqual(piece["piece_id"], "term:razon_social")
        self.assertEqual((piece["lens"], piece["origin"], piece["status"]), ("business", "deterministic", "current"))
        self.assertEqual(len(piece["fingerprint"]), 16)

    def test_canonical_key_folds_accents_case_and_symbols(self):
        self.assertEqual(pieces.canonical_key("  CUIT / Tax-ID (AFIP) "), "cuit_tax_id_afip")
        self.assertEqual(len(pieces.canonical_key("x" * 200)), 80)

    def test_unknown_kind_or_attr_raises(self):
        common = dict(key="k", title="t", narrative="n", citations=[], certainty="confirmed", scope=SCOPE)
        with self.assertRaises(ValueError):
            pieces.make_piece(kind="gizmo", **common)
        with self.assertRaises(ValueError):
            pieces.make_piece(kind="term", attrs={"colour": "red"}, **common)
        with self.assertRaises(ValueError):
            pieces.make_piece(kind="term", **{**common, "certainty": "sure"})

    def test_cache_path_citation_dropped(self):
        piece = pieces.make_piece(
            kind="term", key="k", title="t", narrative="n", certainty="confirmed", scope=SCOPE,
            citations=[{"source_id": "F-01", "path": ".sentinel/cache/originals/x.md", "quote": "secret"},
                       {"source_id": "F-02", "path": "workspaces/_own/projects/COMP/.sentinel/cache/o.md", "quote": "s"},
                       {"source_id": "F-03", "path": "1_sources/request/a.md", "quote": "ok"}])
        self.assertEqual([c["source_id"] for c in piece["citations"]], ["F-03"])
        self.assertEqual(set(piece["citations"][0]),
                         {"source_id", "path", "line_start", "line_end", "quote", "match", "role", "kind"})

    def test_fingerprint_ignores_quote_order_and_title(self):
        a = term(attrs={"canonical": "razon"})
        b = term(attrs={"canonical": "razon"})
        b["title"] = "other"
        self.assertEqual(a["fingerprint"], b["fingerprint"])
        self.assertNotEqual(a["fingerprint"], term(narrative="Otra definición.")["fingerprint"])


class Merge(unittest.TestCase):
    def test_merge_unchanged_keeps_recorded_at_and_bytes(self):
        first = ledger(term(), now=T1)
        second = pieces.merge_pieces(first, [term()], T2)
        self.assertEqual(json.dumps(first), json.dumps(second))
        self.assertEqual(second["pieces"][0]["recorded_at"], T1)

    def test_merge_changed_fingerprint_versions_into_history(self):
        first = ledger(term(), now=T1)
        second = pieces.merge_pieces(first, [term(narrative="Denominación legal registrada del proveedor.")], T2)
        row = second["pieces"][0]
        self.assertEqual((row["version"], row["recorded_at"], row["supersedes"]), (2, T2, ["term:razon_social@v1"]))
        old = second["history"][0]
        self.assertEqual((old["version"], old["retracted_at"], old["superseded_by"]),
                         (1, T2, "term:razon_social@v2"))
        self.assertEqual(old["narrative"], "Nombre legal del proveedor.")

    def test_missing_piece_becomes_superseded_not_deleted(self):
        first = ledger(term(), term("CUIT", "Clave tributaria."), now=T1)
        second = pieces.merge_pieces(first, [term("CUIT", "Clave tributaria.")], T2)
        gone = next(p for p in second["pieces"] if p["piece_id"] == "term:razon_social")
        self.assertEqual((gone["status"], gone["status_reason"], gone["retracted_at"]),
                         ("superseded", "no_longer_stated", T2))
        again = pieces.merge_pieces(second, [term("CUIT", "Clave tributaria.")], T3)
        self.assertEqual(json.dumps(second), json.dumps(again))

    def test_missing_piece_takes_reason_from_context(self):
        first = ledger(term(), now=T1)
        second = pieces.merge_pieces(first, [], T2, reasons={"term:razon_social": "source_retired"})
        self.assertEqual(second["pieces"][0]["status_reason"], "source_retired")

    def test_emitted_superseded_flips_in_place_and_comes_back_through_history(self):
        first = ledger(term(), now=T1)
        retired = term()
        retired["status"], retired["status_reason"] = "superseded", "source_retired"
        second = pieces.merge_pieces(first, [retired], T2)
        row = second["pieces"][0]
        self.assertEqual((row["status"], row["status_reason"], row["retracted_at"], row["version"]),
                         ("superseded", "source_retired", T2, 1))
        third = pieces.merge_pieces(second, [term()], T3)
        self.assertEqual((third["pieces"][0]["status"], third["pieces"][0]["version"]), ("current", 2))
        self.assertEqual(third["history"][0]["status"], "superseded")

    def test_collision_gets_deterministic_suffix(self):
        one, two = term(narrative="Definición A."), term(narrative="Definición B.")
        a = ledger(one, two)
        b = ledger(two, one)
        self.assertEqual(json.dumps(a), json.dumps(b))
        ids = [p["piece_id"] for p in a["pieces"]]
        self.assertEqual(len(ids), 2)
        plain = [i for i in ids if "#" not in i]
        suffixed = [i for i in ids if "#" in i]
        self.assertEqual(plain, ["term:razon_social"])
        loser = max((one, two), key=lambda p: p["fingerprint"])
        self.assertEqual(suffixed, [f"term:razon_social#{pieces.sha8(loser['fingerprint'])}"])

    def test_identical_duplicates_collapse(self):
        self.assertEqual(len(ledger(term(), term())["pieces"]), 1)

    def test_pieces_sorted_and_summary(self):
        payload = ledger(term("Zeta"), term("Alfa"))
        self.assertEqual([p["piece_id"] for p in payload["pieces"]], ["term:alfa", "term:zeta"])
        self.assertEqual(payload["artifact"], "knowledge_pieces")
        self.assertEqual(payload["version"], 1)
        self.assertEqual(payload["kinds_version"], registry.KINDS_VERSION)
        self.assertEqual(payload["summary"]["total"], 2)
        self.assertEqual(payload["summary"]["by_kind"], {"term": 2})

    def test_merge_does_not_mutate_inputs(self):
        first = ledger(term(), now=T1)
        before = copy.deepcopy(first)
        pieces.merge_pieces(first, [term(narrative="Cambió.")], T2)
        self.assertEqual(first, before)

    def test_unversioned_fields_refresh_in_place(self):
        first = ledger(term(), now=T1)
        moved = term()
        moved["citations"][0]["line_start"] = moved["citations"][0]["line_end"] = 9
        second = pieces.merge_pieces(first, [moved], T2)
        row = second["pieces"][0]
        self.assertEqual((row["version"], row["recorded_at"], row["citations"][0]["line_start"]), (1, T1, 9))
        self.assertEqual(second["history"], [])


class AsOf(unittest.TestCase):
    def test_as_of_returns_superseded_before_invalidation(self):
        v1 = ledger(term(), now=T1)
        v2 = pieces.merge_pieces(v1, [term(narrative="Denominación legal registrada.")], T2)
        before = pieces.as_of(v2, "2026-12-01T12:00:00+00:00")
        after = pieces.as_of(v2, "2026-12-02T12:00:00+00:00")
        self.assertEqual([p["narrative"] for p in before], ["Nombre legal del proveedor."])
        self.assertEqual([p["narrative"] for p in after], ["Denominación legal registrada."])
        self.assertEqual(pieces.as_of(v2, "2026-11-30T00:00:00+00:00"), [])

    def test_as_of_excludes_retracted_in_place(self):
        first = ledger(term(), now=T1)
        second = pieces.merge_pieces(first, [], T2)
        then = pieces.as_of(second, "2026-12-01T12:00:00+00:00")
        self.assertEqual([(p["status"], p["status_reason"]) for p in then], [("current", None)])  # as it stood then
        self.assertEqual(pieces.as_of(second, "2026-12-02T12:00:00+00:00"), [])

    def test_history_of_lists_versions_oldest_first(self):
        v1 = ledger(term(), now=T1)
        v2 = pieces.merge_pieces(v1, [term(narrative="Denominación.")], T2)
        v3 = pieces.merge_pieces(v2, [], T3, reasons={"term:razon_social": "source_retired"})
        chain = pieces.history_of(v3, "term:razon_social")
        self.assertEqual([r["version"] for r in chain], [1, 2])
        self.assertEqual(chain[0]["superseded_by"], "term:razon_social@v2")
        self.assertEqual(chain[-1]["status_reason"], "source_retired")
        self.assertEqual(pieces.history_of(v3, "term:nope"), [])


class Storage(unittest.TestCase):
    def setUp(self):
        self.old = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        run_ok(["init", "COMP"])

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def test_missing_ledger_loads_empty(self):
        payload = pieces.load_ledger("COMP")
        self.assertEqual((payload["project_id"], payload["pieces"], payload["history"]), ("COMP", [], []))

    def test_save_is_false_when_bytes_unchanged(self):
        payload = ledger(term())
        self.assertTrue(pieces.save_ledger("COMP", payload))
        self.assertFalse(pieces.save_ledger("COMP", payload))
        loaded = pieces.load_ledger("COMP")
        self.assertEqual(loaded, payload)
        self.assertFalse(pieces.save_ledger("COMP", pieces.merge_pieces(loaded, [term()], T2)))


class CollisionStability(unittest.TestCase):
    def test_the_variant_matching_the_previous_row_keeps_the_bare_id(self):
        old_text, other = "Definición Z.", "Definición A."
        first = ledger(term(narrative=old_text))
        self.assertEqual([p["piece_id"] for p in first["pieces"]], ["term:razon_social"])
        a, b = term(narrative=old_text), term(narrative=other)
        # whichever sorts first, the statement already stored under the bare id keeps it
        second = pieces.merge_pieces(first, [b, a], T2)
        bare = next(p for p in second["pieces"] if p["piece_id"] == "term:razon_social")
        self.assertEqual(bare["narrative"], old_text)
        self.assertEqual(bare["version"], 1)
        self.assertEqual(second["history"], [])


if __name__ == "__main__":
    unittest.main()
