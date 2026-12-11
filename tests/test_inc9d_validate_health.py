"""IMP-441 (Task 4): `/validate`, `/health` and `/next` say the same thing, in the workspace language.

Jose decision 3: a workspace fresh from `/init` stays VALID (exit 0) and carries a `nothing_generated_yet` warning with the
`/ingest` step in the same entry. A workspace of changes only is never judged by the project `/validate` (exit 4 -> `--change`).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from sentinel.core.paths import workspace_path
from sentinel.validation import VALIDATE_TEXT, semantic_quality_report
from sentinel.workspace import update_state
from tests.helpers import SnapshotWorkspaceCase
from tests.inc9d_support import FX_ES, P, JsonBackend, build_to_backlog, cli, next_step, ok, stage, workdir
from sentinel.core import layout

_BACKEND = JsonBackend()
setUpModule, tearDownModule = _BACKEND.up, _BACKEND.down


def _warnings_with(res, code: str) -> list:
    return [w for w in res.json.get("warnings", []) if code in json.dumps(w)]


class TestEmptyWorkspace(unittest.TestCase):
    def test_validate_empty_workspace_is_valid_with_ingest_step(self) -> None:
        with workdir():
            ok("init", P)
            res = cli("validate", P)
            self.assertEqual((res.code, res.json["verdict"], res.json["findings"]), (0, "VALID", []), res.err)
            found = _warnings_with(res, "nothing_generated_yet")
            self.assertEqual(len(found), 1)
            self.assertIn(f"/ingest {P} --source PATH", found[0])

    def test_validate_empty_workspace_warning_in_spanish(self) -> None:
        with workdir():
            ok("init", P)
            update_state(P, project_language="es")
            found = _warnings_with(cli("validate", P), "nothing_generated_yet")
            self.assertEqual(len(found), 1)
            self.assertIn("Próximo paso", found[0])

    def test_validate_changes_only_workspace_stays_valid(self) -> None:
        with workdir():
            stage(["change_request_en.md"])
            ok("init", P)
            cid = ok("ingest", P, "--source", "input/change_request_en.md", "--change").json["change_id"]
            refused = cli("validate", P)
            self.assertEqual(refused.code, 4, refused.err)  # not INVALID (exit 5): it points at the change
            self.assertIn(f"--change {cid}", next_step(refused.err))
            res = cli("validate", P, "--change", cid)
            self.assertEqual((res.code, res.json["verdict"]), (0, "VALID"))
            self.assertEqual(_warnings_with(res, "nothing_generated_yet"), [])

    def test_validate_fresh_project_after_ingest_unchanged(self) -> None:
        with workdir():
            stage(["request_alta_en.md"])
            ok("init", P)
            ok("ingest", P, "--source", "input/request_alta_en.md")
            res = cli("validate", P)
            self.assertEqual(res.json["verdict"], "VALID", res.err)
            self.assertEqual(_warnings_with(res, "nothing_generated_yet"), [])


class TestTexts(unittest.TestCase):
    def _brief(self, body: str) -> Path:
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        (layout.artifact_path(base, "requirements_dir")).mkdir(parents=True)
        (layout.artifact_path(base, "brief")).write_text(body, encoding="utf-8")
        return base

    def test_scaffolding_warning_not_contradictory_on_closed_brief(self) -> None:
        base = self._brief("# Brief\n\nThe portal lets buyers register suppliers.\n")
        for language in ("en", "es"):
            _, warnings = semantic_quality_report(base, language)
            self.assertEqual(len(warnings), 1)
            self.assertNotIn("scaffolding", warnings[0])
            self.assertNotIn("andamio", warnings[0])
            self.assertIn("Evidence:", warnings[0])
            self.assertIn("[[", warnings[0])

    def test_scaffolding_warning_keeps_its_sense_with_pending_marks(self) -> None:
        base = self._brief("# Brief\n\n- [PENDING INPUT]\n- [PENDING INPUT]\n")
        _, en = semantic_quality_report(base, "en")
        _, es = semantic_quality_report(base, "es")
        self.assertIn("mostly scaffolding", en[0])
        self.assertIn("2 pending markers", en[0])
        self.assertIn("andamio", es[0])

    def test_validate_text_has_the_same_keys_in_both_languages(self) -> None:
        self.assertEqual(set(VALIDATE_TEXT["en"]), set(VALIDATE_TEXT["es"]))


class TestHealthNext(SnapshotWorkspaceCase):
    """A project built to the backlog and checked with `/quality`: `/next` and `/status` against injected findings."""

    @classmethod
    def build_workspace(cls) -> None:
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
        build_to_backlog()
        ok("quality", P)

    def _inject_metric_finding(self) -> None:
        """A finding of `/health` that is neither Stale nor an index gap; state.json still says CLEAN."""
        (layout.artifact_path(workspace_path(P), "specs_dir", name="note.md")).write_text("Reach 99% of suppliers.\n", encoding="utf-8")
        update_state(P, health="CLEAN")

    def test_next_names_health_step_when_status_dirty(self) -> None:
        self.assertNotEqual(ok("next", P).json["key"], "health")
        self._inject_metric_finding()
        self.assertEqual(ok("status", P).json["health"], "DIRTY")
        step = ok("next", P).json
        self.assertEqual(step["key"], "health")
        self.assertIn(f"/health {P}", step["command"])
        self.assertEqual(ok("status", P).json["next_action"]["key"], "health")

    def test_next_ignores_transient_unindexed_node(self) -> None:
        before = ok("next", P).json
        from sentinel.core.graph import load_graph, save_graph

        graph = load_graph(P)
        graph["nodes"].append({"id": "NOTE-001", "type": "note", "title": "n", "path": layout.rel("specs_dir", name="not_indexed.md")})
        save_graph(P, graph)
        (layout.artifact_path(workspace_path(P), "specs_dir", name="not_indexed.md")).write_text("Plain text.\n", encoding="utf-8")
        update_state(P, health="CLEAN")
        after = ok("next", P).json
        self.assertEqual((after["key"], after["command"]), (before["key"], before["command"]))

    def _stale_backlog_only(self) -> None:
        backlog = layout.artifact_path(workspace_path(P), "backlog_board")
        update_state(P, health="DIRTY", knowledge_staleness={
            "recorded_at": "2999-01-01T00:00:00+00:00", "recorded_at_ns": time.time_ns() + 10 ** 15,
            "downstream_artifacts": [str(backlog)], "impacted_knowledge_units": []})

    def test_next_says_backlog_runs_when_only_backlog_findings(self) -> None:
        self._stale_backlog_only()
        step = ok("next", P).json
        self.assertEqual(step["key"], "health")
        self.assertIn("/backlog runs now", step["text"])
        self.assertIn("/quality and /refine-backlog wait", step["text"])
        self.assertNotIn("refuse until", step["text"])

    def test_next_says_backlog_runs_in_spanish(self) -> None:
        update_state(P, project_language="es")
        self._stale_backlog_only()
        text = ok("next", P).json["text"]
        self.assertIn("/backlog corre ahora", text)
        self.assertIn("esperan", text)

    def test_next_says_everything_refuses_when_another_finding_exists(self) -> None:
        self._stale_backlog_only()
        (layout.artifact_path(workspace_path(P), "specs_dir", name="note.md")).write_text("Reach 99% of suppliers.\n", encoding="utf-8")
        text = ok("next", P).json["text"]
        self.assertIn("refuse until this is done", text)

    def test_d17_warning_in_workspace_language(self) -> None:
        self._inject_metric_finding()
        update_state(P, project_language="es")
        res = cli("validate", P)
        warnings = [w for w in res.json["warnings"] if "bloqueo" in w]
        self.assertEqual(len(warnings), 1, res.json["warnings"])
        self.assertIn("Próximo paso", warnings[0])
        self.assertFalse([w for w in res.json["warnings"] if "lists a blocker" in w])

    def test_readiness_view_items_explained(self) -> None:
        summary = ok("view", P, "--artifact", "readiness").json
        self.assertRegex(summary["summary"]["items_note"] if "summary" in summary else summary["items_note"], r"\d+ board rows")

    def test_semantic_review_text_names_clearing_step(self) -> None:
        from sentinel.health import suspicious_trace_link_findings

        backlog = layout.artifact_path(workspace_path(P), "backlog_board")
        update_state(P, suspicious_trace_links={
            "change_id": "EVT-901", "count": 1, "links": [{"from": "EVT-901", "to": "US-001"}],
            "recorded_at": "2000-01-01T00:00:00+00:00", "recorded_at_ns": 1,
            "downstream_artifacts": [str(layout.artifact_path(workspace_path(P), "specs")), str(backlog)]})
        text = suspicious_trace_link_findings(P)[0]
        self.assertNotIn("nothing of the change reached", text)
        self.assertIn("/specs, /backlog regenerated the documents without applying the change", text)


class TestNextTexts(unittest.TestCase):
    def test_next_texts_have_no_imp_ids(self) -> None:
        from sentinel import readiness_verdict as rv

        texts = [json.dumps(rv.CHANGE_TEXT, ensure_ascii=False), json.dumps(rv.NEXT_STEPS, ensure_ascii=False),
                 json.dumps(rv.SERIES_TEXT, ensure_ascii=False), json.dumps(rv.HEALTH_TEXT, ensure_ascii=False)]
        for text in texts:
            self.assertIsNone(re.search(r"IMP-\d+", text))


if __name__ == "__main__":
    unittest.main()
