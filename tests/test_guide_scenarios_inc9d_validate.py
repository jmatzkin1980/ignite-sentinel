"""IMP-441 (task 1, serves Task 4): `/validate` after `/init` and the texts of `/validate`, `/health` and `/view readiness`.

Jose decision 3: a workspace that only has `/init` is VALID (exit 0) and carries a warning `nothing_generated_yet` whose next
step names `/ingest`; it is never INVALID. Fields, counts and exit codes only.
"""
from __future__ import annotations

import json
import os
import shutil
import unittest
from pathlib import Path

from tests.guide_paths import expected_defect
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX_ES, P, JsonBackend, build_to_backlog, cli, next_step, ok, stage, workdir

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down

NOTHING = "nothing_generated_yet"


def nothing_warnings(validated) -> list[str]:
    """The warnings of a `/validate` result that carry the `nothing_generated_yet` code, as text (a string or a record)."""
    return [json.dumps(item, ensure_ascii=False) for item in validated.json.get("warnings", []) if NOTHING in json.dumps(item)]


class TestEmptyWorkspaceValidate(unittest.TestCase):
    def test_init_then_validate_is_valid_with_exit_0(self) -> None:
        with workdir():
            ok("init", P)
            res = cli("validate", P)
            self.assertEqual((res.code, res.json["verdict"], res.json["findings"]), (0, "VALID", []), res.err)

    @expected_defect("D-32")
    def test_init_then_validate_warns_that_nothing_is_generated_and_names_ingest(self) -> None:
        with workdir():
            ok("init", P)
            found = nothing_warnings(cli("validate", P))
            self.assertEqual(len(found), 1, "no `nothing_generated_yet` warning on a workspace that only has /init")
            self.assertIn("/ingest", found[0], "the warning names no next step")

    def test_after_ingest_there_is_no_such_warning(self) -> None:
        with workdir():
            stage(["request_alta_en.md"])
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            res = cli("validate", P)
            self.assertEqual(res.json["verdict"], "VALID", res.err)
            self.assertEqual(nothing_warnings(res), [])

    def test_a_workspace_that_only_holds_a_change_is_not_judged_by_the_project_validate(self) -> None:
        """Control, green today: the project /validate refuses and points at the change; the change's own /validate stays VALID."""
        with workdir():
            stage(["change_request_en.md"])
            ok("init", P)
            cid = ok("ingest", P, "--source", "input/change_request_en.md", "--change").json["change_id"]
            refused = cli("validate", P)
            self.assertEqual(refused.code, 4, refused.err)
            self.assertIn(f"/validate {P} --change {cid}", next_step(refused.err))
            res = cli("validate", P, "--change", cid)
            self.assertEqual((res.code, res.json["verdict"]), (0, "VALID"), res.err)
            self.assertEqual(nothing_warnings(res), [])


class TestValidateTexts(SnapshotWorkspaceCase):
    """A Spanish and an English workspace built to the backlog: the texts of `/validate` follow the workspace language."""

    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        build_to_backlog()

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        old = Path.cwd()
        cls._es_work, cls._es_snapshot = cls._class_dir / "es_work", cls._class_dir / "es_snapshot"
        cls._es_work.mkdir()
        os.chdir(cls._es_work)
        try:
            build_to_backlog("pedido_alta.md", "respuestas_alta.md", FX_ES)
            stage(["minuta_comite.md"], FX_ES)
            ok("quality", P)
            ok("sync", P, "--source", "input/minuta_comite.md")  # a semantic change: /health lists a blocker
        finally:
            os.chdir(old)
        shutil.copytree(cls._es_work, cls._es_snapshot)

    def use_spanish(self) -> None:
        os.chdir(self.old_cwd)
        shutil.rmtree(self._es_work, ignore_errors=True)
        shutil.copytree(self._es_snapshot, self._es_work)
        os.chdir(self._es_work)

    def test_validate_of_a_built_project_still_flags_the_missing_quality_check(self) -> None:
        """Control, green today: the guide's journey has exit 5 until `/quality` ran; D-32 must not move this."""
        res = cli("validate", P)
        self.assertEqual(res.code, 5)
        self.assertEqual(nothing_warnings(res), [])

    @expected_defect("D-27")
    def test_scaffolding_warning_is_written_in_the_workspace_language(self) -> None:
        self.use_spanish()
        warnings = cli("validate", P).json["warnings"]
        self.assertFalse([w for w in warnings if "mostly scaffolding" in w], "the scaffolding warning is English in a Spanish workspace")

    @expected_defect("D-45")
    def test_health_blocker_warning_and_its_next_step_follow_the_workspace_language(self) -> None:
        self.use_spanish()
        res = cli("validate", P)
        self.assertTrue(res.json["health_blockers"], "the semantic change must leave a /health blocker")
        self.assertFalse([w for w in res.json["warnings"] if "lists a blocker" in w], "the D-17 warning is English in a Spanish workspace")
        self.assertNotIn(", then ", res.json["health_blockers"][0]["next_step"])

    @expected_defect("D-37")
    def test_readiness_view_explains_its_item_count(self) -> None:
        summary = ok("view", P, "--artifact", "readiness").json
        self.assertTrue("items_note" in summary or "rows" in summary, "`items` has no explanation and was not renamed")


if __name__ == "__main__":
    unittest.main()
