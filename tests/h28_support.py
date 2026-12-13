"""IMP-448 (H28 axis 1): helpers shared by the `test_h28_*` and `test_guide_scenarios_h28_*` modules.

The scenarios run the guide's Compras / supplier-registration project through the CLI (JSON memory index) and compare fields,
exit codes and `/next` keys, never bytes. This module adds only what they share on top of `tests/inc9d_support.py`:
a built project that is restored per test, the findings the workspace can really hold written as injections, and
`live_blockers`, the guard's future question ("does a blocking finding exist right now?") answered from the catalog.
"""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path
from typing import Callable

from sentinel.core.graph import load_graph, save_graph
from sentinel.core.paths import workspace_path
from sentinel.health import collect_health
from sentinel.health_catalog import classify
from sentinel.workspace import config_path, load_config, read_json, state_path, update_state
from tests.inc9d_support import FX, FX_ES, JsonBackend, P, build_to_backlog, cli, next_step, ok, stage, workdir  # noqa: F401  (re-exported on purpose)
from sentinel.core import layout

ES_NEEDLES = ("has no ", "is not ", "remain", "Run /", "points ", "Open implementation", "Raw input", "Metric without", "Backlog contains")


# --- the findings and states a real workspace can hold ----------------------------------------------------------------
def _edit_graph(edit: Callable[[dict], None]) -> None:
    graph = load_graph(P)
    edit(graph)
    save_graph(P, graph)


def no_parent_trace() -> None:
    _edit_graph(lambda g: g.update(edges=[e for e in g["edges"] if e["to"] != "US-001"]))


def no_parent_story() -> None:
    _edit_graph(lambda g: g.update(edges=[e for e in g["edges"] if e["to"] != "AC-001"]))


def metric_without_source() -> None:
    (layout.artifact_path(workspace_path(P), "specs_dir", name="note.md")).write_text("Reach 99% of suppliers.\n", encoding="utf-8")


def path_outside() -> None:
    _edit_graph(lambda g: g["nodes"].append({"id": "NOTE-001", "type": "note", "title": "n", "path": "C:/elsewhere/x.md"}))


def path_missing() -> None:
    gone = str(layout.artifact_path(workspace_path(P), "specs_dir", name="gone.md"))
    _edit_graph(lambda g: g["nodes"].append({"id": "NOTE-002", "type": "note", "title": "n", "path": gone}))


def _drop_type(node_type: str) -> Callable[[], None]:
    def drop() -> None:
        def edit(graph: dict) -> None:
            ids = {n["id"] for n in graph["nodes"] if n["type"] == node_type}
            graph["nodes"] = [n for n in graph["nodes"] if n["type"] != node_type]
            graph["edges"] = [e for e in graph["edges"] if e["from"] not in ids and e["to"] not in ids]
        _edit_graph(edit)
    return drop


def requirement_no_downstream() -> None:
    _edit_graph(lambda g: g.update(edges=[e for e in g["edges"] if e["from"] != "REQ-001"]))


def story_not_in_epic() -> None:
    _edit_graph(lambda g: g.update(edges=[e for e in g["edges"] if not (e["from"].startswith("EPIC-") and e["to"] == "US-001")]))


def open_feedback() -> None:
    update_state(P, implementation_feedback={"open_by_story": {"US-001": ["F-1"]}})


def needs_context_strict() -> None:
    path = config_path(P)
    path.write_text(path.read_text(encoding="utf-8") + "\nneeds_context_gate:\n  strict: true\n  min_chunks: 1\n", encoding="utf-8")
    for pack in (layout.artifact_path(workspace_path(P), "packs_dir")).glob("*_focus.json"):
        pack.unlink()


def blocking_gap() -> None:
    """GAP-USERS (severity high) reopened in the gap table, the row `/health` reads, and in its section."""
    gaps = layout.artifact_path(workspace_path(P), "gaps")
    text = gaps.read_text(encoding="utf-8")
    text = text.replace("| GAP-USERS | business | high | CLOSED |", "| GAP-USERS | business | high | OPEN |", 1)
    head, tail = text.split("### GAP-USERS - ", 1)
    gaps.write_text(head + "### GAP-USERS - " + tail.replace("- Status: `CLOSED`", "- Status: `OPEN`", 1), encoding="utf-8")


def unindexed_node() -> None:
    _edit_graph(lambda g: g["nodes"].append({"id": "NOTE-003", "type": "note", "title": "n", "path": layout.rel("specs_dir", name="not_indexed.md")}))
    (layout.artifact_path(workspace_path(P), "specs_dir", name="not_indexed.md")).write_text("Plain text.\n", encoding="utf-8")


def stale_story() -> None:
    lifecycle = read_json(state_path(P), {}).get("story_lifecycle", {})
    update_state(P, story_lifecycle={**lifecycle, "US-001": {"status": "Stale"}})


def hand_edit() -> None:
    with open(layout.artifact_path(workspace_path(P), "specs"), "a", encoding="utf-8") as handle:
        handle.write("\nA hand edit.\n")


def strict_drift() -> None:
    """`drift_gate.strict` plus a brief that changed after `/specs`: the same line is a warning, or a blocker when strict."""
    brief = layout.artifact_path(workspace_path(P), "brief")
    brief.write_text(brief.read_text(encoding="utf-8") + "\nObjective changed materially.\n", encoding="utf-8")
    path = config_path(P)
    path.write_text(path.read_text(encoding="utf-8") + "\ndrift_gate:\n  strict: true\n", encoding="utf-8")


def lose_memory() -> None:
    (layout.artifact_path(workspace_path(P), "memory_json")).unlink()


