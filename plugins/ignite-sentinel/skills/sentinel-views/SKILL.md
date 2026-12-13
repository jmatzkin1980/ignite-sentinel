---
name: sentinel-views
description: "Use when generating, opening, presenting, or interpreting Ignite Sentinel views: the read-only workspace dashboard (/dashboard) and the per-artifact HTML views (/view for gaps, brief, PRD, specs, backlog), with themes, reader edition and local notes; when the user asks for project or portfolio status, pending work, workspace health, 'show me the dashboard' or 'open the PRD view' without naming an exact CLI command. Not for changing artifacts: views are read-only, corrections go through /sync or /resolve-gaps."
---

# Sentinel Views

Use this skill when the user wants a read-only portfolio view across Ignite Sentinel workspaces, especially in natural language:

- "Mostrame el estado de los proyectos."
- "What is pending across workspaces?"
- "Open the Sentinel dashboard."
- "Which workspaces need attention?"

## Workflow

1. Run from the repository root:

```powershell
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /dashboard
```

2. If the user explicitly asks to open it and the local environment allows browser/file opening, run:

```powershell
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /dashboard --open
```

   To use a theme other than the built-in `neutral`, add `--theme NAME_OR_PATH` (a local theme JSON path; brand themes never live in the repo).
3. Present the result in plain language: generated path, workspace count, workspaces scanned, theme, source cut-off date, and the fact that `dashboard.html` is a local rebuildable snapshot ignored by git.
4. Summarize what needs attention: blocking gaps, DIRTY health, stale backlog/domain context warnings, stories not ready, and the recommended next command shown by the dashboard model.

## Artifact views (/view)

When the user wants one artifact as a navigable page instead of the portfolio:

```powershell
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /view PROJECT_ID --artifact prd            # gaps | brief | prd | specs | backlog | readiness | diagrams
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /view PROJECT_ID --artifact prd --theme NAME_OR_PATH
```

Also `release-guide`, `prototype`, `prototype-trace` and `prototype-manual`.

- Report the generated path, theme and source cut-off.
- Inline provenance is hidden by default (reader edition). Tell the user about the **Show provenance** toggle when they need citations.
- Local notes survive rebuilds. The page warns when the source changed and marks orphaned notes without deleting them.
- Feedback leaves only through the page's Markdown export, routed to `/resolve-gaps` or `/sync`.
- `--artifact readiness` answers "what is missing, and from whom?". Report the workspace verdict and the requests that block `start` first. Then report who has to answer each request: an unassigned recipient means no stakeholder is registered for that lens, so suggest `/stakeholders`. The page's local marks never change the governed verdict.
- `--artifact diagrams` draws the to-be diagrams of the v2 brief: states (§3.4), sequence (§3.3), architecture (§5.1 and §5.6, with a compared As-Is) and the series waves.
  - **Report:** the cards drawn, pending and without notation, and each card's "what is still to define".
  - **Nothing is inferred.** A dashed card is pending, with its GAP. A card "without diagrammable notation" says how to write that section (`A → B: label`, `Component (new)` or a table with named columns). Route that to the BA; never invent the diagram.
  - **Rendering** is offline with the vendored mermaid. If the page says "not rendered", the code is still there: report the reason (minimal `.pyz`, hash mismatch) and suggest `/doctor`.

## Rules

- The dashboard is read-only. Do not mutate workspace files from this skill.
- The source of truth remains `workspaces/[CLIENT]/projects/[PROJECT_ID]/`; `dashboard.html` is presentation only.
- Do not commit `dashboard.html`. It can embed local workspace markdown and is intentionally git-ignored.
- Keep operation local-first: no remote rendering, no external services, no remote embeddings, and no network calls.
- Do not run follow-up lifecycle commands just because the dashboard recommends them. Ask or confirm when the next command would mutate project artifacts.
- If the user wants implementation details for extending the dashboard, read `references/section-registry.md` before editing runtime.

## Interpretation Hints

- `CLEAN` plus mature/spec/backlog-ready signals means the workspace is structurally ready for the next governed step, not automatically approved by a human.
- `DIRTY`, blocking gaps, stale domain context, missing DoR/DoD evidence, or `[PENDING INPUT]` should be reported as pending decisions or evidence, not as failures of the framework.
- For a single workspace question, use the dashboard only when a portfolio-style visual helps; otherwise route exact lifecycle commands through `sentinel-command-router`.

## Adaptive Decision Ladder (coaching posture)

