"""H29b R4: the read-only MCP knowledge tools, their output schemas and the kb/core + piece resources.

`mcp` is not installed: a fake server records what build_server registers; RealMcpServer runs where it is."""
from __future__ import annotations

import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_kb_backfill import NOW, PID, BackfillCase  # noqa: E402

from sentinel import mcp as sentinel_mcp  # noqa: E402
from sentinel.knowledge import backfill, mcp_schema  # noqa: E402


def validate(value, schema, path="$"):
    """A tiny JSON Schema subset: type, enum, required, properties, items."""
    kinds = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool,
             "null": type(None)}
    if "enum" in schema:
        assert value in schema["enum"], f"{path}: {value!r} not in {schema['enum']}"
    if "type" in schema:
        wanted = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        assert any(isinstance(value, kinds[t]) and not (t in ("integer", "number") and isinstance(value, bool))
                   for t in wanted), f"{path}: {type(value).__name__} is not {wanted}"
    if isinstance(value, dict):
        for key in schema.get("required", []):
            assert key in value, f"{path}: missing {key}"
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                validate(value[key], sub, f"{path}.{key}")
    if isinstance(value, list) and "items" in schema:
        for n, item in enumerate(value):
            validate(item, schema["items"], f"{path}[{n}]")


class _FakeServer:
    def __init__(self, name, **kwargs):
        self.kwargs, self.tools, self.options, self.resources = kwargs, {}, {}, {}

    def tool(self, name=None, description=None, structured_output=None, **_):
        def decorator(fn):
            self.tools[name or fn.__name__] = fn
            self.options[name] = {"description": description, "structured_output": structured_output}
            return fn

        return decorator

    def resource(self, uri, **kwargs):
        def decorator(fn):
            self.resources[uri] = fn
            return fn

        return decorator


class _SchemaServer(_FakeServer):
    """tool() takes output_schema (and structured_output): the schema is what must be passed."""

    def tool(self, name=None, description=None, output_schema=None, structured_output=None, **_):
        def decorator(fn):
            self.tools[name] = fn
            self.options[name] = {"output_schema": output_schema, "structured_output": structured_output}
            return fn

        return decorator


class _OldServer:
    """An older `mcp`: tool() takes no structured_output and there is no resource()."""

    def __init__(self, name, **kwargs):
        self.tools = {}

    def tool(self, name=None, description=None):
        def decorator(fn):
            self.tools[name] = fn
            return fn

        return decorator


def build(cls=_FakeServer):
    module = types.ModuleType("mcp.server.mcpserver")
    module.MCPServer = type("MCPServer", (cls,), {})
    mods = {"mcp": types.ModuleType("mcp"), "mcp.server": types.ModuleType("mcp.server"), "mcp.server.mcpserver": module}
    with mock.patch.dict(sys.modules, mods):
        return sentinel_mcp.build_server()


