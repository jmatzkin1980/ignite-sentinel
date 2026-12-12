# What each step produces

Tell the assistant: "What did that step write, and which file do I open first?" or "Can I edit this file?" It answers from the step you just ran. This page is the list behind that answer: every file and folder Sentinel creates inside a workspace, what it is for, who reads it, whether you may edit it, and which command writes it. Business analysts and product managers need the step tables, the lifecycle map and the edit rules; developers will also want the [developer appendix](#developer-appendix) at the end.

Terms such as gap, brief, spec unit, governed artifact or release series are defined in the [glossary](01-what-is-ignite-sentinel.md). Commands are described in the [command reference](16-command-reference.md). If a step does not write what this page says, see [When something went wrong](13-when-something-went-wrong.md).

## Step by step: what goes in, what comes out

Paths start at `workspaces/ALTA_PROV/`. The file in bold is the one to open first. The lists come from real runs of each command on a small Compras (supplier registration) project; a step can write more files than the ones named here, and the folder sections below describe every one.

### A new project

| Tell the assistant | Command | What goes in | What comes out |
|---|---|---|---|
| "Start a project called ALTA_PROV" | `/init ALTA_PROV` | Nothing. | The workspace folders, `state.json`, `sentinel.config.yaml`. |
| "Load the client's request" | `/ingest ALTA_PROV --source ../compras/request.md` | The request file, from any folder. Sentinel keeps a redacted copy. | `1_sources/request/request.md`, **`2_work/gaps.md`**, the discovery records (`raw_input_digest.md`, `requirement_units.md`, `knowledge_state.md`, `lens_review.md` and others), `3_deliverables/brief/requirements.md`, `2_work/sources/source_log.md`. |
| "Confirm the brief settings" | `/brief ALTA_PROV --profile UI --genesis greenfield` | `gaps.md` and the sources. | **`3_deliverables/brief/project-brief.md`**, `.sentinel/state/brief/brief_compile_report.json`. |
| "Here are the client's answers" | `/resolve-gaps ALTA_PROV --source ../compras/answers.md` | An answers file you save yourself, never `gaps.md`. | `2_work/gaps.md` updated, `2_work/gap_resolution_log.md`, `.sentinel/state/discovery/development_readiness.json`, a copy of your file and its **`answers_gap_resolution_report.md`** in `4_changes/CHG-nnn/1_sources/answers`. |
| "Prepare the PRD and specs" | `/specs ALTA_PROV` | The brief. | **`3_deliverables/prd/prd.md`**, `3_deliverables/specs/specs.md`, `3_deliverables/specs/units/SPEC-U-nnn.md`, `2_work/requirement_maturity_report.md`, `.sentinel/state/specs/specs_generation.json`. |
| "Prepare the backlog" | `/backlog ALTA_PROV` | `3_deliverables/specs`. | **`3_deliverables/backlog/BACKLOG.md`**, `EPIC-001.md`, `US-nnn.md`, `SLICE-PLAN.md`; `.sentinel/state/backlog/backlog_generation.json`, `implementation_readiness.json`, `slice_plan.json`, `assumptions_projection.json`. |
| "Check the stories" | `/quality ALTA_PROV` | `3_deliverables/backlog`. | `3_deliverables/tests/TC-nnn.md`, **`2_work/quality/backlog_readiness_audit.md`**. |
| "Is it ready to hand off?" | `/validate ALTA_PROV` | The backlog, the quality files, the traceability files. | No file of its own: it prints the findings. `/export` makes the files you hand over. |

### A change to something already built

A change keeps its files in sub-folders named `CHG-nnn` inside the same numbered folders. Sentinel assigns the id: the tables below show `CHG-001`, which is what a workspace that only holds changes gives its first one. Only `/ingest --change` takes a change number. Every event is numbered `EVT-nnn`, inside a change too: what `/sync`, `/story-status`, `/implementation-feedback`, `/resolve-gaps` and `/refine-backlog` record, a story marked `Stale` and a delta of acceptance criteria. So the first change of a workspace that ran the project flow is also `CHG-001`, and each new change takes the next number. A workspace written before 0.50.0 keeps the `CHG-nnn` ids its events took then: it stays valid, nothing is renumbered, and a new change never reuses one of those numbers. Read the id from the `/ingest --change` result or from `/next`, and use it wherever the commands below say `CHG-001`. The steps run in the order `/next ALTA_PROV --change CHG-nnn` gives them; the [flow and step matrix](15-flow-step-matrix.md) lists that order.

| Tell the assistant | Command | What goes in | What comes out |
|---|---|---|---|
| "This is a change to what we already have" | `/ingest ALTA_PROV --source ../compras/change-request.md --change` | The change request. | `4_changes/CHG-nnn/1_sources/request/change-request.md`, **`4_changes/CHG-001/2_work/gaps.md`**, `2_work/sources/source_log.md`. |
| "Here is the description of what is built" | `/sources ALTA_PROV --load ../compras/sad.md --role linea_de_base --change CHG-001` | The document of the system as it is. | `1_sources/technology/sad.md`, a new `F-nn` row in `2_work/sources/source_log.md`. |
| "Here are the answers to the open questions" | `/resolve-gaps ALTA_PROV --source ../compras/answers.md --change CHG-001` | Your answers file. | `4_changes/CHG-001/2_work/gaps.md` updated, a copy of your file and its `..._gap_resolution_report.md` in `4_changes/CHG-nnn/1_sources/answers`. |
| "Read the system code summary against the request" | `/harvest ALTA_PROV --source ../compras/harvest.md --change CHG-001` | The summary file the agent wrote. | `2_work/harvest/harvest.md`, `.sentinel/state/discovery/harvest.json`. |
| "Cross-check the request and the design" | `/cross ALTA_PROV --change CHG-001 --kind diseno --claims ../compras/cross-design.md` | The cross-read file, with verbatim quotes. | **`4_changes/CHG-001/2_work/crosses.md`**, one JSON per kind, your file under `crosses/submitted/`. |
| "Check that the lenses agree" | `/self-review ALTA_PROV --crosses --change CHG-001` | The crosses and the request. | **`4_changes/CHG-001/2_work/coherence/view.md`**; with `--source`, also `coherence.md`. |
| "List every element of the request" | `/extract ALTA_PROV --change CHG-001` | The request. | `.sentinel/state/changes/CHG-001/extraction/inventory.json`, **`proposals_template.md`**, `reading_plan.md`. |
| "Here is how each element is treated" | `/extract ALTA_PROV --change CHG-001 --proposals ../compras/proposals.md` | The proposals file, with quotes. | `extraction/proposals.json`, **`extraction/review.md`**, your file under `extraction/submitted/`. |
| "Confirm the extraction" | `/extract ALTA_PROV --change CHG-001 --confirm all` | The proposals. | The confirmed rows in `4_changes/CHG-001/3_deliverables/brief/requirements.md`. |
| "Compile the brief of the change" | `/brief ALTA_PROV --change CHG-001` | The extraction, the gaps, the crosses. | **`4_changes/CHG-001/3_deliverables/brief/project-brief.md`**, `change_brief_report.json`, `4_changes/CHG-001/2_work/consolidation_control.md`. |
| "Consolidate the brief" | `/extract ALTA_PROV --change CHG-001 --consolidate ../compras/consolidation.md` | The replacement texts, with quotes. | `extraction/consolidation.json`; confirm each one with `--confirm-replacement`. |
| "Seal the brief" | `/export ALTA_PROV --artifact brief --change CHG-001 --final` | The brief of the change, its seal. | **`4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md`**. |
| "Prepare the specs of the change" | `/specs ALTA_PROV --change CHG-001` | The brief of the change. | **`4_changes/CHG-001/3_deliverables/specs/specs.md`**, `prd.md`, `units/SPEC-U-nnn.md`, `change_specs_report.json`. |
| "Prepare the stories of the change" | `/backlog ALTA_PROV --change CHG-001` | `4_changes/CHG-001/3_deliverables/specs`. | `3_deliverables/backlog/EPIC-CHG-001.md`, `US-nnn.md`, `4_changes/CHG-001/3_deliverables/backlog/SLICE-PLAN.md`, `.sentinel/cache/changes/CHG-001/packs` (`backlog_generation.json`, `backlog_report.json`, `slice_plan.json`). |
| "Check the stories of the change" | `/quality ALTA_PROV --change CHG-001` | The stories of the change. | `4_changes/CHG-001/3_deliverables/tests/TC-nnn.md`, **`backlog_readiness_audit.md`**. |

### Looking at things without changing them

`/status`, `/next` and `/validate` do not rewrite any artifact. In a real run on a workspace with a change, each one only added to `.sentinel/command_log.jsonl` and `.sentinel/state/command_protocol_log.md` and updated `state.json` (its `last_command`; the previous copy stays in `.sentinel/state.json.bak`). `/view` writes only the HTML view it was asked for, in `3_deliverables/views`. `/dashboard` is not logged and touches nothing in any workspace: it writes only its own `dashboard.html`.

## Files of a change (`CHG-nnn`)

A change keeps its files in a `CHG-nnn/` sub-folder inside the numbered folders. The tables below list what a full change wrote in a real run (a workspace that only holds changes, so the change was `CHG-001`), folder by folder. The last-but-one column tells you what to do with each file: **Read** it, **Answer** through it (never type into the file; answer in a response file and run the command), or **Ignore** it (internal records Sentinel reads, not you). The paths are relative to `workspaces/ALTA_PROV/`. Inside these folders an `EVT-nnn` names an event of the change (a round of answers, a refinement), never another change.

> [!NOTE]
> No editor guard covers these sub-folders (see the note on governed artifacts above). `4_changes/CHG-nnn/2_work/gaps.md` and `4_changes/CHG-nnn/3_deliverables/brief/project-brief.md` are generated all the same: answer through `/resolve-gaps --change CHG-nnn` and fix the brief through its evidence, not by hand.

**`4_changes/CHG-nnn/2_work`**

| File | What it is | What to do | Written by |
|---|---|---|---|
| `gaps.md` | The open and closed questions of the change. | **Answer** through a response file and `/resolve-gaps --change` | `/ingest --change`, `/resolve-gaps --change`, `/cross`, `/harvest --change`, `/gaps --change` and the other commands that add questions |
| `gap_elicitation.json` | Side record behind the answer sections of `gaps.md`. | Ignore | Every command that rewrites `gaps.md` |
| `crosses/crosses.md` | The report of the cross-reads of the request. | **Read** | `/cross`, `/harvest --change` |
| `crosses/*.json`, `crosses/submitted/` | One JSON per kind of cross-read; your claims files as submitted. | Ignore | `/cross` |
| `coherence/view.md`, `coherence/coherence.md` | The request by lens, and what the lens review found. | **Read** | `/self-review --crosses --change` (`view.md` and `checks.json` are also written by `/cross --accept-new`) |
| `coherence/checks.json`, `coherence.json`, `fingerprint.json`, `submitted/` | The checks, the recorded review and the stamp that tells when it is out of date. | Ignore | `/self-review --crosses --change` |
| `consolidation_control.md` and `.json` | The sheet of request elements that still need a consolidated text. | **Read** the `.md`; ignore the `.json` | `/brief --change` |
| `split_assessment.md` and `.json` | Whether the change is too big for one release. Only after you ask. | **Read** | `/split --assess --change` |
| `sync_report.md` | What a new source of the change touched, and the commands to run next. | **Read** | `/sync --change`, `/sources --superseded-by` |
| `challenge_report.md`, `scrutiny_report.md`, `agent_annotation_log.md`, `agent_sweep_log.md` | The adversarial reviews of the change. `/annotate --change` writes the two logs (the sweep log of the change appears only with `/annotate --change`). | **Read** | `/challenge`, `/scrutinize`, `/annotate` with `--change` |
| `annotations/`, `challenges/`, `scrutiny/` | Your submitted files of `/annotate`, `/challenge` and `/scrutinize`, as received. | Ignore | `/annotate`, `/challenge`, `/scrutinize` with `--change` |

**`4_changes/CHG-nnn/3_deliverables/brief`**

| File | What it is | What to do | Written by |
|---|---|---|---|
| `project-brief.md` | The brief of the change. | **Read** | `/brief --change` |
| `change_brief_report.json` | What the brief compiler placed and what it left pending. | Ignore | `/brief --change` |
| `requirements.md` | The requirement rows (`REQ-EARS-nnn`) of the change. | **Read** | `/extract --change`, `/resolve-gaps --change` |
| `extraction/review.md` | The proposals waiting for your confirmation, flagged ones first. | **Read** | `/extract --change --proposals` |
| `extraction/proposals_template.md`, `reading_plan.md` | The worksheet the agent fills in, and the order to read the request. | **Answer** (the agent fills a copy of the template, outside `3_deliverables/brief`) | `/extract --change` |
| `extraction/inventory.json`, `proposals.json`, `sections.json`, `consolidation.json`, `reading_plan.json`, `verification.json`, `submitted/`, `verify/` | The inventory, the recorded proposals, replacements and verification samples, and the files as you submitted them. | Ignore (`verify/001-*.md` is the sample to re-read when `/next` asks for a verification) | `/extract --change` |
| `review/borde.md`, `review/decisiones.md` | The border of the change, and its decisions, in text. | **Read** | `/view --artifact borde` and `--artifact decisiones` with `--change`, and `/export` |
| `series/`, `<rN>/project-brief.md` | The release series of a change that was split. | **Read** the guide, see [Release series](#release-series-series-and-rn) | `/split --change` |

**`4_changes/CHG-nnn/3_deliverables/specs`, `3_deliverables/backlog`, `4_changes/CHG-nnn/3_deliverables/tests`**

| File | What it is | What to do | Written by |
|---|---|---|---|
| `4_changes/CHG-nnn/3_deliverables/specs/specs.md` | The specification of the change by functionality. | **Read** | `/specs --change` |
| `4_changes/CHG-nnn/3_deliverables/prd/prd.md` | The PRD of the change. | **Read** | `/specs --change` |
| `4_changes/CHG-nnn/3_deliverables/specs/units/SPEC-U-nnn.md`, `change_specs_report.json` | One unit per requirement, and the report of the derivation. | Ignore | `/specs --change` |
| `.sentinel/state/discovery/glossary.json` | The domain glossary (project level). | Ignore | `/specs --change` |
| `3_deliverables/backlog/EPIC-CHG-nnn.md` | The epic of the change, with its story map. | **Read** | `/backlog --change` |
| `3_deliverables/backlog/BACKLOG.md` | The board at the top of `3_deliverables/backlog`: `/backlog --change` also refreshes it. | **Read** | `/backlog --change` |
| `3_deliverables/backlog/US-nnn.md` | One file per story; the story knows its change. | **Read**; change its status with `/story-status` | `/backlog --change` |
| `4_changes/CHG-nnn/3_deliverables/backlog/SLICE-PLAN.md` | The build order of the change. | **Read** | `/backlog --change` |
| `4_changes/CHG-nnn/2_work/quality/backlog_readiness_audit.md`, `TC-nnn.md` | The quality audit of the stories and their test cases. | **Read** | `/quality --change` |

**`.sentinel/cache/packs` and `3_deliverables/traceability`**

| File | What it is | What to do | Written by |
|---|---|---|---|
| `4_changes/CHG-nnn/3_deliverables/brief/sealed/CHG-nnn-project-brief.md` | The sealed final brief of the change (`CHG-nnn-project-brief-draft.md` is the working copy). | **Read**; this is the one you hand over | `/export --artifact brief --change --final` |
| `3_deliverables/views/CHG-nnn-*.html` | The HTML views you asked for. | **Read** | `/view --change` |
| `.sentinel/state/changes/CHG-nnn/backlog/backlog_generation.json`, `backlog_report.json`, `slice_plan.json` | The retrieval and the reports behind the stories. | Ignore | `/backlog --change` |
| `.sentinel/state/backlog/backlog_generation.json`, `implementation_readiness.json` | The project-level copies that `/backlog --change` also writes at the top of the folder. | Ignore | `/backlog --change` |
| `.sentinel/state/id_registry.json` | The ids handed out so far. | Ignore | `/specs --change`, `/backlog --change` |

A project-level `2_work/agent_sweep_log.md` is written by `/self-review --crosses --change CHG-nnn --source FILE` (not a file of the change). The change flow has no export of its stories or its test cases, and no view of what changed in the specs, the PRD or the backlog: the files above are the main ones.

## Lifecycle map

Every project lives in `workspaces/<PROJECT_ID>/`. The numbered folders follow the order of the work, so the folder you are in tells you the stage.

<!-- Diagram source: user_guide/images/artifact-lifecycle.mmd (re-render with tools/render_doc_diagrams.py) -->
![The workspace folders in the order of the work, from the workspace root and 1_sources to 3_deliverables/tests, each with the commands that write it, plus the folders filled all along the way: traceability, changes, context packs and the search index.](images/artifact-lifecycle.svg)

A new project passes through the folders in this order: raw evidence (`1_sources`), discovery (`2_work`), the brief (`3_deliverables/brief`), specs (`3_deliverables/specs`), backlog (`3_deliverables/backlog`), quality (`3_deliverables/tests`). Traceability (`3_deliverables/traceability`), changes (`1_sources`) and context packs (`.sentinel/cache/packs`) are filled all along the way.

## Edit rules at a glance

Every artifact falls into one of three groups.

| Group | Meaning | What to do instead of editing |
|---|---|---|
| **Never edit by hand** | A governed or generated artifact. Sentinel rebuilds it from evidence; a hand edit is flagged, and copied to `.sentinel/hand_edits/` before a command overwrites it. | Change the evidence and re-run the owning command. |
| **Edit freely** | You own it: configuration, local themes, and your own files in `input/`. Evidence you drop into `1_sources` is yours to add, but it only counts once Sentinel has picked it up. | Edit it. For evidence you dropped into `1_sources`, run `/sync PROJECT_ID` (without `--source`) so Sentinel notices it. |
| **Disposable and regenerable** | A view, a cache or an index. Safe to delete. | Re-run the command that builds it. |

> [!IMPORTANT]
> Five kinds of file are governed: `2_work/gaps.md`, `3_deliverables/brief/requirements.md`, `3_deliverables/brief/project-brief.md`, the top-level `3_deliverables/specs/*.md` and the top-level `3_deliverables/backlog/*.md`. What stops a hand edit depends on the tool you use:
>
> - **Claude Code:** the editor hook denies a hand write and names the command that owns the file.
> - **Kilo Code:** permission rules in `kilo.jsonc` stop the edit. It is not a hook, and the rules for `gaps.md` and `requirements.md` have not been watched live.
> - **Codex:** nothing stops the edit. The repository ships a guard script but does not register it with Codex, so only `/health` finds the edit, afterwards.
>
> The five patterns match one folder level. Files in sub-folders (for example `3_deliverables/specs/units`), release folders (`<rN>/`) and the files of a change (`4_changes/CHG-001/3_deliverables/specs/specs.md`, `4_changes/CHG-001/2_work/gaps.md`, `4_changes/CHG-001/3_deliverables/brief/project-brief.md`) are not stopped by any of these guards, and `/health` does not hash them. They are generated all the same: do not edit them.
>
> `/health` records a hash of the five and reports any hand edit made some other way. The hook, the Kilo rules and `/health` read one list in the runtime, so they always cover the same files.
>
> A hand edit of a watched file is never absorbed silently. The warning stays until the file is reverted or regenerated, and before a command may overwrite the edit Sentinel copies the file to `.sentinel/hand_edits/<timestamp>-<command>/`. The command prints a `sentinel warning:` line when it changed the file, and `/health` keeps reporting the copy until you carry the change through the owning command or `/sync` and delete the copy.

How answers get in without hand-editing: client answers go through `/resolve-gaps`, changes and new meeting notes go through `/sync`, the first request goes through `/ingest` and every later evidence file through `/sync --source` (the registry through `/sources`). See the [workflows](00-user-guide.md).

## Workspace root

```text
workspaces/<PROJECT_ID>/
  state.json
  sentinel.config.yaml
  .gitignore
  .sentinel/
  .sentinel/cache/series        (only when you use release series)
  .sentinel/cache/memory
  1_sources ... .sentinel/cache/packs
```

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `state.json` | Where the project is: phase, health, language, story status, gate results, file hashes. | Every command, `/status`, the dashboard | Never edit by hand | Every mutating command (read-only commands still record `last_command`, and `/health` records the health); created by `/init` |
| `sentinel.config.yaml` | Project settings: language, privacy mode, gate thresholds, theme. | Every command | **Edit freely** | Created by `/init`; edited by you |
| `.gitignore` | Keeps regenerable paths out of git when you version the workspace. | git | Edit freely | Created by `/init` |
| `.sentinel/derived/state.json` | Counts and metrics Sentinel recomputes (gap counts, maturity metrics, backlog roll-up). | `/status`, the dashboard | Disposable | Every mutating command |
| `.sentinel/command_log.jsonl` | One line per project command that ran, append-only. `/init`, `/doctor` and `/dashboard` are not logged. | `/health`, admins, audits | Never edit by hand | Every project command |
| `.sentinel/themes/<name>.json` | A look-and-feel theme for this workspace only. | `/view` | Edit freely | You; see [themes](20-appendix-customization-team.md) |
| `.sentinel/state.json.bak` | The previous `state.json`, copied before every state update. | You, to recover a deleted or damaged `state.json` | Leave alone; copy it over `state.json` to restore | Every command that updates the state |
| `.sentinel/hand_edits/<timestamp>-<command>/` | A copy of each hand-edited governed file, made before a mutating command may change it. | You, to carry the edit through the owning command | Delete the copy once the change is carried through; `/health` warns until then | Every mutating command that finds a hand edit |
| `.sentinel/state.json.bak-0.9.0` | One-time backup made when an old workspace is upgraded. | Nobody, unless you roll back | Leave alone | The first command that opens an old workspace |
| `.sentinel/lock` | The lock that makes a second command wait (exit code 6). | Sentinel | Never touch | Every project command, read-only ones included |
| `.sentinel/cache/series<rN>/` | The mirror a command runs in when you pass `--release rN`. | Sentinel | Never edit by hand | Release commands |
| `.sentinel/cache/memory` | The retrieval index. See [below](#memorylancedb) and [Traceability and memory](17-traceability-and-memory.md). | `/retrieve` | Disposable | `/ingest`, `/sync`, `/resolve-gaps`, `/self-review`, `/reindex`, and most commands that write an artifact (they index it as they write it) |

### What the workspace `.gitignore` ignores

When you version a workspace in your own repository (see [repository and branching strategy](20-appendix-customization-team.md)), the generated `.gitignore` keeps out what can be rebuilt: `.sentinel/cache/memory`, `3_deliverables/views/*.html`, `3_deliverables/synthetic`, `.sentinel/`, the release mirrors `.sentinel/cache/series` (a full copy of the workspace per release, raw sources included) and the release views `.sentinel/cache/packs/r*/views/*.html`. Everything else, the matured artifacts, stays tracked. A workspace whose `.gitignore` predates the release rules gets them appended on its next `/init`, `/ingest` or release command.

### Configuration keys

`/init` writes this file; the keys below are the ones it creates.

```yaml
project_id: ALTA_PROV
version: 0.1.0
project_language: auto        # auto | es | en
privacy_mode: local-only
domains: [product, business, functional, technical, design, quality, delivery, compliance]
maturity:
  blocking_gap_severities: [critical, high]
  required_domains: [product, functional, quality]
gap_resolution:
  auto_close_rule: confirmed_structured
backlog_gate:
  threshold: 1.0
  strict: false
privacy_scan:
  mode: warn
memory:
  provider: lancedb-hybrid
  lancedb_optional: true
  fallback: json-hybrid
  embedding: local-hash
  context_folders: [1_sources/request, ..., 1_sources/conversations]
```

`backlog_gate` is already in the file. `threshold` is the implementation-readiness score a story needs for its Definition of Ready (default 1.0). With `strict: false` (the default) an incomplete Definition of Ready or Done only warns; with `strict: true` it blocks: `/backlog` refuses while a story fails its Definition of Ready, and `/story-status` refuses `Ready` with an incomplete Definition of Ready and `Done` with an incomplete Definition of Done (exit 4).

You may add these optional keys. All gates only warn by default; `strict: true` turns the warning into a refusal.

| Key | Effect |
|---|---|
| `brief_gate.threshold`, `brief_gate.strict` | Minimum brief section readiness (default 0.5). Strict stops the brief phase from closing at `/brief` below it (stage `BRIEF_BELOW_THRESHOLD`; `/next` gives *Fix what stopped the brief*). |
| `implementability_gate.strict` | Blocks the move to `READY_FOR_SPECS` at `/brief` while a requirement unit has an open gap only the client can answer. |
| `drift_gate.strict` | Blocks `/backlog` when the specs it builds on changed since generation, and turns a drift line into a blocker of health: `/quality` and `/refine-backlog` wait, and `/next` names the command that regenerates the drifted file. A command never refuses to regenerate its own drifted output. |
| `needs_context_gate.strict`, `needs_context_gate.min_chunks` | Turns the `/health` hint "use focused retrieval" into a finding. The hint appears when the index holds at least `min_chunks` chunks (default 12) and no focus pack exists. |
| `specs_gate.threshold`, `specs_gate.strict` | Minimum PRD section readiness (default 0.75); strict blocks `/specs` below it. |
| `story_format` | `user` or `job`: the default wording of `/backlog` stories when `--story-format` is not given. |
| `theme` | Default theme for `/view` (see [themes](20-appendix-customization-team.md)). |
| `pii_report: true` | Also writes `2_work/pii_report.md` when personal data is found. |

`project_language` sets the language of generated artifacts: `auto` detects it from the first ingested requirement, `es` or `en` force it. The detected value is copied into `state.json`.

## `1_sources`: evidence

Everything the client or the domain teams gave you, as received, in five context sub-folders plus the client requirement.

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `[source].md` (at the top of `1_sources`) | The redacted copy of the primary client requirement, named after the file you passed to `/ingest` (for example `1_sources/request/loan-request.md`). A `.md`, `.txt`, `.html` or `.htm` file keeps its extension (`1_sources/request/prototype.html`); any other file becomes `.md`, and a `.docx` also gets a `<name>_media/` folder. | Never edit; replace it only with `/ingest --replace` | `/ingest` |
| `00_client_requirement/` | Extra client requirement material you add by hand. `/ingest` does not copy into it. | Add files; do not rewrite processed ones | You |
| `01_business_context/` | Business rules, policies, process documents. | Add files freely | You |
| `06_baseline/`, `07_prior_plan/`, `08_new_design/`, `09_request/` | The documents of a change, by the role they play (system as it is today, previous release plan, prototype or design of the new thing, the change request). Registered with `/sources --load FILE --role ROLE --change CHG-nnn`. | Do not edit | `/sources --load` |
| `02_technology_context/` | Architecture notes, API contracts, harvested code summaries (`harvest/`). | Add files freely | You; `/harvest` writes `harvest/` |
| `03_design_context/` | Prototypes, design notes. | Add files freely | You |
| `04_quality_context/` | Test strategy, quality rules. | Add files freely | You |
| `05_interactions/` | Answered gap documents and meeting notes from the client. | Add files freely | You |
| `source_manifest.json` | Which files were processed (path, hash, status, event id, timestamps). | Never edit by hand | `/ingest`, `/sync`, `/sources` |

Raw input is evidence, not truth. Sentinel scans each ingested file for secrets and stores a **redacted copy**; the type, line and a hash of each redacted secret go to `2_work/secret_alerts.md`. A file you modify later is detected through its hash in `source_manifest.json` the next time you run `/sync PROJECT_ID`. A file you bring in with `/sync --source PATH` is not copied into these folders: its copy goes to a `1_sources` sub-folder (see [`1_sources`](#1_sources-controlled-change)).

## `2_work`: what is known and what is missing

This folder holds the understanding Sentinel builds from the evidence. Start with `gaps.md`.

### Start here

| File | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `gaps.md` | Questions the evidence leaves open, one section per gap, with why it matters, what answering it unblocks, the expected answer format and blank response fields. | You; the client and domain owners get the interview export | Never edit by hand (blocked by the hook, watched by `/health`); write answers in a separate response file for `/resolve-gaps` | `/ingest`, `/annotate`, `/challenge`, `/scrutinize`, `/harvest`, `/sync`, `/self-review`, `/resolve-gaps`, `/gaps` |
| `requirement_maturity_report.md` | Verdict: `READY_FOR_SPECS` or `BLOCKED`, and why, with the Domain Readiness table. It does not hold the readiness matrix: that is `development_readiness.json` below. | BA, PM | Never edit | `/maturity`; `/specs` and `/backlog` run it again |
| `assumptions.md` | Register of assumptions a BA took on knowingly, with owner, risk and the quote that justifies them. Each submitted JSON is kept under `assumptions/`. | BA, PM, reviewers | Never edit | `/assume` |
| `stakeholders.md` | Who answers for which lens. Used to route gaps to people. | BA | Never edit by hand; use `/stakeholders --add` | `/stakeholders` |

`gaps.md` is your working ledger, not a client document: send the client the interview script (`/export --artifact gaps --format interview`), which shows plain questions without lens, severity or internal labels and keeps each `### GAP-…` reference. Each gap has a lens, a severity (`critical`, `high`, `medium`, `low`) and a status: `OPEN`, `ANSWERED`, `PARTIALLY_CLOSED` or `CLOSED`. The `Origin` column says who raised it: `checklist` (the deterministic checks of `/ingest` and the brief compiler), an agent pass (`agent` for `/annotate` and `/sync --analysis`, `challenge`, `scrutiny`, `implementability-probe`, `anchor-review`, `self-review`, `sufficiency`, `cross-review`), `harvest`, `sync` (a gap a `/sync` change raised), `split`, `contradiction` and `cited_not_delivered` (two sources disagree, or a source cites a document nobody delivered), or `injection_signal`. Only gaps from an agent pass take a `/gaps --disposition`. The `Unit` column names the requirement unit (`RU-*`) it belongs to. Save the answered script into `1_sources/conversations` or `input/interactions/` and run `/resolve-gaps`.

### Supporting records

| File | Purpose | Edit rule | Written by |
|---|---|---|---|
| `raw_input_digest.md` | Short summary of each ingested source. | Never edit | `/ingest` |
| `source_synthesis.md` | Per-source synthesis with verbatim citations, before cross-source review. Not indexed in memory. | Never edit | `/ingest` |
| `requirement_units.md` | Index of cited requirement units (`RU-*`), the anchors discovery works on. | Never edit | `/ingest` |
| `requirement_unit_deltas.md` | What was added, modified or removed when the primary requirement is replaced. Only after `/ingest --replace`. A signal, it never changes gaps. | Never edit | `/ingest` |
| `identity_seeds.md` | Atomic project truths and pending truths with origin and lens. | Never edit | `/ingest`; `/resolve-gaps` and `/sync` add confirmed answers |
| `decisions.md` | Decisions taken or pending. The confirmed answers sit in one "Gap Resolution Decisions" table (`Decision ID`, `Gap ID`, `Status`, `Decision`, `Decided by`, `Source`, `Kind`); `Decided by` is the answer's `Owner / source:` (empty in a log written before 0.54.0, which a new answer upgrades in place). | Never edit | `/ingest`; `/resolve-gaps` and `/sync` add confirmed answers |
| `knowledge_state.md` and `.json` | The ledger of what is `CONFIRMED`, `ASSUMED`, `OPEN` or `INFERRED`, by lens. | Never edit | `/ingest`, `/resolve-gaps`, `/sync` |
| `development_readiness.json` | The readiness matrix (development certainty): 16 areas by lens, plus per-unit implementability. Open it for the matrix; `requirement_maturity_report.md` only gives the verdict. | Never edit | `/maturity`, `/resolve-gaps` |
| `discovery_log.md`, `lens_review.md` | Multi-lens review of the evidence and the coverage checklist. | Never edit | `/ingest` |
| `gap_resolution_log.md` | Append-only history of `/resolve-gaps` runs. | Never edit | `/resolve-gaps` |
| `glossary.json` | The domain glossary that feeds the brief's glossary section. | Never edit | The brief compiler |
| `statement_ledger.json`, `contradictions.md` | Claims per source and the contradictions between sources. The brief v2 compiler reads the ledger. | Never edit | `/ingest`, `/sync` |
| `gap_elicitation.json` | The side record behind the response sections of `gaps.md`: per gap, its kind, closure reason, example answer, recommended option and any "meanwhile" assumption. | Never edit | Every command that rewrites `gaps.md` |
| `gap_round.md` | The next round of at most N questions, ordered scope, security and privacy, UX, technical, then severity, each with a recommended option. A planning aid for the BA; the interview export does not read it. | Never edit | `/gaps --top N` |
| `implementation_feedback_gaps.md` | The `GAP-FEEDBACK-*` gaps that `/implementation-feedback` runs opened from `gap` findings. They are not in `gaps.md`, `/resolve-gaps` does not close them and `/status` does not count them; in a series it is `2_work<rN>/implementation_feedback_gaps.md`; close one with a new feedback file that repeats its finding id and marks it `resolved`; the row stays, marked `RESOLVED` (see [`implementation-feedback`](16-command-reference.md#implementation-feedback)). | Never edit | `/implementation-feedback` |
| `change_candidates.json`, `change_analyses/` | The late-change candidates of `/sync --analysis` (each linked to its `GAP-CHG-*`) and a copy of each analysis file. | Never edit | `/sync --analysis`; `/gaps --disposition` on a `GAP-CHG` |
| `harvest.json` | What `/harvest` read from an existing system. | Never edit | `/harvest` |
| `CHG-nnn/sync_report.md` | What a new source of the change touched: what was carried with its questions and answers, the claims and elements to read again, the commands (`/cross ... --delta`), in the language of the change; with `--note`, the BA's note in the header. Rewritten by each sync. | Never edit | `/sync --change`, `/sources --superseded-by` |
| `CHG-nnn/challenge_report.md`, `scrutiny_report.md`, `agent_annotation_log.md`, `agent_sweep_log.md` | The adversarial reviews of the change: what each technique or lens found, in the language of the change, and the sweep log of the accepted findings. Their questions are in the change's `gaps.md`. The project's own reports do not change. | Never edit | `/challenge --change`, `/scrutinize --change`, `/annotate --change` |
| `crosses/`, `crosses.md` | The cross-reads of the project request (only when it has elements with an id): one JSON per cross-read, the claims files as submitted and the report `crosses.md`. The questions they open are in `gaps.md` with their exact id. A project has no border, so it has no new-surface candidates. | Never edit | `/cross` |
| `CHG-nnn/crosses/` | The cross-reads of a change request: one JSON per cross-read (against the existing system, against the new design, against itself), the claims files as submitted and the report `crosses.md`. A cross-read goes stale when a request or prototype is loaded after it; a new version leaves a `pending_delta` (the touched claims and elements) that `/cross --delta` completes. | Never edit | `/cross`, `/harvest --change` |
| `split_assessment.md` and `.json` | Whether the brief should be split into releases. | Never edit | `/split --assess` |
| `secret_alerts.md`, `pii_report.md` | Redacted secrets (type, line, hash) and, if enabled, personal data findings. | Never edit | `/ingest`, `/sync`; secret alerts also `/resolve-gaps`, `/harvest` and the payload commands (`/annotate`, `/challenge`, `/scrutinize` and `/self-review` in every mode, `/compose`, `/assume`, `/refine-backlog`, `/implementation-feedback`, `--override`) |
| `injection_signals.md` | Text in a source or a payload that looks like an instruction to an agent, for BA review. | Never edit | `/ingest`, `/sync`, and the payload commands listed above |

### Records of the agent passes

Each pass writes one report. Passes with an archive folder below also keep the JSON the agent submitted: secrets redacted, injection-shaped lines as written, for your review. Every report, `gaps.md` and the sweep log show secrets redacted and those lines neutralized; secrets are logged in `secret_alerts.md` and flagged lines in `injection_signals.md`.

| Report | Archive folder | Written by |
|---|---|---|
| `agent_annotation_log.md` | `annotations/` | `/annotate` |
| `challenge_report.md` | `challenges/` | `/challenge` |
| `scrutiny_report.md` | `scrutiny/` | `/scrutinize` |
| `implementability_probe_report.md` | `implementability_probe/` | `/scrutinize --mode implementability-probe` |
| `anchor_review_log.md` | | `/scrutinize --mode anchors` |
| `sufficiency_log.md` | | `/self-review --sufficiency` |
| `cross_review_log.md` | | `/self-review --crosses` |
| `2_work/self_review/self_review_report.md` and `decision_register.md` (see [`3_deliverables/specs`](#3_deliverables/specs-prd-and-specs)) | `2_work/self_review` | `/self-review` (default mode) |
| `agent_sweep_log.md` | | Every agent pass: `/annotate`, `/challenge`, `/scrutinize` (all modes), `/self-review` (all modes) |
| `agent_dispositions.json` | | `/gaps --id GAP-X --disposition` |

All of them are append-only records of what the runtime accepted and rejected. Gaps raised this way carry the matching `Origin` in `gaps.md`. Never edit them.

## `3_deliverables/brief`: the brief and what hangs from it

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `project-brief.md` | The crystallised handoff from discovery to specs. | Everyone: BA, PM, design, tech, quality, the agents | **Never edit by hand** (blocked by the hook) | `/brief`; `/maturity` (and so `/specs` and `/backlog`, which re-run it) rewrites it when the verdict allows; in a v2 project `/resolve-gaps` rewrites the places the answered gaps fill |
| `brief_compile_report.json` | What the compiler placed where and what it left pending. | BA, developers | Never edit | `/brief` |
| `requirements.md` | Requirement statements extracted from raw input, plus normalised `REQ-EARS-*` rows. A row from the extraction of the request carries `EXT:<element>` in its source cell. | Specs, `/validate` | Never edit by hand (blocked by the hook, watched by `/health`) | `/ingest`, `/resolve-gaps`, `/extract` |
| `extraction/*` | The extraction of the project request, element by element (only when the request has rules, criteria, stories or decisions with an id): the inventory, the worksheet, the reading plan, `proposals.json`, `review.md`, the verification samples, and `retired_ears.md`, the EARS rows that left the table (rejected or replaced elements) so that no id is ever reused. The same files as `4_changes/CHG-nnn/2_work/extraction` of a change. | BA, `/brief`, `/next` | Never edit | `/extract` |

### The brief

New projects get **brief v2**. It needs one confirmation from you after `/init`:

```bash
/brief ALTA_PROV --profile UI,API --genesis greenfield
python -m sentinel /brief ALTA_PROV --profile UI,API --genesis greenfield
```

`--profile` takes a comma-separated list of `UI`, `API`, `BAT`, `INT`, `MIG`, `REG`, `MT`. `--genesis` takes `greenfield`, `brownfield-integration`, `brownfield-extension` or `brownfield-replacement` (comma-separated when mixed). `--validation-direction` takes `to-build` or `built`. Until you confirm profile and genesis, `GAP-BRIEF-PROFILE` blocks the brief and `/specs` refuses.

The brief v2 sections:

| Section | Content |
|---|---|
| 0. Header | How to read the document; status, validity and sources. |
| 1. Overview | Identity and value, the core pain, success metrics and scope, starting and end point, release acceptance criteria. |
| 2. Business lens | Actors and goals by role, critical business rules, main use case, business need, business calendar. |
| 3. Product lens | As-is, to-be process, sequence and flow, state machine, transition logic, edge cases. |
| 4. Design lens | Screen flow, UX considerations, prototype and precedents, accessibility, help and training. |
| 5. Technical lens | Architecture and integrations, stack, data sources and model, API contracts, field mapping, batch and caching, governance and constraints, services, events, observability, security, and other numbered subsections (5.0 to 5.25). |
| 6. Release agreements | In scope, out of scope, propagation to other documents. When a confirmed decision settled a value (it closed a contradiction, or its text holds a number), a "Decided values" block ("Valores decididos" in a Spanish project) lists it as `text — who decided (decision id, event)`; it sits under the section 6 heading, before 6.1 (it is not a numbered subsection), and is absent when there is none. It is not counted in the section 6 readiness or in the 6.3 cascade. The rule text is never rewritten. |
| 7. Dependencies and open questions | The open-items table and the items seeded in the body. |
| 8. Assumptions | The assumption list. |
| 9. Things to build | Build list or phases. |
| A. Glossary, A. Provenance | Domain glossary; provenance and reference data. |

A place that has no evidence shows a pending mark with the `GAP-*` that tracks it: `⏳ PENDING (GAP-X)` when the client must answer (it blocks "Ready to build" and `/export --final`), and `⏳ PENDING DOMAIN (GAP-X)` when a domain team must (it can wait). In a Spanish brief the marks read `⏳ PENDIENTE (GAP-X)` and `⏳ PENDIENTE DOMINIO (GAP-X)`. Sentinel never fills a section with invented text. Citations use the structured `[[document § section # ID]]` form.

**Brief v1** (`/init --brief-version 1`, or a workspace created before v2) has eleven sections: identity and value, business lens, product lens (with a Non-Goals block), design lens, technical lens, governance and constraints, decisions and seeds, the uncertainty radar of gaps, readiness for PRD, specs and backlog, PRD coverage readiness, and domain context requests. Its headings follow the project language. A place without evidence shows `[PENDING INPUT]` instead of the v2 marks. The PRD, specs and backlog use the same `[PENDING INPUT]`, and the specs and backlog write `[PENDING DOMAIN CONTEXT]` where a domain contract is missing.

> [!NOTE]
> To add a non-goal, close the relevant gap as "not applicable" with `/resolve-gaps`. Do not write it into the brief.

### Release series: `series/` and `<rN>/`

Created when you split a large brief into releases with `/split`. See the [release split workflow](00-user-guide.md).

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `series/proposal.json` | The proposed partition of the brief into releases. | Never edit | `/split --propose` |
| `series/partition.json` | The confirmed partition, including which releases are closed. | Never edit | `/split --confirm`, `--move`, `--close` |
| `series/index.md` | Index of the series. | Never edit | `/split` |
| `series/series_map.json`, `series/series_report.json` | The map of the series (which brief it was compiled from) and the findings of its compilation. | Never edit | `/split --confirm`; the map again by `/split --move` and `/specs` |
| `series/scope_changes.md` (and `.json`) | Dated record of units moved between releases. | Never edit | `/split --move` |
| `series/release-guide.md` | Status of each release, its waves and what it waits for. View it with `/view --artifact release-guide`. | Never edit | `/split` |
| `CHG-nnn/series/` | The same files (`proposal.json`, `partition.json`, `index.md`, `release-guide.md`) for the series of one change, written by `/split --change`; the guide is in the change's language and shows with `/view --artifact release-guide --change CHG-nnn`. | Never edit | `/split --propose`, `--confirm` with `--change` |
| `CHG-nnn/<rN>/project-brief.md` | The brief of one release of a change. | Never edit | `/split --confirm --change` |
| `<rN>/project-brief.md` | The brief of one release. Not covered by the editor hook, but never edit it. | Never edit | `/split --confirm`; recompiled when the project brief changes |

Commands that accept `--release rN` write their outputs into `<rN>/` sub-folders next to the project-wide ones: `3_deliverables/specs<rN>/`, `3_deliverables/backlog<rN>/`, `3_deliverables/tests<rN>/`, `3_deliverables/traceability<rN>/` and `.sentinel/cache/packs<rN>/`. Each release keeps its own lifecycle; the project `state.json` is not touched by a release run. Without `--release` nothing changes.

### Prototype: `prototype/`

Created when a prototype is among your sources. See the [prototype workflow](00-user-guide.md).

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `prototype/inventory.md` and `.json` | Visible elements and texts per screen of an ingested HTML prototype. | Never edit | `/prototype --inventory` |
| `prototype/trace/F-NN-SN.json`, `prototype/trace.md` | Element to data to contract to rule, one screen at a time. | Never edit | `/prototype --trace` |
| `prototype/manual.md` | The printable user manual of the prototype. | Never edit | `/prototype --manual` |
| `CHG-nnn/prototype/` | The same files (`inventory.json`, `inventory.md`, `trace/`, `trace.md`, `manual.md`) for the prototype of one change, from the `diseno_nuevo` rows of that change only. | Never edit | `/prototype --change CHG-nnn` |

## `3_deliverables/specs`: PRD and specs

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `prd.md` | The business-facing product requirements document: scope, personas, functional requirements with acceptance criteria, NFRs, KPIs, risks, roadmap, glossary. A "Decided values" subsection under Scope lists the confirmed decisions that settled a value, with who decided and the decision id (nothing is written when there is none). Every line cites evidence or shows the gap that blocks it; it names trace ids and context-pack sections, never retrieval hits (those stay in `.sentinel/cache/packs/*.json`). | BA, PM, stakeholders | Never edit (hook) | `/specs` |
| `specs.md` | The compact agent-facing specification: contract, spec-unit index, context map, retrieval plan, backlog seeds, and a "Decided values" section (in English, like the whole file) when a confirmed decision settled a value. A source outside the working folder shows as `F-nn` and its file name, and the requirement snapshot ends on a whole line. | Tech lead, design, quality, coding agents | Never edit (hook) | `/specs` |
| `units/SPEC-U-NNN.md` | One bounded execution unit per confirmed requirement statement, with frontmatter and source anchors. | Backlog generation, coding agents | Never edit | `/specs` |
| `compositions/` | Audit trail of agent-written PRD paragraphs: the submitted JSON, `accepted_blocks.json`, `composition_report.md`, `regeneration_report.md`. | BA | Never edit | `/compose`, `/specs` |
| `self_review/` | The skeptical review of the PRD and specs: the submitted JSON, `self_review_report.md` (accepted gaps and decisions) and `decision_register.md` (the `DEC-*` decisions it recorded). | BA, tech lead | Never edit | `/self-review` (default mode) |
| `CHG-nnn/compositions/` | The same audit trail (`accepted_blocks.json`, `composition_report.md`, `regeneration_report.md`) for the agent paragraphs of the PRD of one change; `CHG-nnn/prd.md` shows them under "Agent Composition". | BA | Never edit | `/compose --change`, `/specs --change` |
| `CHG-nnn/specs.md` | The specification of a change by functionality: one `FUN-nn` section per surface with eight blocks of registered data (`sin dato registrado` when there is none), the traceability table and the preserved behavior. The sources it cites show as `F-nn` and the file name, never a path of the machine. | Coding agents, tech lead | Never edit (no guard covers this sub-folder) | `/specs --change CHG-nnn` |
| `CHG-nnn/<rN>/` | The units one release of the change's series owns (`specs.md`, `units/SPEC-U-nnn.md`, same ids as the change's); what an earlier closed release delivered reads as preserved behavior. | Coding agents, tech lead | Never edit (no guard covers this sub-folder) | `/specs --change CHG-nnn --release rN` |
| `<rN>/` | The same files derived for one release. | | Never edit | `/specs --release rN` |

Agent paragraphs accepted through `/compose` appear in the PRD under "Agent Composition" with `Origin: agent`; they are re-applied when `/specs` regenerates, or dropped with a reason if their citation disappeared.

## `3_deliverables/backlog`: epics and stories

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `BACKLOG.md` | The board: totals, roll-up by epic, stories grouped by status. | BA, PM | Never edit (hook) | `/backlog`, `/story-status`, `/backlog-status` |
| `EPIC-001.md` | The main epic with its story map and embedded stories (narrative, Given/When/Then criteria, Definition of Ready and Done, retrieval plan). | BA, reviewers | Never edit (hook) | `/backlog`; `/refine-backlog` adds an "Agent Backlog Refinements" section |
| `EPIC-002-cross-cutting-enablers.md` | Optional epic for concrete cross-cutting foundations (shared UI structure, authentication, persistence, integration contracts). Only created when evidence names such work. | Tech lead | Never edit (hook) | `/backlog` |
| `US-NNN.md` | One file per story, with lifecycle `status` and `owner` in the frontmatter. | Coding and test agents | Never edit (hook); change status with `/story-status` | `/backlog`, `/story-status`; `/refine-backlog` adds an "Agent Backlog Refinements" section to each story it targets; `/implementation-feedback` updates the Definition of Done items |
| `SLICE-PLAN.md` | Implementation order: enabler phase, waves, checkpoints. | Delivery, planning agents | Never edit (hook) | `/backlog` |
| `status_log.md` | Append-only log of story status changes. | PM | Never edit | `/story-status` |
| `acceptance_criteria_deltas.md` | Differences between the criteria frozen at `Ready` and the regenerated ones, and, for a story that a new answer to the same question replaced, its criteria against those of the story that replaces it (change `replaced`). | BA | Never edit | `/backlog` |
| `acceptance_evidence/` | Evidence files attached to support a `Done` transition. | QA | Never edit | `/story-status --evidence` |
| `refinements/` | Audit trail of agent backlog refinements: submitted JSON, `accepted_refinements.json`, `refinement_report.md`. `/backlog` renders the accepted refinements again; one whose story no longer exists is named in `rerender_report.md` in this folder (and in a warning on stderr), and the file goes away once nothing is left over. | BA | Never edit | `/refine-backlog`; `rerender_report.md` by `/backlog` |
| `CHG-nnn/refinements/` | The audit trail of agent refinements of the stories of one change (submitted JSON, `accepted_refinements.json`, `refinement_report.md`, and `rerender_report.md` when `/backlog --change` could not render one again); the project's `refinements/` is not touched. | BA | Never edit | `/refine-backlog --change`; `rerender_report.md` by `/backlog --change` |
| `CHG-nnn/SLICE-PLAN.md` | Implementation order of one change: enablers of new surfaces first, then the waves of its stories. The project's `SLICE-PLAN.md` is not touched. | Delivery, planning agents | Never edit (no guard covers this sub-folder) | `/backlog --change CHG-nnn` |
| `CHG-nnn/<rN>/` | `stories.md`, the index of the stories of one release of the change's series (their ids, each linked to its `US-nnn.md`; never copies), and its `SLICE-PLAN.md`; the stories themselves live only at `US-nnn.md`, and `EPIC-CHG-nnn.md` lists every derived release. | Delivery, planning agents | Never edit (no guard covers this sub-folder) | `/backlog --change CHG-nnn --release rN` |
| `<rN>/` | The same files derived for one release. | | Never edit | `/backlog --release rN` |

Valid story statuses are `Draft`, `Ready`, `In Progress`, `In Review`, `Done`, `Blocked` and `Stale`. Only `/story-status` changes them.

## `3_deliverables/tests`

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `TC-NNN.md` | A generated test-case set linked to a story. | Never edit | `/quality` |
| `backlog_readiness_audit.md` | Per-story INVEST and SPIDR checks with a non-blocking verdict. | Never edit | `/quality` |
| `<rN>/` | The same for one release. | Never edit | `/quality --release rN` |
| `CHG-nnn/` | The same for the stories of one change (`TC-nnn.md`, `backlog_readiness_audit.md`), in the change's language; its verdict is kept in the change's record. | Never edit | `/quality --change CHG-nnn` |

## `3_deliverables/traceability`

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `traceability_matrix.md` | Table of source-to-target links. | BA, auditors | Never edit | `/trace`, and after every mutating command |
| `traceability_graph.md` | The graph as a Mermaid diagram. | BA, auditors | Never edit | `/trace`, and after every mutating command |
| `traceability_graph.json` | The graph itself: nodes and edges. | Tools, `/health` | Never edit | Every mutating command |
| `health_report.md` and `.json` | The health verdict and findings: stale artifacts, hand edits, missing evidence. | Everyone | Never edit | `/health` |
| `command_protocol_log.md` | The last 25 project commands in plain text (`/init`, `/doctor` and `/dashboard` are not logged). | Humans | Never edit | Every project command |
| `retired_ids.json` | Ids that were retired and must not be reused. | Sentinel | Never edit | ID allocation |
| `id_registry.json` | The ids handed out in a workspace that has a change, so that no id is used twice. | Sentinel | Never edit | `/specs --change`, `/backlog --change` |
| `<rN>/` | The same for one release. | | Never edit | `/trace --release rN` |

See [Traceability and memory](17-traceability-and-memory.md) for how the graph is used.

## `1_sources`: controlled change

`/sync` never writes at the top of this folder. It puts each change it brings in, with its report, in one of the four sub-folders below, chosen from the source path: `01_meetings/` when the path contains `meeting` or `minuta`, `02_mail_slack/` for `mail` or `slack`, `00_client_responses/` for `interaction`, `client` or `response`, and `03_domain_updates/` otherwise (also for a path under a technology, design or quality context folder). `/init` creates the four sub-folders.

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `<sub-folder>/[source].md` | The redacted copy of a change (a meeting note, an email, a domain update). A `.txt`, `.html` or `.htm` file keeps its extension. | Never edit | `/sync` |
| `<sub-folder>/[source]_impact_report.md` | What the change touches: impacted nodes, new gaps, closed gaps detected again (they stay closed), impacted knowledge units, stale downstream artifacts. Read it before regenerating anything. | Never edit | `/sync` |
| `<sub-folder>/[source]_interaction_digest.md`, `<sub-folder>/[source]_gap_response_proposed.md` | With `--digest`: the structured digest of the interaction, and a response file whose every entry is `PROPOSED`. Review it, change the status of what is confirmed, and pass it to `/resolve-gaps`. Section (a) adds "Lines that matched a gap already closed:" only when a line matched one; it is never a candidate answer. | Never edit the digest; work on a copy of the proposed response | `/sync --digest` |
| `metabolism_log.md` | Append-only log of sync events and follow-up actions. | Never edit | `/sync` |
| `00_client_responses/` | Answered gap documents, with one `[source]_gap_resolution_report.md` each (closed, answered, partial, still open); also the answer files `/ingest --replace` asks you to re-apply. | Never edit | `/resolve-gaps`, `/sync` |
| `01_meetings/`, `02_mail_slack/`, `03_domain_updates/` | Where `/sync` stores the changes it brings in. You may also drop a file here and run `/sync PROJECT_ID` without `--source`; the scan picks it up. | Never edit what `/sync` wrote | `/sync`; you may add files |
| `04_regeneration/regen-NNN-*.md` | What changed when `/specs` or `/backlog` regenerated an artifact. Each change is marked `ADDED`, `MODIFIED` or `REMOVED`. | Never edit | `/specs`, `/backlog` |
| `05_implementation_feedback/feedback_report.md` | Accepted and rejected findings from implementation, plus the archived JSON. Accumulates: it lists the findings of every file, one section per file (one file: one table; findings recorded before 0.44.0 appear under "unknown origin (before 0.44.0)"). In a series: `05_implementation_feedback/<rN>/feedback_report.md`. | Never edit | `/implementation-feedback` |
| `source_log.md` | The source registry: one `F-NN` row per source with authority, supersession and impact matrix. Known limit: the authority follows the folder the file came from, not its type; a file outside the known folders is `unclassified` until `/sync` or `/sources --id F-NN --authority KIND` sets it. A source outside the working folder shows as `F-NN` and its file name, never a path of the machine. | Never edit; use `/sources` | `/sources`; `/ingest` and `/sync` add rows |
| `closing_report.md` | The closing report of the source registry. | Never edit | `/sources --report` |

## `.sentinel/cache/packs`: derived packs, requests, exports, views

Most of this folder is regenerable. Packs are retrieval snapshots for agents and are described in [Traceability and memory](17-traceability-and-memory.md).

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `specs_generation.json`, `backlog_generation.json` | The focused retrieval used to draft the PRD and the backlog. The Markdown artifacts (`prd.md`, `specs.md`, `EPIC-*.md`, `US-*.md`) do not quote its hits: the hits stay here. | Disposable | `/specs`, `/backlog` |
| `implementation_readiness.json` | Per-story handoff for coding agents: readiness, required domains, execution contract. | Disposable | `/backlog` |
| `slice_plan.json` | Machine-readable mirror of `SLICE-PLAN.md`. | Disposable | `/backlog` |
| `assumptions_projection.json` | The unresolved assumptions as JSON. | Disposable | `/assume`, and `/backlog` (a project that never used `/assume` still gets it) |
| `discovery_focus.json`, `sync_focus.json` | Pointer-only packs for discovery and sync. | Disposable | `/ingest`, `/sync` |
| `<workflow>.json` | A pack you asked for with `/retrieve --write-pack`. | Disposable | `/retrieve` |
| `requests/*_context_request.md` | Requests for technology, design, quality, frontend and backend context, with cited candidate options. | Never edit | `/context-request --domain` |
| `requests/ctx_lifecycle.json` | State of each request (`active`, `answered`, `closed`, `obsolete`). Only a status change writes it: `/context-request --domain` does not. | Never edit | `/context-request --id --status` |
| `exports/` | Shareable copies made by `/export`, stamped as draft until `--final`. Formats: `md`, `mdx`, `interview`, `faq`. For a change whose final brief is sealed and still current, a plain `/export --artifact brief --change` writes `CHG-nnn-project-brief-draft.md` and leaves the sealed `CHG-nnn-project-brief.md` as it is. | Disposable | `/export` |
| `views/*.html` | The HTML views of `/view`. See [Artifact views](06-deliver-and-follow.md). | Disposable | `/view` |
| `<rN>/` (including `<rN>/views/`) | Packs and views of one release. | Disposable | Commands with `--release rN` |
| `synthetic/` | Synthetic datasets for testing. Git-ignored. | Disposable | The handoff-datasets skill |

> [!NOTE]
> `/export` copies a source artifact into `exports/`. `--final` refuses while pending marks remain. `--format mdx` writes a local folder (`prd-mdx/index.mdx`, `blocks.json`, `README.md`) for teams that already run an offline MDX renderer; regenerate it, never edit it. See `/export` in the [command reference](16-command-reference.md).

## `.sentinel/cache/memory`

The local retrieval index: `lance/` (table `ba_memory`), `memory.json` (the JSON fallback and audit copy) and `artifact_manifest.json`. It is a search aid and never the source of truth. It is git-ignored; after a clone or a pull, run `/reindex PROJECT_ID`. Details in [Traceability and memory](17-traceability-and-memory.md).

## Outside the workspace

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `dashboard.html` (the folder you run `/dashboard` from) | The portfolio dashboard across all workspaces. Git-ignored in a clone. | Disposable | `/dashboard`; see [Dashboard](06-deliver-and-follow.md) |
| `input/` | Optional drop folder for evidence and answered gap documents. | Edit freely | You |

## Next

- [Traceability and memory](17-traceability-and-memory.md): how the graph, the index and the packs fit together.
- [Artifact views](06-deliver-and-follow.md) and [Dashboard](06-deliver-and-follow.md): read artifacts in the browser.
- [Workflows](00-user-guide.md): what to do in each situation.

---

## Developer appendix

For people who consume Sentinel output from code or from a coding agent. Nothing here is needed to use Sentinel.

### `state.json`

`schema_version` is `1`. A `state.json` with a newer schema is refused (exit code 3) and left untouched. A workspace from 0.9.0 (no `schema_version`) is migrated once by the first command that opens it, after a backup to `.sentinel/state.json.bak-0.9.0`; the old in-file command log moves to `.sentinel/command_log.jsonl`.

Before each update the previous `state.json` is copied to `.sentinel/state.json.bak` (one copy, replaced each time). A missing `state.json` is never rebuilt on a workspace that has a backup or artifacts, and a `state.json` that does not parse is never overwritten: both stop the command with exit code 3, naming the file and the restore step.

Durable fields (cannot be rebuilt):

| Field | Meaning |
|---|---|
| `project_id`, `phase`, `health`, `created_at`, `updated_at` | Identity and position. |
| `artifacts` | Pointers to artifacts, stored relative to the workspace. |
| `project_language`, `privacy_mode`, `readiness_stage` | Settings and stage. |
| `brief_settings` | `brief_version`, plus the profile, genesis and validation direction you confirmed with `/brief`. |
| `story_lifecycle`, `story_gates`, `story_quality`, `story_acceptance_evidence` | Story status and owner, latest DoR/DoD evaluation, latest `/quality` score, attached evidence. |
| `acceptance_criteria_freezes` | Criteria frozen when a story reached `Ready`. |
| `implementation_feedback` | Open downstream findings that may stale stories or block DoD. |
| `artifact_hashes` | sha256 of the governed artifacts, refreshed for each artifact a mutating command writes. `/health` compares it with current bytes to flag hand edits. |
| `derived_source_fingerprints` | For `specs` and `backlog`, the hash of the sources they were generated from. `/health` uses it to flag drift. |
| `last_gap_resolution_id`, `last_knowledge_metabolism`, `last_*_source` | Pointers to the latest runs. |
| `migrated_from` | Set when a 0.9.0 workspace was migrated. |

Derived fields live in `.sentinel/derived/state.json` and are merged on read: `gap_counts`, `maturity_metrics`, `prd_section_readiness`, `backlog_rollup`. Deleting that file loses nothing a command does not rebuild.

`.sentinel/command_log.jsonl` has one JSON object per line.

### JSON contracts

| File | Shape, in short |
|---|---|
| `knowledge_state.json` | `units[]` with `status`, `evidence`, `links`, `valid_at`, `invalid_at`; append-only `invalidated_units` (with `superseded_by`) and `promotion_events`. The ledger is rebuilt from source tables; `as_of` and `lineage` queries are derived from it. |
| `development_readiness.json` | `cells` per area and lens (`status`, `evidence`, `links`, `score`), `summary` with scores and the Crystallization Gate verdict, and `unit_implementability` per `RU-*` and lens (`OPEN`, `DEFERRED_TO_CONTEXT`, `CONFIRMED`). |
| `specs_generation.json` | Per-section retrieval with plan metadata (`query`, `filters`, `limit`, `budget_chars`, `lenses`, `source_sections`), results with `read_plan` anchors, `coverage_map` and `coverage_score`. |
| `backlog_generation.json` | Aggregate `sections`, `domain_context_coverage`, and `per_story.US-NNN` mini-contexts. |
| `implementation_readiness.json` | Per story: verdict `ready` or `needs-context`, dependencies, required domains, `execution_contract` with `anchor` pointers, retrieval plan, validation contract (fail-to-pass, pass-to-pass, evidence), blast radius; a domain-context snapshot hash; `stale_spec_units` after a `/specs` regeneration; optional `task_seed_contract`. |
| `slice_plan.json` | `phases.enabler_phase`, `phases.implementation_waves`, `phases.positions`, `checkpoints`, `handoff_packs.US-NNN`. |
| `assumptions_projection.json` | Rows with status `ASSUMED`: `id`, `statement`, `risk`, `owner`, `closes_gap`, `basis_quote`, plus counts. |
| `source_manifest.json` | `sources` keyed by path: `hash`, `status`, `event_id`, `last_seen_at`, `last_processed_at`. |

Every generated file cites paths as `workspaces/<PROJECT_ID>/...` from the repository root; stored graph and memory paths are relative to the workspace. See [Traceability and memory](17-traceability-and-memory.md).

### Delta vocabulary

Regeneration and delta reports use a closed set of markers: `ADDED`, `MODIFIED`, `REMOVED` (and `UNCHANGED` in full snapshots). The spec-unit delta (`regen-NNN-spec-units-delta.md`), the requirement-unit delta and the acceptance-criteria delta all use it.

### Memory internals

Chunk fields, embedders, ranking and the retrieval eval harness are described in the developer section of [Traceability and memory](17-traceability-and-memory.md#developer-notes-memory-internals).

<!-- inc9b-split -->

## Concepts

### Governed artifacts

Some files may only change through a Sentinel command, because other files are built from them. They are called **governed artifacts**:

| File | Written by |
|---|---|
| The gaps list (`2_work/gaps.md`) | `/ingest`, `/gaps`, `/resolve-gaps` and others |
| The requirements (`3_deliverables/brief/requirements.md`) | `/ingest`, `/resolve-gaps` |
| The brief (`3_deliverables/brief/project-brief.md`) | `/brief`, `/resolve-gaps`, `/maturity` |
| The PRD and specs (`3_deliverables/specs`, top level) | `/specs` |
| The backlog (`3_deliverables/backlog`, top level) | `/backlog`, `/story-status` |

In Claude Code, an AI assistant that tries to edit one of these files by hand is stopped and told which command owns it. Kilo Code stops it with permission rules; on Codex nothing stops it. If someone edits one another way, `/health` reports it.

> [!IMPORTANT]
> Never hand-edit a governed artifact. If something in it is wrong, fix the cause (the evidence or the answer) and run the command that owns the file again.

### What you may edit

| You may | You may not |
|---|---|
| The project settings in `sentinel.config.yaml` (domains, gate thresholds, language, privacy scan) | Any governed artifact (see the table above) |
| Your own files in `input/` before you load them | `state.json`, the `.sentinel/` folder, the traceability files |
| Bring in the first request with `/ingest`, and every later file (context, prototypes, notes) with `/sync --source` | Drop files into `1_sources` by hand and leave them: until `/sync` picks them up, they skip secret masking, the source list and the contradiction checks |

## Workspace shape

Where the files of one project live, with what each folder holds:

```text
workspaces/ALTA_PROV/
  1_sources              the evidence: the request and every file you load (secrets masked)
  2_work        the gaps, seeds, decisions, multi-lens review, maturity report
  3_deliverables/brief     the requirements and the project brief (and releases, prototypes)
  3_deliverables/specs            the PRD, the spec index and the spec units
  3_deliverables/backlog          epics, stories, the board BACKLOG.md and the build order SLICE-PLAN.md
  3_deliverables/tests          test cases and the story quality audit
  3_deliverables/traceability     the links between items, the health report, the command history
  1_sources          changes, client answers and their reports, implementation feedback
  .sentinel/cache/packs    focused bundles for AI assistants, exports, readable HTML views
  .sentinel/cache/memory      the search index (rebuilt from the files when needed)
  .sentinel/           working files: the lock, recomputed state, the command log
  state.json  sentinel.config.yaml  .gitignore
```

Every file is described in the [artifact reference](14-what-each-step-produces.md).

### A project split into releases

When one brief is too big for one delivery, `/split` divides it into releases inside the same workspace. Nothing moves to another folder: each release gets a sub-folder next to the project-wide files.

```text
workspaces/ALTA_PROV/
  3_deliverables/brief
    project-brief.md       the whole project's brief
    series/                proposal, confirmed partition, index, release guide, scope changes
    r1/project-brief.md    release 1's brief
    r2/project-brief.md    release 2's brief
  3_deliverables/releases/R1/specs  3_deliverables/releases/R2/specs            /specs ALTA_PROV --release r1
  3_deliverables/releases/R1/backlog  3_deliverables/releases/R2/backlog        /backlog ALTA_PROV --release r1
  3_deliverables/releases/R1/tests  3_deliverables/releases/R1/traceability  .sentinel/cache/releases/r1/packs
```

1. `/split ALTA_PROV --assess` says whether a split is worth it; `--propose` stores a proposal; `--confirm` (with the names of the BA and the technical lead) compiles one brief per release.
2. Downstream commands take `--release rN`: `/specs`, `/backlog`, `/quality`, `/story-status`, `/view`, `/validate`, `/trace`, `/status` and `/next`. Their output goes to that release's sub-folder.
3. Without `--release`, a command works on the whole project.
4. `/split ALTA_PROV --close r1` closes a release once all its stories are Done, and unblocks the releases that wait for it.

The full flow is in [Workflows](09-big-changes-in-releases.md#1-ask-whether-to-split).

---

**Next:** [Flow and step matrix](15-flow-step-matrix.md) · [Guide index](00-user-guide.md)