When the BA asks "where do I start?" across the portfolio, present the workspaces as numbered rungs by what they need — *pick this when…* plus the *why* — not a single "do this next". The dashboard is read-only, so every rung routes to a governed command the BA runs deliberately. (Posture: the Adaptive Decision Ladder, Peters.)

1. **Unblock a `DIRTY` workspace first** — pick this when any workspace shows DIRTY health or blocking gaps. Route through `sentinel-health` / `sentinel-gap-response`. Why: downstream handoff from a dirty workspace is untrustworthy, so it caps the value of everything after it.
2. **Feed a `[PENDING INPUT]` / stale-context workspace** — pick this when a workspace is waiting on client answers or stale domain context. Why: it is idle on missing input, so unblocking it is cheap and moves it without generation work.
3. **Advance a spec/backlog-ready workspace** — pick this when a workspace is `CLEAN` and mature. Route the exact lifecycle command via `sentinel-command-router`. Why: it is ready for the next governed step, and progress here is pure forward motion.
4. **Confirm readiness with a human** — pick this when a workspace looks structurally complete. Why: `CLEAN` plus ready signals means structurally ready, not human-approved — the sign-off is a person's call, not the dashboard's.

Recommend where to start and why; do not run a mutating command just because the dashboard surfaced it.

## A Change's Brief or Gaps

`/view PROJECT_ID --artifact brief --change CHG-001` (or `--artifact gaps`) writes `4_changes/CHG-001/3_deliverables/views/CHG-001-brief.html` from the change's own files; any artifact outside this list is refused with `--change`. A workspace that only has changes refuses `/view` without it. Compile the change's brief first (`/brief --change`). After `/split --change --confirm`, `--artifact release-guide` writes `CHG-001-release-guide.html` from `4_changes/CHG-001/3_deliverables/releases/release-guide.md` (the series of the change in its own language; it needs no project brief). The change also has its technical views: `--artifact diagrams` writes `CHG-001-diagrams.html` (the to-be diagrams with the as-is; a component's status comes only from the `Name (new|extends|unchanged|retired)` notation of the deliverable's section 5.1, and a system the harvests registered without that notation reads `sin dato registrado`, never a guessed status; it needs no project brief), and `--artifact prototype`, `prototype-manual` or `prototype-trace` shows what `/prototype --change CHG-001` wrote under `4_changes/CHG-001/2_work/prototype/`. To send it outside, use `/export --artifact brief --change CHG-001` (`--artifact gaps --format interview` for the questions); a draft carries a banner and `--final` refuses while blocking marks remain.

## The consolidated final against the working export (IMP-414)

`/export --artifact brief --change CHG-001` (and `/view`) without `--final` is the **working** brief: the request, the EARS rows and the closed decisions, as before. With `--final` the brief is the **consolidated** one: the decisions applied with their GAP reference, the requirements as the literal text of the request (no `REQ-EARS-` rows), what was discarded only under 6.2 "No entra", and the annex `A.decisions` ("Registro de decisiones"). `--final` is refused while an element is pending to consolidate (`/extract --consolidate`, `--confirm-replacement` or `--keep-text`, see sentinel-project-brief); name the elements the message lists. Do not hand the working export to someone as the final one.

## Review views of a change (IMP-412)

To review a change with the client, Design or Technology, there are two artifacts that exist only with `--change CHG-NNN` (without it the command exits 3):

```powershell
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /export PROJECT_ID --artifact borde --change CHG-001
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /export PROJECT_ID --artifact decisiones --change CHG-001
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /view PROJECT_ID --artifact decisiones --change CHG-001   # also borde
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /export PROJECT_ID --artifact gaps --format faq --change CHG-001   # or interview
```

- `borde`: the border explained surface by surface (what it is, where it comes from, open doubts), to confirm it with someone who did not write it.
- `decisiones`: the closed decisions by domain, with the chosen option and who decided. A decision confirmed by delegation says so (`confirmado por delegación del BA`). The assumptions are a separate section (`Supuestos (no son decisiones: a validar)`): never present one as decided.
- `faq` and `interview` take the questions of the change; `borde` and `decisiones` take no `--format`.
- The files are `4_changes/CHG-001/3_deliverables/exports/borde.md`, `4_changes/CHG-001/3_deliverables/exports/decisiones.md` and `4_changes/CHG-001/3_deliverables/views/CHG-001-decisiones.html`. Report the path. They are read-only views: nothing in them closes or confirms anything.
