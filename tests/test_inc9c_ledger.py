"""IMP-439 (task 16): the defect marks of the scenario suites agree with the inc 9c ledger.

A test marked `@expected_defect("D-nn")` pins a defect that is still open. Once the ledger says `fixed` the mark must be gone,
or the suite would keep calling a working feature an expected failure. The ledger itself is git-ignored, so the committed
table `INC9C_LEDGER` in `tests/guide_paths.py` carries the statuses.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from tests.guide_paths import INC9C_LEDGER

TESTS = Path(__file__).resolve().parent
SUITES = (tuple(sorted(path.name for path in TESTS.glob("test_guide_scenarios_*.py")))
          + tuple(sorted(path.name for path in TESTS.glob("test_h28_*.py")))
          + tuple(sorted(path.name for path in TESTS.glob("test_h29_*.py")))
          + tuple(sorted(path.name for path in TESTS.glob("test_h29a_*.py"))) + ("test_consistency.py",))
MARK = re.compile(r"^\s*@expected_defect\(\s*[\"']((?:D|H28|H29)-\d+[a-z]?)[\"']\s*\)", re.MULTILINE)


def marks() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for name in SUITES:
        for defect in MARK.findall((TESTS / name).read_text(encoding="utf-8")):
            found.setdefault(defect, []).append(name)
    return found


class TestLedgerMarks(unittest.TestCase):
    def test_table_states_are_known(self) -> None:
        self.assertEqual(set(INC9C_LEDGER.values()) - {"fixed", "documented", "dropped", "deferred", "open"}, set())

    def test_no_mark_names_a_fixed_defect(self) -> None:
        stale = {d: files for d, files in marks().items() if INC9C_LEDGER.get(d) == "fixed"}
        self.assertEqual(stale, {}, "remove these expected_defect marks: the ledger says the defect is fixed")

    def test_every_mark_names_a_known_defect(self) -> None:
        unknown = {d: files for d, files in marks().items() if d not in INC9C_LEDGER}
        self.assertEqual(unknown, {}, "add the id to INC9C_LEDGER in tests/guide_paths.py")

    def test_the_scanner_sees_a_mark(self) -> None:
        self.assertEqual(MARK.findall('    @expected_defect("D-99")\n    def test_x(self):'), ["D-99"])


if __name__ == "__main__":
    unittest.main()
