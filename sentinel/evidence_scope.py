"""What an evidence or grounding walk must never read as evidence (spec §3.4, rulings R31/R35/R36).

- The registered cross-reads (`2_work/crosses/`) and their report (`2_work/crosses.md`), of the project and of each
  change: a cross-read is a Sentinel reading, not evidence, and the report renders the agent's claim text.
- The gap registers (`2_work/gaps.md`, project and change): a gap is a question, never evidence (a GAP-CON question
  quotes the cross claim it came from).

The walks that use it: `/compose` and `/refine-backlog` evidence, the decisions grounding and the assumptions grounding.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .core import layout


@dataclass(frozen=True)
class NonEvidence:
    folders: tuple[Path, ...]
    files: frozenset[Path]

    def covers(self, path: Path) -> bool:
        return path in self.files or any(folder in path.parents for folder in self.folders)


def non_evidence(base: Path) -> NonEvidence:
    from .change_requirements import known_change_ids
    from .crosses import reading_dirs

    changes = known_change_ids(base)
    files = {layout.artifact_path(base, "crosses_report"), layout.artifact_path(base, "gaps")}
    for change_id in changes:
        files |= {layout.artifact_path(base, "crosses_report_change", change=change_id),
                  layout.artifact_path(base, "gaps", change=change_id)}
    return NonEvidence(tuple(reading_dirs(base)), frozenset(files))
