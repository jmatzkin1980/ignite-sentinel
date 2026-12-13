#!/usr/bin/env python3
"""Claude Code PreToolUse hook (IMP-179): deny hand Write/Edit of governed artifacts.

Deterministic, stdlib-only, <100ms. Reads the PreToolUse JSON on stdin, and if a
mutating tool targets a governed Ignite Sentinel artifact (gaps.md,
requirements.md, project-brief.md, the specs and backlog Markdown: the list in
sentinel.governed_artifacts, IMP-343) it denies the tool call and names the
owning command. This is tier 1 of the defense stack: it works in any Claude Code version
(command hook, no Agent-hook support required), complementing the deep, opt-in
`ignite-verifier` (tier 3, PostToolUse). The decision logic is shared with the
Codex hook and the Kilo `permission.edit` deny rules via sentinel.hooks_logic.

Wire it (versioned default policy) in .claude/settings.json under
PreToolUse -> matcher "Write|Edit".

Fails CLOSED (H29a): when the shared logic cannot be loaded or raises, or the input
cannot be read, a mutating tool aimed at a workspace file is denied with a clear
error instead of being let through unchecked. Reads and writes outside
``workspaces/`` are never governed and stay allowed.
"""
from __future__ import annotations

import json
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


def _load_logic():
    """``sentinel.hooks_logic``, or the error text when it cannot be imported."""
    # Clone: <repo>/.claude/hooks/<this>, runtime at <repo>/sentinel.
    # Claude Code plugin (IMP-279): <plugin>/hooks/<this>, runtime at <plugin>/lib/sentinel.
    here = Path(__file__).resolve()
    for candidate in (here.parents[1] / "lib", here.parents[2]):
        if (candidate / "sentinel").is_dir():
            if str(candidate) not in sys.path:
                sys.path.insert(0, str(candidate))
            break
    try:
        from sentinel import hooks_logic
    except Exception as exc:  # any breakage: the caller fails closed
        return None, f"{type(exc).__name__}: {exc}"
    return hooks_logic, ""


def under_workspaces(path: str) -> bool:
    normalized = path.replace("\\", "/")
    return "/workspaces/" in normalized or normalized.startswith("workspaces/")


def fallback_reason(tool_name: str, path: str, error: str) -> str | None:
    """Fail closed: deny a mutating tool aimed at a workspace file when the guard cannot decide."""
    if tool_name.strip().lower() in MUTATING_TOOLS and under_workspaces(path):
        return GUARD_UNAVAILABLE.format(error=error)
    return None


def _deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("the hook input is not a JSON object")
    except (ValueError, OSError) as exc:
        _deny(GUARD_UNAVAILABLE.format(error=f"unreadable hook input: {exc}"))
        return 0

    tool_name = str(payload.get("tool_name", ""))
    tool_input = payload.get("tool_input") or {}
    path = ""
    if isinstance(tool_input, dict):
        path = str(tool_input.get("file_path") or tool_input.get("path") or "")

    logic, error = _load_logic()
    if logic is None:
        reason = fallback_reason(tool_name, path, error)
    else:
        try:
            reason = logic.governed_artifact_deny_reason(tool_name, path)
        except Exception as exc:
            reason = fallback_reason(tool_name, path, f"{type(exc).__name__}: {exc}")
    if reason:
        _deny(reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
