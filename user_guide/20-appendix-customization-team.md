# Appendix: customization and team

## Versioning your workspaces in git

This page explains how to keep a Sentinel project under version control: what is worth committing, what is left out on purpose, and two simple ways to set it up so that client data never reaches a public copy of the framework. Read it if you want a history of every artifact, or if several people share one project.

You do not need git to use Sentinel. Git adds a history you can review and a way to share the workspace. Terms: a *repository* is a folder tracked by git; a *commit* is a saved snapshot; a *branch* is a named line of commits.

## What lives where

<!-- Diagram source: user_guide/images/repo-layout.mmd (re-render with tools/render_doc_diagrams.py) -->
![Raw files go from input/ into workspaces/ACME_PORTAL/ through /ingest, the workspace goes into your private project repository, and the framework clone never holds client data.](images/repo-layout.svg)

| Place | What | Versioned? |
|-------|------|------------|
| The framework (clone of Sentinel) | Runtime, skills, adapters, guides | Yes, in the framework repository. It must never contain client data. |
| `input/` | A staging area for raw files before `/ingest` | No: the framework ignores everything in it except empty folders |
| `workspaces/<PROJECT_ID>/` | Your project: sources, gaps, brief, specs, backlog, traceability, `state.json` | **Yours.** The framework ignores `workspaces/*` so a project is never published by accident. |

The staging folders under `input/` are only a convention: `client_requirement/`, `business_context/`, `technology_context/`, `design_context/`, `quality_context/` and `interactions/`. After `/ingest` the workspace holds the source of truth.

## What to commit and what not

Every workspace is created with its own `.gitignore`. It keeps the evidence and the matured artifacts in git, and leaves out what can be rebuilt:

| Tracked | Left out (rebuildable) |
|---------|------------------------|
| `00_raw/`, discovery files, requirements, brief, specs, backlog, quality, traceability | `memory.lancedb/` (rebuild with `/reindex PROJECT_ID`) |
| `state.json` (the durable state) | `08_context_packs/views/*.html` and the release views `08_context_packs/rN/views/*.html` (rebuild with `/view`) |
| `07_changes/` (the change history) | `08_context_packs/synthetic/` |
| Release outputs (`03_specs/rN/`, `04_backlog/rN/`, ...) | `.series_work/` (the release mirrors: a full copy of the workspace per release, raw sources included; the release commands rebuild them) |
| | `.sentinel/` (the derived state, the command log, local themes, the lock) |

A workspace created before these rules existed gets the missing lines appended to its `.gitignore` the next time `/init` or `/ingest` runs on it, or before a release command writes its mirror. Lines you added yourself are kept.

Artifact paths are stored relative to the workspace, so a workspace can be moved or cloned to another machine and gives the same results.

> [!WARNING]
> Commit only into a **private** repository, and only if your data classification allows it. Workspaces hold client material. Never commit a workspace to the public framework repository or to a fork you publish.

## Option 1: one folder inside the clone, its own repository

The simplest way to give a project its own history, with no change to the framework:

```powershell
cd workspaces/ACME_PORTAL
git init
git add .
git commit -m "ACME_PORTAL: first ingest"
git remote add origin <PRIVATE_REPO_URL>
git push -u origin main
```

The framework repository ignores `workspaces/*`, so the two histories do not mix, and you can update the framework (`git pull` in the clone) without touching your project. On another machine, clone the private repository into `workspaces/ACME_PORTAL`.

## Option 2: a project repository that contains the framework

Use this when the team wants one private repository holding the framework and the projects, for example a fork that stays private.

1. Work on a branch, not on `main`: `git switch -c project/ACME_PORTAL`.
2. Un-ignore the project by adding this line to the root `.gitignore`, below the `workspaces/*` rule:

   ```text
   !workspaces/ACME_PORTAL/
   ```
3. Commit the workspace. Its own `.gitignore` still keeps the rebuildable files out.

Do not delete the blanket `workspaces/*` rule in a copy you push publicly. Do not merge a project branch that holds client artifacts into a public `main`.

## Option 3: one private repository per client folder

With the plugin, the wheel or a `.pyz`, Sentinel runs in any folder, so the framework never sits next to your data. Make the client's folder (see [organizing folders](20-appendix-customization-team.md#organizing-folders-one-per-client-one-workspace-per-project)) a private repository:

