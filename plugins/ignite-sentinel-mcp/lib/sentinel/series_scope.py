"""IMP-427 (H27 inc 7c): where the release series of a project or of a change reads its brief and writes its files.

The chain of `/split` (`split`, `split_proposal`, `release_split`, `release_series`, `release_guide`) takes
the brief text, its hash, the series folder, the folder of each release brief, the gaps file and the language
from here instead of from fixed project paths. Without a change nothing moves: the paths are the project's own.
With a change the brief is pinned: the sealed final export while it is current, else the draft the change
compiles now (`render_change_deliverable(final=False)`).
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .core import layout
from .workspace import workspace_path


@dataclass(frozen=True)
class SeriesScope:
    project_id: str
    change_id: str | None
    base: Path
    brief_text: str
    brief_sha256: str
    brief_label: str
    series_dir: Path
    assessment_dir: Path
    gaps_path: Path
    language: str
    compile_report: dict | None = None  # the compile report paired with the text (a change only); None: read the project's

    def release_brief(self, rid: str) -> Path:
        return layout.artifact_path(self.base, "brief", change=self.change_id, release=rid)

    def file(self, key: str) -> Path:
        """One file of the series (`series_partition`, `series_proposal`, `series_map`...) or of its assessment."""
        return series_file(self.base, key, self.change_id)


def series_dir(base: Path, change_id: str | None = None) -> Path:
    """The folder of the series working files, without reading any brief.

    Only a folder to create or to list: the files of the series live in different places by kind, so each one is
    resolved with `series_file` and its own key."""
    return layout.artifact_path(base, "series_dir", change=change_id)


def series_file(base: Path, key: str, change_id: str | None = None) -> Path:
    """One file of the series of the project or of a change, from its own `layout` key (`series_partition`, `series_map`...)."""
    return layout.artifact_path(base, key, change=change_id)


def project_brief_label() -> str:
    return layout.rel("brief")


def _project_scope(project_id: str, base: Path) -> SeriesScope:
    from .core.text import project_language
    from .split import brief_hash

    brief_path = layout.artifact_path(base, "brief")
    found = brief_path.is_file()
    return SeriesScope(
        project_id=project_id, change_id=None, base=base,
        brief_text=brief_path.read_text(encoding="utf-8") if found else "",
        brief_sha256=brief_hash(brief_path) if found else "",
        brief_label=project_brief_label(),
        series_dir=series_dir(base),
        assessment_dir=layout.artifact_path(base, "discovery_dir"),
        gaps_path=layout.artifact_path(base, "gaps"),
        language=project_language(project_id),
    )


_SEAL_LINE = re.compile(
    r"^> \*\*(Estado|Cobertura|Pendientes diferidos|Supuestos|Confirmado por delegación|Status|Coverage|Deferred items|"
    r"Assumptions|Confirmed on behalf of the BA):\*\*")
def normalized_change_text(text: str) -> str:
    """The change text without the seal block, which carries the date: UTC midnight is not a change of the brief.

    The series' own gaps (GAP-SPLIT-*) never reach the draft the scope pins (`skip_gaps`)."""
    kept = [line for line in text.splitlines() if not _SEAL_LINE.match(line)]
    return "\n".join(kept)


def _digest(text: str) -> str:
    return hashlib.sha256(normalized_change_text(text).encode("utf-8")).hexdigest()


def _change_brief(project_id: str, change_id: str, base: Path, entry: dict) -> tuple[str, str, str, dict]:
    """(text, sha256, label, compile report): the sealed final export while it is current, else today's draft."""
    from .compilers.change_deliverable import render_change_deliverable_parts
    from .pending_marks import compile_report_for
    from .readiness_verdict import _final_export_current

    recorded = entry.get("final_export")
    if isinstance(recorded, dict) and recorded.get("path") and _final_export_current(base, change_id, entry):
        path = base / str(recorded["path"])
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            return text, _digest(text), str(recorded["path"]), compile_report_for(path) or {}
    text, report = render_change_deliverable_parts(project_id, change_id, final=False, skip_gaps=("GAP-SPLIT-",))
    return text, _digest(text), layout.rel("brief", change=change_id), report or {}


def series_scope(project_id: str, change_id: str | None = None) -> SeriesScope:
    """The scope of the series of the project, or of one change (an unknown change refuses like `get_change`).

    The hash of a change is that of its normalized text (`normalized_change_text`); the project's is `brief_hash`."""
    from .changes import change_gaps_path, resolve_scope

    base = workspace_path(project_id)
    if change_id is None:
        return _project_scope(project_id, base)
    scope = resolve_scope(project_id, change_id)  # refuses an unknown change
    text, sha, label, report = _change_brief(project_id, change_id, base, scope.entry)
    return SeriesScope(
        project_id=project_id, change_id=change_id, base=base, brief_text=text, brief_sha256=sha, brief_label=label,
        series_dir=series_dir(base, change_id),
        assessment_dir=layout.artifact_path(base, "discovery_dir", change=change_id),
        gaps_path=change_gaps_path(base, change_id),
        language=scope.language,
        compile_report=report,
    )
