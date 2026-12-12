---
description: Update governed backlog story lifecycle status and owner.
argument-hint: PROJECT_ID --story US-NNN --set STATE [OPTIONS] [--release rN]
---

# Ignite Story Status

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID`, `--story US-NNN`, `--set STATE`, optional `--owner NAME`, and optional local `--evidence PATH` from:

```text
/story-status PROJECT_ID --story US-001 --set Done --owner "Team A" --evidence evidence.md
```

Allowed states: `Draft`, `Ready`, `In Progress`, `In Review`, `Done`, `Blocked`, `Stale`. The runtime validates legal transitions, evaluates DoR/DoD gates, updates `state.json`, updates the story frontmatter/checklists, records traceability, and writes the command protocol log. Setting a story `Ready` freezes current acceptance criteria in `state.json#acceptance_criteria_freezes`; later `/backlog` runs write `3_deliverables/backlog/acceptance_criteria_deltas.md` when regenerated criteria diverge. A story's own progress never marks other stories `Stale`; only a `/sync` that touches a story's spec unit, or implementation feedback with `mark_stale`, does. The command indexes the change it records, so `/health` stays `CLEAN`. `backlog_gate.strict` is opt-in; default mode warns about missing DoR/DoD items without blocking. Use `--evidence` to attach traced downstream acceptance evidence before `Done`. Do not edit `US-NNN.md` or `state.json` by hand.

`--release rN` (IMP-267b) runs this command for one release of a confirmed series: the release brief `3_deliverables/releases/R<n>/project-brief.md` is the input and the outputs land under `3_deliverables/releases/R<n>/specs/`, `3_deliverables/releases/R<n>/backlog/`, `3_deliverables/releases/R<n>/tests/`, `3_deliverables/releases/R<n>/traceability/` and `.sentinel/cache/releases/rN/packs/`. The release keeps its own lifecycle; the project's state and artifacts are not touched. Without `--release` nothing changes.

Run from the repository root:

```powershell
python -m sentinel /story-status PROJECT_ID --story US-NNN --set STATE --owner "NAME" [--evidence PATH]
```

Summarize the previous status, new status, owner, DoR/DoD warnings, evidence path when present, story path, and event ID (`event_id`, `EVT-nnn`; an acceptance-criteria delta is an `EVT-nnn` event too since 0.50.0, and `CHG-nnn` is only a change).