```powershell
cd C:\clients\acme
git init
"dashboard.html" | Out-File -Encoding utf8 .gitignore
git add .
git commit -m "ACME: first projects"
git remote add origin <PRIVATE_REPO_URL>
git push -u origin main
```

Each workspace's own `.gitignore` still keeps its rebuildable files out; the root `.gitignore` only adds `dashboard.html`. Leave `input/` out too if raw files must not be versioned before `/ingest`. One repository per client keeps each client's history, access and retention apart.

## A working rhythm

1. Run a command (`/ingest`, `/resolve-gaps`, `/sync`, `/specs`, ...).
2. Check `git status`: only workspace files should change.
3. Commit with a message that names the command and the reason: `ACME_PORTAL: /resolve-gaps, client answers of 12 Nov`.
4. After pulling someone else's work, run `/health ACME_PORTAL` and, if retrieval looks stale, `/reindex ACME_PORTAL`.

**One writer at a time.** Two people running commands on the same workspace will produce conflicting `state.json` and artifacts, and Sentinel's workspace lock does not protect files on network drives or synced folders such as OneDrive or Dropbox. Share through git instead.

**Do not hand-edit** the brief, specs, backlog, `gaps.md` or `requirements.md`: in an agent the hook denies the edit, and `/health` flags one made another way. Resolve a gap through `/resolve-gaps` or `/sync`; add evidence through `/sync --source` (the first request through `/ingest`) ([Workflows](00-user-guide.md)). If a merge conflict lands in one of those files, take one side, then run the owning command again to regenerate it.

## Audit trail

Git history plus the workspace's own logs answer "who decided what and when": `01_discovery/decisions.md`, `01_discovery/gap_resolution_log.md`, `01_discovery/agent_annotation_log.md` and `07_changes/metabolism_log.md`. The [admin guide](19-appendix-security-admin.md#audit-trail) lists them. The command log in `.sentinel/` is local and not committed.

## Next

- [Secure environments](19-appendix-security-admin.md): handling client data
- [Workflows by situation](00-user-guide.md)
- [Artifact reference](14-what-each-step-produces.md)
- [Traceability and memory](17-traceability-and-memory.md)

## Themes

A theme controls how `/dashboard` and `/view` look: colours for light and dark mode, the meaning of each colour (which generates the legend on every page), typography and provenance. This page is for the person who customizes it, such as a developer or an admin applying a client palette or a corporate font. If you only read pages, you need just one thing: the `--theme` option, described in [Artifact views](06-deliver-and-follow.md) and [Dashboard](06-deliver-and-follow.md).

The repository ships exactly one theme, `neutral`. Your own themes live on your machine and never enter git.

## Choose a theme

```bash
/dashboard --theme neutral
/view ACME_PORTAL --artifact prd --theme acme
/view ACME_PORTAL --artifact prd --theme C:\path\to\acme.json
```

`--theme` takes a built-in name, a local theme name, or the path to a theme JSON.

A theme **name** is looked up in this order:

1. **Built-in names** (`neutral`) always resolve to the repository theme, in any letter case. A local theme with the same name, in any letter case (`Neutral.json`), is ignored, and a clone's `/doctor` warns about it. Names may contain only letters, digits, `-` and `_`.
2. **`/view` only:** `workspaces/<PROJECT_ID>/.sentinel/themes/<name>.json`, a theme for one workspace. The workspace `.gitignore` already excludes `.sentinel/`.
3. **`~/.ignite/themes/<name>.json`**, your personal themes. The environment variable `IGNITE_THEMES_DIR` **replaces** that folder (use an absolute path; a relative one resolves against the current directory).

`/dashboard` looks only at the personal folder (step 3), because it spans several workspaces and has no workspace folder.

**What applies when you pass nothing:**

| Command | Order |
|---|---|
| `/view` | `--theme`, then `theme:` in the workspace `sentinel.config.yaml`, then `neutral`. A configured theme that fails to load falls back to `neutral` with a warning; a bad `--theme` is an error. |
| `/dashboard` | `neutral`. It does not read the workspace config. |

The theme also colours the readiness and diagrams views. The colour legend has labels in English and Spanish.

## Create a theme

