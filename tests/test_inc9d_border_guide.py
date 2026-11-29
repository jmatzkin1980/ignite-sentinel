"""IMP-441 task 10, D-44 (M-5): the generated change gaps.md teaches the English border to an English workspace."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sentinel.gaps.render import change_border_guide, render_gaps  # noqa: E402


class BorderGuideLanguage(unittest.TestCase):
    def test_en_change_gaps_teach_border_in_english(self):
        text = render_gaps("P", [], "CHG-001", "en")
        self.assertIn("- Border:", text)
        self.assertNotIn("Borde:", text)
        self.assertIn("new | screen | ", text)
        self.assertIn("adjacent | endpoint | ", text)
        self.assertIn("preserved | process | ", text)
        self.assertIn("Zones: new, adjacent, preserved. Types: screen, process, endpoint, data, role, integration, rule.", text)
        self.assertNotIn("pantalla", text)

    def test_es_change_gaps_keep_borde(self):
        text = render_gaps("P", [], "CHG-001", "es")
        self.assertIn("- Borde:", text)
        self.assertIn("nuevo | pantalla | ", text)
        self.assertNotIn("Border:", text)

    def test_en_guide_examples_parse_in_english(self):
        from sentinel.changes import parse_border

        guide = change_border_guide("en")
        block = guide[guide.index("    - Border:"):].split("\n\n")[0]
        block = "\n".join(line[4:] for line in block.splitlines())
        self.assertEqual(len(parse_border(block, "", "en")), 3)


if __name__ == "__main__":
    unittest.main()
