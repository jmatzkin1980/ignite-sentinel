"""IMP-449 (H28 3b, H28-14): a new test reaches its state through commands, never by injecting it.

A test that builds the workspace state by hand can assert a state no command ever produces (the fabricated
`WorkspaceState` of the old `test_next_step_journey` was CLEAN while the workspace had blocking gaps open). This module is
a ratchet: it scans `tests/*.py` for three injection signals and compares the result with the committed baseline
`tests/injected_state_allowlist.txt`.

Signals (found by parsing each module with `ast`, so strings, comments and docstrings never count):

- `private_patch`: `patch("sentinel.<...>._name")` or `patch.object(X, "_name")` where `X` is bound by an import from
  `sentinel` (`mock.patch`, `unittest.mock.patch`, decorators included). Dunders (`__init__`) are not private.
  Environment shims that only isolate the memory backend (`ENVIRONMENT_SHIMS`, e.g. `_connect_lancedb`) inject no
  workspace state and do not count.
- `typed_state`: a direct `WorkspaceState(...)` / `StateLine(...)` call, outside the module that tests the type itself
  (`TYPED_STATE_HOME`).
- `state_write`: a call to `update_state(...)` (any import alias), or a write call (`write_text`, `write_json`, `json.dump`,
  `open(..., "w")`, ...) whose target or arguments name a `state.json` file (a string literal ending in `state.json`, a
  `state_path(...)` call, or a local name assigned from one of those).

What fails: a module not in the baseline with a signal, a count above its baseline, and a baseline row that went stale
(the module is gone or injects less: lower the row, so 3c lowers the ceiling without hand edits). Counts may only go down.

False positives / a legitimate new injection: put `# injects: <reason>` on a line of that call; the call then does not
count. A bare `# injects:` with no reason still counts. If a whole pattern is a false positive (a new environment shim),
add it to `ENVIRONMENT_SHIMS` with its reason, in the same diff, so a reviewer sees it.

Regenerate the baseline (only downwards is free; a raise shows in the diff): `python -m tests.test_walk_first_rule --write`.
The reason column of an existing row is kept by `--write`.
"""
from __future__ import annotations

import ast
import io
import re
import sys
import tempfile
import tokenize
import unittest
from pathlib import Path


TESTS = Path(__file__).resolve().parent
ALLOWLIST = TESTS / "injected_state_allowlist.txt"
SIGNALS = ("private_patch", "typed_state", "state_write")
DEFAULT_REASON = "baseline 0.47.0: written before the walk-first rule; 3c retires it"

# Private names whose patch only isolates the environment (no network, json backend) and fabricates no workspace state.
ENVIRONMENT_SHIMS = {
    "_connect_lancedb": "forces the json memory backend so a test never opens LanceDB (no network rule)",
}
TYPED_STATE = {"WorkspaceState", "StateLine"}
TYPED_STATE_HOME = {"test_h28_core_state.py"}  # the module that tests the state type itself
WRITE_CALLS = {"write_text", "write_bytes", "write_json", "write_json_if_changed", "write_text_if_changed", "dump",
               "atomic_write", "_atomic_write"}
STATE_FILE = re.compile(r"(?:^|[/\\])state\.json$")
JUSTIFIED = re.compile(r"#\s*injects:\s*\S")
# Every signal needs one of these words in the source (an import alias still names the original): a module without any
# of them is not parsed, which keeps the scan of the whole suite fast.
TRIGGERS = ("patch", "WorkspaceState", "StateLine", "update_state", "state.json", "state_path", '"state"')


def _dotted(node: ast.AST) -> str:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _private(name: str) -> bool:
    return name.startswith("_") and not (name.startswith("__") and name.endswith("__")) and name not in ENVIRONMENT_SHIMS


def _string(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


class _Module:
    """Import bindings of one module: local names bound from `sentinel`, and aliases of the watched names."""

    def __init__(self, nodes: list[ast.AST]) -> None:
        self.sentinel_names: set[str] = set()
        self.aliases: dict[str, str] = {}
        for node in nodes:
            if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "sentinel":
                for alias in node.names:
                    self.sentinel_names.add(alias.asname or alias.name)
                    self.aliases[alias.asname or alias.name] = alias.name
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] == "sentinel":
                        self.sentinel_names.add(alias.asname or alias.name.split(".")[0])

    def name_of(self, func: ast.AST) -> str:
        """The real name a call goes to: `foo(...)` resolves its import alias, `a.b.foo(...)` is `foo`."""
        if isinstance(func, ast.Name):
            return self.aliases.get(func.id, func.id)
        return func.attr if isinstance(func, ast.Attribute) else ""


