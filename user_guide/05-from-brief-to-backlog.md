# From brief to backlog

## When to use this page

Use it when discovery is done enough to build on: the project brief exists and no blocking question is open. This page turns the brief into the products a delivery team works from: the PRD, the spec units, the user stories and the test cases. It also covers how to reshape the stories, how to check quality, and what to do when the brief changes afterwards.

[Your first project](03-first-project.md) walks this path once, with one command per step. This page goes deeper on each product and each situation. The example is the same made-up project, **ALTA_PROV**, in the state where page 03 left it: the brief is written, two questions are confirmed, and 28 stay open as pending marks.

## What you get at the end

These are the products of Sentinel, and the files where they live. Everything is Markdown, written by the commands, and every statement keeps its trace to the source it came from.

| Product | What it is | Command | Where it is |
|---|---|---|---|
| **Project brief** | What the project is for, who uses it, the scope and what is still unknown. You wrote none of it by hand; see [From request to brief](04-from-request-to-brief.md). | `/brief` | `workspaces/_own/projects/ALTA_PROV/3_deliverables/brief/project-brief.md` |
| **PRD** | The readable product document: 13 sections, each one filled or marked pending with the question that feeds it. | `/specs` | `3_deliverables/prd/prd.md` |
| **Specs** | An index, and one small unit per confirmed requirement that a team can take one at a time. | `/specs` | `3_deliverables/specs/specs.md`, `3_deliverables/specs/units/SPEC-U-001.md` |
| **User stories** | One epic and one file per story, with its acceptance criteria, its Definition of Ready and Done, and its trace. The board lists them by status. | `/backlog` | `3_deliverables/backlog/EPIC-001.md`, `3_deliverables/backlog/US-001.md`, `3_deliverables/backlog/BACKLOG.md`; build order in `3_deliverables/backlog/SLICE-PLAN.md` |
| **Test cases** | One test case set per story, one step per acceptance criterion, plus the audit that scores each story. | `/quality` | `3_deliverables/tests/TC-001.md`, `2_work/quality/backlog_readiness_audit.md` |
| **Trace and health** | The chain from each story back to the request, and what is stale or out of line. | `/trace`, `/health` | `3_deliverables/traceability` |

