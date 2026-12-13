# Scenarios: a change

## When to use this page

Use it when the work is about something that already exists or something too big for one delivery: the code of an existing system, a change on a product that is in production, a project or a change split into releases, or a project the team started before Sentinel. Every scenario is the short story: the situation, what to ask, what comes out. The full procedure lives on the pages linked in each one ([07](07-open-a-change.md) to [10](10-new-source-midway.md)), so this page does not repeat it.

> [!NOTE]
> Every company, person, number and quote below is invented. The example is **ALTA_PROV**, a supplier registration form for the Purchasing team. Nothing here is real client data. Every output on this page comes from a real run of these exact commands in an empty folder, with the fixture files in `tests/fixtures/inc9b/`. Paths are shortened to start at `workspaces/`, and long outputs are marked "(abridged)": the lines kept are real and keep their shape.

Every scenario starts the same way: you tell the assistant what happened. For example, **tell the assistant:** "This is a change on something that already exists, not a new project. Open it for ALTA_PROV: ../compras/change-request.md." The command comes second, for people who work in a terminal.

The scenarios of a project (a first request, a thin request, a change from the client, a prototype, building, a hole found by development) are on [page 11](11-scenarios-project.md). A command that refused is on [page 13](13-when-something-went-wrong.md).

### Which scenario is yours?