def _is_patch(func: ast.AST) -> bool:
    dotted = _dotted(func)
    return dotted == "patch" or dotted.endswith(".patch")


def _private_patch(call: ast.Call, module: _Module) -> bool:
    func = call.func
    if _is_patch(func):
        target = _string(call.args[0]) if call.args else _string(next((k.value for k in call.keywords if k.arg == "target"), None))
        if target is None or not target.startswith("sentinel."):
            return False
        return any(_private(part) for part in target.split(".")[1:])
    if isinstance(func, ast.Attribute) and func.attr == "object" and _is_patch(func.value) and len(call.args) >= 2:
        attribute = _string(call.args[1])
        owner = _dotted(call.args[0]).split(".")[0]
        return attribute is not None and _private(attribute) and owner in module.sentinel_names
    return False


def _names_state_file(node: ast.AST, module: _Module, state_names: set[str]) -> bool:
    """True when the expression IS a state.json path (not when it only reads one to build another path)."""
    text = _string(node)
    if text is not None:
        return bool(STATE_FILE.search(text))
    if isinstance(node, ast.Name):
        return node.id in state_names
    if isinstance(node, ast.JoinedStr):  # f"workspaces/{project}/state.json"
        return any(_names_state_file(piece, module, state_names) for piece in node.values[-1:])
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):  # ws / "state.json"
        return _names_state_file(node.right, module, state_names)
    if isinstance(node, ast.Call):
        name = module.name_of(node.func)
        if name == "state_path":
            return True
        if name in {"rel", "artifact_path"}:  # layout.rel("state") / layout.artifact_path(ws, "state"): the same file
            return any(_string(arg) == "state" for arg in node.args[:2])
        if name in {"Path", "PurePath", "join", "joinpath", "resolve", "absolute"}:  # Path(".../state.json"), os.path.join
            last = node.args[-1:] or ([node.func.value] if isinstance(node.func, ast.Attribute) else [])
            return any(_names_state_file(piece, module, state_names) for piece in last)
    return False


def _keyword(call: ast.Call, name: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _write_target(call: ast.Call, name: str) -> list[ast.AST]:
    """Only the expressions that say WHERE a call writes: reading state.json to write elsewhere is not a state write."""
    receiver = [call.func.value] if isinstance(call.func, ast.Attribute) else []
    if name == "dump":  # json.dump(obj, fh)
        return call.args[1:2] or [k for k in [_keyword(call, "fp")] if k is not None]
    if name == "open":  # open(path, "w") or path.open("w")
        mode_at = 0 if receiver else 1
        mode = _string(call.args[mode_at]) if len(call.args) > mode_at else _string(_keyword(call, "mode"))
        if mode is None or not any(flag in mode for flag in "wax+"):
            return []
        return receiver + call.args[:1] if not receiver else receiver
    first = call.args[:1] or [k for k in [_keyword(call, "path")] if k is not None]
    return receiver + first  # path.write_text(...) / write_json(path, ...) / io.write_text(path, ...)


def _state_write(call: ast.Call, module: _Module, state_names: set[str]) -> bool:
    name = module.name_of(call.func)
    if name == "update_state":
        return True
    if name not in WRITE_CALLS and name != "open":
        return False
    return any(_names_state_file(piece, module, state_names) for piece in _write_target(call, name))


def _justified_lines(source: str) -> set[int]:
    lines = set()
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT and JUSTIFIED.search(token.string):
                lines.add(token.start[0])
    except (tokenize.TokenError, IndentationError):
        pass
    return lines


SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


def _outside_body(node: ast.AST) -> list[ast.AST]:
    """The parts of a function evaluated in the enclosing scope: decorators (`@patch(...)`) and defaults."""
    parts = list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]
    return parts + list(getattr(node, "decorator_list", []))


def _own_nodes(scope: ast.AST) -> list[ast.AST]:
    """Nodes of one scope, without the bodies of the functions nested in it."""
    stack = [scope.body] if isinstance(scope, ast.Lambda) else list(scope.body)
    own = []
    while stack:
        node = stack.pop()
        own.append(node)
        stack.extend(_outside_body(node) if isinstance(node, SCOPES) else ast.iter_child_nodes(node))
    return own


def _scoped_calls(scope: ast.AST, module: _Module, outer: frozenset):
    """Each call with the names that hold a state.json path in its scope (`state = ws / "state.json"`).

    Names are per function (plus the enclosing ones), so `path` holding state.json in one test does not mark an unrelated
    `path.write_text(...)` in another.
    """
    own = _own_nodes(scope)
    names = set(outer)
    grew = True
    while grew:  # `a = ws / "state.json"; b = a` in any order
        before = len(names)
        for node in own:
            if isinstance(node, ast.Assign) and _names_state_file(node.value, module, names):
                names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        grew = len(names) > before
    frozen = frozenset(names)
    for node in own:
        if isinstance(node, ast.Call):
            yield node, frozen
        if isinstance(node, SCOPES):
            yield from _scoped_calls(node, module, frozen)


