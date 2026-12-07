"""H29a R-a (Task 1): no module of `sentinel/` names a 0.5x workspace folder outside the layout table.

Every string literal (docstrings and f-string parts included) of `sentinel/**/*.py` is matched against the legacy
folder names. Only `core/layout.py` (the table), `migrate.py` (the one reader of the old layout) and
`governed_artifacts.py` (loaded without the package by the deny hook, ruling R2) may name them. The files that still
do today are listed in `tests/h29a_guard_allowlist.txt`; each task that moves a module to `layout` removes it from
the list, and the list must end empty (ruling R3).

Second check (ruling R13): a string literal that is a bare workspace path of the state (``"state.json"``,
``".sentinel"``, ``".sentinel/hand_edits"``, an f-string part ``"/state.json"``) builds a path the regex above cannot
see. Outside ``core/paths.py``, ``core/state.py``, ``core/layout.py`` and ``migrate.py`` such paths go through
``core.paths.state_path`` or ``layout`` keys; today's offenders are in ``tests/h29a_guard_state_allowlist.txt``.
Prose that names the file (``"state.json is missing"``) is not a path literal and is not matched.
"""
from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "sentinel"
ALLOWLIST = Path(__file__).resolve().parent / "h29a_guard_allowlist.txt"
STATE_ALLOWLIST = Path(__file__).resolve().parent / "h29a_guard_state_allowlist.txt"
# R11: 0[0-9]_ also catches the 00_raw sub-folders (00_client_requirement) and 09_request named alone
LEGACY = re.compile(r"0[0-9]_[a-z][a-z_]*|memory\.lancedb|\.series_work")
EXCLUDED = {"core/layout.py", "migrate.py", "governed_artifacts.py"}
# R13: a whole literal that is a path of the state: `.sentinel[/...]` or `[.../]state.json`, with an optional leading `/`
STATE_PATH = re.compile(r"/?(?:\.sentinel(?:/[\w.\-]+)*/?|(?:[\w.\-]+/)*state\.json)")
STATE_EXCLUDED = {"core/paths.py", "core/state.py", "core/layout.py", "migrate.py"}


def _string_constants(path: Path) -> list[ast.Constant]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [node for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)]


def legacy_hits(path: Path) -> list[tuple[int, str]]:
    return sorted((node.lineno, match.group(0)) for node in _string_constants(path)
                  for match in [LEGACY.search(node.value)] if match)


def state_path_hits(path: Path) -> list[tuple[int, str]]:
    return sorted((node.lineno, node.value) for node in _string_constants(path) if STATE_PATH.fullmatch(node.value))


def files_with_hits(find=legacy_hits, excluded=EXCLUDED) -> dict[str, list[tuple[int, str]]]:
    found = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        relative = path.relative_to(PACKAGE).as_posix()
        if relative in excluded:
            continue
        hits = find(path)
        if hits:
            found[relative] = hits
    return found


def allowlist(path: Path = ALLOWLIST) -> set[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")}


class TestLayoutGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.hits = files_with_hits()
        cls.allowed = allowlist()

    def test_no_new_module_names_a_legacy_folder(self) -> None:
        new = {name: hits[:3] for name, hits in self.hits.items() if name not in self.allowed}
        self.assertEqual(new, {}, "build workspace paths with sentinel.core.layout (rel/artifact_path), "
                                  "not with legacy folder literals")

    def test_allowlist_is_not_stale(self) -> None:
        stale = sorted(self.allowed - set(self.hits))
        self.assertEqual(stale, [], "these modules no longer name a legacy folder: remove them from "
                                    "tests/h29a_guard_allowlist.txt")

    def test_allowlist_lists_no_excluded_file(self) -> None:
        self.assertEqual(self.allowed & EXCLUDED, set())


class TestStatePathGuard(unittest.TestCase):
    """R13: no bare "state.json" / ".sentinel" path literal outside the state's own modules."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.hits = files_with_hits(state_path_hits, STATE_EXCLUDED)
        cls.allowed = allowlist(STATE_ALLOWLIST)

    def test_no_new_module_builds_a_state_path_by_hand(self) -> None:
        new = {name: hits[:3] for name, hits in self.hits.items() if name not in self.allowed}
        self.assertEqual(new, {}, "read the state through sentinel.core.paths.state_path (or layout keys such as "
                                  "\"state\", \"derived_state\", \"sentinel_dir\"), not with \"state.json\"/\".sentinel\" literals")

    def test_state_allowlist_is_not_stale(self) -> None:
        stale = sorted(self.allowed - set(self.hits))
        self.assertEqual(stale, [], "these modules no longer build a state path by hand: remove them from "
                                    "tests/h29a_guard_state_allowlist.txt")

    def test_state_allowlist_lists_no_excluded_file(self) -> None:
        self.assertEqual(self.allowed & STATE_EXCLUDED, set())

    def test_the_pattern_matches_paths_not_prose(self) -> None:
        for literal in ("state.json", ".sentinel", ".sentinel/", ".sentinel/hand_edits", "/state.json",
                        ".sentinel/derived/state.json"):
            self.assertIsNotNone(STATE_PATH.fullmatch(literal), literal)
        for prose in ("state.json is missing", "the .sentinel folder", "state.json#artifact_hashes", "derived"):
            self.assertIsNone(STATE_PATH.fullmatch(prose), prose)


if __name__ == "__main__":
    unittest.main()
