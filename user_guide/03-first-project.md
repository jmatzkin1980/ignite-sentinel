# Your first project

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

## First run end to end

This walkthrough uses a made-up project, **ACME_PORTAL**: a web portal where a company's customers check their open invoices. Every output below comes from a real run of these exact commands, shortened. Your numbers may differ slightly with another request.

<!-- Diagram source: user_guide/images/guide-first-run.mmd (re-render with tools/render_doc_diagrams.py) -->
![The eleven steps of the first run, from creating the project with /init to the final audit, where step 7 sends you back to step 5 while maturity is BLOCKED.](images/guide-first-run.svg)

**Before you start.** In the folder you run Sentinel from, create a folder `input/` and save this request as `input/acme-request.md`:

```markdown
# ACME customer portal

ACME wants a web portal where account holders see their open invoices.
They log in with their customer number and download each invoice as a PDF.
Overdue invoices should stand out. Payments stay out of this first version.
The billing team owns the invoice data; it comes from the current billing system.
Go-live is wanted before the end of the quarter.
```

Optionally, check the setup first with `/doctor` (in a Claude Code clone, send `/sentinel /doctor`, because Claude Code has its own `/doctor`; with the plugin, `sentinel /doctor`). It ends with `"verdict": "PASS"`.

### 1. Create the project

**Why:** every project needs its own workspace.

```text
/init ACME_PORTAL
```

In a Claude Code clone, `/init` can start Claude Code's own project setup (it writes a `CLAUDE.md`) instead of Sentinel's. If that happens, send `/sentinel /init ACME_PORTAL`.

**What you see:** the path of the new folder, `workspaces/ACME_PORTAL/`. If you run `/status` now, it shows health `DIRTY`, stage `DISCOVERY_RAW` and the next step *Load the initial requirement*.

**What it means:** the project exists and nothing is known yet. `DIRTY` is expected at this point.

### 2. Load the request

**Why:** Sentinel needs the client's words as evidence before it can ask anything.

```text
/ingest ACME_PORTAL --source input/acme-request.md
```

**What you see:** a short summary: the request became source `F-01`, no secrets were masked, and the list of gaps was written to `01_discovery/gaps.md`. Open that file: each gap has a question, why it matters, what answering it unblocks, and an answer form.

**What it means:** discovery has run. Sentinel reads `.md`, `.txt`, `.html` and `.docx` files; it refuses a PDF or another binary file. If it answers *--source file not found*, check the path: it is read from the folder you run Sentinel from.

### 3. Confirm the brief settings

