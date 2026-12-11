"""IMP-194: brownfield-harvest skill presence, metadata, and contract anchors."""
from __future__ import annotations

import unittest
from pathlib import Path

from sentinel.doctor import REQUIRED_CODEX_SKILLS
from sentinel.core import layout

REPO = Path(__file__).resolve().parents[1]
SKILL = "sentinel-brownfield-harvest"


def _skill_text() -> str:
    return (REPO / ".codex" / "skills" / SKILL / "SKILL.md").read_text(encoding="utf-8-sig")


with layout.active("legacy"):
    _LEGACY_TECH = layout.rel("raw_technology_context")


class BrownfieldHarvestSkillTests(unittest.TestCase):
    def test_registered_in_doctor_required_skills(self):
        self.assertIn(SKILL, REQUIRED_CODEX_SKILLS)

    # IMP-305: metadata and mirror sync are checked for every skill in
    # test_skill_drift_guards and test_skill_render.

    def test_contract_anchors_present(self):
        text = _skill_text()
        for anchor in (
            "## Workflow",
            "## Rules",
            "## Anti-patterns",
            # IMP-262: the tagged harvest contract replaced [OBSERVED]/[INFERRED]/[PENDING DOMAIN CONTEXT]
            "[HECHO repo:file]",
            "[INFERIDO]",
            "[NO ENCONTRADO where]",
            "[FUERA DEL CÓDIGO topic]",
            "[DIVERGENCIA repo:file]",
            "## B0 Inventory",
            "/harvest PROJECT_ID",
            _LEGACY_TECH,  # the 0.5x folder until Task 14a rewrites the skill text for the H29a layout
            "local-first",
        ):
            self.assertIn(anchor, text, f"brownfield-harvest skill missing contract anchor: {anchor!r}")


if __name__ == "__main__":
    unittest.main()
