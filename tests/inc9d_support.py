"""IMP-441 (0.44.0): small helpers shared by the `test_guide_scenarios_inc9d_*` modules.

The scenarios import the project-side helpers of `tests/test_guide_scenarios_project.py` (`cli`, `ok`, `stage`, `workdir`,
`build_to_backlog`) and the series chain of `tests/test_inc9c_series_decisions.py`; this module only adds what the 0.44.0
scenarios need on top: reading gap rows, the `next step:` line of a refusal and the module-wide JSON memory backend.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from sentinel.core.paths import workspace_path
from sentinel.gaps import parse_gap_rows
from tests.guide_paths import ROOT
from tests.test_guide_scenarios_project import (  # noqa: F401  (re-exported on purpose)
    FX, FX_ES, P, build_to_backlog, cli, ok, section, stage, workdir,
)
from sentinel.core import layout

FX9D = ROOT / "tests" / "fixtures" / "inc9d"
BASELINE_ENV = "SENTINEL_MEMORY_BACKEND"


class JsonBackend:
    """`setUpModule` / `tearDownModule` pair: the JSON memory index, as every guide-scenario module runs."""

    def __init__(self) -> None:
        self.old: str | None = None

    def up(self) -> None:
        self.old = os.environ.get(BASELINE_ENV)
        os.environ[BASELINE_ENV] = "json"

    def down(self) -> None:
        if self.old is None:
            os.environ.pop(BASELINE_ENV, None)
        else:
            os.environ[BASELINE_ENV] = self.old


def gap_rows(project_id: str = P, change_id: str | None = None) -> list[dict]:
    from sentinel.changes import change_gaps_path

    base = workspace_path(project_id)
    path = change_gaps_path(base, change_id) if change_id else layout.artifact_path(base, "gaps")
    return parse_gap_rows(path.read_text(encoding="utf-8"))


def gap_status(gap_id: str, project_id: str = P, change_id: str | None = None) -> str:
    return next(str(r["status"]).strip("`").upper() for r in gap_rows(project_id, change_id) if r["id"] == gap_id)


def coverage_gaps(project_id: str = P, change_id: str | None = None) -> list[tuple[str, str]]:
    """`[(id, STATUS)]` of the `GAP-COV-...` rows (the question "does the new answer replace or complement")."""
    return [(r["id"], str(r["status"]).strip("`").upper()) for r in gap_rows(project_id, change_id) if str(r["id"]).startswith("GAP-COV-")]


def question_verdict(project_id: str = P) -> str:
    """0.52.0 release review I-1 (owner ruling): `/health` while open "replace or complement?" questions hold rules.

    `QUESTION_DIRTY` when the verdict is DIRTY and every finding names a `GAP-COV-*` question (nothing else blocks);
    otherwise the plain verdict, so a test that expects the question to be the only blocker fails on anything else."""
    found = ok("health", project_id).json
    if found["verdict"] == "DIRTY" and found["findings"] and all("GAP-COV-" in line for line in found["findings"]):
        return QUESTION_DIRTY
    return found["verdict"]


QUESTION_DIRTY = "DIRTY (only open GAP-COV questions)"


def next_step(err: str) -> str:
    """The text of the `next step:` line of a refusal ('' when it has none)."""
    found = re.search(r"^next step:\s*(.+)$", err, re.MULTILINE)
    return found.group(1).strip() if found else ""