What you look at in the browser (pages, diagrams, the dashboard, the user manual) is on [Deliver and follow](06-deliver-and-follow.md#the-visual-deliverables).

What does not exist today, so you do not look for it:

- There is **no export of the backlog, the stories or the test cases**: `/export` takes only the brief, the PRD, the question list, a context request and, for changes, the border, the decisions and the release guide. The files above are the deliverable. You send them as they are, or show the backlog page (see [Deliver and follow](06-deliver-and-follow.md#handing-off-to-the-delivery-team)).
- There is **no Jira or Azure DevOps export**, and Sentinel **does not estimate** (no points, no hours).
- There is **no page for the test cases**: they are Markdown files.

The next pictures show the order. The brief comes first, and every product after it is built from the one before.

<!-- Diagram source: user_guide/images/journey-project.mmd (re-render with tools/render_doc_diagrams.py) -->
![The project journey: after /maturity says READY_FOR_SPECS, the specs, stories and test cases follow, and /next names the step at every point.](images/journey-project.svg)

## Ask it like this

| You say | Section |
|---|---|
| "Write the PRD and the specs." | [Write the PRD and the specs](#write-the-prd-and-the-specs) |
| "Polish the PRD wording, citing the request." | [Polish the PRD wording](#polish-the-prd-wording) |
| "Write the backlog and show me the story." | [Write the backlog](#write-the-backlog) |
| "Refine US-001: keep it focused on the approvals queue." | [Stories need reshaping or moving](#stories-need-reshaping-or-moving) |
| "Mark US-001 as ready and assign it to the Delivery Lead." | [Stories need reshaping or moving](#stories-need-reshaping-or-moving) |
| "Check the quality of the backlog and write the test cases." | [Check quality and write the test cases](#check-quality-and-write-the-test-cases) |
| "Is everything linked and valid before I hand off?" | [Checking quality before handing off](#checking-quality-before-handing-off) |
| "I changed the brief. What is out of date now?" | [When the brief changes after the specs](#when-the-brief-changes-after-the-specs) |

## Write the PRD and the specs

**When this happens.** The questions that block are closed, and you want the product document and its pieces.

**Tell the assistant:** "Write the PRD and the specs."

**You'll see:** The assistant tells you which PRD sections are filled and which wait for an answer. Each warning names the question that feeds the section.

**What it means:** The PRD never invents. A section with no confirmed answer stays marked as pending, with the question that will fill it.

```text
/specs ALTA_PROV
```

| In | Out |
|---|---|
| The brief and the confirmed requirements | `workspaces/_own/projects/ALTA_PROV/3_deliverables/prd/prd.md`, `3_deliverables/specs/specs.md` and one unit per confirmed requirement under `3_deliverables/specs/units` |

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

Is `/maturity` required first? No. It is an optional check. [Your first project](03-first-project.md#7-check-maturity) uses it to confirm that no blocking question is left, but `/specs` runs without it. A project that went from `/resolve-gaps` straight to `/specs`, with no `/maturity` in between, got this from `/next` (real result):

```json
{
  "key": "specs",
  "title": "Prepare PRD and specs",
  "text": "Run /specs ALTA_PROV. No blocking gap is open: /specs does not wait for the other gaps. Close them with /resolve-gaps whenever the answers arrive, or leave them marked as pending.",
  "command": "/specs ALTA_PROV"
}
```

After `/specs`, `/next` names `/backlog`.

**How you know it worked.** `prd.md`, `specs.md` and at least one unit exist, and `/status` shows the next step *Prepare the backlog*.

**If something goes wrong.**

- The assistant says the PRD review or the polish needs the specs first (see the messages under [Checking quality before handing off](#checking-quality-before-handing-off)).
- More on the exit codes and the refusal messages: [When something went wrong](13-when-something-went-wrong.md).

**Next.** [Write the backlog](#write-the-backlog).

## Polish the PRD wording

**When this happens.** The PRD exists and you want better prose in a section, with every sentence tied to a passage of the request.

**Tell the assistant:** "Polish section 1 of the PRD, citing the request."

**You'll see:** The assistant writes a composition file, and the command keeps only the paragraphs whose citation is a real passage of the sources. It tells you which blocks it accepted and which it rejected.

**What it means:** Accepted blocks are added to the PRD under "Agent Composition", marked as written by the agent. The text the commands wrote stays as it was.

```text
/compose ALTA_PROV --source composition.json
```

Skill `sentinel-compose`. The file has `blocks` with a PRD `section` and `paragraphs`, each with its `text` and its `citations`. Real result:

```json
{
  "composition_id": "PRD-002",
  "accepted": [ "COMP-001" ],
  "rejected": [],
  "source": ".../.sentinel/state/compositions/composition_alta_en.json",
  "report": ".../2_work/compositions/composition_report.md",
  "prd": ".../3_deliverables/prd/prd.md"
}
```

For a change to something already built, say it the same way ("Compose the PRD of this change") once the PRD of the change exists: `/compose ALTA_PROV --source composition.json --change CHG-001`. The blocks go to `4_changes/CHG-001/2_work/compositions`.

**If something goes wrong.** The assistant says it cannot compose before `/specs` created `3_deliverables/prd/prd.md`. A paragraph whose citation is not found in the sources is rejected, and the report says why.

## Write the backlog

**When this happens.** The specs exist and the team builds from stories, not from a PRD.

**Tell the assistant:** "Write the backlog."

**You'll see:** The ids of the epic and the stories, and the paths of the board and the build order.

**What it means:** Each confirmed spec unit becomes a story, with acceptance criteria that classify what must fail before the work (fail-to-pass), what must keep passing (pass-to-pass) and what is evidence.

```text
/backlog ALTA_PROV
/backlog-status ALTA_PROV
```

| In | Out |
|---|---|
| The PRD and the spec units | `workspaces/_own/projects/ALTA_PROV/3_deliverables/backlog/EPIC-001.md`, `3_deliverables/backlog/US-001.md`, `3_deliverables/backlog/BACKLOG.md`, `3_deliverables/backlog/SLICE-PLAN.md`, and under `.sentinel/state/backlog` the files `implementation_readiness.json` and `slice_plan.json` |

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
  "slice_plan": ".../3_deliverables/backlog/SLICE-PLAN.md",
  "...": "..."
}
```

`/backlog-status` refreshes the board and changes no status. Real result (abridged):

```json
{
  "summary": { "stories_total": 1, "epics_total": 1, "status_counts": { "Draft": 1, "Ready": 0, "...": 0 }, "avg_readiness_score": 0.6, "blocker_count": 1 },
  "gate": { "verdict": "WARN", "warning_count": 1, "warnings": [ { "story_id": "US-001", "message": "Pending execution field: commands; ...; DoR: Assign a human owner with /story-status --owner before treating the story as Ready." } ] }
}
```

### What a story looks like

This is the real `US-001` of this run (abridged, from `3_deliverables/backlog/US-001.md`). A story reads as one sentence, with the actor first:

```text
## User Story

As the Purchasing analysts, I want to send the supplier registration to the approvals queue of the Head of Purchasing
when an analyst submits a supplier registration above the approval threshold
```

- The actor comes from the answers: "Purchasing analysts". When the answers do not confirm an actor, the story says "a user" instead of guessing one.
- The story takes its language from the answers. Write them in the language of the project, or the sentence mixes two languages. The capability names its object ("send the supplier registration"), never a bare "it": the answer said "send it", and the story takes the thing from the trigger. The story has no "so that ..." clause because the answers gave no benefit: Sentinel does not invent one. When you confirm the objective of the project (`GAP-OBJECTIVE`), it becomes that clause ("to reduce ..."). The gap stays open until you answer it.
- The title of the story (`# US-001 - SPEC-U-001 - an analyst submits a supplier registration above the approval threshold, the system shall send…`) ends at a whole word, with an ellipsis, when the sentence is longer than the title allows. The same title is in the epic file `EPIC-001.md`. The board (`BACKLOG.md`) shows no title.
- Below the sentence the file has the context references, the coverage by domain (a domain with no confirmed context says `[PENDING DOMAIN CONTEXT]`), the execution contract for an agent, the functional slice and the lifecycle (status and owner).
- **Acceptance criteria**: five here, in a table with the classification of each (`AC-001-01` to `AC-001-05`: three fail-to-pass, one pass-to-pass, one evidence).
- **Readiness and Done checklists**: what the story still misses before it is Ready or Done. For `US-001`: an implementation readiness score of 1.00 (it is 0.60 now, because technology and design context are pending) and an owner.

Whatever is missing stays visible as `[PENDING INPUT]` or `[PENDING DOMAIN CONTEXT]`, never invented.

**How you know it worked.** `3_deliverables/backlog` has the epic, the stories, the board and the slice plan, and `/next` names *Check the backlog*.

**If something goes wrong.**

- The assistant says health is dirty and names what to close first (for example the blocking questions): do that, in the order it gives.
- `/backlog` before the specs does not refuse: it writes the PRD and the specs first (`3_deliverables/prd/prd.md`, `specs.md` and `units/`) and then the backlog (real run: exit 0, story `US-001`). Running `/specs` first is still the usual order, because you read the specs before the stories. It refuses only when health is dirty, with the message above.
- Running `/backlog` again rewrites the epic and the stories. Refinements you accepted survive (see below); the status and the owner you set with `/story-status` are kept.

**Next.** [Reshape the stories](#stories-need-reshaping-or-moving) or [check quality](#check-quality-and-write-the-test-cases).

## Stories need reshaping or moving

**When this happens.** The backlog exists, and stories need an owner, a new status, a split or a merge.

**What to do.**

1. Refresh the board.

   **Tell the assistant:** "Refresh the backlog board for ALTA_PROV."

   **You'll see:** The board by epic and status.

   **What it means:** It changes no status.

   ```text
   /backlog-status ALTA_PROV
   ```

   Writes `3_deliverables/backlog/BACKLOG.md`.

2. Move a story through delivery, one step at a time.

   **Tell the assistant:** "Mark US-001 as ready and assign it to the Delivery Lead." Later: "US-001 is in progress." "US-001 is in review." "US-001 is done; the evidence is ../compras/evidence_us001_en.md."

   **You'll see:** The new status and owner, with warnings if the Definition of Ready or Done is not fully met.

   **What it means:** A story always goes through **In Review** before **Done**. Saying "US-001 is done" while it is In Progress is refused. Allowed moves:

   | From | To |
   |---|---|
   | Draft | Ready, Blocked, Stale |
   | Ready | Draft, In Progress, Blocked, Stale |
   | In Progress | In Review, Blocked, Stale |
   | In Review | In Progress, Done, Blocked, Stale |
   | Done | Stale |
   | Blocked | Draft, Ready, In Progress, Stale |
   | Stale | Draft, Ready, Blocked |

   Marking a story Ready freezes its acceptance criteria: a later backlog run records any change in a separate list instead of replacing them silently.

   ```text
   /story-status ALTA_PROV --story US-001 --set Ready --owner "Delivery Lead"
   /story-status ALTA_PROV --story US-001 --set "In Progress"
   /story-status ALTA_PROV --story US-001 --set "In Review"
   /story-status ALTA_PROV --story US-001 --set Done --evidence ../compras/evidence_us001_en.md
   ```

   Real result of `--set Ready` (abridged): the new status, the owner, and what the Definition of Ready still misses. It warns, it does not refuse.

   ```json
   {
     "story_id": "US-001",
     "previous_status": "Draft",
     "status": "Ready",
     "owner": "Delivery Lead",
     "dor": { "passed": false, "missing": [ "Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.60." ], "...": "..." },
     "dod": { "passed": false, "missing": [ "Attach traced downstream acceptance evidence before treating the story as Done.", "DoR must pass before DoD can pass." ], "...": "..." },
     "warnings": [ "DoR missing: Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.60." ],
     "acceptance_criteria_freeze": { "version": 1, "story_id": "US-001", "trigger": "/story-status --set Ready", "...": "..." },
     "...": "..."
   }
   ```

   Going straight from In Progress to Done, with the evidence, is refused (exit 3):

   ```text
   sentinel error: Illegal story transition: In Progress -> Done.
   ```

   | In | Out |
   |---|---|
   | The story id, the new status, an owner when it becomes Ready, an evidence file for Done | The status in the story file and the board `3_deliverables/backlog/BACKLOG.md`; the line in `3_deliverables/backlog/status_log.md`; the evidence copied to `3_deliverables/backlog/acceptance_evidence/US-001-evidence_us001_en.md`; changes of acceptance criteria after Ready in `3_deliverables/backlog/acceptance_criteria_deltas.md` |

3. Reshape with the assistant (split, merge, missing stories, technical enablers).

   **Tell the assistant:** "US-001 is too broad. Propose how to keep it focused on the approvals queue, citing the spec unit."

   **You'll see:** The accepted proposals, added as an "Agent Backlog Refinements" section to the epic and to the target stories.

   **What it means:** They are proposals for your review; the story text above is not rewritten. A proposal whose citation is not a real passage of the sources is rejected, and the report says why.

   ```text
   /refine-backlog ALTA_PROV --source refinement.json
   ```

   Skill `sentinel-backlog-refine`; a report is written under `2_work/refinements`. The refinement is an event: `event_id` is its `EVT-nnn`. (`refinement_id` was removed in 0.51.0.) Real result:

   ```json
   {
     "event_id": "EVT-002",
     "accepted": [ "BREF-001" ],
     "unchanged": [],
     "rejected": [],
     "source": ".../.sentinel/state/refinements/refinement_alta_en.json",
     "report": ".../2_work/refinements/refinement_report.md",
     "backlog": ".../3_deliverables/backlog/EPIC-001.md"
   }
   ```

   **Refinements survive `/backlog`.** After `/specs` and `/backlog` run again, the section stays in the epic and in the story, once, as `BREF-001`. If a proposal points at a story that no longer exists after the new backlog, it is not rendered, `/backlog` says so on the screen (real message):

   ```text
   sentinel warning: accepted refinements not rendered again, their target story is gone: BREF-001. See 2_work/refinements/rerender_report.md.
   ```

   and the file `2_work/refinements/rerender_report.md` lists the proposals that were left out and the story each one points at. They stay in `accepted_refinements.json`: refine again against the current stories. When every proposal finds its story, that file does not exist.

   For a change to something built, say it the same way: **Tell the assistant:** "Refine this change's stories". The proposals open in `4_changes/CHG-nnn/2_work/refinements` and the PRD blocks in `4_changes/CHG-nnn/2_work/compositions`; the project's files do not change, and the quality audit of the change goes stale until you ask for it again.

   ```text
   /refine-backlog ALTA_PROV --source refinement.json --change CHG-001
   /compose ALTA_PROV --source composition.json --change CHG-001
   ```

4. Check again ("check the quality and the traceability").

   ```text
   /quality ALTA_PROV
   /trace ALTA_PROV
   ```

**How you know it worked.** The board shows the status and owner of each story. The full status lists what each story still misses to be Ready or Done. Moving one story leaves the others as they were, and health stays clean.

**If something goes wrong.**

- The assistant says the move is not allowed (for example from In Progress straight to Done, or from Stale straight to Done). Go through the step in between.
- A failed Definition of Ready or Done warns by default and refuses in strict mode. Add what it lists (an owner, evidence) and retry.
- Refining refuses while health is dirty, and before the backlog exists (real messages: "Cannot refine backlog before /backlog creates 3_deliverables/backlog/EPIC-001.md." with the next step "Run /backlog first."; and, with blocking questions open, "Cannot run /refine-backlog while project health is DIRTY: Blocking gaps remain open.").
- Moving a story before the backlog exists: "Story does not exist: US-001. Run /backlog before /story-status."
- The backlog commands scan for credentials, private addresses and e-mail addresses. In blocking mode, a finding refuses the command until you remove it at its source (the scan covers `3_deliverables/backlog`).
- More refusals and exit codes: [When something went wrong](13-when-something-went-wrong.md).

## Check quality and write the test cases

**When this happens.** The backlog exists, and you want each story checked and its test cases written.

**Tell the assistant:** "Check the quality of the backlog and write the test cases."

**You'll see:** One test case set per story, and an overall verdict: `PASS` (every story passes), `ATTENTION` (at least one fails; the audit names the stories to fix) or `PARTIAL` (the rest). The verdict here is `PARTIAL`.

**What it means:** Each story is scored against the INVEST and SPIDR checks (independent, negotiable, valuable, estimable, small, testable; vertical slicing). A score under 0.8 is a warning to read, not a refusal.

```text
/quality ALTA_PROV
```

| In | Out |
|---|---|
| The backlog | `workspaces/_own/projects/ALTA_PROV/3_deliverables/tests/TC-001.md` (one set per story; one step per acceptance criterion, each marked fail-to-pass, pass-to-pass or evidence) and `2_work/quality/backlog_readiness_audit.md` (the score and the checks of each story) |

Real result (abridged):

```json
{
  "test_cases": [ "TC-001" ],
  "count": 1,
  "audit": ".../2_work/quality/backlog_readiness_audit.md",
  "verdict": "PARTIAL",
  "story_quality": {
    "US-001": { "story_id": "US-001", "score": 0.833, "status": "WARN", "verdict": "review-before-handoff", "threshold": 0.8, "...": "..." }
  }
}
```

`US-001` scored 0.833 (five of the six INVEST signals pass) and carries the warning *Story must be small but still independently meaningful, testable and useful.* The test case file starts like this:

```text
# Test Case Set - US-001

- Project: `ALTA_PROV`
- Source story: `US-001`
- Status: `draft`

## Coverage Matrix

| Test Step | Acceptance Criterion |
| --- | --- |
| TC step AC-001-01 [fail-to-pass] | AC-001-01 [fail-to-pass]: Given `SPEC-U-001` is confirmed and its sources are available, When an analyst submits a supplier registration above the approval threshold, ...
```

The test cases are drafts: they say what to check, not how. They are Markdown only; see [What you get at the end](#what-you-get-at-the-end).

**If something goes wrong.**

- The quality check refuses while health is dirty (for example while implementation feedback is open) and when there are no stories (real message: "Cannot generate quality artifacts without backlog user stories.").
- Quality does not move the stage: `/status` keeps `READY_FOR_BACKLOG` after the backlog and the quality check exist.

## Checking quality before handing off

**When this happens.** You are about to hand the brief, PRD or backlog to someone, and you want to catch problems first.

**What to do.** Each check fits a stage. Ask for them in this order:

| Order | Ask for | What it checks | Available from |
|---|---|---|---|
| 1 | A pre-mortem and a lens-by-lens scrutiny | The discovery: what is not said, risks, lenses that disagree with the domain context. | After the request is loaded |
| 2 | A sufficiency check, a cross-section check and an anchor check on the brief | Is the brief enough to start building, do its sections agree, does each quoted passage say what the brief claims. | After the brief |
| 3 | A skeptical self-review | The PRD and specs, read skeptically by the agent. | After the specs |
| 4 | A quality check | Each story against INVEST and its acceptance criteria; writes test cases. | After the backlog |
| 5 | A trace and a validation | The whole chain: every story traces to its source, the structure is sound. | Any time; most useful at the end |

Checks 1 to 3 follow the pattern of [You want the agent to find what you missed](04-from-request-to-brief.md#you-want-the-agent-to-find-what-you-missed): the assistant writes cited findings, and the command merges what is cited. To polish PRD prose with citations after the specs, ask for a composition pass (see [Polish the PRD wording](#polish-the-prd-wording)).

Checks 4 and 5 need nothing from the agent.

**Tell the assistant:** "Check the quality of the backlog, trace every story to its source, validate the project and give me the overall status."

**You'll see:** The quality verdict (pass when every story passes, attention when at least one fails, partial otherwise), the validation verdict (valid or not, with warnings worth reading), and the overall verdict: ready, ready with warnings, or not ready with its blockers.

**What it means:** Ready with warnings is a normal place to hand off from, if you understand each warning. The verdict is about the brief: it needs the pending marks that block to be closed, see [Deliver and follow](06-deliver-and-follow.md#when-to-hand-off).

```text
/quality ALTA_PROV
/trace ALTA_PROV
/validate ALTA_PROV
/status ALTA_PROV
```

| In | Out |
|---|---|
| The whole workspace | The trace graph and matrix under `workspaces/_own/projects/ALTA_PROV/3_deliverables/traceability` (`traceability_graph.md`, `traceability_matrix.md`), the health report `2_work/health/health_report.md`, and their JSON (`traceability_graph.json`, `health_report.json`) in `.sentinel/state/` |

Checks 1 to 3: `/challenge`, `/scrutinize`, `/self-review --sufficiency`, `/self-review --crosses`, `/scrutinize --mode anchors`, `/self-review`, `/compose` (skills `sentinel-challenge`, `sentinel-scrutiny`, `sentinel-self-review`, `sentinel-compose`). `/quality` answers `PASS`, `ATTENTION` (its audit `2_work/quality/backlog_readiness_audit.md` names the stories to fix) or `PARTIAL`; `/validate` answers `VALID`, with warnings such as "assumption ASM-001 is not used anywhere in the body"; `/status` answers `READY`, `READY_WITH_WARNINGS` or `NOT_READY`.

Real results for this run: `/health` answers `"verdict": "CLEAN"` with no findings and no warnings. `/validate` answers `"verdict": "VALID"` with no findings, and its warnings say how thin the documents still are (abridged):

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

`/status` says `NOT_READY` here (abridged):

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

Which questions to close to change that verdict is on [Deliver and follow](06-deliver-and-follow.md#when-to-hand-off).

**How you know it worked.** The validation is valid and the overall verdict is ready (or ready with warnings you understand).

**If something goes wrong.**

- The assistant says the PRD review needs the specs first (real message: "Cannot self-review before /specs creates PRD/spec artifacts." with the next step "Run /specs first."). The sufficiency and cross-section checks only need the brief.
- The composition pass needs the specs too ("Cannot compose PRD before /specs creates 3_deliverables/prd/prd.md.").
- The quality check refuses while health is dirty, and when there are no stories.
- The status says not ready, "The project brief says: Ready to build: no. 15 pending marks block (§7)": questions are still open in the brief. Answer them, or hand off a draft knowingly.

## When the brief changes after the specs

**When this happens.** You regenerated the brief, answered more questions, or edited a file by hand, and the documents built from it may be out of date.

**What to do.** Ask where things stand ("what is out of date?"); the assistant runs `/health` and `/next`.

**Tell the assistant:** "I regenerated the brief. What is out of date now?"

- **Regenerating the brief** (for example after `/brief` again with the same settings) leaves the old PRD, specs and backlog in place, but they no longer match the new brief. `/validate` still says `VALID`, and `/next` asks for the specs again (real result: `"key": "specs"`, `"command": "/specs ALTA_PROV"`), then the backlog. Run `/specs`, then `/backlog`, then `/quality`. Refinements you accepted and the story statuses are kept.
- **New answers** (`/resolve-gaps`) do the same: `/next` says *Regenerate what the change made stale* and names `/specs`, then `/backlog`. Health is dirty until you do it, so `/backlog`, `/quality` and `/refine-backlog` wait.
- **Editing a governed file by hand** (the brief, a story, the PRD) is a warning, not a block. `/health` stays `CLEAN` and no command refuses; it reports the file and says the next command that writes it keeps a copy under `.sentinel/cache/hand_edits/`. Real warning after a line was appended to the brief by hand:

  ```text
  "Governed artifact edited outside the CLI: 3_deliverables/brief/project-brief.md. Its bytes differ from the last command-produced version; revert the edit, or carry the change through the owning Sentinel command or /sync instead of hand-editing. The next mutating command keeps a copy under .sentinel/cache/hand_edits/ before it may change the file."
  "Derived artifact `specs` may have DRIFTED: its source(s) changed since generation: 3_deliverables/brief/project-brief.md. Reconcile by regenerating /specs through the CLI once the change is reviewed, or confirm the change is immaterial. Nothing was rewritten."
  ```

  Carry the change through a gap answer (`/resolve-gaps`) or `/sync`, never by editing.

**How you know it worked.** `/next` names the handoff step again, and `/health` is clean without warnings.

**If something goes wrong.** More in [When something went wrong](13-when-something-went-wrong.md#someone-edited-a-generated-file-by-hand) and [A file was deleted or is corrupted](13-when-something-went-wrong.md#a-file-was-deleted-or-is-corrupted).

## Next

[Deliver and follow](06-deliver-and-follow.md): when to hand off, what to send, how to follow the build and what to look at in the browser. If the scope is too big for one delivery, see [Big changes in releases](09-big-changes-in-releases.md) before the specs.

---

**Next:** [Deliver and follow](06-deliver-and-follow.md) · [Guide index](00-user-guide.md)
