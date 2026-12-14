"""R-b (0.56.0, spec §11): `/migrate` upgrades a layout-2 workspace to layout 3.

The one step moves the epic and the stories of every change that is still open from the project backlog into the folder of
their change (`4_changes/CHG-NNN/3_deliverables/backlog/`), ids unchanged. A 0.5x workspace goes to v2 and then to v3 in the
same `--apply`; a workspace of layout 2 is guarded (it runs only what leads to /migrate) until then. Destinations are
literal paths: they are the specification, not a call to `core/layout.py`.

The layout-2 workspace of these tests is the 0.47.0 fixture (`tests/fixtures/h28_2d/legacy_047/`, change CHG-002 with the
stories US-003, US-004 and the epic EPIC-CHG-002), taken to v2 in process with `apply_migration` (the R-a step alone).
"""
from __future__ import annotations

import json
import os
import re
import unittest
import zipfile
from pathlib import Path

from tests.h29a_support import (
    LEGACY, PA, JsonBackend, cli, init_project, load_json, ok, sha256, unpack_legacy_as, workdir,
)

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

PID = "PROV_LEG"
EXPECTED = json.loads((LEGACY.parent / "expected.json").read_text(encoding="utf-8"))
MOVED = {
    "3_deliverables/backlog/US-003.md": "4_changes/CHG-002/3_deliverables/backlog/US-003.md",
    "3_deliverables/backlog/US-004.md": "4_changes/CHG-002/3_deliverables/backlog/US-004.md",
    "3_deliverables/backlog/EPIC-CHG-002.md": "4_changes/CHG-002/3_deliverables/backlog/EPIC-CHG-002.md",
}
STATE = ".sentinel/state/state.json"
REPORTS = (".sentinel/state/migration_report.json", "2_work/migration_report.md")
JOURNAL = ".sentinel/cache/migration_v3_journal.json"
BACKUP = ".sentinel/cache/migration_v3_backup.zip"
OLD_FORM = re.compile(r"(?<![\w/\\])3_deliverables[/\\]+backlog[/\\]+(?:US-003|US-004|EPIC-CHG-002)\.md")


def snapshot(base: Path) -> dict[str, str]:
    return {p.relative_to(base).as_posix(): sha256(p) for p in base.rglob("*")
            if p.is_file() and p.name != "lock"}  # the command's own lock is rewritten by every command


class _V2(unittest.TestCase):
    """The fixture migrated to layout 2 only (the R-a step), in a temporary folder."""

    def setUp(self) -> None:
        self._cm = workdir()
        self.dir = self._cm.__enter__()
        self.addCleanup(self._cm.__exit__, None, None, None)
        unpack_legacy_as(self.dir, PID)
        from sentinel import migrate

        migrate.apply_migration(migrate.plan_migration(PID, root=self.dir), self.dir)
        self.base = self.dir / "workspaces" / "_own" / "projects" / PID
        self.assertEqual(load_json(self.base / STATE)["layout_version"], 2)
        self.addCleanup(self._reset_hooks)

    def _reset_hooks(self) -> None:
        import sentinel.migrate_v3 as v3

        v3.FAIL_AFTER_MOVES = None
        v3.FAIL_AFTER_REWRITES = None

    def _hook(self, attribute: str, after: int) -> None:
        import sentinel.migrate_v3 as v3

        self.addCleanup(os.environ.__setitem__, "SENTINEL_TESTING", os.environ.get("SENTINEL_TESTING", ""))
        os.environ["SENTINEL_TESTING"] = "1"
        setattr(v3, attribute, after)

    def set_state(self, **values) -> None:
        path = self.base / STATE
        data = load_json(path)
        data.update(values)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")  # injects: a closed change / a tied hash the walk cannot reach in one step


