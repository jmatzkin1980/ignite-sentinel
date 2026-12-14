"""rel-056 (H29a R-b), Task 4: `/change PROJECT --close CHG-NNN --by NAME` (gates, seal, close record, story merge) and
the read-only change after it; `/next --change` proposes the close.

The fixture is the change walk of tests/test_change_next.py (a change-only workspace brought to `done`), plus the impact
cells marked reviewed so the change is closeable; one class builds it once, each test gets a fresh copy.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from helpers import (  # noqa: E402
    SnapshotWorkspaceCase, complete_extraction, export_final_brief, run_cli, run_ok, waive_coherence, waive_crosses,
)
from sentinel import change_close, release_scope  # noqa: E402
from sentinel import mcp as sentinel_mcp  # noqa: E402
from sentinel.cli import main  # noqa: E402
from sentinel.core import layout  # noqa: E402
from sentinel.core.markdown import parse_frontmatter  # noqa: E402
from sentinel.errors import WorkspaceBusy  # noqa: E402
from sentinel.source_routing import pending_cells  # noqa: E402
from sentinel.sources import load_source_manifest  # noqa: E402
from sentinel.workspace import read_json, update_state, workspace_path  # noqa: E402
from test_change_flow import SCOPE_ANSWER  # noqa: E402
from test_change_next import CID, FIXTURES, SAD, load_baseline  # noqa: E402
from test_change_specs import ALL_ANSWERS, EXTRA, answer  # noqa: E402

PROJECT = "PROV_ALTA"
BY = "Ana Gómez"


def cli(argv: list[str]) -> tuple[int, str, str]:
    """(exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def base() -> Path:
    return workspace_path(PROJECT)


def state() -> dict:
    return read_json(base() / layout.rel("state"), {})


def change() -> dict:
    return state()["changes"][CID]


def set_change(**fields) -> None:
    changes = state()["changes"]
    changes[CID].update(fields)
    update_state(PROJECT, changes=changes)  # injects: a fact no command can set after the fact (a gap class, a missing audit)


def walk_to_done() -> None:
    """The change walk of test_each_row_of_the_table_in_order: scope, baseline, lenses, extraction, brief, seal, specs, backlog, quality."""
    root = Path.cwd()
    shutil.copy(FIXTURES / "change_borrador.md", root / "pedido.md")
    run_ok(["init", PROJECT])
    run_ok(["ingest", PROJECT, "--source", "pedido.md", "--change"])
    (root / "scope.md").write_text(SCOPE_ANSWER, encoding="utf-8")
    run_ok(["resolve-gaps", PROJECT, "--source", "scope.md", "--change", CID])
    waive_crosses(PROJECT, CID)
    load_baseline(PROJECT)
    answer(PROJECT, CID, "a.md", ALL_ANSWERS)
    waive_coherence(PROJECT, CID)
    complete_extraction(PROJECT, CID)
    run_ok(["brief", PROJECT, "--change", CID])
    export_final_brief(PROJECT, CID)
    run_ok(["specs", PROJECT, "--change", CID])
    run_ok(["backlog", PROJECT, "--change", CID])
    run_ok(["quality", PROJECT, "--change", CID])


def mark_cells_reviewed() -> None:
    manifest = load_source_manifest(PROJECT)
    rows = [row for row in manifest["registry"] if str(row["id"]) in change()["sources"]]
    for row in rows:
        for cell in pending_cells(row):
            run_ok(["sources", PROJECT, "--id", row["id"], "--cell", f"{cell['document']}/{cell['section']}",
                    "--mark", "reviewed", "--reason", "nada cambia (prueba)"])


def reopen_a_blocking_gap() -> str:
    """Put a blocking row (critical/high severity) of the change gaps back to OPEN; returns its id."""
    from sentinel.changes import change_gaps_path
    from sentinel.gaps import blocking_severities
    from sentinel.workspace import load_config

    path = change_gaps_path(base(), CID)
    severities = blocking_severities(load_config(PROJECT))
    lines = path.read_text(encoding="utf-8").split("\n")
    for index, line in enumerate(lines):
        cells = [c.strip().strip("`") for c in line.split("|")]
        if len(cells) > 4 and cells[1].startswith("GAP-") and cells[3].lower() in severities and cells[4].upper() == "CLOSED":
            lines[index] = line.replace("CLOSED", "OPEN", 1)
            path.write_text("\n".join(lines), encoding="utf-8")
            return cells[1]
    raise AssertionError("no closed blocking row to reopen")


class CloseGates(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        walk_to_done()
        mark_cells_reviewed()

    def misses(self) -> dict[str, dict]:
        return {miss["gate"]: miss for miss in change_close.close_gates(PROJECT, CID)}

    def test_a_complete_change_has_no_miss_and_next_proposes_the_close(self):
        self.assertEqual(change_close.close_gates(PROJECT, CID), [])
        step = json.loads(run_ok(["next", PROJECT, "--change", CID]))
        self.assertEqual((step["key"], step["change_id"]), ("close", CID))
        self.assertEqual(step["command"], f'/change {PROJECT} --close {CID} --by "..."')
        self.assertEqual(step["needs_input"], ["--by"])
        self.assertNotEqual(step["command"], "")
        project_next = json.loads(run_ok(["next", PROJECT]))
        self.assertEqual((project_next["key"], project_next["change_id"]), ("close", CID))

    def assert_refused(self, gate: str, command: str) -> dict:
        """The close refuses with `gate` named, its command in the text, and nothing sealed, closed or moved."""
        backlog = base() / "3_deliverables" / "backlog"
        before = sorted(p.name for p in backlog.glob("*.md")) if backlog.is_dir() else []
        misses = self.misses()
        self.assertIn(gate, misses)
        self.assertIn(command, misses[gate]["command"])
        code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 4, err)
        self.assertIn(gate, err)
        self.assertIn(misses[gate]["command"], err)
        self.assertFalse(change().get("status"))  # nothing closed
        self.assertEqual(sorted(p.name for p in backlog.glob("*.md")) if backlog.is_dir() else [], before)
        self.assertTrue((base() / layout.rel("backlog_item", change=CID, name="US-001")).is_file())  # nothing moved
        return misses[gate]

    def edit_manifest_row(self, edit) -> str:
        manifest_path = base() / ".sentinel/state/source_manifest.json"
        manifest = read_json(manifest_path, {})
        row = next(r for r in manifest["registry"] if str(r["id"]) == change()["sources"][0])
        edit(row)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        from sentinel.core.io import forget_read_snapshots

        forget_read_snapshots()
        return str(row["id"])

    def test_close_refuses_when_quality_is_missing(self):
        changes = state()["changes"]
        del changes[CID]["quality"]
        update_state(PROJECT, changes=changes)  # injects: no command removes a recorded audit
        self.assert_refused("quality", f"/quality {PROJECT} --change {CID}")

    def test_close_refuses_while_a_blocking_gap_is_open(self):
        gap = reopen_a_blocking_gap()
        miss = self.assert_refused("gaps", f"/resolve-gaps {PROJECT} --change {CID}")
        self.assertIn(gap, miss["missing"])

    def test_close_refuses_while_a_source_row_is_open(self):
        row = self.edit_manifest_row(lambda r: r.update(lifecycle="open"))
        miss = self.assert_refused("sources", f"/sources {PROJECT} --id {row} --close")
        self.assertIn(row, miss["missing"])

    def test_close_refuses_while_an_impact_cell_is_pending(self):
        def pend(row):
            row["impact"][0]["state"] = "pending"
            self.cell = f"{row['id']}:{row['impact'][0]['document']}/{row['impact'][0]['section']}"

        row = self.edit_manifest_row(pend)
        miss = self.assert_refused("impact", f"/sources {PROJECT} --id {row} --cell")
        self.assertIn(self.cell, miss["missing"])
        self.assertIn("--mark reviewed", miss["command"])

    def test_close_refuses_when_the_final_export_refuses_the_seal(self):
        # an open question reclassed as holding back the build: the seal is old and the final export refuses it (NOT_READY)
        gaps = dict(change()["gap_impact"])
        gaps["GAP-QUALITY"] = {**gaps["GAP-QUALITY"], "impact": "construccion"}
        set_change(gap_impact=gaps)
        miss = self.assert_refused("seal", f"/export {PROJECT} --artifact brief --change {CID} --final")
        self.assertIn("NOT_READY", miss["missing"][0])

    def test_every_unmet_gate_is_listed_together(self):
        changes = state()["changes"]
        del changes[CID]["quality"]
        update_state(PROJECT, changes=changes)  # injects: no command removes a recorded audit
        reopen_a_blocking_gap()
        code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 4)
        self.assertIn("quality", err)
        self.assertIn("gaps", err)

    def test_deferred_blocking_gap_with_reason_does_not_block(self):
        gap = reopen_a_blocking_gap()
        self.assertIn("gaps", self.misses())
        gaps = dict(change().get("gap_impact") or {})
        gaps[gap] = {"impact": "operativo", "reason": "lo resuelve otra área (prueba)", "at": "2026-12-13T00:00:00+00:00"}
        set_change(gap_impact=gaps)
        self.assertNotIn("gaps", self.misses())
        gaps[gap]["reason"] = ""  # no reason: still blocks
        set_change(gap_impact=gaps)
        self.assertIn("gaps", self.misses())
        gaps[gap] = {"impact": "construccion", "reason": "x", "at": "2026-12-13T00:00:00+00:00"}
        set_change(gap_impact=gaps)
        self.assertIn("gaps", self.misses())

    def test_close_requires_by(self):
        with self.assertRaises(SystemExit) as caught:  # argparse: --by is required
            cli(["change", PROJECT, "--close", CID])
        self.assertEqual(caught.exception.code, 2)
        code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", "  "])
        self.assertEqual(code, 3, err)


