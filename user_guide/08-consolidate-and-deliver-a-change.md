# Consolidate and deliver a change

## When to use this page

Use it when the extraction of the change is confirmed (see [Open a change](07-open-a-change.md)) and you want the change as one final brief, specs, stories and test cases that a team can build from. It also covers what you can do without answering a question, how to hand a decision to someone else, and what you can look at and send.

The example is the same: change `CHG-001` of **ALTA_PROV**, the approval of supplier registrations by amount. When this page starts, `/next --change CHG-001` says `brief`; when it ends, it says `done`.

A change has **no PRD page, no backlog page and no spec page**. Its specs, PRD, stories and test cases are Markdown files you read in the workspace (the paths are below). There is no export of the backlog, the stories or the test cases to other tools: no Jira, no Azure DevOps, no spreadsheet, and Sentinel does not estimate. What a change does have as pages and exports is listed in [What you can look at and send](#what-you-can-look-at-and-send).

## Ask it like this

| You say | Section |
|---|---|
| "Is CHG-001 ready?" | [See whether the change is ready](#1-see-whether-the-change-is-ready) |
| "The Purchasing area resolves GAP-SED-9C72B2D6, it does not stop the build." | [Class what is left](#class-the-questions-that-are-left) |
| "Apply the decisions to the brief text for CHG-001." | [Consolidate the brief](#2-consolidate-the-brief) |
| "Export the final brief of CHG-001." | [Export the final brief](#export-the-final-brief) |
| "Give me the change specs an AI can build from." | [Specs and PRD](#3-specs-and-prd-of-the-change) |
| "Slice the change into stories." | [Stories](#4-stories-of-the-change) |
| "Check the quality of this change's stories." | [Quality](#5-quality-of-the-change-stories) |
| "Refine this change's stories." / "Compose the PRD of this change." | [Refine and compose](#6-refine-the-stories-and-compose-the-prd) |
| "Record this as an assumption to validate with Design." / "Confirm the extraction on my behalf." | [Moving on without an answer](#moving-on-without-an-answer-delegating-and-reviewing) |
| "Show me the borde and the decisions of the change as pages." | [What you can look at and send](#what-you-can-look-at-and-send) |

## What goes in and what comes out

| You give | Sentinel writes (under `workspaces/ALTA_PROV/`) |
|---|---|
| The consolidation of each decision that touches the request | `01_discovery/CHG-001/consolidation_control.md` (internal, not for sending) |
| The class of each open question (`--impact`) | the verdict of the change and the seal of the final brief |
| `/export --final` | `08_context_packs/exports/CHG-001-project-brief.md` (the final brief) |
| `/brief --change`, `/export` without `--final` | `02_requirements/CHG-001/project-brief.md` and `08_context_packs/exports/CHG-001-project-brief-draft.md` (the working draft) |
| `/specs --change` | `03_specs/CHG-001/specs.md`, `03_specs/CHG-001/prd.md`, `03_specs/CHG-001/units/` |
| `/backlog --change` | `04_backlog/EPIC-CHG-001.md`, `04_backlog/US-001.md` ..., `04_backlog/CHG-001/SLICE-PLAN.md` |
| `/quality --change` | `05_quality/CHG-001/` (test cases `TC-001.md` ... and `backlog_readiness_audit.md`) |
| `/refine-backlog --change`, `/compose --change` | `04_backlog/CHG-001/refinements/`, `03_specs/CHG-001/compositions/` |

## 1. See whether the change is ready

**Tell the assistant:** "Is CHG-001 ready?"

**You'll see:** A verdict (`READY`, `READY_WITH_WARNINGS` or `NOT_READY`) with what blocks it.

**What it means:** The questions that do not block the conversation can still hold the build back. Each open question that does not block is of class `construccion` by default, and `construccion` questions hold the change back until they are answered or classed. `/status --change` also tells you why a workspace is not `CLEAN`.

```text
/status ALTA_PROV --change CHG-001
```

### Class the questions that are left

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

In the example there are nine such questions. The first eight leave the verdict `NOT_READY`; the ninth makes it `READY_WITH_WARNINGS`. Questions that block the build stay `construccion` and you answer them with `/resolve-gaps`.

### Export the final brief

**Tell the assistant:** "Export the final brief of CHG-001."

**You'll see:** The brief of the change in the format of the project brief, sealed with status, date, verdict, coverage and deferred items. After the export, `/next --change` goes on to the specs.

**What it means:** `--final` refuses while the verdict is `NOT_READY`. The deferred questions do stop it: the message lists them and names the command to class each one.

```text
/export ALTA_PROV --artifact brief --change CHG-001 --final
```

Before the questions are classed:

```text
$ python -m sentinel /export ALTA_PROV --artifact brief --change CHG-001 --final
sentinel error: /export --final refused: the verdict of CHG-001 is NOT_READY (9 deferred item(s) hold back the build: GAP-BUSINESS-RULE-WEAK-WORD-SMELL, GAP-CTP-MANUAL-STEP, ... GAP-SED-9C72B2D6). Items that hold back the build: ... Answer them or class them with /gaps ALTA_PROV --change CHG-001 --id GAP-BUSINESS-RULE-WEAK-WORD-SMELL --impact operativo --reason TEXT (operativo does not block; use construccion if it does); /export without --final leaves a draft.
next step: /gaps ALTA_PROV --change CHG-001 --id GAP-BUSINESS-RULE-WEAK-WORD-SMELL --impact operativo --reason TEXT (skill: sentinel-discovery)
[exit 4]
```

(Abridged where marked with `...`; the message lists every id.) After the nine are classed:

```json
{
  "project_id": "ALTA_PROV",
  "artifact": "brief",
  "format": "md",
  "source": ".../02_requirements/CHG-001/project-brief.md",
  "path": ".../08_context_packs/exports/CHG-001-project-brief.md",
  "deliverable": "final",
  "pending_marks": 0,
  "deferred_marks": 9
}
```

The header of the final brief reads `Status: final · Date: ... · Verdict: READY_WITH_WARNINGS`. The final brief is the milestone before `/specs --change`. If the change changes afterwards, the export is out of date and `/next --change` asks for it again.

**Draft and final are two files.** `/export` without `--final` writes the working draft to `CHG-001-project-brief-draft.md` (the rows `REQ-EARS-nnn` appear in it) and never touches the sealed final:

```json
{
  "artifact": "brief",
  "path": ".../08_context_packs/exports/CHG-001-project-brief-draft.md",
  "deliverable": "draft",
  "pending_marks": 0,
  "deferred_marks": 9
}
```

Send the file without `-draft`. `/next --change` still says `done` after a draft export.

## 2. Consolidate the brief

When a closed decision changes a rule of the request, the final brief must read as one text, not as the old rule next to the decision. In the example the design governs the approval threshold (1,000,000, not 5,000,000), and the contradiction was settled in favor of `BR-04`. Sentinel marks each element a decision touches as pending to consolidate, and `/next --change` says so (`consolidate`): "3 element(s) of CHG-001 not consolidated".

**Tell the assistant:** "Apply the decisions to the brief text for CHG-001." It writes the new text of each element, using only words of the request and of your answer, and shows it to you. Then confirm each one: "Confirm the replacement of BR-02." If you answered that the request governs, nothing else is needed: the element stays as written. Only when a decision does change the content and you still want the request text: "Keep the request text for BR-02, the decision only affects the prototype." Finally: "Give me the final consolidated brief of CHG-001."

**You'll see:** For each element, its new text next to the decision it comes from. `/status --change` counts how many are included, modified, excluded or pending. The final brief carries the decisions applied with their `GAP` reference, the requirements as the literal text of the request (no EARS rows), what was left out only under 6.2 "Out of Scope", and the annex `A.decisions` with the record of decisions. The working export (the draft) does not change.

**What it means:** A closed decision linked to an element that does not choose an option keeping the request text leaves the element pending to consolidate; the final export is refused until you confirm a replacement or keep the text, one element at a time, with your reason. The assistant never invents a sentence: a number, amount or date that is not in the request or in your answer, or a lost "no", is refused, and so is a "no" the request and your answer do not have, unless it declares an extension, which you confirm on its own. Sentinel marks the elements that still carry the losing value; it finds them by the number, so a threshold written in words is not detected. The consolidation table (`01_discovery/CHG-001/consolidation_control.md`) is internal; it is not part of what you send.

The file has one block per element: `### BR-02`, `Decision: GAP-...`, `Lines: 31` and `Text: ...` (the labels are `Decisión:`, `Líneas:` and `Texto:` in a Spanish change; see the example in the skill `sentinel-project-brief`). The file of the example is `tests/fixtures/inc9b/change_consolidation_en.md`:

```markdown
### BR-02
- Decision: GAP-DIS-23156935
- Lines: 31
- Text: A registration with an estimated yearly amount above 1,000,000 requires approval by the Purchasing head.
```

```text
/extract ALTA_PROV --change CHG-001 --consolidate input/consolidation.md
/extract ALTA_PROV --change CHG-001 --confirm-replacement BR-02
/extract ALTA_PROV --change CHG-001 --keep-text BR-02 --gap GAP-DIS-23156935 --reason "the decision only affects the prototype"
/export ALTA_PROV --artifact brief --change CHG-001 --final
```

The third line shows the syntax to keep the request text (the example confirmed the replacement instead). The first command answers `"recorded": ["BR-02", "Decision 1", "Decision 3"]` and `/next` becomes `consolidate_confirm` ("3 replacement(s) of CHG-001 wait for confirmation, one by one"). Each `--confirm-replacement` confirms one. In the final brief, `Decision 1` and `BR-02` read 1,000,000, and these lines are in it:

```text
### 6.2 Out of Scope
- [preserved] proceso — Low-amount registration (`GAP-SCOPE`) ...
- Not included: BR-06 — Foreign suppliers are out of this change. ...
- Not included: SEC-out-of-scope — Migrating the historical paper registrations is out of this change. ...
## A.decisions Decision log
| GAP-DIS-23156935 | 2.2 | The design governs: the approval threshold is 1,000,000 and the request is corrected in the extraction. | A | Head of Purchasing |
```

## 3. Specs and PRD of the change

**Tell the assistant:** "Give me the change specs an AI can build from."

**You'll see:** `/specs --change CHG-001` writes `03_specs/CHG-001/specs.md`: one section per functionality (the surface of the border the requirements act on), each with eight blocks (objective, as-is, to-be, interfaces it touches, no regression, decisions that affect it, assumptions and open items, order and dependencies). Every block quotes what is registered, with the line it comes from, and says `sin dato registrado` when there is nothing: it never invents. The same command writes the PRD of the change, `03_specs/CHG-001/prd.md`, in the format of the project PRD, built from the consolidated final text.

```text
/specs ALTA_PROV --change CHG-001
```

```json
{
  "change_id": "CHG-001",
  "path": "03_specs/CHG-001/specs.md",
  "units": ["SPEC-U-001", "SPEC-U-002", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006", "SPEC-U-007"],
  "functionalities": ["FUN-01", "FUN-02", "FUN-03", "FUN-04"],
  "preserved": ["REQ-EARS-003", "REQ-EARS-008"],
  "...": "..."
}
```

(Abridged: the output goes on with the report and the path of the PRD, `03_specs/CHG-001/prd.md`.) The four functionalities of the example are `FUN-01 Approval history`, `FUN-02 Approval inbox`, `FUN-03 Approval by amount` and `FUN-04 Suppliers table`; the two `preserved` rows are the `UNCHANGED` ones.

If the final brief is missing or stale, the command says the PRD is pending and tells you to export first. When the final brief changes, the PRD and the specs are out of date and `/next --change` asks for them again. Specs or backlog from a version before 0.32 are read as `old`, and `/next --change` asks to generate them again.

**Without `--change`, `/specs` does not write the project's PRD and specs in a workspace that only has changes**: it is refused (exit 4) and names the command to use.

```text
$ python -m sentinel /specs ALTA_PROV
sentinel error: ALTA_PROV only has changes: there is no project 02_requirements/requirements.md for /specs
next step: /specs ALTA_PROV --change CHG-001 (skill: sentinel-specs)
[exit 4]
```

`/backlog`, `/brief` and `/quality` answer the same way. `/maturity` too: it measures a project brief that does not exist (see the change's readiness with `/next --change`).

## 4. Stories of the change

**Tell the assistant:** "Slice the change into stories."

**You'll see:** `/backlog --change CHG-001` cuts the stories by functionality under an epic of its own: the units of one functionality and one Delta become one story, a group of more than 5 units is split by SPIDR, and a new surface that stories use becomes an enabler that goes first. The change has its own plan, `04_backlog/CHG-001/SLICE-PLAN.md`. The preserved behavior comes as pass-to-pass criteria.

```text
/backlog ALTA_PROV --change CHG-001
```

```json
{
  "change_id": "CHG-001",
  "epic": "EPIC-CHG-001",
  "path": "04_backlog/EPIC-CHG-001.md",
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

**You'll see:** `/quality --change CHG-001` audits only the stories of the change, writes `05_quality/CHG-001/` (test cases and the readiness audit, in the change's language) and keeps the verdict in the change, so `/status --change CHG-001` shows it and the project's own `/quality` is untouched. `/next --change CHG-001` asks for it between the backlog and the validation; if you edit a story afterwards it asks again.

```text
/quality ALTA_PROV --change CHG-001
/next ALTA_PROV --change CHG-001
/validate ALTA_PROV --change CHG-001
```

```json
{
  "test_cases": ["TC-001", "TC-002", "TC-003", "TC-004", "TC-005"],
  "count": 5,
  "audit": ".../05_quality/CHG-001/backlog_readiness_audit.md",
  "verdict": "PARTIAL"
}
```

Then `/next --change CHG-001` answers `"key": "done"`, "Change up to date: request covered". `/validate --change CHG-001` checks the change against its border (each answer names its surfaces with `Surface`) and prints `"verdict": "VALID"` with four checks that pass: `unit_citations`, `preserved_pass_to_pass`, `rows_have_surfaces` and `stories_inside_border`.

In a workspace that only holds changes, "check the project quality" is refused and points to the same command with `--change`.

## 6. Refine the stories and compose the PRD

Two commands let the assistant improve the stories and the PRD of a change without touching the project. Both take a JSON file and check every citation word for word against the request, the brief and the questions of the change.

**Tell the assistant:** "Refine this change's stories." It reads the stories against the specs and proposes reslicing or missing stories, each with a citation. Then: "Compose the PRD of this change." It writes narrative blocks for the PRD, each with a citation.

```text
/refine-backlog ALTA_PROV --source input/refinement.json --change CHG-001
/compose ALTA_PROV --source input/composition.json --change CHG-001
```

```json
{
  "change_id": "CHG-001",
  "refinement_id": "CHG-006",
  "accepted": ["BREF-001"],
  "unchanged": [],
  "rejected": [],
  "report": ".../04_backlog/CHG-001/refinements/refinement_report.md",
  "backlog": ".../04_backlog/EPIC-CHG-001.md"
}
```

```json
{
  "change_id": "CHG-001",
  "composition_id": "PRD-001",
  "accepted": ["COMP-001"],
  "rejected": [],
  "report": ".../03_specs/CHG-001/compositions/composition_report.md",
  "prd": ".../03_specs/CHG-001/prd.md"
}
```

The refinement is recorded in the epic and in the story (`## Agent Backlog Refinements`); the story text itself does not move. The composition is kept in `compositions/accepted_blocks.json` and `/specs --change` keeps it when it regenerates the PRD. A refinement makes the quality audit old: `/next --change` asks for `/quality --change` again. Nothing of the project moves. The files of the example are `tests/fixtures/inc9b/change_refinement_en.json` and `tests/fixtures/inc9b/change_composition_en.json`.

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
/assume ALTA_PROV --change CHG-001 --source input/assumptions.json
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
| The brief as a page | `/view ALTA_PROV --artifact brief --change CHG-001` | `08_context_packs/views/CHG-001-brief.html` |
| The questions as a page | `/view ... --artifact gaps --change CHG-001` | `08_context_packs/views/CHG-001-gaps.html` |
| The border explained, surface by surface | `/view ... --artifact borde --change CHG-001` | `08_context_packs/views/CHG-001-borde.html` |
| The decisions by domain | `/view ... --artifact decisiones --change CHG-001` | `08_context_packs/views/CHG-001-decisiones.html` |
| The diagrams of the change | `/view ... --artifact diagrams --change CHG-001` | `08_context_packs/views/CHG-001-diagrams.html` |
| The brief to send | `/export ALTA_PROV --artifact brief --change CHG-001 --final` | `08_context_packs/exports/CHG-001-project-brief.md` |
| The border and the decisions to send | `/export ... --artifact borde --change CHG-001`, `--artifact decisiones` | `08_context_packs/exports/CHG-001-borde.md`, `CHG-001-decisiones.md` |
| The questions to send | `/export ... --artifact gaps --change CHG-001` (`--format interview` or `faq`) | `08_context_packs/exports/` |
| Specs, PRD, stories, test cases | open the files | `03_specs/CHG-001/`, `04_backlog/`, `05_quality/CHG-001/` |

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

`/status ALTA_PROV` without `--change` in that workspace says `READY_WITH_WARNINGS` with the warning "Development certainty: NOT_READY_OPEN_UNCERTAINTY.". A change that is done adds no warning about a missing project backlog: the verdict does not ask for one. Read-only commands (`/status`, `/next`, `/view`) do not rewrite the files of the change: they only append to `.sentinel/command_log.jsonl` and `command_protocol_log.md`, and update `last_command`.

## If something goes wrong

- **`/export --final` is refused.** The verdict is `NOT_READY`: class or answer each open question (the message names the command).
- **`/next --change` says `consolidate` or `consolidate_confirm`.** An element is pending to consolidate or to confirm; use the commands of step 2. `/next` always names the step in progress (`crosses`, `cross_new_surfaces`, `extract_inventory`, ...), and `/status --change CHG-001` shows the cross-reads and the coverage.
- **`/specs`, `/backlog`, `/quality`, `/brief` or `/maturity` is refused in a workspace with only changes.** Add `--change CHG-001`. `/maturity` has no change form: use `/next --change`.
- **The stories are `Stale`.** A modified or removed requirement affected stories of the project; the answer says which (`Affects`). Those become `Stale`, or get a change request when they are already implemented.
- **The change looks too big.** `/next` and `/status` also warn when the border looks too big for a change (several processes, new roles, a contract third parties use): the warning never blocks, you decide whether to split the change ([Big changes in releases](09-big-changes-in-releases.md)) or to keep it as one.
- **Anything else.** [When something went wrong](13-when-something-went-wrong.md).

## Next

- [Big changes in releases](09-big-changes-in-releases.md)
- [Flow and step matrix](15-flow-step-matrix.md)
- [What each step produces](14-what-each-step-produces.md)

---

**Next:** [Big changes in releases](09-big-changes-in-releases.md) · [Guide index](00-user-guide.md)
