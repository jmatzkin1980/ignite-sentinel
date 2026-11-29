"""IMP-439 (0.43.0) final review: the four Important findings, reproduced through the CLI (synthetic Compras domain)."""
from __future__ import annotations

import json
import os
import unittest

from tests import test_guide_scenarios_change as C
from tests.test_guide_scenarios_project import FX, P, cli, ok, stage, workdir
from tests.test_inc9c_series_decisions import confirmed_series

_OLD = None


def setUpModule() -> None:
    global _OLD
    _OLD = os.environ.get("SENTINEL_MEMORY_BACKEND")
    os.environ["SENTINEL_MEMORY_BACKEND"] = "json"


def tearDownModule() -> None:
    if _OLD is None:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    else:
        os.environ["SENTINEL_MEMORY_BACKEND"] = _OLD
    C.tearDownModule()


class TestI1ReleaseHealth(unittest.TestCase):
    def test_release_scope_has_no_phantom_memory_index_blocker(self) -> None:
        with workdir():
            confirmed_series()
            for command in (("specs", P, "--release", "r1"), ("backlog", P, "--release", "r1")):
                ok(*command)
            cli("quality", P, "--release", "r1")
            project_health = ok("health", P).json["verdict"]
            validate = cli("validate", P, "--release", "r1")
            self.assertEqual(validate.json["verdict"], "VALID", validate.err)
            self.assertEqual(validate.json["health_blockers"], [])
            self.assertFalse([w for w in validate.json["warnings"] if "not indexed" in w])
            status = ok("status", P, "--release", "r1").json
            self.assertEqual(status["health"], project_health)


if __name__ == "__main__":
    unittest.main()
