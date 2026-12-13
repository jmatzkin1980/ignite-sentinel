"""0.53.0 Task 5 - chunking and dedupe fixes (KB-02, KB-07, KB-08).

- KB-02: no chunk is longer than `max_chars` (plus a small slack), whatever the text:
  long prose with no blank line, one huge line, a big table, a 200 KB pretty JSON.
- KB-07: a file is indexed once. A context-folder file that is a graph node path is
  left to the node pass; a copy of the same content in another folder is skipped
  (reported under `duplicates`), and a stale CTX row of such a file is dropped.
- KB-08: every artifact/chunk carries `event_at` (when the content entered the
  workspace: the source registry's `registered_at`, else the time it was first
  indexed). An unchanged re-index keeps `event_at`, `index_seq` and `valid_from`, and
  the timeline/recency order by (iteration, event_at, index_seq), not by reindex order.

JSON backend only (single-mode: none of this depends on the LanceDB candidates).
"""
from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from sentinel.cli import main
from sentinel.memory import (
    CHUNKING_VERSION,
    ContextBroker,
    chunk_records,
    context_artifact_id,
    index_context_folders,
    reindex_workspace,
)
from sentinel.workspace import workspace_path
from sentinel.core import layout

SLACK = 2  # the "\n\n" separator at most; no chunk may grow past max_chars + SLACK


def _run(argv: list[str]) -> dict:
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(argv)
    if code != 0:
        raise AssertionError(f"{argv} exited {code}: {out.getvalue()}")
    return json.loads(out.getvalue())


def _big_json() -> str:
    data = {
        "suppliers": [
            {
                "id": f"SUP-{index:05d}",
                "name": f"Supplier number {index}",
                "tags": ["alpha", "beta", "gamma"],
                "address": {"street": f"{index} Main Street", "city": "Springfield", "zip": f"{10000 + index}"},
                "notes": "Synthetic record for chunking tests " * 2,
            }
            for index in range(700)
        ]
    }
    text = json.dumps(data, indent=2)
    assert len(text) >= 200_000, len(text)
    return text


