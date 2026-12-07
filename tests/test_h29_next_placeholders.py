"""H29-09 (0.54.0, SC-10a): `/next` hands a command with placeholder values; run verbatim it recorded "..." as the BA's reason.

Compras / supplier registration. Sentinel now refuses a free-text flag (`--reason`, `--ba`, `--tech`, `--evidence`) that is
entirely a placeholder, and `/next` (and `sentinel_next`) lists the flags still to fill in `needs_input`.
"""
from __future__ import annotations

import json
import unittest

from sentinel.core.text import is_placeholder, placeholder_flags
from tests.inc9d_support import FX, JsonBackend, cli, ok, stage, workdir
from tests.test_h27_export_v2 import CID, PID, ExportCase

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

ZZ = "ZZP1"


class Helpers(unittest.TestCase):
    def test_is_placeholder(self) -> None:
        for value in ("...", " ... ", "\u2026", "", "   ", "<reason>", "<C-01>"):
            self.assertTrue(is_placeholder(value), value)
        for value in ("PATH", "FILE", "ARCHIVO", "ID", "GAP", "TEXT", "TEXTO", "accepted|rejected", "pedido|linea_de_base"):
            self.assertTrue(is_placeholder(value), value)  # M-4: the bare words Sentinel prints
        # only the exact upper-case tokens: real words (one-word reasons too) are never refused
        for value in ("Treasury owns it ... until Q3", "no corresponde", "<a> y <b>", "path", "Text", "Id", "Treasury",
                      "PATH to the form", "yes / no", "accepted | rejected", "a|b c"):
            self.assertFalse(is_placeholder(value), value)

    def test_placeholder_flags(self) -> None:
        self.assertEqual(placeholder_flags('/gaps P --change C --id G --impact operativo --reason "..."'), ["--reason"])
        self.assertEqual(placeholder_flags('/split P --move --unit <C-01> --reason "..." --ba "..." --tech "..."'),
                         ["--unit", "--reason", "--ba", "--tech"])
        self.assertEqual(placeholder_flags("/export P --artifact brief --final"), [])
        self.assertEqual(placeholder_flags("/sync P --source PATH --change C"), ["--source"])
        self.assertEqual(placeholder_flags("/gaps P --id GAP --disposition accepted|rejected --reason TEXT"),
                         ["--id", "--disposition", "--reason"])


class Refusal(unittest.TestCase):
    def setUp(self) -> None:
        self._cm = workdir()
        self._cm.__enter__()
        self.addCleanup(self._cm.__exit__, None, None, None)
        ok("init", ZZ)

    @staticmethod
    def workspace_bytes() -> dict[str, bytes]:
        from sentinel.core.paths import workspace_path

        base = workspace_path(ZZ)
        return {str(path.relative_to(base)): path.read_bytes() for path in sorted(base.rglob("*"))
                if path.is_file() and path.name != "lock" and not path.name.endswith(".bak")}  # the lock and the backup are bookkeeping

    def test_placeholder_reason_is_refused_before_anything_runs(self) -> None:
        before = self.workspace_bytes()
        self.assertTrue(before, "the workspace has no files to protect")
        for argv, flag in (
            (["gaps", ZZ, "--id", "GAP-METRIC-SOURCE", "--impact", "operativo", "--reason", "..."], "--reason"),
            (["gaps", ZZ, "--id", "GAP-METRIC-SOURCE", "--impact", "operativo", "--reason", "<reason>"], "--reason"),
            (["extract", ZZ, "--reject-item", "X", "--reason", "..."], "--reason"),
            (["split", ZZ, "--confirm", "--ba", "..."], "--ba"),
        ):
            res = cli(*argv)
            self.assertEqual(res.code, 3, (argv, res.err))
            self.assertIn(flag, res.err)
            self.assertIn("BA", res.err)
            self.assertEqual(self.workspace_bytes(), before, f"{argv} changed the workspace (gap row, state or log) before refusing")

    def test_spanish_workspace_refuses_in_spanish(self) -> None:
        stage(["request_alta_es.md"], FX)
        ok("ingest", ZZ, "--source", "input/request_alta_es.md")  # a Spanish request makes the workspace Spanish
        res = cli("gaps", ZZ, "--id", "GAP-X", "--impact", "operativo", "--reason", "...")
        self.assertEqual(res.code, 3)
        self.assertIn("palabras del BA", res.err)

    def test_a_real_reason_with_dots_is_not_refused_as_a_placeholder(self) -> None:
        res = cli("gaps", ZZ, "--id", "GAP-X", "--impact", "operativo", "--reason", "pending Treasury ... answer")
        self.assertNotIn("BA's own words", res.err)


class NextNeedsInput(ExportCase):
    def test_change_next_lists_the_flags_to_fill(self) -> None:
        step = self.next_step()
        self.assertIn('--reason "..."', step["command"], step)
        self.assertEqual(step["needs_input"], ["--reason"])

    def test_mcp_next_carries_the_same_needs_input(self) -> None:
        from sentinel.mcp import run_cli  # what the `sentinel_next` tool calls

        payload = run_cli(["next", PID, "--change", CID])
        self.assertEqual(payload["output"]["needs_input"], ["--reason"], payload)

    def test_a_command_without_placeholder_has_empty_needs_input(self) -> None:
        from tests.helpers import class_deferred
        from sentinel.core.io import forget_read_snapshots

        class_deferred(PID, CID)
        forget_read_snapshots()
        step = self.next_step()
        self.assertEqual(step["needs_input"], [])


if __name__ == "__main__":
    unittest.main()
