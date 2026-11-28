"""IMP-408: the flow x step matrix of the guide equals what /next can say."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from sentinel.commands import build_parser, skill_for_command
from sentinel.readiness_verdict import CHANGE_COMMANDS, NEXT_STEPS

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from guide_paths import PAGES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGE = PAGES["matrix"]
KEY = re.compile(r"^`([a-z_]+)`$")


def _cells(line: str) -> list[str]:
    escaped = "\\|"
    return [c.strip().replace(escaped, "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def _sections() -> dict[str, list[list[str]]]:
    sections: dict[str, list[list[str]]] = {}
    current = ""
    for line in PAGE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif line.startswith("|") and current:
            sections[current].append(_cells(line))
    return sections


def _verb(command: str) -> str:
    found = re.search(r"/([a-z][a-z-]*)", command)
    return found.group(1) if found else ""


def _keyed(section: str) -> dict[str, list[str]]:
    rows = {}
    for cells in _sections()[section]:
        found = KEY.match(cells[0])
        if found:
            rows[found.group(1)] = cells
    return rows


AFTER_BACKLOG = ("refine_backlog", "compose", "story_status", "implementation_feedback", "health", "annotate", "challenge", "scrutinize")
AFTER_BACKLOG_ARGV = {
    "refine_backlog": ["refine-backlog", "P", "--source", "PATH", "--change", "CHG-001"],
    "compose": ["compose", "P", "--source", "PATH", "--change", "CHG-001"],
    "story_status": ["story-status", "P", "--story", "US-001", "--set", "Done"],
    "implementation_feedback": ["implementation-feedback", "P", "--source", "PATH"],
    "health": ["validate", "P", "--change", "CHG-001"],
    "annotate": ["annotate", "P", "--source", "PATH", "--change", "CHG-001"],
    "challenge": ["challenge", "P", "--source", "PATH", "--change", "CHG-001"],
    "scrutinize": ["scrutinize", "P", "--source", "PATH", "--change", "CHG-001"],
}


class FlowMatrixTest(unittest.TestCase):
    def test_after_backlog_section(self):
        """IMP-433: the work after the backlog of a change: the skill, the command and the rule of the change path, per step."""
        rows = _keyed("Change path — after the backlog")
        self.assertEqual(set(rows), set(AFTER_BACKLOG))
        for key, cells in rows.items():
            with self.subTest(step=key):
                command = re.sub(r"`", "", cells[1]).replace("{pid}", "P").replace("{cid}", "CHG-001")
                self.assertEqual(cells[2], skill_for_command(command) or "—")
                self.assertEqual(_verb(cells[1]), _verb(command))
                build_parser().parse_args(AFTER_BACKLOG_ARGV[key])
                self.assertTrue(cells[3] and cells[4])
                self.assertRegex(cells[5], r"(?i)change")
                self.assertGreaterEqual(len(cells[5]), 30)
        self.assertEqual(rows["refine_backlog"][2], "sentinel-backlog-refine §Change")
        self.assertEqual(rows["compose"][2], "sentinel-compose §Change")
        self.assertIn("/validate {pid} --change {cid}", rows["health"][1])
        self.assertIn("/next", " ".join(r[5] for r in rows.values()))

    def test_every_project_step_has_a_row(self):
        rows = _keyed("Project path")
        self.assertEqual(set(rows), set(NEXT_STEPS))
        for key, cells in rows.items():
            with self.subTest(step=key):
                command = NEXT_STEPS[key][2]
                self.assertEqual(cells[2], skill_for_command(command) or "—")
                self.assertEqual(_verb(cells[1]), _verb(command))
                self.assertTrue(cells[3] and cells[4])

    def test_every_change_step_has_a_row_and_an_equivalent(self):
        rows = _keyed("Change path")
        self.assertEqual(set(rows), set(CHANGE_COMMANDS))
        for key, cells in rows.items():
            with self.subTest(step=key):
                command = CHANGE_COMMANDS[key].replace("{cross_command}", "/cross")
                expected = skill_for_command(command) if command else "—"
                self.assertEqual(cells[2], expected or "—")
                if command:
                    self.assertEqual(_verb(cells[1]), _verb(command))
                self.assertTrue(cells[3] and cells[4])
                equivalent = cells[5]
                found = re.match(r"^`(\w+)`", equivalent)
                if found:
                    self.assertIn(found.group(1), NEXT_STEPS)
                else:
                    self.assertRegex(equivalent, r"^none — .{20,}")

    def test_project_extraction_rows(self):
        rows = _keyed("Change path")
        for key in ("crosses", "extract_inventory", "extract_proposals", "extract_confirm", "extract_orphans",
                    "extract_verify"):
            with self.subTest(step=key):
                self.assertTrue(rows[key][5].startswith(f"`{key}`"), rows[key][5])
        self.assertTrue(rows["extract_confirm_flagged"][5].startswith("`extract_confirm`"))
        self.assertTrue(rows["extract_partial"][5].startswith("`extract_proposals`"))
        self.assertTrue(rows["extract_verify_result"][5].startswith("`extract_verify`"))
        self.assertTrue(rows["baseline"][5].startswith("`crosses`"))

    def test_change_release_cells(self):
        """H27 inc 7d: a change with a confirmed series asks for its specs and backlog release by release, and for the close."""
        rows = _keyed("Change path")
        for key in ("specs", "backlog"):
            with self.subTest(step=key):
                self.assertIn("--release", rows[key][1])
        self.assertIn("--close", rows["done"][3])

    def test_no_cell_promises_inc_6(self):
        for section, rows in _sections().items():
            for cells in rows:
                for cell in cells:
                    with self.subTest(section=section, cell=cell[:40]):
                        self.assertNotIn("inc 6", cell)

    def test_rows_d_f_no_longer_promise_inc_7(self):
        rows = {cells[0][:1]: cells for cells in _sections()["Starting points"] if re.match(r"^[A-J]\. ", cells[0])}
        for letter in "DF":
            for cell in rows[letter]:
                with self.subTest(row=letter, cell=cell[:40]):
                    self.assertNotIn("inc 7", cell)
        self.assertIn("--derived-from", " ".join(rows["F"]))
        self.assertIn("--change CHG-001", rows["F"][4])
        self.assertIn("not found in a partial baseline: confirm", rows["D"][3])

    def test_escalation_offers_split_change(self):
        cells = [cell for rows in _sections().values() for row in rows for cell in row if "escalat" in cell.lower()]
        self.assertTrue(cells)
        for cell in cells:
            with self.subTest(cell=cell[:40]):
                self.assertIn("/split", cell)
                self.assertIn("--change", cell)
                self.assertNotIn("inc 7", cell)

    def test_starting_points_a_to_j(self):
        letters = set()
        for cells in _sections()["Starting points"]:
            found = re.match(r"^([A-J])\. ", cells[0])
            if found:
                letters.add(found.group(1))
        self.assertEqual(letters, set("ABCDEFGHIJ"))

    def test_guide_links_the_page(self):
        for rel in (ROOT / "README.md", PAGES["index"], PAGES["workflows"]):
            with self.subTest(file=rel.name):
                self.assertIn("15-flow-step-matrix.md", rel.read_text(encoding="utf-8"))
        titles = []
        for key in ("scenarios", "scenarios_change", "when_wrong"):
            text = PAGES[key].read_text(encoding="utf-8")
            titles += re.findall(r"^## (Scenario .*)$", text, re.M)
        self.assertEqual(len(titles), 11)
        for number in range(1, 12):
            with self.subTest(scenario=number):
                self.assertTrue(any(t.startswith(f"Scenario {number}:") for t in titles), number)


if __name__ == "__main__":
    unittest.main()