class ChunkSizeTests(unittest.TestCase):
    """KB-02 on `chunk_records` directly."""

    def assertBounded(self, text: str, max_chars: int = 900, repeated_header: tuple[str, ...] = ()) -> list[dict]:
        """`repeated_header`: the header + separator lines of a split table (M-6). A later
        table piece repeats them at its top, but they are not part of its line range: those
        copies are left out of the anchor checks, which then bound the data rows only."""
        chunks = chunk_records(text, max_chars=max_chars)
        self.assertTrue(chunks)
        longest = max(len(chunk["text"]) for chunk in chunks)
        self.assertLessEqual(longest, max_chars + SLACK, f"a chunk of {longest} chars")
        lines = text.splitlines()
        for chunk in chunks:
            self.assertGreaterEqual(chunk["line_start"], 1)
            self.assertLessEqual(chunk["line_start"], chunk["line_end"])
            self.assertLessEqual(chunk["line_end"], len(lines))
            window_lines = lines[chunk["line_start"] - 1 : chunk["line_end"]]
            window = "\n".join(window_lines)
            stripped_window = {line.strip() for line in window_lines}
            # A repeated header copy: a header line the declared range does not contain.
            text_lines = [
                line.strip()
                for line in chunk["text"].splitlines()
                if line.strip() and not (line.strip() in repeated_header and line.strip() not in stripped_window)
            ]
            # Every line of the chunk lives inside its declared line range.
            for line in text_lines:
                self.assertIn(line, window)
            # The declared range exactly bounds the text: its first line opens the
            # range and its last line closes it (overlap-led chunks included).
            self.assertIn(text_lines[0], lines[chunk["line_start"] - 1], f"line_start of {chunk}")
            self.assertIn(text_lines[-1], lines[chunk["line_end"] - 1], f"line_end of {chunk}")
        return chunks

    def test_chunking_version_is_v3(self) -> None:
        self.assertEqual(CHUNKING_VERSION, "heading-table:v3")

    def test_long_prose_without_blank_lines_is_split_on_lines(self) -> None:
        body = "\n".join(f"- Requirement line {index}: the buyer approves the purchase order." for index in range(120))
        chunks = self.assertBounded(f"# Rules\n\n{body}\n")
        self.assertGreater(len(chunks), 5)
        self.assertTrue(all(chunk["section_path"] == "Rules" for chunk in chunks))
        # Line anchors move forward with the pieces.
        starts = [chunk["line_start"] for chunk in chunks]
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(max(chunk["line_end"] for chunk in chunks), 122)

    def test_one_huge_line_is_split_at_whitespace(self) -> None:
        line = " ".join(f"word{index}" for index in range(1500))
        chunks = self.assertBounded(f"# Notes\n\n{line}\n")
        pieces = [chunk for chunk in chunks if "word" in chunk["text"]]
        self.assertGreater(len(pieces), 5)
        for chunk in pieces:
            self.assertEqual((chunk["line_start"], chunk["line_end"]), (3, 3))
            for token in chunk["text"].split():
                self.assertRegex(token, r"^(word\d+|#|Notes)$")  # never cut inside a word

    def test_one_huge_line_without_whitespace_is_split_by_characters(self) -> None:
        self.assertBounded("x" * 5000)

    def test_big_table_is_split_on_row_boundaries(self) -> None:
        rows = "\n".join(f"| R{index} | value {index} |" for index in range(200))
        header = ("| Key | Value |", "| --- | --- |")
        chunks = self.assertBounded(f"# Table\n\n| Key | Value |\n| --- | --- |\n{rows}\n", repeated_header=header)
        for chunk in chunks:
            for line in chunk["text"].splitlines():
                if line.startswith("|"):
                    self.assertTrue(line.endswith("|"), line)

    def test_split_table_pieces_repeat_the_header(self) -> None:
        """Final review M-6: every table piece starts with the header and separator lines;
        the anchors of a later piece bound its data rows, not the repeated header."""
        rows = [f"| R{index} | value {index} for the supplier |" for index in range(200)]
        text = "# Table\n\n| Key | Value |\n| --- | --- |\n" + "\n".join(rows) + "\n"
        header = ("| Key | Value |", "| --- | --- |")
        chunks = self.assertBounded(text, repeated_header=header)
        table_chunks = [chunk for chunk in chunks if "| R" in chunk["text"]]
        self.assertGreater(len(table_chunks), 3)
        lines = text.splitlines()
        seen_rows: list[str] = []
        for number, chunk in enumerate(table_chunks):
            body = [line for line in chunk["text"].splitlines() if line.startswith("| ")]
            self.assertEqual(tuple(body[:2]), header, chunk["text"][:80])
            data = body[2:]
            self.assertTrue(data)
            seen_rows.extend(data)
            if number:  # a later piece: its range is exactly its data rows
                self.assertEqual(lines[chunk["line_start"] - 1], data[0])
                self.assertEqual(lines[chunk["line_end"] - 1], data[-1])
                self.assertEqual(chunk["line_end"] - chunk["line_start"] + 1, len(data))
        self.assertEqual(seen_rows, rows)  # every row once, in order, none lost to the header

    def test_wide_table_header_is_not_repeated_when_it_does_not_fit(self) -> None:
        wide = "| " + " | ".join(f"Column heading number {index}" for index in range(20)) + " |"
        separator = "|" + "---|" * 20
        rows = "\n".join("| " + " | ".join(f"v{r}" for _ in range(20)) + " |" for r in range(60))
        self.assertBounded(f"{wide}\n{separator}\n{rows}\n", max_chars=600, repeated_header=(wide, separator))

    def test_overlap_led_chunk_starts_at_the_first_carried_line(self) -> None:
        # Multi-line paragraphs: the overlap carries only the tail of the previous
        # paragraph, so the next chunk must start at that tail's line, not the paragraph's.
        paragraphs = [
            "\n".join(f"Paragraph {para} line {index}: the buyer approves the order." for index in range(6))
            for para in range(8)
        ]
        text = "# Rules\n\n" + "\n\n".join(paragraphs) + "\n"
        chunks = self.assertBounded(text, max_chars=600)
        led = [chunk for chunk in chunks[1:] if not chunk["text"].startswith("#")]
        self.assertTrue(led)
        lines = text.splitlines()
        for chunk in led:
            first = chunk["text"].splitlines()[0].strip()
            self.assertIn(first, lines[chunk["line_start"] - 1])
            # Only the previous paragraph's tail is carried, never its first line.
            self.assertNotIn("line 0:", lines[chunk["line_start"] - 1])

    def test_200kb_pretty_json_is_bounded(self) -> None:
        self.assertBounded(_big_json())

    def test_small_documents_keep_their_chunks(self) -> None:
        text = "# A\n\nShort paragraph.\n\n| K | V |\n| --- | --- |\n| a | 1 |\n\n## B\n\nOther paragraph.\n"
        chunks = chunk_records(text)
        self.assertEqual([c["section_path"] for c in chunks], ["A", "A > B"])


