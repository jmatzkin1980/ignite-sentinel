"""H29b R2 (R-7): one refresh of the pieces ledger and of what is derived from it.

``refresh_kb`` re-derives the ledger (``backfill.refresh_pieces``, idempotent: it writes only when the bytes change),
then, when the ledger changed (or ``force``), rebuilds the ``kb_pieces`` table (``store.sync_table``) and renders the
current pieces into ``ba_memory`` (``memory_bridge.index_pieces``). It serves ``/reindex`` and the postflight of the
commands in ``KB_REFRESH_COMMANDS``; memory is a derived index, so a failure here never fails a command.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

# The mutating commands after which a piece may have appeared or changed.
KB_REFRESH_COMMANDS = frozenset({
    "ingest", "sync", "resolve-gaps", "gaps", "harvest", "prototype", "extract", "assume", "scrutinize", "annotate",
    "challenge", "change", "sources", "cross", "brief", "specs",
})


def refresh_kb(project_id: str, broker: Any = None, *, force: bool = False, full: bool = False) -> dict[str, Any]:
    """The ledger refresh and, when it changed or ``force``, the table and the memory documents."""
    from ..core import layout
    from ..core.paths import workspace_path
    from . import backfill, memory_bridge, store

    if layout.is_legacy_workspace(workspace_path(project_id)):
        return {"skipped": "legacy workspace"}
    result = backfill.refresh_pieces(project_id)
    if not result["changed"] and not force:
        return {**result, "synced": False}
    if not result["total"] and not Path(result["path"]).exists():
        return {**result, "synced": False}  # a project with no pieces has nothing to index
    if broker is None:
        from ..memory import ContextBroker

        broker = ContextBroker(project_id)
    backend = store.sync_table(project_id)
    bridge = memory_bridge.index_pieces(project_id, broker, full=full)
    return {**result, "synced": True, "table_backend": backend, "memory": {k: len(v) for k, v in bridge.items()}}
