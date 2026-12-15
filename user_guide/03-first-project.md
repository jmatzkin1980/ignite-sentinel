# Your first project

## When to use this page

Use it for your first hands-on walk, or any time you start a project from a request. It follows one made-up project from the first request to the first stories and test cases, and shows what comes out at each step and where the files land. If the project was already under way before Sentinel, read [If the project was already started](#if-the-project-was-already-started) after step 2.

## Ask it like this

Tell the assistant what you want in your own words. These are the requests this page walks through:

| You say | What happens |
|---|---|
| "Create a Sentinel project ALTA_PROV from ../compras/request_alta_en.md and tell me what is missing." | The project is created, the request is loaded and the open questions are listed (steps 1 and 2). |
| "What kind of system is this? Suggest the settings." | You confirm the brief settings once (step 3). |
| "What should I do now?" | Sentinel names the one next step (step 4). |
| "Prepare the questions for the client." | You get a short list for your meeting and an interview script to send (step 5). |
| "The client answered: ../compras/answers_alta_en.md." | The answers are read and the brief is rewritten (step 6). |
| "Is the requirement ready for specs?" | The maturity check (step 7). |
| "Write the PRD and specs, then the backlog and the test cases." | Steps 8, 9 and 10. |
| "Check that everything is linked and healthy before I hand off." | The audit (step 11). |

Under each request the assistant runs a command. The commands are shown under every step, in case you type them yourself.

## First run end to end

The example is a made-up project, **ALTA_PROV**: a supplier registration form for the Purchasing team, with an approvals queue. Every output below comes from a real run of these exact commands in an empty folder. Long answers are abridged where marked, and paths start at `workspaces/` (the tool prints the full folder path). Another request gives other numbers.

<!-- Diagram source: user_guide/images/guide-first-run.mmd (re-render with tools/render_doc_diagrams.py) -->
![The eleven steps of the first run, from creating the project with /init to the final audit, where step 7 sends you back to step 5 while maturity is BLOCKED.](images/guide-first-run.svg)

**Before you start.** There are two ways to bring the request in, and both end with the same file in the project:

- **Drop it in the project.** After step 1, save it as `workspaces/_own/projects/ALTA_PROV/1_sources/request/request_alta_en.md` and pass that path: `/ingest ALTA_PROV --source workspaces/_own/projects/ALTA_PROV/1_sources/request/request_alta_en.md`. That file is the source: Sentinel registers it where it is and copies nothing.
- **Keep it in a folder of yours outside the root.** Save it next to the folder you run Sentinel from, for example as `../compras/request_alta_en.md`, and pass that path with `--source`. Sentinel copies it once into `1_sources/request/` and works on the copy; your file is never changed.

This walk uses the second way, so every command below reads from `../compras/`. The request:

```markdown
# Request: supplier registration with approval by amount

Purchasing needs a supplier registration form in the backoffice. The analyst enters the supplier's tax and bank details, and the system sends the registration for approval when the estimated purchase amount is above the threshold set by the Head of Purchasing.

Objective: reduce the supplier registration time from five days to one in the first quarter.

In scope: registration form, approvals queue and tax id validation. Out of scope: removing or editing suppliers.

Metric: average registration time measured on the monthly Purchasing report.
```

Sentinel writes each workspace in the language of its sources. This request is in English, so the questions, the interview script and the brief come out in English, and the client answers in English too. Sentinel reads `.md`, `.txt`, `.html`, `.htm` and `.docx` files and refuses a PDF, a spreadsheet, slides, an image or another binary file (exit 3, `not UTF-8 text and not a supported document ... Convert it to Markdown first.`). If the request came as a PDF or a spreadsheet, convert it to Markdown (or save it as `.docx`) on your machine first and load that file; Sentinel has no PDF or spreadsheet reader. A text file saved as UTF-16 (what PowerShell `>` writes) is refused too: save it as UTF-8.

Optionally, check the setup first (`/doctor`; see [Install](02-install.md)). The verdict is the first field of its answer and should be `"verdict": "PASS"`. In a Claude Code clone, send `/sentinel /doctor`, because Claude Code has its own `/doctor`; with the plugin, `sentinel /doctor`.

### 1. Create the project

**Tell the assistant:** "Create a Sentinel project ALTA_PROV."

```text
/init ALTA_PROV
```

In a Claude Code clone, `/init` can start Claude Code's own project setup (it writes a `CLAUDE.md`) instead of Sentinel's. If that happens, send `/sentinel /init ALTA_PROV`.

| In | Out |
|---|---|
| The project id | The folder `workspaces/_own/projects/ALTA_PROV/` (no client given, so the default client `_own`) with its four doors `1_sources/` (and its nine kind folders), `2_work/`, `3_deliverables/` and `4_changes/`, Sentinel's own `.sentinel/` folder and `sentinel.config.yaml`. The folders are explained in [Organizing folders](#organizing-folders-one-per-client-one-workspace-per-project) |

Real result:

```json
{
  "workspace": "...\\workspaces\\_own\\projects\\ALTA_PROV"
}
```

**What it means:** the project exists and nothing is known yet. `/status ALTA_PROV` now shows `"health": "CLEAN"`, `"readiness_stage": "DISCOVERY_RAW"`, the next step *Load the initial requirement* and a `pending` line: `Nothing has been ingested yet. Run /ingest ALTA_PROV --source PATH.` A project just created has nothing in the way, so it is `CLEAN`; what is still to do shows as `pending`, which never blocks a command (see [Health and pending](13-when-something-went-wrong.md#what-a-health-line-means-blocks-warns-or-is-pending)). Until the first `/ingest` the workspace has no language yet, so that one line is in English.

### 2. Load the request

**Tell the assistant:** "Load ../compras/request_alta_en.md as the request."

```text
/ingest ALTA_PROV --source ../compras/request_alta_en.md
```

| In | Out |
|---|---|
| `../compras/request_alta_en.md`, read from the folder you run Sentinel from | Its one copy, the registered source, at `workspaces/_own/projects/ALTA_PROV/1_sources/request/request_alta_en.md`, the source register `.sentinel/state/source_manifest.json`, the requirement `3_deliverables/brief/requirements.md`, and the open questions in `2_work/gaps.md` |

Real result (abridged):

```json
{
  "raw_id": "RAW-001",
  "secret_redactions": 0,
  "source_conflicts": { "source_id": "F-01", "facts": 0, "contradictions": [] },
  "requirement_id": "REQ-001",
  "gap_id": "GAP-001",
  "requirement_unit_ids": ["RU-001", "RU-002", "RU-003", "RU-004"],
  "context_pack": ".../workspaces/_own/projects/ALTA_PROV/.sentinel/cache/packs/discovery_focus.json",
  "replaced": null
}
```

**What it means:** the request is stored as source `F-01`, nothing looked like a secret (`secret_redactions` is 0) and discovery has run. The answer lists ids only: it does not say how many questions were found or where they are. Open `2_work/gaps.md` for the list: each gap has a question, why it matters, what answering it unblocks, and an answer form. `/status ALTA_PROV` gives the count (in this run, 25 gaps, 2 of them blocking: `GAP-ACCEPTANCE` and `GAP-USERS`; confirming the brief settings in step 3 adds five template questions, so the total becomes 30).

If it answers *--source file not found*, check the path: it is read from the folder you run Sentinel from (for a file you dropped in the project, pass the whole path from there: `workspaces/_own/projects/ALTA_PROV/1_sources/request/...`).

**The kind comes from the folder.** A request you drop yourself belongs in `1_sources/request/`. Dropped in another kind folder (`meetings/`, for example), `/ingest` still takes it as the request but registers it with that folder's kind and authority (`minutes`), with no warning. Check the kind with "List the sources of ALTA_PROV" (`/sources ALTA_PROV`); fix it with "F-01 is the request" (`/sources ALTA_PROV --id F-01 --kind request`), which moves the file into `request/`.

**One request per project.** `/ingest` runs once. A second `/ingest` is refused (exit 4) and names both ways out: add the file with `/sync`, or replace the request on purpose with `--replace`. See [A wrong file was ingested](13-when-something-went-wrong.md#a-wrong-file-was-ingested).

### 3. Confirm the brief settings

**Tell the assistant:** "What should I do now?" (then, after the assistant proposes the values) "Confirm them."

The brief needs to know what kind of system it describes (its [profile and genesis](01-what-is-ignite-sentinel.md#glossary)). You do this once, right after the first `/ingest`. Ask for the next step, and Sentinel proposes the values:

```text
/next ALTA_PROV
```

Real result:

```json
{
  "project_id": "ALTA_PROV",
  "key": "brief_settings",
  "title": "Confirm the brief settings",
  "text": "This project compiles the brief v2. Confirm its profile and genesis once with /brief; the suggested values come from the raw input, so check them first.",
  "command": "/brief ALTA_PROV --profile UI --genesis greenfield",
  "skill": "sentinel-project-brief"
}
```

A backoffice form on a new build is `UI` and `greenfield`, so confirm:

```text
/brief ALTA_PROV --profile UI --genesis greenfield
```

| In | Out |
|---|---|
| The two settings, as you confirm them | `workspaces/_own/projects/ALTA_PROV/3_deliverables/brief/project-brief.md` and the compile report `.sentinel/state/brief/brief_compile_report.json` |

Real result (abridged):

```json
{
  "project_id": "ALTA_PROV",
  "project_brief": ".../3_deliverables/brief/project-brief.md",
  "brief_section_readiness": { "coverage_score": 0.18, "sections_populated": 5, "sections_total": 6, "...": "..." },
  "warnings": [ "Section 2 (Business Lens) has 1 of 5 subsections filled (pending 2.2, 2.3, 2.4, 2.5); feed it via `GAP-USERS`.", "..." ],
  "blocked": false,
  "brief_settings": {
    "confirmed": true,
    "settings": { "profiles": ["UI"], "genesis": "greenfield", "validation_direction": "to-build", "confirmed_by": "ba", "...": "..." },
    "missing": []
  }
}
```

**What it means:** the brief exists, but most of it is still pending: each section counts how many of its subsections are filled, and the warnings name the pending subsections and the gap that feeds each one. Open `project-brief.md`: where nothing is confirmed yet it shows a pending mark (an hourglass followed by *PENDING (gap)*), and near the top a line *Ready to build: no.* From now on, every answer you process rewrites the brief in place.

If you are not sure which values fit, run `/brief ALTA_PROV` without the settings first to see Sentinel's proposal. That run writes a provisional brief in the older layout and opens the critical gap `GAP-BRIEF-PROFILE`; confirming closes the gap, but it stays in the list as a closed gap: every later count then shows one more gap in total and one more closed than the walk below (31 gaps in total where it shows 30, and one more closed). Skip this optional run if you want your numbers to match the walk. Profiles are `UI`, `API`, `BAT`, `INT`, `MIG`, `REG` and `MT`; combine them with commas (`--profile UI,REG`). Genesis is `greenfield`, `brownfield-integration`, `brownfield-extension` or `brownfield-replacement`. `MIG` only goes with `--genesis brownfield-replacement`.

#### If you skip the brief settings

> [!WARNING]
> Until you confirm the settings, `/next` and `/status` keep asking for them, and `/maturity` opens the critical gap `GAP-BRIEF-PROFILE` and answers `BLOCKED`. So `/specs` and `/backlog` refuse, and no brief carries the answers you process in the meantime (they are kept). Confirming with `/brief ALTA_PROV --profile ... --genesis ...` closes the gap and compiles the brief from everything answered so far.

### 4. Ask for the next step

**Tell the assistant:** "What should I do now?"

`/next` always tells you the one thing to do now.

```text
/next ALTA_PROV
```

Real result:

```json
{
  "project_id": "ALTA_PROV",
  "key": "resolve_blocking",
  "title": "Waiting for client answers",
  "text": "Send the client the interview script (/export --artifact gaps --format interview) and run /resolve-gaps when answers return.",
  "command": "/resolve-gaps ALTA_PROV --source PATH",
  "skill": "sentinel-gap-response"
}
```

**What it means:** Sentinel has done what it can until the client replies. `/status ALTA_PROV` gives the same step plus the bigger picture. Its answer (abridged to the fields that matter):

```json
{
  "project_id": "ALTA_PROV",
  "health": "DIRTY",
  "project_language": "en",
  "readiness_stage": "CLIENT_RESPONSE_NEEDED",
  "verdict": {
    "verdict": "NOT_READY",
    "blocking_open": ["GAP-ACCEPTANCE", "GAP-USERS"],
    "blockers": [ "2 blocking gap(s) open: GAP-ACCEPTANCE, GAP-USERS.", "..." ]
  },
  "...": "..."
}
```

### 5. Plan a question round and share it

**Tell the assistant:** "Prepare the questions for the client." (or "Which five questions should I raise first?")

The client needs the questions in a form they can answer, and you need to know which ones to raise first.

```text
/gaps ALTA_PROV --top 5
/export ALTA_PROV --artifact gaps --format interview
```

| In | Out |
|---|---|
| The open gaps | `workspaces/_own/projects/ALTA_PROV/2_work/gap_round.md` (your meeting plan) and `3_deliverables/exports/gaps-interview.md` (the script for the client) |

Real result of `/gaps --top 5` (abridged: the first of five questions):

```json
{
  "project_id": "ALTA_PROV",
  "round": [
    { "id": "GAP-USERS", "kind": "client", "lens": "business", "severity": "high",
      "question": "Which users, personas, or roles are in scope?", "...": "..." },
    "..."
  ],
  "open_total": 30,
  "remaining": 25,
  "path": ".../workspaces/_own/projects/ALTA_PROV/2_work/gap_round.md"
}
```

The five questions of this round were `GAP-USERS`, `GAP-ACCEPTANCE`, `GAP-BACKLOG-SLICING-READINESS`, `GAP-BRIEF-S1` and `GAP-BRIEF-S2`: the two blocking questions come first. Real result of `/export`:

```json
{
  "project_id": "ALTA_PROV",
  "artifact": "gaps",
  "format": "interview",
  "source": ".../2_work/gaps.md",
  "path": ".../3_deliverables/exports/gaps-interview.md",
  "deliverable": "working",
  "pending_marks": 0
}
```

**What it means:** `gap_round.md` holds the five questions most worth asking now, for your own meeting plan. `gaps-interview.md` holds **every** question that is not closed yet, not only the five: first the *Blocking questions* (here `GAP-USERS` and `GAP-ACCEPTANCE`), then the *Follow-up questions*, grouped by topic. Each question keeps its gap id and has an empty form: *Answer*, *Owner / source*, *Evidence or reference*, *Decision status*.

Send the client the interview script, not `gaps.md`. The gaps file is your working list, with technical details and closed gaps; the script leaves out the brief settings question, which only you answer. Some questions come from keyword checks, so read the script and delete any question that does not fit before you send it.

To route questions to people, register who owns which topic, for example `/stakeholders ALTA_PROV --add --name "Head of Purchasing" --domain business`. The next export then groups the questions by person.

Optional: let an AI assistant look for more gaps before you ask (`/annotate`, `/challenge`, `/scrutinize`). See [From request to brief](04-from-request-to-brief.md).

### 6. Process the answers

**Tell the assistant:** "The client answered: ../compras/answers_alta_en.md. Process the answers."

Confirmed answers are what close gaps and fill the brief. The client writes each answer in the form under its question, keeping the `### GAP-...` heading. The answered file of this run:

```text
### GAP-USERS
- Answer: The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-ACCEPTANCE
- Answer: When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed
```

Save the answered copy as `../compras/answers_alta_en.md` and process it (or drop it in `1_sources/answers/` and pass that path, which Sentinel registers in place; if you typed the answers into `2_work/gaps.md` or the interview script, pass that file and Sentinel keeps a dated copy in `1_sources/answers/`):

```text
/resolve-gaps ALTA_PROV --source ../compras/answers_alta_en.md
```

| In | Out |
|---|---|
| `../compras/answers_alta_en.md` | The answered file copied once into `workspaces/_own/projects/ALTA_PROV/1_sources/answers/answers_alta_en.md` (the registered source), a report at `2_work/answer_reports/answers_alta_en_gap_resolution_report.md`, the brief rewritten in the places the answers fill, and `2_work/knowledge_state.md` and `.sentinel/state/discovery/development_readiness.json` refreshed |

Real result (abridged):

```json
{
  "change_id": "CHG-001",
  "path": ".../2_work/answer_reports/answers_alta_en_gap_resolution_report.md",
  "closed": ["GAP-USERS", "GAP-ACCEPTANCE"],
  "answered": [],
  "partially_closed": [],
  "open": ["GAP-BUSINESS-RULES", "GAP-PRD-PERSONA-DETAIL", "..."],
  "gap_counts": { "open": 28, "answered": 0, "partially_closed": 0, "closed": 2, "blocking_open": 0, "total": 30 },
  "closure_findings": [],
  "unknown_gap_ids": [],
  "brief_v2": {
    "summary": { "covered": 7, "pending_client": 15, "pending_domain": 56, "na": 7, "applicable": 78 },
    "rewritten_places": ["1.5", "2.1"]
  }
}
```

(The real answer lists all 28 open ids.)

**What it means:**

- Both blocking gaps closed, so `blocking_open` is now 0. The brief was rewritten in two places (1.5 and 2.1).
- Only `confirmed` (or `not applicable`) closes a gap. `pending` leaves it `ANSWERED`; a vague answer or a missing status leaves it `PARTIALLY_CLOSED`.
- Always fill *Evidence or reference*. Without it the gap still closes, but the report flags it as closed without a source.
- An answer written as a testable sentence, like the one under `GAP-ACCEPTANCE`, becomes a testable requirement (an [EARS](01-what-is-ignite-sentinel.md#glossary) requirement): here `REQ-EARS-001`, pattern `event`.
- An id that is not in `gaps.md` is not applied: it shows up in `unknown_gap_ids` or `closure_findings`. Check the id if one appears there.

### 7. Check maturity

**Tell the assistant:** "Is the requirement ready for specs?"

Specs should only be written on a mature requirement.

```text
/maturity ALTA_PROV
```

| In | Out |
|---|---|
| The gaps and the brief | `workspaces/_own/projects/ALTA_PROV/2_work/requirement_maturity_report.md` (domain readiness and the verdict) and the readiness matrix `.sentinel/state/discovery/development_readiness.json`, which shows, per lens, what is confirmed, assumed or open |

Real result (abridged):

```json
{
  "readiness": "READY_FOR_SPECS",
  "blocking_gaps": [],
  "metrics": { "gap_total": 30, "gaps_closed": 2, "open_gaps_by_severity": { "medium": 28 }, "requirement_quality_score": 0.75, "...": "..." }
}
```

`/next` then says:

```json
{
  "key": "specs",
  "title": "Prepare PRD and specs",
  "text": "Run /specs ALTA_PROV. No blocking gap is open: /specs does not wait for the other gaps. Close them with /resolve-gaps whenever the answers arrive, or leave them marked as pending.",
  "command": "/specs ALTA_PROV"
}
```

**What it means:** you may go on to specs. The other open questions are not lost: they stay visible as pending marks in the brief and the PRD. If `/maturity` says `BLOCKED` (it lists the blocking gaps), go back to step 5 for another round. If the scope is too big for one delivery, see [release split](09-big-changes-in-releases.md#1-ask-whether-to-split) before specs.

Optional: ask a fresh AI reader whether the brief is enough to start building, with `/self-review ALTA_PROV --sufficiency --source sufficiency.json` (the `sentinel-self-review` skill writes that file).

### 8. Generate the PRD and specs

**Tell the assistant:** "Write the PRD and the specs."

The PRD is the readable product document; the spec units are small pieces an implementation team can take one at a time.

```text
/specs ALTA_PROV
```

| In | Out |
|---|---|
| The brief and the confirmed requirements | The PRD `workspaces/_own/projects/ALTA_PROV/3_deliverables/prd/prd.md`, an index `3_deliverables/specs/specs.md`, and one spec unit per confirmed requirement under `3_deliverables/specs/units` (here `SPEC-U-001.md`) |

Real result (abridged):

```json
{
  "prd_id": "PRD-001",
  "spec_id": "SPEC-001",
  "prd_path": ".../3_deliverables/prd/prd.md",
  "path": ".../3_deliverables/specs/specs.md",
  "prd_section_readiness": { "coverage_score": 0.385, "sections_populated": 5, "sections_total": 13, "...": "..." },
  "warnings": [ "PRD section 2 (Scope) is below threshold; feed it via `GAP-PRODUCT-ASIS-TOBE`.", "..." ],
  "specs_gate": { "threshold": 0.75, "strict": false, "below_threshold": true }
}
```

**What it means:** 5 of the PRD's 13 sections are filled; the others wait for an answer, and each warning names the gap that feeds the section. `/status` now shows stage `READY_FOR_BACKLOG` and the next step *Prepare the backlog*. Domain teams can ask for more context with `/context-request ALTA_PROV --domain technology`.

### 9. Generate the backlog

**Tell the assistant:** "Write the backlog."

The team builds from stories, not from a PRD.

```text
/backlog ALTA_PROV
/backlog-status ALTA_PROV
```

| In | Out |
|---|---|
| The PRD and the spec units | Under `workspaces/_own/projects/ALTA_PROV/3_deliverables/backlog`: the epic `EPIC-001.md`, one file per story (`US-001.md`), the board `BACKLOG.md` and the build order `SLICE-PLAN.md` (the [slice plan](01-what-is-ignite-sentinel.md#glossary)); also `.sentinel/state/backlog/implementation_readiness.json` and `slice_plan.json` |

Real result of `/backlog` (abridged):

```json
{
  "epic_id": "EPIC-001",
  "story_id": "US-001",
  "acceptance_id": "AC-001",
  "path": ".../3_deliverables/backlog/EPIC-001.md",
  "story_count": "1",
  "epic_count": "1",
  "backlog_board": ".../3_deliverables/backlog/BACKLOG.md",
  "slice_plan": ".../3_deliverables/backlog/SLICE-PLAN.md"
}
```

`/backlog-status` refreshes the board. Real result (abridged):

```json
{
  "summary": { "stories_total": 1, "epics_total": 1, "status_counts": { "Draft": 1, "Ready": 0, "...": 0 }, "avg_readiness_score": 0.6, "blocker_count": 1 },
  "gate": { "verdict": "WARN", "warning_count": 1, "warnings": [ { "story_id": "US-001", "message": "Pending execution field: commands; ...; DoR: Assign a human owner with /story-status --owner before treating the story as Ready." } ] }
}
```

**What it means:** one story exists, `US-001`, from the one confirmed requirement. It is `Draft`: not ready to start until it passes the Definition of Ready. Its text reads: "As the Purchasing analysts, I want to send the supplier registration to the approvals queue of the Head of Purchasing when an analyst submits a supplier registration above the approval threshold". The story takes its language from the answers: write them in the language of the project, or the sentence mixes two languages. It has no "so that ..." clause: the answers gave no benefit and Sentinel does not invent one (confirm the project objective and it appears). A title longer than the limit ends at a whole word with an ellipsis ("... the system shall send…") in `US-001.md` and in the epic file `EPIC-001.md`. The board (`BACKLOG.md`) does not show the title. Whatever is missing stays visible in the story as `[PENDING INPUT]` or `[PENDING DOMAIN CONTEXT]`, never invented.

### 10. Check quality

**Tell the assistant:** "Check the quality of the backlog and write the test cases."

Each story should be small, valuable and testable before a team takes it.

```text
/quality ALTA_PROV
```

| In | Out |
|---|---|
| The backlog | Test cases under `workspaces/_own/projects/ALTA_PROV/3_deliverables/tests` (here `TC-001.md`) and the audit `2_work/quality/backlog_readiness_audit.md`, which scores each story ([INVEST, SPIDR](01-what-is-ignite-sentinel.md#glossary), vertical slicing) |

Real result (abridged):

```json
{
  "test_cases": ["TC-001"],
  "count": 1,
  "audit": ".../2_work/quality/backlog_readiness_audit.md",
  "verdict": "PARTIAL",
  "story_quality": {
    "US-001": { "score": 0.833, "status": "WARN", "verdict": "review-before-handoff", "threshold": 0.8, "...": "..." }
  }
}
```

**What it means:** the overall result is `PARTIAL`. `US-001` scored 0.833 and carries the warning *Story must be small but still independently meaningful, testable and useful.* Read each warning and decide; the audit feeds the Definition of Ready checks.

### 11. Audit and hand off

**Tell the assistant:** "Check that everything is linked and healthy before I hand off."

Before you hand off, check that everything is linked, healthy and consistent.

```text
/trace ALTA_PROV
/health ALTA_PROV
/validate ALTA_PROV
/status ALTA_PROV
```

| In | Out |
|---|---|
| The whole workspace | The trace matrix and graph under `workspaces/_own/projects/ALTA_PROV/3_deliverables/traceability` (`traceability_matrix.md`, `traceability_graph.md`; the graph data is `.sentinel/state/traceability_graph.json`) and the health report `2_work/health/health_report.md` (its data: `.sentinel/state/health_report.json`) |

Real results: `/health` answered

```json
{ "verdict": "CLEAN", "findings": [], "warnings": [], "...": "..." }
```

`/validate` answered `"verdict": "VALID"` with no findings (abridged), and its warnings say how thin the documents still are:

```json
{
  "verdict": "VALID",
  "findings": [],
  "warnings": [
    "project-brief.md has no evidence-backed signals (15 pending markers): it is mostly scaffolding. Resolve gaps and re-run /specs before downstream handoff.",
    "prd.md is partially evidence-backed (score 0.433): 17 pending markers remain.",
    "..."
  ]
}
```

`/next` then names the step *Validate and hand off*. `/status` (abridged) still says the project is not ready to build, and why. The `health` line of `/status` is what `/health` computes at that moment, so the two never disagree; `/status` writes nothing.

```json
{
  "health": "CLEAN",
  "readiness_stage": "READY_FOR_BACKLOG",
  "verdict": {
    "verdict": "NOT_READY",
    "blockers": [ "The project brief says: Ready to build: no. 15 pending marks block (§7). Close the gaps its pending marks name." ],
    "ready_to_build": { "ready": false, "line": "Ready to build: no. 15 pending marks block (§7)." }
  },
  "gap_counts": { "open": 28, "closed": 2, "blocking_open": 0, "total": 30 }
}
```

**What it means:** the structure is sound and the first story is traced from the request to its test case, but the brief still has open questions that block a full build. The stage stays `READY_FOR_BACKLOG` once the backlog and the quality check exist; it does not move on. You can hand off what is confirmed, as a draft, and keep closing the rest: each new answer goes through `/resolve-gaps`, and the brief, specs and backlog follow. The verdict turns `READY` (or `READY_WITH_WARNINGS`) when the blocking pending marks are closed.

**Next:** move stories with `/story-status`, export what you hand off with `/export`, and bring implementation findings back with `/implementation-feedback`. See [handoff and export](06-deliver-and-follow.md#handing-off-to-the-delivery-team). Sentinel does not export the backlog, the stories or the test cases to Jira or Azure DevOps, and it does not estimate: the files above are the deliverable.

## If the project was already started

**Tell the assistant:** "The project is already under way. I have the original request, the committee minutes and the backlog the team built. Where do I start?"

Door 2 of [Where do I start?](01-what-is-ignite-sentinel.md#where-do-i-start) uses the same walk, with one difference in step 2: load the main request with `/ingest`, then every other document with `/sync`, one at a time. A file from a folder outside the root needs its kind (`--kind meetings`, `--kind product`, ...): it decides the kind folder the copy goes to. If you drop the files into their kind folders yourself instead, one bare `/sync ALTA_PROV` registers them all where they are. Run `/ingest` first: a bare `/sync` before it is refused (exit 3, `No request is loaded yet: /sync registers nothing before /ingest.`), and a `/sync --source` before it stops with exit 4 (`Cannot refresh knowledge ledger before gaps.md exists.`) after registering the file; run the same `/sync --source` again once the request is in. The bare scan reads only `.md`, `.txt`, `.html`, `.htm` and `.docx`: a PDF or a spreadsheet in a kind folder is skipped without a word, so convert it first and check `/sources ALTA_PROV` afterwards ([Loading files went wrong](13-when-something-went-wrong.md#loading-files-went-wrong)). A real run on the same project, with the committee minutes and a backlog built outside Sentinel (in a clone, the two example files are `tests/fixtures/inc9b/minutes_committee_en.md` and `tests/fixtures/inc9b/backlog_external_alta_en.md`; save them in `../compras/`):

```text
/init ALTA_PROV
/ingest ALTA_PROV --source ../compras/request_alta_en.md
/sync ALTA_PROV --source ../compras/minutes_committee_en.md --kind meetings
/sync ALTA_PROV --source ../compras/backlog_external_alta_en.md --kind product
/brief ALTA_PROV --profile UI --genesis brownfield-extension
```

| What | Which command | Role it gets | Where it lands |
|---|---|---|---|
| The main request: the original or the most complete document | `/ingest` | The request: source `F-01`, authority `client_document` | `1_sources/request/request_alta_en.md` |
| Meeting minutes | `/sync` | Source `F-02`, authority `minutes` | `1_sources/meetings/minutes_committee_en.md` |
| The backlog the team built | `/sync --kind product` | Source `F-03`, authority `client_document` (the default of `product/`) | `1_sources/product/backlog_external_alta_en.md` |

Each `/sync` opens an event record (`EVT-001`, `EVT-002`) and names what the document touches, for example `"affected": ["GAP-001", "DEC-001", "DISC-003", "REQ-001"]`. The kind folder gives each source its authority, as the result of the backlog shows:

```json
"source_authority": {
  "source_id": "F-03",
  "authority": "client_document"
}
```

A file dropped at the root of `1_sources/` has no kind: it registers as `unsorted` with authority `unclassified`, stays out of cross-reads and precedence, and `/status` and `/next` ask you to sort it with `/sources ALTA_PROV --id F-NN --kind KIND`, which moves it into its folder. A finer authority within a kind is set with `/sources ALTA_PROV --id F-NN --authority KIND`.

- **Genesis.** If the system already exists and the project adds to it, use `--genesis brownfield-extension`; the other values are in step 3. The brief then lists `F-01`, `F-02` and `F-03` under its sources.
- **What is lost.** The minutes changed no question and no document: Sentinel printed `sentinel warning: Prose is stored and indexed, not interpreted: 1 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.` The backlog printed the same warning for 10 lines. Sentinel does not turn stories from Jira, Azure DevOps or a spreadsheet into its own stories: the file is evidence, and Sentinel writes its own backlog later from the brief and the specs. A decision in the old material that still holds must be written as an answer to the matching question, with its source.
- **The minutes are flagged for your review.** Sentinel cannot tell whether the line you loaded changes what is already agreed (here: "must now be approved by ..."), so it marks the change for a review. Until you review it the project health is `DIRTY`: `/quality` refuses and `/next` asks for the review.
- **The questions are asked again.** The old documents do not close any question by themselves.

#### The review that door 2 adds

**Tell the assistant:** "What should I do now?" (after the client answered)

After the answers of step 6 (`/resolve-gaps ALTA_PROV --source ../compras/answers_alta_en.md`), `/next` does not name `/specs` yet. It asks for the review (real result):

```json
{
  "project_id": "ALTA_PROV",
  "key": "health",
  "title": "Review the semantic change",
  "text": "Health is DIRTY, so /backlog, /quality and /refine-backlog refuse until this is done. Semantic change EVT-001 may invalidate downstream trace links (targets: GAP-001, DEC-001, DISC-003, REQ-001). Review the targets, then record the review with /trace ALTA_PROV --reviewed EVT-001; or apply the change as an answer (### GAP-...) and regenerate.",
  "command": "/trace ALTA_PROV --reviewed EVT-001",
  "skill": "sentinel-health"
}
```

A *semantic change* is a note that may change the meaning of something already agreed. The minutes say a registration must now be approved by someone; Sentinel stores the line but cannot tell what it replaces, so it asks you to look. You have two ways out:

- **It changes nothing that matters.** Record the review: `/trace ALTA_PROV --reviewed EVT-001` (add `--reason "..."` to say why). Real result: `"reviewed_links": 4`, `"health": "CLEAN"`. Use the id `/next` prints: ids are assigned by Sentinel in the order the notes arrive.
- **It does change something.** Write it as an answer (`### GAP-...`) and run `/resolve-gaps`; the documents are regenerated from it.

When two `/sync` notes each flagged links, `/health` and `/view --artifact readiness` always name the oldest pending one; `/trace --reviewed EVT-nnn` takes that one, then `/health` names the next. `/maturity`, `/specs` and the first `/backlog` run while the review is pending, but `/quality` refuses (exit 4) until you record it. After `/trace ALTA_PROV --reviewed EVT-001`, `/next` names `/specs` and the walk goes on as in steps 8 to 11. More in [New source midway](10-new-source-midway.md).

More on the choices in [Where do I start?](01-what-is-ignite-sentinel.md#where-do-i-start) and [New source midway](10-new-source-midway.md).

## Commands at a glance

The commands of the walk, and the ones you reach next, with the example project:

| You want to | Command |
|---|---|
| Check that Sentinel works | `/doctor` |
| Start a project | `/init ALTA_PROV` |
| Load the client's request | `/ingest ALTA_PROV --source ../compras/request_alta_en.md` |
| Confirm what kind of system it is (once) | `/brief ALTA_PROV --profile UI --genesis greenfield` |
| Know what to do next | `/next ALTA_PROV` |
| Get the questions to send to the client | `/export ALTA_PROV --artifact gaps --format interview` |
| Process the client's answers | `/resolve-gaps ALTA_PROV --source ../compras/answers_alta_en.md` |
| Bring in a meeting note, an email or a new document version | `/sync ALTA_PROV --source ../compras/minutes_committee_en.md --kind meetings` |
| Check whether it is ready for specs | `/maturity ALTA_PROV` |
| Write the PRD, the backlog and the test cases | `/specs ALTA_PROV`, then `/backlog ALTA_PROV`, then `/quality ALTA_PROV` |
| See where the project stands | `/status ALTA_PROV` |
| Review a document in your browser | `/view ALTA_PROV --artifact brief` |
| See all projects of this client | `/dashboard` |
| A change or new feature on something that already exists | `/ingest ALTA_PROV --source ../compras/change-note.md --change` (walkthrough: [Scenario 11](12-scenarios-change.md#scenario-11-a-change-on-something-that-already-exists)) |
| Cross a change request with the existing system, the new prototype and itself | Say "cross the request with the prototype"; `/cross ALTA_PROV --change CHG-001` (the existing system is crossed by `/harvest --change`) |
| Extract a change request element by element | `/extract ALTA_PROV --change CHG-001` |

Every command, with its options and what it refuses, is in the [command reference](16-command-reference.md). What to do in each situation is in [From request to brief](04-from-request-to-brief.md) and [Open a change](07-open-a-change.md), and complete examples are in [Scenarios for a project](11-scenarios-project.md) and [Scenarios for a change](12-scenarios-change.md).

## Organizing folders: one per client, one workspace per project

The folder you open in your assistant (or run Sentinel from) is the root. Every `/init` adds one project folder under its `workspaces/` folder, and every project folder has the same layout, organized by who uses each part.

**The four doors.**

- `1_sources/`: everything you give, one folder per kind of document. These files are yours. Sentinel writes there only to mask a secret in place, to copy once a file you pass from outside the root, to keep the dated copy of answers you typed in `2_work/`, and to move a file when you sort it.
- `2_work/`: what you review and answer while the requirement matures: `gaps.md`, the question round, decisions, and the reports of each answer, sync and audit.
- `3_deliverables/`: what you hand over: the brief, the PRD, the specs, the backlog, the test cases, the traceability, the HTML views and the exports. A release series from `/split` goes under `3_deliverables/releases/R<n>/`.
- `4_changes/CHG-NNN/`: one change on something already built, with its own `1_sources/`, `2_work/` and `3_deliverables/`. The stories and the epic of a change live in its own `3_deliverables/backlog/` while the change is open (tagged with the change); closing a change moves them into the project backlog.

Sentinel keeps its own files in `.sentinel/`: `.sentinel/state/` is versioned (the project state, the source list, the trace graph, the logs) and `.sentinel/cache/` is rebuildable and git-ignored (the search index, the context packs, the unmasked originals of masked files). You never edit either. Next to the doors sit your settings, `sentinel.config.yaml`, and a `README.md` index headed "Generated by Sentinel — do not edit": the four doors, the kinds with how many sources each holds, the files still waiting for a kind, the deliverables with their status, the changes and the next step.

**The nine kinds.** The folder you drop a file in declares what it is. The kind gives the source its default authority (which source wins a contradiction) and the search domain it is indexed under.

| Folder | What to drop | Compras example |
|---|---|---|
| `request/` | The client's request, as it arrived | The supplier-registration request |
| `answers/` | Answers to gaps, from the client or a domain owner | The Head of Purchasing's answered interview script |
| `meetings/` | Transcripts and minutes | The purchasing committee minutes |
| `conversations/` | BA or team notes; Slack, mail or Teams threads | A mail thread with Accounts Payable about the tax id check |
| `design/` | Prototypes, system design, journeys, UX documents | The HTML prototype of the registration form |
| `technology/` | As-is surveys, SAD, API contracts, data dictionaries | The supplier API contract, or the as-is SAD of the supplier master |
| `regulations/` | Laws, norms, standards | The supplier tax-registration norm |
| `product/` | Business and product context, prior briefs and plans | The backlog the team built before Sentinel, or the brief of the previous release |
| `quality/` | Test strategy, non-functional requirements, QA context | The purchasing test strategy |

A file you drop in its folder is the source: a bare `/sync ALTA_PROV` registers every new file under `1_sources/` where it is, with nothing copied. A file from a folder outside the root needs its kind: `/sync ALTA_PROV --source ../compras/minutes_committee_en.md --kind meetings` copies it once into `meetings/` (refused without `--kind`, with the list of kinds). `/ingest` puts its file in `request/` and `/resolve-gaps` in `answers/` unless told otherwise.

**Unsorted files.** A file at the root of `1_sources/`, or in a folder that is not one of the nine, registers as kind `unsorted` with authority `unclassified`. It is indexed, but kept out of cross-reads and of the precedence rules, and `/status` and `/next` ask you to sort it with `/sources ALTA_PROV --id F-NN --kind KIND`, which moves it into the kind folder and keeps its old path as an alias.

**The client level.** Projects live under a client folder:

```text
C:\work\                          the folder you open: the root
├── dashboard.html                /dashboard: every project of this root side by side
└── workspaces\
    ├── _own\                     the default client: projects created without --client
    │   └── projects\
    │       └── LAB\              /init LAB
    └── COMPRAS\                  a client folder
        ├── CLIENT.md             generated index of the client
        ├── .gitignore
        ├── .sentinel\state\client.json
        └── projects\
            ├── ALTA_PROV\        /init ALTA_PROV --client COMPRAS
            └── CATALOGO\         /init CATALOGO --client COMPRAS
```

- **`/init ALTA_PROV --client COMPRAS`** creates the project under `workspaces/COMPRAS/projects/ALTA_PROV/`. Without `--client` it goes under `workspaces/_own/projects/`, as in the walk above. `_own`, `_template`, `projects` and `library` are reserved names.
- **A folder is a client when it holds `.sentinel/state/client.json`.** The client folder also gets `CLIENT.md` (a generated index, not to edit), its own `.gitignore` and `projects/`.
- **The project id is unique across all clients.** Every command takes only the project id (`/status ALTA_PROV`), never the client, so keep the id short (`ALTA_PROV`, not `ALTA_PROV_COMPRAS_2026`).
- **`/dashboard` shows every project of the root.** It covers every workspace under the folder you run it from and writes `dashboard.html` there.
- **Each project is independent.** It has its own questions, brief, backlog and links. A document that serves several projects of the same client is stored once in the client library (`/library COMPRAS --add FILE --kind KIND`, or `--promote PROJECT F-NN` for one a project already has) and each project links it with `/sources PROJECT --link L-NN`; see [`library`](16-command-reference.md#library).
- **This works best with the Claude Code plugin or an installed package**, which run in any folder. In a copy (clone) of the Sentinel repository, the clone itself is the root, so every client shares the clone's `workspaces/` folder and one dashboard. If you work from a clone, keep one clone per client.
- **The client folder is the unit a team versions in git**: see [Versioning your workspaces](20-appendix-customization-team.md#option-3-one-private-repository-per-client-folder).

## If something does not go as expected

A command that refuses says why and what to run first. The common cases (a wrong file ingested, a refusal, a file edited by hand) are in [When something went wrong](13-when-something-went-wrong.md).

## Next

[From request to brief](04-from-request-to-brief.md) covers the first half of the walk in depth: evidence, gaps, answers and maturity. [From brief to backlog](05-from-brief-to-backlog.md) covers specs, stories and test cases.

---

**Next:** [From request to brief](04-from-request-to-brief.md) · [Guide index](00-user-guide.md)
