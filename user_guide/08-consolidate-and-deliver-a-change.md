# Consolidate and deliver a change

## When to use this page

Use it when the extraction of the change is confirmed (see [Open a change](07-open-a-change.md)) and you want the change as one final brief, specs, stories and test cases that a team can build from. It also covers what you can do without answering a question, how to hand a decision to someone else, and what you can look at and send.

The example is the same: change `CHG-001` of **ALTA_PROV**, the approval of supplier registrations by amount. When this page starts, `/next --change CHG-001` says `brief`; when it ends, it says `done`. The order of the page is the real order of the tool: compile the brief, consolidate it, class what is left, export the final brief, then specs, stories and quality.

A change has **no PRD page, no backlog page and no spec page**. Its specs, PRD, stories and test cases are Markdown files you read in the workspace (the paths are below). There is no export of the backlog, the stories or the test cases to other tools: no Jira, no Azure DevOps, no spreadsheet, and Sentinel does not estimate. What a change does have as pages and exports is listed in [What you can look at and send](#what-you-can-look-at-and-send).

Everything of the change is in its folder, `4_changes/CHG-001/`: its working brief in `3_deliverables/brief/`, the sealed final brief in `3_deliverables/brief/sealed/`, its specs, PRD and tests in `3_deliverables/`, the consolidation worksheet in `2_work/`, and its JSON under `.sentinel/state/changes/CHG-001/`. In this release the epic and the stories of the change are the exception: they are written to the project backlog (`3_deliverables/backlog/`), tagged with the change.

## Ask it like this

| You say | Section |
|---|---|
| "Is CHG-001 ready?" | [See whether the change is ready](#1-see-whether-the-change-is-ready) |
| "Compile the brief of CHG-001." | [Compile the brief](#compile-the-brief-of-the-change) |
| "Apply the decisions to the brief text for CHG-001." | [Consolidate the brief](#apply-the-decisions-to-the-brief-text) |
| "The Purchasing area resolves GAP-SED-9C72B2D6, it does not stop the build." | [Class what is left](#class-the-questions-that-are-left) |
| "Export the final brief of CHG-001." | [Export the final brief](#export-the-final-brief) |
| "Give me the change specs an AI can build from." | [Specs and PRD](#3-specs-and-prd-of-the-change) |
| "Slice the change into stories." | [Stories](#4-stories-of-the-change) |
| "Check the quality of this change's stories." | [Quality](#5-quality-of-the-change-stories) |
| "Refine this change's stories." / "Compose the PRD of this change." | [Refine and compose](#6-refine-the-stories-and-compose-the-prd) |
| "Record this as an assumption to validate with Design." / "Confirm the extraction on my behalf." | [Moving on without an answer](#moving-on-without-an-answer-delegating-and-reviewing) |
| "Show me the borde and the decisions of the change as pages." | [What you can look at and send](#what-you-can-look-at-and-send) |

## What goes in and what comes out

| You give | Sentinel writes (under `workspaces/_own/projects/ALTA_PROV/`) |
|---|---|
| The consolidation of each decision that touches the request | `4_changes/CHG-001/2_work/consolidation_control.md` (internal, not for sending) |
| The class of each open question (`--impact`) | the verdict of the change and the seal of the final brief |
| `/brief --change` | `4_changes/CHG-001/3_deliverables/brief/project-brief.md` (the working brief) |
| `/export` without `--final` | the working draft: `4_changes/CHG-001/3_deliverables/exports/project-brief.md` until a final exists, then `exports/project-brief-draft.md` |
| `/export --final` | `4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md` (the final brief, header `Status: final`) |
| `/specs --change` | `4_changes/CHG-001/3_deliverables/specs/specs.md`, `4_changes/CHG-001/3_deliverables/prd/prd.md`, `4_changes/CHG-001/3_deliverables/specs/units` |
| `/backlog --change` | `4_changes/CHG-001/3_deliverables/backlog/EPIC-CHG-001.md`, `US-001.md` ... and `SLICE-PLAN.md` |
| `/quality --change` | `4_changes/CHG-001/3_deliverables/tests` (test cases `TC-001.md` ...) and `4_changes/CHG-001/2_work/quality/backlog_readiness_audit.md` |
| `/refine-backlog --change`, `/compose --change` | `4_changes/CHG-001/2_work/refinements`, `4_changes/CHG-001/2_work/compositions` |

## 1. See whether the change is ready

**Tell the assistant:** "Is CHG-001 ready?"

**You'll see:** A verdict (`READY`, `READY_WITH_WARNINGS` or `NOT_READY`) with what blocks it.

**What it means:** The questions that do not block the conversation can still hold the build back. Each open question that does not block is of class `construccion` by default, and `construccion` questions hold the change back until they are answered or classed. `/status --change` also tells you why a workspace is not `CLEAN`. Before the brief of the change is compiled the verdict is always `NOT_READY` (`the change brief is not compiled`), whatever you class.

```text
/status ALTA_PROV --change CHG-001
```

## 2. Consolidate the brief

This is the longest part of the page, and the order matters. The real order is: compile the brief, apply the decisions to its text, class the questions that are left, and only then export the final brief. `/next --change` names each one in turn (`brief`, `consolidate`, `consolidate_confirm`, `export_final`); if you ask for a step too early, it is refused and the refusal names the step that comes first.

### Compile the brief of the change

**Tell the assistant:** "Compile the brief of CHG-001."

**You'll see:** The brief of the change is written to `4_changes/CHG-001/3_deliverables/brief/project-brief.md`, and the answer counts what is still pending in it.

**What it means:** The brief is built from the confirmed extraction, the answers and the decisions. Pending lines are the open questions that do not block the conversation but are not answered yet; in the example there are nine and none blocks.

```text
/brief ALTA_PROV --change CHG-001
```

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "path": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/brief/project-brief.md",
  "report": {
    "language": "en",
    "pending_gaps": ["GAP-BUSINESS-RULE-WEAK-WORD-SMELL", "GAP-CTP-MANUAL-STEP", "...", "GAP-SED-9C72B2D6"],
    "blocking_open": 0,
    "...": "..."
  },
  "summary": { "pending": 9, "blocking_open": 0 }
}
```

(Abridged: the report also counts the filled and pending lines of each section and the coverage of the extraction, 23 of 23.) `/next --change CHG-001` now says `consolidate`.

### Look at the working draft

**Tell the assistant:** "Give me the working draft of the brief of CHG-001."

```text
/export ALTA_PROV --artifact brief --change CHG-001
```

```json
{
  "project_id": "ALTA_PROV",
  "artifact": "brief",
  "format": "md",
  "source": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/brief/project-brief.md",
  "path": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/exports/project-brief.md",
  "deliverable": "draft",
  "pending_marks": 0,
  "deferred_marks": 9
}
```

**Read the header: it says the status, and the `deliverable` field agrees with it.** The working draft is written to the change's exports folder, `4_changes/CHG-001/3_deliverables/exports/project-brief.md`, never to `brief/sealed/`, and the file carries the draft banner right under the title (`> **DRAFT** — this is a working document, not a deliverable.`; in a Spanish change `> **BORRADOR** — es un documento de trabajo, no un entregable.`), followed by the status line:

```text
> **Status:** draft · **Date:** ... · **Verdict:** NOT_READY
```

Only `--final` writes `Status: final` (below). `deliverable` says `draft` for every export without `--final`, whether marks are pending or not; with `--final` after the seal it says `final` and the banner is gone. Once a final is sealed and current, a later `/export` without `--final` goes to `exports/project-brief-draft.md` instead and never touches the final (shown after the final export, below). In both cases the draft is for you, not for sending.

### Apply the decisions to the brief text

When a closed decision changes a rule of the request, the final brief must read as one text, not as the old rule next to the decision. In the example the design governs the approval threshold (1,000,000, not 5,000,000), and the contradiction was settled in favor of `BR-04`. Sentinel marks each element a decision touches as pending to consolidate, and `/next --change` says so (`consolidate`): "3 element(s) of CHG-001 not consolidated".

If you ask for the final brief now, it is refused:

```text
$ python -m sentinel /export ALTA_PROV --artifact brief --change CHG-001 --final
sentinel error: /export --final refused: 3 element(s) of CHG-001 not consolidated (BR-02, Decision 1, Decision 3). Propose the text with /extract ALTA_PROV --change CHG-001 --consolidate PATH (worksheet: 4_changes/CHG-001/2_work/consolidation_control.md), confirm each one with --confirm-replacement ID or mark --keep-text ID --gap GAP --reason TEXT.
next step: /extract ALTA_PROV --change CHG-001 --consolidate PATH (skill: sentinel-project-brief §Consolidating the change brief)
[exit 4]
```

**Tell the assistant:** "Apply the decisions to the brief text for CHG-001." It writes the new text of each element, using only words of the request and of your answer, and shows it to you. Then confirm each one: "Confirm the replacement of BR-02." If you answered that the request governs, nothing else is needed: the element stays as written. Only when a decision does change the content and you still want the request text: "Keep the request text for BR-02, the decision only affects the prototype." Finally: "Give me the final consolidated brief of CHG-001."

**You'll see:** For each element, its new text next to the decision it comes from. `/status --change` counts how many are included, modified, excluded or pending. The final brief carries the decisions applied with their `GAP` reference, the requirements as the literal text of the request (no EARS rows), what was left out only under 6.2 "Out of Scope", and the annex `A.decisions` with the record of decisions. The working export (the draft) does not change.

**What it means:** A closed decision linked to an element that does not choose an option keeping the request text leaves the element pending to consolidate; the final export is refused until you confirm a replacement or keep the text, one element at a time, with your reason. The assistant never invents a sentence: a number, amount or date that is not in the request or in your answer, or a lost "no", is refused, and so is a "no" the request and your answer do not have, unless it declares an extension, which you confirm on its own. The consolidation table (`4_changes/CHG-001/2_work/consolidation_control.md`) is internal; it is not part of what you send.

> **A decision that overrules a value reaches what was derived.** When a decision overrules a value (here 1,000,000 against the request's 5,000,000), Sentinel finds, by the number, the elements that still carry the losing value. It looks for it in the requirement rows, the specs, the PRD, the stories and the test cases written from your proposals. `/validate --change` then says `INVALID`, with a check `decided_values` that names the element, the losing value and the files where it remains; confirming a replacement again marks the stories that still carry it `Stale`. The next step it prints is to propose that element again with the right statement (`/extract ALTA_PROV --change CHG-001 --proposals PROPOSALS`, then `/next --change CHG-001` walks you through `/brief`, the final export, `/specs`, `/backlog` and `/quality`); when those are done `/validate --change` says `VALID` again. A file of a closed release, or a story already Done or under way, is not regenerated by itself: it shows as a warning to review by hand. **Limit:** the detection is by number, also written in words for round quantities (`five million`, `cinco millones`). A paraphrase with no number (`a high amount`) is not detected, so read the statement of every proposal that touches a decided question before you confirm it ([Open a change](07-open-a-change.md#6-extract-the-request-element-by-element) shows the one of `BR-02`). In the example, with the statement of `BR-02` written as 1,000,000, `/validate --change` finds nothing.

Real result of `/validate` on a change whose `BR-02` statement kept the request's value (abridged: the other four checks are `PASS`, and the `detail` of the check repeats the finding):

```text
$ python -m sentinel /validate ALTA_PROV --change CHG-001
[exit 5]
```

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "verdict": "INVALID",
  "findings": [
    "4_changes/CHG-001/3_deliverables/brief/requirements.md, 4_changes/CHG-001/3_deliverables/prd/prd.md, 4_changes/CHG-001/3_deliverables/specs/specs.md, 4_changes/CHG-001/3_deliverables/specs/units/SPEC-U-003.md, 4_changes/CHG-001/3_deliverables/tests/TC-003.md, 3_deliverables/backlog/US-003.md still says 5,000,000, which decision GAP-DIS-23156935 gave up (the value in force is 1,000,000): it comes from BR-02, Decision 1. Next step: /extract ALTA_PROV --change CHG-001 --proposals <proposals> — propose BR-02, Decision 1 again with the value in force (each element); then, in this order: /extract ALTA_PROV --change CHG-001 --confirm all → /brief ALTA_PROV --change CHG-001 → /export ALTA_PROV --artifact brief --change CHG-001 --final → /specs ALTA_PROV --change CHG-001 → /backlog ALTA_PROV --change CHG-001 → /quality ALTA_PROV --change CHG-001 (/next --change guides you)."
  ],
  "checks": [
    {
      "id": "decided_values",
      "status": "FAIL",
      "detail": "(the same text as the finding)"
    }
  ],
  "warnings": []
}
```

`/next --change CHG-001` on the same workspace does not hide it. It sends you to the command that names the fix:

```text
$ python -m sentinel /next ALTA_PROV --change CHG-001
```

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "key": "validate",
  "title": "Validate the change",
  "text": "/extract ALTA_PROV --change CHG-001 --proposals <proposals> — propose BR-02, Decision 1 again with the value in force (each element); then, in this order: /extract ALTA_PROV --change CHG-001 --confirm all → /brief ALTA_PROV --change CHG-001 → /export ALTA_PROV --artifact brief --change CHG-001 --final → /specs ALTA_PROV --change CHG-001 → /backlog ALTA_PROV --change CHG-001 → /quality ALTA_PROV --change CHG-001 (/next --change guides you).",
  "command": "/extract ALTA_PROV --change CHG-001 --proposals PATH",
  "skill": "sentinel-discovery §Extraction of a change",
  "warnings": []
}
```

The working brief (`4_changes/CHG-001/3_deliverables/brief/project-brief.md`) keeps the words of the request, so `Decision 1` still reads 5,000,000 there. The consolidated text is in the final brief, which is the one you send.

The file has one block per element: `### BR-02`, `Decision: GAP-...`, `Lines: 31` and `Text: ...` (the labels are `Decisión:`, `Líneas:` and `Texto:` in a Spanish change; see the example in the skill `sentinel-project-brief`). The file of the example is `tests/fixtures/inc9b/change_consolidation_en.md`:

```markdown
### BR-02
- Decision: GAP-DIS-23156935
- Lines: 31
- Text: A registration with an estimated yearly amount above 1,000,000 requires approval by the Purchasing head.
```

```text
/extract ALTA_PROV --change CHG-001 --consolidate ../compras/consolidation.md
/extract ALTA_PROV --change CHG-001 --confirm-replacement BR-02
/extract ALTA_PROV --change CHG-001 --keep-text BR-02 --gap GAP-DIS-23156935 --reason "the decision only affects the prototype"
```

The second line confirms the replacement of one element and the third shows the syntax to keep the request text (the example confirmed the replacement instead). The first command answers `"recorded": ["BR-02", "Decision 1", "Decision 3"]` and `/next` becomes `consolidate_confirm` ("3 replacement(s) of CHG-001 wait for confirmation, one by one"). Each `--confirm-replacement` confirms one, so it runs three times (`BR-02`, `Decision 1`, `Decision 3`). Then `/next --change` says `export_final`.

### Class the questions that are left

The final brief is sealed with a verdict, and the questions that do not block the conversation can still hold it back. If you ask for the final brief now, it is refused until each one is answered or classed:

```text
$ python -m sentinel /export ALTA_PROV --artifact brief --change CHG-001 --final
sentinel error: /export --final refused: the verdict of CHG-001 is NOT_READY (9 deferred item(s) hold back the build: GAP-BUSINESS-RULE-WEAK-WORD-SMELL, GAP-CTP-MANUAL-STEP, ... GAP-SED-9C72B2D6). Items that hold back the build: ... Answer them or class them with /gaps ALTA_PROV --change CHG-001 --id GAP-BUSINESS-RULE-WEAK-WORD-SMELL --impact operational --reason TEXT (operational does not block; use construction if it does); /export without --final leaves a draft.
next step: /gaps ALTA_PROV --change CHG-001 --id GAP-BUSINESS-RULE-WEAK-WORD-SMELL --impact operational --reason TEXT (skill: sentinel-discovery)
[exit 4]
```

(Abridged where marked with `...`; the message lists every id.)

**Tell the assistant:** "The Purchasing area resolves GAP-SED-9C72B2D6, it does not stop the build." Say it for each question that is not needed to build, with the reason in your own words.

```text
/gaps ALTA_PROV --change CHG-001 --id GAP-SED-9C72B2D6 --impact operativo --reason "Purchasing resolves it in the staging review; it does not stop the build"
```

Each command prints the new verdict (abridged):

```json
{
  "change_id": "CHG-001",
  "action": "impact",
  "gap_id": "GAP-SED-9C72B2D6",
  "impact": "operativo",
  "reason": "Purchasing resolves it in the staging review; it does not stop the build",
  "verdict": { "verdict": "READY_WITH_WARNINGS", "blockers": [] }
}
```

**A coverage question does not hold the final brief back.** If a `GAP-COV-...` question is still open (see [answering again with fewer rules](07-open-a-change.md#4-answer-the-rest)), `/export --final` does not stop for it: it counts as an operational deferred item, a warning of the verdict, and `/next --change` still names it (key `coverage_question`). Answer it with `Option: A` or `Option: B` before you consolidate, so the superseded table is the one you meant. If it must stop the build, class it yourself: `/gaps ALTA_PROV --change CHG-001 --id GAP-COV-4EF72716 --impact construccion --reason TEXT`. Real refusal with the coverage question open: only the eight lens questions are listed, and once they are classed the export goes through with the coverage question still open:

```text
sentinel error: /export --final refused: the verdict of CHG-001 is NOT_READY (8 deferred item(s) hold back the build: GAP-BUSINESS-RULE-WEAK-WORD-SMELL, GAP-CTP-MANUAL-STEP, GAP-QUALITY-WEAK-WORD-SMELL, GAP-BACKEND-SURFACE, GAP-DESIGN-FLOW, GAP-DESIGN-STATES, GAP-SRD-E040490D, GAP-SED-9C72B2D6). ...
```

In the example there are nine such questions. The first eight leave the verdict `NOT_READY` ("N deferred item(s) hold back the build"); the ninth makes it `READY_WITH_WARNINGS`. Questions that block the build stay `construccion` and you answer them with `/resolve-gaps`.

### Export the final brief

**Tell the assistant:** "Export the final brief of CHG-001."

**You'll see:** The brief of the change in the format of the project brief, sealed with status, date, verdict, coverage and deferred items. After the export, `/next --change` goes on to the specs.

**What it means:** `--final` refuses while an element is not consolidated or while the verdict is `NOT_READY`: the message names the command to fix each.

```text
/export ALTA_PROV --artifact brief --change CHG-001 --final
```

```json
{
  "project_id": "ALTA_PROV",
  "artifact": "brief",
  "format": "md",
  "source": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/brief/project-brief.md",
  "path": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md",
  "deliverable": "final",
  "pending_marks": 0,
  "deferred_marks": 9
}
```

The header of the final brief reads `Status: final · Date: ... · Verdict: READY_WITH_WARNINGS`. In the final brief, `Decision 1` and `BR-02` read 1,000,000, and these lines are in it:

```text
### 6.2 Out of Scope
- [preserved] proceso — Low-amount registration (`GAP-SCOPE`) ...
- Not included: BR-06 — Foreign suppliers are out of this change. ...
- Not included: SEC-out-of-scope — Migrating the historical paper registrations is out of this change. ...
## A.decisions Decision log
| GAP-DIS-23156935 | 2.2 | The design governs: the approval threshold is 1,000,000 and the request is corrected in the extraction. | A | Head of Purchasing |
```

The sealed final brief is `4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md`. It is the milestone before `/specs --change`. If the change changes afterwards, the export is out of date and `/next --change` asks for it again.

**The draft and the final are two files once a final exists.** From now on `/export` without `--final` writes the working draft to `4_changes/CHG-001/3_deliverables/exports/project-brief-draft.md` (header `Status: draft`) and never touches the sealed final:

```json
{
  "artifact": "brief",
  "path": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/exports/project-brief-draft.md",
  "deliverable": "draft",
  "pending_marks": 0,
  "deferred_marks": 9
}
```

Send the file whose header says `Status: final`, which is `brief/sealed/CHG-001-project-brief.md`. `/next --change` still says `done` after a draft export.

## 3. Specs and PRD of the change

**Tell the assistant:** "Give me the change specs an AI can build from."

**You'll see:** `/specs --change CHG-001` writes `4_changes/CHG-001/3_deliverables/specs/specs.md`: one section per functionality (the surface of the border the requirements act on), each with eight blocks (objective, as-is, to-be, interfaces it touches, no regression, decisions that affect it, assumptions and open items, order and dependencies). Every block quotes what is registered, with the line it comes from, and says `sin dato registrado` when there is nothing: it never invents. The same command writes the PRD of the change, `4_changes/CHG-001/3_deliverables/prd/prd.md`, in the format of the project PRD, built from the consolidated final text.

```text
/specs ALTA_PROV --change CHG-001
```

```json
{
  "change_id": "CHG-001",
  "path": "4_changes/CHG-001/3_deliverables/specs/specs.md",
  "units": ["SPEC-U-001", "SPEC-U-002", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006", "SPEC-U-007"],
  "functionalities": ["FUN-01", "FUN-02", "FUN-03", "FUN-04"],
  "preserved": ["REQ-EARS-003", "REQ-EARS-008"],
  "...": "..."
}
```

(Abridged: the output goes on with the report and the path of the PRD, `4_changes/CHG-001/3_deliverables/prd/prd.md`.) The four functionalities of the example are `FUN-01 Approval history`, `FUN-02 Approval inbox`, `FUN-03 Approval by amount` and `FUN-04 Suppliers table`; the two `preserved` rows are the `UNCHANGED` ones.

If the final brief is missing or stale, the command says the PRD is pending and tells you to export first. When the final brief changes, the PRD and the specs are out of date and `/next --change` asks for them again. Specs or backlog from a version before 0.32 are read as `old`, and `/next --change` asks to generate them again.

**Without `--change`, `/specs` does not write the project's PRD and specs in a workspace that only has changes**: it is refused (exit 4) and names the command to use.

```text
$ python -m sentinel /specs ALTA_PROV
sentinel error: ALTA_PROV only has changes: there is no project 3_deliverables/brief/requirements.md for /specs
next step: /specs ALTA_PROV --change CHG-001 (skill: sentinel-specs)
[exit 4]
```

`/backlog`, `/brief` and `/quality` answer the same way. `/maturity` too: it measures a project brief that does not exist (see the change's readiness with `/next --change`).

## 4. Stories of the change

**Tell the assistant:** "Slice the change into stories."

**You'll see:** `/backlog --change CHG-001` cuts the stories by functionality under an epic of its own: the units of one functionality and one Delta become one story, a group of more than 5 units is split by SPIDR, and a new surface that stories use becomes an enabler that goes first. The change has its own plan, `4_changes/CHG-001/3_deliverables/backlog/SLICE-PLAN.md`. The preserved behavior comes as pass-to-pass criteria.

```text
/backlog ALTA_PROV --change CHG-001
```

```json
{
  "change_id": "CHG-001",
  "epic": "EPIC-CHG-001",
  "path": "4_changes/CHG-001/3_deliverables/backlog/EPIC-CHG-001.md",
  "stories": ["US-001", "US-002", "US-003", "US-004", "US-005"],
  "change_requests": [],
  "stale": [],
  "warnings": [],
  "slices": { "US-001": { "functionality": "FUN-01", "units": ["SPEC-U-007"], "axis": "all" }, "...": "..." }
}
```

(Abridged.) In the example `SLICE-PLAN.md` shows five stories, one enabler (`US-005`, phase 0) and four value stories in one wave. If the project already has stories, the answer of each modified or removed requirement says which ones it affects (`Affects`); those become `Stale`, or get a change request when they are already implemented. A change split into releases (`/split --change`) is derived one release at a time with `--release rN` (see [Big changes in releases](09-big-changes-in-releases.md)).

## 5. Quality of the change stories

**Tell the assistant:** "Check the quality of this change's stories."

**You'll see:** `/quality --change CHG-001` audits only the stories of the change, writes the test cases to `4_changes/CHG-001/3_deliverables/tests` and the readiness audit to `4_changes/CHG-001/2_work/quality/` (both in the change's language) and keeps the verdict in the change, so `/status --change CHG-001` shows it and the project's own `/quality` is untouched. `/next --change CHG-001` asks for it between the backlog and the validation; if you edit a story afterwards it asks again.

```text
/quality ALTA_PROV --change CHG-001
/next ALTA_PROV --change CHG-001
/validate ALTA_PROV --change CHG-001
```

```json
{
  "test_cases": ["TC-001", "TC-002", "TC-003", "TC-004", "TC-005"],
  "count": 5,
  "audit": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/2_work/quality/backlog_readiness_audit.md",
  "verdict": "PARTIAL"
}
```

Then `/next --change CHG-001` answers `"key": "close"`, "Close the change": the pieces are up to date and the step is `/change PROJECT --close CHG-001 --by "..."`. `/validate --change CHG-001` checks the change against its border (each answer names its surfaces with `Surface`) and prints `"verdict": "VALID"` with four checks that pass: `unit_citations`, `preserved_pass_to_pass`, `rows_have_surfaces` and `stories_inside_border`.

In a workspace that only holds changes, "check the project quality" is refused and points to the same command with `--change`.

**After delivery the change stays open until you close it.** `done` means the change is delivered and up to date, not closed. While it is open, its epic and stories (`EPIC-CHG-001`, `US-nnn.md`) live in `4_changes/CHG-001/3_deliverables/backlog/`, and `/story-status` finds them by story id there. They are not on the project board yet. When the work is finished, say "CHG-001 is done: close it, I am María" and the assistant runs `/change ALTA_PROV --close CHG-001 --by "María"`. It checks five gates and, if any is unmet, refuses (exit 4) and lists every miss with the command that fixes it:

| Gate | It asks | Fix |
|---|---|---|
| `quality` | The quality audit of the change is current. | `/quality ALTA_PROV --change CHG-001` |
| `gaps` | No blocking question of the change is open (one deferred as `operativo` with a reason does not count). | `/resolve-gaps --change`, or `/gaps --impact operativo` with a reason |
| `sources` | Every `F-NN` row of the change is closed. | `/sources ALTA_PROV --id F-NN --close` |
| `impact` | No impact cell of those rows is pending. | `/sources ALTA_PROV --id F-NN --cell DOCUMENT/SECTION --mark reviewed --reason "..."` |
| `seal` | The sealed brief is current. If it is not, the close runs the final export itself; if that export refuses, its refusal is this gate's miss. | `/export ... --final` |

The refusal names every miss on one line, for example `CHG-001 cannot be closed: 1 unmet condition(s). quality: there is no current quality audit of the stories (run /quality ALTA_PROV --change CHG-001)`. Run each command it lists and close again. Write the real name in `--by`: the command `/next` proposes carries `--by "..."`, and Sentinel does not refuse that placeholder, so the close record would say `...`. A malformed id, an empty `--by` or an unknown change are refused too; see [Closing a change is refused](13-when-something-went-wrong.md#closing-a-change-is-refused-exit-3-or-4).

When every gate passes, the close seals the brief, writes the close record into `CHANGE.md` (date, who closed it, what of the project the change supersedes with ids, the deferred questions with their reason), moves the epic and the stories into the project backlog `3_deliverables/backlog/` (tagged `change: CHG-001`, ids unchanged), regenerates `BACKLOG.md` and marks the change `closed`. The spec units and the slice plan stay in the change folder. From then on the change is read-only: every mutating command with `--change CHG-001` is refused (exit 4, `CHG-001 is closed (DATE): read-only`), while `/status`, `/next`, `/view` and `/validate` keep working. When the change is complete, `/next --change CHG-001` proposes `close`; afterwards it reports `closed`. See [`change`](16-command-reference.md#change).

Its sources are read-only too. A `/sources --id F-NN` change to one of its rows is refused with exit 4, and so is `/library --promote` of one or linking one of its rows into an open change (`/sources --link ... --change CHG-002`), which would make it editable again. `/sync` does not register files new or edited in the closed change's folder and says so in a note. `/library --version` skips its linked rows with a note. A row that lives in the project's own folders stays the project's and keeps working as before. To hand the brief out again later, `/export ALTA_PROV --artifact brief --change CHG-001` gives a byte-identical copy of the sealed brief in `3_deliverables/exports/CHG-001-project-brief.md` and re-renders nothing. Any other export of the closed change is refused. If the close fails halfway, what it moved goes back. If even that fails, the message lists every file left out of place and the path it belongs at.

## 6. Refine the stories and compose the PRD

Two commands let the assistant improve the stories and the PRD of a change without touching the project. Both take a JSON file and check every citation word for word against the request, the brief and the questions of the change.

**Tell the assistant:** "Refine this change's stories." It reads the stories against the specs and proposes reslicing or missing stories, each with a citation. Then: "Compose the PRD of this change." It writes narrative blocks for the PRD, each with a citation.

```text
/refine-backlog ALTA_PROV --source ../compras/refinement.json --change CHG-001
/compose ALTA_PROV --source ../compras/composition.json --change CHG-001
```

```json
{
  "change_id": "CHG-001",
  "event_id": "EVT-006",
  "accepted": ["BREF-001"],
  "unchanged": [],
  "rejected": [],
  "report": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/2_work/refinements/refinement_report.md",
  "backlog": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/backlog/EPIC-CHG-001.md"
}
```

```json
{
  "change_id": "CHG-001",
  "composition_id": "PRD-001",
  "accepted": ["COMP-001"],
  "rejected": [],
  "report": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/2_work/compositions/composition_report.md",
  "prd": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/prd/prd.md"
}
```

The refinement is recorded in the epic and in the story (`## Agent Backlog Refinements`); the story text itself does not move. The composition is kept in `.sentinel/state/changes/CHG-001/compositions/accepted_blocks.json` and `/specs --change` keeps it when it regenerates the PRD. A refinement makes the quality audit old: `/next --change` asks for `/quality --change` again. Nothing of the project moves. The files of the example are `tests/fixtures/inc9b/change_refinement_en.json` and `tests/fixtures/inc9b/change_composition_en.json`.

## Moving on without an answer, delegating and reviewing

Along the way you can decide things the questions do not force you to decide with the client.

**Tell the assistant:** "Record this as an assumption to validate with Design", "Confirm the extraction on my behalf", "Give me something to review the border with the client" and "We keep it as one change". Say who validates, and give the reason in your own words.

**You'll see:**

- An assumption closes its question as `assumed`: it is counted apart (`/status --change` shows how many are open and who validates them), the verdict warns about it without blocking, and the brief lists it. It is not a decision: it does not preload later questions and the decisions view shows it apart, as "to validate". When Design answers, you validate it (the question stays closed as an answer) or invalidate it (the question opens again).
- A delegation confirms the extraction, or a question, in your name. It carries your words, it is listed "to review" in the brief and the exports, and what Sentinel flagged (an extension of the request, a speculative mark such as 🔮 or "a confirmar") is held anyway and confirmed one by one. You ratify a delegated element with a plain confirmation.
- A clash between two decisions you already made is not resolved by the assistant: it opens a `GAP-CHQ-*` question that comes back to you. You answer it with `Option: A` (the first decision governs) or `Option: B`: the other decision is marked as replaced and stops showing as a fact.
- Two review views for people outside the tool: the border explained surface by surface (`borde`) and the decisions by domain (`decisiones`), with the FAQ and the interview of the change's questions.
- When the escalation warning says the request looks like several changes and you decide to keep it as one, you say so once, with your reason, and the warning stops repeating. The threshold follows the size of the request.

**What it means:** The assistant only transcribes what you said. An assumption, a delegation or a decision to keep one change is yours: it is never taken on your behalf.

```text
/assume ALTA_PROV --change CHG-001 --source ../compras/assumptions.json
/assume ALTA_PROV --change CHG-001 --id ASM-HISTORY-SCREEN --validate --reason "Design confirmed it in the review"
/assume ALTA_PROV --change CHG-001 --id ASM-HISTORY-SCREEN --invalidate --reason "Design does not accept it"
/extract ALTA_PROV --change CHG-001 --confirm all --delegated --note "the BA delegated the confirmation"
/export ALTA_PROV --artifact borde --change CHG-001
/export ALTA_PROV --artifact decisiones --change CHG-001
/view ALTA_PROV --artifact decisiones --change CHG-001
/sources ALTA_PROV --change CHG-001 --keep-single --reason "the release ships together"
```

The assumption of the example closes the question about the approval history screen (`GAP-SRD-E040490D`):

```json
{
  "action": "assume",
  "accepted": ["ASM-HISTORY-SCREEN"],
  "closed_gaps": ["GAP-SRD-E040490D"],
  "message": "CHG-001: 1 assumption(s) registered; 1 question(s) closed as an assumption"
}
```

Validating it answers `"gap_status": "CLOSED"` and `"message": "CHG-001: ASM-HISTORY-SCREEN validated"`. The assumption needs a quote of local evidence (here "the approval is recorded in the system with user and date", from the request); without it the command refuses (`justification quote is not found verbatim in local evidence`, exit 3). The delegated confirmation prints the confirmed elements and a `delegated` block with the elements and your note; `Story 3` is held, as before. `--keep-single` only works when the change shows an escalation warning: without one it answers `CHG-001 has no escalation warnings to decide on` (exit 3).

In an answer file, an assumption is `Decision status: assumption` with `Validates with: Design` and a quote of the request as evidence (between quotation marks, at least 4 words); in a Spanish file `Estado de decisión: supuesto` and `Valida:`. A delegated confirmation adds `Confirmed by: delegation of the BA` (`Confirmado por: delegación del BA`), and you ratify it by answering again without that line. Processing the same assumption again never reopens or closes anything once it was validated or invalidated.

## What you can look at and send

| You need | Command | File |
|---|---|---|
| The brief as a page | `/view ALTA_PROV --artifact brief --change CHG-001` | `4_changes/CHG-001/3_deliverables/views/CHG-001-brief.html` |
| The questions as a page | `/view ... --artifact gaps --change CHG-001` | `4_changes/CHG-001/3_deliverables/views/CHG-001-gaps.html` |
| The border explained, surface by surface | `/view ... --artifact borde --change CHG-001` | `4_changes/CHG-001/3_deliverables/views/CHG-001-borde.html` |
| The decisions by domain | `/view ... --artifact decisiones --change CHG-001` | `4_changes/CHG-001/3_deliverables/views/CHG-001-decisiones.html` |
| The diagrams of the change | `/view ... --artifact diagrams --change CHG-001` | `4_changes/CHG-001/3_deliverables/views/CHG-001-diagrams.html` |
| The brief to send | `/export ALTA_PROV --artifact brief --change CHG-001 --final` | `4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md` |
| The border and the decisions to send | `/export ... --artifact borde --change CHG-001`, `--artifact decisiones` | `4_changes/CHG-001/3_deliverables/exports/borde.md`, `decisiones.md` |
| The questions to send | `/export ... --artifact gaps --change CHG-001` (`--format interview` or `faq`) | `4_changes/CHG-001/3_deliverables/exports/` |
| Specs, PRD, stories, test cases | open the files | `4_changes/CHG-001/3_deliverables/specs`, `3_deliverables/backlog`, `4_changes/CHG-001/3_deliverables/tests` |

**What accepts `--change`.** `/view --change` takes `brief`, `gaps`, `borde`, `decisiones`, `diagrams`, `prototype`, `prototype-manual`, `prototype-trace` and `release-guide`; the last four need their source (a prototype, a split): without it they answer `Artifact not generated yet`. `/export --change` takes `brief`, `gaps`, `borde`, `decisiones` and `release-guide` (which needs a split: it answers `release-guide.md is missing ... it was not generated yet`). The commands that take `--change` are `/ingest`, `/gaps`, `/resolve-gaps`, `/sources`, `/harvest`, `/cross`, `/self-review`, `/sync`, `/challenge`, `/scrutinize`, `/annotate`, `/extract`, `/brief`, `/export`, `/view`, `/specs`, `/backlog`, `/quality`, `/validate`, `/next`, `/status`, `/assume`, `/split`, `/prototype`, `/refine-backlog` and `/compose`.

**What does not exist.** A change has no page for its specs, PRD or backlog, and no export of them. The refusals are real:

```text
$ python -m sentinel /view ALTA_PROV --artifact specs --change CHG-001
sentinel error: /view --change only takes brief or gaps or borde or decisiones or diagrams or prototype or prototype-manual or prototype-trace or release-guide, not specs: the rest belongs to the project (without --change).
next step: /view ALTA_PROV --artifact specs (skill: sentinel-views)
[exit 3]
```

`--artifact prd` and `--artifact backlog` answer the same (exit 3), and `/export --artifact prd --change CHG-001` too. `/export --artifact backlog` is refused by the command itself (exit 2, the list of what can be exported).

**A workspace that only has changes.** `/view --artifact readiness` and `/status` without `--change` work. `/view --artifact diagrams` without `--change` refuses and names the right command:

```text
$ python -m sentinel /view ALTA_PROV --artifact diagrams
sentinel error: ALTA_PROV only has changes: there is no project brief for /view diagrams; the diagrams belong to the change.
next step: /view ALTA_PROV --artifact diagrams --change CHG-001 (skill: sentinel-views)
[exit 4]
```

`/status ALTA_PROV` without `--change` in that workspace says `READY_WITH_WARNINGS` with the warning "Development certainty: NOT_READY_OPEN_UNCERTAINTY.". A change that is done adds no warning about a missing project backlog: the verdict does not ask for one. Read-only commands (`/status`, `/next`, `/view`) do not rewrite the files of the change: they only append to `.sentinel/state/command_log.jsonl` and `.sentinel/state/command_protocol_log.md`, and update `last_command`.

## If something goes wrong

- **`/export --final` is refused.** Either an element is not consolidated yet (`3 element(s) of CHG-001 not consolidated`: use the commands of [the consolidation](#apply-the-decisions-to-the-brief-text)) or the verdict is `NOT_READY` (class or answer each open question; the message names the command). Either way it is not a failure: it is the order of the steps.
- **`/export --final` says the brief is missing.** The brief of the change is not compiled yet: `/brief ALTA_PROV --change CHG-001` first (`4_changes/CHG-001/3_deliverables/brief/project-brief.md is missing, so brief cannot be exported`, exit 4).
- **`/next --change` says `consolidate` or `consolidate_confirm`.** An element is pending to consolidate or to confirm; use the commands of step 2. `/next` always names the step in progress (`crosses`, `cross_new_surfaces`, `extract_inventory`, ...), and `/status --change CHG-001` shows the cross-reads and the coverage.
- **`/specs`, `/backlog`, `/quality`, `/brief` or `/maturity` is refused in a workspace with only changes.** Add `--change CHG-001`. `/maturity` has no change form: use `/next --change`.
- **The stories are `Stale`.** A modified or removed requirement affected stories of the project; the answer says which (`Affects`). Those become `Stale`, or get a change request when they are already implemented. A project story the change marked `Stale` stops `/backlog`, `/quality` and `/refine-backlog` of the project at once, with no `/health` run needed: review it and move it back with `/story-status ALTA_PROV --story US-001 --set Draft`. A `Stale` story of the change itself is only a warning and does not stop the project (see [A new source midway](10-new-source-midway.md#4-stale-stories)).
- **The change looks too big.** `/next` and `/status` also warn when the border looks too big for a change (several processes, new roles, a contract third parties use): the warning never blocks, you decide whether to split the change ([Big changes in releases](09-big-changes-in-releases.md)) or to keep it as one.
- **Anything else.** [When something went wrong](13-when-something-went-wrong.md).

## Next

- [Big changes in releases](09-big-changes-in-releases.md)
- [Flow and step matrix](15-flow-step-matrix.md)
- [What each step produces](14-what-each-step-produces.md)

---

**Next:** [Big changes in releases](09-big-changes-in-releases.md) · [Guide index](00-user-guide.md)