# the 13 findings that `/status` calls DIRTY and no guard stops today (code -> injection)
BLOCKING_NOT_GUARDED = {
    "story_no_parent_trace": no_parent_trace,
    "criteria_no_parent_story": no_parent_story,
    "blocking_gaps_open": blocking_gap,
    "metric_without_source": metric_without_source,
    "path_outside_workspace": path_outside,
    "path_missing": path_missing,
    "raw_without_seeds": _drop_type("identity_seed_bank"),
    "raw_without_log": _drop_type("discovery_log"),
    "raw_without_lens_review": _drop_type("lens_review"),
    "requirement_no_downstream": requirement_no_downstream,
    "story_not_in_epic": story_not_in_epic,
    "implementation_feedback_open": open_feedback,
    "needs_context_strict": needs_context_strict,
}


# --- the guard's question, from the catalog ---------------------------------------------------------------------------
def live_blockers(project_id: str = P, command: str = "") -> list[tuple[str, str]]:
    """`[(code, line)]` of the lines that make health DIRTY right now: findings of class `blocks`, an unclassified finding, and
    (only with `drift_gate.strict`) the drift warnings. Transient lines (an unindexed node) and warnings never count.

    For `command="backlog"` the lines `/backlog` clears by regenerating its own artifacts (`remediated_by_backlog`) do not stop it."""
    collected = collect_health(project_id, read_only=True)
    found: list[tuple[str, str]] = []
    own = set(collected["remediated_by_backlog"]) if command == "backlog" else set()
    for line in (line for line in collected["findings"] if line not in own):
        entry = classify(line, "finding")
        if entry is None:
            found.append(("unclassified", line))
        elif entry.cls == "blocks":
            found.append((entry.code, line))
    gate = load_config(project_id).get("drift_gate", {})
    if isinstance(gate, dict) and str(gate.get("strict", "")).lower() == "true":
        for line in collected["warnings"]:
            entry = classify(line, "strict_warning")
            if entry is not None and entry.code == "derived_drifted_strict":
                found.append((entry.code, line))
    return found


def expected_health(project_id: str = P) -> str:
    """What the single result must say: DIRTY if and only if a blocking line exists."""
    return "DIRTY" if live_blockers(project_id) else "CLEAN"


def stored_health(project_id: str = P) -> str:
    return str(read_json(state_path(project_id), {}).get("health", ""))


def payload(*argv: str) -> dict:
    return json.loads(ok(*argv).out)


class BuiltProject(unittest.TestCase):
    """The Compras project built to its quality audit once per class; every test starts from that snapshot.

    `LANGUAGE` picks the request: `en` (inc 9b fixtures) or `es` (inc 9a fixtures).
    """

    LANGUAGE = "en"
    _ctx = None
    tmp: Path
    snap: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._ctx = workdir()
        cls.tmp = cls._ctx.__enter__()
        if cls.LANGUAGE == "es":
            build_to_backlog("pedido_alta.md", "respuestas_alta.md", FX_ES)
        else:
            build_to_backlog()
            stage(["refinement_alta_en.json"], FX)
        ok("quality", P)
        cls.snap = cls.tmp / "snap"
        shutil.copytree(cls.tmp / "workspaces", cls.snap)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._ctx.__exit__(None, None, None)

    def restore(self) -> None:
        shutil.rmtree(self.tmp / "workspaces")
        shutil.copytree(self.snap, self.tmp / "workspaces")

    def setUp(self) -> None:
        self.restore()

    def refine(self):
        return cli("refine-backlog", P, "--source", "input/refinement_alta_en.json")


def next_key(*argv: str) -> str:
    return json.loads(ok("next", P, *argv).out)["key"]


def step_key(status: dict) -> str:
    """The key of the next step `/status` names (`next_action` is the dict; `next_step` is only its text)."""
    step = status.get("next_action") or status["next_step"]
    return step["key"] if isinstance(step, dict) else "health"


def as_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


# --- IMP-449 (H28-14): states reached by real commands, never injected -------------------------------------------------
def assume_blocking_gap() -> None:
    """A real `/assume` that names the blocking `GAP-USERS` (`closes_gap`): the assumption is registered, the gap stays open."""
    stage(["assumptions_alta_en.json"], FX)
    ok("assume", P, "--source", "input/assumptions_alta_en.json")


def report_open_feedback() -> None:
    """A real `/implementation-feedback` with one open finding on US-001 (the command `open_feedback` stands in for)."""
    stage(["feedback_alta_en.json"], FX)
    ok("implementation-feedback", P, "--source", "input/feedback_alta_en.json")


def delete_brief() -> None:
    """The hand action the guide describes on page 13 ("A file was deleted"): the compiled brief is gone."""
    (layout.artifact_path(workspace_path(P), "brief")).unlink()


class Checkpoints:
    """Copies of `./workspaces` taken along one walk, so each test starts from the step it needs without re-running the walk.

    Only `./workspaces` is copied and restored: files staged in `./input` (for example `feedback_alta_en.json`) survive a
    restore and are seen by the next test. Harmless today, because every test stages the files it reads by name; a test
    that lists `./input` or depends on a file being absent must stage into its own folder."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.saved: dict[str, Path] = {}

    def save(self, name: str) -> None:
        self.saved[name] = self.root / "checkpoints" / name
        shutil.copytree(self.root / "workspaces", self.saved[name])

    def restore(self, name: str) -> None:
        shutil.rmtree(self.root / "workspaces")
        shutil.copytree(self.saved[name], self.root / "workspaces")
