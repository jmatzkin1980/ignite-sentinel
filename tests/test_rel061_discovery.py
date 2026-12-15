"""REL-061 discovery defects B1-B5: each one reproduced on a synthetic Compras workspace (ALTA_PROV)."""
from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from sentinel import mcp as sentinel_mcp
from sentinel.cli import main
from sentinel.core.graph import nodes_by_type

ROOT = Path(__file__).resolve().parents[1]
FX = ROOT / "tests" / "fixtures" / "inc9b"
P = "ALTA_PROV"


def cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 1
    return code, out.getvalue(), err.getvalue()


class Rel061Case(unittest.TestCase):
    def setUp(self) -> None:
        self.old_cwd, self.old_backend = Path.cwd(), os.environ.get("SENTINEL_MEMORY_BACKEND")
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)
        for name in ("request_alta_en.md", "answers_alta_en.md", "assumptions_alta_en.json", "reopen_users_en.md",
                     "change_request_en.md"):
            shutil.copy(FX / name, self.temp / name)

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        if self.old_backend is None:
            os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
        else:
            os.environ["SENTINEL_MEMORY_BACKEND"] = self.old_backend
        shutil.rmtree(self.temp, ignore_errors=True)

    def ok(self, *argv: str) -> dict:
        code, out, err = cli(*argv)
        self.assertEqual(code, 0, err)
        return json.loads(out[out.index("{"):]) if "{" in out else {}

    def project(self) -> None:
        self.ok("init", P)
        self.ok("ingest", P, "--source", "request_alta_en.md")


class AssumeOnClosedQuestion(Rel061Case):
    def test_b1_next_step_reopens_a_checklist_gap_and_then_the_assumption_registers(self) -> None:
        self.project()
        self.ok("resolve-gaps", P, "--source", "answers_alta_en.md")
        code, _, err = cli("assume", P, "--source", "assumptions_alta_en.json")
        self.assertEqual(code, 3)
        self.assertIn("GAP-USERS is already CLOSED", err)
        self.assertNotIn("--disposition", err)  # a checklist gap refuses a disposition
        self.assertIn(f"/resolve-gaps {P} --source", err)
        self.assertIn("reopened_false_premise", err)
        self.assertEqual(cli("gaps", P, "--id", "GAP-USERS", "--disposition", "accepted")[0], 3)  # why the old step failed
        self.ok("resolve-gaps", P, "--source", "reopen_users_en.md")  # the step as the message gives it
        self.assertEqual(self.ok("assume", P, "--source", "assumptions_alta_en.json")["accepted"], ["ASM-USERS-SCOPE"])


class RegenerateContextRequest(Rel061Case):
    def test_b2_regenerating_an_obsolete_or_closed_ctx_keeps_its_state_and_reports_it_skipped(self) -> None:
        self.project()
        for final, domain in (("obsolete", "technology"), ("closed", "design")):
            ctx = self.ok("context-request", P, "--domain", domain)["context_request_id"]
            if final == "closed":
                self.ok("context-request", P, "--id", ctx, "--status", "answered")
            self.ok("context-request", P, "--id", ctx, "--status", final, "--reason", "done")
            again = self.ok("context-request", P, "--domain", domain)
            self.assertEqual((again["context_request_id"], again["status"]), (ctx, final))
            self.assertIn("skipped", again)
            node = next(n for n in nodes_by_type(P, "context_request") if n["id"] == ctx)
            self.assertEqual(node["status"], final)

    def test_b2_an_answered_ctx_is_still_reopened_by_regenerating(self) -> None:
        self.project()
        ctx = self.ok("context-request", P, "--domain", "technology")["context_request_id"]
        self.ok("context-request", P, "--id", ctx, "--status", "answered")
        self.ok("context-request", P, "--domain", "technology")
        self.assertEqual(next(n for n in nodes_by_type(P, "context_request") if n["id"] == ctx)["status"], "active")


class McpKnowledgeErrors(unittest.TestCase):
    def test_b3_an_invalid_project_id_has_the_cli_exit_code(self) -> None:
        code = cli("status", "../x")[0]
        self.assertEqual(code, 3)
        for result in (sentinel_mcp.kb_search("../x", "q"), sentinel_mcp.kb_get("../x", "term:a"),
                       sentinel_mcp.kb_history("../x", "term:a"), sentinel_mcp.gap_elicitation("../x", "GAP-USERS")):
            self.assertEqual(result["exit_code"], code)
            json.dumps(result)


class ExtractAndRetrieve(Rel061Case):
    def change(self) -> str:
        self.project()
        self.ok("resolve-gaps", P, "--source", "answers_alta_en.md")
        return self.ok("ingest", P, "--source", "change_request_en.md", "--change")["change_id"]

    def test_b4_confirm_all_with_nothing_proposed_says_so(self) -> None:
        chg = self.change()
        self.ok("extract", P, "--change", chg)
        result = self.ok("extract", P, "--change", chg, "--confirm", "all")
        self.assertEqual(result["confirmed"], [])
        self.assertIn("nothing proposed to confirm", result["message"])
        self.assertIn("nothing proposed", result["note"])

    def test_b5_retrieve_of_an_unknown_change_is_refused(self) -> None:
        chg = self.change()
        code, _, err = cli("retrieve", P, "--query", "supplier", "--workflow", "brief", "--change", "CHG-999")
        # the refusal every --change command gives (get_change: a GateRefusal, exit 4)
        self.assertEqual(code, cli("extract", P, "--change", "CHG-999")[0])
        self.assertEqual(code, 4)
        self.assertIn("CHG-999", err)
        self.assertEqual(cli("retrieve", P, "--query", "supplier", "--workflow", "brief", "--change", chg)[0], 0)
        self.assertEqual(cli("retrieve", P, "--timeline", "--change", "CHG-999")[0], 4)


if __name__ == "__main__":
    unittest.main()
