---
description: Show the ready-to-build verdict, gap counts, gate matrix, maturity score and next step.
argument-hint: PROJECT_ID [--full] [--release rN | --change CHG-NNN]
---

# Ignite Status

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID` from:

```text
/status PROJECT_ID [--full]
```

`--release rN` (IMP-267b) runs this command for one release of a confirmed series: the release brief `3_deliverables/releases/R<n>/project-brief.md` is the input and the outputs land under `3_deliverables/releases/R<n>/specs/`, `3_deliverables/releases/R<n>/backlog/`, `3_deliverables/releases/R<n>/tests/`, `3_deliverables/releases/R<n>/traceability/` and `.sentinel/cache/releases/rN/packs/`. The release keeps its own lifecycle; the project's state and artifacts are not touched. Without `--release` nothing changes.

Run from the repository root:

```powershell
python -m sentinel /status PROJECT_ID
```

The default output is the summary: the counts-based ready-to-build `verdict` (`READY`, `READY_WITH_WARNINGS` or `NOT_READY`) with its blockers, warnings and the checks that could not run (`partial_coverage`), the gap counts, the gate matrix, the maturity score and the next step. `--full` adds the detailed maturity and development-readiness metrics.

`--change CHG-NNN` (IMP-396) reports one change instead of the project: `round`, `gap_counts`, `next_action` (its step, with the command) and the escalation `warnings` (several processes or a new or adjacent integration, new roles, a contract third parties rely on). In a workspace with changes the summary also carries `changes`, and a change-only workspace's next step is the first pending change step. The warnings are for the BA to decide; the runtime never splits a change on its own.

`last_event_id` is the last project `/resolve-gaps` or `/sync` event (`EVT-nnn`, `null` until the first one; changes, `/story-status`, `/refine-backlog` and `/implementation-feedback` do not move it); `last_change_id` was removed in 0.51.0. Events are `EVT-nnn`, also inside a change; `CHG-nnn` is only a change (opened with `/ingest --change`).

Report the verdict first and what blocks it, then the next step exactly as `next_action` gives it. Never call a workspace ready when the verdict is not `READY`, and never hide a `partial_coverage` entry.