| Your situation | Scenario |
| --- | --- |
| The scope is too big for one release | [5. Splitting a release into r1, r2 and r3](#scenario-5-splitting-a-release-into-r1-r2-and-r3) |
| The project extends a system that exists in code on your machine | [7. An existing system](#scenario-7-an-existing-system) |
| A change or a new feature on something already in production (no new project) | [11. A change on something that already exists](#scenario-11-a-change-on-something-that-already-exists) |
| That change is too big for one release, and a new requirement lands after r1 closed | [A change split into releases](#a-change-split-into-releases) |
| The team already has a brief and a backlog written outside Sentinel | [A project that started outside Sentinel](#a-project-that-started-outside-sentinel) |

---

## Scenario 5: Splitting a release into r1, r2 and r3

### The situation

The supplier portal of Purchasing has a confirmed brief: the analyst registers the supplier, the head of Purchasing approves it, and the payment setup closes it. The payment provider's contract will arrive months after the rest. You want to deliver in releases, each one usable on its own. This is a project, not a change; the same steps for a change are in [A change split into releases](#a-change-split-into-releases) and the full procedure is on [page 09](09-big-changes-in-releases.md).

![The release split: assess, propose, confirm, derive one release at a time, close it with evidence, and move a unit when the cut changes.](images/scenario-series.svg)

### What to ask

- "Should ALTA_PROV be split into releases?"
- "Propose a release series. Write the cut criteria first, then the releases, quoting the brief for every anchor."
- "Confirm the split. The BA is Ana Ruiz; the technical team is Platform Team."
- "For release r1, write the specs and the backlog, then check the quality."
- "Close r1. The closing check is in ../compras/r1-closing-check.md."
- "Move payment setup (item C-03) from r3 to r2: the client asked for it together with approval."

### What comes out

1. **Assess.** `/split ALTA_PROV --assess` weighs the brief and writes `2_work/series/split_assessment.md`. It informs; it never splits. Here the signals disagree, so the answer is "cannot decide" and the team decides.

   ```json
   {
     "recommendation": "cannot_decide",
     "why": [
       "split signals lit: S3",
       "no-split signals lit: N1",
       "the BA weighs them, or closes what lights the no-split signals, and assesses again"
     ],
     "lit": ["S3", "N1"],
     "path": "workspaces/_own/projects/ALTA_PROV/2_work/series/split_assessment.md"
   }
   ```

   (abridged)

2. **Propose.** The assistant writes the cut criteria and the releases from the brief, with an anchor quoted for each. `/split ALTA_PROV --propose --source ../compras/proposal.json` stores it as a proposal and previews what confirming would refuse. A refused proposal lists every finding (`layer_cut`, `empty_release`, `criterion_not_written`, `criterion_without_source`).

   ```json
   {
     "status": "proposal",
     "assessment": "cannot_decide",
     "releases": [{"id": "r1", "wave": 0}, {"id": "r2", "wave": 1}, {"id": "r3", "wave": 2}],
     "criteria": ["C1", "C2"],
     "partition_preview": {"valid": true, "codes": [], "findings": []},
     "warning": "the assessment says cannot_decide: the BA decides whether a series is worth it"
   }
   ```

   (abridged)

3. **Confirm, with the people who own the cut.** The names are theirs, not the assistant's. `/split ALTA_PROV --confirm --ba "Ana Ruiz" --tech "Platform Team"` writes the confirmed cut and one brief per release. The client's own confirmation stays open as a question on purpose.

   ```json
   {
     "status": "confirmed",
     "confirmed_by": {"ba": "Ana Ruiz", "technical_team": "Platform Team"},
     "client_confirmation_gap": "GAP-SPLIT-CLIENT",
     "releases": ["r1", "r2", "r3"],
     "waves": {"0": ["r1"], "1": ["r2"], "2": ["r3"]},
     "coverage": {"scope_6_1": {"covered": 3, "total": 3}, "build_items": {"covered": 3, "total": 3}}
   }
   ```

   (abridged)

4. **Build one release at a time.** `--release r1` on `/specs`, `/backlog` and `/quality` writes the files of r1 in their own sub-folders (`3_deliverables/releases/R1/specs`, `3_deliverables/releases/R1/backlog`, `3_deliverables/releases/R1/tests`). `/next --release r1` names the step. A release that is not in the series is refused, and so is any request about a release before the series is confirmed.

   ```text
   /specs ALTA_PROV --release r1
   /backlog ALTA_PROV --release r1
   /next ALTA_PROV --release r1
   ```

   ```json
   {
     "key": "quality",
     "title": "Check the backlog",
     "text": "Run /quality ALTA_PROV and fix the stories that fail Definition of Ready.",
     "command": "/quality ALTA_PROV --release r1"
   }
   ```

   (abridged)

   ```text
   sentinel error: r9 is not a release of the confirmed series
   ```

5. **Close r1 when it is done.** The evidence is a local file with the result of the release's closing check. While a story is open the close is refused; once the story is Done (`/story-status ... --set Done --evidence ...`) it goes through and r2 is unblocked.

   ```text
   /split ALTA_PROV --close r1 --evidence ../compras/r1-closing-check.md --ba "Ana Ruiz" --tech "Platform Team"
   ```

   ```text
   sentinel error: r1 cannot close: stories not Done: US-001 (/story-status --release r1)
   ```

   ```json
   {
     "status": "closed",
     "release": "r1",
     "closed": {
       "date": "2026-11-28",
       "evidence": "../compras/r1-closing-check.md",
       "closed_by": {"ba": "Ana Ruiz", "technical_team": "Platform Team"},
       "stories": ["US-001"]
     },
     "unblocked": ["r2"],
     "guide": "workspaces/_own/projects/ALTA_PROV/3_deliverables/releases/release-guide.md"
   }
   ```

   (abridged)

   "Show me the release guide" (`/view ALTA_PROV --artifact release-guide`) opens the whole series as one page: `3_deliverables/views/release-guide.html`.

6. **The cut changes: move one unit.** `/split ALTA_PROV --move --unit C-03 --from r3 --to r2 --reason "..." --ba "Ana Ruiz" --tech "Platform Team"` moves it and dates the move in `2_work/series/scope_changes.md`. Sentinel says which releases must be built again (here none: r1 is closed, so it is never rebuilt, and r2 and r3 were not derived yet).

   ```json
   {
     "status": "moved",
     "change": {
       "unit": "C-03",
       "from": "r3",
       "to": "r2",
       "reason": "the client asked for payment setup together with approval"
     },
     "releases_changed": ["r1", "r2", "r3"],
     "stale_derivations": [],
     "next": "run /specs, /backlog and /quality with --release for each release in stale_derivations"
   }
   ```

   (abridged)

   Moving it straight back is refused until a written cut criterion decides it. The assistant names the round trip and the open question `GAP-SPLIT-CRITERION`, and asks which criterion decides it.

   ```text
   sentinel error: round trip: C-03 already went r3 → r2; a cut criterion is not written [A42]. GAP-SPLIT-CRITERION is open: name the written criterion that decides it with --criterion Cn (written in the proposal and used by r3)
   ```

   Once you name the criterion (`--criterion C1`) the move goes through. A unit can also be moved by screen id or exact quote, or sent outside the plan with `--to sketch:NAME`; moving to a sketch closes no gap. The client's answer to `GAP-SPLIT-CLIENT` (`/resolve-gaps` with the answer file) does not rebuild the brief, so the move above is accepted before or after it. An answer that does change the brief is another matter: the next move says `the brief changed since the series was confirmed; run /split --propose again`.

| Goes in | Comes out |
| --- | --- |
| The confirmed brief and your answers to the assistant's proposal | `2_work/series` (proposal, confirmed cut, index, release guide, dated moves) and one `rN/project-brief.md` per release |
| `--release rN` on `/specs`, `/backlog`, `/quality` | `3_deliverables/releases/R<n>/specs`, `3_deliverables/releases/R<n>/backlog`, `3_deliverables/releases/R<n>/tests` |
| The closing check of a release | The release marked closed, with the evidence file kept |

### What you have now

A confirmed series of three releases in waves, r1 closed with evidence, r2 unblocked, and a dated record of every change of scope.

**Decision points.** The signals suggest; the team decides. A release is a complete variation of the product (something a user can do from start to end), never a technical layer such as "backend". Prefer moving a unit over editing a release brief, which is overwritten when the series is rebuilt.

**If something goes wrong.** The refusals above are the usual ones; each says what to do. See [page 13](13-when-something-went-wrong.md) for the rest. **Next:** [Big changes in releases](09-big-changes-in-releases.md) has every step in detail.

<details><summary>How this run was set up</summary>

The run uses the synthetic series fixtures of the repository tests (`series_request_en.md`, `series_answers_en.md`, `series_proposal_en.json`: filing, approval and payment). The request was loaded with `/ingest`, its answers with `/resolve-gaps`, and the brief with `/brief ALTA_PROV --profile UI --genesis greenfield`. In your own project, load the first file with `/ingest` and each later one with `/sync`.
</details>

---

## Scenario 7: An existing system

### The situation

Purchasing wants the supplier registration to send high-amount registrations for approval (`ALTA_PROV`). The registration service already exists in code, on your machine. Before the brief says anything about the current architecture, you want what the code actually does, as cited evidence rather than recollection. The code never leaves your machine: only structure and behaviour are recorded. A change on the product itself is [Scenario 11](#scenario-11-a-change-on-something-that-already-exists); the long version of this one is "When the code is on your machine" on [page 07](07-open-a-change.md).

![The code is read block by block, registered with /harvest, quoted in the brief, scrutinized and handed to the technology team as a request.](images/scenario-existing-system.svg)

### What to ask

- "Start ALTA_PROV from ../compras/request.md. It integrates with an existing system and has a user interface; it extends what exists. It's something to build."
- "Harvest the registration service at ../suppliers-api for ALTA_PROV. Read the code block by block and tag every claim."
- "Register the harvest: ../compras/harvest.md."
- "Update the brief for ALTA_PROV."
- "Do a technical scrutiny of ALTA_PROV against the harvest."
- "Write a context request for the technology team. When their pack arrives, mark it answered, then close it: technology pack delivered and synced."

### What comes out

1. **Tell the brief it extends an existing system.** `/init`, `/ingest` and then `/brief` with the profile and the genesis. Settings that contradict each other are not confirmed: a migration on a greenfield build says so and keeps `GAP-BRIEF-PROFILE` open. If the brief documents something already built, say so with `--validation-direction built`; differences between code and brief are then reported, not treated as work to do.

   ```text
   /init ALTA_PROV
   /ingest ALTA_PROV --source ../compras/request.md
   /brief ALTA_PROV --profile MIG --genesis greenfield
   /brief ALTA_PROV --profile INT,UI --genesis brownfield-extension --validation-direction to-build
   ```

   ```json
   {
     "brief_settings": {
       "confirmed": false,
       "settings": {
         "profiles": ["MIG"],
         "genesis": "greenfield",
         "validation_direction": "to-build",
         "contradictions": [
           "contradiction: profile MIG implies genesis brownfield-replacement, declared greenfield (an initial load in greenfield is not MIG)"
         ]
       },
       "gap": {"id": "GAP-BRIEF-PROFILE", "severity": "critical", "blocking": true}
     }
   }
   ```

   (abridged)

   ```text
   sentinel warning: the brief settings are not confirmed: profile MIG contradicts genesis greenfield (contradiction: profile MIG implies genesis brownfield-replacement, declared greenfield (an initial load in greenfield is not MIG)); GAP-BRIEF-PROFILE stays open. Run /brief ALTA_PROV --profile UI --genesis greenfield.
   ```

   ```json
   {
     "brief_settings": {
       "confirmed": true,
       "settings": {
         "profiles": ["INT", "UI"],
         "genesis": "brownfield-extension",
         "validation_direction": "to-build",
         "contradictions": []
       }
     }
   }
   ```

   (abridged)

2. **The assistant harvests the code.** The `sentinel-brownfield-harvest` skill reads it in blocks (inventory, architecture, data and integrations, security and constraints, operations, technology) and writes a Markdown file. Every claim carries a tag: a *fact* read in a named file, an *inference* the code does not state, *not found* (looked for and not there), *out of code* (only a person can say, such as owners or SLAs), or a *divergence* (the documentation and the code disagree).

   ```text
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

   | Tag | Meaning |
   | --- | --- |
   | `[FACT repo:file]` | Read in that file (`doc:file` for a document) |
   | `[INFERRED]` | A deduction the code does not state |
   | `[NOT FOUND where]` | Looked for and not there |
   | `[OUT OF CODE topic]` | Only a person can say. The topic is one of `owners`, `sla`, `volume`, `purpose_and_retention`, `regulation`, `negotiability`, `role_administration`, `flag_removal_date`, `latency_targets`, `why_without_adr`. |
   | `[DIVERGENCE repo:file]` | The documentation and the code disagree |

   The Spanish tags (`[HECHO]`, `[INFERIDO]`, `[NO ENCONTRADO]`, `[FUERA DEL CÓDIGO]`, `[DIVERGENCIA]`) work too.

3. **Register the harvest.** One badly tagged line rejects the whole file, with every reason; a line without a tag is skipped. You can deliver one block at a time: each run adds its blocks, and a block delivered again replaces only that block. The first file must list the repositories (or documents) in B0.

   ```text
   /harvest ALTA_PROV --source ../compras/harvest-bad.md
   ```

   ```text
   sentinel error: Harvest rejected:
   - line 2: [fact] needs `repo:file` or `doc:file`
   - B0 lists no repository or document (`- repo: name — path` or `- doc: name — path`)
   ```

   (The dash may print as a question mark on some terminals.)

   ```text
   /harvest ALTA_PROV --source ../compras/harvest.md
   ```

   ```json
   {
     "source_id": "F-02",
     "repos": ["suppliers-api"],
     "coverage": {"fact": 2, "inferred": 1, "not_found": 1, "out_of_code": 1, "divergence": 1},
     "blocks_delivered": ["B1", "B2", "B5"],
     "gaps_opened": ["GAP-HRV-AD7434EF", "GAP-HRV-B42867F4"],
     "path": "workspaces/_own/projects/ALTA_PROV/2_work/harvest/harvest.md"
   }
   ```

   (abridged)

   The out-of-code topic became a low-severity question for a person (`GAP-HRV-AD7434EF`, "Who confirms: ..."). The divergence became a high-severity question for you (`GAP-HRV-B42867F4`): "Which governs: what is documented or what is built?". You decide and record it by answering the question.

4. **Recompile the brief.** The technical places of the brief now cite the harvest: the facts with their files, the inference marked as inferred, and a coverage line. The brief now rests on the code, not on recollection.

   ```text
   /brief ALTA_PROV
   ```

   ```text
   - Harvested repositories: `suppliers-api`
   - Harvest coverage: facts 2 · inferred 1 · not found 1 · out of code 1 · divergences 1
   - The service is a Flask app with three blueprints: suppliers, documents and contacts. (suppliers-api:src/app.py) [[sources § Source log - ALTA_PROV # F-02 — supports: Architecture and Integrations]]
   - (inferred) Registrations are saved in one step, because the submit handler writes the supplier and its contacts together. (harvest B1)
   ```

5. **Check the request against the code.** The request asks for an approval that the code does not have. The assistant writes the scrutiny finding (it reads the project's domain context, and the harvest is part of it) and Sentinel merges it as a question; scrutiny proposes questions and never closes one. To check that each sentence of the brief holds against its source, ask for the anchor review: it grades each line (holds, says less, says the opposite) and failures open questions (`GAP-ANC-...`); the request to make is "Check that each sentence of the brief holds against its source", and the command is `/scrutinize ALTA_PROV --mode anchors --source review.json` (see [`/scrutinize`](16-command-reference.md#scrutinize)). It does not go with `--change`, so run it on a project, not on a change.

   ```text
   /scrutinize ALTA_PROV --lens technical --source ../compras/scrutiny.json
   ```

   ```json
   {
     "mode": "scrutiny",
     "merged": ["GAP-SCRUTINY-APPROVAL-STEP"],
     "report": "workspaces/_own/projects/ALTA_PROV/2_work/scrutiny_report.md",
     "gap_counts": {"open": 33, "closed": 1, "blocking_open": 4, "total": 34, "scrutiny_origin": 1}
   }
   ```

   (abridged)

6. **Ask the technology team for what only they know.** The request is cited and tells the team what to document (owners, SLAs, volumes); it does not do their analysis. It moves from active to answered to closed, and closing without a reason is refused. Bring their delivery in as a new source with `/sync --source FILE`.

   ```text
   /context-request ALTA_PROV --domain technology
   /context-request ALTA_PROV --id CTX-001 --status answered
   /context-request ALTA_PROV --id CTX-001 --status closed
   /context-request ALTA_PROV --id CTX-001 --status closed --reason "technology pack delivered and synced"
   ```

   ```json
   {
     "project_id": "ALTA_PROV",
     "domain": "technology",
     "context_request_id": "CTX-001",
     "path": "workspaces/_own/projects/ALTA_PROV/2_work/context_requests/technology_context_request.md"
   }
   ```

   ```text
   sentinel error: --status closed needs --reason.
   ```

   ```json
   {
     "context_request_id": "CTX-001",
     "from": "answered",
     "to": "closed",
     "via": "context-request",
     "reason": "technology pack delivered and synced"
   }
   ```

| Goes in | Comes out |
| --- | --- |
| The code, read by the assistant, and its harvest file | Source `F-02` in `2_work/harvest`, two questions in `2_work/gaps.md` |
| `/scrutinize --lens technical` | `2_work/scrutiny_report.md` and the merged question |
| `/context-request --domain technology` | `2_work/context_requests/technology_context_request.md` |

### What you have now

A brief whose technical places cite the code, two questions from the harvest (one for a person, one for you), a scrutiny question about the missing approval, and a tracked request to the technology team.

**Decision points.** When the documentation and the code disagree, you decide which governs. Never ask the code what only a person knows: route it to an owner ([Scenario 2](11-scenarios-project.md#scenario-2-a-thin-request-several-answer-rounds), step 4). For a greenfield project there is nothing to harvest.

**If something goes wrong.** A rejected harvest lists every bad line; fix them and register it again. See [page 13](13-when-something-went-wrong.md). **Next:** [Open a change](07-open-a-change.md) (the same harvest for a change, and the cross-reads).

---

## Scenario 11: A change on something that already exists

### The situation

Purchasing runs a supplier backoffice that is already in production. Supplier registrations are signed on paper. The head of Purchasing asks for approval by amount inside the system: high-amount registrations go to an approval inbox, the analyst sees the status, and the auditor can look up who approved what. This is not a new project: the system exists and one piece of it changes. You want the change matured on its own, with its own questions and a clear border around what it touches, with its own brief, specs and stories, and no PRD of the whole product. The project is `ALTA_PROV`, the request is `../compras/change-request.md`, and the change gets the id `CHG-001`.

The request is one page with an objective, three users, a four-step process, three stories, six business rules, five acceptance criteria, three decisions, what is preserved and what is out of scope. You can read it in `tests/fixtures/inc9b/change_request_en.md`.

![The loop of a change: ingest it, ask what is next, do what it says, and repeat until the next step is done.](images/scenario-change-done.svg)

### What to ask

The whole scenario is one habit: after every step, ask "What is next for CHG-001?" and do what it says. The steps below are what `/next --change` asked for, in the order it asked, in one real run.

- "This is a change on something that already exists, not a new project. Open it for ALTA_PROV: ../compras/change-request.md."
- "What is next for CHG-001?" (after every step)
- "Process the border in ../compras/scope.md for CHG-001." (one answer file per round)
- "Here are the architecture document and the operations manual of the current system. Load them as the baseline of CHG-001, then close the questions they answer, quoting them."
- "Cross the request with the prototype, and with itself." / "Go through every rule, criterion and story of the request."
- "Compile the brief of CHG-001." / "Give me the final brief." / "Generate the specs, the backlog and the quality check of CHG-001."

### What comes out

Every command takes `--change CHG-001`, and `/next` is the only guide: it never asks for a PRD, and it never moves on while a step before it is open. The table shows the real order (`/next` key, then what you ask and what comes out). The commands are the ones `/next` printed, with the fixture file for its `PATH`. Detail of each step: [page 07](07-open-a-change.md) up to the cross-reads, extraction and challenge, and [page 08](08-consolidate-and-deliver-a-change.md) from consolidation to delivery.

| `/next` says | You ask the assistant | Command and what came out |
| --- | --- | --- |
| (first) | "Open this change." | `/init ALTA_PROV`, then `/ingest ALTA_PROV --source ../compras/change-request.md --change`: `CHG-001`, round `scope`, 3 questions, 2 blocking |
| `scope` | "Process the border in ../compras/scope.md." | `/resolve-gaps ... --source ../compras/scope.md --change CHG-001`: `GAP-SCOPE` closed, six surfaces confirmed, round `lenses`, 15 more questions open |
| `baseline` | "Load the architecture document and the manual as the baseline." | `/sources ... --load ../compras/sad.md --role linea_de_base --change CHG-001` (`F-03`) and the same for `manual.md` (`F-04`) |
| `lenses` | "Close the questions the documents answer, quoting them." | `/resolve-gaps ... --source ../compras/baseline-answers.md`: 6 closed with `by_baseline`, 9 open, 1 blocking |
| `lenses` | "Here are the answers to the objective and the current process." | `/resolve-gaps ... --source ../compras/answers.md`: `GAP-OBJECTIVE` and `GAP-PRODUCT-ASIS-TOBE` closed, no blocking question left |
| `crosses` | "Read the existing system's document as a harvest." | `/harvest ... --source ../compras/harvest.md --change CHG-001` (`F-07`): fact 1, not found 2 |
| `crosses` | "Design sent a prototype. Load it, then cross the request with it." | `/sources ... --load ../compras/prototype.html --role diseno_nuevo --change CHG-001` (`F-08`); then `/next` also asks for the design cross-read. `/cross --kind diseno --claims ../compras/cross-design.md`: backed 2, not in design 1, only in design 1, divergence 1; 3 questions |
| `lenses`, `crosses` | "The head answered the design question." / "Now cross the request with itself." | `/resolve-gaps ... --source ../compras/answers-crosses.md`, then `/cross --kind contradicciones --claims ../compras/cross-contradictions.md` (1 contradiction), then the same answer file again: `GAP-DIS-...` and `GAP-CON-...` closed |
| `cross_new_surfaces` | "The harvest found two things that are not built. The inbox is already in the border; the history is new." | `/cross --decline-new NEW-B2EECD --reason ...` and `/cross --accept-new NEW-44DEE9 --type pantalla --name "Approval history"`: a seventh surface joins the border |
| `coherence` | "Look at the view of the change by lenses and tell me what does not fit." | `/self-review --crosses --change CHG-001` (writes `4_changes/CHG-001/2_work/coherence/view.md`), then `/self-review ... --source ../compras/coherence.json` with `{"crosses": []}`: `state: done` |
| `extract_inventory` | "Go through every element of the request." | `/extract ... --change CHG-001`: 23 elements (rules 6, criteria 5, stories 3, decisions 3, sections 6) |
| `extract_proposals` | "Propose what to do with each one, quoting the request." | `/extract ... --proposals ../compras/proposals.md`: 23 recorded, 1 flagged (`Story 3`) |
| `extract_confirm` (twice) | "Confirm everything that is not flagged." / "Confirm Story 3." | `--confirm all`: 22 confirmed, `REQ-EARS-001` to `-008` written. `--confirm-item "Story 3"`: `REQ-EARS-009`. Coverage 23 of 23 |
| `brief` | "Compile the brief of CHG-001." | `/brief ... --change CHG-001`: pending 9, blocking 0 |
| `consolidate`, then `consolidate_confirm` (three times) | "The head chose the design's threshold. Apply it to the text of the request, and let me confirm each replacement." | `/extract ... --consolidate ../compras/consolidation.md` records 3 elements (`BR-02`, `Decision 1`, `Decision 3`); then `--confirm-replacement` once for each |
| `export_final` (nine times) | "Class each open item as operational, with the reason." | `/gaps ... --id GAP-... --impact operativo --reason "..."` once per deferred item; the verdict goes from `NOT_READY` to `READY_WITH_WARNINGS` at the ninth |
| `export_final` | "Give me the final brief." | `/export ... --artifact brief --change CHG-001 --final`: `deliverable: final`, `pending_marks: 0`, `deferred_marks: 9` |
| `specs` | "Generate the specs." | `/specs ... --change CHG-001`: 7 units, 4 functionalities, 2 preserved requirements |
| `backlog` | "Generate the backlog." | `/backlog ... --change CHG-001`: `EPIC-CHG-001`, 5 stories (the fifth is an enabler for the new screen). The story of a change takes its benefit from the objective the change itself confirmed ("so that ..."); if the change confirmed none, the story has no benefit clause and the project's objective is not borrowed. A trigger is written once: "when X", never "when when X". |
| `quality` | "Check the stories." | `/quality ... --change CHG-001`: 5 test cases, verdict `PARTIAL` |
| `close` | "What is next?" | `/validate ... --change CHG-001`: `VALID`, 4 checks `PASS`; `/next` proposes `/change ALTA_PROV --close CHG-001 --by "..."` |

The five questions where a person decides are the ones to slow down on: the border, the answers of the lenses, the new surfaces, the confirmation of the extraction and the threshold between the request and the design. Everything else is Sentinel asking and checking.

**The first `/next`, and the last one.** The first answer is short:

```json
{
  "change_id": "CHG-001",
  "key": "scope",
  "title": "Close the change border",
  "text": "Answer GAP-SCOPE with the change border (one line per surface: zone | type | name) and run /resolve-gaps.",
  "command": "/resolve-gaps ALTA_PROV --source PATH --change CHG-001"
}
```

(abridged)

The last one proposes the close (after `/change --close` it says `closed` and has no command):

```json
{
  "change_id": "CHG-001",
  "key": "close",
  "title": "Close the change",
  "text": "The pieces of CHG-001 are up to date. The extraction covers 23 of 23 (Rules 6 of 6, Criteria 5 of 5, Stories 3 of 3, Decisions 3 of 3, Sections 6 of 6) and each preserved surface has its UNCHANGED row. Close it with /change --close CHG-001 --by NAME: it seals the brief, writes the close record into CHANGE.md and moves the stories into the project backlog; after that CHG-001 is read-only.",
  "command": "/change ALTA_PROV --close CHG-001 --by \"...\"",
  "warnings": []
}
```

(abridged)

```json
{
  "change_id": "CHG-001",
  "verdict": "VALID",
  "findings": [],
  "checks": [
    {"id": "unit_citations", "status": "PASS"},
    {"id": "preserved_pass_to_pass", "status": "PASS"},
    {"id": "rows_have_surfaces", "status": "PASS"},
    {"id": "stories_inside_border", "status": "PASS"}
  ],
  "warnings": []
}
```

(abridged: the real `checks` also carry a `detail` line, "No findings.")

**What to know about the middle of the run.**

- **Questions answered before they exist.** The first time the answer file `answers-crosses.md` was processed, the contradiction cross-read had not been recorded yet. The result said so, and nothing was lost: `closure_findings: ["GAP-CON-214484BC: not in gaps.md, so its answer was not applied; check the id."]`. After the cross-read the same file was processed again and both questions closed.
- **The lenses step names a responses file.** `/next` says "answer them in a responses file (not in gaps.md, which Sentinel generates)": the questions are written by Sentinel; your answers go in your own file, in the format of [page 04](04-from-request-to-brief.md).
- **The consolidation step.** The design said 1,000,000 where the request said 5,000,000, and the head chose the design. Sentinel will not seal a brief that holds both numbers. It marks `BR-02`, `Decision 1` and `Decision 3` for replacement; each replacement is shown and confirmed one at a time, and then the final brief reads as one text.
- **The value has to be right everywhere, not only in the brief.** The proposal of `BR-02` quotes the request (5,000,000) but its statement says 1,000,000, the value the head chose. That is why the specs, the PRD, `US-003` and its test case all say 1,000,000 in this run. If a statement kept the losing value, `/validate --change` would say `INVALID`, naming the element, the value and the files where it remains, and `/next --change` would lead you to propose the element again and regenerate; see [page 08](08-consolidate-and-deliver-a-change.md#apply-the-decisions-to-the-brief-text). It finds the value by its number (also in words for round quantities), not a paraphrase.
- **Deferred questions stop `--final`.** Nine non-blocking questions held back the final brief until each was classed as operational with a reason (`--impact operativo`); `construccion` instead if it blocks the build.
- **The preserved surfaces.** The border had two preserved surfaces (the low-amount registration and the tax id check). Each one has to end with an `UNCHANGED` requirement; here those are `REQ-EARS-003` and `REQ-EARS-008`, and they come back in the specs as `preserved` and in the stories as pass-to-pass criteria.

**The overruled value, as the CLI shows it.** Real result of `/validate` on a change whose `BR-02` statement kept the request's value (abridged: the other four checks are `PASS`, and the `detail` of the check repeats the finding):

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

| Goes in | Comes out |
| --- | --- |
| `../compras/change-request.md`, the answer files, the baseline documents, the prototype, the cross-read and extraction files | The documents in `4_changes/CHG-001/1_sources` (`request/`, `answers/`, `technology/` for the baseline, `design/` for the prototype); `4_changes/CHG-001/2_work` (questions, cross-reads, coherence view, extraction), `4_changes/CHG-001/3_deliverables/brief` (requirements, brief) |
| The final brief | `4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md` |
| `/specs`, `/backlog`, `/quality` with `--change` | `4_changes/CHG-001/3_deliverables/specs`, `4_changes/CHG-001/3_deliverables/backlog/EPIC-CHG-001.md`, `US-nnn.md` and `SLICE-PLAN.md`, `4_changes/CHG-001/3_deliverables/tests` |

### Variant: the project already has stories

Say the supplier backoffice was itself built with Sentinel and its backlog exists. The change then touches stories that are already there, and the answer to a `MODIFIED` or `REMOVED` requirement has to say which. In this variant the project's `US-001` ("send it to the approvals queue of the Head of Purchasing when a registration is above the threshold") is `Done`, and a change modifies that rule so that the queue is also her delegate's. The change is `CHG-001` here too: what the project records (its answers, refinements, stories marked `Stale` and deltas of acceptance criteria) is numbered `EVT-nnn` and never takes a change number. Asking for it with a wrong number (`CHG-002`) is refused (exit 4) and lists the known changes. The refusal follows the language of the workspace:

```text
sentinel error: CHG-002 is not an open change of ALTA_PROV
next step: Known changes: CHG-001.
```

This variant shows only the part about `Affects`. It goes from the answers to the brief, the specs and the stories without the border and cross-read rounds of the walk above, so `/next --change CHG-001` still asks for the cross-reads (`crosses`) afterwards. In a real change you do those first.

**Tell the assistant:** "Process the answers in ../compras/rules.md for change CHG-001 of ALTA_PROV." The answer to `GAP-BUSINESS-RULES` has `- Delta: MODIFIED` and no `Affects` line.

**You'll see:** The acceptance answer closes; this one stays answered, with a message: `Affects is missing (US-nnn stories or `none`) for a MODIFIED Delta; candidates: none`. When the evidence of the answer mentions an existing story, it is listed as a candidate.

**What it means:** Once a workspace has stories, a `MODIFIED` or `REMOVED` requirement must say which stories it affects, with `- Affects: US-001, US-007` (`- Afecta:` in Spanish files) or `none` when it affects none. Sentinel proposes candidates but never fills the line in: you decide. On `ADDED` and `UNCHANGED` the line is ignored.

```text
/resolve-gaps ALTA_PROV --source ../compras/rules.md --change CHG-001
/resolve-gaps ALTA_PROV --source ../compras/rules-affects.md --change CHG-001
/brief ALTA_PROV --change CHG-001
/specs ALTA_PROV --change CHG-001
/backlog ALTA_PROV --change CHG-001
```

```json
{
  "change_id": "CHG-001",
  "closed": ["GAP-ACCEPTANCE"],
  "answered": ["GAP-BUSINESS-RULES"],
  "affects_findings": [
    {
      "gap": "GAP-BUSINESS-RULES",
      "candidates": [],
      "note": "Affects is missing (US-nnn stories or `none`) for a MODIFIED Delta; candidates: none"
    }
  ]
}
```

(abridged)

```json
{
  "change_id": "CHG-001",
  "closed": ["GAP-BUSINESS-RULES", "GAP-ACCEPTANCE"],
  "gap_counts": {"open": 15, "closed": 6, "blocking_open": 0, "total": 21},
  "ears_rows": ["REQ-EARS-004"]
}
```

(abridged)

```json
{
  "change_id": "CHG-001",
  "units": ["SPEC-U-002", "SPEC-U-003"],
  "functionalities": ["FUN-01", "FUN-02"],
  "preserved": ["REQ-EARS-002"],
  "next_step": "Review 4_changes/CHG-001/3_deliverables/specs/specs.md; then /backlog ALTA_PROV --change CHG-001 derives the stories."
}
```

(abridged)

```json
{
  "change_id": "CHG-001",
  "epic": "EPIC-CHG-001",
  "stories": ["US-002", "US-003"],
  "change_requests": ["US-003"],
  "stale": [],
  "warnings": []
}
```

(abridged)

(abridged.) `US-003` is a *change request* on `US-001`: its file has `type: change_request`, `change: CHG-001`, `delta: MODIFIED` and `modifica: US-001`. `US-001` stays `Done`; it only gains `modificada_por: US-003`, so whoever reads it knows it has a pending change. `stale` is empty, because the story the change affects was already implemented.

What happens to an affected story depends on how far it got. These three cases were not run in this example, which has one Done story:

- `Draft`, `Ready` and `Blocked` stories become `Stale`: nothing was built. They stay `Stale` (project health turns `DIRTY`) until you move them with `/story-status`, for example back to `Draft`.
- `In Progress` and `In Review` stories stay as they are, the new story is a change request, and the output carries a warning to coordinate with whoever is implementing it.
- `Done` stories stay `Done`, and the new story is a change request. The traceability graph has a `modifies` edge from it to the original.

A change's own `Stale` stories (those of the change, as opposed to stories of the project) no longer block the project's `/backlog`: `/health` lists a warning (`CHG-001 has Stale stories: ... regenerate the change (/next ALTA_PROV --change CHG-001)`) and the project goes on. The project's own `Stale` stories still block.

A `REMOVED` requirement whose stories are all not implemented makes no story: the stories are marked `Stale` and nothing else. The project's `/backlog` keeps these stories when it runs again, and keeps `modificada_por`.

### Variant: the request already says everything

Sometimes the request is not a note but a finished document: objective, users, process, rules and acceptance criteria are all written, as in `change-request.md` above. After the scope round, no question asks for the rules or the acceptance criteria: the request already gives them (an itemized "Acceptance criteria" heading, or `CA-` and `AC-` ids, count as the acceptance signal). What happens if you compile the brief before extracting the request?

**Tell the assistant:** "Compile the brief of CHG-001 now, and give me a draft I can read."

**You'll see:** Section 7 (rules and acceptance) says `⏳ PENDING EXTRACTION: the request covers this and it is not in the brief yet`, and section 9 adds `extraction pending: §7`. The draft export is allowed; its banner says the request content is not extracted yet; the final export is refused.

**What it means:** Sentinel does not write the rules of the request into the brief on its own and does not invent a question to ask for them: you transcribe them through `/extract` (inventory, cited proposals, confirmation), which is what `/next` asks for in the walk above. The marks block nothing by themselves, but they stop the final export, because they mean the brief does not hold what the request says. Once the extraction is confirmed the sections fill and the marks clear; a section whose elements were all discarded says so and points to section 9, where each discard keeps its reason. After the brief, the step is `requirements` only while no row carries `ADDED`, `MODIFIED` or `REMOVED`.

```text
/brief ALTA_PROV --change CHG-001
/export ALTA_PROV --artifact brief --change CHG-001
/export ALTA_PROV --artifact brief --change CHG-001 --final
```

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "path": "workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/brief/project-brief.md",
  "summary": {"pending": 16, "blocking_open": 1}
}
```

(abridged)

```json
{
  "artifact": "brief",
  "path": "workspaces/_own/projects/ALTA_PROV/4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md",
  "deliverable": "draft",
  "pending_marks": 1,
  "extraction_pending": ["7"],
  "deferred_marks": 15
}
```

(abridged)

```text
sentinel error: /export --final refused: 1 section(s) of the brief not yet extracted from the request (§7).
```

The draft banner reads "DRAFT — 1 pending marks remain: this is a working document, not a deliverable. Once none remain, regenerate it with `/export --final`. Also, the request content is not yet extracted in §7." `pending_marks` is the blocking count only; the extraction sections are reported apart. A change written in Spanish shows the same marks as `⏳ PENDIENTE`, `⏳ PENDIENTE DOMINIO` and `⏳ PENDIENTE DE EXTRACCIÓN`: a change speaks the language of its request.

The extraction steps `/next` names, in order: `extract_inventory` (`/extract`), `extract_proposals` (fill the worksheet, `--proposals FILE`), `extract_confirm` (`--confirm SECTION` or `--confirm all`; a flagged element with `--confirm-item ID`), `extract_orphans` when an element left the request but its rows still stand (`--reject-item ID --reason "..."`), and `preserved` until each preserved surface has its `UNCHANGED` row. If Sentinel cannot read a registered request file, the step is `extract_unreadable`: load a readable copy with `/sources ... --load FILE --role pedido --change CHG-001` and mark the unreadable one as superseded.

The same works on a new project, without `--change`, when the request carries written ids ([A mature request with numbered rules](04-from-request-to-brief.md#a-mature-request-with-numbered-rules)). A request without written ids, a project that already has specs, and a project on the brief v1 see none of it. To delegate a question or classify an open item without an answer, see [page 08](08-consolidate-and-deliver-a-change.md#moving-on-without-an-answer-delegating-and-reviewing); a second version of the request while the change is open is on [page 10](10-new-source-midway.md).

### Variant: I answer the change again with fewer rules

**Tell the assistant:** "Process the new answer in ../compras/acc.md for CHG-001." The answer to `GAP-ACCEPTANCE` has one rule and the first answer had two.

**What it means:** The earlier rules are not replaced in silence. Sentinel adds the new row, keeps the earlier ones active and opens `GAP-COV-...`, which does not block. An answer with no rule at all (prose only) opens the same question. Since 0.52.0 the number of rules does not decide: the same number reworded or with another rule (R1, R2 answered again as R1, R3), or more rules, ask too; only a word-for-word repeat of the active rows asks nothing. Only an input that declares `Delta: REMOVED` retires without asking.

While the question is open, another answer to the same gap does not open a second one: the question now asks about the newest rows (its row in the change's `gaps.md` is rewritten and the result lists it under `coverage_questions`). The earlier pending answer is not superseded either: the question names it as an earlier pending answer, A retires it and B keeps it, as on the project side. Only an answer identical to the rules the question holds makes it moot (it closes, "no longer needed"), and then the pending rows are superseded. An answer in prose while it is open changes nothing. The change compares with every active row of the question, including the rules an earlier coverage answer kept; a project answer does the same since 0.48.0 ([Scenario 9](11-scenarios-project.md#scenario-9-the-client-changes-scope-after-the-backlog-is-ready)).

```text
/resolve-gaps ALTA_PROV --source ../compras/acc.md --change CHG-001
  "coverage_questions": ["GAP-COV-A78EC2B6"],
  "superseded_rows": [],
  "ears_rows": ["REQ-EARS-003"]
```

`/next --change CHG-001` then answers `"key": "coverage_question"` ("Answer the coverage question") with the command `/resolve-gaps ALTA_PROV --source PATH --change CHG-001`. Write `Option: A` (the new answer replaces what it covers, the others stay) or `Option: B` (complements) under the gap. The full output and the flip rules are on [page 07](07-open-a-change.md#4-answer-the-rest).

**Close of the change.** An open `GAP-COV-...` does not stop `/export --final`: it is an operational warning of the verdict, and `/validate --change` stays `VALID`. Real `/next` while it is open, and the export that goes through with it open (`deferred_marks` counts it):

```text
$ /next ALTA_PROV --change CHG-001
{ "key": "coverage_question", "title": "Answer the coverage question", "command": "/resolve-gaps ALTA_PROV --source PATH --change CHG-001", "skill": "sentinel-gap-response" }
$ /export ALTA_PROV --artifact brief --change CHG-001 --final
{ "deliverable": "final", "pending_marks": 0, "deferred_marks": 9 }
```

If the question must stop the build, class it `construccion` with `/gaps ... --id GAP-COV-nnn --impact construccion --reason TEXT`.

### Variant: an earlier decision is answered differently

**What it means:** A question of the change can be born `Already decided in GAP-...` ([page 07](07-open-a-change.md)): for example, a contradiction read again with its quotes in the other order. If you answer it with an answer that differs from the EARS rules of that earlier decision (fewer rules, the same number reworded or with another value, more rules, or prose with no rule at all), Sentinel does not mark the earlier decision overridden in silence: it opens the change's `GAP-COV-...` question. Only an answer with exactly the earlier statements asks nothing. Real result, after the first contradiction was answered with two rules (`REQ-EARS-001`, `REQ-EARS-002`) and the second one, `GAP-CON-474BBC31`, is answered with one:

```text
/resolve-gaps ALTA_PROV --source ../compras/answer.md --change CHG-001
  "ears_rows": ["REQ-EARS-003"], "prior_overridden": [], "coverage_questions": ["GAP-COV-F29D6D36"]

GAP-COV-F29D6D36   OPEN   medium
GAP-CON-474BBC31 was answered again with 1 rule(s) (REQ-EARS-003) and the rules in force are 2 (REQ-EARS-001,
REQ-EARS-002). The new one repeats or adjusts: REQ-EARS-001 -> REQ-EARS-003. It does not cover: REQ-EARS-002 «When no
other head is available, the system shall send the registration to the Purchasing management.». ...
```

`Option: A` overrides the earlier decision: the earlier rules your answer repeats or adjusts move to the superseded table and the others stay in force (`"replaced": ["REQ-EARS-001"], "kept": ["REQ-EARS-002"]`). `Option: B` complements it: every earlier rule stays in force (`"replaced": [], "kept": ["REQ-EARS-001", "REQ-EARS-002"]`). Flipping the answer undoes the other. While the question is open, a newer answer that still differs refreshes it (it then compares with your newest rows); a newer answer identical to the earlier decision's rules closes it as no longer needed and overrides the earlier decision. The question never blocks and `/export --final` goes through with it open.

**Change on change.** The earlier decision may also be the project's or an earlier change's (since 0.52.0, for any question, not only `GAP-ACCEPTANCE`, `GAP-BUSINESS-RULES` and `GAP-PRD-FR-AC`). When you answer a question of the change that an earlier change (the newest first) or the project already decided with EARS rules in force, and your answer differs from those rules in any of the ways above, the change asks the same way (`prior_decisions.json` records it with `"scope": "project"` or `"CHG-001"`). For example, CR-1 decided `GAP-BUSINESS-RULES` "a draft older than 30 days is deleted" and CR-2 answers "60 days": `CHG-002` opens `GAP-COV-...` naming the CR-1 rule; CR-2 answering the CR-1 approval reminder in prose asks too. Nothing is linked by text first: the same question already decided is enough. An answer whose EARS rows declare `Delta: REMOVED` and name the earlier rule (its id, or a quote of its text of at least 20 characters) is explicit input and asks nothing about that rule, as inside a change; a `Delta: REMOVED` row that names no earlier rule, and a prose answer, still ask (since 0.52.0). With `Option: B` the earlier rules enter the change as its rows (Source `prior:GAP-ACCEPTANCE@CHG-001`). Nothing from another change or the project is prefilled when the question is born.

**A `Delta: MODIFIED` row must reach what it modifies.** When a change answer says `Delta: MODIFIED` and the same question has rules in force in the project or an earlier change, the question above names them, so `Option: A` records which project rule your row replaces. When the question has no earlier rules, Sentinel looks for the one project rule in force (of any question) that your row repeats or adjusts by text: exactly one opens the same question naming it (`"scope": "project"`); none, or more than one (Sentinel never guesses), asks nothing and the `/resolve-gaps` result lists the row under `modified_unlinked`, so you can say which rule it modifies.

### What you have now

A change, `CHG-001`, with a confirmed border of seven surfaces, the questions the existing documents answered closed with their quotes, a request extracted element by element (23 of 23), a final brief, 7 units grouped by what they touch, five stories (one an enabler), five test cases, and the verdict `VALID` with `done` as the next step. The project itself is untouched. The stories of a change are derived and traced, but nothing marks them as built: their status moves with `/story-status`.

**What does not exist.** There is no export of the backlog, the stories or the test cases of a change to Jira or Azure DevOps, no estimation, and no page view of its specs, PRD or backlog: the files above are the deliverable, and the brief and the border have views and exports ([page 08](08-consolidate-and-deliver-a-change.md#what-you-can-look-at-and-send)).

**Decision points.** If the request is a new product, or the existing system is not involved, it is a project: [Scenario 1](11-scenarios-project.md#scenario-1-a-new-project-from-one-request). If the client changes a rule of a project whose backlog is already built, it is [Scenario 9](11-scenarios-project.md#scenario-9-the-client-changes-scope-after-the-backlog-is-ready). If the change is too big for one delivery, see the next scenario. If a second version of the request arrives while the change is open, see [page 10](10-new-source-midway.md). If the project already has stories and the change modifies one, see the variant above. A request that is mature from the start (every rule and criterion written with an id) is the case above; the same extraction works on a new project without `--change` ([page 15](15-flow-step-matrix.md)).

**If something goes wrong.** A refusal says what to do. [Page 13](13-when-something-went-wrong.md) lists them. `--change` works on `/ingest`, `/gaps`, `/resolve-gaps`, `/harvest`, `/sources`, `/extract`, `/cross`, `/brief`, `/specs`, `/backlog`, `/quality`, `/validate`, `/next`, `/status`, `/view`, `/export`, `/sync`, `/challenge`, `/scrutinize`, `/annotate`, `/split`, `/self-review`, `/refine-backlog` and `/compose`. **Next:** [Open a change](07-open-a-change.md).

---

## A change split into releases

### The situation

The change of the previous scenario (`CHG-001`, approval of supplier registrations by amount) has its final brief sealed. The head of Purchasing wants to deliver it in stages: the rule and the suppliers data first, the approval inbox next, the history last. You split the change into releases `r1`, `r2` and `r3`. Halfway, a late answer adds a requirement to something that `r1` already delivered and closed. Sentinel does not build it in a closed release: it tells you, and you move it. The full procedure is on [page 09](09-big-changes-in-releases.md); this is the short story, from a real run on the sealed change.

![A sealed change split into releases: r1 derived and closed, a late answer lands on r1, the specs report the closed release, and the unit moves to r2.](images/scenario-change-releases.svg)

### What to ask

- "Should CHG-001 be split into releases?"
- "Propose a release series for CHG-001, quoting the final brief for every cut. Then confirm it: the BA is Ana Ruiz, the technical team is Platform Team."
- "Build the specs and the stories of release r1 only."
- "Close r1. The closing check is in ../compras/r1-closing-check.md."
- "A new answer arrived after r1 closed. What do I do with it?"
- "Move SPEC-U-008 to r2: the late row belongs to the approval, which r1 already delivered."

### What comes out

1. **Split the change.** The same three commands as for a project, with `--change CHG-001`. The assessment only informs: here it says `no_split` (five build items fit one session), and the team still decides to propose a series. The confirmation opens `GAP-SPLIT-CLIENT`, the client's own confirmation, as an operational question: it does not block `r1`.

   ```text
   /split ALTA_PROV --assess --change CHG-001
   /split ALTA_PROV --propose --source ../compras/proposal.json --change CHG-001
   /split ALTA_PROV --confirm --ba "Ana Ruiz" --tech "Platform Team" --change CHG-001
   ```

   ```json
   {
     "recommendation": "no_split",
     "why": ["no split signal lit", "5 build items in 9.1 fit one session"],
     "lit": ["N1"],
     "undetermined": ["S2"]
   }
   ```

   (abridged)

   ```json
   {
     "status": "proposal",
     "assessment": "no_split",
     "releases": [{"id": "r1", "wave": 0}, {"id": "r2", "wave": 1}, {"id": "r3", "wave": 2}],
     "criteria": ["C1", "C2"],
     "partition_preview": {"valid": true, "codes": [], "findings": []},
     "warning": "the assessment says no_split: the BA decides whether a series is worth it"
   }
   ```

   (abridged)

   ```json
   {
     "status": "confirmed",
     "confirmed_by": {"ba": "Ana Ruiz", "technical_team": "Platform Team"},
     "client_confirmation_gap": "GAP-SPLIT-CLIENT",
     "releases": ["r1", "r2", "r3"],
     "waves": {"0": ["r1"], "1": ["r2"], "2": ["r3"]},
     "coverage": {"scope_6_1": {"covered": 5, "total": 5}, "build_items": {"covered": 5, "total": 5}}
   }
   ```

   (abridged)

2. **Derive and close `r1`.** `--release r1` on `/specs` and `/backlog` builds only what `r1` carries. When its stories are Done with evidence, the close goes through. The units of `r1` become preserved behavior of the next release.

   ```text
   /specs ALTA_PROV --change CHG-001 --release r1
   /backlog ALTA_PROV --change CHG-001 --release r1
   /split ALTA_PROV --close r1 --evidence ../compras/r1-closing-check.md --ba "Ana Ruiz" --tech "Platform Team" --change CHG-001
   ```

   ```json
   {
     "change_id": "CHG-001",
     "status": "derived",
     "release": "r1",
     "units": ["SPEC-U-001", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006"],
     "path": "4_changes/CHG-001/3_deliverables/releases/R1/specs/specs.md",
     "functionalities": ["FUN-03", "FUN-04"],
     "next_step": "Review 4_changes/CHG-001/3_deliverables/releases/R1/specs/specs.md; then /backlog ALTA_PROV --change CHG-001 --release r1 derives the stories of r1."
   }
   ```

   ```json
   {
     "release": "r1",
     "change_id": "CHG-001",
     "epic": "EPIC-CHG-001",
     "stories": ["US-001", "US-002"],
     "slices": {
       "US-001": {
         "functionality": "FUN-03",
         "units": ["SPEC-U-001", "SPEC-U-003", "SPEC-U-005", "SPEC-U-006"],
         "axis": "all"
       },
       "US-002": {"functionality": "FUN-04", "units": ["SPEC-U-004"], "axis": "all"}
     },
     "slice_plan": "4_changes/CHG-001/3_deliverables/releases/R1/backlog/SLICE-PLAN.md"
   }
   ```

   (abridged)

   ```json
   {
     "status": "closed",
     "release": "r1",
     "closed": {
       "date": "2026-11-28",
       "evidence": "../compras/r1-closing-check.md",
       "closed_by": {"ba": "Ana Ruiz", "technical_team": "Platform Team"},
       "stories": ["US-001", "US-002"]
     },
     "unblocked": ["r2"],
     "stale_derivations": []
   }
   ```

   (abridged)

   `/next --change CHG-001` now names the release it waits for: `/specs ALTA_PROV --change CHG-001 --release r2`.

3. **A late answer lands on a closed release.** The client answers one more question: "When a registration is saved to the suppliers table, the system shall record the user who entered it" (`Delta: ADDED`, surface `Suppliers table`). The answer is processed, the brief is compiled again and the final export is sealed again. Then the specs of the whole change put the new unit on `r1`, which is closed.

   ```text
   /resolve-gaps ALTA_PROV --source ../compras/late-row.md --change CHG-001
   /brief ALTA_PROV --change CHG-001
   /export ALTA_PROV --artifact brief --change CHG-001 --final
   /specs ALTA_PROV --change CHG-001
   /next ALTA_PROV --change CHG-001
   ```

   ```json
   {
     "change_id": "CHG-001",
     "closed": ["GAP-QUALITY-WEAK-WORD-SMELL"],
     "gap_counts": {"open": 9, "closed": 12, "blocking_open": 0, "total": 21},
     "ears_rows": ["REQ-EARS-010"]
   }
   ```

   (abridged)

   ```json
   {
     "change_id": "CHG-001",
     "path": "4_changes/CHG-001/3_deliverables/specs/specs.md",
     "units": ["SPEC-U-001", "SPEC-U-002", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006", "SPEC-U-007", "SPEC-U-008"],
     "functionalities": ["FUN-01", "FUN-02", "FUN-03", "FUN-04"],
     "preserved": ["REQ-EARS-003", "REQ-EARS-008"],
     "prd": "4_changes/CHG-001/3_deliverables/prd/prd.md"
   }
   ```

   (abridged)

   ```json
   {
     "change_id": "CHG-001",
     "key": "series_closed_units",
     "title": "Move what landed on a closed release",
     "text": "These units of CHG-001 landed on a release that is already closed and nobody builds them: SPEC-U-008 (r1). Move them to the open release r2 with the command below (one at a time).",
     "command": "/split ALTA_PROV --change CHG-001 --move --unit SPEC-U-008 --from r1 --to r2 --reason TEXT --ba NAME --tech NAME"
   }
   ```

   (abridged)

4. **Move it to an open release.** Nothing is built in `r1` again. `/split --move --unit` sends the unit to `r2`, dates the move in `4_changes/CHG-001/2_work/series/scope_changes.md`, and `/next` asks for the specs of `r2`, which now carry it.

   ```text
   /split ALTA_PROV --change CHG-001 --move --unit SPEC-U-008 --from r1 --to r2 --reason "the late row belongs to the approval, which r1 already delivered" --ba "Ana Ruiz" --tech "Platform Team"
   /specs ALTA_PROV --change CHG-001 --release r2
   ```

   ```json
   {
     "status": "moved",
     "change": {
       "unit": "SPEC-U-008",
       "from": "r1",
       "to": "r2",
       "reason": "the late row belongs to the approval, which r1 already delivered"
     },
     "releases_changed": ["r2"],
     "stale_derivations": []
   }
   ```

   (abridged)

   ```json
   {
     "change_id": "CHG-001",
     "status": "derived",
     "release": "r2",
     "units": ["SPEC-U-002", "SPEC-U-008"],
     "path": "4_changes/CHG-001/3_deliverables/releases/R2/specs/specs.md",
     "functionalities": ["FUN-02", "FUN-04"]
   }
   ```

   (abridged)

   From here `r2` is built like `r1` (backlog, stories Done, close), then `r3`. If every release were closed when the new unit arrived, there would be no release to move it to: `/next --change` and `/validate --change` would both ask for a new release proposed with `/split --propose` ([page 09](09-big-changes-in-releases.md#9-a-new-unit-lands-on-a-closed-release)).

| Goes in | Comes out |
| --- | --- |
| The sealed final brief of the change | `4_changes/CHG-001/2_work/series` (assessment, dated moves), the index and the release guide in `4_changes/CHG-001/3_deliverables/releases/`, and `4_changes/CHG-001/3_deliverables/releases/R<n>/project-brief.md` |
| `--release rN` with `--change CHG-001` | `4_changes/CHG-001/3_deliverables/releases/R<n>/specs`, `4_changes/CHG-001/3_deliverables/releases/R<n>/backlog` (slice plan), the stories in `3_deliverables/backlog` |
| The closing check of a release | The release closed in `partition.json`, evidence kept |
| A late answer | A new requirement (`REQ-EARS-010`) and a unit that `/next` asks you to move |

### What you have now

A change cut into three releases, `r1` closed with evidence, a late requirement moved to `r2` with a dated record, and `r2` ready to derive its stories. The sealed brief of the whole change is untouched: the cut is the series, not the brief.

**Decision points.** The assessment suggests, the team decides, and a warning such as `new_actors` (the border adds a role) is a prompt to look at the split, never a block: the three escalation warnings are explained on [page 09](09-big-changes-in-releases.md). `--keep-single` (on `/sources --change CHG-001 --keep-single --reason "..."`) records that you chose to keep one delivery. A story that is already In Progress, In Review, Blocked or Done is never regrouped away.

**If something goes wrong.** A close is refused while a story is not Done; a move straight back is refused until a written criterion decides it; `--release` with `--change` needs a confirmed series (exit 4). See [page 13](13-when-something-went-wrong.md). **Next:** [Big changes in releases](09-big-changes-in-releases.md).

---

## A project that started outside Sentinel

### The situation

The Purchasing team started the supplier registration project before using Sentinel. They have a brief they wrote themselves (objective, users, four numbered rules, three criteria, one decision) and a backlog of six stories they built in a spreadsheet and a tracker. You want Sentinel to take over from here: a brief it can check, open questions, and stories of its own, without losing what the team already wrote. The short version of this door is on [page 01](01-what-is-ignite-sentinel.md#where-do-i-start) and [page 03](03-first-project.md#if-the-project-was-already-started).

![A project that started outside Sentinel: the team brief is the main request, the team backlog is evidence, the brief settings are confirmed once, and Sentinel writes its own backlog later.](images/scenario-started-project.svg)

### What to ask

- "The project is already under way. I have the team's brief and the backlog the team built. Where do I start?"
- "Use ../compras/brief-team.md as the main request for ALTA_PROV, and load the team's backlog ../compras/backlog-team.md as one more source."
- "What is next for ALTA_PROV?"
- "Go through every rule and criterion of the team's brief."

### What comes out

1. **One main request, everything else as evidence.** Sentinel starts from one request: the most complete document, here the brief. Every other document is loaded with `/sync`, one at a time. The backlog is stored with its impact on the open questions; Sentinel does not import its stories.

   ```text
   /init ALTA_PROV
   /ingest ALTA_PROV --source ../compras/brief-team.md
   /sync ALTA_PROV --source ../compras/backlog-team.md --kind product
   ```

   ```text
   sentinel warning: Prose is stored and indexed, not interpreted: 10 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.
   ```

   ```json
   {
     "event_id": "EVT-001",
     "source_id": "F-02",
     "source_authority": {
       "source_id": "F-02",
       "authority": "client_document"
     },
     "impact_report": "workspaces/_own/projects/ALTA_PROV/2_work/sync_reports/backlog-team_impact_report.md",
     "path": "workspaces/_own/projects/ALTA_PROV/1_sources/product/backlog-team.md",
     "affected": ["GAP-001", "DEC-001", "DISC-003", "REQ-001"]
   }
   ```

   (abridged). The ten lines are lines of the backlog the file could not tie to any question. Nothing changed: no question closed, no story created. If a decision in the old material still holds, write it as an answer to the matching question, or ask the assistant for a cited analysis. The kind `product` gives the file its authority (`client_document`); change it with `/sources --id F-02 --authority KIND` when a rule of precedence may have to settle a contradiction with it.

2. **Ask what is next.** Sentinel asks for the brief settings once. The backlog warning rides along in the text until someone acts on it.

   ```text
   /next ALTA_PROV
   ```

   ```json
   {
     "key": "brief_settings",
     "title": "Confirm the brief settings",
     "text": "This project compiles the brief v2. Confirm its profile and genesis once with /brief; the suggested values come from the raw input, so check them first. Prose is stored and indexed, not interpreted: 10 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.",
     "command": "/brief ALTA_PROV --profile UI --genesis greenfield"
   }
   ```

   (abridged)

   The system exists, so say it extends it: `/brief ALTA_PROV --profile UI --genesis brownfield-extension`. After it, `/next` says `resolve_blocking`: the questions of the project stay open until someone answers them with a source cited; the old documents do not close any of them.

3. **A mature brief is not rewritten.** The team's brief carries ids (`RN-`, `CA-`, `Decision`), so Sentinel can inventory every element and measure what you have confirmed, as it does for a change. The inventory counts the 11 elements:

   ```text
   /extract ALTA_PROV
   ```

   ```json
   {
     "action": "inventory",
     "total": 11,
     "by_kind": {"rule": 4, "criterion": 3, "decision": 1, "section": 3},
     "coverage": {
       "state": "current",
       "total": 11,
       "covered": 0,
       "pending": 11,
       "text": "0 of 11 (Rules 0 of 4, Criteria 0 of 3, Decisions 0 of 1, Sections 0 of 3)"
     },
     "worksheet_path": "workspaces/_own/projects/ALTA_PROV/2_work/extraction/proposals_template.md"
   }
   ```

   (abridged)

   From there the assistant proposes what each element becomes, quoting the line, and you confirm by section (`/extract --proposals`, `--confirm`): the confirmed rows enter the requirements of the project. A brief with no written ids is not extracted; it is answered through questions as in [Scenario 1](11-scenarios-project.md#scenario-1-a-new-project-from-one-request).

| Goes in | Comes out |
| --- | --- |
| The team brief, with `/ingest` | The main request `F-01`, questions in `2_work/gaps.md`, the interview script |
| The team backlog, with `/sync` | Source `F-02` (kind `product`, authority `client_document`) in `1_sources/product`, with the questions it touches; no story |
| `/brief --genesis brownfield-extension`, `/extract` | The brief settings confirmed once; `.sentinel/state/extraction/inventory.json` (11 elements) |

### What you have now

A project that has the team's brief as its main request and the team's backlog as evidence, with the brief settings confirmed, an inventory of 11 elements to confirm, and the same questions every project gets. Sentinel will write its own backlog later, from the brief and the specs.

**What does not exist.** Sentinel does not read stories from Jira, Azure DevOps or a spreadsheet and turn them into its own stories, and it does not export its backlog back to them: no import, no export, no estimation. Keep the old backlog as the record of what was built, and let Sentinel's stories trace to its requirements.

**Decision points.** If the system already exists in code, ask the assistant to read it (`/harvest`, [Scenario 7](#scenario-7-an-existing-system)). If the project is only one change on something built, it is a change ([Scenario 11](#scenario-11-a-change-on-something-that-already-exists)). If more documents arrive later (minutes, a prototype, a new version), [page 10](10-new-source-midway.md).

**If something goes wrong.** A document in the wrong role can be retired or restored ([page 10](10-new-source-midway.md)); a refusal says what to do ([page 13](13-when-something-went-wrong.md)). **Next:** [From request to brief](04-from-request-to-brief.md).

---

## Next

The procedures behind these scenarios: [Open a change](07-open-a-change.md), [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md), [Big changes in releases](09-big-changes-in-releases.md) and [New source midway](10-new-source-midway.md). The scenarios of a project are on [page 11](11-scenarios-project.md), and what to do when a command refuses is on [page 13](13-when-something-went-wrong.md).

---

**Next:** [When something went wrong](13-when-something-went-wrong.md) · [Guide index](00-user-guide.md)
