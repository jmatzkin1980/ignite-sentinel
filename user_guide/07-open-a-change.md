# Open a change

## When to use this page

Use it when the request is a **change or a new feature on a system that is already running**, and you want it matured on its own, with its own questions, without touching the project's artifacts. This page takes one change from nothing to a confirmed extraction. [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md) takes it from there to the final brief, the specs and the stories.

A note that only updates what you are already maturing (a meeting, an email) is not a change: use [Something changed after a meeting or an email](10-new-source-midway.md#something-changed-after-a-meeting-or-an-email). A change that is too big for one delivery is cut into releases on [Big changes in releases](09-big-changes-in-releases.md).

The example is **ALTA_PROV**, the made-up supplier registration system of the Purchasing area. It is already in production. The head of Purchasing asks that registrations above an amount be approved inside the system and not on paper. The request is `../compras/change-request.md` and the change is `CHG-001`. The workspace holds only the change: there is no project brief. A change has no PRD of its own at this stage; it gets a brief, specs and stories later.

**Where the change lives.** A change is one folder, `4_changes/CHG-001/`, inside the project (`workspaces/_own/projects/ALTA_PROV/`). It has the same three doors as the project: `1_sources/<kind>/` for the documents that belong only to this change (its request in `request/`, its new design in `design/`, the answers you give it in `answers/`), `2_work/` for what you review and answer (its questions, cross-reads, extraction, consolidation), and `3_deliverables/` for what you deliver (its brief, sealed final brief, specs, PRD, tests and exports). Its JSON state is under `.sentinel/state/changes/CHG-001/`. A file you drop in `4_changes/CHG-001/1_sources/request/` is the change's request (role `pedido`) and one in `4_changes/CHG-001/1_sources/design/` is its new design (role `diseno_nuevo`); no other kind folder gives a role. A document of the whole project, such as the as-is architecture document in `1_sources/technology/`, is not copied into the change: you give it a role for this change (step 3). The stories and the epic of a change also live there, in `3_deliverables/backlog/`, while the change is open; `/change --close` moves them into the project backlog (see [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md)).

If your project started without Sentinel, or you hold a request, minutes and a backlog nobody loaded, start on [Door 2 of the first project](03-first-project.md#if-the-project-was-already-started) and come back here when one piece of it is a change.

<!-- Diagram source: user_guide/images/journey-change.mmd (re-render with tools/render_doc_diagrams.py) -->
![The way of a change: open it, load what exists, answer, cross-read, extract, consolidate, then final brief, specs and stories; a new version of the request sends you back to the cross-reads.](images/journey-change.svg)

## Ask it like this

| You say | Section |
|---|---|
| "This is a change on something that already exists. Open it for ALTA_PROV: ../compras/change-request.md." | [Open the change](#1-open-the-change) |
| "Process the answers in ../compras/scope.md for change CHG-001 of ALTA_PROV." | [Answer the scope with a border](#2-answer-the-scope-with-a-border) |
| "Here is the architecture document of the current system. It is the baseline of CHG-001." | [Load what the system already says](#3-load-what-the-system-already-says) |
| "Compare the request of CHG-001 with the existing system." | [Cross-read the request](#5-cross-read-the-request) |
| "Cross the request with the prototype." / "Check whether the request contradicts itself." | [Cross-read the request](#5-cross-read-the-request) |
| "Check whether the lenses of CHG-001 agree." | [Do the lenses agree?](#do-the-lenses-agree) |
| "The client sent a new version of the request for CHG-001." | [A new source arrives halfway](#a-new-source-arrives-halfway) |
| "Challenge the change CHG-001: what is nobody asking?" | [Challenge the change](#challenge-the-change) |
| "Go through everything the request of CHG-001 says and propose what each element becomes." | [Extract the request element by element](#6-extract-the-request-element-by-element) |
| "The code of the current system is in ../suppliers-api. Harvest it." | [When the code is on your machine](#when-the-code-is-on-your-machine) |

## What goes in and what comes out

| You give | Sentinel writes (under `workspaces/_own/projects/ALTA_PROV/`) |
|---|---|
| The request, with `/ingest --change` | `4_changes/CHG-001/1_sources/request/change-request.md` (source `F-01`, copied once from `../compras/`), `4_changes/CHG-001/2_work/gaps.md` |
| The answers about the scope | `4_changes/CHG-001/1_sources/answers/scope.md` and a resolution report in `2_work/answer_reports/` |
| The documents of the current system, with a role | `1_sources/technology/` of the project (baseline, shared by every change), `4_changes/CHG-001/1_sources/design/` (design of the change), `2_work/harvest/` (harvest, a Sentinel reading) |
| The cross-reads | `4_changes/CHG-001/2_work/crosses/` (your claims files) and `crosses.md`, `.sentinel/state/changes/CHG-001/crosses/` (`diseno.json`, `contradicciones.json`), and `4_changes/CHG-001/2_work/coherence/view.md` |
| The extraction | `4_changes/CHG-001/2_work/extraction/` (`proposals_template.md`, `reading_plan.md`, `review.md`) and `.sentinel/state/changes/CHG-001/extraction/` (`inventory.json`, `proposals.json`, `submitted/`, `verify/`) |

Every file Sentinel writes is changed only by Sentinel: you never edit it. The kind folders of `1_sources/` (the project's and the change's) also receive what `/sync` brings in; [What each step produces](14-what-each-step-produces.md) lists every folder.

## 1. Open the change

**Tell the assistant:** "This is a change on something that already exists. Open it for ALTA_PROV: ../compras/change-request.md."

**You'll see:** A change, `CHG-001`, with a short scope round: the objective, the scope, and what the product does today against what it should do. Nothing else yet.

**What it means:** The change matures apart from the project. It gets a short round first; the longer review questions come later, once you know what the change touches. In this example the users question is not asked, because the request names its users.

If the workspace does not exist yet, the first command is `/init`. Without it:

```text
/init ALTA_PROV
/ingest ALTA_PROV --source ../compras/change-request.md --change
```

```text
$ python -m sentinel /ingest ALTA_PROV --source ../compras/change-request.md --change
sentinel error: Workspace not found: ALTA_PROV. Run /init ALTA_PROV first.
next step: Run /init ALTA_PROV first. (skill: sentinel-discovery)
[exit 4]
```

After `/init`, the same `/ingest` prints (abridged):

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "gaps_path": ".../workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/2_work/gaps.md",
  "gap_counts": { "open": 3, "closed": 0, "blocking_open": 2, "total": 3 },
  "round": "scope",
  "next_step": {
    "key": "scope",
    "title": "Close the change border",
    "text": "Answer GAP-SCOPE with the change border (one line per surface: zone | type | name) and run /resolve-gaps.",
    "command": "/resolve-gaps ALTA_PROV --source PATH --change CHG-001"
  }
}
```

The three questions are `GAP-OBJECTIVE`, `GAP-SCOPE` and `GAP-PRODUCT-ASIS-TOBE`. To get the change's questions again, ask: "Regenerate the questions of CHG-001." It rewrites the file and prints the counts (`/gaps ALTA_PROV --change CHG-001`). `--top` does not combine with `--change`.

In a workspace that only has changes, a command written without `--change` is refused (exit 4) and names the form that takes `--change`. The answers are on [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md#3-specs-and-prd-of-the-change) and [what you can look at and send](08-consolidate-and-deliver-a-change.md#what-you-can-look-at-and-send).

## 2. Answer the scope with a border

**Tell the assistant:** "Process the answers in ../compras/scope.md for change CHG-001 of ALTA_PROV."

**You'll see:** The scope question closed, the border confirmed with its surfaces, and a new round of review questions opened for the change, scoped to the border.

**What it means:** The answer to the scope question lists every surface the change touches, one per line: the zone, the type of surface and its name. Zones say how much of the system the change reaches: `nuevo` is built, `adyacente` is touched, `preservado` must keep working as it does. The types are `pantalla`, `proceso`, `endpoint`, `dato`, `rol`, `integracion` and `regla`. In an English file write them in English: the block is `Border:`, the zones are `new`, `adjacent` and `preserved`, and the types are `screen`, `process`, `endpoint`, `data`, `role`, `integration` and `rule`. The Spanish words and the label `Borde:` keep working in any file, so a border you already wrote does not change. The question itself teaches the same words: in an English change, the `gaps.md` that `/ingest --change` writes shows the example in English (a real excerpt), and a Spanish change keeps `Borde:` with `nuevo`, `adyacente` and `preservado`:

```text
Zones: new, adjacent, preserved. Types: screen, process, endpoint, data, role, integration, rule.
    - Border:
      - new | screen | "Save draft" button in the supplier registration
      - adjacent | endpoint | Current submission of the supplier registration
      - preserved | process | Full submission of the registration
```

```markdown
### GAP-SCOPE
- Answer: Supplier registration in the Purchasing backoffice, with approval by amount.
- Border:
  - new | screen | Approval inbox
  - new | rule | Approval by amount
  - adjacent | endpoint | Supplier registration
  - adjacent | data | Suppliers table
  - preserved | process | Low-amount registration
  - preserved | rule | Tax ID check
- Owner / source: Head of Purchasing
- Evidence or reference: Purchasing workshop notes, 2026-11-18
- Decision status: confirmed
```

```text
/resolve-gaps ALTA_PROV --source ../compras/scope.md --change CHG-001
```

Printed (abridged):

```json
{
  "change_id": "CHG-001",
  "round": "lenses",
  "border": [
    { "zone": "nuevo", "type": "pantalla", "name": "Approval inbox", "cite": "4_changes/CHG-001/1_sources/answers/scope.md#GAP-SCOPE" },
    ...
  ],
  "closed": ["GAP-SCOPE"],
  "open": ["GAP-OBJECTIVE", "GAP-PRODUCT-ASIS-TOBE"],
  "gap_counts": { "open": 15, "closed": 1, "blocking_open": 1, "total": 16 }
}
```

The border is stored with the Spanish words (`nuevo`, `pantalla`) whichever language you wrote it in. Because the border has a screen, the new round includes the design and frontend questions. A border with no screen (only a process and a data table, say) opens none of them. Each border line cites the answer it came from.

One line that does not follow the format rejects the whole file and nothing is written. If the block is missing the answer is this (the message follows the language of the workspace):

```text
$ python -m sentinel /resolve-gaps ALTA_PROV --source ../compras/scope-no-border.md --change CHG-001
sentinel error: The answer to GAP-SCOPE has no `Border:` block (one `zone | type | name` line per surface; zones: new, adjacent, preserved; types: screen, process, endpoint, data, role, integration, rule).
next step: Add `- Border:` under the GAP-SCOPE answer and run /resolve-gaps again.
[exit 3]
```

A line can carry a fourth field, a short alias (`nuevo | pantalla | Approval inbox | inbox`), to repeat in `Surface` instead of the long name; Sentinel always stores the name.

Keep answering as in [the first rounds of a project](04-from-request-to-brief.md): when a question offers lettered options, the answer names its choice in an `Option:` line (`Opción:` in a Spanish file); an answer that names several options without that line does not close. The person in `Owner / source` decides. If someone else wrote the text, add `Drafted by:` (`Redactado por:`), and the report shows who decided and who drafted. If the request itself cites an earlier version of itself, the question about which version governs offers it as option (D) or does not open. The same example as a full walkthrough, with more variants, is [Scenario 11](12-scenarios-change.md#scenario-11-a-change-on-something-that-already-exists).

## 3. Load what the system already says

**Tell the assistant:** "Here is the architecture document of the current system: ../compras/sad.md. It is the baseline of CHG-001 for ALTA_PROV." Say the same for the operations manual.

Other roles you can name: "this is the prototype of the new design" (`diseno_nuevo`), "this is the brief of the previous release" (`plan_previo`).

**You'll see:** The document registered as a source with its role and its `F-NN`. If the request cites another version of it (by name or content), a blocking question opens asking which version governs.

**What it means:** A file from outside (here `../compras/sad.md`) is copied once into the project's `1_sources/technology/` (the default kind of the baseline role) and registered there; it is project context, so it stays out of the change folder and another change can use it too. If the document is already in `1_sources/technology/` (you dropped it there, or a bare `/sync ALTA_PROV` registered it), it is not copied: `/sources ALTA_PROV --load 1_sources/technology/sad.md --role linea_de_base --change CHG-001` records the role in place. A file in `1_sources/` without that role never closes a question: only a document registered as the baseline can close a question by pointing at it (`Closure reason: by_baseline`). `/next --change` asks for the baseline before the lenses.

```text
/sources ALTA_PROV --load ../compras/sad.md --role linea_de_base --change CHG-001
/sources ALTA_PROV --load ../compras/manual.md --role linea_de_base --change CHG-001
```

```json
{
  "source_id": "F-03",
  "role": "linea_de_base",
  "path": "workspaces/_own/projects/ALTA_PROV/1_sources/technology/sad.md",
  "change_id": "CHG-001",
  "reused": false,
  "validity": "current",
  "message": "F-03 registered as linea_de_base, in CHG-001: `workspaces/_own/projects/ALTA_PROV/1_sources/technology/sad.md`"
}
```

The same content loaded twice reuses its `F-NN`, within one scope: the project (where the baseline lives, even when it is loaded with `--change`) or the folder of one change. The same text as the project's request ingested as a change's request is a row of its own, with its own role. The manual becomes `F-04`.

**Close questions with the baseline.** Some review questions are answered by the documents of the system already in production. The assistant shows each quote before processing, and the answer cites the exact sentence:

```markdown
### GAP-GOVERNANCE-CONSTRAINTS
- Answer: What the baseline of the Purchasing backoffice says applies to this change without changes.
- Owner / source: Architecture and Purchasing head
- Evidence or reference: `1_sources/technology/sad.md` "supplier data is kept for seven years"
- Decision status: confirmed
- Closure reason: by_baseline
```

```text
/resolve-gaps ALTA_PROV --source ../compras/baseline-answers.md --change CHG-001
```

In the example, six questions close (quality, technology deep dive, governance constraints, glossary, delivery readiness and rollout environments); `gap_counts` goes to `open 9, closed 7, blocking_open 1, total 16`. The one blocking question left is the objective, which no document answers.

A question closes by the baseline only inside a change, only when you confirmed the answer, only when the cited file is a current source registered as the baseline, and only when the quote is a literal piece of that file, at least 20 characters long. A file in `1_sources/` that was never given the baseline role, the harvest (it is Sentinel's reading, not a source), a prior plan, the design of what is new, or the note of the change itself is rejected, and the message says which and how to register it. If the quote is not found the question stays answered but open, with a message saying why. Copy the sentence; do not paraphrase it. When the assistant is not sure a document really answers a question, it should ask you instead of closing it.

**If nothing is built yet,** tell the assistant to waive the baseline and give the reason:

```text
/sources ALTA_PROV --change CHG-001 --no-baseline --reason "nothing is built yet"
```

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "baseline_waived": {
    "reason": "nothing is built yet",
    "at": "2026-11-28T20:36:36+00:00"
  }
}
```

`/next --change` then goes on to the blocking questions (`lenses`) instead of asking for a baseline.

## 4. Answer the rest

**Tell the assistant:** "Process the answers in ../compras/answers.md for change CHG-001 of ALTA_PROV."

**You'll see:** The objective and the as-is to to-be questions closed (`closed 9, open 7, blocking_open 0`).

**What it means:** Keep going as in [the first rounds](04-from-request-to-brief.md): regenerate the change's questions, send them, process the answers with the same `--change CHG-001`.

```text
/resolve-gaps ALTA_PROV --source ../compras/answers.md --change CHG-001
/gaps ALTA_PROV --change CHG-001
```

Nothing is blocking now, but `/next --change` does not go on to the extraction yet: it asks for the cross-reads.

**An answer given again with fewer rules is no longer replaced in silence.** If you answer a rule question of the change a second time and the new answer has fewer rules than the earlier one (or only prose, with no rule at all), Sentinel adds the new rows, keeps the earlier ones active and opens a question `GAP-COV-...`. It does not block. Answer it with `Option: A` (the new answer replaces what it covers; the rest stays in force) or `Option: B` (it complements: nothing is replaced). Only an input that declares `Delta: REMOVED` and names the earlier rule (its id, or a quote of its text of at least 20 characters) retires it without asking; a `Delta: REMOVED` row that names no earlier rule asks like any other difference (since 0.52.0). Real output, after answering `GAP-ACCEPTANCE` again with one rule where the first answer had two:

```text
/resolve-gaps ALTA_PROV --source ../compras/acc.md --change CHG-001
  "coverage_questions": ["GAP-COV-A78EC2B6"],
  "superseded_rows": [],
  "ears_rows": ["REQ-EARS-003"]
```

The question in `4_changes/CHG-001/2_work/gaps.md` (medium, origin `coverage`):

- description: GAP-ACCEPTANCE was answered again with 1 rule(s) (REQ-EARS-003) and the rules in force are 2 (REQ-EARS-001, REQ-EARS-002). The new one repeats or adjusts: REQ-EARS-001 -> REQ-EARS-003. It does not cover: REQ-EARS-002. Until you answer, nothing earlier is marked replaced.
- question: Does the new answer replace or complement the earlier one? Options: (A) it replaces what it covers (REQ-EARS-001 -> REQ-EARS-003) and what it does not cover stays in force (REQ-EARS-002); (B) it complements: the new rules are added and nothing is replaced.

`/next ALTA_PROV --change CHG-001` asks for it once the blocking lens questions are closed (key `coverage_question`; it never hides `scope`, `baseline` or `lenses`):

> Answer the coverage question: A new answer revises rules already in force. Say whether it replaces or complements them (GAP-COV-A78EC2B6): write `Option: A` (replaces what it covers) or `Option: B` (complements) under that gap in an answers file and run /resolve-gaps --change CHG-001. Until then nothing earlier is marked replaced.

After `Option: A` the active rows are `REQ-EARS-002` and `REQ-EARS-003`, and `REQ-EARS-001` moves to "Superseded requirements". After `Option: B` all three stay active. You can flip the answer later (A then B, or B then A): the second letter undoes what the first did.

## 5. Cross-read the request

The change is crossed with three things: the system as it is built, the new design (if there is a prototype) and the request itself. `/next --change` asks for all of them before it inventories the request.

**Tell the assistant:** "Compare the request of CHG-001 with the existing system" (it reads the baseline and, if you have it, the code), "cross the request with the prototype" and "check whether the request contradicts itself."

**You'll see:** For each cross-read, a count per tag. Every divergence and contradiction opens a blocking question; the other two flag their element for the extraction.

| Tag (English change / Spanish change) | Meaning | What it opens |
|---|---|---|
| `BACKED` / `RESPALDADO` | The design backs it | nothing |
| `NOT IN DESIGN` / `SIN RESPALDO EN DISEÑO` | The request asks for it and the design does not show it | a non-blocking question; flags the element |
| `ONLY IN DESIGN` / `SOLO EN DISEÑO` | The design shows it and the request does not mention it | a non-blocking question; flags the element |
| `DIVERGENCE` / `DIVERGENCIA` | Request and design say different things | a blocking question |
| `CONTRADICTION` / `CONTRADICCIÓN` | The request says two different things | a blocking question |
| `NOTHING FOUND` / `SIN HALLAZGOS` | You read it and found nothing | nothing |

**What it means:** Every finding quotes the request and the design word for word, and Sentinel checks each quote against the document. The cross-read goes stale if you load a new request or prototype afterwards.

### The existing system: the harvest

The cross-read with the built system is the harvest. If you registered a baseline, `/next --change` requires it: the step `crosses` names `/harvest ALTA_PROV --source FILE --change CHG-001` as a missing cross-read. It is skipped only with `/cross ... --kind linea_de_base --skip --reason "..."`.

The harvest can list documents next to repositories. Its file starts with `## B0 Inventory` and a line `- doc: sad — 1_sources/technology/sad.md`; each claim cites `[FACT sad:sad.md]`. The blocks are described under [When the code is on your machine](#when-the-code-is-on-your-machine). On a workspace that only has changes the harvest needs the change: without `--change` it refuses and names the one to use.

```text
/harvest ALTA_PROV --source ../compras/harvest.md --change CHG-001
```

```text
$ python -m sentinel /harvest ALTA_PROV --source ../compras/harvest.md
sentinel error: ALTA_PROV only has changes: the harvest gaps need a change
next step: /harvest ALTA_PROV --source ..\compras\harvest.md --change CHG-001 (skill: sentinel-brownfield-harvest)
[exit 4]
```

```json
{
  "source_id": "F-07",
  "docs": ["sad"],
  "coverage": { "fact": 1, "inferred": 0, "not_found": 2, "out_of_code": 0, "divergence": 0 },
  "blocks_delivered": ["B1"],
  "gaps_opened": [],
  "change_id": "CHG-001"
}
```

Inside a change, a divergence between the documents and what is built opens a question in the change's language with a third way out: "Which governs: what is built, what the request says, or does it have to be built or fixed in this change?". The two `NOT FOUND` lines come back as candidate new surfaces (see below). A harvest of the project keeps the shorter question.

A document the harvest cites from `1_sources` must be loaded first. Otherwise the whole file is rejected and the message says how to load it:

```text
$ python -m sentinel /harvest ALTA_PROV --source ../compras/harvest-outside.md --change CHG-001
sentinel error: Harvest rejected:
- document 'other-manual' (1_sources/technology/architecture-old.md) is not in the workspace
Load it with /sources ALTA_PROV --load PATH --role linea_de_base --change CHG-001 and run /harvest again.
next step: /sources ALTA_PROV --load PATH --role linea_de_base --change CHG-001 (skill: sentinel-sync)
[exit 3]
```

### The new design and the request itself

Load the prototype with its role (it belongs only to this change, so it lands in `4_changes/CHG-001/1_sources/design/`; a file you drop there yourself gets the role `diseno_nuevo` on its own), then record the cross-read in a claims file. You find the `F-NN` of each source under `sources` in `/status ALTA_PROV --change CHG-001`:

```text
/sources ALTA_PROV --load ../compras/prototype.html --role diseno_nuevo --change CHG-001
```

```json
"sources": { "by_role": { "pedido": ["F-01"], "linea_de_base": ["F-03", "F-04"], "diseno_nuevo": ["F-08"] } }
```

**Tell the assistant:** "Cross the request with the prototype." It writes one claim per finding: `- [TAG] sentence`, followed by indented lines `Request: F-NN "quote"` and `Design: F-NN "quote"` (the labels `Pedido:` and `Diseño:` also work). Save it as `../compras/cross-design.md`:

```markdown
# Cross-read: request vs new design, CHG-001

- [BACKED] The Purchasing head's inbox is in the prototype.
  - Request: F-01 "I want to see pending registrations in an inbox so that I can approve or reject them"
  - Design: F-08 "Approval inbox"
- [NOT IN DESIGN] The history the auditor looks up has no screen in the prototype.
  - Request: F-01 "I want to see who approved each registration and when"
- [ONLY IN DESIGN] The prototype lets the head delegate approvals and the request does not mention it.
  - Design: F-08 "Delegate approvals"
- [DIVERGENCE] The request sets the threshold at 5,000,000 and the prototype shows 1,000,000.
  - Request: F-01 "above 5,000,000 requires approval by the Purchasing head"
  - Design: F-08 "Approval threshold: 1,000,000"
```

(The full file, with one more claim, is `tests/fixtures/inc9b/change_cross_design_en.md`; there `F-REQ` and `F-DES` stand for `F-01` and `F-08`.)

```text
/cross ALTA_PROV --change CHG-001 --kind diseno --claims ../compras/cross-design.md
```

```json
{
  "kind": "diseno",
  "source_id": "F-09",
  "counts": { "respaldado": 2, "sin_respaldo": 1, "solo_en_diseno": 1, "divergencia": 1 },
  "gaps_opened": ["GAP-SRD-E040490D", "GAP-SED-9C72B2D6", "GAP-DIS-23156935"]
}
```

The three question prefixes tell you the origin: `GAP-SRD` (not in design), `GAP-SED` (only in design), `GAP-DIS` (divergence, blocking). The same for the request against itself, with `--kind contradicciones`:

```markdown
- [CONTRADICTION] BR-04 forbids the head from approving her own registrations and Decision 3 allows it when no other manager is available.
  - Request: F-01 "The Purchasing head cannot approve a registration she entered herself."
  - Request: F-01 "the Purchasing head can approve the registrations she entered herself"
```

```text
/cross ALTA_PROV --change CHG-001 --kind contradicciones --claims ../compras/cross-contradictions.md
```

It opens `GAP-CON-214484BC`, also blocking. `/next --change` now says "2 blocking gap(s) open". The claims file and its tags are also in the [`/cross`](16-command-reference.md#cross) entry.

**If there is no prototype, or you read it and found nothing,** say so: the cross-read is waived with a reason, or recorded as read with nothing found (one claim `- [NOTHING FOUND] what you read`, no quotes). Both also work when a cross-read went stale. A cross-read that is already done cannot be skipped.

```text
/cross ALTA_PROV --change CHG-001 --kind diseno --skip --reason "there is no prototype for this change"
```

### The answers to the cross-reads, and the new surfaces

Answer the blocking questions with a lettered option (`Option: A`) in a file (`tests/fixtures/inc9b/change_answers_crosses_en.md`), as in step 4:

```text
/resolve-gaps ALTA_PROV --source ../compras/answers-crosses.md --change CHG-001
```

`/next --change` then asks what to do with the parts of the harvest that were not found in the built system: they are candidate new surfaces. Accept the ones the change has to build, decline the others with a reason:

```text
/cross ALTA_PROV --change CHG-001 --decline-new NEW-B2EECD --reason "it is already in the border as Approval inbox"
/cross ALTA_PROV --change CHG-001 --accept-new NEW-44DEE9 --type pantalla --name "Approval history"
```

```json
{
  "action": "accept_new",
  "candidate": "NEW-44DEE9",
  "surface": { "zone": "nuevo", "type": "pantalla", "name": "Approval history", "cite": "harvest F-07:9 (NEW-44DEE9)", "origin": "cross" }
}
```

The accepted surface joins the border, so the extraction can cite it. The prototype's "Delegate approvals" (`GAP-SED-9C72B2D6`) can be accepted the same way, with the id of its question, or answered. The step `cross_new_surfaces` is gone from `/next` when every candidate is decided.

**Already decided.** If a question the cross-read opens is one you already decided in this change, Sentinel does not ask it twice: it is born `PRE_DECIDED`, with your earlier answer loaded and its source named, and it does not block. In the example, a second reading of the same contradiction cites the same two statements with fewer words (`tests/fixtures/inc9b/change_cross_contradictions_again_en.md`, saved as `../compras/cross-contradictions-again.md`):

```markdown
- [CONTRADICTION] The request lets the Purchasing head approve what she entered herself in Decision 3 and forbids it in BR-04.
  - Request: F-01 "cannot approve a registration she entered herself"
  - Request: F-01 "can approve the registrations she entered herself"
```

```text
/cross ALTA_PROV --change CHG-001 --kind contradicciones --claims ../compras/cross-contradictions-again.md
```

It opens `GAP-CON-5F5AE080` and the result lists it under `pre_decided`:

```json
{
  "gaps_opened": ["GAP-CON-5F5AE080"],
  "dropped_gaps": ["GAP-CON-214484BC"],
  "pre_decided": ["GAP-CON-5F5AE080"]
}
```

A question is identified by the words it quotes. A second reading that quotes exactly the same words gives the same question and nothing new opens (`gaps_opened` is empty).

To confirm it, tell the assistant "Yes, the earlier answer holds for GAP-CON-5F5AE080"; to change it, answer it again; to refuse the earlier answer, answer it as pending.

```text
/gaps ALTA_PROV --change CHG-001 --id GAP-CON-5F5AE080 --accept-prior
```

```json
{
  "action": "accept_prior",
  "gap_id": "GAP-CON-5F5AE080",
  "prior": "GAP-CON-214484BC",
  "match": "linked",
  "basis": "element",
  "option": "A",
  "message": "CHG-001: GAP-CON-5F5AE080 closed with what GAP-CON-214484BC decided"
}
```

**The letter follows the statement.** A letter means "the first quote" or "the second quote" of the question it is in. `--accept-prior` carries your earlier choice to the statement it chose: if the second reading quotes the same statements in the other order, the letter changes with them (an earlier `Option: A` on the first quote becomes `B` when that statement is now the second quote), so the closed question never shows an answer text next to a letter that says the opposite. If the letter cannot be pointed at a quote of the new question, `--accept-prior` refuses and its next step is `/resolve-gaps`: answer the new question in your answers file with the letter you mean.

A suggestion that only looks like an earlier answer, or something the request already asked Design for (`PD-nn`), is shown on the question but never confirmed for you: `--accept-prior` refuses it and you answer it in the file. A question counts as already decided only when the earlier decision covers it (the same quoted statement or the same rule of the request); a critical one stays open. If you send the file back with that section untouched, it stays pending and Sentinel reminds you how to confirm it. If you later reopen or change the earlier decision, the questions that took it are updated: reopened ones go back to open, changed ones show the new answer marked as changed. If you answer such a question with an answer that differs from the EARS rules of the earlier decision (fewer, the same number reworded, more, or prose), the change asks "replace or complement?" instead of overriding it in silence; the same holds when the earlier decision is the project's or an earlier change's ([page 12](12-scenarios-change.md#variant-an-earlier-decision-is-answered-differently)).

**A question the knowledge base already answers.** A question of the change whose answer is a confirmed, cited piece of the knowledge base is left out of the client script and listed on the BA-only page `gaps-interview-ba.md` in the change's `3_deliverables/exports/`. It never closes by itself. If the answer holds, tell the assistant "the KB answer for GAP-X holds, accept it in my name": it runs `/gaps ALTA_PROV --change CHG-001 --accept-kb GAP-X --piece PIECE_ID --by "your name"`. Sentinel checks the piece again (still current, confirmed, cited with an `F-NN` quote, and one of that question's candidates) and closes the question with your name and the citation; otherwise it refuses and says why ([page 16](16-command-reference.md#gaps)).

### Do the lenses agree?

Once the three cross-reads and the new surfaces are decided, `/next --change` asks for one more reading before the extraction (`coherence`).

**Tell the assistant:** "Check whether the lenses of CHG-001 agree."

**You'll see:** A view of the change by lenses (scope, business, product, design, technical) that Sentinel writes at `4_changes/CHG-001/2_work/coherence/view.md`. The assistant reads it for conflicts and for missing counterparts (a screen with no endpoint, a rule with no step) and reports each with literal quotes. Each one opens a question. Deterministic checks run alongside; their warnings are leads, not questions.

**What it means:** If you read it and found nothing, or it does not apply, say so and give the reason: the step is recorded as read or waived. If the change moves afterwards, the reading goes stale and `/next --change` asks for it again. What moves it includes the request, the border, the cross-reads, a harvest (the harvest is shared by the whole workspace, so a harvest run for another change also does) and the language of the change. A waive (`--skip --reason`) clears the step on a change that was already finished before this reading existed.

```text
/self-review ALTA_PROV --crosses --change CHG-001
/self-review ALTA_PROV --crosses --change CHG-001 --source ../compras/coherence.json
/self-review ALTA_PROV --crosses --change CHG-001 --skip --reason "nothing to cross in this change"
```

The first line only builds the view and reports the checks (`"state": "missing"`). The file `../compras/coherence.json` holds `{"crosses": []}`, which records a reading that found nothing (`"state": "done"`, and `/next` moves to `extract_inventory`). One rejected cross rejects the whole file. A finding is written like this:

```json
{"crosses": [{"rule": "cross_d_design_technical", "kind": "missing",
  "a": {"place": "4.1", "quote": "pantalla — Approval inbox"}, "missing_in": "5.7",
  "finding": "The new inbox has no endpoint that lists the pending registrations.",
  "question": "Which endpoint feeds the approval inbox?"}]}
```

## A new source arrives halfway

The client sends version 2 of the request (or a new prototype, or the baseline you were missing) after some cross-reads are recorded.

**Tell the assistant:** "The client sent a new version of the request for CHG-001; it replaces the first one." The assistant loads it with the role it plays and asks you which version governs before it confirms: the newest never wins on its own. Then: "Cross only what the new request touched."

**You'll see:** A report, `4_changes/CHG-001/2_work/sync_report.md`, with the claims Sentinel carried (their quote is still literal in the new version, so their questions and answers stay as they were), the claims and elements to read again, and the exact command to record them. `/next --change CHG-001` asks for `crosses` with `--delta`; a design version always asks for it. If you did not confirm which version governs, `/next --change` names it once, with the command.

**What it means:** Nothing is crossed again from scratch. The delta replaces only the touched claims; a question you already answered stays answered unless its claim changed. A baseline loaded after the harvest asks for the harvest again.

```text
/sync ALTA_PROV --change CHG-001 --source ../compras/v2/change-request.md --role pedido --supersedes F-01
/cross ALTA_PROV --change CHG-001 --kind diseno --claims ../compras/cross-delta.md --delta
/cross ALTA_PROV --change CHG-001 --kind contradicciones --claims ../compras/cross-delta-contradictions.md --delta
/sources ALTA_PROV --id F-01 --superseded-by F-12
```

In the example, version 2 raises the threshold in `BR-02` and `Decision 1` to 3,000,000 and renames three headings. The report says (real `sync_report.md`):

```text
# Change sync CHG-001

New source: F-12 (version of F-01), role pedido

## Claims carried
- new design: 1, 2, 3
- internal contradictions: 1

## Claims to re-read
- new design 5: [DIVERGENCE] The request sets the threshold at 5,000,000 and the prototype shows 1,000,000.

## New, changed or removed elements
- New: SEC-to-be-process
- Changed: BR-02, Decision 1
- Removed: SEC-process

## Next commands
- `/cross ALTA_PROV --change CHG-001 --kind diseno --claims FILE --delta`
- `/cross ALTA_PROV --change CHG-001 --kind contradicciones --claims FILE --delta`
```

The delta of the design cross (`tests/fixtures/inc9b/change_cross_delta_en.md`) holds only the divergence claim, now quoting version 2. The result keeps `GAP-SRD-E040490D` and `GAP-SED-9C72B2D6`, drops `GAP-DIS-23156935` and opens `GAP-DIS-331914F2`. The contradiction cross is recorded as `[NOTHING FOUND]` for the touched elements. With `--role pedido` the new version is copied into `4_changes/CHG-001/1_sources/request/`. `/sync --change` without `--source` scans the change's own kind folders and the project's (`request/`, `technology/`, `product/`, `design/`) for files not yet registered; it skips those of another change, so confirm with the BA which change they belong to. Confirming with `/sources --superseded-by` runs the same report. [Something changed after a meeting or an email](10-new-source-midway.md) covers the project side.

## Challenge the change

Before the lenses close, you can ask what nobody is asking.

**Tell the assistant:** "Challenge the change CHG-001: what is nobody asking?" (or "scrutinize it by lens", "read it for meaning").

**You'll see:** The assistant writes its findings quoting only the change's own text (the request, your answers, the brief, the baseline and the design) and Sentinel checks each quote. The questions open in the change (`4_changes/CHG-001/2_work/gaps.md`), the report is `challenge_report.md` (or `scrutiny_report.md`, `agent_annotation_log.md`) next to it, and a blocking question makes `/next --change` ask for the lenses again. The project's own gaps do not move.

```text
/challenge ALTA_PROV --source ../compras/challenge.json --change CHG-001
/scrutinize ALTA_PROV --source ../compras/scrutiny.json --change CHG-001
/annotate ALTA_PROV --source ../compras/annotate.json --change CHG-001
```

The first one answers (abridged):

```json
{
  "challenge_id": "DISC-001",
  "challenge_report": ".../4_changes/CHG-001/2_work/challenge_report.md",
  "merged": ["GAP-APPROVER-ABSENCE"],
  "gap_counts": { "open": 10, "closed": 11, "blocking_open": 1, "total": 21, "challenge_origin": 1 },
  "change_id": "CHG-001"
}
```

The implementability probe and the anchors review do not go with `--change`.

## 6. Extract the request element by element

**Tell the assistant:** "Go through everything the request of CHG-001 says and propose what each element becomes."

**You'll see:** The list of rules, criteria, stories and decisions of the request with the lines of each, a reading plan in batches, a cited proposal for each (with the lines the assistant read) and the coverage (how many are confirmed out of the total).

**What it means:** Nothing is confirmed on your behalf. You confirm by section, and a section goes into the brief with the literal text of the request. What Sentinel flagged (a contradiction with the baseline, an element the design does not back) you confirm one by one; an element read only in part is not confirmed until the reading is completed (`/next` asks to complete the partial readings; in a Spanish change it prints that sentence in Spanish). The change is `done` only with the whole request covered.

```text
/extract ALTA_PROV --change CHG-001
```

```json
{
  "action": "inventory",
  "inventory_path": ".../.sentinel/state/changes/CHG-001/extraction/inventory.json",
  "worksheet_path": ".../4_changes/CHG-001/2_work/extraction/proposals_template.md",
  "total": 23,
  "by_kind": { "rule": 6, "criterion": 5, "story": 3, "decision": 3, "section": 6 },
  "reading_plan": { "batches": 1, "path": ".../4_changes/CHG-001/2_work/extraction/reading_plan.md" },
  "next_step": {
    "key": "extract_proposals",
    "title": "Propose the treatment of each element",
    "command": "/extract ALTA_PROV --change CHG-001 --proposals PATH"
  }
}
```

The extraction files of the change are in `4_changes/CHG-001/2_work/extraction/` (the ones you read) and `.sentinel/state/changes/CHG-001/extraction/` (the JSON), not in the project's `2_work/extraction/`. Sentinel finds the elements by their ids: `BR-01`, `AC-01`, `Story 1`, `Decision 1` in an English request, or `RN-`, `CA-`, `HU-`, `PD-` in a Spanish one, and by the headings (Rules, Acceptance criteria, Stories, Decisions). The rest are sections.

**The proposals.** The assistant fills a copy of `proposals_template.md` (keep the copy outside the workspace, for example `../compras/proposals.md`), one block per element: how it is treated, the lines it read, and a quote word for word.

| Treatment | Use it for | Fields |
|---|---|---|
| `requirement` | a rule or story that becomes a requirement | one sentence in EARS form per statement, with `Delta` (`ADDED`, `MODIFIED`, `REMOVED`, `UNCHANGED`) and `Surface` (one of the border); `Affects` when the project already has stories |
| `section` | text that goes into the brief as it is | `Section:` one of `objective`, `users`, `process`, `scope`, `preserved`, `rules`, `acceptance` |
| `discard` | an element the change leaves out | `Reason:` |

```markdown
### BR-02
- Treatment: requirement
- Lines: 31
- Quote: "A registration with an estimated yearly amount above 5,000,000 requires approval by the Purchasing head."
- Statement: When the estimated yearly amount of a registration is above 1,000,000, the system shall require approval by the Purchasing head.
  - Delta: ADDED
  - Surface: Approval by amount
```

**The statement carries the value that was decided.** The quote is the request word for word (`5,000,000`). The statement is the requirement that the specs, the PRD, the stories and the test cases will be built from, so it must say what the cross-reads decided: in the example the design governs the threshold, so the statement says `1,000,000`. Sentinel checks the quote against the request. If the statement kept `5,000,000`, the requirement, the PRD, the story and its test case would carry the amount you rejected, and `/validate --change` would say `INVALID` and name the files (the number is what it looks for: a statement that overrules a value without a number is not detected). The fix is to propose that element again with the right statement; `/next --change` leads you through it. Read each statement that touches a decided question before you confirm it. The same check comes again at the consolidation, in [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md#2-consolidate-the-brief).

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

The whole file is `tests/fixtures/inc9b/change_proposals_en.md`. Every preserved surface of the border must end with an `UNCHANGED` row (here `BR-01` covers the tax ID check and the preserved paragraph covers the low-amount registration).

```text
/extract ALTA_PROV --change CHG-001 --proposals ../compras/proposals.md
```

```json
{
  "action": "proposals",
  "recorded": ["SEC-objective", "SEC-users", "...", "SEC-out-of-scope"],
  "rejected": {},
  "flagged": ["Story 3"],
  "message": "CHG-001: 23 proposal(s) recorded, 0 rejected, 1 flagged, 0 unchanged (still confirmed), 0 without treatment"
}
```

`Story 3` is flagged because the design cross said the prototype has no screen for the history. If a proposal is wrong, it is rejected and nothing of it is recorded. When **every** proposal of a file is rejected, the command fails with exit 3, lists the reasons and gives the next step:

```text
$ python -m sentinel /extract ALTA_PROV --change CHG-001 --proposals ../compras/proposals-bad.md
sentinel error: CHG-001: no proposal was recorded, 1 rejected: SEC-objective: Section must be objective, users, process, scope, preserved, rules or acceptance
next step: Fix the file and run /extract ALTA_PROV --change CHG-001 --proposals FILE again.
[exit 3]
```

**Confirm.** Everything not flagged goes at once; what is flagged is confirmed one by one:

```text
/extract ALTA_PROV --change CHG-001 --confirm all
/extract ALTA_PROV --change CHG-001 --confirm-item "Story 3"
```

The first one confirms 22 and answers `"held": ["Story 3"]`. The second one confirms it (`REQ-EARS-009` is added). `/next --change` then says `brief`. To reject an element instead, use `--reject-item ID --reason TEXT`; to confirm one section only, `--confirm SECTION`; to confirm in your name what you delegated, see [Moving on without an answer](08-consolidate-and-deliver-a-change.md#moving-on-without-an-answer-delegating-and-reviewing).

**Check the work.** Ask "re-read a sample of what we confirmed": each element that differs goes back to proposed. The sample is asked when the request has more than 100 elements, and you can ask for it any time:

```text
/extract ALTA_PROV --change CHG-001 --verify --sample 10
/extract ALTA_PROV --change CHG-001 --verify-result verification.md
```

The first line writes `.sentinel/state/changes/CHG-001/extraction/verify/001-sample.md` with ten elements chosen by Sentinel; the second one records what the assistant found.

## When the code is on your machine

**When this happens.** The project extends, integrates with or replaces a system whose code you have on your machine (*brownfield*). This path is for a **project**; for a change, the harvest is a cross-read (see above). The workspace of this part is a project, `ALTA_PROV`, with `tests/fixtures/inc9b/request_alta_en.md` ingested.

**1. Say so.**

**Tell the assistant:** "This extends an existing system. Set the brief as an API project, brownfield extension."

**You'll see:** The brief settings confirmed.

**What it means:** Add "document what exists" if the brief should describe what is built rather than what will be built (`--validation-direction built`).

```text
/brief ALTA_PROV --profile API --genesis brownfield-extension
/brief ALTA_PROV --profile API --genesis brownfield-extension --validation-direction built
```

**2. Ask the assistant to read the code.**

**Tell the assistant:** "Harvest the supplier code at ../suppliers-api for ALTA_PROV, block by block, tagging every claim."

**You'll see:** A harvest in blocks B0 to B5; each line is tagged as a fact with its file, an inference, not found, out of code, or a divergence. (B6 to B8 are functional blocks read from documents: screens, flows, rules and roles.)

**What it means:** The code never leaves your machine. Skill: `sentinel-brownfield-harvest`. The file is `tests/fixtures/inc9b/harvest_project_alta_en.md`:

```markdown
## B0 Inventory
- repo: suppliers-api — services/suppliers

## B1 Architecture and components
- [FACT suppliers-api:src/app.py] The service is a Flask app with three blueprints: suppliers, documents and contacts.
- [INFERRED] Registrations are saved in one step, because the submit handler writes the supplier and its contacts together.

## B2 Data and integrations
- [NOT FOUND src/models/] There is no table for draft registrations.

## B5 Technology
- [FACT suppliers-api:requirements.txt] The service pins Flask 2.3 and SQLAlchemy 2.0.

## Topics the code cannot answer
- [OUT OF CODE owners] Who owns the tax authority integration.
- [DIVERGENCE suppliers-api:README.md] The README says registrations are approved by email; the code has no approval step.
```

**3. Load it.**

**Tell the assistant:** "Register the harvest: ../compras/harvest.md."

**You'll see:** The coverage per tag and the questions opened.

**What it means:** Facts feed the technology section of the brief. Topics outside the code become non-blocking domain questions. Each difference between a README and the code opens a high-severity question.

```text
/harvest ALTA_PROV --source ../compras/harvest.md
```

```json
{
  "source_id": "F-02",
  "repos": ["suppliers-api"],
  "coverage": { "fact": 2, "inferred": 1, "not_found": 1, "out_of_code": 1, "divergence": 1 },
  "blocks_delivered": ["B1", "B2", "B5"],
  "gaps_opened": ["GAP-HRV-AD7434EF", "GAP-HRV-B42867F4"]
}
```

**How you know it worked.** The brief shows the harvest coverage per tag. After `/brief` again, `3_deliverables/brief/project-brief.md` says:

```text
- Harvested repositories: `suppliers-api`
- Harvest coverage: facts 2 · inferred 1 · not found 1 · out of code 1 · divergences 1
```

and the inference is a line marked `(inferred)`. The two questions are listed in the brief's table of open questions: `GAP-HRV-AD7434EF` (low, the topic the code cannot answer) and `GAP-HRV-B42867F4` (high, the divergence).

**If something goes wrong.** The assistant rejects the harvest and lists each bad line, for example a fact without its file, or a repository not declared in the inventory block. One bad line rejects the whole file. You may deliver one block at a time: the first file needs the inventory block, and a block delivered again replaces that block only. A `doc:` that points into `1_sources` must be a document the workspace already has.

```text
$ python -m sentinel /harvest ALTA_PROV --source ../compras/harvest-bad.md
sentinel error: Harvest rejected:
- line 2: [fact] needs `repo:file` or `doc:file`
- B0 lists no repository or document (`- repo: name — path` or `- doc: name — path`)
[exit 3]
```

When a `doc:` points at a file the change has not loaded, the refusal says which files it does have, and the step to load the missing one (real output; the change has `change_baseline_sad_en.md` loaded as its baseline):

```text
$ python -m sentinel /harvest ALTA_PROV --source ../compras/harvest-other-manual.md --change CHG-001
sentinel error: Harvest rejected:
- document 'other-manual' (1_sources/technology/architecture-old.md) is not in the workspace; loaded as change_baseline_sad_en.md
Load it with /sources ALTA_PROV --load PATH --role linea_de_base --change CHG-001 and run /harvest again.
next step: /sources ALTA_PROV --load PATH --role linea_de_base --change CHG-001 (skill: sentinel-sync)
[exit 3]
```

## If something goes wrong

- **`Workspace not found`.** Run `/init` first (step 1).
- **The scope answer is rejected.** The `Border:` block is missing or a line is wrong; fix the line and process the file again. Nothing was written.
- **A baseline quote does not close the question.** The file was not loaded with `/sources --role linea_de_base`, or the quote is shorter than 20 characters or not literal.
- **`/next --change` keeps asking for `crosses`.** One of the three cross-reads is missing. With a baseline registered, the harvest is required; waive it with `/cross ... --kind linea_de_base --skip --reason "..."`.
- **`/next --change` names `lenses` and you have no blocking question.** Look for the new questions the cross-reads or the challenge opened (`/gaps --change`).
- **All proposals were rejected.** The warning lists why; the valid section names are in the table above.
- **A command refuses and you do not know what to do.** [When something went wrong](13-when-something-went-wrong.md) lists each refusal with its next step. `/next ALTA_PROV --change CHG-001` always names the step in progress (`crosses`, `cross_new_surfaces`, `extract_inventory`, ...).

[Flow and step matrix](15-flow-step-matrix.md) lists every step of the change with its command.

## Next

- [Consolidate and deliver the change](08-consolidate-and-deliver-a-change.md)
- [Flow and step matrix](15-flow-step-matrix.md)

---

**Next:** [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md) · [Guide index](00-user-guide.md)
