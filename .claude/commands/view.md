---
description: Generate a local read-only HTML view for one Sentinel artifact.
argument-hint: PROJECT_ID --artifact backlog|brief|gaps|prd|readiness|release-guide|prototype|prototype-trace|prototype-manual|diagrams|specs|borde|decisiones [OPTIONS] [--release rN] [--change CHG-NNN]
---

# Ignite View

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID`, `--artifact`, and optional `--open` / `--theme` from:

```text
/view PROJECT_ID --artifact prd
/view PROJECT_ID --artifact brief --open
```

Allowed artifacts: `gaps`, `brief`, `prd`, `specs`, `backlog`, and `readiness, release-guide, prototype, prototype-trace, prototype-manual, diagrams`. `readiness` is not a Markdown artifact: it shows what is missing per item (workspace, stories, SLICE-PLAN waves) and from whom, with the ready-to-build verdict of `/status`.

`diagrams` (IMP-273) is not a Markdown artifact either: it draws the to-be diagrams of the v2 brief (states §3.4, sequence §3.3, architecture §5.1/§5.6, the series waves) as Mermaid, only from structured lines (`A → B: label`, `Component (new)`, tables with named columns). A pending section is dashed with its GAP. It renders offline with the vendored mermaid; without it, each card shows its code, not rendered.

`--release rN` (IMP-267b) runs this command for one release of a confirmed series: the release brief `3_deliverables/releases/R<n>/project-brief.md` is the input and the outputs land under `3_deliverables/releases/R<n>/specs/`, `3_deliverables/releases/R<n>/backlog/`, `3_deliverables/releases/R<n>/tests/`, `3_deliverables/releases/R<n>/traceability/` and `.sentinel/cache/releases/rN/packs/`. The release keeps its own lifecycle; the project's state and artifacts are not touched. Without `--release` nothing changes.

`--change CHG-NNN` (IMP-386) views the brief or the gaps of one change, from its own files, into `4_changes/CHG-NNN/3_deliverables/views/CHG-NNN-<artifact>.html`; `--artifact release-guide` (H27 inc 7c) shows the series guide of the change (`CHG-NNN-release-guide.html`, after `/split --change --confirm`); `--artifact diagrams|prototype|prototype-manual|prototype-trace` (H27 inc 7a) is viewed too: `CHG-NNN-diagrams.html` draws the to-be diagrams of the change with its as-is (a component's status comes only from the `Name (new|extends|unchanged|retired)` notation of the deliverable's section 5.1; a system the harvests registered without it reads `sin dato registrado`), and the three prototype views show what `/prototype --change` wrote; other artifacts are refused. A workspace that only has changes refuses a view without it.

Run from the repository root:

```powershell
python -m sentinel /view PROJECT_ID --artifact ARTIFACT
python -m sentinel /view PROJECT_ID --artifact ARTIFACT --open
python -m sentinel /view PROJECT_ID --artifact ARTIFACT --theme neutral
```

`--theme` takes a built-in theme name or the path to a local theme JSON; without it the workspace config `theme:` applies, else `neutral`.

The runtime reads the Markdown source of truth, traceability graph, and workspace state, then writes a self-contained read-only HTML snapshot under `3_deliverables/views/` (a change's under `4_changes/CHG-NNN/3_deliverables/views/`). It never mutates the source artifact. The output is reproducible (source cut-off and sha256 instead of a build time), and inline provenance is hidden behind a reader toggle. Summarize the generated path, source path, theme, cut-off, section count, pending markers, citations, and trace-node count.

`--artifact borde|decisiones --change CHG-NNN` (IMP-412) renders the review view of the change (the border explained, the decisions) as `4_changes/CHG-NNN/3_deliverables/views/CHG-NNN-<artifact>.html`; without `--change` they are refused.