class CloseDone(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        walk_to_done()
        mark_cells_reviewed()
        cls.record = json.loads(run_ok(["change", PROJECT, "--close", CID, "--by", BY]))

    def project_backlog(self) -> Path:
        return base() / "3_deliverables" / "backlog"

    def test_close_moves_epic_and_stories_tagged_and_board_lists_them(self):
        record = json.loads(run_ok(["status", PROJECT, "--change", CID]))  # still readable
        self.assertEqual(record["change_id"], CID)
        change_dir = base() / "4_changes" / CID / "3_deliverables" / "backlog"
        self.assertEqual(sorted(p.name for p in change_dir.glob("*.md")), ["SLICE-PLAN.md"])  # units and plan stay
        self.assertTrue((base() / "4_changes" / CID / "3_deliverables" / "specs" / "units" / "SPEC-U-001.md").is_file())
        names = sorted(p.name for p in self.project_backlog().glob("*.md"))
        self.assertEqual(names, ["BACKLOG.md", "EPIC-CHG-001.md", "US-001.md", "US-002.md"])
        for story in ("US-001.md", "US-002.md"):
            front = parse_frontmatter((self.project_backlog() / story).read_text(encoding="utf-8"))
            self.assertEqual(front["change"], CID)
        board = (self.project_backlog() / "BACKLOG.md").read_text(encoding="utf-8")
        self.assertIn("US-001", board)
        self.assertIn("US-002", board)
        self.assertEqual(sorted(Path(p).name for p in self.record["moved"]), ["EPIC-CHG-001.md", "US-001.md", "US-002.md"])
        graph = read_json(base() / ".sentinel/state/traceability_graph.json", {})
        nodes = {n["id"]: n for n in graph["nodes"]}
        self.assertEqual(nodes["US-001"]["path"], "3_deliverables/backlog/US-001.md")
        self.assertEqual(nodes["EPIC-CHG-001"]["path"], "3_deliverables/backlog/EPIC-CHG-001.md")
        self.assertEqual(nodes[CID]["status"], "closed")
        self.assertTrue(nodes["SPEC-U-001"]["path"].startswith("4_changes/CHG-001/"))

    def test_close_record_in_state(self):
        entry = change()
        self.assertEqual((entry["status"], entry["closed_by"]), ("closed", BY))
        self.assertRegex(entry["closed_at"], r"^\d{4}-\d{2}-\d{2}T")
        close = entry["close"]
        self.assertEqual(set(close["supersedes"]), {"units", "stories", "rules", "decisions"})
        self.assertTrue(close["sealed"].endswith("CHG-001-project-brief.md"))
        self.assertTrue((base() / close["sealed"]).is_file())
        self.assertTrue(all(item["gap"] and item["reason"] for item in close["deferred"]))
        self.assertTrue(close["deferred"])  # the fixture classed its open questions as operativo with a reason
        self.assertTrue(change_close.is_closed(state(), CID))
        self.assertFalse(change_close.is_closed(state(), "CHG-002"))

    def test_close_writes_record_in_change_md(self):
        text = (base() / "4_changes" / CID / "CHANGE.md").read_text(encoding="utf-8")
        entry = change()
        self.assertIn("Status: closed", text)
        self.assertIn(entry["closed_at"][:10], text)
        self.assertIn(BY, text)
        self.assertIn("Supersedes", text) if "Supersedes" in text else self.assertIn("Reemplaza", text)
        self.assertIn("CHG-001-project-brief.md", text)
        self.assertIn("US-001.md", text)
        deferred = entry["close"]["deferred"][0]
        self.assertIn(deferred["gap"], text)
        self.assertNotIn("Not closed", text)

    def test_closed_change_refuses_mutating_commands(self):
        for argv in (["backlog", PROJECT, "--change", CID],
                     ["specs", PROJECT, "--change", CID],
                     ["quality", PROJECT, "--change", CID],
                     ["gaps", PROJECT, "--change", CID],
                     ["sources", PROJECT, "--change", CID, "--load", str(SAD), "--role", "linea_de_base"]):
            with self.subTest(argv=argv[0]):
                before = sorted(str(p.relative_to(base())) for p in base().rglob("*") if p.is_file() and ".sentinel" not in p.parts)
                code, _out, err = cli(argv)
                self.assertEqual(code, 4, err)
                self.assertRegex(err, r"CHG-001 est[aá] cerrado \(\d{4}-\d{2}-\d{2}\)|CHG-001 is closed \(\d{4}-\d{2}-\d{2}\)")
                self.assertIn("read-only" if "is closed" in err else "solo lectura", err)
                after = sorted(str(p.relative_to(base())) for p in base().rglob("*") if p.is_file() and ".sentinel" not in p.parts)
                self.assertEqual(before, after)

    def test_closed_change_refuses_release_route_and_mcp(self):
        # the release route (`--release` with `--change`) goes through preflight or run_release_command: both refuse
        code, _out, err = cli(["backlog", PROJECT, "--change", CID, "--release", "r1"])
        self.assertEqual(code, 4, err)
        self.assertIn("closed" if "closed" in err else "cerrado", err)
        with self.assertRaises(Exception) as caught:
            release_scope.run_release_command(["sources", PROJECT, "--change", CID, "--load", str(SAD), "--role", "pedido"], PROJECT, "r1")
        self.assertIsInstance(caught.exception, change_close.GateRefusal)
        self.assertIn(CID, str(caught.exception))
        # MCP: the tools go through the same CLI
        result = sentinel_mcp.run_cli(["backlog", PROJECT, "--change", CID])
        self.assertEqual(result["exit_code"], 4, result)
        self.assertIn(CID, str(result["error"]))
        result = sentinel_mcp.run_cli(["specs", PROJECT, "--change", CID, "--release", "r1"])
        self.assertEqual(result["exit_code"], 4, result)

    def test_read_only_commands_still_work_on_closed_change(self):
        for argv in (["status", PROJECT, "--change", CID], ["next", PROJECT, "--change", CID], ["status", PROJECT],
                     ["next", PROJECT], ["view", PROJECT, "--artifact", "brief", "--change", CID],
                     ["trace", PROJECT], ["health", PROJECT]):
            with self.subTest(argv=" ".join(argv[:2] + argv[2:3])):
                code, out, err = cli(argv)
                self.assertEqual(code, 0, f"{argv}: {err}\n{out[-500:]}")

    def test_next_change_says_closed(self):
        step = json.loads(run_ok(["next", PROJECT, "--change", CID]))
        self.assertEqual((step["key"], step["command"], step["needs_input"]), ("closed", "", []))
        self.assertIn(change()["closed_at"][:10], step["title"])
        self.assertNotEqual(step["key"], "done")
        project_next = json.loads(run_ok(["next", PROJECT]))
        self.assertNotIn(CID, json.dumps(project_next.get("changes", [])))  # the project lists open changes only

    def test_close_twice_refused(self):
        code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 4, err)
        self.assertRegex(err, r"ya está cerrado|already closed")

    def test_unknown_change_is_refused(self):
        code, _out, err = cli(["change", PROJECT, "--close", "CHG-009", "--by", BY])
        self.assertEqual(code, 4, err)

    def test_story_status_finds_closed_change_story_in_project(self):
        out = json.loads(run_ok(["story-status", PROJECT, "--story", "US-001", "--set", "Ready", "--owner", "ana"]))
        self.assertEqual(out["story_id"] if "story_id" in out else "US-001", "US-001")
        text = (self.project_backlog() / "US-001.md").read_text(encoding="utf-8")
        self.assertIn("Ready", text)
        self.assertEqual(change()["status"], "closed")

    def test_the_sealed_brief_is_untouched_by_the_close(self):
        sealed = base() / change()["close"]["sealed"]
        self.assertTrue(sealed.is_file())
        self.assertEqual(change()["final_export"]["path"], change()["close"]["sealed"])

    # --- 0.58.0 (owner ruling 4, Q1 = A + C): the closed change's sources are read-only ------------------------------

    def rows(self) -> dict[str, dict]:
        return {row["id"]: row for row in load_source_manifest(PROJECT)["registry"]}

    def test_closed_change_source_rows_are_read_only_and_a_project_row_stays_mutable(self):
        rows = self.rows()
        frozen = next(r for r in rows.values() if "4_changes/CHG-001/1_sources/request/" in r["paths"][0])
        project_row = next(r for r in rows.values() if "/1_sources/technology/" in r["paths"][0] and "4_changes" not in r["paths"][0])
        self.assertIn(project_row["id"], change()["sources"])  # the closed change listed it, the project folder holds it
        self.assertEqual(change_close.closed_change_of_row(PROJECT, frozen), CID)
        self.assertIsNone(change_close.closed_change_of_row(PROJECT, project_row))
        manifest = (base() / layout.rel("source_manifest")).read_bytes()
        for flags in (["--superseded-by", project_row["id"]], ["--retire", "--reason", "x"], ["--role", "linea_de_base"],
                      ["--authority", "tech_lead"], ["--kind", "product"], ["--close"], ["--current"]):
            with self.subTest(flags=flags[0]):
                code, _out, err = cli(["sources", PROJECT, "--id", frozen["id"], *flags])
                self.assertEqual(code, 4, err)
                self.assertRegex(err, rf"{frozen['id']} (is a source of|es una fuente de) {CID}")
                self.assertRegex(err, r"read-only|solo lectura")
                self.assertIn(f"/status {PROJECT} --change {CID}", err)
                self.assertEqual((base() / layout.rel("source_manifest")).read_bytes(), manifest)
        result = sentinel_mcp.run_cli(["sources", PROJECT, "--id", frozen["id"], "--retire", "--reason", "x"])
        self.assertEqual(result["exit_code"], 4, result)  # MCP goes through the same CLI
        run_ok(["sources", PROJECT, "--id", project_row["id"], "--authority", "tech_lead"])
        self.assertEqual(self.rows()[project_row["id"]]["authority"], "tech_lead")

    # --- 0.58.0 (owner ruling 3): /export --change on the closed change hands out its sealed brief -------------------

    def sealed(self) -> Path:
        return base() / change()["close"]["sealed"]

    def test_close_records_the_sealed_file_hash(self):
        import hashlib

        self.assertEqual(change()["close"]["sealed_sha256"], hashlib.sha256(self.sealed().read_bytes()).hexdigest())

    def test_export_of_a_closed_change_is_a_byte_identical_copy_of_the_sealed_brief(self):
        change_dir = base() / "4_changes" / CID
        before = {p: p.read_bytes() for p in change_dir.rglob("*") if p.is_file()}
        state_before = (base() / layout.rel("state")).read_bytes()
        for extra in ([], ["--final"]):
            with self.subTest(extra=extra):
                result = json.loads(run_ok(["export", PROJECT, "--artifact", "brief", "--change", CID, *extra]))
                self.assertIs(result["sealed_copy"], True)
                self.assertIs(result["verified"], True)
                self.assertEqual(result["source"], change()["close"]["sealed"])
                copy = Path(result["path"])
                self.assertEqual(copy.read_bytes(), self.sealed().read_bytes())
                self.assertNotIn("4_changes", copy.as_posix())  # outside the closed change's folders
                self.assertEqual(copy.name, f"{CID}-project-brief.md")
        self.assertEqual({p: p.read_bytes() for p in change_dir.rglob("*") if p.is_file()}, before)
        self.assertEqual(json.loads((base() / layout.rel("state")).read_bytes())["changes"],
                         json.loads(state_before)["changes"])
        result = sentinel_mcp.run_cli(["export", PROJECT, "--artifact", "brief", "--change", CID])
        self.assertEqual(result["exit_code"], 0, result)

    def test_any_other_export_of_a_closed_change_is_refused_naming_the_sealed_copy(self):
        for argv in (["--artifact", "gaps"], ["--artifact", "brief", "--format", "interview"],
                     ["--artifact", "brief", "--format", "faq"]):
            with self.subTest(argv=argv):
                code, _out, err = cli(["export", PROJECT, *argv, "--change", CID])
                self.assertEqual(code, 4, err)
                self.assertIn(f"/export {PROJECT} --artifact brief --change {CID}", err)
                self.assertRegex(err, r"read-only|solo lectura")
        result = sentinel_mcp.run_cli(["export", PROJECT, "--artifact", "gaps", "--change", CID])
        self.assertEqual(result["exit_code"], 4, result)

    def test_a_close_without_a_recorded_file_hash_hands_out_an_unverified_copy_with_a_note(self):
        entry = change()
        set_change(close={k: v for k, v in entry["close"].items() if k != "sealed_sha256"},
                   final_export={k: v for k, v in entry["final_export"].items() if k != "file_sha256"})  # a 0.57 close
        code, out, err = cli(["export", PROJECT, "--artifact", "brief", "--change", CID])
        self.assertEqual(code, 0, err)
        self.assertIs(json.loads(out)["verified"], False)
        self.assertIn(f"sentinel note: {CID} was closed before 0.58.0", err)

    def test_a_tampered_or_missing_sealed_brief_is_refused_never_re_rendered(self):
        exports = base() / "3_deliverables" / "exports"
        sealed = self.sealed()
        original = sealed.read_bytes()
        sealed.write_bytes(original + b"\nEditado a mano.\n")
        code, _out, err = cli(["export", PROJECT, "--artifact", "brief", "--change", CID])
        self.assertEqual(code, 4, err)
        self.assertRegex(err, r"was edited|se editó")
        self.assertEqual(sealed.read_bytes(), original + b"\nEditado a mano.\n")  # not re-rendered over
        self.assertFalse((exports / f"{CID}-project-brief.md").exists())
        sealed.unlink()
        code, _out, err = cli(["export", PROJECT, "--artifact", "brief", "--change", CID])
        self.assertEqual(code, 4, err)
        self.assertRegex(err, r"is missing|no está")
        self.assertFalse(sealed.exists())


