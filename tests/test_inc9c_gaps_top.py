"""IMP-439 (D-03): /gaps --top brings every blocking question first; change-only and --id messages."""
from __future__ import annotations

import os
import unittest

from tests.test_guide_scenarios_project import FX, FX_ES, P, cli, ok, stage, workdir


def blocking_ids() -> list[str]:
    return ok("status", P).json["verdict"]["blocking_open"]


class _Json(unittest.TestCase):
    def setUp(self) -> None:
        self._old = os.environ.get("SENTINEL_MEMORY_BACKEND")
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"

    def tearDown(self) -> None:
        if self._old is None:
            os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
        else:
            os.environ["SENTINEL_MEMORY_BACKEND"] = self._old


class TestTopBlockingFirst(_Json):
    def thin(self, top: str) -> dict:
        stage(["note_short_alta_en.md"])
        ok("init", P)
        ok("ingest", P, "--source", "input/note_short_alta_en.md")
        ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
        return ok("gaps", P, "--top", top).json

    def test_top_never_omits_blocking_while_listing_medium(self) -> None:
        with workdir():
            rnd = self.thin("5")
            blocking = set(blocking_ids())
            self.assertIn("GAP-ACCEPTANCE", blocking)
            ids = [g["id"] for g in rnd["round"]]
            self.assertTrue(blocking <= set(ids), (blocking, ids))
            self.assertEqual(set(ids[:len(blocking)]), blocking)
            self.assertNotIn("message", rnd)

    def test_top_with_more_blocking_than_n_lists_all_blocking(self) -> None:
        with workdir():
            rnd = self.thin("2")
            blocking = blocking_ids()
            self.assertGreater(len(blocking), 2)
            self.assertEqual(sorted(g["id"] for g in rnd["round"]), sorted(blocking))
            self.assertEqual(rnd["blocking_over_top"], len(blocking) - 2)
            self.assertIn(str(len(blocking)), rnd["message"])

    def test_top_en_es_same_blocking_set(self) -> None:
        counts = {}
        for lang, name, root in (("en", "request_alta_en.md", FX), ("es", "pedido_alta.md", FX_ES)):
            with workdir():
                stage([name], root)
                ok("init", P)
                ok("ingest", P, "--source", f"input/{name}")
                ok("brief", P, "--profile", "UI", "--genesis", "greenfield")
                blocking = set(blocking_ids())
                ids = {g["id"] for g in ok("gaps", P, "--top", "1").json["round"]}
                self.assertEqual(ids, blocking, lang)
                counts[lang] = sorted(blocking)
        self.assertEqual(counts["en"], counts["es"])


class TestMessages(_Json):
    def test_top_with_only_change_workspace_message(self) -> None:
        with workdir():
            stage(["change_request_en.md"])
            ok("init", P)
            ok("ingest", P, "--source", "input/change_request_en.md", "--change")
            res = cli("gaps", P, "--top", "3")
            self.assertEqual(res.code, 4)
            self.assertIn("only has changes", res.err)
            self.assertIn("/gaps --top does not apply to the change", res.err)
            self.assertIn("/next --change", res.err)
            self.assertNotIn("before /ingest", res.err)
            self.assertIn("next step: /next ALTA_PROV --change CHG-001", res.err)

    def test_gaps_id_without_disposition_message(self) -> None:
        with workdir():
            stage(["note_short_alta_en.md"])
            ok("init", P)
            ok("ingest", P, "--source", "input/note_short_alta_en.md")
            res = cli("gaps", P, "--id", "GAP-SCOPE")
            self.assertEqual(res.code, 3)
            self.assertIn("--disposition", res.err)
            self.assertIn("missing what to do", res.err)
            res = cli("gaps", P, "--disposition", "accepted")
            self.assertEqual(res.code, 3)
            self.assertIn("--id GAP-X", res.err)


if __name__ == "__main__":
    unittest.main()
