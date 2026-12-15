"""IMP-343: the one list of governed artifacts and the commands that own them.

A governed artifact changes only through a Sentinel command. Two guards read
this list, so they always agree:

- the deny hook (``sentinel.hooks_logic``) refuses an agent's hand Write/Edit of
  these files on Claude Code and Codex, and ``kilo.jsonc`` declares the same
  globs for Kilo Code;
- ``/health`` (``sentinel.protocols``) snapshots their checksums after each
  mutating command and flags a later hand edit (IMP-147, IMP-332).

Globs are relative to the project folder (``workspaces/<CLIENT>/projects/PROJECT_ID/``,
H29a layout). ``*`` matches one path segment, so ``3_deliverables/specs/*.md`` covers
``3_deliverables/specs/specs.md`` and not ``3_deliverables/specs/units/SPEC-U-001.md``. Raw drops, answer files and the JSON inputs
that commands read with ``--source`` or ``--analysis`` are not on the list:
the BA and the agent write those.

Stdlib only and import-free: the hook loads this on every Write/Edit.
"""

from __future__ import annotations

# (glob relative to the workspace, the commands that own the file)
GOVERNED_ARTIFACTS: tuple[tuple[str, str], ...] = (
    (
        "2_work/gaps.md",
        "`/ingest`, `/gaps` and `/resolve-gaps` (and the commands that add gaps, "
        "such as `/annotate`, `/challenge`, `/scrutinize`, `/harvest`, `/sync` and `/self-review`)",
    ),
    ("3_deliverables/brief/requirements.md", "`/ingest` and `/resolve-gaps` (and `/specs` for its retired or replaced EARS rules section)"),
    ("3_deliverables/brief/project-brief.md", "`/brief`"),
    ("3_deliverables/prd/*.md", "`/specs` (and `/compose` for the PRD)"),
    ("3_deliverables/specs/*.md", "`/specs`"),
    ("3_deliverables/backlog/*.md", "`/backlog`, `/refine-backlog` and `/story-status`"),
    # R-b: the stories and the epic of an open change live in its folder until it closes
    ("4_changes/CHG-*/3_deliverables/backlog/*.md", "`/backlog --change`, `/refine-backlog --change` and `/story-status`"),
    # rel-061 D-6: the gaps, brief, PRD and specs of a change are governed like the project's own
    ("4_changes/CHG-*/2_work/gaps.md", "`/ingest --change`, `/gaps --change` and `/resolve-gaps --change` (and the commands that add gaps to the change)"),
    ("4_changes/CHG-*/3_deliverables/brief/project-brief.md", "`/brief --change`"),
    ("4_changes/CHG-*/3_deliverables/prd/*.md", "`/specs --change`"),
    ("4_changes/CHG-*/3_deliverables/specs/*.md", "`/specs --change`"),
)

# The same artifacts in a 0.5x workspace (`workspaces/<pid>/`, flat): until the user runs `/migrate`, the deny
# hooks keep refusing a hand edit there too. `/health` reads only the v2 list (a legacy workspace runs no command).
LEGACY_GOVERNED_ARTIFACTS: tuple[tuple[str, str], ...] = (
    ("01_discovery/gaps.md", GOVERNED_ARTIFACTS[0][1]),
    ("02_requirements/requirements.md", GOVERNED_ARTIFACTS[1][1]),
    ("02_requirements/project-brief.md", GOVERNED_ARTIFACTS[2][1]),
    ("03_specs/*.md", GOVERNED_ARTIFACTS[3][1]),
    ("04_backlog/*.md", GOVERNED_ARTIFACTS[5][1]),
)

# Workspace-relative globs, in list order.
WORKSPACE_GLOBS: tuple[str, ...] = tuple(glob for glob, _ in GOVERNED_ARTIFACTS)

# Workspace folders whose human-facing artifacts must match `project_language` (the hook reminds it). Literal for the
# same reason as the globs (R2); tests/test_h29a_layout.py checks them against sentinel.core.layout.
LANGUAGE_SENSITIVE_DIRS: tuple[str, ...] = ("2_work", "3_deliverables/brief", "4_changes")
