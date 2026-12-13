# Deliver and follow

## When to use this page

Use it when the backlog exists and you want to do one of four things: decide when you can hand off, hand the documents to the delivery team, show progress to someone who does not read Markdown, or follow the build and bring its findings back. It also covers what to do when you come back to a project after weeks, and when one client has several projects.

The example is still **ALTA_PROV**, the made-up supplier registration project, with one story, `US-001`, and the state that [From brief to backlog](05-from-brief-to-backlog.md) left it in. That page says what the products are (PRD, specs, user stories, test cases); this page says how they leave the workspace and how to look at them.

<!-- Diagram source: user_guide/images/journey-deliver.mmd (re-render with tools/render_doc_diagrams.py) -->
![The way out: final checks, a verdict, then documents to send, pages to look at and files the team reads; the delivery team moves the stories and brings findings back, and a finding that changes the scope becomes a change.](images/journey-deliver.svg)

## Ask it like this

| You say | Section |
|---|---|
| "Can we hand this off? What is still missing?" | [When to hand off](#when-to-hand-off) |
| "We are about to hand off ALTA_PROV. Run the final checks and tell me what's next." | [Handing off to the delivery team](#handing-off-to-the-delivery-team) |
| "Build the dashboard of all my projects and open it." | [Showing progress to the sponsor or the client](#showing-progress-to-the-sponsor-or-the-client) |
| "US-001 is in review. Later: it is done, the evidence is in this file." | [Follow the stories](#follow-the-stories) (and [the status moves](05-from-brief-to-backlog.md#stories-need-reshaping-or-moving)) |
| "While building US-001 we found a problem. Register it as implementation feedback." | [The development team asks a question or finds a problem](#the-development-team-asks-a-question-or-finds-a-problem) |
| "Show me the readiness view, the diagrams and the backlog page." | [The visual deliverables](#the-visual-deliverables) |
| "Write the user manual of the prototype and show it." | [User manual from a prototype](#user-manual-from-a-prototype) |
| "Show me the release summary." | [Release summary](#release-summary) |
| "I'm picking up ALTA_PROV after three weeks. Where does it stand?" | [Picking up a project after weeks](#picking-up-a-project-after-weeks) |
| "Create a second project for the same client." | [Several projects for the same client](#several-projects-for-the-same-client) |

## Reading results

Each command prints a summary. In chat, the assistant reads it for you and tells you what it means; in a terminal, you see it as structured text. The parts that matter most are the **next step** and, for `/status`, the **verdict** and its reasons.

When a command refuses, it says why, and often adds a line that starts with `next step:` naming the command to run. Do that, or run `/next`. What to do for each kind of refusal is in [When something went wrong](13-when-something-went-wrong.md#a-command-refused) and the rest of that page.

Every command prints JSON on standard output. The fields to look at:

| Command | Look at |
|---|---|
| `/status` | `verdict.verdict` and `verdict.blockers` (`verdict` is an object), `gap_counts`, `readiness_stage`, `next_step` (text) and `next_action` (the same step as an object) |
| `/next` | `title`, `text`, `command` |
| `/maturity` | `readiness`, `blocking_gaps` |
| `/brief` | `brief_settings.confirmed`, `brief_settings.proposal`, `warnings` |
| `/validate` | `verdict`, `health_blockers` |

`/status` always exits 0, even for `NOT_READY`; read the verdict. A failing command prints `sentinel error: ...` and often `next step: ...` on standard error, and exits with:

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Unexpected error, a traceback follows. It is a genuine bug; report it. |
| 2 | Wrong usage: a missing required option or an unknown value |
| 3 | Invalid input: a bad value, a `--source` file that does not exist, an unsupported file, a refused payload |
| 4 | Gate refusal: a missing prerequisite or the project's state (health, phase) stops the command |
| 5 | Unfavourable verdict: `/validate` not `VALID`, `/doctor` not `PASS` |
| 6 | Workspace busy: another command holds the workspace lock (it waits 10 seconds first) |

The durable project state is `.sentinel/state/state.json`. Values that can be recomputed live in `.sentinel/cache/derived/state.json`. Every project command (all except `/init`, `/doctor` and `/dashboard`) appends one line to `.sentinel/state/command_log.jsonl`; `/dashboard` adds nothing to it. The full list is in the [command reference](16-command-reference.md#exit-codes). Commands that only look (such as `/status`, `/health`, `/next`, `/view`) change no document of the project and no answer. They still leave a trace: a line in `.sentinel/state/command_log.jsonl`, one in `.sentinel/state/command_protocol_log.md`, and the `last_command` record in `state.json`. Two of them also write their own result: `/health` refreshes `2_work/health/health_report.md` and `.sentinel/state/health_report.json`, and `/view` writes its HTML page.

## When to hand off

**When this happens.** You wonder if the documents are ready to leave the team.

**Tell the assistant:** "Can we hand this off? What is still missing?"

**You'll see:** The verdict of `/status` with its reasons, and the next step.

**What it means:** One rule decides it. Hand off when all three hold:

1. Health is `CLEAN` (nothing blocks, nothing is stale). Check it with `/health` (it lists each finding); the `health` line of `/status` shows the same verdict.
2. The validation says `VALID`. `VALID` means the files are well formed; if `/health` still lists a blocker, `/validate` names it in `health_blockers` and in its warnings with the next step, so rule 1 is the one that stops you.
3. The verdict is `READY` or `READY_WITH_WARNINGS`, and you understand each warning.

The verdict looks at the **pending marks** of the brief: the places where the client still owes an answer. While a mark that blocks remains, the verdict is `NOT_READY`, and `/export --final` refuses. A first project normally ends there: [Your first project](03-first-project.md#11-audit-and-hand-off) ends with 15 pending marks that block, so the first hand-off is a **draft**: the exported brief and PRD carry a "DRAFT" banner. That is a fine way to hand off what is confirmed, as long as you and the receiver know it. To change the verdict, close the questions the marks name.

Here is what that takes in ALTA_PROV. The 15 marks that block are named by nine questions: the business rules, the user flow, what the prototype must validate, the quality handoff, the glossary, and four questions about the brief itself (`GAP-BUSINESS-RULES`, `GAP-DESIGN-FLOW`, `GAP-DESIGN-PROTOTYPE-INPUT`, `GAP-QUALITY-HANDOFF`, `GAP-PRD-GLOSSARY-GOVERNANCE`, `GAP-BRIEF-S1` to `GAP-BRIEF-S4`).

**Tell the assistant:** "The client answered the nine questions in ../compras/answers_alta_ready_en.md. Process them and tell me if we can hand off."

```text
/resolve-gaps ALTA_PROV --source ../compras/answers_alta_ready_en.md
/status ALTA_PROV
```

Real result of `/resolve-gaps` (abridged): nine more questions closed, 19 still open (none blocks).

```json
{
  "closed": [ "GAP-BUSINESS-RULES", "GAP-QUALITY-HANDOFF", "GAP-PRD-GLOSSARY-GOVERNANCE", "GAP-DESIGN-FLOW", "GAP-DESIGN-PROTOTYPE-INPUT", "GAP-BRIEF-S1", "GAP-BRIEF-S2", "GAP-BRIEF-S3", "GAP-BRIEF-S4" ],
  "answered": [],
  "partially_closed": [],
  "open": [ "GAP-PRD-PERSONA-DETAIL", "...": "..." ],
  "gap_counts": { "open": 19, "answered": 0, "partially_closed": 0, "closed": 11, "blocking_open": 0, "total": 30 },
  "...": "..."
}
```

Real result of `/status` (abridged): the verdict changed.

```json
{
  "verdict": {
    "verdict": "READY_WITH_WARNINGS",
    "blockers": [],
    "warnings": [ "Not implementable from discovery evidence: RU-001.", "Development certainty: NOT_READY_OPEN_UNCERTAINTY.", "..." ],
    "ready_to_build": { "ready": true, "line": "Ready to build: yes. No pending mark blocks." },
    "...": "..."
  },
  "...": "..."
}
```

#### What the answers look like

The client's file has one block per question, in the same four-line shape as the interview script (see [the client sent answers](04-from-request-to-brief.md#the-client-sent-answers)). In a clone the whole file is `tests/fixtures/inc9b/answers_alta_ready_en.md`; save it as `../compras/answers_alta_ready_en.md` to repeat this step. Five blocks answer a question in plain words. Here is the first one (the other four, `GAP-DESIGN-FLOW`, `GAP-DESIGN-PROTOTYPE-INPUT`, `GAP-QUALITY-HANDOFF` and `GAP-PRD-GLOSSARY-GOVERNANCE`, have the same shape):

```markdown
### GAP-BUSINESS-RULES
- Answer: A registration above 5,000 euros of expected yearly purchases needs the approval of the Head of Purchasing. Registrations below the threshold are approved by the analyst. A supplier without a tax number is rejected.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed
```

The four questions about the brief itself (`GAP-BRIEF-S1` to `S4`) fill several places of the brief at once. Their answer is one line that holds one piece per place, and each piece starts with the number of the place it fills (`1.2:`, `3.3:`, `3.4:`...). Everything stays on the single `- Answer:` line; do not break it into several lines. Two of the four, in full (`GAP-BRIEF-S2` and `GAP-BRIEF-S4` have the same shape):

```markdown
### GAP-BRIEF-S1
- Answer: 1.2: Purchasing analysts register suppliers in a spreadsheet and the Head of Purchasing approves by e-mail, so nobody can tell who approved what. 1.3: A registration takes less than ten minutes and every approval leaves a record. The first release covers the form and the approvals queue only. 1.4: Today a registration starts as a spreadsheet row. It ends as an approved supplier record in the approvals queue.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-BRIEF-S3
- Answer: 3.1: Registrations are done in a spreadsheet and approved by e-mail. 3.3: Analyst → Form: submit registration. Form → Approvals queue: send registration above the threshold. Approvals queue → Head of Purchasing: ask for a decision. 3.4: Submitted → Pending approval: amount above the threshold. Submitted → Approved: amount below the threshold. Pending approval → Approved: approved by the Head of Purchasing. Pending approval → Rejected: rejected by the Head of Purchasing. 3.5: Submitted moves to Pending approval when the amount is above the threshold, and to Approved when it is not. Pending approval moves to Approved or Rejected by the Head of Purchasing.
- Owner / source: Product Owner
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed
```

The lines of `3.3` (`Actor → Actor: message`) and `3.4` (`STATE → STATE: event`) are what the [diagrams page](#diagrams) draws: they give the flow and the lifecycle diagrams of this run. Without lines in that shape the diagrams page does not draw them.
 The new answers made the PRD, the specs and the backlog stale, so `/next` first says *Regenerate what the change made stale*: run `/specs`, `/backlog` and `/quality` again (your story statuses and accepted refinements are kept). Then `/next` says *Validate and hand off* again and:

```text
/export ALTA_PROV --artifact brief --format md --final
```

now works (real result: `"deliverable": "final"`, `"pending_marks": 0`, `"deferred_marks": 46`; the deferred marks wait for domain context and do not block). The brief and the PRD close separately: `/export ALTA_PROV --artifact prd --format mdx --final` is still refused, with `/export --final refused: 15 pending marks remain in the prd`. The PRD has marks of its own, fed by questions that do not block. Export it as a marked draft, or close those questions too.

Real result of `/status` after the regeneration: `"verdict": "READY_WITH_WARNINGS"`, health `CLEAN`, stage `READY_FOR_BACKLOG` (the stage does not move on after the backlog), and `/next` names `/validate`.

**How you know it worked.** The verdict is `READY` or `READY_WITH_WARNINGS`, `/export --final` of the brief writes a file stamped final, and you can name the warnings you accept.

**If something goes wrong.**

- The verdict stays `NOT_READY` after your answers: read the `blockers` line, it says how many marks still block and in which section of the brief. Answers that are not confirmed (`Decision status: confirmed`) or have no evidence do not close a question.
- Health says `DIRTY` right after new answers: the documents are out of date, as above. Run what `/next` names.
- A release series is checked release by release: `/validate --release r1` and `/status --release r1`.

## Handing off to the delivery team

**When this happens.** The backlog is checked and you hand the documents to a delivery team, an agent or a stakeholder.

**What to do.**

1. Run the final checks (see [Checking quality before handing off](05-from-brief-to-backlog.md#checking-quality-before-handing-off)).

   **Tell the assistant:** "We're about to hand off ALTA_PROV. Run the final checks and tell me what's next."

   **You'll see:** The trace, health, validation and status results, then "The backlog and its quality check are done. Run the validation, export what you hand off, and track each story."

   **What it means:** Hand off when the rule of [When to hand off](#when-to-hand-off) holds.

   ```text
   /trace ALTA_PROV
   /health ALTA_PROV
   /validate ALTA_PROV
   /status ALTA_PROV
   ```

   `/next` answers *Validate and hand off*.

2. Show what is still missing per item and from whom ("show me the readiness view").

   ```text
   /view ALTA_PROV --artifact readiness
   ```

3. Export the documents you hand over.

   **Tell the assistant:** "Export the brief, the PRD and a design context request. They must have no pending marks."

   **You'll see:** The exported files, or a refusal while pending marks remain.

   **What it means:** A final export refuses until the pending marks are gone. Without `--final` you get a draft, stamped as such.

   ```text
   /export ALTA_PROV --artifact brief --format md
   /export ALTA_PROV --artifact prd --format mdx
   /context-request ALTA_PROV --domain design
   /export ALTA_PROV --artifact context-request --domain design --format md
   ```

   The context request has to exist before it can be exported: ask for it first with `/context-request`, as above. Without it, the export refuses (exit 4) and names the command (real message):

   ```text
   sentinel error: 2_work/context_requests/design_context_request.md is missing, so context-request cannot be exported: it was not generated yet.
   next step: /context-request ALTA_PROV --domain design (skill: sentinel-domain-request)
   ```

   Add `--final` when the deliverable must have no pending mark. Real result of the draft export of the brief (abridged): `"deliverable": "draft"`, `"pending_marks": 15`; and with `--final` while marks remain: `/export --final refused: 15 pending marks remain in the brief (56 deferred marks do not block). Close them (or export without --final to get a marked draft).`

   | In | Out |
   |---|---|
   | The brief, the PRD, the questions and the context requests | `workspaces/_own/projects/ALTA_PROV/3_deliverables/exports/project-brief.md`, `exports/prd-mdx/` (`index.mdx`, `blocks.json`, `README.md`), `exports/design_context_request.md` and `exports/gaps-faq.md`; the context request itself in `2_work/context_requests/design_context_request.md` |

4. Hand over the stories and the test cases. There is no export for them (see [What you get at the end](05-from-brief-to-backlog.md#what-you-get-at-the-end)); the delivery team receives the files:

   | What | Files | Or look at it as |
   |---|---|---|
   | The epic and the stories | `3_deliverables/backlog/EPIC-001.md`, `3_deliverables/backlog/US-001.md` (one file per story) | The backlog page: `/view ALTA_PROV --artifact backlog` |
   | The board and the build order | `3_deliverables/backlog/BACKLOG.md`, `3_deliverables/backlog/SLICE-PLAN.md` | The backlog page |
   | The test cases and the audit | `3_deliverables/tests/TC-001.md`, `2_work/quality/backlog_readiness_audit.md` | Nothing: they have no page, they are Markdown |
   | The PRD and the specs | `3_deliverables/prd/prd.md`, `3_deliverables/specs/specs.md`, `3_deliverables/specs/units/SPEC-U-001.md` | The PRD and specs pages |

   If you try `/export ALTA_PROV --artifact backlog`, it answers with exit 2 and the list of what can be exported (real message: `invalid choice: 'backlog' (choose from 'gaps', 'brief', 'context-request', 'prd', 'borde', 'decisiones', 'release-guide')`). There is no Jira or Azure DevOps export and no estimate: the team copies from the files or reads the page.

5. An agent that implements a story needs the context of that story and not all the workspace.

   **Tell the assistant:** "Give the implementation agent only the context about the approvals queue."

   **You'll see:** The matches, with their sources, and the path of a file the agent can read.

   **What it means:** The pack is a focused extract, kept in the workspace.

   ```text
   /retrieve ALTA_PROV --query "approvals queue" --workflow implementation --write-pack
   ```

   Written to `.sentinel/cache/packs/implementation.json`: the file is named after the workflow you asked for (`--workflow discovery` writes `discovery.json`).

6. Developers who need sample data can ask for synthetic datasets.

   **Tell the assistant:** "Generate synthetic sample data for the developers from the specs."

   **You'll see:** Disposable sample files, marked as synthetic.

   **What it means:** They are kept out of git and are never evidence.

   Skill `sentinel-handoff-datasets`; files land in `3_deliverables/synthetic`. There is no command.

7. From now on, [follow each story](#follow-the-stories), and bring the team's findings back (see [The development team asks a question or finds a problem](#the-development-team-asks-a-question-or-finds-a-problem)).

**What is safe to share.**

| File | Share with the client? |
|---|---|
| Exports (interview script, FAQ, brief, PRD) | Yes. They are written for readers outside the team. Check a draft's pending marks first. |
| The stories and the test cases (`3_deliverables/backlog`, `3_deliverables/tests`) | With the delivery team, yes. They name the client's own words and decisions, so check them before they go to anyone else. |
| A view page | With care. It shows one document of one project, including question text and pending marks. It loads nothing from the internet and has no full paths. |
| The dashboard | Rarely. It covers **every** project under the folder and can embed their documents. Share it only if the folder holds one client's projects, and keep it out of commits. |
| Working files (the questions list, the project state, the memory folders) | No. |

Loaded files are stored with secrets masked, but client names, figures and decisions are kept as written: everything you share is client material.

**How you know it worked.** Health clean, validation valid, verdict ready (or ready with warnings you understand), and every known uncertainty visible as a question or an assumption. For a release series, check each release.

**If something goes wrong.**

- The validation lists structural findings; quality and consistency findings are warnings only.
- Some exports only work for some documents: the interview script and the FAQ only for the questions list, the MDX format only for the PRD, and a context request needs a domain (and must have been requested).
- A final export refuses while pending marks remain: close them, or export a marked draft instead.
- Exports live under `3_deliverables/exports`; do not share `gaps.md`, `state.json` or `.sentinel/`.

`interview` and `faq` work only with `--artifact gaps`, `mdx` only with `--artifact prd`, `context-request` needs `--domain`. For a series: `/validate --release r1` and `/status --release r1`.

## Follow the stories

**When this happens.** The team has started and you keep the status of each story.

**Tell the assistant:** "US-001 is in progress." Then "US-001 is in review." Then "US-001 is done; the evidence is ../compras/evidence_us001_en.md."

A story moves one step at a time: Draft, Ready, In Progress, **In Review**, Done. The tables, the real result and the refusal of a jump from In Progress to Done are in [From brief to backlog](05-from-brief-to-backlog.md#stories-need-reshaping-or-moving). The log of the moves is `3_deliverables/backlog/status_log.md`, and the evidence you attach is copied to `3_deliverables/backlog/acceptance_evidence`. Real log of this run:

```text
| Timestamp | Story | From | To | Owner |
| --- | --- | --- | --- | --- |
| 2026-11-28T19:53:24+00:00 | `US-001` | Draft | Ready | Delivery Lead |
| 2026-11-28T19:53:28+00:00 | `US-001` | Ready | In Progress | Delivery Lead |
| 2026-11-28T19:54:14+00:00 | `US-001` | In Progress | In Review | Delivery Lead |
| 2026-11-28T19:54:15+00:00 | `US-001` | In Review | Done | Delivery Lead |
```

After each move `/next` and `/status` keep answering for the whole project, and the board page (`/view ALTA_PROV --artifact backlog`) shows the new column.

## Showing progress to the sponsor or the client

**When this happens.** You have a steering meeting, or the client asks where things stand.

**What to do.**

1. For an overview of every project in your folder, build the dashboard.

   **Tell the assistant:** "Build the dashboard of all my projects and open it."

   **You'll see:** A page with one card per project: its health, open questions, backlog and next step.

   **What it means:** It is a snapshot; ask again to refresh it. See [Dashboard](#dashboard).

   ```text
   /dashboard --open
   ```

   Writes `dashboard.html` in the folder you run it from.

2. For one document, build its page.

   **Tell the assistant:** "Show me the readiness view of ALTA_PROV."

   **You'll see:** A page that answers "what is missing, and from whom". Other pages: the questions, brief, PRD, specs, backlog, diagrams, release guide and prototype pages. See [Artifact views](#artifact-views).

   **What it means:** It is read-only and opens offline.

   ```text
   /view ALTA_PROV --artifact readiness --open
   ```

3. For something to send, export it.

   **Tell the assistant:** "Export the brief for the client. Also export the confirmed answers as an FAQ."

   **You'll see:** The exported files. A brief, PRD or context request with pending marks is stamped as a draft. The FAQ lists only questions closed with a confirmed answer, quoted; open questions never appear as answered.

   **What it means:** The exports are written for readers outside the team.

   ```text
   /export ALTA_PROV --artifact brief --format md
   /export ALTA_PROV --artifact gaps --format faq
   ```

   The FAQ of this run starts like this (real file `3_deliverables/exports/gaps-faq.md`):

   ```text
   # Resolved Questions (FAQ) - ALTA_PROV

   ### Q1. Users And Actors

   - **A:** The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold.
   - **Source:** `GAP-USERS` / `CHG-001`
   ```

Which files are safe to share is in the table under [Handing off to the delivery team](#handing-off-to-the-delivery-team).

**How you know it worked.** The page opens offline in your browser. Its provenance block shows the date of the data and the command that rebuilds it.

**If something goes wrong.**

- The assistant says the document has not been generated yet: ask what to do next (real message: "Artifact not generated yet for /view: workspaces/_own/projects/ALTA_PROV/3_deliverables/prd/prd.md"; the next step says to run `/next ALTA_PROV`).
- It says diagrams are drawn from the brief, which does not exist yet ("/view diagrams needs the brief: ... does not exist." with "Run /brief ALTA_PROV first.").
- The dashboard looks old: it is a snapshot. Ask for it again.
- A final export refuses while pending marks remain: close them, or export a marked draft instead.

## The development team asks a question or finds a problem

**When this happens.** Developers start a story and need context, or they find something the backlog did not foresee: a missing dependency, an acceptance criterion that cannot work, a surface nobody covered.

**What to do.**

1. **A question for a domain team** (contracts, design states): use a context request. See [A domain team must provide context](04-from-request-to-brief.md#a-domain-team-must-provide-context).

2. **A problem found while building.**

   **Tell the assistant:** "While building US-001 we found that the approvals queue cannot take a tax certificate larger than 10 MB. Register it as implementation feedback with this evidence."

   **You'll see:** Each finding gets an id (IFB-001, then IFB-002 later; ids never restart). A finding that is a question opens one, listed with the feedback questions.

   **What it means:** Reporting is not rewriting: the backlog is untouched.

   ```json
   {"findings": [{"id": "IFB-001", "type": "gap", "story": "US-001", "status": "open",
                  "summary": "The approvals queue cannot receive registrations that carry a scanned tax certificate larger than 10 MB.",
                  "evidence": "Build note of the backend team, 2026-11-20"}]}
   ```

   ```text
   /implementation-feedback ALTA_PROV --source feedback.json
   ```

   Skill `sentinel-implementation-feedback`. A finding of type `gap` opens `GAP-FEEDBACK-001`, listed in `2_work/implementation_feedback_gaps.md`. Real result:

   ```json
   {
     "event_id": "EVT-003",
     "accepted": [ "IFB-001" ],
     "rejected": [],
     "staleness": [],
     "source": ".../.sentinel/state/implementation_feedback/feedback_alta_en.json",
     "report": ".../2_work/implementation_feedback/feedback_report.md"
   }
   ```

3. Understand the block. While a finding is open, health is dirty and the assistant says "Open implementation feedback blocks DoD for US-001 (1)." Updating the backlog, the quality check and refinement all refuse, by design: the backlog should not move while the team says a story is wrong. Real refusal of `/quality`:

   ```text
   sentinel error: Cannot run /quality while project health is DIRTY: Open implementation feedback blocks DoD for US-001 (1). Record the decision on each finding with /implementation-feedback ALTA_PROV --source FILE (same id, status resolved). Then run /quality again.
   next step: Run /implementation-feedback ALTA_PROV --source FILE, then /quality. (skill: sentinel-implementation-feedback)
   ```

   `/next` names the same step (*Settle the open implementation feedback*).

4. Decide with the product owner, then close the finding. The new feedback repeats the finding's id and says it is resolved.

   **Tell the assistant:** "The Product Owner decided: tax certificates above 10 MB are out of scope; the form rejects them with a clear message. Mail of 2026-11-22. Mark IFB-001 resolved."

   **You'll see:** The feedback question shows as resolved, no new question opens, and when no finding is open any more health is recomputed by itself.

   **What it means:** The finding id is enough to close it.

   ```json
   {"findings": [{"id": "IFB-001", "type": "gap", "story": "US-001", "status": "resolved",
                  "summary": "Tax certificates above 10 MB are out of scope; the form rejects them with a clear message.",
                  "evidence": "Product Owner mail of 2026-11-22"}]}
   ```

   ```text
   /implementation-feedback ALTA_PROV --source feedback-resolved.json
   ```

   Real result: `/health` answers `"verdict": "CLEAN"` again and `/quality` runs.

**How you know it worked.** The health check no longer lists the feedback. If nothing else is stale, it is clean, and the quality check runs.

**If something goes wrong.**

- Answering the feedback question with the usual answers file does not work: it is reported as unknown. Close it with a feedback file, as in step 4.
- The assistant says there is no backlog yet.
- It says no finding was accepted: the feedback report says why for each (a story that does not exist, no evidence, an unknown type).
- If the decision changes the scope, add it as a change too, and follow [The scope changes after the backlog exists](10-new-source-midway.md#the-scope-changes-after-the-backlog-exists).

- `/resolve-gaps` reports `GAP-FEEDBACK-...` as unknown.
- "Cannot process implementation feedback before /backlog creates 3_deliverables/backlog/EPIC-001."
- "No implementation feedback findings were accepted": see `2_work/implementation_feedback/feedback_report.md`.
- Finding types: `new-dependency`, `gap`, `ac-challenge`, `surface-not-covered`. Each needs `type`, `story`, `summary` and `evidence`; optional `acceptance_criteria`, `status` (`open` or `resolved`), `blocks_dod` (default true) and `mark_stale` with `source_units`. Full options: [`implementation-feedback`](16-command-reference.md#implementation-feedback).

## The visual deliverables

**When this happens.** Someone has to read the project without opening Markdown: a sponsor, a client, a designer, a new team member.

Besides the Markdown files, Sentinel builds pages you open in the browser. They are read-only, work offline and are rebuilt any time; the Markdown stays the source of truth.

| Deliverable | What it is | Needs | Ask for it | Where it is written |
|---|---|---|---|---|
| **Dashboard** | One card per project of the folder: health, open questions, backlog, next step | Any workspace | "Build the dashboard" (`/dashboard`) | `dashboard.html` in the folder you run it from |
| **Backlog page** | The board of the stories by status | `/backlog` | "Show me the backlog page" | `3_deliverables/views/backlog.html` |
| **PRD and specs pages** | The PRD and the spec index, with pending marks and evidence highlighted | `/specs` | "Show me the PRD page" | `3_deliverables/views/prd.html`, `specs.html` |
| **Brief and questions pages** | The brief, and the questions with a panel to answer them | `/brief`, `/ingest` | "Show me the brief page" | `views/brief.html`, `views/gaps.html` |
| **Readiness page** | What is missing, and from whom | Any workspace | "Show me the readiness view" | `views/readiness.html` |
| **Diagrams page** | The flow, the lifecycle and the architecture drawn from the brief | `/brief` with the notation | "Draw the diagrams of the brief" | `views/diagrams.html` |
| **User manual** | A printable manual of a prototype, screen by screen | An HTML prototype and `/prototype --manual` | "Show me the user manual" | `views/prototype-manual.html` |
| **Release summary** | The status of each release of a split project | `/split --confirm` | "Show me the release summary" | `views/release-guide.html` |

Every path is under `workspaces/_own/projects/ALTA_PROV/3_deliverables/views`. There is no page for the test cases (they are Markdown under `3_deliverables/tests`) and no page that compares versions of the specs, the PRD or the backlog.

Real results for this project (abridged; the pages were built in this order):

```json
{ "artifact": "backlog", "source_path": "workspaces/_own/projects/ALTA_PROV/3_deliverables/backlog/BACKLOG.md", "sections": 11, "trace_nodes": 3, "theme": "neutral", "...": "..." }
{ "artifact": "readiness", "verdict": "READY_WITH_WARNINGS", "items": 3, "items_note": "workspace + stories + waves + releases: 3 board rows", "requests": 20, "recipients": 7, "...": "..." }
{ "artifact": "diagrams", "cards": 3, "drawn": 2, "pending": 1, "no_notation": 0, "rendered": true, "...": "..." }
```

The readiness page here has three item cards (`items_note` spells out what `items` counts: the board rows of workspace, stories, waves and releases) and 20 requests to send, grouped for seven recipients. The diagrams page draws two diagrams, the flow and the lifecycle, because the answers wrote them in the notation described under [Diagrams](#diagrams); the third card is pending. Without that notation the same page says "without diagrammable notation" and explains how to write it.

### Dashboard

**Tell the assistant:** "Show me the Sentinel dashboard and summarize what needs attention."

`/dashboard` builds one local HTML page that shows every Sentinel workspace side by side: phase, health, gaps, documents, backlog readiness and the recommended next step. Use it in review meetings, or whenever you manage several projects and want the picture without opening many Markdown files. For a single artifact use [Artifact views](#artifact-views).

#### Build it

Run it from the folder where the `workspaces/` folder lives: the repository root in a clone, your project folder with the plugin or the wheel.

```bash
/dashboard
python -m sentinel /dashboard --open
```

| Option | Effect |
|---|---|
| `--open` | Open the page in your default browser when it is built. |
| `--theme NAME_OR_PATH` | A built-in theme name, the name of a personal theme in `~/.ignite/themes` (or the folder `IGNITE_THEMES_DIR` names), or the path to a theme JSON. Default `neutral`. See [Themes](20-appendix-customization-team.md). |
| `--root PATH` | The folder to read, the one that holds `workspaces/` (default: the current folder). |

Real result (two projects in the folder):

```json
{
  "path": ".../dashboard.html",
  "count": 2,
  "cutoff": "2026-11-28T20:05:57+00:00",
  "language": "en",
  "theme": "neutral",
  "workspaces": [ "ALTA_CATALOGO", "ALTA_PROV" ]
}
```

The command writes `dashboard.html` at `--root` (by default the folder you run it from). It is self-contained and opens offline. In a clone it is git-ignored because it can embed local workspace Markdown; with the plugin or the wheel it lands in your project folder, where nothing ignores it, so keep it out of commits yourself. Treat it as a rebuildable snapshot, not as a source of truth: it is not refreshed by other commands, so rerun `/dashboard` whenever workspace state changes.

The dashboard lists every project folder under `workspaces/<client>/projects/` (the projects of `_own` first, then each client by name) that has a valid project id. It skips `_template` and any folder commands could not act on, and it does not read release series: it shows each project as a whole. `--release` is not supported.

#### What it shows

Each section appears only when there is data for it.

| Section (English / Spanish label) | What it tells you |
|---|---|
| Indicators / Indicadores | Portfolio totals and attention signals across all workspaces. |
| Workspaces | One card per workspace: phase, health, language, privacy mode, maturity, development certainty, open gaps, backlog roll-up, warnings. |
| Next step / Proximo paso | The recommended next step for that workspace (see `/next`). |
| Actions by situation / Acciones segun la situacion | Five ready-made prompts with the command chain for common situations: client answered gaps, new context arrived, a requirement changed, a meeting or email brought new definitions, prepare the handoff to development. |
| Maturity lifecycle / Lifecycle de maduracion | Whether the workspace is still in discovery, moving through specs, or ready for backlog and implementation review. |
| Summary / Resumen | The `/status` summary, including the development-certainty score and the Crystallization Gate state, so confirmed, assumed and open uncertainty stays visible at portfolio level. |
| Pending gaps / Gaps pendientes | Open gaps, which you can copy for client or domain follow-up. |
| Documents / Documentos | The workspace documents, opened inside the dashboard. The canonical files stay in each workspace. |
| Backlog, Story gates (DoR / DoD), Warnings | Backlog totals, the latest Definition of Ready and Done evaluation per story, and warnings. |

The page also carries the colour legend and a provenance block. Their behaviour is the same as in the views, described under [Shared page shell](#shared-page-shell); on the dashboard, the provenance shows the cut-off date (the newest modification time among the files read), a short fingerprint (12 characters) of every `state.json`, and the command that regenerates the page. When you built the page with `--root` for another folder, that command keeps `--root` with the folder name only (never its full path), so run it from the folder that contains it. Two runs over the same workspaces give the same page, and an inconsistent model fails instead of writing a misleading page.

The dashboard has no feedback panel by design; capture and comments exist only in the artifact views.

#### Guardrails

- **Read-only.** It changes no governed file. It writes only the page; it adds nothing to the command log.
- **Local-first.** No remote rendering, no external services, no network calls.
- **Governed.** Follow-up changes still go through the lifecycle commands: `/resolve-gaps`, `/sync`, `/story-status`, `/health`, `/validate`.

#### From chat

You can ask in natural language, in either language:

```text
Show me the Sentinel dashboard and summarize what needs attention.
Mostrame el estado de los workspaces.
```

The agent should run `/dashboard`, report the generated path, summarize the portfolio signals, and stop before running any mutating command unless you ask for the next action. The exact form that Codex accepts is `sentinel /dashboard`.

#### Language

The dashboard follows the project language (`project_language` in each workspace's `state.json`), like the [views](#artifact-views). Spanish (`es`, or any `es-*` tag) gives a Spanish page; anything else, including `auto`, gives English.

- **Each workspace speaks its own language.** Its card, side panel, suggested prompts and gap copy use that workspace's language, so a Spanish and an English project can sit on the same page.
- **The page frame uses the majority.** The header, indicators, filters, side menu and colour legend use the language most workspaces use. A tie, or a folder with no workspace, gives English.

Only the interface is translated. Project ids, file names, gap text and your documents stay as they are.

### Artifact views

**Tell the assistant:** "Show me the PRD in a page I can read and comment on."

`/view` turns one Sentinel artifact into a local HTML page that is easier to read, search and review than the Markdown. This section is for BAs, product managers, stakeholders and agents who review artifacts in a browser: it lists the 13 views, what each shows, where the file lands, and how the shared page behaves. For the portfolio page across all projects see [Dashboard](#dashboard); for the look and feel see [Themes](20-appendix-customization-team.md).

#### Build a view

```bash
/view ALTA_PROV --artifact prd
python -m sentinel /view ALTA_PROV --artifact prd --open
```

| Option | Effect |
|---|---|
| `--artifact NAME` | Required. One of the 13 names below. |
| `--open` | Open the page in your default browser when it is built. |
| `--theme NAME_OR_PATH` | A built-in theme name, a local theme name, or the path to a theme JSON. Without it: `theme:` in `sentinel.config.yaml`, then `neutral`. See [Themes](20-appendix-customization-team.md). |
| `--release rN` | Build the view for one release of a confirmed series (`rN`, or `rN.M` for a sub-release). |
| `--change CHG-NNN` | Build the view of one change (needed by `borde` and `decisiones`). |

`/view` is read-only: it never changes a governed artifact. If the source artifact does not exist yet, it refuses with exit 4 (`Artifact not generated yet for /view: ...`) and the next step names the command that makes that artifact: `/prototype PROJECT_ID --inventory` for `prototype`, `/prototype PROJECT_ID --trace --source TRACE.json` for `prototype-trace`, `/prototype PROJECT_ID --manual --source MANUAL.json` for `prototype-manual`, and `/next PROJECT_ID` for the rest (the release guide, for one, is made by the step `/next` names); run that command first. In a Spanish workspace the message starts `El artefacto todavía no se generó para /view:`. The `diagrams` view needs the brief instead: without one it refuses with exit 4 and the next step "Run /brief PROJECT_ID first." (see [Diagrams](#diagrams)). An unknown name, such as `quality`, is refused with exit 2 and the list of the 13 valid names.

**Output path.** The file is `workspaces/<client>/projects/<PROJECT_ID>/3_deliverables/views/<artifact>.html` (`<client>` is `_own` when the project has none). With `--release rN` it is `3_deliverables/releases/R<n>/views/<artifact>.html` in the same project. The workspace `.gitignore` keeps both paths out of git (a workspace created before release views were ignored gets the rule on its next `/init`, `/ingest` or release command). Views are safe to delete: rebuild them any time. The Markdown stays the source of truth; do not edit the HTML.

#### The 13 artifacts

| `--artifact` | Shows | Reads | Create the source with |
|---|---|---|---|
| `gaps` | Discovery gaps, with the guided-response panel for answering them. | `2_work/gaps.md` | `/ingest` |
| `brief` | The project brief. | `3_deliverables/brief/project-brief.md` | `/brief` |
| `prd` | The PRD. | `3_deliverables/prd/prd.md` | `/specs` |
| `specs` | The spec index. | `3_deliverables/specs/specs.md` | `/specs` |
| `backlog` | The backlog board (falls back to `EPIC-001.md` if `BACKLOG.md` is missing). | `3_deliverables/backlog/BACKLOG.md` | `/backlog` |
| `readiness` | What is missing, and from whom: a request per open gap and per missing Definition of Ready item. | Status verdict, `gaps.md`, story gates, `slice_plan.json`, stakeholder registry | Works from any workspace; see [below](#readiness) |
| `diagrams` | To-be diagrams drawn from the v2 brief. | The brief's sections 3.3, 3.4, 5.1, 5.6 | `/brief`; see [below](#diagrams) |
| `release-guide` | The status of each release of a series. | `3_deliverables/releases/release-guide.md` | `/split --confirm`; see [Release summary](#release-summary) |
| `prototype` | The prototype inventory. | `2_work/prototype/inventory.md` | `/prototype --inventory` |
| `prototype-trace` | Element to data to contract to rule, per screen. | `2_work/prototype/trace.md` | `/prototype --trace` |
| `prototype-manual` | The printable user manual of the prototype. | `3_deliverables/prototype/manual.md` | `/prototype --manual`; see [User manual](#user-manual-from-a-prototype) |
| `borde`, `decisiones` | Review views of one change: the border explained surface by surface, and the decisions by domain with who decided (a delegated one is marked) and the assumptions apart. Only with `--change CHG-NNN`. | The change's border and closed questions | `/gaps --change`, `/resolve-gaps --change`; see [below](#review-views-of-a-change) |

#### What a Markdown view shows

Nine of the views are built from one Markdown file: `gaps`, `brief`, `prd`, `specs`, `backlog`, `release-guide`, `prototype`, `prototype-trace` and `prototype-manual`. They share one design:

- a table of contents and search, with source line anchors per section;
- pending markers, gaps and assumptions highlighted inline, and a filterable **Pending and assumptions** panel where each marker links back to its place;
- gap details taken from `gaps.md` (lens, severity, status, why it matters, what answering unblocks, expected answer format) and assumption details from `assumptions.md` (owner, risk, status, linked gap);
- section badges: `populated`, `pending` or `assumed`;
- **evidence chips**: a citation such as `REQ-001` or `SPEC-U-001` is resolved only if a matching node exists in the traceability graph. A matched chip shows a local source fragment and a one-hop mini graph made of real trace edges; an unmatched citation stays visible as unmatched. A view never invents evidence;
- a Markdown source toggle for the canonical text.

##### Reader edition and provenance

- Inline provenance (`_(GAP-… / CHG-…)_`, `[Source: …]`) is hidden by default so the body reads cleanly. **Show provenance** reveals it and remembers the choice; the Markdown keeps every anchor.
- The **Provenance** section lists the source path, a short fingerprint of it (12 characters), the cut-off (the source file's modification time, not the build time) and the command that regenerates the page. It is written in the page language: a Spanish workspace gets **Procedencia** with *Fuente*, *fecha de corte* and *Regenerar*, like the dashboard.
- Two runs over the same workspace produce identical HTML, and the page contains no absolute paths.

##### Review, answer and feedback

Everything below stays in your own browser; nothing is written back to the workspace.

- **Guided response** lists the gaps a client can answer (business and product) first, separates domain gaps (technology, design, quality, compliance, delivery) and BA-owned assumptions, and tracks draft progress.
- **Comments** are anchored to a marker or section. They survive a rebuild; if the source changed since you saved, the page says so, and a comment whose target disappeared is marked orphaned, never deleted.
- **Export Markdown** downloads `PROJECT-ARTIFACT-feedback.md`. Comments on a `GAP-*` marker become `### GAP-*` answer blocks (`Answer`, `Owner / source`, `Evidence or reference`, `Decision status`) that you pass to `/resolve-gaps`. Other comments are review notes to pass to `/sync --source PATH --note "Artifact review feedback"`. Guided answers are folded in under `## Guided Responses`.
- **Draft Email To BA** opens a pre-filled draft in your mail client. It never sends anything, and it reminds you to attach the downloaded file.

Review feedback that changes scope or answers a gap must enter through `/resolve-gaps`, `/sync`, `/annotate` or `/compose`, never by editing the HTML or the governed Markdown.

#### Review views of a change

`/view PROJECT_ID --artifact release-guide --change CHG-001` shows the series guide of a change that was split with `/split --change --confirm` (`CHG-001-release-guide.html`, from `4_changes/CHG-001/3_deliverables/releases/release-guide.md`); it needs no project brief, and `/export --artifact release-guide --change CHG-001` gives the Markdown. In chat: "Show me the release guide of the change."

`/view PROJECT_ID --artifact borde --change CHG-001` and `--artifact decisiones` write `4_changes/CHG-001/3_deliverables/views/CHG-001-borde.html` and `CHG-001-decisiones.html`; without `--change` they are refused. The Markdown versions are `/export --artifact borde|decisiones --change CHG-001`, and take no `--format`. In chat: "Give me something to review the border with the client."

- **`borde`** lists each surface of the confirmed border (what it is, where it comes from, open doubts), so someone who did not write it can confirm it.
- **`decisiones`** lists the closed decisions by domain: the chosen option, who decided and, when the BA delegated it, "confirmado por delegación del BA". A decision that a clash question replaced is listed apart as "Decisiones reemplazadas", never as a fact. The assumptions are in a separate section, "Supuestos (no son decisiones: a validar)"; an assumption is never shown as a decision.

Both are read-only views of the change's files: nothing in them closes a question or confirms anything.

##### The consolidated final and its annex

`/export PROJECT_ID --artifact brief --change CHG-001` is the working brief (the request, the EARS rows and the closed decisions). With `--final` the brief is the consolidated one, and in chat you ask "Give me the final consolidated brief": the decisions applied with their `GAP` reference, the requirements as the literal text of the request without EARS rows, what was left out only under 6.2 "No entra", and the annex `A.decisions` ("Registro de decisiones"), which lists each decision with who decided and where it landed in the text. It is refused while an element is pending to consolidate; the internal table `4_changes/CHG-001/2_work/consolidation_control.md` is not part of the deliverable.

##### Diagrams and prototype views of a change

`/view PROJECT_ID --artifact diagrams --change CHG-001` writes `4_changes/CHG-001/3_deliverables/views/CHG-001-diagrams.html` from the deliverable of the change; it needs no project brief. The architecture card is the to-be of the change, and the as-is card lists the systems the harvests of the change registered. A component's status (`new`, `extends`, `unchanged`, `retired`) comes only from the `Name (status)` notation of section 5.1 of the deliverable; a system without that notation reads `sin dato registrado`, never a guessed status. `--artifact prototype`, `prototype-manual` and `prototype-trace` with `--change` show what `/prototype --change CHG-001` wrote.

#### Readiness

**Tell the assistant:** "What is missing, and who do I need to ask?"

```bash
/view ALTA_PROV --artifact readiness
```

This view answers "what is missing, and from whom?". It is not built from one Markdown file.

- **Items.** One card for the workspace, one per backlog story and one per SLICE-PLAN wave. Each carries its governed verdict: the workspace card shows the `/status` verdict, a story card follows its Definition of Ready, a wave card takes the most severe verdict among its stories (a wave with no stories is never green).
- **Requests.** Every open gap is a request, and so is each Definition of Ready item a story is missing. Each says whether it blocks: `start` (a blocking gap), `slice` (it blocks that story's slice) or `no`.
- **By recipient.** A gap goes to the stakeholder registered for its lens with `/stakeholders`. With no match it is listed as unassigned client (business and product lenses) or unassigned domain; an owner is never invented. Definition of Ready items go to the BA. **Copy request** copies a recipient's open requests as a ready-to-send message.
- **Local marks.** Tick a request once it was sent or answered. An open request lowers a `READY` item to "ready with warnings" until it is marked. Marks never upgrade a governed verdict: only `/resolve-gaps`, `/sync` and the backlog commands change what the workspace says. They live in this browser only; **Export** and **Import** move them to another browser, **Clear** removes them.

#### Diagrams

**Tell the assistant:** "Draw the flow and the lifecycle of the registration from the brief."

```bash
/view ALTA_PROV --artifact diagrams
```

The diagrams view reads the **v2** brief. If the brief does not exist, it refuses with exit 4 and the next step "Run /brief PROJECT_ID first." If the workspace compiles brief v1, it fails with exit 3.

| Card | From | Mermaid type |
|---|---|---|
| State machine and lifecycle | Section 3.4 | `stateDiagram-v2` |
| Sequence / to-be flow | Section 3.3 | `sequenceDiagram` |
| Architecture and integrations | Sections 5.1 and 5.6 | `flowchart`, with each component's status |
| Architecture today (As-Is) | Section 5.1, when a component extends, keeps or retires something | `flowchart` |
| Release series | The confirmed series | `flowchart` with its waves |

- **Nothing is inferred.** A diagram is drawn only from structured lines: `STATE → STATE: event`, `Actor → Actor: message`, `A → B: contract`, `Component (new|extends|unchanged|retired)` (Spanish forms accepted), or a Markdown table whose header names its columns (`State | Event | Next state`, `From | To | Message`, `Component | Status`). In this run the answers said `Submitted → Pending approval: amount above the threshold.` for the lifecycle and `Analyst → Form: submit registration.` for the flow.
- **Dashed means pending, conditional or optional.** A pending section is a dashed placeholder with its GAP. A component that only appears in the integration map is drawn as external and listed under "what is still to define".
- A populated section with none of that notation becomes a card "without diagrammable notation" that says how to write it. A diagram over 24 edges is split into parts.
- **Rendering is offline.** The page inlines a vendored Mermaid. The view checks its hash every time it renders, and a clone's `/doctor` checks it too (the `vendored mermaid` check; runtime mode skips it). Without the library (the minimal `.pyz` leaves it out) or on a hash mismatch, each card shows its Mermaid code marked "not rendered". The code is always available under **Mermaid code**.

#### Shared page shell

Every view and the [dashboard](#dashboard) use the same shell: a skip link, a sticky top bar with a light/dark toggle that remembers your choice, a sidebar with search, statistics and the table of contents (a menu button below 900 px), and print rules. The colour legend is generated from the theme, so every colour has a stated meaning. The page follows the project language for its labels (`es` or `en`). Pages are self-contained, load no external resources and make no network requests.

### User manual from a prototype

**When this happens.** Design delivered an HTML prototype and someone needs a manual that says, screen by screen, what the user sees and does.

**Tell the assistant:** "Write the user manual of the prototype, screen by screen, and show it."

**You'll see:** A manual written from the prototype's own words, with a visible hole for each screen that has no manual yet.

**What it means:** The manual is a deliverable that depends on a prototype. The prototype enters first as a source (see [You have an HTML prototype](04-from-request-to-brief.md#you-have-an-html-prototype)); without it there is no manual to show. The words of the interface come from the prototype, quoted as the screen shows them; the sentences around them are written by the assistant.

```text
/sync ALTA_PROV --source ../compras/prototype_alta_en.html --kind design
/prototype ALTA_PROV --inventory
/prototype ALTA_PROV --manual --source ../compras/manual_alta_f04_en.json
/view ALTA_PROV --artifact prototype-manual
```

Before the manual exists, the view refuses (real message, exit 4):

```text
sentinel error: Artifact not generated yet for /view: workspaces/_own/projects/ALTA_PROV/3_deliverables/prototype/manual.md
next step: /prototype ALTA_PROV --manual --source MANUAL.json (skill: sentinel-prototype-manual)
```

`/next` does not lead to the manual: you ask for it. The manual file names the prototype by its source id (here `F-04`; read it in the inventory, because the same prototype can be another number in your project), and a manual written for an id that is not an inventoried prototype is refused. Real result of `--manual`:

```json
{ "status": "written", "prototype": "F-04", "screens_with_manual": 1, "screens_without_manual": 1, "view": ".../3_deliverables/prototype/manual.md" }
```

| In | Out |
|---|---|
| The prototype (source), its inventory and the manual file the assistant writes with the skill `sentinel-prototype-manual` | `workspaces/_own/projects/ALTA_PROV/3_deliverables/prototype/manual.md` and, as a page you can print, `3_deliverables/views/prototype-manual.html` |

The manual of this run starts like this (real file, abridged: the real file also has a line saying the prose is the assistant's, a heading for each screen element and a note on where the approval limit is shown):

```text
# Prototype user manual — ALTA_PROV

### S1 Supplier registration

Register a supplier, from **“Supplier registration”**.

1. Read **“The analyst enters the legal name, tax id, bank details and commercial contact of the supplier.”** to see what you need to enter.
2. Press **“Validate tax id”** to check the tax id.
3. Press **“Send for approval”** to send the registration for approval.

### S2 Registration history

> **Hole:** this screen has no manual yet. Write it with the `sentinel-prototype-manual` skill.
```

There is no export of the manual to another format: the page is the printable version (the page shell has print rules).

**If something goes wrong.** The assistant says there is no HTML prototype among the sources: load it first. A manual needs the inventory first. A screen with no manual stays as a hole until you ask for it.

### Release summary

**When this happens.** A big scope was split into releases, and the sponsor wants one page with the status of each release.

**Tell the assistant:** "Show me the release summary."

**You'll see:** For each release of the series: what it delivers, what it depends on, whether it is closed and what the closing check was.

**What it means:** The summary (the release guide) only exists for a project that was split: it is written when the partition is confirmed with `/split --confirm`, and updated as releases close. ALTA_PROV is too small to split: `/split --assess` answers (real result, abridged):

```json
{ "recommendation": "no_split", "why": [ "no split signal lit", "1 build item in 9.1 fit one session" ], "...": "..." }
```

so there is no summary to show, and both the view and the export say so (real messages):

```text
sentinel error: Artifact not generated yet for /view: workspaces/_own/projects/ALTA_PROV/3_deliverables/releases/release-guide.md
sentinel error: /export --artifact release-guide: the guide of the project series is read with /view (/view ALTA_PROV --artifact release-guide)
```

For a split project the file is `3_deliverables/releases/release-guide.md` and the page `3_deliverables/views/release-guide.html`; with `--release rN` the views of one release go to `3_deliverables/releases/R<n>/views`. For a change that was split, `--change CHG-001` shows its own guide, and `/export --artifact release-guide --change CHG-001` gives the Markdown. How to split, confirm and close releases: [Big changes in releases](09-big-changes-in-releases.md).

## Picking up a project after weeks

**When this happens.** You come back to a project after a break, or another BA hands it to you.

**What to do.**

1. Ask where it stands.

   **Tell the assistant:** "I'm picking up ALTA_PROV after three weeks. Where does it stand?"

   **You'll see:** The one next step; the verdict with its blockers and warnings and the open-question counts; and whether anything is stale or was changed by hand.

   **What it means:** The status always answers, even when the verdict is not ready.

   ```text
   /next ALTA_PROV
   /status ALTA_PROV
   /health ALTA_PROV
   ```

2. For the picture across projects, ask for the dashboard ("build the dashboard and open it").

   ```text
   /dashboard --open
   ```

3. Ask the assistant to walk you through the project, in this order: the brief (what the project is and what is still pending), the open questions (with who should answer), the assumptions (what the team proceeds on without confirmation), the list of every file loaded with its status, and the log of the last commands.

   Files: `3_deliverables/brief/project-brief.md`, `2_work/gaps.md`, `2_work/assumptions.md`, `2_work/sources/source_log.md`, `.sentinel/state/command_protocol_log.md`.

4. For what was said about a topic, search instead of reading everything: see [Finding what was said about a topic](17-traceability-and-memory.md#find-what-was-said-about-a-topic).

**How you know it worked.** You can say in one sentence what the project waits for, and the assistant agrees.

**If something goes wrong.**

- Commands refuse on the new machine with a message about the project state: it did not come along. See [When something went wrong](13-when-something-went-wrong.md#a-file-was-deleted-or-is-corrupted).
- The health check warns about hand edits: see [You edited a file by hand](13-when-something-went-wrong.md#someone-edited-a-generated-file-by-hand), and note that a hand edit is a warning, not a block.
- Another chat is working on the same project: commands wait 10 seconds, then refuse. Wait for it to finish.

The project state is `.sentinel/state/state.json`. `/retrieve ALTA_PROV --timeline` lists recent events in order.

## Several projects for the same client

**When this happens.** One client has several projects: a portal, a mobile app, a report.

**What to do.**

1. Keep one folder per client and create one project per piece of work inside it. With `--client COMPRAS` the client folder is `workspaces/COMPRAS/`, with its own `CLIENT.md` and `projects/`; it is the unit a team versions in git.

   **Tell the assistant:** "Create two projects for the same client: ALTA_PROV and ALTA_CATALOGO."

   **You'll see:** Two projects, each with its own questions, brief, backlog and traceability.

   **What it means:** A document that serves two projects is loaded in each. Name projects by the work, not the client; see [Organizing folders](03-first-project.md#organizing-folders-one-per-client-one-workspace-per-project).

   ```text
   /init ALTA_PROV --client COMPRAS
   /init ALTA_CATALOGO --client COMPRAS
   ```

   Each project gets its own folder under `workspaces/COMPRAS/projects/`; later commands take only the project id.

2. See them side by side.

   **Tell the assistant:** "Build the dashboard of my projects."

   **You'll see:** One card per project.

   **What it means:** It covers every project under the folder you work in.

   ```text
   /dashboard --open
   ```

   `--root PATH` builds it for another folder.

**How you know it worked.** The dashboard shows one card per project. Each "what's next" answers for its own project only.

**If something goes wrong.**

- The assistant says the name differs only in letter case from an existing project ("differs only in letter case from the existing workspace"): names are case-sensitive but Windows folders are not. Use the existing name.
- In a clone of the framework, one dashboard covers every client under `workspaces/`. If each client needs its own dashboard, keep one clone per client, or use the plugin or the wheel, which run in any folder.

## Next

If the decision of a finding changes the scope, see [A new source arrives midway](10-new-source-midway.md). If the scope is too big for one delivery, see [Big changes in releases](09-big-changes-in-releases.md). For a change to something already built, start at [Open a change](07-open-a-change.md). For the typical scenarios in one place, see [Scenarios for a project](11-scenarios-project.md); and for anything that refuses, [When something went wrong](13-when-something-went-wrong.md).

---

**Next:** [Open a change](07-open-a-change.md) · [Guide index](00-user-guide.md)
