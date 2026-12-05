"""IMP-451 (0.50.0) final review M-1 and M-4.

M-4: views and block classification know `EVT-nnn` ids the way they know `CHG-nnn`, so a backticked event cited in an
artifact is highlighted and linked. M-1: the event prefix has one source of truth, `sentinel.ids.EVENT_PREFIX`.
"""
from __future__ import annotations

import re
import unittest

from sentinel.blocks import classify_block
from sentinel.view import CITATION_RE, V2_CITATION_RE, citation_trace_id
from tests.guide_paths import ROOT


class TestEvtCitations(unittest.TestCase):
    def test_a_backticked_event_is_a_citation(self) -> None:
        text = "The board note was answered by the second acceptance answer `EVT-004`."
        self.assertEqual(CITATION_RE.findall(text), ["`EVT-004`"])
        self.assertEqual(V2_CITATION_RE.findall(text), ["`EVT-004`"])
        self.assertEqual(citation_trace_id("`EVT-004`"), "EVT-004")

    def test_the_source_fallback_names_the_event(self) -> None:
        self.assertEqual(citation_trace_id("[Source: supplier registration answers, EVT-004]"), "EVT-004")

    def test_a_block_that_cites_an_event_is_traceability(self) -> None:
        self.assertEqual(classify_block("Supplier registration answers recorded as evt-004."), "traceability")


class TestOneEventPrefix(unittest.TestCase):
    def test_no_literal_evt_prefix_outside_ids(self) -> None:
        literal = re.compile(r"""["']EVT["']""")
        offenders = [
            path.relative_to(ROOT).as_posix()
            for path in sorted((ROOT / "sentinel").rglob("*.py"))
            if path.name != "ids.py" and literal.search(path.read_text(encoding="utf-8"))
        ]
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
