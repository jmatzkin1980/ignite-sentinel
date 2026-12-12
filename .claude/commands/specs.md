---
description: Generate the PRD and AI-friendly specification when maturity allows it.
argument-hint: PROJECT_ID [--release rN | --change CHG-NNN]
---

# Ignite Specs

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID` from:

```text
/specs PROJECT_ID
```

Run:

```powershell
python -m sentinel /specs PROJECT_ID
```

If maturity is blocked, report the blocker instead of forcing generation.

`--release rN` (IMP-267b) runs this command for one release of a confirmed series: the release brief `3_deliverables/releases/R<n>/project-brief.md` is the input and the outputs land under `3_deliverables/releases/R<n>/specs/`, `3_deliverables/releases/R<n>/backlog/`, `3_deliverables/releases/R<n>/tests/`, `3_deliverables/releases/R<n>/traceability/` and `.sentinel/cache/releases/rN/packs/`. The release keeps its own lifecycle; the project's state and artifacts are not touched. Without `--release` nothing changes.

`--change CHG-NNN` (IMP-388) builds spec units only from that change's `REQ-EARS` rows (ADDED, MODIFIED, REMOVED) into `4_changes/CHG-NNN/3_deliverables/specs/`. It needs the change brief (`/brief PROJECT_ID --change CHG-NNN`) and no blocking gap open; it writes `specs.md` by functionality (IMP-416: one `FUN-nn` section per functionality with eight blocks of registered data and a traceability table), the units with the line citation of their element, and `prd.md` when the final brief is exported; with a confirmed series of the change, `--change CHG-NNN --release rN` (IMP-429) derives the units one release owns into `4_changes/CHG-NNN/3_deliverables/releases/R<n>/specs/` (what an earlier closed release delivered reads as preserved behavior, never as units).
