# Where everything lives

Tell the assistant: "Where do I put this file?", "What did that step write, and which file do I open first?" or "Can I edit this file?" It answers from the step you just ran. This page is the list behind that answer: the map of a project, every file and folder Sentinel creates inside a workspace, what it is for, who reads it, whether you may edit it, and which command writes it. Business analysts and product managers need the map, the step tables and the edit rules; developers will also want the [developer appendix](#developer-appendix) at the end. If your workspace was made by Sentinel 0.5x, start with [Coming from 0.5x](#coming-from-05x-old--new).

Terms such as gap, brief, spec unit, governed artifact or release series are defined in the [glossary](01-what-is-ignite-sentinel.md). Commands are described in the [command reference](16-command-reference.md). If a step does not write what this page says, see [When something went wrong](13-when-something-went-wrong.md).

## The map of a project

A workspace is organized by audience, in four doors: **what you give** (`1_sources/`), **what you review and answer** (`2_work/`), **what you deliver** (`3_deliverables/`) and **changes** (`4_changes/`, one folder per change with the same three doors inside). Sentinel keeps its own files in `.sentinel/`: `state/` is versioned and is the source of truth, `cache/` is git-ignored and can be rebuilt.

### The client level

Every project lives inside a client folder. `/init ALTA_PROV --client COMPRAS` creates `workspaces/COMPRAS/projects/ALTA_PROV/`; a project created without `--client` goes under the default client `_own`, so the walk in this guide (`/init ALTA_PROV`) works in `workspaces/_own/projects/ALTA_PROV/`. A project id stays unique across clients, and every command takes only the project id.

```text
workspaces/
  COMPRAS/                              a client (client id = folder name)
    CLIENT.md                           generated index of the client (with its library section)
    .gitignore
    .sentinel/state/client.json         what makes this folder a client
    library/                            documents shared by the client's projects (only /library writes here)
      1_sources/<kind>/                 the nine kind folders; each document is an L-NN row
      .sentinel/state/library_manifest.json   the L-NN registry
      .sentinel/cache/originals/        unredacted originals of redacted files, git-ignored, never leave the machine
    projects/
      ALTA_PROV/                        a project (below)
      ORDENES_COMPRA/
  _own/                                 the default client: projects created without --client
    projects/
      ALTA_PROV/
  _template/                            the versioned skeleton of a workspace (/doctor checks it); never a client
```

The client folder is the unit a team versions in git (see [Versioning your workspaces](20-appendix-customization-team.md#versioning-your-workspaces-in-git)). `_own`, `_template`, `projects` and `library` are reserved names. The client library (`library/`) holds the documents several projects share: you add them with `/library` and a project links one with `/sources --link L-NN` instead of copying it (see [the client library](#the-client-library)).

### The client library

`workspaces/<CLIENT>/library/` holds the documents that several projects of one client share, stored once: `1_sources/<kind>/` with the same nine kind folders as a project, and its own registry `.sentinel/state/library_manifest.json` whose rows are `L-NN`. Projects never write to it: only `/library` does (`--add` registers a document, `--promote PROJECT F-NN` moves a project source into it, `--version L-NN PATH` registers a new version). A project uses a library document by linking it: `/sources PROJECT --link L-NN` opens the project's own `F-NN` row pinned to the library file's hash (nothing is copied), and the project cites and indexes it like its own source. A library file the project did not link is never evidence for it, and one edited by hand is a candidate new version, not evidence, until you restore it or register it with `/library --version`. A new library version reaches each linked project as a candidate new version its BA confirms; if an older candidate is still pending in that project, only the newest stays pending and the older one is marked `superseded`. A binary document (a `.docx`) promoted into the library gets its text extracted on promote, redacted, at `library/.sentinel/state/extracted/L-NN.md`: that extraction is what linked projects cite, index and export, and a binary whose text holds a secret is refused (exit 3). A stale extraction stays in memory until `/reindex PROJECT --full`. `/export` copies the linked files to `<export folder>/linked/<kind>/` (a linked binary as its extraction, `<stem>.<L-NN>.md`) with a `linked/LINKED.md` index. `CLIENT.md` carries a library section listing the documents, the projects that link each and the pending versions. The original of a redacted library file stays in `library/.sentinel/cache/originals/` and never reaches memory, the knowledge base or an export. Do not edit anything under `library/` by hand. Reference: [`library`](16-command-reference.md#library).

### One project

```text
workspaces/_own/projects/ALTA_PROV/
  sentinel.config.yaml                  your settings (edit freely)
  .gitignore                            keeps .sentinel/cache/, 3_deliverables/views/*.html, 3_deliverables/synthetic/ out
  README.md                             generated index: what goes where, what exists, the next step
  1_sources/                            EVERYTHING YOU GIVE (your files, where you put them)
    request/                            the client's request
    answers/                            answer files to gaps (and the dated snapshots of answers given in 2_work/)
    meetings/                           transcripts, minutes
    conversations/                      BA and team notes; Slack, mail, Teams threads
    design/                             prototypes, system design, journeys, UX
    technology/                         as-is surveys, SAD, API contracts, data dictionaries, other technical
    regulations/                        laws, norms, standards
    product/                            business and product context, earlier briefs and plans
    quality/                            test strategy, NFRs, QA context
    (a file at the root of 1_sources/ is "unsorted": /status and /next ask for its kind)
  2_work/                               WHAT YOU REVIEW AND ANSWER
    gaps.md  decisions.md  contradictions.md  assumptions.md  stakeholders.md  identity_seeds.md
    requirement_maturity_report.md  requirement_units.md  lens_review.md  knowledge_state.md  ...
    crosses.md  crosses/  harvest/  extraction/  prototype/  series/  self_review/  compositions/  refinements/
    quality/backlog_readiness_audit.md  health/health_report.md  context_requests/  implementation_feedback/
    sources/source_log.md  sources/closing_report.md  sync_reports/  answer_reports/
    releases/R1/                        working files of one release of a series
  3_deliverables/                       WHAT YOU DELIVER
    brief/project-brief.md  brief/requirements.md
    releases/index.md  releases/release-guide.md
    releases/R1/project-brief.md  releases/R1/specs/  backlog/  tests/  traceability/  views/
    prd/prd.md
    specs/specs.md  specs/units/SPEC-U-nnn.md
    backlog/BACKLOG.md  EPIC-nnn.md  US-nnn.md  SLICE-PLAN.md  status_log.md  acceptance_criteria_deltas.md
    tests/TC-nnn.md
    traceability/traceability_matrix.md  traceability_graph.md
    prototype/manual.md
    views/*.html                        regenerable, git-ignored
    exports/                            md, mdx, interview, faq
    synthetic/                          handoff datasets, git-ignored
  4_changes/
    CHG-001/
      CHANGE.md                         generated: status, request, round, sources, close record
      1_sources/<kind>/                 documents of this change only
      2_work/                           the change's gaps, cross-reads, coherence, extraction, consolidation, sync report
      3_deliverables/                   the change's brief (and sealed/), PRD, specs, tests, exports, views
        backlog/                        EPIC-CHG-001.md, US-nnn.md, SLICE-PLAN.md while the change is open;
                                        /change --close moves the epic and the stories to the project backlog
  .sentinel/                            SENTINEL'S OWN (never edit)
    state/                              versioned: state.json, source_manifest.json, traceability_graph.json,
                                        id_registry.json, command_log.jsonl, the ledgers and JSON reports
                                        (discovery/, brief/, specs/, backlog/ ...), extracted/, changes/CHG-001/, releases/r1/
    cache/                              git-ignored: memory/, packs/, series/, originals/, themes/, hand_edits/,
                                        derived/, lock, the submitted agent analyses
```

`/init` creates the nine kind folders, `2_work/`, `3_deliverables/` and `4_changes/`, so you see where to drop; every other folder appears when a command first writes it. Four rules hold the layout together:

- **`1_sources/` is yours.** Sentinel writes there only to redact a secret in place, to copy once a file you passed from outside the workspace, to store the dated snapshot of answers you gave in `2_work/`, and to move a file when you ask (`/sources --id F-NN --kind KIND`, `/migrate`).
- **Only `1_sources/` is input.** The bare `/sync` scan and every "new file" check read only `1_sources/` (the project's and each change's). `2_work/`, `3_deliverables/` and `.sentinel/` are never read as a source.
- **The folder declares the kind.** A file in `1_sources/meetings/` is minutes; Sentinel stores the kind on the source row when it registers the file and never guesses it from the file name.
- **Markdown you read is in `2_work/` or `3_deliverables/`; JSON and logs are in `.sentinel/`.** When a table below names a `.json` next to a Markdown file, the JSON is in the matching sub-folder of `.sentinel/state/` (for example `2_work/knowledge_state.md` and `.sentinel/state/discovery/knowledge_state.json`).

## Step by step: what goes in, what comes out

Paths start at `workspaces/_own/projects/ALTA_PROV/`. The file in bold is the one to open first. The lists come from real runs of each command on a small Compras (supplier registration) project; a step can write more files than the ones named here, and the folder sections below describe every one. In the commands, `../compras/` is a folder of yours outside the Sentinel root: a file from there is copied once into its kind folder. Dropping the file into the kind folder yourself and passing that path (or, for `/sync`, running it with no `--source`) registers it where it is, with no copy.

### A new project

| Tell the assistant | Command | What goes in | What comes out |
|---|---|---|---|
| "Start a project called ALTA_PROV" | `/init ALTA_PROV` | Nothing. | The four doors and the nine kind folders, `.sentinel/state/state.json`, `sentinel.config.yaml`, `.gitignore`. |
| "Load the client's request" | `/ingest ALTA_PROV --source ../compras/request.md` | The request file. From outside the workspace it is copied once into `1_sources/request/`; a file already there is registered in place. | `1_sources/request/request.md`, **`2_work/gaps.md`**, the discovery records (`raw_input_digest.md`, `requirement_units.md`, `knowledge_state.md`, `lens_review.md` and others), `3_deliverables/brief/requirements.md`, `2_work/sources/source_log.md`. |
| "Confirm the brief settings" | `/brief ALTA_PROV --profile UI --genesis greenfield` | `gaps.md` and the sources. | **`3_deliverables/brief/project-brief.md`**, `.sentinel/state/brief/brief_compile_report.json`. |
| "Here are the client's answers" | `/resolve-gaps ALTA_PROV --source ../compras/answers.md` | An answers file you save yourself, never `gaps.md` itself. | `2_work/gaps.md` updated, `2_work/gap_resolution_log.md`, `.sentinel/state/discovery/development_readiness.json`, your file as a source in `1_sources/answers/answers.md` and its **`2_work/answer_reports/answers_gap_resolution_report.md`**. |
| "Prepare the PRD and specs" | `/specs ALTA_PROV` | The brief. | **`3_deliverables/prd/prd.md`**, `3_deliverables/specs/specs.md`, `3_deliverables/specs/units/SPEC-U-nnn.md`, `2_work/requirement_maturity_report.md`, `.sentinel/state/specs/specs_generation.json`. |
| "Prepare the backlog" | `/backlog ALTA_PROV` | `3_deliverables/specs/`. | **`3_deliverables/backlog/BACKLOG.md`**, `EPIC-001.md`, `US-nnn.md`, `SLICE-PLAN.md`; in `.sentinel/state/backlog/`: `backlog_generation.json`, `implementation_readiness.json`, `slice_plan.json`; `.sentinel/state/discovery/assumptions_projection.json`. |
| "Check the stories" | `/quality ALTA_PROV` | `3_deliverables/backlog/`. | `3_deliverables/tests/TC-nnn.md`, **`2_work/quality/backlog_readiness_audit.md`**. |
| "Is it ready to hand off?" | `/validate ALTA_PROV` | The backlog, the quality files, the traceability files. | No file of its own: it prints the findings. `/export` makes the files you hand over. |

If you answer in `2_work/` itself (you fill the answer fields of a copy of the interview script there and run `/resolve-gaps ALTA_PROV --source` on it), Sentinel stores a dated snapshot `1_sources/answers/<YYYY-MM-DD>-<name>.md` and registers that: a file under `2_work/` is never a source.

### A change to something already built

A change keeps all its material in `4_changes/CHG-nnn/`, with its own `1_sources/`, `2_work/` and `3_deliverables/`. The stories and the epic of a change live in `4_changes/CHG-nnn/3_deliverables/backlog/` while the change is open, tagged with their change; closing the change moves them into the project backlog (`3_deliverables/backlog/`). Sentinel assigns the id: the tables below show `CHG-001`, which is what a workspace that only holds changes gives its first one. Only `/ingest --change` takes a change number. Every event is numbered `EVT-nnn`, inside a change too: what `/sync`, `/story-status`, `/implementation-feedback`, `/resolve-gaps` and `/refine-backlog` record, a story marked `Stale` and a delta of acceptance criteria. So the first change of a workspace that ran the project flow is also `CHG-001`, and each new change takes the next number. A workspace written before 0.50.0 keeps the `CHG-nnn` ids its events took then: it stays valid, nothing is renumbered, and a new change never reuses one of those numbers. Read the id from the `/ingest --change` result or from `/next`, and use it wherever the commands below say `CHG-001`. The steps run in the order `/next ALTA_PROV --change CHG-nnn` gives them; the [flow and step matrix](15-flow-step-matrix.md) lists that order.

| Tell the assistant | Command | What goes in | What comes out |
|---|---|---|---|
| "This is a change to what we already have" | `/ingest ALTA_PROV --source ../compras/change-request.md --change` | The change request. | `4_changes/CHG-001/1_sources/request/change-request.md`, **`4_changes/CHG-001/2_work/gaps.md`**, `2_work/sources/source_log.md`. |
| "Here is the description of what is built" | `/sources ALTA_PROV --load ../compras/sad.md --role linea_de_base --change CHG-001` | The document of the system as it is. | `1_sources/technology/sad.md` (the project's, shared by its changes), a new `F-nn` row with the role `linea_de_base` for `CHG-001` in `2_work/sources/source_log.md`. |
| "Here are the answers to the open questions" | `/resolve-gaps ALTA_PROV --source ../compras/answers.md --change CHG-001` | Your answers file. | `4_changes/CHG-001/2_work/gaps.md` updated, your file in `4_changes/CHG-001/1_sources/answers/` and its `..._gap_resolution_report.md` in `2_work/answer_reports/`. |
| "Read the system code summary against the request" | `/harvest ALTA_PROV --source ../compras/harvest.md --change CHG-001` | The summary file the agent wrote. | `2_work/harvest/harvest.md`, `.sentinel/state/discovery/harvest.json`. |
| "Cross-check the request and the design" | `/cross ALTA_PROV --change CHG-001 --kind diseno --claims ../compras/cross-design.md` | The cross-read file, with verbatim quotes. | **`4_changes/CHG-001/2_work/crosses.md`**, your file under `4_changes/CHG-001/2_work/crosses/`, one JSON per kind in `.sentinel/state/changes/CHG-001/crosses/`. |
| "Check that the lenses agree" | `/self-review ALTA_PROV --crosses --change CHG-001` | The crosses and the request. | **`4_changes/CHG-001/2_work/coherence/view.md`**; with `--source`, also `coherence.md`. |
| "List every element of the request" | `/extract ALTA_PROV --change CHG-001` | The request. | `.sentinel/state/changes/CHG-001/extraction/inventory.json`, **`4_changes/CHG-001/2_work/extraction/proposals_template.md`**, `reading_plan.md`. |
| "Here is how each element is treated" | `/extract ALTA_PROV --change CHG-001 --proposals ../compras/proposals.md` | The proposals file, with quotes. | `proposals.json` and your file (under `submitted/`) in `.sentinel/state/changes/CHG-001/extraction/`, **`4_changes/CHG-001/2_work/extraction/review.md`**. |
| "Confirm the extraction" | `/extract ALTA_PROV --change CHG-001 --confirm all` | The proposals. | The confirmed rows in `4_changes/CHG-001/3_deliverables/brief/requirements.md`. |
| "Compile the brief of the change" | `/brief ALTA_PROV --change CHG-001` | The extraction, the gaps, the crosses. | **`4_changes/CHG-001/3_deliverables/brief/project-brief.md`**, `.sentinel/state/changes/CHG-001/brief/change_brief_report.json`, `4_changes/CHG-001/2_work/consolidation_control.md`. |
| "Consolidate the brief" | `/extract ALTA_PROV --change CHG-001 --consolidate ../compras/consolidation.md` | The replacement texts, with quotes. | `.sentinel/state/changes/CHG-001/extraction/consolidation.json`; confirm each one with `--confirm-replacement`. |
| "Seal the brief" | `/export ALTA_PROV --artifact brief --change CHG-001 --final` | The brief of the change, its seal. | **`4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md`**. |
| "Prepare the specs of the change" | `/specs ALTA_PROV --change CHG-001` | The brief of the change. | **`4_changes/CHG-001/3_deliverables/specs/specs.md`**, `4_changes/CHG-001/3_deliverables/prd/prd.md`, `specs/units/SPEC-U-nnn.md`, `.sentinel/state/changes/CHG-001/specs/change_specs_report.json`. |
| "Prepare the stories of the change" | `/backlog ALTA_PROV --change CHG-001` | `4_changes/CHG-001/3_deliverables/specs/`. | `4_changes/CHG-001/3_deliverables/backlog/EPIC-CHG-001.md`, `US-nnn.md` (tagged with the change) and `SLICE-PLAN.md`, `.sentinel/state/changes/CHG-001/backlog/` (`backlog_generation.json`, `backlog_report.json`, `slice_plan.json`). |
| "Check the stories of the change" | `/quality ALTA_PROV --change CHG-001` | The stories of the change. | `4_changes/CHG-001/3_deliverables/tests/TC-nnn.md`, **`4_changes/CHG-001/2_work/quality/backlog_readiness_audit.md`**. |
| "Close the change" | `/change ALTA_PROV --close CHG-001 --by "María"` | The five gates (quality, gaps, sources, impact, seal). | The close record in **`4_changes/CHG-001/CHANGE.md`**, the sealed brief, the epic and stories now in `3_deliverables/backlog/` (tagged `change: CHG-001`), `BACKLOG.md` refreshed; the change is read-only. |

### Looking at things without changing them

`/status`, `/next` and `/validate` do not rewrite any artifact. In a real run on a workspace with a change, each one only added to `.sentinel/state/command_log.jsonl` and `.sentinel/state/command_protocol_log.md` and updated `.sentinel/state/state.json` (its `last_command`; the previous copy stays in `.sentinel/state/state.json.bak`). `/view` writes only the HTML view it was asked for, in `3_deliverables/views/` (in `4_changes/CHG-nnn/3_deliverables/views/` with `--change`). `/dashboard` is not logged and touches nothing in any workspace: it writes only its own `dashboard.html`.

## Files of a change (`CHG-nnn`)

A change keeps its files in `4_changes/CHG-nnn/`. The tables below list what a full change wrote in a real run (a workspace that only holds changes, so the change was `CHG-001`), folder by folder. The last-but-one column tells you what to do with each file: **Read** it, **Answer** through it (never type into the file; answer in a response file and run the command), or **Ignore** it (internal records Sentinel reads, not you). The JSON records of a change are in `.sentinel/state/changes/CHG-nnn/`, and the analyses you submitted are kept in `.sentinel/cache/changes/CHG-nnn/`. Inside these folders an `EVT-nnn` names an event of the change (a round of answers, a refinement), never another change.

> [!NOTE]
> The change's questions, brief, PRD and specs are governed artifacts too (see the note on governed artifacts below): answer through `/resolve-gaps --change CHG-nnn` and fix the brief through its evidence, not by hand. A hand edit is flagged by `/health` and blocks `/change --close` until the owning command runs again.

**`4_changes/CHG-nnn/1_sources`**

| File | What it is | What to do | Written by |
|---|---|---|---|
| `request/` | The change request. A file here gets the role `pedido` when it is registered. | Add files; do not rewrite registered ones | `/ingest --change`, `/sources --load --role pedido --change`, or you |
| `design/` | The design of what is new, when it belongs only to this change. A file here gets the role `diseno_nuevo` when it is registered. | Add files; do not rewrite registered ones | `/sources --load --role diseno_nuevo --change`, or you |
| `answers/` | The answer files of the change. | Add files | `/resolve-gaps --change`, or you |
| the other kind folders | Any other document that belongs only to this change. No role until `/sources --id F-NN --role ROLE` gives it one. | Add files | You |

The baseline (`linea_de_base`) and an earlier plan (`plan_previo`) of a change usually live in the project's `1_sources/technology/` and `1_sources/product/`, shared by every change: `/sources --load PATH --role ROLE --change CHG-nnn` records the role for that change without copying the file.

**`4_changes/CHG-nnn/2_work`**

| File | What it is | What to do | Written by |
|---|---|---|---|
| `gaps.md` | The open and closed questions of the change. | **Answer** through a response file and `/resolve-gaps --change` | `/ingest --change`, `/resolve-gaps --change`, `/cross`, `/harvest --change`, `/gaps --change` and the other commands that add questions |
| `crosses.md` | The report of the cross-reads of the request. | **Read** | `/cross`, `/harvest --change` |
| `crosses/` | Your claims files as submitted (one JSON per kind of cross-read is in `.sentinel/state/changes/CHG-nnn/crosses/`). | Ignore | `/cross` |
| `coherence/view.md`, `coherence/coherence.md` | The request by lens, and what the lens review found. | **Read** | `/self-review --crosses --change` (`view.md` and `checks.json` are also written by `/cross --accept-new`) |
| `extraction/review.md` | The proposals waiting for your confirmation, flagged ones first. | **Read** | `/extract --change --proposals` |
| `extraction/proposals_template.md`, `reading_plan.md` | The worksheet the agent fills in, and the order to read the request. | **Answer** (the agent fills a copy of the template, outside the workspace) | `/extract --change` |
| `consolidation_control.md` | The sheet of request elements that still need a consolidated text. | **Read** | `/brief --change` |
| `series/split_assessment.md` | Whether the change is too big for one release. Only after you ask. | **Read** | `/split --assess --change` |
| `sync_report.md` | What a new source of the change touched, and the commands to run next. | **Read** | `/sync --change`, `/sources --superseded-by` |
| `challenge_report.md`, `scrutiny_report.md`, `agent_annotation_log.md`, `agent_sweep_log.md` | The adversarial reviews of the change. `/annotate --change` writes the two logs (the sweep log of the change appears only with `/annotate --change`). | **Read** | `/challenge`, `/scrutinize`, `/annotate` with `--change` |
| `assumptions.md` | The assumptions recorded for the change. | **Read** | `/assume --change` |
| `review/borde.md`, `review/decisiones.md` | The border of the change, and its decisions, in text. | **Read** | `/view --artifact borde` and `--artifact decisiones` with `--change`, and `/export` |
| `refinements/`, `compositions/`, `prototype/`, `quality/` | The reports of the change's refinements, PRD compositions, prototype readings and quality audit. | **Read** | `/refine-backlog`, `/compose`, `/prototype`, `/quality` with `--change` |

**`4_changes/CHG-nnn/3_deliverables`**

| File | What it is | What to do | Written by |
|---|---|---|---|
| `brief/project-brief.md` | The brief of the change. | **Read** | `/brief --change` |
| `brief/requirements.md` | The requirement rows (`REQ-EARS-nnn`) of the change. | **Read** | `/extract --change`, `/resolve-gaps --change` |
| `brief/sealed/CHG-nnn-project-brief.md` | The sealed final brief of the change; a plain `/export --artifact brief --change` writes the working copy `exports/project-brief-draft.md`. | **Read**; this is the one you hand over | `/export --artifact brief --change --final` |
| `releases/` | The release series of a change that was split: `index.md`, `release-guide.md`, `R1/project-brief.md` and the outputs of each release. | **Read** the guide, see [Release series](#release-series) | `/split --change` and the release commands with `--change` |
| `specs/specs.md` | The specification of the change by functionality. | **Read** | `/specs --change` |
| `prd/prd.md` | The PRD of the change. | **Read** | `/specs --change` |
| `specs/units/SPEC-U-nnn.md` | One unit per requirement. | Ignore | `/specs --change` |
| `backlog/SLICE-PLAN.md` | The build order of the change. | **Read** | `/backlog --change` |
| `tests/TC-nnn.md` | The test cases of the change's stories. | **Read** | `/quality --change` |
| `prototype/manual.md` | The user manual of the change's prototype. | **Read** | `/prototype --manual --change` |
| `exports/`, `views/` | Exports (the border, the decisions, the draft brief) and HTML views of the change. | **Read** | `/export --change`, `/view --change` |

**In the project folders**

| File | What it is | What to do | Written by |
|---|---|---|---|
| `4_changes/CHG-nnn/3_deliverables/backlog/EPIC-CHG-nnn.md` | The epic of the change, with its story map. After `/change --close` it is in the project `3_deliverables/backlog/`. | **Read** | `/backlog --change`; moved by `/change --close` |
| `4_changes/CHG-nnn/3_deliverables/backlog/US-nnn.md` | One file per story of the change; the story knows its change. While the change is open it is here, not on the project board; `/story-status` finds it by story id. After the close it is in `3_deliverables/backlog/`, tagged `change: CHG-nnn`. | **Read**; change its status with `/story-status` | `/backlog --change`; moved by `/change --close` |
| `3_deliverables/backlog/BACKLOG.md` | The board of the project backlog. It lists the stories of a change only after the close, when `/change --close` refreshes it. | **Read** | `/backlog`, `/change --close` |
| `4_changes/CHG-nnn/CHANGE.md` | Generated page of the change: status (`closed` after the close), request, sources and, once closed, the close record (date, who, what it supersedes with ids, deferred questions). | **Read** | `/change --close` and every command of the change |
| `.sentinel/state/discovery/glossary.json` | The domain glossary (project level). | Ignore | `/specs --change` |
| `.sentinel/state/backlog/backlog_generation.json`, `implementation_readiness.json` | The project-level copies that `/backlog --change` also writes. | Ignore | `/backlog --change` |
| `.sentinel/state/id_registry.json` | The ids handed out so far. | Ignore | `/specs --change`, `/backlog --change` |

A project-level `2_work/agent_sweep_log.md` is written by `/self-review --crosses --change CHG-nnn --source FILE` (not a file of the change). The change flow has no export of its stories or its test cases, and no view of what changed in the specs, the PRD or the backlog: the files above are the main ones.

## Lifecycle map

Every project lives in `workspaces/<CLIENT>/projects/<PROJECT_ID>/`. The doors follow who the file is for, not the order of the work: you add to `1_sources/` at any time, Sentinel and you work in `2_work/`, and what is ready to hand over lands in `3_deliverables/`.

<!-- Diagram source: user_guide/images/artifact-lifecycle.mmd (re-render with tools/render_doc_diagrams.py) -->
![The work moves from what you give (1_sources) through what you review and answer (2_work) to what you deliver in 3_deliverables: the brief, the specs, the backlog and the tests, each with the commands that write it, while the changes (4_changes/CHG-NNN), the traceability, .sentinel/state (versioned) and .sentinel/cache (git-ignored: search index, packs) are filled all along the way.](images/artifact-lifecycle.svg)

A new project moves through the files in this order: the request in `1_sources/request/`, discovery in `2_work/` (`gaps.md` first), the brief (`3_deliverables/brief/`), specs (`3_deliverables/prd/` and `3_deliverables/specs/`), backlog (`3_deliverables/backlog/`), quality (`3_deliverables/tests/`). Traceability (`3_deliverables/traceability/`), changes (`4_changes/`) and context packs (`.sentinel/cache/packs/`) are filled all along the way.

## Edit rules at a glance

Every artifact falls into one of three groups.

| Group | Meaning | What to do instead of editing |
|---|---|---|
| **Never edit by hand** | A governed or generated artifact. Sentinel rebuilds it from evidence; a hand edit is flagged, and copied to `.sentinel/cache/hand_edits/` before a command overwrites it. | Change the evidence and re-run the owning command. |
| **Edit freely** | You own it: `sentinel.config.yaml`, local themes, and `1_sources/`, where you drop every file you receive. A file you drop counts once Sentinel has registered it. | Edit it. After dropping files into `1_sources/<kind>/`, run `/sync PROJECT_ID` (without `--source`) so Sentinel registers them. Editing a registered file makes a candidate new version of its row, which `/status` and `/health` show. |
| **Disposable and regenerable** | A view, a cache or an index (everything in `.sentinel/cache/`). Safe to delete. | Re-run the command that builds it. |

> [!IMPORTANT]
> Five kinds of file are governed, in six patterns: `2_work/gaps.md`, `3_deliverables/brief/requirements.md`, `3_deliverables/brief/project-brief.md`, the top-level `3_deliverables/prd/*.md`, the top-level `3_deliverables/specs/*.md` and the top-level `3_deliverables/backlog/*.md`. What stops a hand edit depends on the tool you use:
>
> - **Claude Code:** the editor hook denies a hand write and names the command that owns the file.
> - **Kilo Code:** permission rules in `kilo.jsonc` stop the edit. It is not a hook, and the rules for `gaps.md` and `requirements.md` have not been watched live.
> - **Codex:** nothing stops the edit. The repository ships a guard script but does not register it with Codex, so only `/health` finds the edit, afterwards.
>
> The patterns match one folder level. Files in sub-folders (for example `3_deliverables/specs/units/`), release folders (`3_deliverables/releases/R<n>/`) and the files of a change (`4_changes/CHG-001/3_deliverables/specs/specs.md`, `4_changes/CHG-001/2_work/gaps.md`, `4_changes/CHG-001/3_deliverables/brief/project-brief.md`) are not stopped by any of these guards, and `/health` does not hash them. They are generated all the same: do not edit them.
>
> `/health` records a hash of the governed files and reports any hand edit made some other way. The hook, the Kilo rules and `/health` read one list in the runtime, so they always cover the same files.
>
> A hand edit of a watched file is never absorbed silently. The warning stays until the file is reverted or regenerated, and before a command may overwrite the edit Sentinel copies the file to `.sentinel/cache/hand_edits/<timestamp>-<command>/`. The command prints a `sentinel warning:` line when it changed the file, and `/health` keeps reporting the copy until you carry the change through the owning command or `/sync` and delete the copy.

How answers get in without hand-editing: client answers go through `/resolve-gaps`, new meeting notes and other later files through `/sync` (drop them into their kind folder and run a bare `/sync`, or pass them with `/sync --source FILE --kind KIND`), the first request through `/ingest`, and the registry through `/sources`. See the [workflows](00-user-guide.md).

## Workspace root

```text
workspaces/<CLIENT>/projects/<PROJECT_ID>/
  sentinel.config.yaml
  .gitignore
  README.md
  1_sources/  2_work/  3_deliverables/  4_changes/
  .sentinel/state/                (state.json, the registry, the graph, the command log, the JSON records)
  .sentinel/cache/                (memory/, packs/, series/ when you use release series, originals/, themes/ ...)
```

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `.sentinel/state/state.json` | Where the project is: phase, health, language, story status, gate results, file hashes, `layout_version`. | Every command, `/status`, the dashboard | Never edit by hand | Every mutating command (read-only commands still record `last_command`, and `/health` records the health); created by `/init` |
| `sentinel.config.yaml` | Project settings: language, privacy mode, gate thresholds, theme. | Every command | **Edit freely** | Created by `/init`; edited by you |
| `.gitignore` | Keeps regenerable paths out of git when you version the workspace. | git | Edit freely | Created by `/init` |
| `README.md` | Generated index of the workspace: the four doors, the kind folders with their source counts, unsorted files, deliverables and their status, the changes with their status, the next step. | You | Never edit | `/init`, `/migrate` and the commands that change what it lists |
| `.sentinel/cache/derived/state.json` | Counts and metrics Sentinel recomputes (gap counts, maturity metrics, backlog roll-up). | `/status`, the dashboard | Disposable | Every mutating command |
| `.sentinel/state/command_log.jsonl` | One line per project command that ran, append-only. `/init`, `/doctor` and `/dashboard` are not logged. | `/health`, admins, audits | Never edit by hand | Every project command |
| `.sentinel/cache/themes/<name>.json` | A look-and-feel theme for this workspace only. | `/view` | Edit freely | You; see [themes](20-appendix-customization-team.md) |
| `.sentinel/state/state.json.bak` | The previous `state.json`, copied before every state update. | You, to recover a deleted or damaged `state.json` | Leave alone; copy it over `.sentinel/state/state.json` to restore | Every command that updates the state |
| `.sentinel/cache/hand_edits/<timestamp>-<command>/` | A copy of each hand-edited governed file, made before a mutating command may change it. | You, to carry the edit through the owning command | Delete the copy once the change is carried through; `/health` warns until then | Every mutating command that finds a hand edit |
| `.sentinel/state/state.json.bak-0.9.0` | One-time backup made when a 0.9.0 workspace is upgraded. | Nobody, unless you roll back | Leave alone | The first command that opens such a workspace |
| `.sentinel/cache/lock` | The lock that makes a second command wait (exit code 6). | Sentinel | Never touch | Every project command, read-only ones included |
| `.sentinel/cache/series/r<n>/` | The mirror a command runs in when you pass `--release rN`. | Sentinel | Never edit by hand | Release commands |
| `.sentinel/cache/memory/` | The retrieval index. See [below](#sentinelcachememory) and [Traceability and memory](17-traceability-and-memory.md). | `/retrieve` | Disposable | `/ingest`, `/sync`, `/resolve-gaps`, `/self-review`, `/reindex`, and most commands that write an artifact (they index it as they write it) |
| `.sentinel/cache/originals/<F-NN>/` | The original of a file in `1_sources/` that Sentinel redacted in place because it held a secret. It never leaves your machine. | You, if you must see the original | Never commit, never share | Every command that registers a source |
| `.sentinel/state/extracted/<F-NN>.md` | The text extraction of a `.docx`, `.xlsx` or `.pptx` you dropped into `1_sources/` (the binary formats Sentinel reads; a PDF is not read), with the images of a `.docx` in `<F-NN>_media/`. Citations are checked against it, so it is versioned. | Sentinel, citations | Never edit | Every command that registers such a source |

### What the workspace `.gitignore` ignores

When you version a workspace in your own repository (see [repository and branching strategy](20-appendix-customization-team.md)), the generated `.gitignore` keeps out what can be rebuilt: `.sentinel/cache/` (the memory index, packs, release mirrors, local themes, the lock, and the unredacted originals), `3_deliverables/views/*.html` and `3_deliverables/synthetic/`, plus the views and synthetic data of a release or a change. Everything else stays tracked: your sources, the work files, the deliverables, the changes and `.sentinel/state/`. Lines you added yourself are kept when Sentinel adds its own.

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
```

There is no list of context folders any more: the memory domain of each source comes from its kind folder (see [`1_sources`](#1_sources-everything-you-give)).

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

## `1_sources`: everything you give

Everything the client or the domain teams gave you, as received, one folder per kind. The folder **is** the declaration of what the document is: it sets the authority the source has when two sources disagree, and the memory domain it is indexed under.

| Folder | What to drop there | Example (Compras) | Authority | Memory domain |
|---|---|---|---|---|
| `request/` | The client's request | `solicitud-alta-proveedores.md` | `client_document` | `product` |
| `answers/` | Answer files to gaps | the answered interview script | `client_document` | `product` |
| `meetings/` | Transcripts, minutes | `2026-11-10-steering.md` | `minutes` | `product` |
| `conversations/` | BA and team notes; Slack, mail, Teams threads | a mail thread with Purchasing | `interaction` | `product` |
| `design/` | Prototypes, system design, journeys, UX | `prototipo-alta.html` | `prototype` | `design` |
| `technology/` | As-is surveys, SAD, API contracts, data dictionaries | `sad-compras.md`, `api-proveedores.yaml` | `tech_lead` | `technical` |
| `regulations/` | Laws, norms, standards | the supplier registration regulation | `norm` | `compliance` |
| `product/` | Business and product context, earlier briefs and plans | the brief of release 1 | `client_document` | `business` |
| `quality/` | Test strategy, NFRs, QA context | `estrategia-pruebas.md` | `spec` | `quality` |
| (the root of `1_sources/`) | Anything not sorted yet | | `unclassified` (kind `unsorted`) | `product` |

How a file gets in:

- **Drop it in its kind folder and run `/sync PROJECT_ID`.** The file you dropped is the registered source: one file per source, no copy. `/ingest` does the same for the first request in `request/`, and `/resolve-gaps` for an answers file in `answers/`.
- **Or pass it from outside the workspace.** `/ingest` copies it into `request/`, `/resolve-gaps` into `answers/`, `/sync --source FILE --kind KIND` and `/sources --load FILE --kind KIND` into the folder you name. `/sync` refuses an outside file without `--kind` and lists the kinds. `/sources --load FILE --role ROLE --change CHG-nnn` uses the role's kind when you give no `--kind` (`pedido` → `request/`, `linea_de_base` → `technology/`, `plan_previo` → `product/`, `diseno_nuevo` → `design/`).
- **A file at the root of `1_sources/`** (or in a folder that is not a kind) registers as kind `unsorted`, authority `unclassified`. It is indexed, but left out of cross-reads and of precedence, and `/status` and `/next` ask for `/sources PROJECT_ID --id F-NN --kind KIND`, which moves it into the kind folder and keeps the old path on the row as an alias.
- A finer authority within a kind (an API contract in `technology/` is `api_contract`, an as-is SAD is `built`) is set with `/sources --id F-NN --authority KIND`. A role in a change (`linea_de_base`, `plan_previo`) stays on the row, not in the folder.

Raw input is evidence, not truth. Sentinel scans each file it registers for secrets. A secret is redacted **in place**: the file in `1_sources/` keeps the redacted text and the original moves to `.sentinel/cache/originals/<F-NN>/` (git-ignored, it never leaves your machine); the type, line and a hash of each secret go to `2_work/secret_alerts.md`, and the command result says so. A `.docx`, `.xlsx` or `.pptx` (the binary formats Sentinel reads; a PDF or an image is refused) stays as you dropped it; its text extraction is stored in `.sentinel/state/extracted/<F-NN>.md` and citations are checked against it. A binary that holds a secret is replaced in `1_sources/` by its redacted extraction `<name>.md`, and the binary moves to `.sentinel/cache/originals/<F-NN>/`. A file you edit after it was registered is a **candidate new version** of the same row, reported by `/status` and `/health`, never a new source.

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `<kind>/<file>` | A source you gave the project. | Add files; to change a registered file, save the new version and confirm it, or revert | You; Sentinel only for the cases listed in [the map](#the-map-of-a-project) |
| `request/<file>` copied by `/ingest` | The request you passed from outside the workspace, redacted. A `.md`, `.txt`, `.html` or `.htm` file keeps its extension (`1_sources/request/prototype.html`); any other becomes `.md`, and a `.docx` also gets a `<name>_media/` folder. | Never edit; replace it only with `/ingest --replace` | `/ingest` |
| `.sentinel/state/source_manifest.json` | The source registry behind `source_log.md`: path, hash, kind, status, aliases, event id, timestamps. | Never edit by hand | `/ingest`, `/sync`, `/sources`, `/resolve-gaps` |

Two kinds of source row are Sentinel's own readings, not evidence: the cross-reads (`2_work/crosses/`) and the harvest (`2_work/harvest/`). They keep their `F-NN` row and are listed apart, as "Sentinel readings". The analyses agents submit to `/annotate`, `/challenge`, `/scrutinize`, `/extract`, `/compose` and `/refine-backlog` are kept in `.sentinel/cache/` and never get a row.

## `2_work`: what is known and what is missing

This folder holds the understanding Sentinel builds from the evidence. Start with `gaps.md`. The JSON files named below are in `.sentinel/state/discovery/` unless the row says otherwise.

### Start here

| File | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `gaps.md` | Questions the evidence leaves open, one section per gap, with why it matters, what answering it unblocks, the expected answer format and blank response fields. | You; the client and domain owners get the interview export | Never edit by hand (blocked by the hook, watched by `/health`); write answers in a separate response file for `/resolve-gaps` | `/ingest`, `/annotate`, `/challenge`, `/scrutinize`, `/harvest`, `/sync`, `/self-review`, `/resolve-gaps`, `/gaps` |
| `requirement_maturity_report.md` | Verdict: `READY_FOR_SPECS` or `BLOCKED`, and why, with the Domain Readiness table. It does not hold the readiness matrix: that is `development_readiness.json` below. | BA, PM | Never edit | `/maturity`; `/specs` and `/backlog` run it again |
| `assumptions.md` | Register of assumptions a BA took on knowingly, with owner, risk and the quote that justifies them. Each submitted JSON is kept in `.sentinel/cache/assumptions/`. | BA, PM, reviewers | Never edit | `/assume` |
| `stakeholders.md` | Who answers for which lens. Used to route gaps to people. | BA | Never edit by hand; use `/stakeholders --add` | `/stakeholders` |

`gaps.md` is your working ledger, not a client document: send the client the interview script (`/export --artifact gaps --format interview`), which shows plain questions without lens, severity or internal labels and keeps each `### GAP-…` reference. Each gap has a lens, a severity (`critical`, `high`, `medium`, `low`) and a status: `OPEN`, `ANSWERED`, `PARTIALLY_CLOSED` or `CLOSED`. The `Origin` column says who raised it: `checklist` (the deterministic checks of `/ingest` and the brief compiler), an agent pass (`agent` for `/annotate` and `/sync --analysis`, `challenge`, `scrutiny`, `implementability-probe`, `anchor-review`, `self-review`, `sufficiency`, `cross-review`), `harvest`, `sync` (a gap a `/sync` change raised), `split`, `contradiction` and `cited_not_delivered` (two sources disagree, or a source cites a document nobody delivered), or `injection_signal`. Only gaps from an agent pass take a `/gaps --disposition`. The `Unit` column names the requirement unit (`RU-*`) it belongs to. Save the answered script into `1_sources/answers/` and run `/resolve-gaps`.

### Supporting records

| File | Purpose | Edit rule | Written by |
|---|---|---|---|
| `raw_input_digest.md` | Short summary of each ingested source. | Never edit | `/ingest` |
| `source_synthesis.md` | Per-source synthesis with verbatim citations, before cross-source review. Not indexed in memory. | Never edit | `/ingest` |
| `requirement_units.md` | Index of cited requirement units (`RU-*`), the anchors discovery works on. | Never edit | `/ingest` |
| `requirement_unit_deltas.md` | What was added, modified or removed when the primary requirement is replaced. Only after `/ingest --replace`. A signal, it never changes gaps. | Never edit | `/ingest` |
| `identity_seeds.md` | Atomic project truths and pending truths with origin and lens. | Never edit | `/ingest`; `/resolve-gaps` and `/sync` add confirmed answers |
| `decisions.md` | Decisions taken or pending. The confirmed answers sit in one "Gap Resolution Decisions" table (`Decision ID`, `Gap ID`, `Status`, `Decision`, `Decided by`, `Source`, `Kind`); `Decided by` is the answer's `Owner / source:` (empty in a log written before 0.54.0, which a new answer upgrades in place). | Never edit | `/ingest`; `/resolve-gaps` and `/sync` add confirmed answers |
| `knowledge_state.md` (and `knowledge_state.json`) | The ledger of what is `CONFIRMED`, `ASSUMED`, `OPEN` or `INFERRED`, by lens. | Never edit | `/ingest`, `/resolve-gaps`, `/sync` |
| `development_readiness.json` | The readiness matrix (development certainty): 16 areas by lens, plus per-unit implementability. Open it for the matrix; `requirement_maturity_report.md` only gives the verdict. | Never edit | `/maturity`, `/resolve-gaps` |
| `discovery_log.md`, `lens_review.md` | Multi-lens review of the evidence and the coverage checklist. | Never edit | `/ingest` |
| `gap_resolution_log.md` | Append-only history of `/resolve-gaps` runs. | Never edit | `/resolve-gaps` |
| `glossary.json` | The domain glossary that feeds the brief's glossary section. | Never edit | The brief compiler |
| `contradictions.md` (and `statement_ledger.json`) | Claims per source and the contradictions between sources. The brief v2 compiler reads the ledger. | Never edit | `/ingest`, `/sync` |
| `gap_elicitation.json` | The side record behind the response sections of `gaps.md`: per gap, its kind, closure reason, example answer, recommended option and any "meanwhile" assumption. | Never edit | Every command that rewrites `gaps.md` |
| `gap_round.md` | The next round of at most N questions, ordered scope, security and privacy, UX, technical, then severity, each with a recommended option. A planning aid for the BA; the interview export does not read it. | Never edit | `/gaps --top N` |
| `implementation_feedback_gaps.md` | The `GAP-FEEDBACK-*` gaps that `/implementation-feedback` runs opened from `gap` findings. They are not in `gaps.md`, `/resolve-gaps` does not close them and `/status` does not count them; in a series it is `2_work/releases/R<n>/implementation_feedback_gaps.md`; close one with a new feedback file that repeats its finding id and marks it `resolved`; the row stays, marked `RESOLVED` (see [`implementation-feedback`](16-command-reference.md#implementation-feedback)). | Never edit | `/implementation-feedback` |
| `change_candidates.json`, `change_analyses/` | The late-change candidates of `/sync --analysis` (each linked to its `GAP-CHG-*`) and a copy of each analysis file. | Never edit | `/sync --analysis`; `/gaps --disposition` on a `GAP-CHG` |
| `harvest/` (and `harvest.json`) | What `/harvest` read from an existing system: a registered Sentinel reading, not evidence. | Never edit | `/harvest` |
| `crosses.md`, `crosses/` | The cross-reads of the project request (only when it has elements with an id): the report `crosses.md` and the claims files as submitted; one JSON per cross-read is in `.sentinel/state/crosses/`. The questions they open are in `gaps.md` with their exact id. A project has no border, so it has no new-surface candidates. | Never edit | `/cross` |
| `extraction/` | The extraction of the project request, element by element (only when the request has rules, criteria, stories or decisions with an id): the worksheet, the reading plan, `review.md` and `retired_ears.md`, the EARS rows that left the table (rejected or replaced elements) so that no id is ever reused. The inventory, `proposals.json` and the verification samples are in `.sentinel/state/extraction/`. The same files as `4_changes/CHG-nnn/2_work/extraction/` of a change. | Never edit | `/extract` |
| `series/split_assessment.md` (and `.sentinel/state/series/split_assessment.json`) | Whether the brief should be split into releases. | Never edit | `/split --assess` |
| `secret_alerts.md`, `pii_report.md` | Redacted secrets (type, line, hash) and, if enabled, personal data findings. | Never edit | `/ingest`, `/sync`; secret alerts also `/resolve-gaps`, `/harvest` and the payload commands (`/annotate`, `/challenge`, `/scrutinize` and `/self-review` in every mode, `/compose`, `/assume`, `/refine-backlog`, `/implementation-feedback`, `--override`) |
| `injection_signals.md` | Text in a source or a payload that looks like an instruction to an agent, for BA review. | Never edit | `/ingest`, `/sync`, and the payload commands listed above |
| `migration_report.md` | Where `/migrate` moved (or would move) each file of a 0.5x workspace. Its JSON is `.sentinel/state/migration_report.json`. | Never edit | `/migrate` |
| `unmapped/` | Files `/migrate` found that its map does not cover; nothing is dropped. | Move each one to where it belongs | `/migrate` |

The change versions of these records (the change's `gaps.md`, `crosses.md`, `sync_report.md`, reports and logs) are in `4_changes/CHG-nnn/2_work/`; see [Files of a change](#files-of-a-change-chg-nnn).

### Records of the agent passes

Each pass writes one report. Passes with an archive folder below also keep the JSON the agent submitted: secrets redacted, injection-shaped lines as written, for your review. Every report, `gaps.md` and the sweep log show secrets redacted and those lines neutralized; secrets are logged in `secret_alerts.md` and flagged lines in `injection_signals.md`.

| Report | Archive folder | Written by |
|---|---|---|
| `agent_annotation_log.md` | `.sentinel/cache/annotations/` | `/annotate` |
| `challenge_report.md` | `.sentinel/cache/challenges/` | `/challenge` |
| `scrutiny_report.md` | `.sentinel/cache/scrutiny/` | `/scrutinize` |
| `implementability_probe_report.md` | `.sentinel/cache/implementability_probe/` | `/scrutinize --mode implementability-probe` |
| `anchor_review_log.md` | | `/scrutinize --mode anchors` |
| `sufficiency_log.md` | | `/self-review --sufficiency` |
| `cross_review_log.md` | | `/self-review --crosses` |
| `self_review/self_review_report.md` and `decision_register.md` (see [`3_deliverables/specs`](#3_deliverablesprd-and-3_deliverablesspecs)) | `2_work/self_review/` | `/self-review` (default mode) |
| `agent_sweep_log.md` | | Every agent pass: `/annotate`, `/challenge`, `/scrutinize` (all modes), `/self-review` (all modes) |
| `.sentinel/state/discovery/agent_dispositions.json` | | `/gaps --id GAP-X --disposition` |

All of them are append-only records of what the runtime accepted and rejected. Gaps raised this way carry the matching `Origin` in `gaps.md`. Never edit them.

### Sources, answers and later changes

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `sources/source_log.md` | The source registry: one `F-NN` row per source with its kind, authority, supersession and impact matrix; cross-reads and the harvest are listed apart as Sentinel readings. A source outside the working folder shows as `F-NN` and its file name, never a path of the machine. | Never edit; use `/sources` | `/sources`; `/ingest`, `/sync` and `/resolve-gaps` add rows |
| `sources/closing_report.md` | The closing report of the source registry. | Never edit | `/sources --report` |
| `answer_reports/<name>_gap_resolution_report.md` | One per answers file: closed, answered, partial, still open. | Never edit | `/resolve-gaps` |
| `sync_reports/<name>_impact_report.md` | What a later file touches: impacted nodes, new gaps, closed gaps detected again (they stay closed), impacted knowledge units, stale downstream artifacts. Read it before regenerating anything. | Never edit | `/sync` |
| `sync_reports/<name>_interaction_digest.md`, `sync_reports/<name>_gap_response_proposed.md` | With `--digest`: the structured digest of the interaction, and a response file whose every entry is `PROPOSED`. Review it, change the status of what is confirmed, and pass it to `/resolve-gaps`. Section (a) adds "Lines that matched a gap already closed:" only when a line matched one; it is never a candidate answer. | Never edit the digest; work on a copy of the proposed response | `/sync --digest` |
| `sync_reports/metabolism_log.md` | Append-only log of sync events and follow-up actions. | Never edit | `/sync` |
| `implementation_feedback/feedback_report.md` | Accepted and rejected findings from implementation (the archived JSON is in `.sentinel/state/implementation_feedback/`). Accumulates: it lists the findings of every file, one section per file (one file: one table; findings recorded before 0.44.0 appear under "unknown origin (before 0.44.0)"). In a series: `2_work/releases/R<n>/implementation_feedback/feedback_report.md`. | Never edit | `/implementation-feedback` |
| `.sentinel/state/regeneration/regen-NNN-*.md` | What changed when `/specs` or `/backlog` regenerated an artifact. Each change is marked `ADDED`, `MODIFIED` or `REMOVED`. | Never edit | `/specs`, `/backlog` |
| `context_requests/*_context_request.md` | Requests for technology, design, quality, frontend and backend context, with cited candidate options. | Never edit | `/context-request --domain` |
| `.sentinel/state/context_requests/ctx_lifecycle.json` | State of each request (`active`, `answered`, `closed`, `obsolete`). Only a status change writes it: `/context-request --domain` does not. | Never edit | `/context-request --id --status` |

## `3_deliverables/brief`: the brief and what hangs from it

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `project-brief.md` | The crystallised handoff from discovery to specs. | Everyone: BA, PM, design, tech, quality, the agents | **Never edit by hand** (blocked by the hook) | `/brief`; `/maturity` (and so `/specs` and `/backlog`, which re-run it) rewrites it when the verdict allows; in a v2 project `/resolve-gaps` rewrites the places the answered gaps fill |
| `.sentinel/state/brief/brief_compile_report.json` | What the compiler placed where and what it left pending. | BA, developers | Never edit | `/brief` |
| `requirements.md` | Requirement statements extracted from raw input, plus normalised `REQ-EARS-*` rows. A row from the extraction of the request carries `EXT:<element>` in its source cell. | Specs, `/validate` | Never edit by hand (blocked by the hook, watched by `/health`) | `/ingest`, `/resolve-gaps`, `/extract` |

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

### Release series

Created when you split a large brief into releases with `/split`. See the [release split workflow](00-user-guide.md).

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `.sentinel/state/series/proposal.json` | The proposed partition of the brief into releases. | Never edit | `/split --propose` |
| `.sentinel/state/series/partition.json` | The confirmed partition, including which releases are closed. | Never edit | `/split --confirm`, `--move`, `--close` |
| `3_deliverables/releases/index.md` | Index of the series. | Never edit | `/split` |
| `.sentinel/state/series/series_map.json`, `series_report.json` | The map of the series (which brief it was compiled from) and the findings of its compilation. | Never edit | `/split --confirm`; the map again by `/split --move` and `/specs` |
| `2_work/series/scope_changes.md` (and `.sentinel/state/series/scope_changes.json`) | Dated record of units moved between releases. | Never edit | `/split --move` |
| `3_deliverables/releases/release-guide.md` | Status of each release, its waves and what it waits for. View it with `/view --artifact release-guide`. | Never edit | `/split` |
| `3_deliverables/releases/R<n>/project-brief.md` | The brief of one release. Not covered by the editor hook, but never edit it. | Never edit | `/split --confirm`; recompiled when the project brief changes |
| `4_changes/CHG-nnn/3_deliverables/releases/` | The same files (`index.md`, `release-guide.md`, `R<n>/project-brief.md`) for the series of one change, written by `/split --change` (its JSON in `.sentinel/state/changes/CHG-nnn/series/`); the guide is in the change's language and shows with `/view --artifact release-guide --change CHG-nnn`. | Never edit | `/split --propose`, `--confirm` with `--change` |

Commands that accept `--release rN` write their outputs into the release's own folder: `3_deliverables/releases/R<n>/specs/`, `backlog/`, `tests/`, `traceability/` and `views/`, with the working files in `2_work/releases/R<n>/`, the JSON records in `.sentinel/state/releases/r<n>/` and the packs in `.sentinel/cache/releases/r<n>/packs/`. Each release keeps its own lifecycle; the project `state.json` is not touched by a release run. Without `--release` nothing changes. The folder name is `R<n>` in capitals; the release id you type stays `r1`.

### Prototype

Created when a prototype is among your sources. See the [prototype workflow](00-user-guide.md).

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `2_work/prototype/inventory.md` (and `.sentinel/state/prototype/inventory.json`) | Visible elements and texts per screen of an ingested HTML prototype. | Never edit | `/prototype --inventory` |
| `.sentinel/state/prototype/trace/F-NN-SN.json`, `2_work/prototype/trace.md` | Element to data to contract to rule, one screen at a time. | Never edit | `/prototype --trace` |
| `3_deliverables/prototype/manual.md` | The printable user manual of the prototype. | Never edit | `/prototype --manual` |
| `4_changes/CHG-nnn/2_work/prototype/`, `4_changes/CHG-nnn/3_deliverables/prototype/manual.md` | The same files for the prototype of one change, from the `diseno_nuevo` rows of that change only. | Never edit | `/prototype --change CHG-nnn` |

## `3_deliverables/prd` and `3_deliverables/specs`

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `3_deliverables/prd/prd.md` | The business-facing product requirements document: scope, personas, functional requirements with acceptance criteria, NFRs, KPIs, risks, roadmap, glossary. A "Decided values" subsection under Scope lists the confirmed decisions that settled a value, with who decided and the decision id (nothing is written when there is none). Every line cites evidence or shows the gap that blocks it; it names trace ids and context-pack sections, never retrieval hits (those stay in `.sentinel/state/specs/specs_generation.json`). | BA, PM, stakeholders | Never edit (hook) | `/specs` |
| `specs.md` | The compact agent-facing specification: contract, spec-unit index, context map, retrieval plan, backlog seeds, and a "Decided values" section (in English, like the whole file) when a confirmed decision settled a value. A source outside the working folder shows as `F-nn` and its file name, and the requirement snapshot ends on a whole line. | Tech lead, design, quality, coding agents | Never edit (hook) | `/specs` |
| `units/SPEC-U-NNN.md` | One bounded execution unit per confirmed requirement statement, with frontmatter and source anchors. | Backlog generation, coding agents | Never edit | `/specs` |
| `2_work/compositions/` | Audit trail of agent-written PRD paragraphs: `composition_report.md`, `regeneration_report.md` (the submitted JSON and `accepted_blocks.json` are in `.sentinel/state/compositions/`). | BA | Never edit | `/compose`, `/specs` |
| `2_work/self_review/` | The skeptical review of the PRD and specs: the submitted JSON, `self_review_report.md` (accepted gaps and decisions) and `decision_register.md` (the `DEC-*` decisions it recorded). | BA, tech lead | Never edit | `/self-review` (default mode) |
| `CHG-nnn/compositions/` (in `4_changes/CHG-nnn/2_work/`) | The same audit trail (`composition_report.md`, `regeneration_report.md`, and `accepted_blocks.json` in `.sentinel/state/changes/CHG-nnn/compositions/`) for the agent paragraphs of the PRD of one change; `4_changes/CHG-nnn/3_deliverables/prd/prd.md` shows them under "Agent Composition". | BA | Never edit | `/compose --change`, `/specs --change` |
| `4_changes/CHG-nnn/3_deliverables/specs/specs.md` | The specification of a change by functionality: one `FUN-nn` section per surface with eight blocks of registered data (`sin dato registrado` when there is none), the traceability table and the preserved behavior. The sources it cites show as `F-nn` and the file name, never a path of the machine. | Coding agents, tech lead | Never edit (no guard covers this folder) | `/specs --change CHG-nnn` |
| `4_changes/CHG-nnn/3_deliverables/releases/R<n>/specs/` | The units one release of the change's series owns (`specs.md`, `units/SPEC-U-nnn.md`, same ids as the change's); what an earlier closed release delivered reads as preserved behavior. | Coding agents, tech lead | Never edit (no guard covers this folder) | `/specs --change CHG-nnn --release rN` |
| `3_deliverables/releases/R<n>/specs/` | The same files derived for one release. | | Never edit | `/specs --release rN` |

Paths without a folder are in `3_deliverables/specs/`. Agent paragraphs accepted through `/compose` appear in the PRD under "Agent Composition" with `Origin: agent`; they are re-applied when `/specs` regenerates, or dropped with a reason if their citation disappeared.

## `3_deliverables/backlog`: epics and stories

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `BACKLOG.md` | The board: totals, roll-up by epic, stories grouped by status. | BA, PM | Never edit (hook) | `/backlog`, `/story-status`, `/backlog-status` |
| `EPIC-001.md` | The main epic with its story map and embedded stories (narrative, Given/When/Then criteria, Definition of Ready and Done, retrieval plan). | BA, reviewers | Never edit (hook) | `/backlog`; `/refine-backlog` adds an "Agent Backlog Refinements" section |
| `EPIC-002-cross-cutting-enablers.md` | Optional epic for concrete cross-cutting foundations (shared UI structure, authentication, persistence, integration contracts). Only created when evidence names such work. | Tech lead | Never edit (hook) | `/backlog` |
| `EPIC-CHG-nnn.md` | The epic of a change, here only after `/change --close`. While the change is open, it and its stories are in `4_changes/CHG-nnn/3_deliverables/backlog/`. | BA, reviewers | Never edit (hook) | `/backlog --change` |
| `US-NNN.md` | One file per story, with lifecycle `status` and `owner` in the frontmatter. | Coding and test agents | Never edit (hook); change status with `/story-status` | `/backlog`, `/story-status`; `/refine-backlog` adds an "Agent Backlog Refinements" section to each story it targets; `/implementation-feedback` updates the Definition of Done items |
| `SLICE-PLAN.md` | Implementation order: enabler phase, waves, checkpoints. | Delivery, planning agents | Never edit (hook) | `/backlog` |
| `status_log.md` | Append-only log of story status changes. | PM | Never edit | `/story-status` |
| `acceptance_criteria_deltas.md` | Differences between the criteria frozen at `Ready` and the regenerated ones, and, for a story that a new answer to the same question replaced, its criteria against those of the story that replaces it (change `replaced`). | BA | Never edit | `/backlog` |
| `acceptance_evidence/` | Evidence files attached to support a `Done` transition. | QA | Never edit | `/story-status --evidence` |
| `2_work/refinements/` | Audit trail of agent backlog refinements: `refinement_report.md` (the submitted JSON and `accepted_refinements.json` are in `.sentinel/state/refinements/`). `/backlog` renders the accepted refinements again; one whose story no longer exists is named in `rerender_report.md` in this folder (and in a warning on stderr), and the file goes away once nothing is left over. | BA | Never edit | `/refine-backlog`; `rerender_report.md` by `/backlog` |
| `CHG-nnn/refinements/` (in `4_changes/CHG-nnn/2_work/`) | The audit trail of agent refinements of the stories of one change (`refinement_report.md`, `rerender_report.md` when `/backlog --change` could not render one again, and `accepted_refinements.json` in `.sentinel/state/changes/CHG-nnn/refinements/`); the project's refinements are not touched. | BA | Never edit | `/refine-backlog --change`; `rerender_report.md` by `/backlog --change` |
| `4_changes/CHG-nnn/3_deliverables/backlog/SLICE-PLAN.md` | Implementation order of one change: enablers of new surfaces first, then the waves of its stories. The project's `SLICE-PLAN.md` is not touched. | Delivery, planning agents | Never edit (no guard covers this folder) | `/backlog --change CHG-nnn` |
| `4_changes/CHG-nnn/3_deliverables/releases/R<n>/backlog/` | `stories.md`, the index of the stories of one release of the change's series (their ids, each linked to its `US-nnn.md`; never copies), and its `SLICE-PLAN.md`; the stories themselves live only at `US-nnn.md`, and `EPIC-CHG-nnn.md` lists every derived release. | Delivery, planning agents | Never edit (no guard covers this folder) | `/backlog --change CHG-nnn --release rN` |
| `3_deliverables/releases/R<n>/backlog/` | The same files derived for one release. | | Never edit | `/backlog --release rN` |

Valid story statuses are `Draft`, `Ready`, `In Progress`, `In Review`, `Done`, `Blocked` and `Stale`. Only `/story-status` changes them.

## `3_deliverables/tests`

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `TC-NNN.md` | A generated test-case set linked to a story. | Never edit | `/quality` |
| `2_work/quality/backlog_readiness_audit.md` | Per-story INVEST and SPIDR checks with a non-blocking verdict. | Never edit | `/quality` |
| `3_deliverables/releases/R<n>/tests/` (audit in `2_work/releases/R<n>/quality/`) | The same for one release. | Never edit | `/quality --release rN` |
| `4_changes/CHG-nnn/3_deliverables/tests/` (audit in `4_changes/CHG-nnn/2_work/quality/`) | The same for the stories of one change, in the change's language; its verdict is kept in the change's record. | Never edit | `/quality --change CHG-nnn` |

## `3_deliverables/traceability`

| Path | Purpose | Read by | Edit rule | Written by |
|---|---|---|---|---|
| `traceability_matrix.md` | Table of source-to-target links. | BA, auditors | Never edit | `/trace`, and after every mutating command |
| `traceability_graph.md` | The graph as a Mermaid diagram. | BA, auditors | Never edit | `/trace`, and after every mutating command |
| `.sentinel/state/traceability_graph.json` | The graph itself: nodes and edges. | Tools, `/health` | Never edit | Every mutating command |
| `2_work/health/health_report.md` (and `.sentinel/state/health_report.json`) | The health verdict and findings: stale artifacts, hand edits, missing evidence. | Everyone | Never edit | `/health` |
| `.sentinel/state/command_protocol_log.md` | The last 25 project commands in plain text (`/init`, `/doctor` and `/dashboard` are not logged). | Humans | Never edit | Every project command |
| `.sentinel/state/retired_ids.json` | Ids that were retired and must not be reused. | Sentinel | Never edit | ID allocation |
| `.sentinel/state/id_registry.json` | The ids handed out in a workspace that has a change, so that no id is used twice. | Sentinel | Never edit | `/specs --change`, `/backlog --change` |
| `.sentinel/state/gate_overrides/` | The cited decisions recorded with `--override`. | Sentinel, auditors | Never edit | `/validate`, `/backlog-status`, `/quality` with `--override` |
| `3_deliverables/releases/R<n>/traceability/` | The same for one release. | | Never edit | `/trace --release rN` |

See [Traceability and memory](17-traceability-and-memory.md) for how the graph is used.

## Exports, views and packs

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `3_deliverables/exports/` | Shareable copies made by `/export`, stamped as draft until `--final`. Formats: `md`, `mdx`, `interview`, `faq`. A change's exports go to `4_changes/CHG-nnn/3_deliverables/exports/`; for a change whose final brief is sealed and still current, a plain `/export --artifact brief --change` writes `project-brief-draft.md` there and leaves the sealed brief as it is. | Disposable | `/export` |
| `3_deliverables/views/*.html` | The HTML views of `/view` (a change's in `4_changes/CHG-nnn/3_deliverables/views/`, a release's in `3_deliverables/releases/R<n>/views/`). Git-ignored. See [Artifact views](06-deliver-and-follow.md). | Disposable | `/view` |
| `3_deliverables/synthetic/` | Synthetic datasets for testing, so developers find them next to the deliverables. Git-ignored, never evidence. | Disposable | The handoff-datasets skill |
| `.sentinel/state/specs/specs_generation.json`, `.sentinel/state/backlog/backlog_generation.json` | The focused retrieval used to draft the PRD and the backlog. The Markdown artifacts (`prd.md`, `specs.md`, `EPIC-*.md`, `US-*.md`) do not quote its hits: the hits stay here. | Never edit | `/specs`, `/backlog` |
| `.sentinel/state/backlog/implementation_readiness.json` | Per-story handoff for coding agents: readiness, required domains, execution contract. | Never edit | `/backlog` |
| `.sentinel/state/backlog/slice_plan.json` | Machine-readable mirror of `SLICE-PLAN.md`. | Never edit | `/backlog` |
| `.sentinel/state/discovery/assumptions_projection.json` | The unresolved assumptions as JSON. | Never edit | `/assume`, and `/backlog` (a project that never used `/assume` still gets it) |
| `.sentinel/cache/packs/discovery_focus.json`, `sync_focus.json` | Pointer-only packs for discovery and sync. | Disposable | `/ingest`, `/sync` |
| `.sentinel/cache/packs/<workflow>.json` | A pack you asked for with `/retrieve --write-pack`. | Disposable | `/retrieve` |
| `.sentinel/cache/releases/r<n>/packs/` | Packs of one release. | Disposable | Commands with `--release rN` |

> [!NOTE]
> `/export` copies a source artifact into `3_deliverables/exports/`. `--final` refuses while pending marks remain. `--format mdx` writes a local folder (`prd-mdx/index.mdx`, `blocks.json`, `README.md`) for teams that already run an offline MDX renderer; regenerate it, never edit it. See `/export` in the [command reference](16-command-reference.md).

## `.sentinel/cache/memory`

The local retrieval index: `lance/` (table `ba_memory`), `memory.json` (the JSON fallback and audit copy) and `artifact_manifest.json`. Each source is indexed in the memory domain of its kind (see [`1_sources`](#1_sources-everything-you-give)). It is a search aid and never the source of truth. It is git-ignored; after a clone or a pull, run `/reindex PROJECT_ID`. Details in [Traceability and memory](17-traceability-and-memory.md).

## Outside the workspace

| Path | Purpose | Edit rule | Written by |
|---|---|---|---|
| `dashboard.html` (the folder you run `/dashboard` from) | The portfolio dashboard across all workspaces of every client. Git-ignored in a clone. | Disposable | `/dashboard`; see [Dashboard](06-deliver-and-follow.md) |
| `workspaces/<CLIENT>/CLIENT.md`, `.sentinel/state/client.json`, `.gitignore` | The client folder's index, the file that makes it a client, and its `.gitignore` (which keeps `.sentinel/cache/` out of git). | Never edit `CLIENT.md` or `client.json` | `/init --client`, `/migrate`; `CLIENT.md` is refreshed by every mutating command on a project of the client |
| Your own folders (`../compras/` in this guide) | Where files arrive before you give them to a project. Sentinel only reads a file there when you pass it, and copies it once into a kind folder. | Yours | You |

## Coming from 0.5x: old → new

Sentinel 0.55.0 changed the folders of a workspace. A workspace written by 0.5x (numbered folders `00_raw/` to `08_context_packs/`) is not read by any command except `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next`; the others stop with `this workspace uses the 0.5x layout; run /migrate PROJECT [--apply]`. Move it once:

1. Tell the assistant "Move ALTA_PROV to the new folders, but show me first." It runs `/migrate ALTA_PROV`: a dry run that moves nothing and writes `2_work/migration_report.md` (and `.sentinel/state/migration_report.json`) with where every file would go.
2. Read the report, then say "Go ahead": `/migrate ALTA_PROV --apply` backs the workspace up to `.sentinel/cache/migration_backup.zip`, moves every file, and the memory index is rebuilt (`/reindex --full`). Add `--client COMPRAS` to move the project into a client folder instead of `_own`.
3. Nothing is lost: ids never change, every moved source keeps its old path as an alias, two old files that land on the same name get a `-2` suffix, and files the map does not cover go to `2_work/unmapped/`. A second run is a no-op. If a file already exists in the new layout with different content, `/migrate` refuses and moves nothing. See [`migrate`](16-command-reference.md#migrate).
4. If your repository versions the old workspace (a `!workspaces/ALTA_PROV/` line in its `.gitignore`, or files of it tracked by git), `/migrate` does not edit that file: the report and the notes name the line to add (`!workspaces/COMPRAS/`, or `!workspaces/_own/`), because without it the migrated workspace falls under `workspaces/*` and stops being versioned. `/doctor` warns about the same situation.

From 0.55.0 to 0.56.0 (layout 2 to layout 3) the move is smaller. 0.56.0 keeps the stories and the epic of an open change in the change's own folder, so a 0.55.0 workspace is guarded: the commands that read or write the backlog stop until you run `/migrate ALTA_PROV --apply` once. It moves the epic and the stories of every open change from the project `3_deliverables/backlog/` into `4_changes/CHG-nnn/3_deliverables/backlog/`; ids never change, and nothing else moves. Closed changes and plain project stories stay where they are. See [`migrate`](16-command-reference.md#migrate).

The map `/migrate` applies to a 0.5x workspace, so you can find an old file:

| Old (0.5x) | New |
|---|---|
| `workspaces/<PROJECT>/` | `workspaces/<CLIENT or _own>/projects/<PROJECT>/` |
| `input/` (repository level) | Gone. Drop each file in `1_sources/<kind>/` of its project, or pass it with `/sync --source FILE --kind KIND` or `/sources --load FILE --kind KIND`. `/doctor` warns while `input/` still holds files. |
| `00_raw/request_*.md` (the `/ingest` copy), `00_raw/00_client_requirement/` | `1_sources/request/` |
| `00_raw/01_business_context/` | `1_sources/product/` |
| `00_raw/02_technology_context/`, `00_raw/06_baseline/` | `1_sources/technology/` (the role stays on the row) |
| `00_raw/02_technology_context/harvest/` | `2_work/harvest/` |
| `00_raw/03_design_context/`, `00_raw/08_new_design/` | `1_sources/design/` (role kept) |
| `00_raw/04_quality_context/` | `1_sources/quality/` |
| `00_raw/05_interactions/` | `1_sources/conversations/` (`1_sources/answers/` when the row's first event is an answer round) |
| `00_raw/07_prior_plan/` | `1_sources/product/` (role kept) |
| `00_raw/09_request/<file>` | `4_changes/<the row's CHG>/1_sources/request/` |
| `00_raw/source_manifest.json` | `.sentinel/state/source_manifest.json` |
| `07_changes/00_client_responses/<answers>` | `1_sources/answers/`, or `4_changes/<CHG>/1_sources/answers/` by the row's change |
| `07_changes/*/*_gap_resolution_report.md`, `*_gap_response_proposed.md` | `2_work/answer_reports/` |
| `07_changes/*/*_impact_report.md`, `*_interaction_digest.md`, `07_changes/metabolism_log.md` | `2_work/sync_reports/` |
| `07_changes/01_meetings/` | `1_sources/meetings/` |
| `07_changes/02_mail_slack/` | `1_sources/conversations/` |
| `07_changes/03_domain_updates/` | By the row's authority: `minutes` → `meetings/`, `interaction` → `conversations/`, `prototype*` → `design/`, `api_contract`, `built`, `tech_lead`, `legacy_artifact` → `technology/`, `norm` → `regulations/`, `spec` → `quality/`; anything else → the root of `1_sources/` (unsorted, `/next` asks for its kind) |
| `07_changes/04_regeneration/` | `.sentinel/state/regeneration/` |
| `07_changes/05_implementation_feedback/` | `2_work/implementation_feedback/` (reports), `.sentinel/state/implementation_feedback/` (JSON) |
| `07_changes/source_log.md`, `closing_report.md` | `2_work/sources/` |
| `01_discovery/*.md` | `2_work/` |
| `01_discovery/*.json`, `change_analyses/` | `.sentinel/state/discovery/` |
| `01_discovery/crosses/*.json` / `crosses/submitted/` | `.sentinel/state/crosses/` / `2_work/crosses/` (the report `crosses.md` goes to `2_work/` with the other `.md` files) |
| `01_discovery/annotations/`, `challenges/`, `scrutiny/`, `assumptions/`, `implementability_probe/` | `.sentinel/cache/<same name>/` |
| `01_discovery/split_assessment.md` / `.json` | `2_work/series/` / `.sentinel/state/series/` |
| `01_discovery/CHG-NNN/` | `4_changes/CHG-NNN/2_work/` (its JSON in `.sentinel/state/changes/CHG-NNN/`) |
| `02_requirements/project-brief.md`, `requirements.md` | `3_deliverables/brief/` |
| `02_requirements/*.json` | `.sentinel/state/brief/` |
| `02_requirements/extraction/` | `2_work/extraction/` (Markdown), `.sentinel/state/extraction/` (JSON, `submitted/`, `verify/`) |
| `02_requirements/prototype/` | `2_work/prototype/` (`inventory.md`, `trace.md`), `.sentinel/state/prototype/` (JSON, `trace/`), `3_deliverables/prototype/manual.md` |
| `02_requirements/series/index.md`, `release-guide.md` | `3_deliverables/releases/` |
| `02_requirements/series/scope_changes.md` / other `series/*.json` | `2_work/series/` / `.sentinel/state/series/` |
| `02_requirements/rN/project-brief.md` | `3_deliverables/releases/R<n>/project-brief.md` |
| `02_requirements/CHG-NNN/` | `4_changes/CHG-NNN/3_deliverables/brief/` (`review/` → `4_changes/CHG-NNN/2_work/review/`) |
| `03_specs/prd.md` | `3_deliverables/prd/` |
| `03_specs/specs.md`, `units/` | `3_deliverables/specs/` |
| `03_specs/self_review/` | `2_work/self_review/` |
| `03_specs/compositions/` | `2_work/compositions/` (Markdown), `.sentinel/state/compositions/` (JSON) |
| `03_specs/CHG-NNN/` | `4_changes/CHG-NNN/3_deliverables/specs/` (`prd.md` → `4_changes/CHG-NNN/3_deliverables/prd/`) |
| `04_backlog/*.md` (EPIC, US, BACKLOG, SLICE-PLAN, status_log, deltas), `acceptance_evidence/` | `3_deliverables/backlog/` (the stories of a change live in `4_changes/CHG-nnn/3_deliverables/backlog/` while it is open) |
| `04_backlog/refinements/*.md` / `*.json` | `2_work/refinements/` / `.sentinel/state/refinements/` |
| `04_backlog/CHG-NNN/` | `4_changes/CHG-NNN/3_deliverables/backlog/` |
| `05_quality/TC-*.md` | `3_deliverables/tests/` |
| `05_quality/backlog_readiness_audit.md` | `2_work/quality/` |
| `06_traceability/traceability_matrix.md`, `traceability_graph.md` | `3_deliverables/traceability/` |
| `06_traceability/*.json`, `command_protocol_log.md`, `gate_overrides/` | `.sentinel/state/` |
| `06_traceability/health_report.md` | `2_work/health/` |
| `03_specs/rN/`, `04_backlog/rN/`, `05_quality/rN/`, `06_traceability/rN/`, `08_context_packs/rN/views/` | `3_deliverables/releases/R<n>/specs/`, `backlog/`, `tests/`, `traceability/`, `views/` (release JSON in `.sentinel/state/releases/r<n>/`) |
| `08_context_packs/views/`, `exports/` | `3_deliverables/views/`, `3_deliverables/exports/` |
| `08_context_packs/exports/CHG-NNN-project-brief.md` | `4_changes/CHG-NNN/3_deliverables/brief/sealed/` |
| `08_context_packs/exports/CHG-NNN-<name>` (the other exports of a change) | `4_changes/CHG-NNN/3_deliverables/exports/<name>` (the `CHG-NNN-` prefix is dropped) |
| `08_context_packs/requests/` | `2_work/context_requests/` (`ctx_lifecycle.json` → `.sentinel/state/context_requests/`) |
| `08_context_packs/implementation_readiness.json`, `slice_plan.json`, `backlog_generation.json`, `backlog_report.json` / `specs_generation.json` / `assumptions_projection.json` | `.sentinel/state/backlog/` / `.sentinel/state/specs/` / `.sentinel/state/discovery/` |
| `08_context_packs/` other packs / `synthetic/` | `.sentinel/cache/packs/` / `3_deliverables/synthetic/` |
| `08_context_packs/CHG-NNN/` | The JSON a later command reads (`backlog_report.json`, `slice_plan.json` ...) → `.sentinel/state/changes/CHG-NNN/`; everything else → `.sentinel/cache/changes/CHG-NNN/packs/` |
| `memory.lancedb/` | `.sentinel/cache/memory/` |
| `state.json` | `.sentinel/state/state.json` |
| `.sentinel/command_log.jsonl`, `state.json.bak*` | `.sentinel/state/` |
| `.sentinel/derived/`, `lock`, `hand_edits/`, `themes/` | `.sentinel/cache/derived/`, `lock`, `hand_edits/`, `themes/` |
| `.series_work/` | `.sentinel/cache/series/` |
| `sentinel.config.yaml`, `.gitignore` | Stay at the project root. `/migrate` removes the `memory.context_folders` key (the kind folders replace it) and rewrites the `.gitignore`, keeping the lines you added. |
| Anything else | `2_work/unmapped/`, listed in the report |

## Next

- [Traceability and memory](17-traceability-and-memory.md): how the graph, the index and the packs fit together.
- [Artifact views](06-deliver-and-follow.md) and [Dashboard](06-deliver-and-follow.md): read artifacts in the browser.
- [Workflows](00-user-guide.md): what to do in each situation.

---

## Developer appendix

For people who consume Sentinel output from code or from a coding agent. Nothing here is needed to use Sentinel.

### `state.json`

`.sentinel/state/state.json` has `schema_version` `1` and, from 0.55.0, `layout_version` (`2` for 0.55.0, `3` from 0.56.0; a 0.5x workspace has none, and only `/migrate` moves it). A `state.json` with a newer schema is refused (exit code 3) and left untouched. A workspace from 0.9.0 (no `schema_version`) is migrated once by the first command that opens it, after a backup to `.sentinel/state/state.json.bak-0.9.0`; the old in-file command log moves to `.sentinel/state/command_log.jsonl`.

Before each update the previous `state.json` is copied to `.sentinel/state/state.json.bak` (one copy, replaced each time). A missing `state.json` is never rebuilt on a workspace that has a backup or artifacts, and a `state.json` that does not parse is never overwritten: both stop the command with exit code 3, naming the file and the restore step.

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

Derived fields live in `.sentinel/cache/derived/state.json` and are merged on read: `gap_counts`, `maturity_metrics`, `prd_section_readiness`, `backlog_rollup`. Deleting that file loses nothing a command does not rebuild.

`.sentinel/state/command_log.jsonl` has one JSON object per line.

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
| `source_manifest.json` | `sources` keyed by path: `hash`, `status`, `kind`, `event_id`, `last_seen_at`, `last_processed_at`, and the old paths of a moved source as aliases. |

Every generated file cites paths as `workspaces/<CLIENT>/projects/<PROJECT_ID>/...` from the Sentinel root; stored graph and memory paths are relative to the workspace. See [Traceability and memory](17-traceability-and-memory.md).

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
| The PRD and specs (`3_deliverables/prd/` and `3_deliverables/specs/`, top level) | `/specs` (and `/compose` for the PRD) |
| The backlog (`3_deliverables/backlog/`, top level) | `/backlog`, `/story-status` |
| A change's gaps list, brief, PRD and specs (`4_changes/CHG-nnn/2_work/gaps.md`, `.../3_deliverables/brief/project-brief.md`, `.../prd/`, `.../specs/`) and stories (`.../3_deliverables/backlog/`) | the same commands with `--change CHG-nnn` |

In Claude Code, an AI assistant that tries to edit one of these files by hand is stopped and told which command owns it. Kilo Code stops it with permission rules; on Codex nothing stops it. If someone edits one another way, `/health` reports it.

> [!IMPORTANT]
> Never hand-edit a governed artifact. If something in it is wrong, fix the cause (the evidence or the answer) and run the command that owns the file again.

### What you may edit

| You may | You may not |
|---|---|
| The project settings in `sentinel.config.yaml` (domains, gate thresholds, language, privacy scan) | Any governed artifact (see the table above) |
| Drop files into `1_sources/<kind>/` and run `/sync` so Sentinel registers them | Leave dropped files unregistered: until `/sync` picks them up, they skip secret masking, the source list and the contradiction checks |
| Bring in the first request with `/ingest`, and every later file (context, prototypes, notes) with `/sync` | Edit anything under `.sentinel/` or in `2_work/` and `3_deliverables/` (the traceability files included) |

## Workspace shape

Where the files of one project live, with what each door holds (the full list is in [The map of a project](#the-map-of-a-project)):

```text
workspaces/_own/projects/ALTA_PROV/
  1_sources/          what you give: one folder per kind (request, answers, meetings, conversations,
                      design, technology, regulations, product, quality); secrets masked in place
  2_work/             what you review and answer: gaps, decisions, seeds, multi-lens review, maturity report,
                      cross-reads, health report, source log, sync and answer reports, context requests
  3_deliverables/     what you deliver: brief, releases, PRD, specs, backlog, tests, traceability, exports, views
  4_changes/          one folder per change, with its own 1_sources, 2_work and 3_deliverables
  .sentinel/state/    Sentinel's versioned records: state.json, the registry, the graph, the command log
  .sentinel/cache/    rebuildable: the search index, packs, release mirrors, redacted originals, the lock
  sentinel.config.yaml  .gitignore  README.md
```

Every file is described on this page.

### A project split into releases

When one brief is too big for one delivery, `/split` divides it into releases inside the same workspace. Each release gets its own folder under `3_deliverables/releases/`.

```text
workspaces/_own/projects/ALTA_PROV/
  3_deliverables/brief/project-brief.md          the whole project's brief
  3_deliverables/releases/index.md               index of the series
  3_deliverables/releases/release-guide.md       status and waves of each release
  3_deliverables/releases/R1/project-brief.md    release 1's brief
  3_deliverables/releases/R1/specs/              /specs ALTA_PROV --release r1
  3_deliverables/releases/R1/backlog/            /backlog ALTA_PROV --release r1
  3_deliverables/releases/R1/tests/  traceability/  views/
  3_deliverables/releases/R2/...
  2_work/series/                                 scope changes, split assessment
  .sentinel/state/series/                        proposal, confirmed partition, series map
```

1. `/split ALTA_PROV --assess` says whether a split is worth it; `--propose` stores a proposal; `--confirm` (with the names of the BA and the technical lead) compiles one brief per release.
2. Downstream commands take `--release rN`: `/specs`, `/backlog`, `/quality`, `/story-status`, `/view`, `/validate`, `/trace`, `/status` and `/next`. Their output goes to that release's folder.
3. Without `--release`, a command works on the whole project.
4. `/split ALTA_PROV --close r1` closes a release once all its stories are Done, and unblocks the releases that wait for it.

The full flow is in [Workflows](09-big-changes-in-releases.md#1-ask-whether-to-split).

---

**Next:** [Flow and step matrix](15-flow-step-matrix.md) · [Guide index](00-user-guide.md)
