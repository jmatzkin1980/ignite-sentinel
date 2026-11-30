"""IMP-448 (H28 axis 1, written first; Task 10 owns the surface): `/health --release rN` exists everywhere `/validate --release rN` does.

The command registry, the manifest of the adapters, the MCP tool and the skill carry the same option; a surface that lacks it
makes the rule of the guide (deliver the release when its `/health --release rN` is CLEAN) unreachable from that surface.
"""
from __future__ import annotations

import json
import unittest

from sentinel import commands, release_scope
from tests.guide_paths import ROOT, expected_defect
from tests.test_mcp_change import _argv

MANIFEST = ROOT / "sentinel" / "templates" / "commands_manifest.json"
SKILL = ROOT / "plugins" / "ignite-sentinel" / "skills" / "sentinel-health" / "SKILL.md"


def manifest_entry(name: str) -> dict:
    return next(c for c in json.loads(MANIFEST.read_text(encoding="utf-8"))["commands"] if c["name"] == name)


class TestHealthTakesARelease(unittest.TestCase):
    @expected_defect("H28-07")
    def test_the_registry_and_the_release_runner_know_it(self) -> None:
        self.assertIn("health", commands.RELEASE_COMMANDS)
        self.assertIn("health", release_scope.RELEASE_COMMANDS)

    @expected_defect("H28-07")
    def test_the_manifest_of_the_adapters_declares_it(self) -> None:
        self.assertIn("--release", manifest_entry("health")["argument_hint"])

    @expected_defect("H28-07")
    def test_the_mcp_tool_forwards_the_release_as_the_same_flag(self) -> None:
        self.assertEqual(["health", "P", "--release", "r1"], _argv("sentinel_health", project_id="P", release="r1"))
        self.assertEqual(["health", "P"], _argv("sentinel_health", project_id="P"))

    @expected_defect("H28-12")
    def test_the_skill_of_health_names_the_option_like_the_manifest(self) -> None:
        self.assertIn("/health PROJECT_ID --release", SKILL.read_text(encoding="utf-8"))

    def test_validate_keeps_its_release_option(self) -> None:
        """Control, green today: the sibling command is the model this one follows."""
        self.assertIn("validate", commands.RELEASE_COMMANDS)
        self.assertIn("--release", manifest_entry("validate")["argument_hint"])
        self.assertEqual(["validate", "P", "--release", "r1"], _argv("sentinel_validate", project_id="P", release="r1"))


if __name__ == "__main__":
    unittest.main()
