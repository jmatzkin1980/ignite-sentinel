"""IMP-122 — Contextual Retrieval adapted to lenses.

A deterministic, local situational prefix (document + section + domain + iteration + RU)
is prepended to each chunk *only* for embedding and full-text indexing. The verbatim chunk
content and the read_plan anchors that the agent reads must stay unchanged.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from sentinel.cli import main
from sentinel.memory import (
    CHUNKING_VERSION,
    ContextBroker,
    build_context_prefix,
    contextualize_chunk_text,
)

ROOT = Path(__file__).parent
FIXTURE = ROOT / "fixtures" / "evals" / "support-dashboard" / "requirement.md"


class ContextPrefixUnitTests(unittest.TestCase):
    def test_chunking_version_bumped_to_v3(self) -> None:
        # Guards the intentional bump so /reindex re-chunks existing workspaces.
        self.assertEqual(CHUNKING_VERSION, "heading-table:v3")  # 0.53.0 KB-02 re-chunk

    def test_prefix_is_deterministic_and_includes_situational_metadata(self) -> None:
        kwargs = dict(
            title="requirement",
            artifact_type="requirements",
            domain="business",
            iteration=2,
            section_path="Discovery Gaps > GAP-METRIC-SOURCE - Metric Source",
            trace_ids=["REQ-001", "RU-003", "RU-001"],
        )
        first = build_context_prefix(**kwargs)
        second = build_context_prefix(**kwargs)
        self.assertEqual(first, second)
        self.assertTrue(first.startswith("["))
        self.assertIn("document: requirement", first)
        self.assertIn("type: requirements", first)
        self.assertIn("section: Discovery Gaps > GAP-METRIC-SOURCE - Metric Source", first)
        self.assertIn("domain: business", first)
        self.assertIn("iteration: 2", first)
        # RU ids are sorted and de-duplicated, drawn from trace ids.
        self.assertIn("units: RU-001, RU-003", first)

    def test_prefix_extracts_units_from_section_path(self) -> None:
        prefix = build_context_prefix(section_path="Unit RU-007 detail", trace_ids=[])
        self.assertIn("units: RU-007", prefix)

    def test_contextualize_keeps_text_when_prefix_empty(self) -> None:
        self.assertEqual(contextualize_chunk_text("", "body"), "body")
        self.assertEqual(contextualize_chunk_text("[p]", "body"), "[p]\nbody")


class ContextualIndexingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.old_cwd = Path.cwd()
        self.temp = Path(tempfile.mkdtemp())
        os.chdir(self.temp)

    def tearDown(self) -> None:
        os.chdir(self.old_cwd)
        shutil.rmtree(self.temp, ignore_errors=True)

    def _ingest(self, project_id: str = "CTX") -> ContextBroker:
        self.assertEqual(main(["init", project_id, "--brief-version", "1"]), 0)
        self.assertEqual(main(["ingest", project_id, "--source", str(FIXTURE)]), 0)
        return ContextBroker(project_id)

    def test_chunk_carries_context_text_separate_from_cited_content(self) -> None:
        broker = self._ingest()
        chunks = broker.data["chunks"]
        self.assertTrue(chunks)
        for chunk in chunks:
            self.assertIn("context_text", chunk)
            self.assertTrue(chunk["context_text"].startswith("["))
            self.assertIn("document:", chunk["context_text"])
            # The verbatim content is unchanged: prefix lives only in context_text.
            self.assertEqual(chunk["text"], chunk["content"])
            self.assertNotIn("document:", chunk["text"])
            self.assertTrue(chunk["context_text"].endswith(chunk["text"]))
            self.assertTrue(chunk.get("embedding"))

    def test_retrieve_returns_verbatim_chunk_without_leaking_prefix(self) -> None:
        broker = self._ingest()
        results = broker.retrieve("success metric and target users of the dashboard", "specs")
        self.assertTrue(results)
        for row in results:
            self.assertNotIn("context_text", row)
            self.assertNotIn("embedding", row)
            self.assertFalse(row["text"].startswith("[document:"))
            self.assertNotIn("[document:", row["text"])
            self.assertIn("read_plan", row)
            self.assertEqual(row["read_plan"]["section_path"], row.get("section_path", ""))

    def test_reindex_detects_chunking_version_change(self) -> None:
        broker = self._ingest()
        artifact = broker.data["artifacts"][0]
        artifact_id = artifact["artifact_id"]
        source_hash = artifact["source_hash"]
        # Current index matches the active chunking version.
        self.assertTrue(broker.artifact_is_current(artifact_id, source_hash))
        # An index produced by the previous chunking version is considered stale,
        # so incremental /reindex will re-chunk it.
        artifact["chunking_version"] = "heading-table:v1"
        self.assertFalse(broker.artifact_is_current(artifact_id, source_hash))


class PathTextIsNotLexicalEvidence(unittest.TestCase):
    """R24 (H29a): a path a chunk cites is not evidence, so the lexical score never moves with the workspace path."""

    def test_the_two_layouts_score_the_same_chunk_the_same(self) -> None:
        from sentinel.memory import cosine, lexical_text, text_vector, tokenize

        query = "users personas actors goals claims"
        legacy = "# Maturity - CLAIMS\n\n- Project brief: `workspaces/CLAIMS/02_requirements/project-brief.md`"
        v2 = "# Maturity - CLAIMS\n\n- Project brief: `workspaces/_own/projects/CLAIMS/3_deliverables/brief/project-brief.md`"
        self.assertEqual(tokenize(lexical_text(legacy)), tokenize(lexical_text(v2)))
        self.assertEqual(cosine(text_vector(query), text_vector(lexical_text(legacy))),
                         cosine(text_vector(query), text_vector(lexical_text(v2))))
        self.assertEqual(lexical_text(r"see C:\\work\\x.md and 1_sources/request/a.md now").split(), ["see", "and", "now"])
        self.assertEqual(lexical_text("no path here: users and goals."), "no path here: users and goals.")

    def test_content_words_joined_by_a_slash_are_not_paths(self) -> None:
        """Rereview R24: only real paths go (an extension, a workspace/layout prefix, a drive, UNC or URL)."""
        from sentinel.memory import lexical_text, tokenize

        for text in ("crear/editar/eliminar pedidos", "Admin/Supervisor", "and/or", "Usuario/a", "TCP/IP", "24/7",
                     "10/12/2026"):
            self.assertEqual(tokenize(lexical_text(text)), tokenize(text), text)
        for text in ("workspaces/_own/projects/P/3_deliverables/brief/project-brief.md", "3_deliverables/specs",
                     "00_raw/09_request/pedido.md", ".sentinel/state/graph.json", "docs/notes.md",
                     "C:/work/x", "\\\\server\\share\\file", "https://example.org/a/b"):
            self.assertEqual(tokenize(lexical_text(text)), [], text)


if __name__ == "__main__":
    unittest.main()