class BrokerCase(unittest.TestCase):
    project_id = "KBT"

    def setUp(self) -> None:
        self.env = mock.patch.dict(os.environ, {"SENTINEL_MEMORY_BACKEND": "json"})
        self.env.start()
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        self.env.stop()
        shutil.rmtree(self.temp, ignore_errors=True)


class JsonArtifactTests(BrokerCase):
    def test_json_artifact_is_chunked_and_noted(self) -> None:
        path = self.temp / "plan.json"
        text = _big_json()
        path.write_text(text, encoding="utf-8")
        broker = ContextBroker(self.project_id)
        broker.index_artifact("PLAN-JSON", "slice_plan", path, text, metadata={"language": "en"})
        chunks = [c for c in broker.data["chunks"] if c["artifact_id"] == "PLAN-JSON"]
        self.assertGreater(len(chunks), 100)
        self.assertLessEqual(max(len(c["text"]) for c in chunks), 900 + SLACK)
        artifact = next(a for a in broker.data["artifacts"] if a["artifact_id"] == "PLAN-JSON")
        self.assertTrue(artifact["metadata"].get("chunking_note"))
        self.assertEqual(artifact["metadata"]["language"], "en")
        hits = broker.retrieve("SUP-00420 Supplier number 420", "kb", limit=5)
        self.assertTrue(any("SUP-00420" in hit["text"] for hit in hits))


MINUTES = (
    "# Workshop minutes\n\n"
    "- The purchase approval threshold is set at 5000 credits (pelicanquill rule).\n"
    "- Treasury signs every order above the threshold.\n"
)


