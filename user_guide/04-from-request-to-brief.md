# From request to brief

## When to use this page

Use it when the first request has arrived and you need to turn it into a project brief the client has confirmed: load the evidence, ask the questions, process the answers, and know when discovery is ready for specs. [Your first project](03-first-project.md) walks the whole path once; this page goes deeper on each situation you meet before the specs.

## Ask it like this

Tell the assistant what you want in your own words. Each request below is a section of this page.

| You say | Section |
|---|---|
| "We just got a request. Start a project called ALTA_PROV and read ../compras/request_alta_en.md." | [A new request arrives](#a-new-request-arrives) |
| "Give me the five most important open questions, and write the interview script for the client." | [The request is only a few lines long](#the-request-is-only-a-few-lines-long) |
| "Add the Head of Purchasing as the business contact. Then pick the questions for tomorrow's meeting." | [Preparing a meeting and processing the minutes](#preparing-a-meeting-and-processing-the-minutes) |
| "The client returned the answers in ../compras/answers_alta_en.md. Process them." | [The client sent answers](#the-client-sent-answers) |
| "The client is not answering. Register this as an assumption and let me decide." | [The client does not answer and you need to move on](#the-client-does-not-answer-and-you-need-to-move-on) |
| "Read the request again and find what a reassuring word hid." | [You want the agent to find what you missed](#you-want-the-agent-to-find-what-you-missed) |
| "Write a context request for the technology team." | [A domain team must provide context](#a-domain-team-must-provide-context) |
| "Design sent an HTML prototype. Add it and list its screens." | [You have an HTML prototype](#you-have-an-html-prototype) |
| "Is the requirement ready for specs?" | [Is it ready for specs?](#is-it-ready-for-specs) |

Under each request the assistant runs a command. The commands are shown under every step, in case you type them yourself.

The example is the made-up project **ALTA_PROV**: a supplier registration form for the Purchasing team, with an approvals queue. Every output on this page comes from a real run of these exact commands. Each situation starts from its own state, named at its start (a new project, a project that has answers, and so on), so ids and counts can differ from one situation to the next: the record of the first answers is `CHG-001` in a project that loaded nothing before, `CHG-002` if minutes were loaded first, and the prototype is `F-08` or `F-09` depending on how many files came before it. Read ids from the output. Long answers are abridged where marked, and paths start at `workspaces/` (the tool prints the full folder path). Sentinel writes each workspace in the language of its sources: this page uses English files, so the questions, the interview script and the brief come out in English. A Spanish request gives Spanish outputs: the mature-brief section below is a Spanish run.

<!-- Diagram source: user_guide/images/journey-project.mmd (re-render with tools/render_doc_diagrams.py) -->
![The project journey: the request arrives, the brief settings are confirmed once, then rounds of questions and answers repeat until /maturity says READY_FOR_SPECS, with /next naming the step at every point and side paths available at any time.](images/journey-project.svg)

In the picture, `/next` is the thread: at any point it names the one step to take now. The side paths at the bottom are the situations of this page.

## Concepts

### Evidence and sources

Every file you load becomes a numbered **source**: `F-01`, `F-02`, and so on. Sources live in the project's `1_sources/` folder, one sub-folder per kind of document: `request/`, `answers/`, `meetings/`, `conversations/`, `design/`, `technology/`, `regulations/`, `product/` and `quality/`. A file you drop in one of those folders *is* the source (Sentinel registers it where it is, with no copy); a file you pass from outside the project, such as `../compras/...`, is copied once into its kind folder. Sentinel replaces anything that looks like a secret (a password, a key, a token) in the file itself with a placeholder such as `<SECRETO:credential>`, keeps the original in `.sentinel/cache/originals/` (git-ignored, it never leaves your machine) and lists what it replaced so you can check. Sentinel also flags passages that look like instructions to an AI and leaves them out of the analysis. When two sources contradict each other, Sentinel opens a blocking question instead of picking one. `/sources` lists the sources and lets you say which version governs. A file left at the root of `1_sources/` is *unsorted*: it is registered but no cross-read and no precedence rule uses it until you give it a kind with `/sources ALTA_PROV --id F-NN --kind KIND`.

The source register is `workspaces/_own/projects/ALTA_PROV/.sentinel/state/source_manifest.json`. A source loaded with `/sync` shows its role (its *authority*), for example `minutes` for committee minutes or `unclassified` when Sentinel cannot tell; `/sources ALTA_PROV --id F-06 --authority KIND` sets it. Files Sentinel writes itself (a cross-read in `2_work/crosses/`, the harvest in `2_work/harvest/`) keep their row but are listed apart as Sentinel readings, and an agent analysis passed with `--source ANALYSIS.json` never gets a row.

### Gaps

A **gap** is something missing, ambiguous, risky or unverifiable, written as a question for a person. A gap is not a failure: it is how Sentinel avoids inventing. Each gap has:

- an id, such as `GAP-SCOPE`, which you keep next to the answer so Sentinel can match them;
- a **lens**, the point of view it belongs to: business, product, technical, design, quality, compliance or delivery;
- a **severity**: critical, high, medium or low. Critical and high gaps **block** by default: specs wait until they are closed. (You can change which severities block in the project's `sentinel.config.yaml`.)
- a **status**:

| Status | What it means |
|---|---|
| `OPEN` | Nobody has answered yet. |
| `ANSWERED` | An answer arrived, but the decision is not confirmed yet. A blocking gap here still blocks. |
| `PARTIALLY_CLOSED` | Some information arrived, not enough (for example "TBD"). |
| `CLOSED` | A confirmed, real answer closed it. |

**What counts as already said.** The checklist looks for words in the request. A section heading such as `## Objective` or `## Users` with a body under it answers `GAP-OBJECTIVE` or `GAP-USERS`, unless every line of the body reads as a negation ("without", "not yet", "sin"). Business rules are different: a `## Business rules` list of `BR-01`, `BR-02` rows still opens `GAP-BUSINESS-RULES`, because a client's list may be incomplete. Answer it by confirming the list is complete or adding what is missing.

You do not send the client the working list of gaps. You send an **interview script**: the same open questions, blocking ones first, grouped by topic (or by person once you register who owns which topic), with a short form under each one. The client fills the form; `/resolve-gaps` reads the answers back. A gap closes only when its answer says `Decision status: confirmed` (or `not applicable`, which records something as out of scope).

### The brief

The **project brief** is the main document of discovery: what the project is for, who uses it, the scope, the design, technical and governance views, and what is still unknown. Sentinel writes it; you never type into it. It lives at `workspaces/_own/projects/ALTA_PROV/3_deliverables/brief/project-brief.md`. Every statement in it cites the source or answer it came from. Where nothing confirms a point yet, the brief says so with a **pending mark** such as `⏳ PENDING (GAP-SCOPE)`, which names the question that will fill it. Each confirmed answer rewrites only the places it fills.

Before the first brief, you confirm two **brief settings**, once:

- the **profile**, what kind of system it is: `UI` (screens and a backend), `API`, `BAT` (batch), `INT` (integration with a third party), `MIG` (legacy migration), `REG` (regulatory), `MT` (multi-tenant platform); you can combine them;
- the **genesis**, where the project starts: `greenfield` (new), `brownfield-integration` (uses an existing system), `brownfield-extension` (extends one) or `brownfield-replacement` (replaces one).

These decide which parts of the brief are required. Sentinel proposes values from the request; you confirm them.

### Maturity, health and verdict

**Maturity** answers "is discovery ready for specs?". `/maturity` says `READY_FOR_SPECS` when no blocking gap is left, or `BLOCKED` with the list of blocking gaps. It also gives a **maturity score** from 0 to 1 that shows progress; the score is not a gate.

**Health** answers "is anything in the way?". It is `CLEAN` or `DIRTY`. `DIRTY` means something needs attention first: blocking questions are still open, a protected file was edited by hand, or a document is out of date after a change. A project just created is `CLEAN`: what is still to do (load the request, index a node) shows as `pending`, which never blocks. While health is `DIRTY`, `/backlog`, `/quality` and `/refine-backlog` refuse, and they say which commands to run, in order; they compute that at the moment you run them. The `/status` verdict also lists every blocker of health, so it never says it is ready next to a `DIRTY` health. `/health` lists every finding; the `health` line of `/status` shows the same verdict, computed at that moment (`/status` writes nothing).

**Verdict** answers "can the team build from this?". `/status` says `READY`, `READY_WITH_WARNINGS` or `NOT_READY`, with the reasons. A project can be mature enough for specs and still be `NOT_READY` to build, for example while the brief has pending marks that block.

## A new request arrives

**When this happens.** The first real input arrives: a request, a brief, a guide or a set of notes.

**What to do.** Talk to your assistant in plain language, one step at a time. The commands are only for people who work in a terminal.

1. Create the project and load the request.

   **Tell the assistant:** "We just got a request from Purchasing for a supplier registration form. Start a project called ALTA_PROV and read this request: ../compras/request_alta_en.md."

   **You'll see:** The assistant confirms that the project is created and that it read the request. It keeps a copy of the request with any secrets masked. It lists the ids of what it created, not a count of questions: ask for the status to see how many open questions (the *gaps*) there are.

   **What it means:** The project now has a place to keep everything, and the questions the request left unanswered are written down so none is forgotten.

   ```text
   /init ALTA_PROV
   /ingest ALTA_PROV --source ../compras/request_alta_en.md
   ```

   In a Claude Code clone, if `/init` starts Claude Code's own project setup, send `/sentinel /init ALTA_PROV` instead.

   | In | Out |
   |---|---|
   | `../compras/request_alta_en.md`, read from the folder you run Sentinel from | A copy at `workspaces/_own/projects/ALTA_PROV/1_sources/request/request_alta_en.md`, the source register `.sentinel/state/source_manifest.json`, the requirement `3_deliverables/brief/requirements.md` and the open questions in `2_work/gaps.md` |

   Real result of `/ingest` (abridged):

   ```json
   {
     "raw_id": "RAW-001",
     "secret_redactions": 0,
     "source_conflicts": { "source_id": "F-01", "facts": 0, "contradictions": [], "...": "..." },
     "requirement_id": "REQ-001",
     "gap_id": "GAP-001",
     "requirement_unit_ids": ["RU-001", "RU-002", "RU-003", "RU-004"],
     "...": "..."
   }
   ```

   `/status ALTA_PROV` gives the count: in this run, `"project_language": "en"`, 25 gaps, 2 of them blocking (`GAP-ACCEPTANCE` and `GAP-USERS`). The brief of the next step adds five more questions about its sections, which is why later counts show 30.

2. Say what kind of system this is, once.

   **Tell the assistant:** "It's a new backoffice form built from scratch, with a user interface. Write the project brief."

   **You'll see:** The assistant writes the project brief and tells you that some parts are marked as pending, wherever the request does not give an answer yet. If you were not sure what kind of system it is, it first asks you to confirm the settings and proposes values taken from the request.

   **What it means:** The *profile* says what the brief must cover (here, a user interface); the *genesis* says whether you build from scratch or change an existing system. The pending marks are the places the client still has to answer.

   ```text
   /brief ALTA_PROV --profile UI --genesis greenfield
   ```

   | In | Out |
   |---|---|
   | The two settings, as you confirm them | `workspaces/_own/projects/ALTA_PROV/3_deliverables/brief/project-brief.md` and the compile report `.sentinel/state/brief/brief_compile_report.json` |

   If you are not sure of the values, run `/next ALTA_PROV` first: until you confirm them it answers *Confirm the brief settings* and proposes values from the request.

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

   Real result of `/brief` (abridged): the report follows the sections of the brief itself (§1 to §6, with the titles the brief shows). Each section counts its filled subsections, lists the pending ones and names the gaps that will feed it.

   ```json
   {
     "brief_section_readiness": {
       "coverage_score": 0.18,
       "sections_populated": 5,
       "sections_total": 6,
       "sections": {
         "2": {
           "status": "partial",
           "title": "Business Lens",
           "subsections_filled": 1,
           "subsections_total": 5,
           "evidence_citations": 1,
           "pending_subsections": ["2.2", "2.3", "2.4", "2.5"],
           "feeding_gaps": ["GAP-USERS"]
         },
         "...": "..."
       },
       "brief_version": 2
     },
     "warnings": [
       "Section 2 (Business Lens) has 1 of 5 subsections filled (pending 2.2, 2.3, 2.4, 2.5); feed it via `GAP-USERS`.",
       "..."
     ],
     "...": "..."
   }
   ```

3. Ask what to do next.

   **Tell the assistant:** "What should I do next on ALTA_PROV?"

   **You'll see:** *Waiting for client answers*. The assistant tells you to send the client the interview script (the list of open questions, ready to send) and to come back when the answers arrive.

   **What it means:** Sentinel has done what it can until the client replies. Go to [The request is only a few lines long](#the-request-is-only-a-few-lines-long) to plan the first round of questions.

   ```text
   /next ALTA_PROV
   ```

4. Load every later file (a guide, meeting notes, a prototype) as a new source, never as a second request.

   **Tell the assistant:** "Add the committee minutes to the project as a new source: ../compras/minutes_committee_en.md."

   **You'll see:** The assistant confirms the file was added and says what it changed in what the project knows.

   **What it means:** The project learns from the new file without replacing the first request or reopening questions already answered. The record it opens is an event, `EVT-001`: the log entry for the new source. Change ids (`CHG-nnn`) only exist for a change in the sense of [Open a change](07-open-a-change.md).

   ```text
   /sync ALTA_PROV --source ../compras/minutes_committee_en.md --kind meetings --note "committee 2026-11-14"
   ```

   A file from outside the project needs `--kind` (here `meetings`); Sentinel copies it once into `1_sources/meetings/`. If you saved the minutes straight into `workspaces/_own/projects/ALTA_PROV/1_sources/meetings/`, a bare `/sync ALTA_PROV` registers them where they are, with no copy and no `--kind`: the folder says the kind.

   Real result (abridged). Loading the same file twice is harmless: the second call answers `already_loaded` and writes nothing.

   ```json
   {
     "event_id": "EVT-001",
     "source_id": "F-02",
     "source_authority": { "source_id": "F-02", "authority": "minutes" },
     "affected": ["GAP-001", "DEC-001", "REQ-002", "DISC-003", "REQ-001"],
     "...": "..."
   }
   ```

   ```json
   {
     "project_id": "ALTA_PROV",
     "already_loaded": { "source_id": "F-02", "event_id": "EVT-001" },
     "source_id": "F-02",
     "source": "../compras/minutes_committee_en.md",
     "message": "minutes_committee_en.md is already loaded as F-02 (EVT-001); nothing was written."
   }
   ```

   The minutes were a plain sentence, so Sentinel printed `sentinel warning: Prose is stored and indexed, not interpreted: 1 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.` See [Preparing a meeting](#preparing-a-meeting-and-processing-the-minutes).

   **One more thing, if the note says something changed.** These minutes say a registration "must now be approved by" someone. Sentinel stores the line but cannot tell what it replaces, so it flags the note as a *semantic change* (a note that may change the meaning of something already agreed) and leaves the project health `DIRTY` until you look at it. The first sign is `/next`: after the first answers it names *Review the semantic change* with the command `/trace ALTA_PROV --reviewed EVT-001` (use the id it prints), and `/quality` refuses with exit 4 until you do. Either record the review (`/trace ALTA_PROV --reviewed EVT-001`, optionally `--reason "..."`; `"health": "CLEAN"` comes back) or write the change as an answer (`### GAP-...`) and run `/resolve-gaps`. The minutes changed no question and no document, but they are flagged for your review. More in [New source midway](10-new-source-midway.md).

### A mature request with numbered rules

**Tell the assistant:** "The request is a long brief with numbered rules (RN-), criteria (CA-), stories (HU-) and decisions (PD-), and a prototype. Cross it with the prototype and with itself, then go through every rule and propose what each one becomes."

If the request is a mature brief whose rules, criteria, stories or decisions carry an id, a mention is not a resolution: the assistant goes through it element by element, with the same coverage a change gets. It writes the cross-reads with literal quotes, proposes each element with the lines it read, and you confirm; what is flagged is confirmed one by one. The confirmed rows enter the requirements table of the project and the brief transcribes them, it does not rewrite them. A request without written ids (a few lines, the usual first request), a project that already has specs, and a project on the brief v1 do not see any of this.

One thing may surprise you. A mature brief is still asked some of what it already says. An objective or users heading with a body counts as the answer ([see Gaps](#gaps)), but a body that reads as a negation does not: this brief's objective says "sin firmas en papel" ("without paper signatures"), so `/ingest` opens the blocking questions `GAP-OBJECTIVE`, `GAP-SCOPE` and `GAP-ACCEPTANCE`, and once the brief settings are confirmed `/next` says *Waiting for client answers* before it offers the cross-reads. Answer them first, quoting the brief as the evidence. In the run below, the mature brief is a Spanish file (the cross-read files use Spanish markers), so its workspace is in Spanish; the commands and the order are the same in any language.

```text
/ingest ALTA_PROV --source ../compras/brief_alta_proveedores.md
/brief ALTA_PROV --profile UI --genesis brownfield-extension
/resolve-gaps ALTA_PROV --source ../compras/answers_brief_maduro_es.md
/sources ALTA_PROV --load ../compras/prototipo-alta-proveedor.html --role diseno_nuevo
/cross ALTA_PROV --kind diseno --claims ../compras/cruce_diseno.md
/cross ALTA_PROV --kind contradicciones --claims ../compras/cruce_contradicciones.md
/extract ALTA_PROV
/extract ALTA_PROV --proposals ../compras/propuestas.md
/extract ALTA_PROV --confirm all
/brief ALTA_PROV
```

| In | Out |
|---|---|
| The brief, the prototype, the cross-read files (the assistant writes them with the `sentinel-discovery` skill) and the proposals file | `.sentinel/state/extraction/inventory.json` (19 elements in this run: 5 rules, 4 criteria, 3 stories, 1 decision, 6 sections), the proposals worksheet `proposals_template.md`, `review.md`, and rows `REQ-EARS-nnn` in `3_deliverables/brief/requirements.md` |

What the real run showed:

- Right after `/ingest`: 17 gaps, 3 of them blocking (`GAP-ACCEPTANCE`, `GAP-OBJECTIVE`, `GAP-SCOPE`), and `/next` asked to confirm the brief settings. After `/brief --profile UI --genesis brownfield-extension`: 24 gaps (the brief adds its own questions), the same 3 blocking, and `/next` named `resolve_blocking`. After the three answers, `/next` named `crosses`: *Register the cross-reads of the request ... Missing: contradicciones.* Once the prototype is loaded it asks for both reads (`diseno`, `contradicciones`).
- Each cross-read opens its own blocking questions (here `GAP-CON-...` for the contradiction between two thresholds in the brief and `GAP-DIS-...` for the divergence with the prototype). Until they are answered `/next` goes back to *Waiting for client answers*; the extraction itself does not wait for them.
- `/extract --proposals` recorded `RN-01`, `RN-03`, `RN-04` and `RN-05`. `/extract --confirm all` confirmed `RN-01`, `RN-04` and `RN-05` and **held** `RN-03` (the rule the brief contradicts itself on); the held one is confirmed after its question is answered. Confirmed rows came out as `REQ-EARS-002` and `REQ-EARS-003`.
- Without `--change`, the project is the scope; `--accept-new`, `--decline-new` and the consolidation options stay with a change.
- **A rule you already answered as a gap is compared, not duplicated.** If the same business rule reached the project twice, once as a gap answer (for example `GAP-BUSINESS-RULES` answered with `REQ-EARS-004`) and once as a confirmed extraction row (`BR-04`, source `EXT:BR-04`), Sentinel finds the pairs by their text and opens one question per pair, `GAP-COV-*`, high and blocking for `/specs` and `/backlog`: *"Are REQ-EARS-004 (gap answer) and REQ-EARS-008 (the extraction row BR-04) the same rule? Options: (A) one rule, keep REQ-EARS-004's wording (REQ-EARS-008 is replaced); (B) one rule, keep REQ-EARS-008's wording (BR-04; REQ-EARS-004 is replaced); (C) two different rules, keep both."* `/next` names it with its own key, `overlap_question`, ahead of the blocking gaps; every pair above the similarity threshold is asked on its own, so a second similar row is never kept silently. Until you answer, both rules are held pending and neither builds a story. Answer in a responses file with `Option: A`, `B` or `C` under the question's id and run `/resolve-gaps`: A replaces the extraction row, B replaces the gap rule, C keeps both. Similar text never decides: only your letter does. A rule that is word for word the same as the other is the same rule, so nothing is written twice and nothing is asked (unless the extraction row is one the request leaves to confirm: a confirmed answer is never the same as a speculative row, so both are written and the question is asked) (`/extract --confirm` lists it under `rules_already_decided`). Sentinel remembers the twin it did not write: if the row that stands for it is later rejected, reworded or replaced by one of your answers, the twin is written back as its own row, so a decision is never lost silently. When one rule sits in several pairs, two answers that would replace the same rule twice, or chain one replacement into another (for example `A` on one pair and `B` on another), cannot both apply: the later question stays open with a note that says why, and nothing is retired by it until you answer again. The order does not matter: the same pairs are asked when the gap answer comes after the extraction, and running `/extract --confirm` again opens nothing new. This applies to the project's own requirements; a change reconciles its rows with its own questions (see [Open a change](07-open-a-change.md)).

`/next` names each of these steps by a key (`crosses`, `extract_inventory`, `extract_proposals`, `extract_confirm`), then `brief` again so that the brief transcribes the extraction.

When a step of this path refuses:

- The request has no element ids: `/cross` and `/extract` refuse (exit 4) with *The request of ALTA_PROV has no rules, criteria, stories or decisions with an id (RN-, CA-, HU-, PD-): element-by-element extraction does not apply; continue with /next ALTA_PROV*. Nothing is missing; follow `/next`.
- A cross-read file is rejected whole (exit 3, *Cross-read rejected*, one line per problem with its line number) when a quote is not word for word in a source of its role, or a claim has the wrong number of quotes for its tag (a `CONTRADICTION` needs two request quotes and no design quote; a `DIVERGENCE` one of each). Nothing is recorded; fix the lines it names and record the file again.
- A proposals file records nothing when a proposal has no `Lines` range or its quote is not literal in the element (exit 3, each rejected element named). `--confirm all` holds back what is flagged; confirm those one by one with `--confirm-item`. `--confirm all` with nothing proposed yet confirms nothing, exits 0 and says so in a note: propose first (`--proposals`), then confirm.
- `--accept-new`, `--decline-new`, `--consolidate`, `--confirm-replacement` and `--keep-text` belong to a change; on the project they refuse (exit 3, *... belongs to a change: it goes with --change CHG-NNN*).

**How you know it worked.** The assistant can show you a list of open questions for the project. Asking "what next?" no longer asks you to confirm the brief settings. The project brief exists, with pending marks where an answer is missing.

**If something goes wrong.** More cases are in [When something went wrong](13-when-something-went-wrong.md).

- The assistant says it cannot find the file: the path is read from the folder you work in. Check the name and where the file is. Real: `sentinel error: --source file not found: ../compras/missing.md`, exit 3, with the next step *Check the path; it is read relative to the folder you run Sentinel from*.
- A second `/ingest` is refused, because it would replace the original and reopen every answered question. Real: `sentinel error: ALTA_PROV already has its primary requirement (request_alta_en.md); a second /ingest would replace it and reopen every answered gap.` (exit 4). The next step names both ways out: `/sync ALTA_PROV --source ../compras/note_short_alta_en.md` to add the file, or `/ingest ... --replace` to replace the first request on purpose (see [a wrong file was ingested](13-when-something-went-wrong.md#a-wrong-file-was-ingested)).
- `/brief` with an unknown profile stops and lists the valid values (`unknown profile: XX; use UI, API, BAT, INT, MIG, REG, MT`, exit 3). Several profiles go together as `--profile UI,REG`. A `MIG` profile needs `--genesis brownfield-replacement`; a contradictory pair keeps `GAP-BRIEF-PROFILE` open.
- Settings that are incomplete (only `--profile`) or contradictory (`--profile MIG --genesis greenfield`) are saved, the brief is still written and the command exits 0, but a warning on standard error says the settings are not confirmed and proposes values. Real: `sentinel warning: the brief settings are not confirmed: genesis still missing; GAP-BRIEF-PROFILE stays open. Run /brief ALTA_PROV --profile UI --genesis greenfield.` Run the command it proposes (or your own pair); until then `/next` keeps asking for the settings.
- If you skip step 2, the assistant keeps asking for it (`/next` and `/status`), and `/specs` and `/backlog` refuse.
- A binary file that is not `.docx`, `.xlsx` or `.pptx` (a PDF, a corrupt Office file) is refused with exit 3; convert it to Markdown. Other UTF-8 text files are stored as Markdown with a warning.
- Older projects can keep the earlier brief format with `/init ALTA_PROV --brief-version 1` (11 sections, no pending-mark places).
- Before `/ingest` there is nothing to measure. `/export --artifact gaps --format interview` and `/gaps --top 5` refuse with exit 4 and the next step `/ingest ALTA_PROV --source PATH`; `/maturity` does not refuse: it answers `BLOCKED` with no blocking gaps listed and zero everywhere.

## The request is only a few lines long

**When this happens.** The request is a paragraph or a vague idea, and the list of open questions comes back long (thirty or more is normal). The example here is a two-line note from Purchasing (`../compras/note_short_alta_en.md`: "The supplier registration has to improve: today it takes too long and data gets lost."), loaded as the request of a new project.

**What to do.**

1. Ask for the few questions that matter most now, not all of them.

   **Tell the assistant:** "Give me the five most important open questions for ALTA_PROV."

   **You'll see:** Five questions, the most severe first, each with the options Sentinel can cite (always including *Leave pending*). They are also saved as a short document you can read before the meeting.

   **What it means:** A long list gets shallow answers. A round of about five gets real ones.

   ```text
   /gaps ALTA_PROV --top 5
   ```

   | In | Out |
   |---|---|
   | The open gaps | `workspaces/_own/projects/ALTA_PROV/2_work/gap_round.md` |

   Run `/brief ALTA_PROV --profile UI --genesis greenfield` once before this step (the brief adds five questions about its sections to the list). Without it the same command shows 25 open and 20 remaining, and the fifth question is `GAP-BACKLOG-SLICING-READINESS`. Real result for the thin note after the brief (abridged: 31 gaps, 4 of them blocking):

   ```json
   {
     "project_id": "ALTA_PROV",
     "round": [
       { "id": "GAP-SCOPE", "kind": "client", "lens": "product", "severity": "critical",
         "question": "What is explicitly in scope and out of scope?",
         "choices": [ { "label": "-", "text": "Leave pending", "recommended": false, "inferred": false } ], "...": "..." },
       "..."
     ],
     "open_total": 31,
     "remaining": 26,
     "path": ".../workspaces/_own/projects/ALTA_PROV/2_work/gap_round.md"
   }
   ```

   The first round was `GAP-SCOPE`, `GAP-OBJECTIVE`, `GAP-USERS`, `GAP-ACCEPTANCE` and `GAP-BACKLOG-SLICING-READINESS`: the four blocking questions come first and the rest of the five is filled with medium ones. A round never leaves a blocking question out while it lists a medium one; if more questions block than the number you asked for, the round brings every blocking one in full and says how many go over (`blocking_over_top` and `message` in the answer).

2. Prepare the questions for the client.

   **Tell the assistant:** "Write the interview script to send to the client."

   **You'll see:** A document with every open question, blocking ones first, each with empty fields for the answer, the owner, the evidence and the decision status. If you registered who answers what, the questions are grouped by person (see the next situation).

   **What it means:** Send this document, not your working list. It holds all open questions, not only the five of the round.

   ```text
   /export ALTA_PROV --artifact gaps --format interview
   ```

   | In | Out |
   |---|---|
   | `2_work/gaps.md` | `workspaces/_own/projects/ALTA_PROV/3_deliverables/exports/gaps-interview.md` |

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

   Each question starts with a code such as `GAP-SCOPE`. The script opens with the line "These are the questions we need answered to complete the requirement, the most urgent first.", then a *Blocking questions* part and a *Follow-up questions* part, grouped by topic. Under each question the client fills four lines: *Answer*, *Owner / source*, *Evidence or reference* and *Decision status*:

   ```markdown
   ### GAP-USERS

   **1.** Which users, personas, or roles are in scope?

   - Answer:
   - Owner / source:
   - Evidence or reference:
   - Decision status:
   ```

   Send this file, not `gaps.md`, which is your working list.

3. When the answers come back, go to [The client sent answers](#the-client-sent-answers), then ask for the next round of five. Rounds repeat until nothing blocks. In this run, round 1 closed `GAP-SCOPE`, `GAP-OBJECTIVE` and `GAP-USERS` (3 closed, 1 blocking left: `/maturity` said `BLOCKED` with `GAP-ACCEPTANCE`). The second round of five opened with the blocking question still open (`GAP-ACCEPTANCE`) and went on with four medium ones (`GAP-BACKLOG-SLICING-READINESS`, `GAP-BRIEF-S1` to `S3`; 23 remaining), and the acceptance answer closed the last blocking one: `/maturity` said `READY_FOR_SPECS`, with a maturity score of 0.065 (the score shows progress; it is not a gate).

If you received many unrelated requests at once and are not sure how many projects they are, ask the assistant to group them by theme before you create anything ("triage these requests"). It cites each source and creates nothing; it uses the `sentinel-intake-triage` skill before `/init`.

**How you know it worked.** The round lists at most the number of questions you asked for and says how many remain. The interview script opens with "These are the questions we need answered to complete the requirement, the most urgent first."

**If something goes wrong.** The assistant says it cannot plan a round before the request is loaded: load the request first. Real: `sentinel error: Cannot plan a round before /ingest creates 2_work/gaps.md.` (exit 4, next step *Run /ingest first*). In a workspace that only has a change, `/gaps --top` does not apply to the change: real, `sentinel error: ALTA_PROV only has changes: /gaps --top does not apply to the change, which has no round planner; use /next --change or /gaps --change --id GAP --impact` (exit 4, next step `/next ALTA_PROV --change CHG-001`). For the change's script use `/export ALTA_PROV --artifact gaps --format interview --change CHG-001`.

## Preparing a meeting and processing the minutes

**When this happens.** You will meet stakeholders (the sponsor, the head of purchasing, the tech lead) and want each one to get their own questions. After the meeting you have the minutes.

**What to do.**

1. Register who answers for each area.

   **Tell the assistant:** "Add the Head of Purchasing as the business contact for suppliers, the Product Owner for product, and the Tech Lead for technical questions."

   **You'll see:** The assistant confirms each person it registered.

   **What it means:** Questions will be routed to these people. Sentinel never invents an owner: an area nobody covers stays "no contact named yet".

   ```text
   /stakeholders ALTA_PROV --add --name "Head of Purchasing" --domain business --topic suppliers
   /stakeholders ALTA_PROV --add --name "Product Owner" --domain product
   /stakeholders ALTA_PROV --add --name "Tech Lead" --domain technology
   ```

   | In | Out |
   |---|---|
   | The name, the area (`--domain`) and optionally a topic | `workspaces/_own/projects/ALTA_PROV/2_work/stakeholders.md`; each person gets an id (`STK-001`) |

   `--domain` must be one of `business`, `product`, `technical`, `design`, `quality`, `compliance` or `delivery` (`technology`, `frontend` and `backend` are saved as `technical`: the third command above registered `"domain": "technical"`). `/stakeholders ALTA_PROV` alone lists them.

2. Pick the questions for this meeting and write the script.

   **Tell the assistant:** "Pick the five questions for this meeting and write the interview script."

   **You'll see:** The script groups the questions under each person's name, plus a group for questions with no contact yet.

   **What it means:** Each stakeholder gets only their own questions.

   ```text
   /gaps ALTA_PROV --top 5
   /export ALTA_PROV --artifact gaps --format interview
   ```

   In the real script the headings became *Questions for Head of Purchasing* (`GAP-USERS` and the business questions), *Questions for Product Owner*, *Questions for Tech Lead* and *Questions with no contact named yet* (here `GAP-ACCEPTANCE`, a quality question nobody was registered for).

3. After the meeting, bring the result in. If you have the answered interview script, tell the assistant so; if you have free-text minutes, an email or a call note, give it as a new source.

   **Tell the assistant:** "The client answered the interview script: ../compras/answers_alta_en.md. Process it." Or: "Here are the minutes of the committee of 14 November: ../compras/minutes_committee_en.md. Add them to the project."

   **You'll see:** For answers: which questions closed, which closed partly and which were not recognised. For minutes: the record is stored, checked against the other sources, and its impact is reported. Free text is stored and searchable, but not interpreted; the assistant tells you which lines changed nothing and suggests writing them as answers.

   **What it means:** Only an answer with the decision status "confirmed" closes a question; a "pending" answer is recorded but leaves it open. Minutes can also contain answer blocks, which close questions with the same rules. For a long raw transcript, ask for a digest: it proposes the answers and decisions it can cite and applies nothing.

   ```text
   /resolve-gaps ALTA_PROV --source ../compras/answers_alta_en.md
   /sync ALTA_PROV --source ../compras/minutes_committee_en.md --kind meetings --note "committee 2026-11-14"
   ```

   The answer blocks are the `### GAP-...` sections. In the real run, minutes that were a plain sentence changed nothing, and `/sync` said so (the warning is on [A new request arrives](#a-new-request-arrives)). Minutes that carry an answer block (`../compras/minutes_with_answer_en.md`, with a `### GAP-BUSINESS-RULES` block under the sentence) closed that question: the result lists `"sync_closed_gaps": ["GAP-BUSINESS-RULES"]`, and the sentence above the block still changed nothing. For a raw transcript add `--digest`; to turn a sentence into a cited change, pass `--analysis FILE` (the agent writes it with a skill).

**How you know it worked.** The script groups questions under each person's name. Questions answered as confirmed show as closed in the open-questions list.

**If something goes wrong.** The assistant refuses a contact area it does not know and lists the valid ones: pick the closest and put the detail in the topic. It also asks for the area when you forget it. Real messages (all exit 3):

- `Unknown --domain 'operations': it must name a lens, or no gap would ever be routed to this owner. Use one of: business, product, quality, technical, compliance, delivery, design (also accepted: backend = technical, frontend = technical, technology = technical).` Use the closest lens and `--topic` for the detail (`--domain business --topic operations`).
- `/stakeholders --add requires --domain: the lens this owner answers for. Use one of: ...` Add `--domain`.
- `/stakeholders --id/--name/--domain/--topic/--profile/--notes go with --add` You forgot `--add`.

## The client sent answers

**When this happens.** The client or a domain owner returned the answered interview script.

**What to do.**

1. Load the answers and look at where the project stands.

   **Tell the assistant:** "The client returned the answers in ../compras/answers_alta_en.md. Process them and tell me what's next."

   **You'll see:** The questions closed, closed partly and not recognised, then the next step. The brief is rewritten in place with the new facts.

   **What it means:** Each pending mark in the brief that matches an answered question is replaced by the answer.

   Under each `### GAP-...` heading the client filled `Answer`, `Owner / source`, `Evidence or reference` and `Decision status` (`confirmed`, `pending` or `not applicable`). The answered file of this run:

   ```markdown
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

   ```text
   /resolve-gaps ALTA_PROV --source ../compras/answers_alta_en.md
   /next ALTA_PROV
   ```

   | In | Out |
   |---|---|
   | The answered file | The answered file registered as a source in `workspaces/_own/projects/ALTA_PROV/1_sources/answers/answers_alta_en.md` (a file from outside the project is copied there once; if you answered a file inside `2_work/`, such as the interview script, Sentinel stores a dated snapshot `1_sources/answers/<YYYY-MM-DD>-<name>.md` and registers that), a report at `2_work/answer_reports/answers_alta_en_gap_resolution_report.md`, the brief rewritten in the places the answers fill, and `2_work/knowledge_state.md` and `.sentinel/state/discovery/development_readiness.json` refreshed |

   Real result of the first round (abridged; the real answer lists all 28 open ids):

   ```json
   {
     "event_id": "EVT-001",
     "path": ".../2_work/answer_reports/answers_alta_en_gap_resolution_report.md",
     "closed": ["GAP-USERS", "GAP-ACCEPTANCE"],
     "answered": [],
     "partially_closed": [],
     "open": ["GAP-BUSINESS-RULES", "GAP-PRD-PERSONA-DETAIL", "..."],
     "gap_counts": { "open": 28, "answered": 0, "partially_closed": 0, "closed": 2, "blocking_open": 0, "total": 30 },
     "closure_findings": [],
     "unknown_gap_ids": [],
     "brief_v2": { "summary": { "covered": 7, "pending_client": 15, "pending_domain": 56, "na": 7, "applicable": 78, "...": "..." }, "...": "..." }
   }
   ```

   The record id (`EVT-nnn`, key `event_id`) is the log entry of this answer round: an event, not a change request; JSON readers read `event_id`. If the answers came in another shape, the `sentinel-gap-response` skill helps put them in this one. The five questions about the brief itself (`GAP-BRIEF-S1` to `S5`) take one line with one piece per brief place, each starting with the place number (`1.2: ...`, `3.4: ...`): see [what the answers look like](06-deliver-and-follow.md#what-the-answers-look-like).

2. Repeat the round until the assistant stops saying it is waiting for the client.

   **Tell the assistant:** "What should I do next on ALTA_PROV?"

   **You'll see:** Either *Waiting for client answers* with a new round to plan, or "Run /specs ALTA_PROV. No blocking gap is open: /specs does not wait for the other gaps. Close them with /resolve-gaps whenever the answers arrive, or leave them marked as pending." (If the minutes of step 4 were loaded, `/next` first asks for the review described there.)

   **What it means:** With no blocking question left, you can go on to the specs.

   ```text
   /next ALTA_PROV
   ```

   A second round, with a file that has every case at once (`../compras/answers_alta_round2_en.md`: a confirmed answer without evidence, a vague answer, a pending answer and an id that is not in the project), answered like this (abridged):

   ```json
   {
     "event_id": "EVT-002",
     "closed": ["GAP-BUSINESS-RULES"],
     "answered": ["GAP-TECH-DATA-SOURCE"],
     "partially_closed": ["GAP-TECH-NFR"],
     "gap_counts": { "open": 25, "answered": 1, "partially_closed": 1, "closed": 3, "blocking_open": 0, "total": 30 },
     "closure_findings": [
       "GAP-BUSINESS-RULES: closed without a citation; fill 'Evidence or reference'.",
       "GAP-SUPPLIER-BLACKLIST: not in gaps.md, so its answer was not applied; check the id."
     ],
     "unknown_gap_ids": ["GAP-SUPPLIER-BLACKLIST"],
     "...": "..."
   }
   ```

### Is it ready for specs?

**Tell the assistant:** "Is the requirement ready for specs?"

```text
/maturity ALTA_PROV
```

| In | Out |
|---|---|
| The gaps and the brief | `workspaces/_own/projects/ALTA_PROV/2_work/requirement_maturity_report.md` (domain readiness and the verdict) and the readiness matrix `.sentinel/state/discovery/development_readiness.json` |

The readiness matrix is the file with the detail: for each of 16 areas (identity and value, actors, rules, and so on) and each lens it says whether the cell is `CONFIRMED`, `ASSUMED` or `OPEN`, with the evidence quote and the gap it hangs from. The report only holds the domain readiness table and the verdict. After the second round above the real answer was:

```json
{
  "readiness": "READY_FOR_SPECS",
  "blocking_gaps": [],
  "metrics": { "gap_total": 30, "gaps_closed": 3, "maturity_score": 0.05, "requirement_quality_score": 0.75, "...": "..." }
}
```

and the matrix summary was 7 cells confirmed, 0 assumed, 17 open. Before the answers, the same command listed the blockers (`"readiness": "BLOCKED"`, `"blocking_gaps": ["GAP-USERS", "GAP-ACCEPTANCE"]`).

`BLOCKED` is a result, not a refusal: `/maturity` exits 0 either way, and so does a `/brief` whose result says `"blocked": true` (a check stopped the brief phase; `/next` names *Fix what stopped the brief*). A script that reads only the exit code must read `readiness` and `blocked` too. An answer marked pending keeps a blocking question blocking: a `GAP-SCOPE` answered with `Decision status: pending` is `ANSWERED` and `/maturity` still lists it.

`/maturity` is for the project. A workspace that only has changes has no project brief to measure: it refuses with exit 4 and names the change forms. Real: `sentinel error: ALTA_PROV only has changes: /maturity measures the project brief, which does not exist. A change's readiness is shown by /next ALTA_PROV --change CHG-001`, and the next step is `/status ALTA_PROV --change CHG-001`. `/maturity` has no `--change` option.

`/resolve-gaps` does take `--change`, for the answers of one change: `/resolve-gaps ALTA_PROV --source PATH --change CHG-001` (this is the command `/next --change` names for a change in the project's workspace).

**If the project already has specs, health goes `DIRTY` after an answer.** Say the specs were written and a new answer arrives (`../compras/answers_alta_round3_en.md` confirms `GAP-TECH-DATA-SOURCE`). `/resolve-gaps` changes what the project knows, the specs no longer match it, and `/health` says so until you regenerate. Real result of `/health` right after (abridged):

```json
{
  "verdict": "DIRTY",
  "findings": [
    "Knowledge changed after downstream artifacts were generated; refresh affected brief/PRD/spec/backlog before implementation handoff. Impacted knowledge units: KLU-030, KLU-042."
  ],
  "warnings": [ "Derived artifact `specs` may have DRIFTED: its source(s) changed since generation: 3_deliverables/brief/project-brief.md. ...", "..." ],
  "...": "..."
}
```

`/backlog` refuses (`Cannot run /backlog while project health is DIRTY: knowledge changed after prd.md, specs.md were generated. Run /specs, then /backlog.`, exit 4), and `/next` says *Regenerate what the change made stale* with the command `/specs ALTA_PROV`. Running `/specs` makes `/health` answer `CLEAN` again, and `/next` names *Prepare the backlog*. A `CLEAN` health right after `/resolve-gaps` is only true when nothing was generated yet.

**How you know it worked.** The answered questions show as closed, and the matching pending marks in the brief are replaced by the answer.

**If something goes wrong.**

- An answer did not close its question. The question code does not exist in the project (unknown ones are listed in `unknown_gap_ids`), the decision status is not "confirmed" (unconfirmed answers never close a question, by design: `ANSWERED`), or the answer is vague ("TBD", "later"), in which case it stays partly closed with a note (*confirmed-but-vague: answer lacks usable content; ask for specifics*).
- An answer closed its question but the report flags it: there is no evidence line (`closed without a citation`). Add one next time.
- A question asking for rules or acceptance criteria closed with the note "EARS-eligible, not normalized": only answers written as testable sentences, such as "When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue", become requirements (`REQ-EARS-001`) and stories later. Propose that wording to the client. One answer can hold several such sentences: written one per bullet under `- Answer:`, each became its own requirement (`REQ-EARS-002` and `REQ-EARS-003` in the run).
- The same question appears twice in the file: Sentinel merges the answers and says so. If the two have different decision statuses the question does not close. Real: `GAP-QUALITY: answered in 2 sections with different decision statuses (confirmed; pending); the answers were merged and the gap does not close. Give one decision status for the whole answer.` Send it again with one decision status.
- The evidence line points at an example, sample data or the current practice ("example screen from the current practice"): the question stays `ANSWERED` with the note *example-source: an example never closes a rule; confirm it from a governing source*. Ask for the rule itself and the document that governs it.
- A confirmed answer that still says TBD, TBC or "to be defined" stays `PARTIALLY_CLOSED` (*confirmed-tbd*). Ask for the value.
- A `Closure reason:` line changes the outcome. `resolved_by_inference` leaves the question `PARTIALLY_CLOSED` until someone ratifies it (and it must cite an `ASM-*` id); `by_baseline` only closes inside a change, so in the project it stays `ANSWERED` with *by_baseline only applies within a change (--change)*. A reason Sentinel does not know, or `by_decision` without a `DEC-*` id in the evidence, leaves the question `PARTIALLY_CLOSED` and the report lists a finding (*unknown closure reason ...*, *closure 'by_decision' must cite a DEC-\* id*); the rest of the file applies. Correct the reason and run `/resolve-gaps` again ([An answer did not close its question](13-when-something-went-wrong.md#an-answer-did-not-close-its-question)).
- `Option: B` under a question that offers no options is ignored (finding *Option is ignored: the question has no options*); the answer is judged on its own.
- `Drafted by:` names an agent and `Owner / source` names no person: the question stays `ANSWERED` (it does not close) and the report says so. Name the person who decides in `Owner / source`, then run `/resolve-gaps` again.
- The new answer holds fewer rules than the ones already in force for that question: Sentinel opens a coverage question (`GAP-COV-*`, not blocking) instead of guessing which rules it replaces. See [A revised rule did not replace the old one](13-when-something-went-wrong.md#a-revised-rule-did-not-replace-the-old-one).
- An answer closed a question with the wrong content: see [A wrong answer was applied](13-when-something-went-wrong.md#a-wrong-answer-was-applied).
- The answers came as a meeting note or an email: give them as a source instead (see [Preparing a meeting](#preparing-a-meeting-and-processing-the-minutes)).
- A question is irrelevant: answer it as "not applicable" and say why.
- `/gaps --disposition` is only for questions an agent raised (see [You want the agent to find what you missed](#you-want-the-agent-to-find-what-you-missed)). `/gaps` takes `--id` only together with `--disposition`, `--impact` or `--accept-prior` (`--accept-kb` takes the gap id itself, with `--piece` and `--by`); alone it refuses (`/gaps --disposition goes with --id GAP-X`, exit 3).

## The client does not answer and you need to move on

**When this happens.** A question is blocking the project, the client is silent, and the team decides to go ahead on a reasonable guess.

**What to do.**

Start from a project where `GAP-USERS` is still open (before the client answered). An assumption whose `closes_gap` names a gap that is already closed is refused (exit 3): leave `closes_gap` out, or reopen the gap first (see [A wrong answer was applied](13-when-something-went-wrong.md#a-wrong-answer-was-applied)).

1. Register the guess as an *assumption*: a statement you proceed on without confirmation, with a human owner, a risk (how bad it is if wrong) and an uncertainty (how likely it is to be wrong), each low, medium or high.

   **Tell the assistant:** "We'll proceed assuming only Purchasing analysts enter registrations. Register it as an assumption owned by the Product Owner, high risk, citing the request."

   **You'll see:** The assistant confirms the assumption is registered and visible. If risk and uncertainty are both high, it flags "test before advancing" and suggests cheap ways to test it.

   **What it means:** The guess stays visible in the brief, the PRD and the readiness report. The assistant must quote, word for word, the evidence it rests on.

   ```text
   /assume ALTA_PROV --source ../compras/assumptions_alta_en.json
   ```

   | In | Out |
   |---|---|
   | A JSON file the `sentinel-assume` skill writes (below) | `workspaces/_own/projects/ALTA_PROV/2_work/assumptions.md`, with the assumption as `ASSUMED`, and `knowledge_state.md` refreshed |

   ```json
   {
     "assumptions": [
       {
         "id": "ASM-USERS-SCOPE",
         "lens": "business",
         "statement": "Only Purchasing analysts enter registrations; suppliers do not register themselves.",
         "owner": "Product Owner",
         "risk": "high",
         "uncertainty": "high",
         "justification": "The analyst enters the supplier's tax and bank details",
         "closes_gap": "GAP-USERS",
         "risk_category": "value"
       }
     ]
   }
   ```

   Each item has `id` (`ASM-...`), `lens`, `statement`, `owner`, `risk`, `uncertainty`, `justification` (the verbatim quote), and optionally `closes_gap` and `risk_category`. Real result (abridged):

   ```json
   {
     "assumption_id": "DISC-005",
     "path": ".../2_work/assumptions.md",
     "accepted": ["ASM-USERS-SCOPE"],
     "skipped_duplicates": [],
     "assumption_summary": {
       "total": 1,
       "by_status": { "ASSUMED": 1 },
       "high_risk_gap_ids": ["GAP-USERS"],
       "test_before_advancing_ids": ["ASM-USERS-SCOPE"],
       "...": "..."
     }
   }
   ```

   `/maturity` may report `READY_WITH_GOVERNED_ASSUMPTIONS` in `development_readiness.json` once no cell is open. Full options: [`assume`](16-command-reference.md#assume).

2. Understand what an assumption does not do: it never unblocks a blocking question.

   **Tell the assistant:** "What's next on ALTA_PROV?"

   **You'll see:** The assistant says an assumption is registered for that question, that it keeps the work visible but never unblocks, and that to move on without the client you confirm the answer in your own name.

   **What it means:** Moving on is your decision, taken on the record.

   Real `/next`:

   ```json
   {
     "key": "resolve_blocking",
     "title": "Waiting for client answers",
     "text": "Send the client the interview script (...) and run /resolve-gaps when answers return. An assumption is registered for GAP-USERS: it keeps the work visible but never unblocks. To move on without the client, confirm the answer in your own name with /resolve-gaps (Decision status: confirmed, Owner / source: you). ...",
     "command": "/resolve-gaps ALTA_PROV --source PATH"
   }
   ```

3. Take the decision in your own name. Save this as `../compras/ba_decision_alta_en.md`:

   ```markdown
   ### GAP-USERS
   - Answer: The first version is used by Purchasing analysts, who enter the registrations, and by the Head of Purchasing, who approves them.
   - Owner / source: Maria Lopez, BA (decision taken without a client answer)
   - Evidence or reference: request_alta_en.md, line 3
   - Decision status: confirmed
   ```

   **Tell the assistant:** "Process my decision in ../compras/ba_decision_alta_en.md."

   **You'll see:** The question closes, and an assumption linked to it is marked validated.

   **What it means:** The project moves on, and the record shows who decided.

   ```text
   /resolve-gaps ALTA_PROV --source ../compras/ba_decision_alta_en.md
   ```

   In the real run the result listed `"closed": ["GAP-USERS"]` and `assumptions.md` then read `ASM-USERS-SCOPE ... test before advancing ... GAP-USERS | VALIDATED`.

4. Later, the assumption is confirmed or proven wrong through the normal channels. If the client answers the linked question as confirmed, the assumption becomes validated. If a note says the assumption is invalid ("ASM-001 is invalidated: ..."), add it as a source: the assumption becomes invalidated, a question it was holding up opens again, and the brief, PRD, specs and backlog are marked out of date. See [The scope changes after the backlog exists](10-new-source-midway.md#the-scope-changes-after-the-backlog-exists).

**How you know it worked.** The project status lists the assumption among its warnings (`/status` warns "Test before advancing (high risk, high uncertainty): ASM-USERS-SCOPE."), and after your decision the assistant no longer waits for that question.

**If something goes wrong.** The assistant refuses the assumption because the quote is not found word for word in a loaded file: it must be exact, otherwise the question stays open. It also refuses because an assumption needs a human owner, or because risk must be low, medium or high. Real (exit 3):

- `ASM-USERS-SCOPE: justification quote is not found verbatim in local evidence. Assumptions need a cited basis; otherwise keep the gap open.`
- `owner is required and must be human-owned.`
- `risk must be low, med, or high.`

## You want the agent to find what you missed

**When this happens.** The checklist questions are answered, but you want a deeper look: hidden assumptions, risks, what one lens says against another.

**What to do.**

1. Ask for the kind of review you want.

   **Tell the assistant:** "Read the request again and find the gaps a reassuring word hid." Or: "Run a pre-mortem on ALTA_PROV." Or: "Scrutinize the project lens by lens against the domain context."

   **You'll see:** The assistant lists the new questions it found and any finding it refused. Every finding must quote a loaded file word for word, or it is refused.

   **What it means:** New questions are added with a mark of where they came from (the agent, the pre-mortem, the scrutiny). None of these closes a question.

   The agent writes a file with the matching skill (`sentinel-annotate`, `sentinel-challenge`, `sentinel-scrutiny`) and the command checks and merges it.

   ```text
   /annotate ALTA_PROV --source ../compras/annotate_alta_en.json
   /challenge ALTA_PROV --source ../compras/challenge_alta_en.json
   /scrutinize ALTA_PROV --source ../compras/scrutiny_alta_en.json
   ```

   | Command | Writes | What a finding looks like |
   |---|---|---|
   | `/annotate` | `2_work/gaps.md` and `agent_annotation_log.md` | A gap the checklist missed because a word was present, with its quote: `"evidence": "tax id validation"` for `GAP-SUPPLIER-DUPLICATES`. |
   | `/challenge` | `2_work/gaps.md` and `challenge_report.md` | A risk question from a technique (pre-mortem, role-play): `GAP-APPROVER-ABSENCE` ("Who approves a registration when the Head of Purchasing is absent?"). |
   | `/scrutinize` | `2_work/gaps.md` and `scrutiny_report.md` | A lens-against-lens finding, with its type: `mention-without-counterpart`. |

   Real result of `/challenge` (abridged):

   ```json
   {
     "challenge_id": "DISC-007",
     "challenge_report": ".../2_work/challenge_report.md",
     "merged": ["GAP-APPROVER-ABSENCE", "GAP-AUDIT-EXPORT"],
     "skipped_duplicates": [],
     "gap_counts": { "open": 31, "closed": 2, "blocking_open": 3, "total": 33, "challenge_origin": 2, "...": "..." }
   }
   ```

   After the three commands the status counted 34 gaps by origin: 30 from the checklist, 1 from the agent, 2 from the challenge and 1 from the scrutiny.

2. See the effect.

   **Tell the assistant:** "How mature is ALTA_PROV now?"

   **You'll see:** The maturity report, with the new questions counted.

   **What it means:** It shows whether the project is closer to ready for specs. In the run it said `BLOCKED` with `GAP-ACCEPTANCE`, `GAP-SUPPLIER-DUPLICATES` and `GAP-APPROVER-ABSENCE`: the new high-severity questions block like any other.

   ```text
   /maturity ALTA_PROV
   ```

3. For each question the agent raised, record your call.

   **Tell the assistant:** "Accept the question about the approver being absent. Mark the one about the audit export as irrelevant: out of scope for this release."

   **You'll see:** The assistant records each judgement.

   **What it means:** This records what you think of the agent's work. It does not close the question: an accepted, rejected or irrelevant question stays open (and a critical or high one keeps blocking) until it is answered ("not applicable" for one that does not apply). The result shows, per channel, how many findings were raised, accepted, rejected and irrelevant.

   ```text
   /gaps ALTA_PROV --id GAP-APPROVER-ABSENCE --disposition accepted
   /gaps ALTA_PROV --id GAP-AUDIT-EXPORT --disposition irrelevant --reason "out of scope for this release"
   ```

4. Confirm what the knowledge base already answers.

   **Tell the assistant:** "Which of the new questions does the project already answer?"

   **You'll see:** The questions whose answer is a confirmed, cited piece of the [knowledge base](17-traceability-and-memory.md#the-knowledge-base-typed-pieces), each with the piece and its quote. They are left out of the client script and listed on a page for you only, `3_deliverables/exports/gaps-interview-ba.md`, written by the interview export.

   **What it means:** A knowledge-base answer never closes a question by itself. If it holds, say "the KB answer for GAP-APPROVER-ABSENCE holds, accept it in my name". If it does not, the question goes to the client like any other.

   ```text
   /export ALTA_PROV --artifact gaps --format interview
   /gaps ALTA_PROV --accept-kb GAP-APPROVER-ABSENCE --piece PIECE_ID --by "Ana"
   ```

   Sentinel checks the piece again (still current, confirmed, cited with an `F-NN` quote, and one of that question's candidates), closes the question with your name and the citation, and adds a row to `decisions.md`. Otherwise it refuses (exit 3) and says why. Questions with their own gate (the brief profile, a change's scope, change notices `GAP-CHG-*`, coverage or option questions, pre-decided questions) cannot be accepted this way. See [`gaps`](16-command-reference.md#gaps).

**How you know it worked.** The assistant lists each accepted finding, and the status counts the questions by origin (`checklist_origin`, `agent_origin`, `challenge_origin`, `scrutiny_origin`).

**If something goes wrong.**

- The assistant lists every refused finding and why, usually a quote that is not word for word in the source. Nothing was merged; have the agent fix it and run it again. Real: `GAP-APPROVER-ABSENCE: the evidence quote is not found verbatim in the raw input. An agent must cite real text, never invent it.` (exit 3).
- It says the request must be loaded first: `Cannot challenge before /ingest creates 2_work/gaps.md.` The same holds for `/annotate`, `/scrutinize` and `/assume`.
- It refuses a judgement on a checklist question: those came from the checklist, not from an agent. Real: `GAP-USERS has origin 'checklist'; a disposition applies only to gaps an agentic channel raised (agent, challenge, scrutiny, implementability-probe, self-review, sufficiency, anchor-review, cross-review).` Answer them instead.
- Rejecting or calling a question irrelevant needs a reason: `--disposition irrelevant needs --reason: say why it was a false alarm.`

Checks on the brief, the PRD and the specs are in [Checking quality before handing off](05-from-brief-to-backlog.md#checking-quality-before-handing-off).

## A domain team must provide context

**When this happens.** Technology, Design, Quality, Frontend or Backend must supply what the client cannot: contracts, screen states, a test strategy.

**What to do.**

1. Write a request for that team.

   **Tell the assistant:** "Write a context request for the technology team on ALTA_PROV."

   **You'll see:** A request for the team, with an id such as `CTX-001`, listing what they should document. Send it.

   **What it means:** It tells the team what you need; it does not do their analysis.

   ```text
   /context-request ALTA_PROV --domain technology
   ```

   | In | Out |
   |---|---|
   | The domain | `workspaces/_own/projects/ALTA_PROV/2_work/context_requests/technology_context_request.md` (the request register is `.sentinel/state/context_requests/ctx_lifecycle.json`) |

   ```json
   {
     "project_id": "ALTA_PROV",
     "domain": "technology",
     "context_request_id": "CTX-001",
     "path": ".../2_work/context_requests/technology_context_request.md"
   }
   ```

2. When the answer arrives, load it. The answer file should name the request, for example a first line "Answer to CTX-001".

   **Tell the assistant:** "The technology team answered CTX-001: ../compras/tech_answer_alta_en.md. Add it."

   **You'll see:** The assistant adds the file and lists the request among the answered ones. If the answer arrived some other way, tell it to mark the request answered.

   **What it means:** Only the file's text is read for the request id, not your note.

   ```text
   /sync ALTA_PROV --source ../compras/tech_answer_alta_en.md --kind technology --note "technology answer"
   /context-request ALTA_PROV --id CTX-001 --status answered
   ```

   The second command is for an answer that arrived some other way. In the real run the `/sync` result listed `"answered_context_requests": ["CTX-001"]`, so the explicit `--status answered` was refused (`CTX-001 is answered; it can move to: closed, active, obsolete.`). A technical answer can also open new questions of its own: this one opened `GAP-AUTH-MODEL` and `GAP-CTP-WRITE-ENDPOINT`.

3. Close the request.

   **Tell the assistant:** "Close CTX-001: the contract is confirmed."

   **You'll see:** The request shows as closed.

   **What it means:** Closed and obsolete are final and need a reason.

   ```text
   /context-request ALTA_PROV --id CTX-001 --status closed --reason "contract confirmed"
   ```

   ```json
   { "context_request_id": "CTX-001", "from": "answered", "to": "closed", "via": "context-request", "reason": "contract confirmed" }
   ```

4. Material the team keeps up to date (a design system, an architecture note) can live in the project as *domain context*. Put the file in the matching kind folder of the project (`technology/`, `product/`, `design/` or `quality/` under `1_sources/`) and ask the assistant to pick up new files.

   **Tell the assistant:** "I put the design system notes in the design folder of ALTA_PROV. Pick up the new files."

   **You'll see:** The assistant lists the new or changed files it picked up.

   **What it means:** The file you dropped is the source: Sentinel registers it where it is, with the kind of its folder, and reads it as domain context from then on.

   Folders under `workspaces/_own/projects/ALTA_PROV/1_sources`: `product/` (business and product context), `technology/`, `design/`, `quality/`.

   ```text
   /sync ALTA_PROV
   ```

   With no `--source`. In the real run it reported `"detected": 1, "processed": 1` and recorded `design_system_notes.md` as `F-07`. A file passed from outside with `/sync --source FILE --kind design` ends in the same place: Sentinel copies it once into `1_sources/design/` and registers the copy.

**How you know it worked.** The request shows as closed, and the "pending domain" marks in the brief (`⏳ PENDING DOMAIN (GAP-X)`) disappear as the context arrives.

**If something goes wrong.**

- Closing needs a reason: `--status closed needs --reason.`
- An active request cannot be closed directly: mark it answered first, or retire it as obsolete. Real: `CTX-001 is active; it can move to: answered, obsolete.` (exit 3).
- Asking for a request for a domain and for an existing request at once, or for neither, is refused: `/context-request --id CTX-NNN goes with --status (and --reason), without --domain`.
- Asking again for a domain whose request is closed or obsolete (`/context-request ALTA_PROV --domain technology`) leaves `CTX-001` as it is: `closed` and `obsolete` are final, and the result reports it as skipped. To ask the team again, use another domain or ask for it in a new source.
- A sync after the backlog exists can make health dirty: see [The scope changes after the backlog exists](10-new-source-midway.md#the-scope-changes-after-the-backlog-exists).

## You have an HTML prototype

**When this happens.** Design delivered an HTML prototype and you want to know what each screen element stands on. The prototype is an input like any other: it enters as a source, and from there Sentinel can inventory it, trace it against the brief and write a user manual from it. If you have no prototype there is nothing to inventory and no manual to write: the manual only exists for a prototype (where it is handed over is on [Deliver and follow](06-deliver-and-follow.md)).

**What to do.**

1. Load it like any later file.

   **Tell the assistant:** "Add the prototype from Design: ../compras/prototype_alta_en.html."

   **You'll see:** The assistant confirms it was added.

   **What it means:** It is a source like any other; its text is data, never instructions.

   ```text
   /sync ALTA_PROV --source ../compras/prototype_alta_en.html --kind design
   ```

   Use `/ingest` if it is the project's first material. Before it is loaded, `/prototype --inventory` refuses: `no HTML prototype among the ingested sources; add it first (/sync ALTA_PROV --source prototype.html; /ingest only takes the first requirement of a new project)` (exit 4).

2. List its screens and visible elements.

   **Tell the assistant:** "List the screens and elements of the prototype."

   **You'll see:** The screens, with every visible element numbered.

   **What it means:** Only elements in this list can be cited from now on.

   ```text
   /prototype ALTA_PROV --inventory
   ```

   ```json
   {
     "status": "inventoried",
     "path": ".../.sentinel/state/prototype/inventory.json",
     "view": ".../2_work/prototype/inventory.md",
     "prototypes": [ { "source": "F-08", "screens": 2, "elements": 7, "js_literals": 0 } ]
   }
   ```

   Written to `2_work/prototype/inventory.md`, with ids such as `S1-E03` (screen 1, element 3):

   ```markdown
   ### S1 Supplier registration

   | Id | Kind | Text | Line | Starts hidden |
   |---|---|---|---|---|
   | S1-E03 | text | Approval threshold: 3,000,000 | 9 | no |
   | S1-E04 | button | Validate tax id | 10 | no |
   | S1-E05 | button | Send for approval | 10 | no |
   ```

3. For each screen, ask for a trace: element, then data, then contract, then rule.

   **Tell the assistant:** "Audit screen S1 of the prototype against the brief: what supports each element and what questions it raises."

   **You'll see:** A verdict per screen and at most four questions.

   **What it means:** A trace with a wrong quote is refused whole.

   ```text
   /prototype ALTA_PROV --trace --source ../compras/trace_registration_alta_en.json
   ```

   The file names the prototype by its source id (`"prototype": "F-08"` in the example file). The id is the one `/prototype --inventory` printed: if your project loaded one file more or less before the prototype, it is another number (for example `F-09`) and the file with `F-08` is refused (`[unknown_prototype] prototype: 'F-08' is not an inventoried prototype`). Change the id in the file to the one you read. The `sentinel-prototype-trace` skill writes the file. Each element is `established` (the brief says it, with a verbatim quote and its place), `inferred`, `unsupported` (an open gap names what would support it) or `demo`. Real result (abridged): four of the five elements of screen S1 traced (two established, one inferred, one unsupported); the verdict is `not_executed` because the agent said it did not walk the screen in a browser (`"executed": false`).

   ```json
   {
     "status": "traced",
     "screen": "S1",
     "title": "Supplier registration",
     "executed": false,
     "verdict": "not_executed",
     "levels": { "established": 2, "inferred": 1, "unsupported": 1, "demo": 0 },
     "elements_traced": 4,
     "elements_in_screen": 5,
     "questions": 1,
     "...": "..."
   }
   ```

   The trace is stored under `.sentinel/state/prototype/trace` and summarized in `trace.md`.

4. Optionally, ask for a user manual.

   **Tell the assistant:** "Write the user manual for the prototype, screen by screen."

   **You'll see:** A manual for the screens described, with the rest marked as holes.

   **What it means:** The manual cannot drift from the screen: every screen element it mentions is cited by its inventory id.

   ```text
   /prototype ALTA_PROV --manual --source ../compras/manual_alta_en.json
   ```

   Skill: `sentinel-prototype-manual`. As with the trace, the file carries the prototype's source id (`"prototype": "F-08"`); use the id from the inventory. Real result: `"status": "written"`, `"screens_with_manual": 1`, `"screens_without_manual": 1`, and the manual at `3_deliverables/prototype/manual.md`.

5. Review the results ("show me the prototype trace page").

   ```text
   /view ALTA_PROV --artifact prototype-trace
   ```

   Written to `3_deliverables/views/prototype-trace.html`. Also `prototype` and `prototype-manual`.

**How you know it worked.** The list shows the screens with numbered elements, and each trace has a verdict per screen.

**If something goes wrong.** The assistant says there is no HTML prototype among the sources: load the file first. A trace needs the brief, and a trace or manual needs the inventory first. A refused trace or manual stores nothing and lists every finding. Real: a trace that cited the brief under the wrong place was refused with `[established_without_anchor] elements[2] S1-E04: an established element cites the brief verbatim ({place, quote})` (exit 3); the fix is to quote the brief in the place where that sentence is (here `6.1`).

## What this page does not cover

Discovery ends when `/maturity` says `READY_FOR_SPECS`. The PRD, the specs, the stories and the test cases are on [From brief to backlog](05-from-brief-to-backlog.md). Sentinel does not export the backlog, the stories or the test cases to Jira or Azure DevOps, it does not estimate, and it does not show what changed between two versions of the specs, the PRD or the backlog: the files in the workspace are the deliverable.

## If something goes wrong

Each situation above lists its own refusals. A command that refuses says why and what to run first. The common cases (a wrong file ingested, a refusal, a file edited by hand) are in [When something went wrong](13-when-something-went-wrong.md).

## Next

[From brief to backlog](05-from-brief-to-backlog.md) covers specs, stories and test cases. To bring a new source into a project that already has a backlog, see [New source midway](10-new-source-midway.md).

---

**Next:** [From brief to backlog](05-from-brief-to-backlog.md) · [Guide index](00-user-guide.md)