class TestUpgradeFromLegacy(unittest.TestCase):
    def test_legacy_047_migrated_then_upgraded_moves_open_change_stories(self) -> None:
        """Spec §11: a 0.47.0 workspace -> `/migrate --apply` -> v2 and v3 in one run; CHG-002's stories and epic are in
        its change folder with their ids; the project keeps its own; `/validate` and `/story-status` work."""
        with workdir() as folder:
            unpack_legacy_as(folder, PID)
            result = ok("migrate", PID, "--apply").json
            base = folder / "workspaces" / "_own" / "projects" / PID
            self.assertEqual(result["layout_version"], 3)
            self.assertEqual(result["layout_v3"]["moved"], 3)
            for old, new in MOVED.items():
                self.assertFalse((base / old).exists(), old)
                self.assertTrue((base / new).is_file(), new)
            front = (base / MOVED["3_deliverables/backlog/US-003.md"]).read_text(encoding="utf-8")
            self.assertIn("id: US-003", front)
            self.assertIn("change: CHG-002", front)
            for stays in ("US-001", "US-002", "EPIC-001"):
                self.assertTrue((base / "3_deliverables" / "backlog" / f"{stays}.md").is_file(), stays)
            self.assertEqual(load_json(base / STATE)["layout_version"], 3)
            self.assertFalse((base / JOURNAL).exists())
            self.assertTrue((base / BACKUP).is_file())
            self.assertEqual(ok("validate", PID).json["verdict"], "VALID")
            self.assertEqual(ok("story-status", PID, "--story", "US-003", "--set", "Draft").json["story_id"], "US-003")
            board = (base / "3_deliverables" / "backlog" / "BACKLOG.md").read_text(encoding="utf-8")
            self.assertIn("CHG-002: 2 stories open in 4_changes/CHG-002/3_deliverables/backlog", board)  # where they are now
            report = (base / "2_work" / "migration_report.md").read_text(encoding="utf-8")
            self.assertIn("## layout v3", report)
            self.assertIn("4_changes/CHG-002/3_deliverables/backlog/US-003.md", report)
            self.assertIn("layout_v3", load_json(base / REPORTS[0]))
            graph = load_json(base / ".sentinel" / "state" / "traceability_graph.json")
            nodes = {n["id"]: n for n in graph["nodes"] if n.get("id") in ("US-003", "US-004", "EPIC-CHG-002")}
            self.assertEqual(set(nodes), {"US-003", "US-004", "EPIC-CHG-002"})
            for node in nodes.values():
                self.assertTrue((base / node["path"]).is_file(), node["path"])


class TestRewriterContext(unittest.TestCase):
    """`_make_rewriter`: a citation of a moved file is rewritten only in the contexts that mean this project's backlog."""

    def test_context_rule(self) -> None:
        from sentinel.migrate_v3 import Move, V3Plan, _make_rewriter

        new = "4_changes/CHG-002/3_deliverables/backlog/US-003.md"
        plan = V3Plan(PID, "_own", [Move("3_deliverables/backlog/US-003.md", new, "US-003", "CHG-002")], [], [], False)
        rewrite = _make_rewriter(plan)
        old = "3_deliverables/backlog/US-003.md"
        self.assertEqual(rewrite(f"see {old}."), f"see {new}.")  # bare
        self.assertEqual(rewrite(f"workspaces/_own/projects/{PID}/{old}"), f"workspaces/_own/projects/{PID}/{new}")
        head = f"C:\\x\\workspaces\\_own\\projects\\{PID}\\"
        self.assertEqual(rewrite(head + old.replace("/", "\\")), head + new.replace("/", "\\"))  # absolute, Windows
        self.assertEqual(rewrite(f"../{old}"), f"../{new}")  # relative to the project
        for same in (f"workspaces/_own/projects/OTHER/{old}",  # another project
                     f"../OTHER/{old}",
                     f"foo{old}",
                     new,  # already in the change folder
                     f"OTHER/4_changes/CHG-002/{old}",
                     "3_deliverables/backlog/US-001.md"):  # not a moved file
            self.assertEqual(rewrite(same), same, same)