class DedupeTests(BrokerCase):
    """KB-07: a synced copy is a `change` node AND a file in 07_changes."""

    project_id = "DUP"

    def setUp(self) -> None:
        super().setUp()
        (self.temp / "raw.md").write_text("# Portal\n\nWe need a purchasing portal for the buyers.\n", encoding="utf-8")
        (self.temp / "minutes.md").write_text(MINUTES, encoding="utf-8")
        _run(["init", self.project_id, "--brief-version", "1"])
        _run(["ingest", self.project_id, "--source", str(self.temp / "raw.md")])
        self.source_id = _run(["sync", self.project_id, "--source", str(self.temp / "minutes.md"), "--kind", "meetings"])["source_id"]
        self.ws = workspace_path(self.project_id)
        # `minutes*.md` also matches minutes_impact_report.md, and a directory listing is only ordered on NTFS: name the copy
        self.copy = next((layout.artifact_path(self.ws, "changes_root")).rglob("minutes.md"))

    def _artifacts_for(self, broker: ContextBroker, path: Path) -> list[str]:
        wanted = path.resolve()
        return sorted(
            a["artifact_id"] for a in broker.data["artifacts"] if Path(a["source_path"]).resolve() == wanted
        )

    def _top5_duplicates(self, broker: ContextBroker) -> list[tuple[str, int, int]]:
        hits = broker.retrieve("purchase approval threshold pelicanquill", "kb", limit=5)
        self.assertTrue(hits)
        seen: list[tuple[str, int, int]] = []
        repeated = []
        for hit in hits:
            plan = hit["read_plan"]
            here = (plan["source_path"], plan["line_start"], plan["line_end"])
            if any(p[0] == here[0] and here[1] <= p[2] and p[1] <= here[2] for p in seen):
                repeated.append(here)
            seen.append(here)
        return repeated

    def test_synced_change_copy_is_indexed_once(self) -> None:
        reindex_workspace(self.project_id, full=True)
        broker = ContextBroker(self.project_id)
        ids = self._artifacts_for(broker, self.copy)
        self.assertEqual(len(ids), 1, ids)
        self.assertFalse(ids[0].startswith("CTX-"), ids)
        self.assertEqual(self._top5_duplicates(broker), [])

    def test_stale_ctx_duplicate_rows_are_dropped(self) -> None:
        broker = ContextBroker(self.project_id)
        stale = context_artifact_id(self.project_id, self.copy)
        broker.index_artifact(stale, "change_context", self.copy, self.copy.read_text(encoding="utf-8"), client_source=True)
        self.assertIn(stale, self._artifacts_for(ContextBroker(self.project_id), self.copy))
        reindex_workspace(self.project_id)
        broker = ContextBroker(self.project_id)
        self.assertEqual(len(self._artifacts_for(broker, self.copy)), 1)
        self.assertFalse(any(c["artifact_id"] == stale for c in broker.data["chunks"]))

    def test_same_content_in_another_folder_is_skipped(self) -> None:
        baseline = layout.artifact_path(self.ws, "raw_baseline", name="minutes-copy.md")
        baseline.parent.mkdir(parents=True, exist_ok=True)
        baseline.write_text(self.copy.read_text(encoding="utf-8"), encoding="utf-8")
        result = index_context_folders(self.project_id)
        duplicate = context_artifact_id(self.project_id, baseline)
        self.assertIn(duplicate, result.get("duplicates", []))
        self.assertNotIn(duplicate, result["indexed"])
        broker = ContextBroker(self.project_id)
        self.assertEqual(self._artifacts_for(broker, baseline), [])
        self.assertEqual(self._top5_duplicates(broker), [])


    def _baseline_copy(self) -> Path:
        baseline = layout.artifact_path(self.ws, "raw_baseline", name="minutes-copy.md")
        baseline.parent.mkdir(parents=True, exist_ok=True)
        baseline.write_text(self.copy.read_text(encoding="utf-8"), encoding="utf-8")
        return baseline

    def _served_from(self, path: Path) -> bool:
        hits = ContextBroker(self.project_id).retrieve("purchase approval threshold pelicanquill", "kb", limit=5)
        return any(Path(hit["source_path"]).resolve() == path.resolve() for hit in hits)

    def test_copy_of_a_retired_source_is_still_indexed(self) -> None:
        _run(["sources", self.project_id, "--id", self.source_id, "--retire", "--reason", "loaded by mistake"])
        baseline = self._baseline_copy()
        result = index_context_folders(self.project_id)
        duplicate = context_artifact_id(self.project_id, baseline)
        self.assertNotIn(duplicate, result["duplicates"])
        self.assertEqual(self._artifacts_for(ContextBroker(self.project_id), baseline), [duplicate])
        self.assertTrue(self._served_from(baseline))

    def test_copy_of_a_deleted_file_is_still_indexed(self) -> None:
        baseline = self._baseline_copy()
        self.copy.unlink()  # the node's row is now a ghost: its file is gone
        result = index_context_folders(self.project_id)
        duplicate = context_artifact_id(self.project_id, baseline)
        self.assertNotIn(duplicate, result["duplicates"])
        self.assertTrue(self._served_from(baseline))