1. Copy `neutral.json`. In a clone it is `sentinel/themes/neutral.json`; in an installed package it is in the package's `sentinel/themes/` folder. Keep every key: `name`, `label`, `procedencia`, `tipografia`, `tokens.light`, `tokens.dark`, `semantica`.

   > [!NOTE]
   > Some JSON keys are in Spanish: `procedencia` (provenance), `tipografia` (typography), `semantica` (semantic roles) and `isotipo` (logo). Keep them as they are.

2. Change the token values (`#RRGGBB`) and the labels. Each role in `semantica` names the tokens it uses, and the legend is generated from it, so every colour on the page has a stated meaning.
3. Fill `procedencia`: where the palette comes from and who approved it. A theme without it still loads, but a clone's `/doctor` reports a warning.
4. Validate it. In a clone:

   ```bash
   python -m sentinel /doctor
   ```

   The **user-local themes** check covers `~/.ignite/themes` (or `IGNITE_THEMES_DIR`) and `workspaces/*/.sentinel/themes` under the root you run it on. It reports how many local themes are valid, or a `WARN` with each finding; it does not list the theme names.

   Outside a clone (the plugin, the wheel or a `.pyz`) `/doctor` runs in runtime mode and does not check themes. Test the theme by building a page with it, for example `/view ACME_PORTAL --artifact prd --theme acme`: a theme that does not validate makes the command fail with the reason.

The validator rejects a missing token, a colour that is not `#RRGGBB`, token names or font lists that could inject CSS, and any external reference (`http://`, `url(`, `//`). Themes are local-first.

### Choose it, do not extract it

Pick a theme deliberately for the audience. Do not extract colours from a prototype or a client's site at run time. A theme is reviewed data with provenance, so the same artifact always renders the same way, and nothing confidential is guessed or copied by a tool.

### Without a logo

There is no logo slot to fill: `isotipo` stays `null`, and the top bar shows the product name as text. That is deliberate.

## Embed fonts

A local theme may embed `.woff2` fonts. They become `data:` URIs inside the page, so a view still makes no network requests.

```json
"tipografia": {
  "font": "Heebo, system-ui, sans-serif",
  "font_mono": "Consolas, monospace",
  "font_license": "OFL.txt",
  "font_files": [
    { "family": "Heebo", "file": "Heebo-Regular.woff2", "weight": 400, "style": "normal" }
  ]
}
```

- **Files:** the `.woff2` files and the licence text (`OFL.txt`) sit next to the theme JSON as plain files: no sub-folders, no symlinks. A file must really be a woff2 font, and each one is limited to 1.5 MB.
- **Licence:** use fonts whose licence allows embedding. Heebo, Open Sans and Roboto are under the SIL Open Font License (OFL), and the licence file must travel with them.
- **Page size:** fonts are embedded in every page, so keep to the weights you use.

## Next

- [Artifact views](06-deliver-and-follow.md) and [Dashboard](06-deliver-and-follow.md): where the theme applies.
- [Install: choose your path](02-install.md): set up the surface you work on.

<!-- inc9b-split -->

## Concepts

### Organizing folders: one per client, one workspace per project

The folder you open in your assistant (or run Sentinel from) is the root. Every `/init` adds one project under its `workspaces/` folder. A good habit is **one root folder per client** and **one workspace per project** of that client:

```text
C:\clients\acme\               the folder you open: client ACME
├── input\                     the client's files before you load them (optional)
├── dashboard.html             /dashboard: every ACME project side by side
└── workspaces\
    ├── portal\                /init portal
    ├── mobile-app\            /init mobile-app
    └── reports\               /init reports
```

- **The project id names the project, not the client.** The folder already says who the client is, so keep the id short (`portal`, not `acme-portal-2026`).
- **`/dashboard` shows that client's projects.** It covers every workspace under the folder you run it from, so one client's projects stay together and apart from other clients'.
- **Each project is independent.** It has its own questions, brief, backlog and links. Material that serves two projects is loaded into each.
- **This works best with the Claude Code plugin or an installed package**, which run in any folder. In a copy (clone) of the Sentinel repository, the clone itself is the root, so every client would share one `workspaces/` folder and one dashboard. If you work from a clone, keep one clone per client.
- **One private repository per client folder** is the natural unit if you keep your work in git: see [Versioning your workspaces](20-appendix-customization-team.md#option-3-one-private-repository-per-client-folder).
