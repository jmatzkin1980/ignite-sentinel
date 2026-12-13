# Appendix: customization and team

**Who this is for.** Teams that share a project, and the person who customizes how Sentinel looks and where it keeps its files: a lead, an admin, or a developer applying a client palette or a corporate font. If you work alone and only read the pages, you do not need this appendix. It covers three things: keeping a workspace in git, the look of the dashboard and the views (themes), and how to lay out folders when you work for several clients.

**Tell the assistant:** "Put the COMPRAS client folder under version control in a private repository, show me what will be committed, and leave out what can be rebuilt." Or: "Build the dashboard with the corporate theme."

**What it does:** the assistant runs the git steps below in the workspace folder (it needs the private repository address from you), or runs `/dashboard --theme corp` and `/view ... --theme corp`. Nothing here changes how the commands themselves behave.

## Contents

- **Versioning your workspaces:** [Versioning your workspaces in git](#versioning-your-workspaces-in-git) · [What lives where](#what-lives-where) · [What to commit and what not](#what-to-commit-and-what-not) · [Option 1: one folder inside the clone, its own repository](#option-1-one-folder-inside-the-clone-its-own-repository) · [Option 2: a project repository that contains the framework](#option-2-a-project-repository-that-contains-the-framework) · [Option 3: one private repository per client folder](#option-3-one-private-repository-per-client-folder) · [A working rhythm](#a-working-rhythm) · [Audit trail](#audit-trail)
- **Themes:** [Themes](#themes) · [Choose a theme](#choose-a-theme) · [Create a theme](#create-a-theme) · [Embed fonts](#embed-fonts)
- **Folders:** [Folder layout for several clients](#folder-layout-for-several-clients) · [Organizing folders: one per client, one workspace per project](#organizing-folders-one-per-client-one-workspace-per-project)

## Versioning your workspaces in git

This section explains how to keep a Sentinel project under version control: what is worth committing, what is left out on purpose, and two simple ways to set it up so that client data never reaches a public copy of the framework. Read it if you want a history of every artifact, or if several people share one project.

You do not need git to use Sentinel. Git adds a history you can review and a way to share the workspace. Terms: a *repository* is a folder tracked by git; a *commit* is a saved snapshot; a *branch* is a named line of commits.

## What lives where

<!-- Diagram source: user_guide/images/repo-layout.mmd (re-render with tools/render_doc_diagrams.py) -->
![The client's files are dropped into the kind folders of a project (workspaces/<CLIENT>/projects/<PROJECT_ID>/1_sources/<kind>/), next to 2_work/, 3_deliverables/, 4_changes/ and .sentinel/ (state versioned, cache git-ignored); the client folder goes into your private repository, and the framework clone never holds client data.](images/repo-layout.svg)

| Place | What | Versioned? |
|-------|------|------------|
| The framework (clone of Sentinel) | Runtime, skills, adapters, guides | Yes, in the framework repository. It must never contain client data. |
| `workspaces/<CLIENT>/` | A client folder: `CLIENT.md`, `.sentinel/state/client.json` and its projects under `projects/` (a project created without `--client` lives in `workspaces/_own/`) | **Yours.** This is the unit a team versions. The framework ignores `workspaces/*` so a client is never published by accident. |
| `workspaces/<CLIENT>/projects/<PROJECT_ID>/` | One project: `1_sources/` (the files you give it), `2_work/`, `3_deliverables/`, `4_changes/`, `.sentinel/` | Versioned with its client folder, minus what its own `.gitignore` leaves out. |

There is no staging folder. You drop each file the client gives you straight into the kind folder of the project (`1_sources/request/`, `meetings/`, `technology/` ...): that file is the source. A file you pass from elsewhere on your disk is copied once into its kind folder. See [Where everything lives](14-what-each-step-produces.md).

## What to commit and what not

Every project is created with its own `.gitignore`, and a new client folder gets one too. The project's keeps the evidence and the matured artifacts in git, and leaves out what can be rebuilt:

| Tracked | Left out (rebuildable) |
|---------|------------------------|
| `1_sources/` (everything you gave the project) | `.sentinel/cache/` (rebuildable: the memory index, packs, release mirrors, local themes, the lock, and `originals/`, the unredacted originals of files redacted in place, which never leave your machine) |
| `2_work/` and `3_deliverables/` (gaps, decisions, brief, PRD, specs, backlog, tests, traceability, release outputs under `3_deliverables/releases/R<n>/`) | `3_deliverables/views/*.html`, and the views of a release or a change (rebuild with `/view`) |
| `4_changes/` (each change with its own sources, work and deliverables) | `3_deliverables/synthetic/`, and the synthetic data of a release or a change |
| `.sentinel/state/` (`state.json`, the source manifest, the graph, the ledgers, the command log), `sentinel.config.yaml`, `.gitignore` | |

After a clone or a pull, run `/reindex PROJECT_ID` to rebuild the memory index. Lines you added yourself to a project's `.gitignore` are kept when Sentinel adds its own.

Artifact paths are stored relative to the workspace, so a workspace can be moved or cloned to another machine and gives the same results.

> [!WARNING]
> Commit only into a **private** repository, and only if your data classification allows it. Workspaces hold client material. Never commit a workspace to the public framework repository or to a fork you publish.

## Option 1: one folder inside the clone, its own repository

The simplest way to give a client its own history, with no change to the framework. Version the client folder, not one project: it holds all of that client's projects (and `library/`, the documents they share: `/library`).

```powershell
cd workspaces/COMPRAS
git init
git add .
git commit -m "COMPRAS: first ingest of ALTA_PROV"
git remote add origin <PRIVATE_REPO_URL>
git push -u origin main
```

The framework repository ignores `workspaces/*`, so the two histories do not mix, and you can update the framework (`git pull` in the clone) without touching your projects. On another machine, clone the private repository into `workspaces/COMPRAS`. Projects created without `--client` live in `workspaces/_own/`: version that folder the same way.

## Option 2: a project repository that contains the framework

Use this when the team wants one private repository holding the framework and the projects, for example a fork that stays private.

1. Work on a branch, not on `main`: `git switch -c client/COMPRAS`.
2. Un-ignore the client folder by adding this line to the root `.gitignore`, below the `workspaces/*` rule (the comment above that rule says the same):

   ```text
   !workspaces/COMPRAS/
   ```
3. Commit the client folder. Each project's own `.gitignore` still keeps `.sentinel/cache/`, `3_deliverables/views/*.html` and `3_deliverables/synthetic/` out, and the root `.gitignore` ignores every `.sentinel/cache/` as well.

Do not delete the blanket `workspaces/*` rule in a copy you push publicly. Do not merge a client branch that holds client artifacts into a public `main`.

## Option 3: one private repository per client folder

With the plugin, the wheel or a `.pyz`, Sentinel runs in any folder, so the framework never sits next to your data. Make the client folder (see [organizing folders](#organizing-folders-one-per-client-one-workspace-per-project)) a private repository:

```powershell
cd C:\work\workspaces\COMPRAS
git init
git add .
git commit -m "COMPRAS: first projects"
git remote add origin <PRIVATE_REPO_URL>
git push -u origin main
```

The client folder's `.gitignore` (written by `/init --client`) and each project's own `.gitignore` keep the rebuildable files out; `dashboard.html` sits at the root you run Sentinel from, outside the client folder, so it is never committed. One repository per client keeps each client's history, access and retention apart.

## A working rhythm

1. Run a command (`/ingest`, `/resolve-gaps`, `/sync`, `/specs`, ...).
2. Check `git status`: only files of that project should change.
3. Commit with a message that names the command and the reason: `ALTA_PROV: /resolve-gaps, client answers of 12 Nov`.
4. After pulling someone else's work, run `/health ALTA_PROV` and, if retrieval looks stale, `/reindex ALTA_PROV`.

**One writer at a time.** Two people running commands on the same workspace will produce conflicting `state.json` and artifacts, and Sentinel's workspace lock does not protect files on network drives or synced folders such as OneDrive or Dropbox. Share through git instead.

**Do not hand-edit** the brief, specs, backlog, `gaps.md` or `requirements.md`. Where the edit is blocked depends on the tool: Claude Code's hook denies it, Kilo Code's permission rules stop it, and on Codex nothing stops it, so only `/health` flags it afterwards. The hook and the rules cover the top-level files only, not sub-folders or the files of a change (`4_changes/CHG-nnn/`); do not edit those by hand either. `/health` flags a hand edit made any other way. Resolve a gap through `/resolve-gaps` or `/sync`; add evidence through `/sync --source` (the first request through `/ingest`) ([start page](00-user-guide.md)). If a merge conflict lands in one of those files, take one side, then run the owning command again to regenerate it.

## Audit trail

A command that only reads, such as `/status`, rewrites no artifact: it adds to the command log and `last_command` only, so a `git status` after it shows no workspace change except those. Git history plus the workspace's own logs answer "who decided what and when": `2_work/decisions.md`, `2_work/gap_resolution_log.md`, `2_work/agent_annotation_log.md` and `2_work/sync_reports/metabolism_log.md`. The [admin guide](19-appendix-security-admin.md#audit-trail) lists them. The command log (`.sentinel/state/command_log.jsonl`) is versioned with the rest of `.sentinel/state/`; only `.sentinel/cache/` stays local.

**Next:** [Secure environments](19-appendix-security-admin.md#secure-environments-offline-locked-down-and-vdi-use) (handling client data), the [start page](00-user-guide.md), the [artifact reference](14-what-each-step-produces.md) and [Traceability and memory](17-traceability-and-memory.md).

## Themes

A theme controls how `/dashboard` and `/view` look: colours for light and dark mode, the meaning of each colour (which generates the legend on every page), typography and provenance. This section is for the person who customizes it, such as a developer or an admin applying a client palette or a corporate font. If you only read pages, you need just one thing: the `--theme` option, described in [Artifact views](06-deliver-and-follow.md#artifact-views) and [Dashboard](06-deliver-and-follow.md#dashboard).

The repository ships exactly one theme, `neutral`. Your own themes live on your machine and never enter git.

## Choose a theme

```bash
/dashboard --theme neutral
/view ALTA_PROV --artifact prd --theme corp
/view ALTA_PROV --artifact prd --theme C:\path\to\corp.json
```

`--theme` takes a built-in name, a local theme name, or the path to a theme JSON.

A theme **name** is looked up in this order:

1. **Built-in names** (`neutral`) always resolve to the repository theme, in any letter case. A local theme with the same name, in any letter case (`Neutral.json`), is ignored, and a clone's `/doctor` warns about it. Names may contain only letters, digits, `-` and `_`.
2. **`/view` only:** `.sentinel/cache/themes/<name>.json` inside the project (`workspaces/<CLIENT>/projects/<PROJECT_ID>/`), a theme for one workspace. The workspace `.gitignore` already excludes `.sentinel/cache/`.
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

   The **user-local themes** check covers `~/.ignite/themes` (or `IGNITE_THEMES_DIR`) and the `.sentinel/cache/themes` folder of every project under the root you run it on. It reports how many local themes are valid, or a `WARN` with each finding; it does not list the theme names.

   Outside a clone (the plugin, the wheel or a `.pyz`) `/doctor` runs in runtime mode and does not check themes. Test the theme by building a page with it, for example `/view ALTA_PROV --artifact prd --theme corp`: a theme that does not validate makes the command fail with the reason.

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

**Next:** [Artifact views](06-deliver-and-follow.md#artifact-views) and [Dashboard](06-deliver-and-follow.md#dashboard) (where the theme applies), and [Install: choose your path](02-install.md) (set up the surface you work on).

## Folder layout for several clients

### Organizing folders: one per client, one workspace per project

The folder you open in your assistant (or run Sentinel from) is the root. Inside its `workspaces/` folder Sentinel keeps **one folder per client**, and inside each client **one workspace per project**. `/init PROJECT_ID --client CLIENT` creates the project in its client's folder; without `--client` it goes under `_own`:

```text
C:\work\                         the folder you open
├── dashboard.html                /dashboard: every project, grouped by client
└── workspaces\
    ├── COMPRAS\                  client COMPRAS (versioned as one unit)
    │   ├── CLIENT.md             generated index of the client
    │   ├── .gitignore
    │   ├── .sentinel\state\client.json   what makes this folder a client
    │   └── projects\
    │       ├── ALTA_PROV\        /init ALTA_PROV --client COMPRAS
    │       └── ORDENES_COMPRA\   /init ORDENES_COMPRA --client COMPRAS
    └── _own\
        └── projects\
            └── LAB\              /init LAB (no client)
```

- **The project id names the project, not the client.** The client folder already says who the client is, so keep the id short (`ALTA_PROV`, not `COMPRAS_ALTA_PROV_2026`). A project id is unique across all clients, and every command after `/init` takes only the project id.
- **`_own`, `_template`, `projects` and `library` are reserved.** `_own` holds the projects created without `--client`; `_template` is the versioned skeleton of a workspace (`/doctor` checks it matches what `/init` builds), not a client.
- **`/dashboard` shows every project of every client** under the folder you run it from.
- **Each project is independent.** It has its own questions, brief, backlog and links. Material that serves two projects of the same client goes into the client library (`workspaces/<CLIENT>/library/`, managed only with `/library`) and each project links it with `/sources --link L-NN` instead of copying it.
- **The client folder is the unit a team versions in git:** see [one private repository per client folder](#option-3-one-private-repository-per-client-folder), or un-ignore `!workspaces/<CLIENT>/` in your own repository ([Option 2](#option-2-a-project-repository-that-contains-the-framework)).

---

**Next:** back to the [guide index](00-user-guide.md) or the [README](../README.md)