class EventTimeTests(BrokerCase):
    """KB-08: the timeline follows when content entered the workspace."""

    project_id = "EVT"

    def setUp(self) -> None:
        super().setUp()
        (self.temp / "raw.md").write_text("# Portal\n\nWe need a purchasing portal for the buyers.\n", encoding="utf-8")
        (self.temp / "alpha.md").write_text("# Alpha note\n\n- The alpha decision about suppliers.\n", encoding="utf-8")
        (self.temp / "beta.md").write_text("# Beta note\n\n- The beta decision about invoices.\n", encoding="utf-8")
        _run(["init", self.project_id, "--brief-version", "1"])
        _run(["ingest", self.project_id, "--source", str(self.temp / "raw.md")])
        self.alpha_id = _run(["sync", self.project_id, "--source", str(self.temp / "alpha.md"), "--kind", "answers"])["source_id"]
        self.beta_id = _run(["sync", self.project_id, "--source", str(self.temp / "beta.md"), "--kind", "answers"])["source_id"]
        self.ws = workspace_path(self.project_id)
        self.manifest_path = layout.artifact_path(self.ws, "source_manifest")

    def _set_registered(self, dates: dict[str, str]) -> None:
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        for row in manifest["registry"]:
            if row["id"] in dates:
                row["registered_at"] = dates[row["id"]]
        self.manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    def _change_order(self) -> list[str]:
        events = ContextBroker(self.project_id).build_change_timeline(artifact_type="change")["events"]
        titles = [event["title"] for event in events]
        return [name for title in titles for name in ("alpha", "beta") if name in title.lower()]

    def _node_ids(self) -> dict[str, str]:
        broker = ContextBroker(self.project_id)
        return {
            name: a["artifact_id"]
            for a in broker.data["artifacts"]
            if a["artifact_type"] == "change"
            for name in ("alpha", "beta")
            if name in a["source_path"].lower()
        }

    def test_artifacts_carry_event_at_from_the_registry(self) -> None:
        broker = ContextBroker(self.project_id)
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        registered = {row["id"]: row["registered_at"] for row in manifest["registry"]}
        change = [a for a in broker.data["artifacts"] if a["artifact_type"] == "change"]
        self.assertEqual(len(change), 2)
        for artifact in change:
            self.assertTrue(artifact.get("event_at"), artifact)
            self.assertEqual(artifact["valid_from"], artifact["event_at"])
        chunk = next(c for c in broker.data["chunks"] if "alpha" in c["source_path"].lower())
        # /sync indexes its copy while it registers the row: the same moment, within seconds.
        from datetime import datetime

        gap = abs(datetime.fromisoformat(chunk["event_at"]) - datetime.fromisoformat(registered[self.alpha_id]))
        self.assertLessEqual(gap.total_seconds(), 5)

    def test_reindexing_an_unchanged_artifact_keeps_its_place(self) -> None:
        self.assertEqual(self._change_order(), ["beta", "alpha"])
        before = {a["artifact_id"]: (a["source_hash"], a["event_at"], a["index_seq"], a["valid_from"])
                  for a in ContextBroker(self.project_id).data["artifacts"]}
        alpha_id = self._node_ids()["alpha"]
        broker = ContextBroker(self.project_id)
        path = Path(next(a["source_path"] for a in broker.data["artifacts"] if a["artifact_id"] == alpha_id))
        broker.index_artifact(alpha_id, "change", path, path.read_text(encoding="utf-8"), trace_ids=[alpha_id],
                              client_source=True)
        self.assertEqual(self._change_order(), ["beta", "alpha"])
        reindex_workspace(self.project_id, full=True)
        self.assertEqual(self._change_order(), ["beta", "alpha"])
        after = {a["artifact_id"]: (a["source_hash"], a["event_at"], a["index_seq"], a["valid_from"])
                 for a in ContextBroker(self.project_id).data["artifacts"]}
        unchanged = [i for i, values in before.items() if i in after and after[i][0] == values[0]]
        self.assertIn(alpha_id, unchanged)
        for artifact_id in unchanged:  # a file Sentinel rewrote meanwhile (a log) is new content
            self.assertEqual(after[artifact_id], before[artifact_id], artifact_id)

    def test_full_reindex_from_scratch_orders_by_registry_dates(self) -> None:
        # alpha entered later than beta, although its node is older (indexed first).
        self._set_registered({self.alpha_id: "2026-11-20T00:00:00+00:00", self.beta_id: "2026-11-10T00:00:00+00:00"})
        (layout.artifact_path(self.ws, "memory_json")).unlink()
        reindex_workspace(self.project_id, full=True)
        self.assertEqual(self._change_order(), ["alpha", "beta"])
        broker = ContextBroker(self.project_id)
        alpha = next(a for a in broker.data["artifacts"] if a["artifact_id"] == self._node_ids()["alpha"])
        self.assertEqual(alpha["event_at"], "2026-11-20T00:00:00+00:00")
        self.assertEqual(alpha["valid_from"], "2026-11-20T00:00:00+00:00")
        recent = broker.retrieve("decision note", "kb", limit=5, order="recency", artifact_type="change")
        self.assertEqual([("alpha" in r["source_path"].lower()) for r in recent][:2], [True, False])


if __name__ == "__main__":
    unittest.main()