**Why:** the brief needs to know what kind of system it describes (its [profile and genesis](01-what-is-ignite-sentinel.md#glossary)). You do this once, right after the first `/ingest`.

Ask for the next step, and Sentinel proposes the values:

```text
/next ACME_PORTAL
```

> *Confirm the brief settings.* This project compiles the brief v2. Confirm its profile and genesis once with /brief; the suggested values come from the raw input, so check them first.
> Command: `/brief ACME_PORTAL --profile UI --genesis greenfield`

A portal with screens on a new build is `UI` and `greenfield`, so confirm:

```text
/brief ACME_PORTAL --profile UI --genesis greenfield
```

**What you see:** the path of the brief, `02_requirements/project-brief.md`, and a summary of its sections, all still pending at this point.

**What it means:** the brief exists. Open it: where nothing is confirmed yet it shows a pending mark such as `⏳ PENDING (GAP-BRIEF-S1)`, and near the top a line *Ready to build: no.* From now on, every answer you process rewrites the brief in place.

If you are not sure which values fit, run `/brief ACME_PORTAL` without the settings first to see Sentinel's proposal. That run writes a provisional brief in the older layout and opens the critical gap `GAP-BRIEF-PROFILE`; both go away when you confirm. Combine profiles with commas (`--profile UI,REG`). `MIG` only goes with `--genesis brownfield-replacement`.

#### If you skip the brief settings

> [!WARNING]
> Until you confirm the settings, `/next` and `/status` keep asking for them, and `/maturity` opens the critical gap `GAP-BRIEF-PROFILE` and answers `BLOCKED`. So `/specs` and `/backlog` refuse, and no brief carries the answers you process in the meantime (they are kept). Confirming with `/brief ACME_PORTAL --profile ... --genesis ...` closes the gap and compiles the brief from everything answered so far.

### 4. Ask for the next step

**Why:** `/next` always tells you the one thing to do now.

```text
/next ACME_PORTAL
```

> *Waiting for client answers.* Send the client the interview script (/export --artifact gaps --format interview) and run /resolve-gaps when answers return.

**What it means:** Sentinel has done what it can until the client replies. `/status ACME_PORTAL` gives the same step plus the bigger picture. In this run it showed 35 gaps, 4 of them blocking (`GAP-ACCEPTANCE`, `GAP-OBJECTIVE`, `GAP-SCOPE`, `GAP-USERS`), stage `CLIENT_RESPONSE_NEEDED` and verdict `NOT_READY`.

### 5. Plan a question round and share it

**Why:** the client needs the questions in a form they can answer, and you need to know which ones to raise first.

```text
/gaps ACME_PORTAL --top 5
/export ACME_PORTAL --artifact gaps --format interview
```

**What you see:**

- `/gaps --top 5` writes `01_discovery/gap_round.md`: the five questions most worth asking now, for your own meeting plan. In this run: `GAP-SCOPE`, `GAP-OBJECTIVE`, `GAP-USERS`, `GAP-BACKLOG-SLICING-READINESS` and `GAP-BRIEF-S1`.
- `/export` writes the interview script, `08_context_packs/exports/gaps-interview.md`. It holds **every** question that is not closed yet, not only the five: first the *Blocking questions*, then the *Follow-up questions*, grouped by topic (*Business goals and rules*, *Product scope*, *Quality and testing*, ...). Each question keeps its gap id and has an empty form: *Answer*, *Owner / source*, *Evidence or reference*, *Decision status*.

**What it means:** send the client the interview script, not `gaps.md`. The gaps file is your working list, with technical details and closed gaps; the script leaves out the brief settings question, which only you answer. Some questions come from keyword checks, so read the script and delete any question that does not fit before you send it.

To route questions to people, register who owns which topic, for example `/stakeholders ACME_PORTAL --add --name "Head of Billing" --domain business`. The next export then groups the questions by person.

Optional: let an AI assistant look for more gaps before you ask (`/annotate`, `/challenge`, `/scrutinize`). See [Workflows](00-user-guide.md).

### 6. Process the answers

**Why:** confirmed answers are what close gaps and fill the brief.

The client writes each answer in the form under its question, keeping the `### GAP-...` heading. For example:

```text
### GAP-SCOPE

- Answer: In scope: log in, list open invoices, download an invoice as PDF, highlight overdue invoices. Out of scope: payments, disputes.
- Owner / source: Product owner
- Evidence or reference: Kick-off meeting, minutes item 3
- Decision status: confirmed
```

In this run, the answered file confirmed the four blocking gaps, and gave one more answer with `Decision status: pending`. Save the answered copy as `input/acme-answers.md` and process it:

```text
/resolve-gaps ACME_PORTAL --source input/acme-answers.md
```

**What you see:** which gaps closed (here `GAP-OBJECTIVE`, `GAP-USERS`, `GAP-SCOPE`, `GAP-ACCEPTANCE`), which are answered but not closed (here the `pending` one), and which are still open. A report is written to `07_changes/00_client_responses/acme-answers_gap_resolution_report.md`, and the brief is rewritten in the places the answers fill.

**What it means:**

- Only `confirmed` (or `not applicable`) closes a gap. `pending` leaves it `ANSWERED`; a vague answer or a missing status leaves it `PARTIALLY_CLOSED`.
- Always fill *Evidence or reference*. Without it the gap still closes, but the report flags it as closed without a source.
- An answer written as a testable sentence, such as "When an account holder opens the portal, the system shall list every open invoice with its number, amount and due date.", becomes a testable requirement (an [EARS](01-what-is-ignite-sentinel.md#glossary) requirement).
- In this run `/status` now showed health `CLEAN` (no blocking gap is open) and stage `DOMAIN_RESPONSE_NEEDED` (other questions still wait for the domain teams).

### 7. Check maturity

**Why:** specs should only be written on a mature requirement.

```text
/maturity ACME_PORTAL
```

**What you see:** `READY_FOR_SPECS` (or `BLOCKED` with the list of blocking gaps). It also writes `01_discovery/requirement_maturity_report.md` and the readiness matrix, which shows, per lens, what is confirmed, assumed or open. `/next` then says:

> *Resolve pending gaps.* No blocking gap is open. Close the remaining ones if you can, or move on: run /brief, then /specs.

**What it means:** you may go on to specs. The other open questions are not lost: they stay visible as pending marks in the brief and the PRD. If `/maturity` says `BLOCKED`, go back to step 5 for another round. If the scope is too big for one delivery, see [release split](09-big-changes-in-releases.md#the-scope-is-too-big-for-one-release) before specs.

Optional: ask a fresh AI reader whether the brief is enough to start building, with `/self-review ACME_PORTAL --sufficiency --source sufficiency.json` (the `sentinel-self-review` skill writes that file).

### 8. Generate the PRD and specs

**Why:** the PRD is the readable product document; the spec units are small pieces an implementation team can take one at a time.

```text
/specs ACME_PORTAL
```

**What you see:** the PRD at `03_specs/prd.md`, an index at `03_specs/specs.md`, and one spec unit per confirmed requirement under `03_specs/units/` (here `SPEC-U-001.md`). The summary shows which of the PRD's 13 sections are filled and which still wait for an answer; in this run 5 were filled.

**What it means:** `/status` now shows stage `READY_FOR_BACKLOG` and the next step *Prepare the backlog*. Domain teams can ask for more context with `/context-request ACME_PORTAL --domain technology`.

### 9. Generate the backlog

**Why:** the team builds from stories, not from a PRD.

```text
/backlog ACME_PORTAL
/backlog-status ACME_PORTAL
```

**What you see:** `/backlog` writes the epics and stories under `04_backlog/`, a build order (`SLICE-PLAN.md`, the [slice plan](01-what-is-ignite-sentinel.md#glossary)) and the board `04_backlog/BACKLOG.md`. In this run: one value story, `US-001` (list the open invoices), and one [enabler](01-what-is-ignite-sentinel.md#glossary) story, `US-002` (shared audit and observability evidence), in a separate epic. `/backlog-status` refreshes the board: both stories are `Draft`, with warnings such as *Assign a human owner with /story-status --owner before treating the story as Ready.*

**What it means:** the stories exist, but they are not ready to start until they pass the Definition of Ready. Whatever is missing stays visible in the story as `[PENDING INPUT]` or `[PENDING DOMAIN CONTEXT]`, never invented.

### 10. Check quality

**Why:** each story should be small, valuable and testable before a team takes it.

```text
/quality ACME_PORTAL
```

**What you see:** test cases (here `05_quality/TC-001.md` and `TC-002.md`) and the audit `05_quality/backlog_readiness_audit.md`, which scores each story ([INVEST, SPIDR](01-what-is-ignite-sentinel.md#glossary), vertical slicing). In this run the overall result was `PARTIAL`: `US-001` scored 0.83 with the warning *Story must be small but still independently meaningful, testable and useful.*

**What it means:** read each warning and decide; the audit feeds the Definition of Ready checks.

### 11. Audit and hand off

**Why:** before you hand off, check that everything is linked, healthy and consistent.

```text
/trace ACME_PORTAL
/health ACME_PORTAL
/validate ACME_PORTAL
/status ACME_PORTAL
```

**What you see:** in this run, `/health` answered `CLEAN` with no findings, `/validate` answered `VALID`, and `/next` said *Validate and hand off*. `/status` still answered `NOT_READY`, with the reason:

> The project brief says: Ready to build: no. 16 pending marks block (§7). Close the gaps its pending marks name.

**What it means:** the structure is sound and the first story is traced from the request to its test case, but the brief still has open questions that block a full build. You can hand off what is confirmed and keep closing the rest: each new answer goes through `/resolve-gaps`, and the brief, specs and backlog follow. The verdict turns `READY` (or `READY_WITH_WARNINGS`) when the blocking pending marks are closed.

**Next:** move stories with `/story-status`, export what you hand off with `/export`, and bring implementation findings back with `/implementation-feedback`. See [handoff and export](06-deliver-and-follow.md#handing-off-to-the-delivery-team).