class KbToolCase(BackfillCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        patcher.start()
        self.addCleanup(patcher.stop)
        backfill.refresh_pieces(PID, now=NOW)

    def ok(self, name, result):
        self.assertEqual(result["exit_code"], 0, result)
        validate(result, mcp_schema.KB_OUTPUT_SCHEMAS[name])
        return result["output"]


class ToolContract(KbToolCase):
    def test_search_matches_schema_and_has_resource_links(self):
        out = self.ok("kb_search", sentinel_mcp.kb_search(PID, "razón social del proveedor"))
        self.assertIn(out["evidence"], ("weak", "present"))
        self.assertTrue(out["hits"])
        for hit in out["hits"]:
            self.assertEqual(hit["resource_link"]["type"], "resource_link")
            self.assertTrue(hit["resource_link"]["uri"].startswith(f"sentinel://{PID}/piece/"))
        detailed = self.ok("kb_search", sentinel_mcp.kb_search(PID, "razón social del proveedor", response_format="detailed", kind="term,decision", limit=2))
        self.assertLessEqual(len(detailed["hits"]), 2)
        self.assertIn("narrative", detailed["hits"][0])
        self.assertNotIn("narrative", out["hits"][0])

    def test_no_evidence_is_flagged(self):
        out = self.ok("kb_search", sentinel_mcp.kb_search(PID, "zzzqqq xylophone"))
        self.assertEqual((out["evidence"], out["hits"]), ("none", []))

    def test_bad_inputs_are_errors(self):
        self.assertNotEqual(sentinel_mcp.kb_search("../x", "q")["exit_code"], 0)
        self.assertNotEqual(sentinel_mcp.kb_get("../x", "term:a")["exit_code"], 0)
        self.assertNotEqual(sentinel_mcp.kb_history("../x", "term:a")["exit_code"], 0)
        self.assertEqual(sentinel_mcp.kb_search(PID, "")["exit_code"], 3)
        self.assertEqual(sentinel_mcp.kb_search(PID, "x", kind="nope")["exit_code"], 3)
        self.assertEqual(sentinel_mcp.kb_search(PID, "x", response_format="verbose")["exit_code"], 3)
        self.assertEqual(sentinel_mcp.kb_get(PID, "term:no-such")["exit_code"], 3)
        self.assertEqual(sentinel_mcp.kb_history(PID, "term:no-such")["exit_code"], 3)
        with self.assertRaises(Exception):
            sentinel_mcp.raise_on_failure(sentinel_mcp.kb_get(PID, "term:no-such"))

    def test_get_and_expand_and_history(self):
        got = self.ok("kb_get", sentinel_mcp.kb_get(PID, "term:razon_social"))
        self.assertEqual(got["piece"]["piece_id"], "term:razon_social")
        self.assertIn("citations", got["piece"])
        concise = self.ok("kb_get", sentinel_mcp.kb_get(PID, "term:razon_social", response_format="concise"))
        self.assertNotIn("citations", concise["piece"])
        screen = next(p for p in backfill.pieces.load_ledger(PID)["pieces"] if p["kind"] == "screen")
        deep = self.ok("kb_get", sentinel_mcp.kb_get(PID, screen["piece_id"], expand=2))
        self.assertTrue(deep["neighbors"])
        self.assertTrue(all(n["hops"] in (1, 2) for n in deep["neighbors"]))
        hist = self.ok("kb_history", sentinel_mcp.kb_history(PID, "term:razon_social"))
        self.assertEqual(hist["versions"][0]["piece_id"], "term:razon_social")

    def test_walk_does_not_go_through_a_superseded_neighbour(self):
        ledger = backfill.pieces.load_ledger(PID)
        a, b, c, d = ledger["pieces"][:4]
        for row in (a, b, c, d):
            row["links"] = []
        a["links"] = [{"rel": "relates_to", "target": b["piece_id"]}, {"rel": "relates_to", "target": c["piece_id"]}]
        b["status"] = "superseded"
        b["links"] = [{"rel": "relates_to", "target": d["piece_id"]}]
        c["links"] = [{"rel": "relates_to", "target": d["piece_id"]}]
        self.assertTrue(backfill.pieces.save_ledger(PID, ledger))
        got = self.ok("kb_get", sentinel_mcp.kb_get(PID, a["piece_id"], expand=2))
        self.assertEqual({n["piece_id"]: n["hops"] for n in got["neighbors"]}, {c["piece_id"]: 1, d["piece_id"]: 2})
        b["links"] = []
        c["links"] = []
        self.assertTrue(backfill.pieces.save_ledger(PID, ledger))
        got = self.ok("kb_get", sentinel_mcp.kb_get(PID, a["piece_id"], expand=2))
        self.assertEqual([n["piece_id"] for n in got["neighbors"]], [c["piece_id"]])

    def test_missing_ledger_is_empty_search(self):
        out = self.ok("kb_search", sentinel_mcp.kb_search("NOLEDGER", "proveedor"))
        self.assertEqual((out["evidence"], out["hits"]), ("none", []))


class Resources(KbToolCase):
    def test_kb_core_is_cited_and_capped(self):
        core = sentinel_mcp.kb_core(PID)
        self.assertIn("[decision:", core)
        self.assertRegex(core, r"— F-\d+")
        import re

        body = [l for l in core.splitlines()[1:] if l.startswith("- ") and not l.startswith("... ")]
        self.assertTrue(body)
        for line in body:
            self.assertTrue(re.search(r"— F-\d+(:\d+(-\d+)?)?$", line) or line.startswith("- [GAP-"), line)
        self.assertLessEqual(len(core), mcp_schema.KB_CORE_MAX_CHARS)
        small = sentinel_mcp.kb_core(PID, max_chars=300)
        self.assertLessEqual(len(small), 300)
        self.assertRegex(small.splitlines()[-1], r"^\.\.\. \d+ (more|más)$")
        content = lambda text: sum(1 for l in text.splitlines() if l.startswith("- "))  # noqa: E731
        self.assertEqual(int(small.splitlines()[-1].split()[1]), content(core) - content(small))  # no headers counted

    def test_spanish_core_headings_keep_their_accents(self):
        with mock.patch("sentinel.workspace.read_state", return_value={"project_language": "es"}):
            core = sentinel_mcp.kb_core(PID)
            small = sentinel_mcp.kb_core(PID, max_chars=300)
        self.assertIn("núcleo de conocimiento", core)
        self.assertIn("Decisiones confirmadas", core)
        self.assertRegex(small.splitlines()[-1], r"^\.\.\. \d+ más$")
        for plain in ("nucleo", "criticas", "Terminos"):
            self.assertNotIn(plain, core)

    def test_piece_resource_and_escaped_id(self):
        body = json.loads(sentinel_mcp.piece_resource(PID, "term:razon_social"))
        self.assertEqual(body["piece"]["piece_id"], "term:razon_social")
        with self.assertRaises(ValueError):
            sentinel_mcp.piece_resource(PID, "term:nope")
        with self.assertRaises(ValueError):
            sentinel_mcp.kb_core("../x")
        self.assertEqual(mcp_schema.piece_uri(PID, "a#2 b"), f"sentinel://{PID}/piece/a%232%20b")


class Registration(unittest.TestCase):
    def test_tools_and_resources_registered(self):
        server = build()
        for name in ("sentinel_kb_search", "sentinel_kb_get", "sentinel_kb_history"):
            self.assertIn(name, server.tools)
            self.assertTrue(server.options[name]["structured_output"])
        self.assertEqual(set(server.resources), {"sentinel://{project_id}/kb/core", "sentinel://{project_id}/piece/{piece_id}"})
        self.assertIn("never answer", server.kwargs["instructions"])
        self.assertIn("sentinel_kb_search", sentinel_mcp.TOOL_DESCRIPTIONS["retrieve"])
        self.assertTrue({"kb_search", "kb_get", "kb_history"} <= sentinel_mcp.MCP_ONLY_TOOLS)

    def test_output_schema_is_passed_when_accepted(self):
        server = build(_SchemaServer)
        for name in ("kb_search", "kb_get", "kb_history"):
            self.assertEqual(server.options[f"sentinel_{name}"]["output_schema"], mcp_schema.KB_OUTPUT_SCHEMAS[name])
            self.assertIsNone(server.options[f"sentinel_{name}"]["structured_output"])

    def test_older_server_still_builds(self):
        server = build(_OldServer)
        self.assertIn("sentinel_kb_search", server.tools)
        self.assertFalse(hasattr(server, "resource"))


def _real_mcp() -> bool:
    import importlib.util

    try:
        return importlib.util.find_spec("mcp.server") is not None
    except ModuleNotFoundError:
        return False


def _structured(result):
    """What a real server's call_tool hands back, as the structured payload (mcp 1 tuple, mcp 2 CallToolResult)."""
    if isinstance(result, tuple):
        return result[1]
    for attr in ("structured_content", "structuredContent"):
        if getattr(result, attr, None) is not None:
            return getattr(result, attr)
    return result


@unittest.skipUnless(_real_mcp(), "needs the real `mcp` package (pip install -e .[mcp])")
class RealMcpServer(KbToolCase):
    """CI runs this with mcp 1 (fastmcp) and mcp 2 (mcpserver): a bare `dict` return broke both at build time."""

    def test_kb_tools_build_publish_their_schema_and_return_structured_output(self):
        import asyncio

        server = sentinel_mcp.build_server()
        listed = {tool.name: tool for tool in asyncio.run(server.list_tools())}
        for name in ("kb_search", "kb_get", "kb_history"):
            tool = listed[f"sentinel_{name}"]
            schema = getattr(tool, "output_schema", None) or getattr(tool, "outputSchema", None)  # mcp 2 / mcp 1
            self.assertEqual(schema, mcp_schema.KB_OUTPUT_SCHEMAS[name], name)
        result = asyncio.run(server.call_tool("sentinel_kb_search", {"project_id": PID, "query": "razón social del proveedor"}))
        payload = _structured(result)
        self.assertEqual(payload["exit_code"], 0, payload)
        validate(payload, mcp_schema.KB_OUTPUT_SCHEMAS["kb_search"])
        piece_id = payload["output"]["hits"][0]["piece_id"]
        got = _structured(asyncio.run(server.call_tool("sentinel_kb_get", {"project_id": PID, "piece_id": piece_id})))
        validate(got, mcp_schema.KB_OUTPUT_SCHEMAS["kb_get"])
        history = _structured(asyncio.run(server.call_tool("sentinel_kb_history", {"project_id": PID, "piece_id": piece_id})))
        validate(history, mcp_schema.KB_OUTPUT_SCHEMAS["kb_history"])


if __name__ == "__main__":
    unittest.main()
