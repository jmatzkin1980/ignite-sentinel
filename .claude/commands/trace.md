---
description: Generate or refresh the Ignite traceability matrix and graph.
argument-hint: PROJECT_ID [--reviewed EVT-NNN [--reason TEXT]] [--release rN]
---

# Ignite Trace

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID`, and optional `--reviewed EVT-NNN` with `--reason TEXT`, from:

```text
/trace PROJECT_ID
/trace PROJECT_ID --reviewed EVT-005 --reason "Export cut checked with the Product Owner; stories unaffected."
```

Run:

```powershell
python -m sentinel /trace PROJECT_ID
```

Summarize graph and matrix locations.

`--reviewed EVT-NNN` records the BA review of the semantic change `/health` names ("Semantic change may invalidate downstream trace links for EVT-NNN"): the flagged trace links are marked reviewed and the finding clears. Use it only after reading the targets, when nothing downstream has to change; otherwise regenerate (`/brief`, `/specs`, `/backlog`), which clears it too. Report the event id, the links marked reviewed and the health verdict. Events are `EVT-nnn`, also inside a change; `CHG-nnn` is only a change (opened with `/ingest --change`). Workspaces from before 0.50.0 keep the `CHG` ids earlier versions gave to events and stay VALID; the next change never reuses a number: a finding that names such an old `CHG-nnn` is reviewed with `--reviewed CHG-nnn`.

`--release rN` (IMP-267b) runs this command for one release of a confirmed series: the release brief `3_deliverables/releases/R<n>/project-brief.md` is the input and the outputs land under `3_deliverables/releases/R<n>/specs/`, `3_deliverables/releases/R<n>/backlog/`, `3_deliverables/releases/R<n>/tests/`, `3_deliverables/releases/R<n>/traceability/` and `.sentinel/cache/releases/rN/packs/`. The release keeps its own lifecycle; the project's state and artifacts are not touched. Without `--release` nothing changes.
