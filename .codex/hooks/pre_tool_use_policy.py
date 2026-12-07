"""Optional Ignite Sentinel pre-tool guardrail (Codex surface).

Thin shim over ``sentinel.hooks_logic``. Two responsibilities:
- IMP-179: BLOCK a hand Write/Edit to a governed artifact (project-brief.md,
  the specs and backlog Markdown) — the deterministic policy that mirrors the
  Claude PreToolUse deny and the Kilo ``permission.edit`` deny rules, so every surface
  enforces invariant #1 (mutate only via the owning CLI command). It blocks only
  illegitimate hand-edits; legitimate mutation flows through the CLI.
- IMP-172: otherwise SIGNAL a non-blocking local-first reminder.

Fails CLOSED (H29a): if the shared logic cannot be imported or raises, a mutating tool
aimed at a workspace file is blocked with a clear error; anything else is allowed.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Vendored copy of sentinel.hooks_logic._MUTATING_TOOLS (tests keep the two equal): the fallback must not import anything.
MUTATING_TOOLS = frozenset({
    "write", "edit", "multiedit", "notebookedit", "apply_patch", "applypatch", "str_replace", "str_replace_editor",
    "write_file", "edit_file", "create_file", "write_to_file", "apply_diff", "insert_content", "search_and_replace",
})
GUARD_UNAVAILABLE = (
    "The Ignite Sentinel governed-artifact guard is unavailable ({error}), so this write to a workspace file is "
    "refused instead of being let through unchecked. Restore the Sentinel runtime (sentinel/hooks_logic.py and "
    "sentinel/governed_artifacts.py), or change the artifact through its owning Sentinel command."
)


def pre_tool_use(tool_name: str, args: dict, context: dict | None = None) -> dict:
    logic, error = _load_logic()
    if logic is not None:
        try:
            return logic.pre_tool_use_decision(tool_name, args, context)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
    path = str(args.get("path", "") or "") if isinstance(args, dict) else ""
    normalized = path.replace("\\", "/")
    in_workspace = "/workspaces/" in normalized or normalized.startswith("workspaces/")
    if str(tool_name or "").strip().lower() in MUTATING_TOOLS and in_workspace:
        return {"decision": "block", "reason": GUARD_UNAVAILABLE.format(error=error)}
    return {"decision": "allow", "reason": f"Sentinel guardrail unavailable ({error}); not a workspace write."}


def _load_logic():
    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    try:
        from sentinel import hooks_logic
    except Exception as exc:  # any breakage: the caller fails closed
        return None, f"{type(exc).__name__}: {exc}"
    return hooks_logic, ""