class CloseSeals(SnapshotWorkspaceCase):
    @classmethod
    def build_workspace(cls):
        walk_to_done()
        mark_cells_reviewed()

    def test_close_calls_the_final_export_when_the_seal_is_not_current(self):
        sealed = base() / change()["final_export"]["path"]
        before = change()["final_export"]["at"]
        # an assumption-free change of the seal inputs that the final export accepts: the export date moves, the file is rewritten
        changes = state()["changes"]
        changes[CID]["final_export"] = {**changes[CID]["final_export"], "brief_sha": "stale"}
        update_state(PROJECT, changes=changes)  # injects: a seal that went old without a command to age it
        self.assertEqual(change_close.close_gates(PROJECT, CID), [])  # the dry check says the export would pass
        run_ok(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertNotEqual(change()["final_export"]["brief_sha"], "stale")
        self.assertTrue(sealed.is_file())
        self.assertEqual(change()["status"], "closed")
        self.assertGreaterEqual(change()["final_export"]["at"], before)


class CloseConsistency(SnapshotWorkspaceCase):
    """Final review I1, I4, M1: the close leaves the graph, the release index and the files consistent, or undoes itself."""

    @classmethod
    def build_workspace(cls):
        walk_to_done()
        mark_cells_reviewed()

    def test_health_is_clean_after_the_close_and_ac_nodes_follow_their_story(self):
        run_ok(["change", PROJECT, "--close", CID, "--by", BY])
        code, out, err = cli(["health", PROJECT])
        self.assertEqual(code, 0, err)
        self.assertNotIn("points to a path that does not exist", out)
        self.assertEqual(json.loads(out)["verdict"], "CLEAN", out[-800:])
        graph = read_json(base() / ".sentinel/state/traceability_graph.json", {})
        for node in graph["nodes"]:
            if node.get("path"):
                self.assertTrue((base() / node["path"]).exists(), f"{node['id']} -> {node['path']}")
        self.assertEqual(cli(["backlog-status", PROJECT])[0], 0)

    def test_a_move_that_fails_goes_back_and_the_close_runs_again(self):
        original = change_close.move
        calls: list[int] = []

        def flaky(source, target, *args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise WorkspaceBusy("held by another program")
            return original(source, target, *args, **kwargs)

        change_dir = base() / "4_changes" / CID / "3_deliverables" / "backlog"
        before = sorted(p.name for p in change_dir.glob("*.md"))
        with mock.patch.object(change_close, "move", flaky):
            code, _out, _err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 6)
        self.assertEqual(sorted(p.name for p in change_dir.glob("*.md")), before, "what moved went back")
        self.assertEqual([p.name for p in (base() / "3_deliverables" / "backlog").glob("US-*.md")], [])
        self.assertNotEqual(change().get("status"), "closed")
        record = json.loads(run_ok(["change", PROJECT, "--close", CID, "--by", BY]))
        self.assertEqual(sorted(Path(p).name for p in record["moved"]), ["EPIC-CHG-001.md", "US-001.md", "US-002.md"])
        self.assertEqual(sorted(p.name for p in (base() / "3_deliverables" / "backlog").glob("*.md")),
                         ["BACKLOG.md", "EPIC-CHG-001.md", "US-001.md", "US-002.md"])

    def test_a_rollback_that_also_fails_reports_both_and_names_the_stuck_files(self):
        original = change_close.move
        calls: list[int] = []

        def flaky(source, target, *args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                raise WorkspaceBusy("held by another program")
            if len(calls) == 3:  # the move back of the first file
                raise WorkspaceBusy("still held by the antivirus")
            return original(source, target, *args, **kwargs)

        with mock.patch.object(change_close, "move", flaky):
            code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 6, err)
        self.assertIn("held by another program", err)
        self.assertRegex(err, r"Out of place|Quedaron fuera de lugar")
        self.assertIn("3_deliverables/backlog/EPIC-CHG-001.md -> 4_changes/CHG-001/3_deliverables/backlog/EPIC-CHG-001.md", err)
        self.assertNotEqual(change().get("status"), "closed")

    def test_a_failure_after_the_moves_undoes_them_and_the_close_runs_again(self):
        graph_before = read_json(base() / ".sentinel/state/traceability_graph.json", {})
        change_dir = base() / "4_changes" / CID / "3_deliverables" / "backlog"
        files_before = sorted(p.name for p in change_dir.glob("*.md"))
        from sentinel import change_release

        real = change_release.relink_release_stories
        calls: list[int] = []

        def once(*args, **kwargs):  # the relink of the close fails; the relink of the undo works
            calls.append(1)
            if len(calls) == 1:
                raise OSError("disk said no")
            return real(*args, **kwargs)

        with mock.patch.object(change_release, "relink_release_stories", once):
            code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 6, err)
        self.assertIn("disk said no", err)
        self.assertRegex(err, r"back in place|volvió a su lugar")
        self.assertEqual(sorted(p.name for p in change_dir.glob("*.md")), files_before)
        self.assertEqual([p.name for p in (base() / "3_deliverables" / "backlog").glob("US-*.md")], [])
        self.assertEqual(read_json(base() / ".sentinel/state/traceability_graph.json", {}), graph_before)
        self.assertNotEqual(change().get("status"), "closed")
        run_ok(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(change()["status"], "closed")

    def test_a_failed_state_write_undoes_the_moves_and_says_what_it_could_not_undo(self):
        from sentinel.core import state as core_state

        original = core_state.update_state

        def failing(project_id, **fields):
            changes = fields.get("changes") or {}
            if (changes.get(CID) or {}).get("status") == "closed":
                raise OSError("state.json is locked")
            return original(project_id, **fields)

        change_dir = base() / "4_changes" / CID / "3_deliverables" / "backlog"
        files_before = sorted(p.name for p in change_dir.glob("*.md"))
        with mock.patch.object(core_state, "update_state", failing):
            code, _out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 6, err)
        self.assertIn("state.json is locked", err)
        self.assertEqual(sorted(p.name for p in change_dir.glob("*.md")), files_before)
        self.assertNotEqual(change().get("status"), "closed")

    def test_a_derived_step_that_fails_after_the_close_is_reported_not_silent(self):
        with mock.patch("sentinel.backlog.rollup.backlog_status", side_effect=OSError("board held open")):
            code, out, err = cli(["change", PROJECT, "--close", CID, "--by", BY])
        self.assertEqual(code, 0, err)
        record = json.loads(out)
        self.assertIn(f"sentinel note: backlog-status failed after the close (board held open); run /backlog-status {PROJECT}", err)
        self.assertEqual(change()["status"], "closed")
        self.assertEqual([(w["step"], w["command"]) for w in record["warnings"]], [("backlog-status", f"/backlog-status {PROJECT}")])
        self.assertIn("board held open", record["warnings"][0]["error"])

    def test_the_release_stories_index_links_resolve_after_the_close(self):
        from sentinel.change_release import write_release_stories

        index = write_release_stories(PROJECT, CID, "R1", [{"id": "US-001", "title": "a"}, {"id": "US-002", "title": "b"}])
        run_ok(["change", PROJECT, "--close", CID, "--by", BY])
        import re
        links = re.findall(r"\]\(([^)]+US-\d+\.md)\)", index.read_text(encoding="utf-8"))
        self.assertEqual(len(links), 2)
        for link in links:
            self.assertTrue((index.parent / link).resolve().is_file(), link)


if __name__ == "__main__":
    unittest.main()