class TestGuard(unittest.TestCase):
    def test_v2_workspace_is_guarded_until_migrate(self) -> None:
        with workdir():
            base = init_project(PA)
            path = base / STATE
            data = load_json(path)
            self.assertEqual(data["layout_version"], 3)  # /init creates layout 3
            data["layout_version"] = 2
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")  # injects: no command writes layout 2 any more (spec §11 guard)
            refused = cli("gaps", PA)
            self.assertEqual(refused.code, 3, refused.err)
            self.assertIn("layout 2", refused.err)
            self.assertIn(f"/migrate {PA} --apply", refused.err)
            self.assertIn("moves the stories of open changes into their change folder", refused.err)
            for command in ("status", "next"):  # allowed: they only say what to do, without reading any artifact
                shown = cli(command, PA)
                self.assertEqual(shown.code, 0, shown.err)
                self.assertIn("layout 2", shown.out)
                self.assertIn(f"/migrate {PA} --apply", shown.out)
            self.assertEqual(ok("migrate", PA).json["dry_run"], True)  # the dry run runs
            applied = ok("migrate", PA, "--apply").json
            self.assertEqual(applied["moved"], 0)
            self.assertEqual(load_json(path)["layout_version"], 3)
            self.assertEqual(ok("status", PA).json["layout"]["layout_version"], 3)  # the guard is gone: status reads again

    def test_new_workspace_is_created_at_layout_3(self) -> None:
        with workdir():
            base = init_project(PA)
            self.assertEqual(load_json(base / STATE)["layout_version"], 3)
            self.assertEqual(ok("status", PA).json["layout"]["layout_version"], 3)
            self.assertTrue(ok("migrate", PA, "--apply").json["already_v3"])


class TestDryRun(_V2):
    def test_dry_run_lists_moves_and_changes_nothing(self) -> None:
        before = snapshot(self.base)
        result = ok("migrate", PID).json
        self.assertTrue(result["dry_run"])
        self.assertEqual(result["moved"], 0)
        self.assertEqual(result["moves"], 3)
        self.assertEqual({(m["old"], m["new"]) for m in result["planned_moves"]}, set(MOVED.items()))
        self.assertEqual(result["conflicts"], [])
        self.assertIn(STATE, result["rewrites"])
        after = snapshot(self.base)
        changed = {name for name in set(before) | set(after) if before.get(name) != after.get(name)}
        self.assertEqual(changed, set(REPORTS))  # only the report is written
        report = (self.base / "2_work" / "migration_report.md").read_text(encoding="utf-8")
        self.assertIn("## layout v3", report)
        for old, new in MOVED.items():
            self.assertIn(old, report)
            self.assertIn(new, report)
        self.assertEqual(load_json(self.base / STATE)["layout_version"], 2)
        self.assertFalse((self.base / JOURNAL).exists())