def scan_source(source: str, name: str = "module.py") -> dict[str, int]:
    """Signal -> count for one module's source; a call with `# injects: <reason>` on one of its lines does not count."""
    counts = dict.fromkeys(SIGNALS, 0)
    if not any(trigger in source for trigger in TRIGGERS):
        return counts
    tree = ast.parse(source)
    module = _Module(list(ast.walk(tree)))
    justified = _justified_lines(source) if "injects:" in source else set()
    for node, state_names in _scoped_calls(tree, module, frozenset()):
        if justified & set(range(node.lineno, (node.end_lineno or node.lineno) + 1)):
            continue
        if _private_patch(node, module):
            counts["private_patch"] += 1
        elif module.name_of(node.func) in TYPED_STATE and name not in TYPED_STATE_HOME:
            counts["typed_state"] += 1
        elif _state_write(node, module, state_names):
            counts["state_write"] += 1
    return counts


def scan(tests_dir: Path = TESTS) -> dict[str, dict[str, int]]:
    """Module -> signal -> count, only modules with at least one signal."""
    found = {}
    for path in sorted(tests_dir.glob("*.py")):
        counts = scan_source(path.read_text(encoding="utf-8"), path.name)
        if any(counts.values()):
            found[path.name] = counts
    return found


def read_allowlist(path: Path = ALLOWLIST) -> dict[str, dict]:
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cells = [cell.strip() for cell in line.split("|")]
        rows[cells[0]] = {**{signal: int(cells[1 + i]) for i, signal in enumerate(SIGNALS)}, "reason": cells[4]}
    return rows


def render_allowlist(found: dict[str, dict[str, int]], reasons: dict[str, str]) -> str:
    header = [
        "# IMP-449 (H28 3b): test modules that inject workspace state, with their ceiling per signal.",
        "# Generated by `python -m tests.test_walk_first_rule --write`; do not edit counts by hand (the reason column is kept).",
        "# A count may only go down; a new module or a higher count fails tests/test_walk_first_rule.py.",
        "# module | " + " | ".join(SIGNALS) + " | reason",
    ]
    rows = [" | ".join([name, *(str(found[name][s]) for s in SIGNALS), reasons.get(name, DEFAULT_REASON)])
            for name in sorted(found)]
    return "\n".join(header + rows) + "\n"


def write_allowlist() -> int:
    reasons = {name: row["reason"] for name, row in read_allowlist().items()} if ALLOWLIST.exists() else {}
    found = scan()
    from sentinel.core.io import write_text
    write_text(ALLOWLIST, render_allowlist(found, reasons), root=TESTS, newline="\n")
    return len(found)


class WalkFirstRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.found = scan()
        cls.allowed = read_allowlist()

    def test_no_new_module_injects_state(self) -> None:
        new = {name: counts for name, counts in self.found.items() if name not in self.allowed}
        self.assertEqual(new, {}, "these modules inject state: reach it through commands, or justify the line with "
                                  "`# injects: <reason>` (see the module docstring)")

    def test_no_module_injects_more_than_its_baseline(self) -> None:
        raised = {name: {s: (self.allowed[name][s], n) for s, n in counts.items() if n > self.allowed[name][s]}
                  for name, counts in self.found.items() if name in self.allowed}
        self.assertEqual({k: v for k, v in raised.items() if v}, {}, "count rose above the baseline (baseline, now)")

    def test_every_listed_module_still_exists_and_still_injects(self) -> None:
        stale = {name: {s: (row[s], self.found.get(name, {}).get(s, 0)) for s in SIGNALS
                        if self.found.get(name, {}).get(s, 0) < row[s]}
                 for name, row in self.allowed.items()}
        self.assertEqual({k: v for k, v in stale.items() if v}, {},
                         "lower the baseline: `python -m tests.test_walk_first_rule --write` (baseline, now)")

    def test_the_allowlist_is_what_write_produces(self) -> None:
        reasons = {name: row["reason"] for name, row in self.allowed.items()}
        self.assertEqual(ALLOWLIST.read_text(encoding="utf-8"), render_allowlist(
            {name: {s: row[s] for s in SIGNALS} for name, row in self.allowed.items()}, reasons))

    def test_a_justified_line_needs_a_reason(self) -> None:
        source = ("from sentinel.workspace import update_state\n"
                  "update_state('P', health='CLEAN')  # injects:\n"
                  "update_state('P', health='DIRTY')  # injects:   \n"
                  "update_state('P', health='CLEAN')  # injects: unit test of update_state itself\n")
        self.assertEqual(scan_source(source)["state_write"], 2)

    def test_the_scan_sees_each_signal(self) -> None:
        source = '''
import json
import os
from pathlib import Path
from unittest import mock
from unittest.mock import patch
from sentinel import readiness_verdict
from sentinel.core.state import update_state as workspace_update_state
from sentinel.memory import ContextBroker
from sentinel.workspace import state_path, write_json
from sentinel.workspace_state import StateLine, WorkspaceState

@patch("sentinel.readiness_verdict._brief_state", lambda *a: "ok")
def a(ws: Path):
    mock.patch.object(readiness_verdict, "_open_ears_gaps", list)
    WorkspaceState(project_id="P")
    StateLine("x", "y")
    workspace_update_state("P", health="CLEAN")
    (ws / "state.json").write_text("{}", encoding="utf-8")
    state = ws / "state.json"
    state.write_text("{}")
    write_json(state_path("P"), {})
    with open(ws / "state.json", "w") as fh:
        json.dump({}, fh)
    Path(os.path.join(str(ws), "state.json")).open("w").close()
    write_json(f"workspaces/{ws.name}/state.json", {})
'''
        self.assertEqual(scan_source(source), {"private_patch": 2, "typed_state": 2, "state_write": 7})

    def test_the_scan_ignores_what_injects_nothing(self) -> None:
        source = '''
import json
from pathlib import Path
from unittest import mock
from unittest.mock import patch
import subprocess
from sentinel.memory import ContextBroker
from sentinel import cli

def a(ws: Path):
    """update_state(P) and WorkspaceState( in a docstring; patch("sentinel.x._y")."""
    # update_state("P") in a comment
    patch.object(ContextBroker, "_connect_lancedb", lambda self: None)
    patch("sentinel.memory.ContextBroker._connect_lancedb", None)
    patch.object(ContextBroker, "__init__", None)
    patch.object(subprocess, "_private", None)
    patch("sentinel.cli.main", None)
    mock.patch.dict("os.environ", {"SENTINEL_MEMORY_BACKEND": "json"})
    json.loads((ws / "state.json").read_text(encoding="utf-8"))
    (ws / "knowledge_state.json").write_text("{}")
    (ws / ".sentinel" / "state.json.bak").write_text("{}")
    open(ws / "state.json").read()
    final = ws / json.loads((ws / "state.json").read_text(encoding="utf-8"))["final_export"]
    final.write_text("edited by hand", encoding="utf-8")
'''
        self.assertEqual(scan_source(source), dict.fromkeys(SIGNALS, 0))

    def test_a_state_path_name_is_local_to_its_function(self) -> None:
        source = '''
def reads(ws):
    path = f"workspaces/{ws}/state.json"
    return open(path).read()

def writes_a_theme(ws):
    path = ws / "theme.json"
    path.write_text("{}")

def writes_state(ws):
    state = ws / "state.json"
    def inner():
        state.write_text("{}")
'''
        self.assertEqual(scan_source(source)["state_write"], 1)

    def test_typed_state_is_allowed_where_the_type_is_tested(self) -> None:
        source = "from sentinel.workspace_state import WorkspaceState\nWorkspaceState(project_id='P')\n"
        self.assertEqual(scan_source(source, "test_h28_core_state.py")["typed_state"], 0)
        self.assertEqual(scan_source(source, "test_other.py")["typed_state"], 1)

    def test_a_new_module_with_a_signal_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "test_new_feature.py").write_text(
                "from sentinel.workspace import update_state\nupdate_state('P', health='CLEAN')\n", encoding="utf-8")
            Path(tmp, "test_clean.py").write_text("import unittest\n", encoding="utf-8")
            found = scan(Path(tmp))
        self.assertEqual(list(found), ["test_new_feature.py"])
        self.assertNotIn("test_new_feature.py", self.allowed)

    def test_next_step_journey_is_clean(self) -> None:
        """Closes H28-14 once W-B's walks land: /next is tested by walks, not a fabricated WorkspaceState."""
        self.assertNotIn("test_next_step_journey.py", self.allowed)
        self.assertEqual(scan_source((TESTS / "test_next_step_journey.py").read_text(encoding="utf-8"),
                                     "test_next_step_journey.py"), dict.fromkeys(SIGNALS, 0))


if __name__ == "__main__":
    if "--write" in sys.argv:
        print(f"{write_allowlist()} modules written to {ALLOWLIST.relative_to(TESTS.parent)}")
    else:
        unittest.main()
