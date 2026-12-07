"""H29-13 (CD-06) and H29-14 (CD-08), 0.54.0: the MCP contract and the refusal language.

H29-13: `--describe` lists as required the parameters a tool really requires (`status` needs only the project,
`story_status` has no `evidence`, `retrieve` needs only the project and says `query`/`workflow` in its text).
H29-14: an unknown `--change` refused together with `--release` answers in the workspace language, not in Spanish.
"""
from __future__ import annotations

import ast
import unittest

from sentinel.mcp import TOOL_DESCRIPTIONS, describe_tools
from tests.guide_paths import ROOT
from tests.inc9d_support import FX, JsonBackend, P, cli, ok, stage, workdir

MCP = ROOT / "sentinel" / "mcp.py"
_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def signature_required() -> dict[str, set[str]]:
    """The parameters without a default of each `sentinel_<tool>` function in sentinel/mcp.py, read from the source."""
    required: dict[str, set[str]] = {}
    for node in ast.walk(ast.parse(MCP.read_text(encoding="utf-8"))):
        if isinstance(node, ast.FunctionDef) and node.name.startswith("sentinel_"):
            args = node.args
            positional = [a.arg for a in args.args[: len(args.args) - len(args.defaults)]]
            keyword = [a.arg for a, default in zip(args.kwonlyargs, args.kw_defaults) if default is None]
            required[node.name.removeprefix("sentinel_")] = set(positional + keyword)
    return required


class TestDescribeMatchesSignatures(unittest.TestCase):
    def test_describe_required_matches_signatures(self) -> None:
        signatures = signature_required()
        described = {tool["name"].removeprefix("sentinel_"): set(tool["required"]) for tool in describe_tools()}
        self.assertEqual(described, signatures)
    def test_the_three_reported_tools_name_their_real_requirements(self) -> None:
        described = {tool["name"]: tool["required"] for tool in describe_tools()}
        self.assertEqual(described["sentinel_status"], ["project_id"])
        self.assertNotIn("evidence", described["sentinel_story_status"])
        self.assertEqual(described["sentinel_retrieve"], ["project_id"])
        self.assertIn("timeline", TOOL_DESCRIPTIONS["retrieve"])


class TestUnknownChangeRefusalFollowsWorkspaceLanguage(unittest.TestCase):
    def test_unknown_change_refusal_follows_workspace_language(self) -> None:
        with workdir():
            stage(["request_alta_en.md"], FX)
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            res = cli("status", P, "--change", "CHG-001", "--release", "r1")
            self.assertEqual(res.code, 3)
            self.assertIn("--release with --change exists", res.err)
            self.assertNotIn("corré", res.err)

    def test_unknown_change_refusal_is_spanish_in_a_spanish_workspace(self) -> None:
        with workdir():
            stage(["request_alta_es.md"], FX)
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_es.md")
            res = cli("status", P, "--change", "CHG-001", "--release", "r1")
            self.assertEqual(res.code, 3)
            self.assertIn("--release con --change existe", res.err)
            self.assertIn("corré", res.err)


if __name__ == "__main__":
    unittest.main()