class TestApply(_V2):
    def test_second_run_is_noop(self) -> None:
        first = ok("migrate", PID, "--apply").json
        self.assertEqual(first["moved"], 3)
        after_first = snapshot(self.base)
        again = cli("migrate", PID, "--apply")
        self.assertEqual(again.code, 0, again.err)
        self.assertTrue(again.json["already_v3"])
        self.assertFalse(again.json["applied"])
        self.assertEqual(again.json["moved"], 0)
        self.assertIn("already at layout 3", again.json["message"])
        self.assertEqual(snapshot(self.base), after_first)
        dry = cli("migrate", PID)
        self.assertEqual(dry.code, 0)
        self.assertEqual(snapshot(self.base), after_first)  # a dry run on layout 3 writes nothing

    def test_release_stories_index_links_resolve_after_the_move(self) -> None:
        index = self.base / "4_changes" / "CHG-002" / "3_deliverables" / "releases" / "R1" / "backlog" / "stories.md"
        index.parent.mkdir(parents=True)
        up = "../" * 6
        index.write_text(f"# Stories\n\n| Story | Title |\n|---|---|\n| [US-003]({up}3_deliverables/backlog/US-003.md) | a |\n"
                         f"| [US-004]({up}3_deliverables/backlog/US-004.md) | b |\n", encoding="utf-8", newline="\n")
        ok("migrate", PID, "--apply")
        links = re.findall(r"\]\(([^)]+US-\d+\.md)\)", index.read_text(encoding="utf-8"))
        self.assertEqual(len(links), 2)
        for link in links:
            self.assertTrue((index.parent / link).resolve().is_file(), link)

    def test_interrupted_apply_resumes(self) -> None:
        """The journal says where the moves stopped; nothing is lost; the next run finishes."""
        before = snapshot(self.base)
        self._hook("FAIL_AFTER_MOVES", 1)
        interrupted = cli("migrate", PID, "--apply")
        self.assertEqual(interrupted.code, 6, interrupted.err)
        self.assertIn("/migrate", interrupted.err)
        journal = load_json(self.base / JOURNAL)
        self.assertEqual(journal["step"], 2)  # backup taken, moves stopped inside step 3
        self.assertEqual(len(journal["done"]), 1)
        self.assertTrue((self.base / BACKUP).is_file())
        self.assertEqual(load_json(self.base / STATE)["layout_version"], 2)
        present = [old for old in MOVED if (self.base / old).is_file()]
        self.assertEqual(len(present), 2)  # half the moves are done: one story moved, two still in the project
        for old, new in MOVED.items():  # no byte lost: every moved story is in exactly one of its two places
            self.assertTrue((self.base / old).is_file() != (self.base / new).is_file(), old)
        import sentinel.migrate_v3 as v3

        v3.FAIL_AFTER_MOVES = None
        resumed = ok("migrate", PID, "--apply").json
        self.assertTrue(resumed["applied"])
        for old, new in MOVED.items():
            self.assertFalse((self.base / old).exists(), old)
            self.assertEqual(sha256(self.base / new), before[old], new)  # the same bytes
        self.assertFalse((self.base / JOURNAL).exists())
        self.assertEqual(load_json(self.base / STATE)["layout_version"], 3)
        self.assertEqual(ok("validate", PID).json["verdict"], "VALID")
        self.assertTrue(ok("migrate", PID, "--apply").json["already_v3"])

    def test_interrupted_rewrite_resumes_like_a_clean_run(self) -> None:
        """The rewrite stops after its first file; the resumed run keeps the hash pairs, so `/validate` and the old paths
        say what a clean run says."""
        self._hook("FAIL_AFTER_REWRITES", 1)
        interrupted = cli("migrate", PID, "--apply")
        self.assertEqual(interrupted.code, 6, interrupted.err)
        self.assertEqual(load_json(self.base / JOURNAL)["step"], 3)  # the moves are done
        import sentinel.migrate_v3 as v3

        v3.FAIL_AFTER_REWRITES = None
        ok("migrate", PID, "--apply")
        self.assertEqual(load_json(self.base / STATE)["layout_version"], 3)
        self.assertEqual(ok("validate", PID).json["verdict"], "VALID")
        self.assert_no_old_citation()
        self.assertFalse((self.base / JOURNAL).exists())

    def assert_no_old_citation(self) -> None:
        for folder in (".sentinel/state", "2_work", "3_deliverables"):
            for path in sorted((self.base / folder).rglob("*")):
                if not path.is_file() or path.suffix not in (".json", ".md", ".jsonl"):
                    continue
                if path.relative_to(self.base).as_posix() in (*REPORTS, "3_deliverables/backlog/BACKLOG.md"):
                    continue  # the v2 report is history
                text = path.read_text(encoding="utf-8", errors="ignore")
                self.assertIsNone(OLD_FORM.search(text), f"{path.name}: {OLD_FORM.search(text)}")

    def test_conflicting_destination_refused_nothing_moved(self) -> None:
        target = self.base / MOVED["3_deliverables/backlog/US-004.md"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("someone else's file\n", encoding="utf-8")
        before = snapshot(self.base)
        dry = ok("migrate", PID).json
        self.assertEqual(dry["conflicts"], [MOVED["3_deliverables/backlog/US-004.md"]])
        for name in REPORTS:  # the dry run wrote its report: compare from here
            before[name] = sha256(self.base / name)
        before = snapshot(self.base)
        refused = cli("migrate", PID, "--apply")
        self.assertEqual(refused.code, 4, refused.err)
        self.assertIn("US-004.md", refused.err)
        self.assertIn("moved nothing", refused.err)
        self.assertEqual(snapshot(self.base), before)  # nothing moved, no journal, no backup
        self.assertFalse((self.base / JOURNAL).exists())
        self.assertFalse((self.base / BACKUP).exists())
        self.assertEqual(load_json(self.base / STATE)["layout_version"], 2)

    def test_identical_destination_is_not_a_conflict(self) -> None:
        """A copy left by an earlier run holds the same bytes: the move replaces it."""
        source = self.base / "3_deliverables/backlog/US-004.md"
        target = self.base / MOVED["3_deliverables/backlog/US-004.md"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        self.assertEqual(ok("migrate", PID, "--apply").json["moved"], 3)
        self.assertFalse(source.exists())

    def test_closed_change_stories_stay_in_project(self) -> None:
        state = load_json(self.base / STATE)
        state["changes"]["CHG-002"]["status"] = "closed"
        self.set_state(changes=state["changes"])
        before = {name: sha256(self.base / name) for name in MOVED}
        result = ok("migrate", PID, "--apply").json
        self.assertEqual(result["moved"], 0)
        for old, new in MOVED.items():
            self.assertEqual(sha256(self.base / old), before[old], old)
            self.assertFalse((self.base / new).exists(), new)
        self.assertEqual(load_json(self.base / STATE)["layout_version"], 3)

    def test_scan_skips_extracted_text_and_the_work_of_closed_changes(self) -> None:
        cite = "See 3_deliverables/backlog/US-004.md.\n"
        state = load_json(self.base / STATE)
        state["changes"]["CHG-009"] = {"status": "closed"}
        self.set_state(changes=state["changes"])
        closed_work = self.base / "4_changes/CHG-009/2_work/note.md"
        extracted = self.base / ".sentinel/state/extracted/F-01.md"
        control = self.base / "2_work/control.md"
        for path in (closed_work, extracted, control):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(cite, encoding="utf-8")
        dry = ok("migrate", PID).json
        self.assertIn("2_work/control.md", dry["rewrites"])
        for skipped in (closed_work, extracted):
            self.assertNotIn(skipped.relative_to(self.base).as_posix(), dry["rewrites"])
        ok("migrate", PID, "--apply")
        self.assertEqual(closed_work.read_text(encoding="utf-8"), cite)
        self.assertEqual(extracted.read_text(encoding="utf-8"), cite)

    def test_story_of_an_unknown_change_stays_and_is_named(self) -> None:
        story = self.base / "3_deliverables/backlog/US-004.md"
        story.write_text(story.read_text(encoding="utf-8").replace("change: CHG-002", "change: CHG-077"), encoding="utf-8")
        result = ok("migrate", PID, "--apply").json
        self.assertEqual(result["moved"], 2)
        self.assertTrue(story.is_file())
        self.assertTrue(any("CHG-077" in note for note in result["notes"]), result["notes"])

    def test_recorded_hash_of_a_rewritten_file_follows_it(self) -> None:
        """R41: a `{path: hash}` entry of the state, tied to a file whose citations were rewritten, takes the new hash;
        a hash that merely equals another file's old hash is left alone."""
        from sentinel.core.hashing import file_content_hash

        matrix = "3_deliverables/traceability/traceability_matrix.md"
        old = file_content_hash(self.base / matrix)
        state = load_json(self.base / STATE)
        state.setdefault("artifact_hashes", {})[matrix] = old
        state["unrelated_sha256"] = old  # not tied to any path: it must not change
        self.set_state(artifact_hashes=state["artifact_hashes"], unrelated_sha256=old)
        ok("migrate", PID, "--apply")
        new = file_content_hash(self.base / matrix)
        self.assertNotEqual(new, old)  # the matrix cited the moved stories
        after = load_json(self.base / STATE)
        self.assertEqual(after["artifact_hashes"][matrix], new)
        self.assertEqual(after["unrelated_sha256"], old)

    def test_moved_story_citing_other_moved_files_is_rewritten_at_its_destination(self) -> None:
        """I1: US-003 cites the epic and US-004 by their old project paths: after the move both point at the change
        folder; a citation no rule maps (a release mirror path) is listed, never silent."""
        story = self.base / "3_deliverables/backlog/US-003.md"
        story.write_text(story.read_text(encoding="utf-8")
                         + "\nSee 3_deliverables/backlog/US-004.md and ../backlog/x and "
                         "workspaces/_own/projects/PROV_LEG/3_deliverables/backlog/EPIC-CHG-002.md.\n", encoding="utf-8")
        dry = ok("migrate", PID).json
        self.assertNotIn("3_deliverables/backlog/US-003.md", dry["rewrites"])  # the source is not rewritten by apply
        self.assertIn("4_changes/CHG-002/3_deliverables/backlog/US-003.md", dry["rewrites"])
        result = ok("migrate", PID, "--apply").json
        text = (self.base / MOVED["3_deliverables/backlog/US-003.md"]).read_text(encoding="utf-8")
        self.assertIn("See 4_changes/CHG-002/3_deliverables/backlog/US-004.md", text)
        self.assertIn("projects/PROV_LEG/4_changes/CHG-002/3_deliverables/backlog/EPIC-CHG-002.md", text)
        self.assertEqual(result["unmapped_strings"], [])
        self.assertNotIn("3_deliverables/backlog/US-003.md", result["rewritten"])
        self.assertIn("4_changes/CHG-002/3_deliverables/backlog/US-003.md", result["rewritten"])

    def test_citation_nobody_maps_is_listed(self) -> None:
        story = self.base / "3_deliverables/backlog/US-003.md"
        story.write_text(story.read_text(encoding="utf-8") + "\nSee releases/R1/3_deliverables/backlog/US-004.md\n",
                         encoding="utf-8")
        result = ok("migrate", PID, "--apply").json
        self.assertTrue(any(entry.startswith("4_changes/CHG-002/3_deliverables/backlog/US-003.md: ") and "US-004.md" in entry for entry in result["unmapped_strings"]),
                        result["unmapped_strings"])

    def test_backup_holds_what_moved_and_what_was_rewritten(self) -> None:
        before = {name: sha256(self.base / name) for name in (*MOVED, STATE, ".sentinel/state/traceability_graph.json")}
        ok("migrate", PID, "--apply")
        with zipfile.ZipFile(self.base / BACKUP) as archive:
            names = set(archive.namelist())
            for name, digest in before.items():
                self.assertIn(name, names)
                import hashlib

                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), digest, name)

    def test_rewritten_state_paths_resolve_and_json_parses(self) -> None:
        graph_text = (self.base / ".sentinel/state/traceability_graph.json").read_text(encoding="utf-8")
        recorded = dict(load_json(self.base / STATE).get("artifact_hashes", {}))
        self.assertIn("3_deliverables/backlog/US-003.md", recorded)
        ok("migrate", PID, "--apply")
        self.assert_no_old_citation()
        for path in sorted((self.base / ".sentinel" / "state").rglob("*.json")):
            json.loads(path.read_text(encoding="utf-8"))  # every file still parses
        state = load_json(self.base / STATE)
        for old, new in MOVED.items():
            self.assertNotIn(old, state.get("artifact_hashes", {}))
            self.assertTrue((self.base / new).is_file())
            self.assertEqual(state["artifact_hashes"][new], recorded[old])  # the key follows the file, the hash is the same
        graph = (self.base / ".sentinel/state/traceability_graph.json").read_text(encoding="utf-8")
        self.assertEqual(graph.count("\n"), graph_text.count("\n"))  # the file keeps its form
        self.assertIn('"path": "4_changes/CHG-002/3_deliverables/backlog/US-003.md"', graph)
        matrix = (self.base / "3_deliverables/traceability/traceability_matrix.md").read_text(encoding="utf-8").replace("\\", "/")
        self.assertIn(f"projects/{PID}/4_changes/CHG-002/3_deliverables/backlog/US-003.md", matrix)
        self.assertEqual(ok("health", PID).json["verdict"], EXPECTED["health"]["verdict"])  # the move changes no verdict
        self.assertEqual(ok("validate", PID).json["verdict"], "VALID")


if __name__ == "__main__":
    unittest.main()
