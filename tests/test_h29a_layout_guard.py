"""H29a R-a (Task 1): no module of `sentinel/` names a 0.5x workspace folder outside the layout table.

Every string literal (docstrings and f-string parts included) of `sentinel/**/*.py` is matched against the legacy
folder names. Only `core/layout.py` (the table), `migrate.py` (the one reader of the old layout) and
`governed_artifacts.py` (loaded without the package by the deny hook, ruling R2) may name them. The files that still
do today are listed in `tests/h29a_guard_allowlist.txt`; each task that moves a module to `layout` removes it from
the list, and the list must end empty (ruling R3).
"""
from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "sentinel"
ALLOWLIST = Path(__file__).resolve().parent / "h29a_guard_allowlist.txt"
# R11: 0[0-9]_ also catches the 00_raw sub-folders (00_client_requirement) and 09_request named alone
LEGACY = re.compile(r"0[0-9]_[a-z][a-z_]*|memory\.lancedb|\.series_work")
EXCLUDED = {"core/layout.py", "migrate.py", "governed_artifacts.py"}


def legacy_hits(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return sorted((node.lineno, match.group(0)) for node in ast.walk(tree)
                  if isinstance(node, ast.Constant) and isinstance(node.value, str)
                  for match in [LEGACY.search(node.value)] if match)


def files_with_hits() -> dict[str, list[tuple[int, str]]]:
    found = {}
    for path in sorted(PACKAGE.rglob("*.py")):
        relative = path.relative_to(PACKAGE).as_posix()
        if relative in EXCLUDED:
            continue
        hits = legacy_hits(path)
        if hits:
            found[relative] = hits
    return found


def allowlist() -> set[str]:
    lines = ALLOWLIST.read_text(encoding="utf-8").splitlines()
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


if __name__ == "__main__":
    unittest.main()
