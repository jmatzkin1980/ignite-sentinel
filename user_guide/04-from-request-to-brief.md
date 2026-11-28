# From request to brief

<!-- inc9b-split -->

## Concepts

### Evidence and sources

Every file you load becomes a numbered **source**: `F-01`, `F-02`, and so on. Sentinel keeps a copy in the workspace and replaces anything that looks like a secret (a password, a key, a token) with a placeholder such as `<SECRETO:credential>`; it lists what it replaced so you can check. It also flags passages that look like instructions to an AI and leaves them out of the analysis. When two sources contradict each other, Sentinel opens a blocking question instead of picking one. `/sources` lists the sources and lets you say which version governs.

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

You do not send the client the working list of gaps. You send an **interview script**: the same open questions, blocking ones first, grouped by topic (or by person once you register who owns which topic), with a short form under each one. The client fills the form; `/resolve-gaps` reads the answers back. A gap closes only when its answer says `Decision status: confirmed` (or `not applicable`, which records something as out of scope).

### The brief

The **project brief** is the main document of discovery: what the project is for, who uses it, the scope, the design, technical and governance views, and what is still unknown. Sentinel writes it; you never type into it. Every statement in it cites the source or answer it came from. Where nothing confirms a point yet, the brief says so with a **pending mark** such as `⏳ PENDING (GAP-SCOPE)`, which names the question that will fill it. Each confirmed answer rewrites only the places it fills.

Before the first brief, you confirm two **brief settings**, once:

- the **profile**, what kind of system it is: `UI` (screens and a backend), `API`, `BAT` (batch), `INT` (integration with a third party), `MIG` (legacy migration), `REG` (regulatory), `MT` (multi-tenant platform); you can combine them;
- the **genesis**, where the project starts: `greenfield` (new), `brownfield-integration` (uses an existing system), `brownfield-extension` (extends one) or `brownfield-replacement` (replaces one).

These decide which parts of the brief are required. Sentinel proposes values from the request; you confirm them.

### Maturity, health and verdict

**Maturity** answers "is discovery ready for specs?". `/maturity` says `READY_FOR_SPECS` when no blocking gap is left, or `BLOCKED` with the list of blocking gaps. It also gives a **maturity score** from 0 to 1 that shows progress; the score is not a gate.

**Health** answers "is anything in the way?". It is `CLEAN` or `DIRTY`. `DIRTY` means something needs attention first: blocking questions are still open, a protected file was edited by hand, or a document is out of date after a change. A new project starts `DIRTY`, which is normal. While health is `DIRTY`, `/backlog`, `/quality` and `/refine-backlog` wait, and they say which commands to run, in order. `/health` lists every finding.

**Verdict** answers "can the team build from this?". `/status` says `READY`, `READY_WITH_WARNINGS` or `NOT_READY`, with the reasons. A project can be mature enough for specs and still be `NOT_READY` to build, for example while the brief has pending marks that block.

## A new request arrives

**When this happens.** The first real input arrives: a request, a brief, a guide or a set of notes.

**What to do.** Talk to your assistant in plain language, one step at a time. The commands are only for people who work in a terminal; each step has them in a collapsed block.

1. Create the project and load the request.

   **Tell the assistant:** "We just got a request from ACME for a customer portal. Start a project called ACME_PORTAL and read this request: input/acme-request.md."

   **You'll see:** The assistant confirms that the project is created and that it read the request. It tells you how many open questions (the *gaps*) it found and that it kept a copy of the request with any secrets masked.

   **What it means:** The project now has a place to keep everything, and the questions the request left unanswered are written down so none is forgotten.

   ```text
   /init ACME_PORTAL
   /ingest ACME_PORTAL --source input/acme-request.md
   ```

   In a Claude Code clone, if `/init` starts Claude Code's own project setup, send `/sentinel /init ACME_PORTAL` instead.

2. Say what kind of system this is, once.

   **Tell the assistant:** "It's a new web portal built from scratch, with a user interface. Write the project brief."

   **You'll see:** The assistant writes the project brief and tells you that some parts are marked as pending, wherever the request does not give an answer yet. If you were not sure what kind of system it is, it first asks you to confirm the settings and proposes values taken from the request.

   **What it means:** The *profile* says what the brief must cover (here, a user interface); the *genesis* says whether you build from scratch or change an existing system. The pending marks are the places the client still has to answer.

   ```text
   /brief ACME_PORTAL --profile UI --genesis greenfield
   ```

   If you are not sure of the values, run `/next ACME_PORTAL` first: until you confirm them it answers *Confirm the brief settings* and proposes values from the request.

3. Ask what to do next.

   **Tell the assistant:** "What should I do next on ACME_PORTAL?"

   **You'll see:** *Waiting for client answers*. The assistant tells you to send the client the interview script (the list of open questions, ready to send) and to come back when the answers arrive.

   **What it means:** Sentinel has done what it can until the client replies. Go to [The request is only a few lines long](#the-request-is-only-a-few-lines-long) to plan the first round of questions.

   ```text
   /next ACME_PORTAL
   ```

4. Load every later file (a guide, meeting notes, a prototype) as a new source, never as a second request.

   **Tell the assistant:** "Add this billing guide to the project as a new source: input/billing-guide.md."

   **You'll see:** The assistant confirms the file was added and says what it changed in what the project knows.

   **What it means:** The project learns from the new file without replacing the first request or reopening questions already answered.

   ```text
   /sync ACME_PORTAL --source input/billing-guide.md
   ```

**A long brief with numbered rules (IMP-420).** If the request is a mature brief whose rules, criteria, stories or decisions carry an id (RN-, CA-, HU-, PD-), a mention is not a resolution: after the first questions are answered the assistant offers to go through it element by element, with the same coverage a change gets. Tell the assistant: "The brief has numbered rules and a prototype. Cross it with the prototype and with itself, then go through every rule and propose what each one becomes." It writes the cross-reads with literal quotes, proposes each element with the lines it read, and you confirm; what is flagged is confirmed one by one. The confirmed rows enter the requirements table of the project and the brief transcribes them, it does not rewrite them. A request without written ids (a few lines, the usual first request), a project that already has specs, and a project on the brief v1 do not see any of this.

   ```text
   /sources ACME_PORTAL --load input/prototype.html --role diseno_nuevo
   /cross ACME_PORTAL --kind diseno --claims cruce_diseno.md
   /cross ACME_PORTAL --kind contradicciones --claims cruce_contradicciones.md
   /extract ACME_PORTAL
   /extract ACME_PORTAL --proposals proposals.md
   /extract ACME_PORTAL --confirm all
   /brief ACME_PORTAL
   ```

   `/next ACME_PORTAL` names each step (`crosses`, `extract_inventory`, `extract_proposals`, `extract_confirm`, then `brief` again so the brief transcribes the extraction). Without `--change` the project is the scope; `--accept-new`, `--decline-new` and the consolidation options stay with a change.

**How you know it worked.** The assistant can show you a list of open questions for the project. Asking "what next?" no longer asks you to confirm the brief settings. The project brief exists, with pending marks where an answer is missing.

**If something goes wrong.**

- The assistant says it cannot find the file: the path is read from the folder you work in. Check the name and where the file is.
- The assistant refuses to load a second request as the first one: that would replace the original and reopen every answered question. Tell it the file is an additional source instead. If you really want to replace the first request, say so explicitly (see [When something went wrong](13-when-something-went-wrong.md#a-wrong-file-was-ingested)).
- The assistant stops on the kind of system and lists the valid options: pick one of them. You can combine several, for example a user interface and a regulatory one.
- If you skip step 2, the assistant keeps asking for it, and refuses to write the specs or the backlog.

- `--source file not found`: the path is read from the folder you run Sentinel from.
- A second `/ingest` is refused. Use `/sync` for later files. To replace the first request on purpose, add `--replace`.
- `/brief` with an unknown profile or genesis stops and lists the valid values. Several profiles go together as `--profile UI,REG`.
- Without step 2, `/next` and `/status` keep asking for it, and `/specs` and `/backlog` refuse.

A binary file that is not `.docx` (a PDF, a corrupt Word file) is refused with exit 3; convert it to Markdown. Other UTF-8 text files are stored as Markdown with a warning. A `MIG` profile needs `--genesis brownfield-replacement`; a contradictory pair keeps `GAP-BRIEF-PROFILE` open. Older projects can keep the earlier brief format with `/init ACME_PORTAL --brief-version 1` (11 sections, no pending-mark places).

## The request is only a few lines long

**When this happens.** The request is a paragraph or a vague idea, and the list of open questions comes back long (thirty or more is normal).

**What to do.**

1. Ask for the few questions that matter most now, not all of them.

   **Tell the assistant:** "Give me the five most important open questions for ACME_PORTAL."

   **You'll see:** Five questions, scope first, each with the options Sentinel can cite (always including *Leave pending*). They are also saved as a short document you can read before the meeting.

   **What it means:** A long list gets shallow answers. A round of about five gets real ones.

   ```text
   /gaps ACME_PORTAL --top 5
   ```

   The round is written to `01_discovery/gap_round.md`.

2. Prepare the questions for the client.

   **Tell the assistant:** "Write the interview script to send to the client."

   **You'll see:** A document with every open question, blocking ones first, each with empty fields for the answer, the owner, the evidence and the decision status. If you registered who answers what, the questions are grouped by person (see the next situation).

   **What it means:** Send this document, not your working list. It holds all open questions, not only the five of the round.

   ```text
   /export ACME_PORTAL --artifact gaps --format interview
   ```

   Written to `08_context_packs/exports/gaps-interview.md`; each question starts with a code such as `GAP-SCOPE`. Send this file, not `gaps.md`, which is your working list.

3. When the answers come back, go to [The client sent answers](#the-client-sent-answers), then ask for the next round of five.

If you received many unrelated requests at once and are not sure how many projects they are, ask the assistant to group them by theme before you create anything ("triage these requests"). It cites each source and creates nothing.

**How you know it worked.** The round lists at most the number of questions you asked for and says how many remain. The interview script opens with "These are the questions we need answered to complete the requirement, the most urgent first."

**If something goes wrong.** The assistant says it cannot plan a round before the request is loaded: load the request first.

"Cannot plan a round before /ingest creates 01_discovery/gaps.md." Triage uses the `sentinel-intake-triage` skill before `/init`.

## Preparing a meeting and processing the minutes

**When this happens.** You will meet stakeholders (the sponsor, the billing team, the tech lead) and want each one to get their own questions. After the meeting you have the minutes.

**What to do.**

1. Register who answers for each area.

   **Tell the assistant:** "Add the Head of Billing as the business contact for invoices, the Product Owner for product, and the Tech Lead for technical questions."

   **You'll see:** The assistant confirms each person it registered.

   **What it means:** Questions will be routed to these people. Sentinel never invents an owner: an area nobody covers stays "no contact named yet".

   ```text
   /stakeholders ACME_PORTAL --add --name "Head of Billing" --domain business --topic invoices
   /stakeholders ACME_PORTAL --add --name "Product Owner" --domain product
   /stakeholders ACME_PORTAL --add --name "Tech Lead" --domain technical
   ```

   `--domain` must be one of `business`, `product`, `technical`, `design`, `quality`, `compliance` or `delivery` (`technology`, `frontend` and `backend` are saved as `technical`). `/stakeholders ACME_PORTAL` alone lists them.

2. Pick the questions for this meeting and write the script.

   **Tell the assistant:** "Pick the five questions for this meeting and write the interview script."

   **You'll see:** The script groups the questions under each person's name, plus a group for questions with no contact yet.

   **What it means:** Each stakeholder gets only their own questions.

   ```text
   /gaps ACME_PORTAL --top 5
   /export ACME_PORTAL --artifact gaps --format interview
   ```

3. After the meeting, bring the result in. If you have the answered interview script, tell the assistant so; if you have free-text minutes, an email or a call note, give it as a change.

   **Tell the assistant:** "The client answered the interview script: input/answers.md. Process it." Or: "Here are the minutes of the workshop of 14 November: input/minutes.md. Add them to the project."

   **You'll see:** For answers: which questions closed, which closed partly and which were not recognised. For minutes: the change is recorded, checked against the other sources, and its impact is reported. Free text is stored and searchable, but not interpreted; the assistant tells you which lines changed nothing and suggests writing them as answers.

   **What it means:** Only an answer with the decision status "confirmed" closes a question; a "pending" answer is recorded but leaves it open. Minutes can also contain answer blocks, which close questions with the same rules. For a long raw transcript, ask for a digest: it proposes the answers and decisions it can cite and applies nothing.

   ```text
   /resolve-gaps ACME_PORTAL --source input/answers.md
   /sync ACME_PORTAL --source input/minutes.md --note "workshop 2026-11-14"
   ```

   Answer blocks are `### GAP-...` sections. `/sync` says: "Prose is stored and indexed, not interpreted: 2 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE." For a raw transcript add `--digest`.

**How you know it worked.** The script groups questions under each person's name. Questions answered as confirmed show as closed in the open-questions list.

**If something goes wrong.** The assistant refuses a contact area it does not know and lists the valid ones (business, product, technical, design, quality, compliance, delivery): pick the closest and put the detail in the topic. It also asks for the area when you forget it.

- "Unknown --domain 'operations': it must name a lens, or no gap would ever be routed to this owner. Use one of: business, product, quality, technical, compliance, delivery, design (also accepted: backend = technical, frontend = technical, technology = technical).": use the closest lens and `--topic` for the detail (`--domain business --topic operations`).
- "/stakeholders --add requires --domain: the lens this owner answers for. Use one of: ...": add `--domain`.
- "/stakeholders --id/--name/--domain/--topic/--profile/--notes go with --add": you forgot `--add`.
</details>

## The client sent answers

**When this happens.** The client or a domain owner returned the answered interview script.

**What to do.**

1. Load the answers and look at where the project stands.

   **Tell the assistant:** "The client returned the answers in input/acme-answers.md. Process them and tell me what's next."

   **You'll see:** The questions closed, closed partly and not recognised, then the next step. The brief is rewritten in place with the new facts.

   **What it means:** Each pending mark in the brief that matches an answered question is replaced by the answer.

   Under each `### GAP-...` heading the client filled `Answer`, `Owner / source`, `Evidence or reference` and `Decision status` (`confirmed`, `pending` or `not applicable`).

   ```text
   /resolve-gaps ACME_PORTAL --source input/acme-answers.md
   /next ACME_PORTAL
   ```

   If the answers came in another shape, the `sentinel-gap-response` skill helps put them in this one.

2. Repeat the round until the assistant stops saying it is waiting for the client.

   **Tell the assistant:** "What should I do next on ACME_PORTAL?"

   **You'll see:** Either *Waiting for client answers* with a new round to plan, or "No blocking gap is open. Close the remaining ones if you can, or move on: write the brief, then the specs."

   **What it means:** With no blocking question left, you can go on to the specs.

   ```text
   /next ACME_PORTAL
   ```

**How you know it worked.** The answered questions show as closed, and the matching pending marks in the brief are replaced by the answer.

**If something goes wrong.**

- An answer did not close its question. The question code does not exist in the project (unknown ones are listed), the decision status is not "confirmed" (unconfirmed answers never close a question, by design), or the answer is vague ("TBD", "later"), in which case it stays partly closed with a note.
- An answer closed its question but the report flags it: there is no evidence line. Add one next time.
- A question asking for rules or acceptance criteria closed with the note "EARS-eligible, not normalized": only answers written as testable sentences, such as "When an account holder opens the invoice screen, the system shall list every open invoice", become stories later. Propose that wording to the client. One answer can hold several such sentences.
- The same question appears twice in the file: Sentinel merges the answers and says so. If one says confirmed and the other pending, the question does not close; send it again with one decision status.
- The answers came as a meeting note or an email: give them as a change instead (see [Preparing a meeting](#preparing-a-meeting-and-processing-the-minutes)).
- A question is irrelevant: answer it as "not applicable" and say why.

- Unknown codes are listed in the `/resolve-gaps` result. `Decision status` must be `confirmed` (or `not applicable`) to close.
- The note reads "EARS-eligible, not normalized". Sentences can be on one line or one per bullet under `- Answer:`; each becomes its own requirement.
- Duplicate section: "GAP-USERS: answered in 2 sections; the answers were merged into one."
- `/gaps --disposition` is only for questions an agent raised (see [You want the agent to find what you missed](#you-want-the-agent-to-find-what-you-missed)).
</details>

## The client does not answer and you need to move on

**When this happens.** A question is blocking the project, the client is silent, and the team decides to go ahead on a reasonable guess.

**What to do.**

1. Register the guess as an *assumption*: a statement you proceed on without confirmation, with a human owner, a risk (how bad it is if wrong) and an uncertainty (how likely it is to be wrong), each low, medium or high.

   **Tell the assistant:** "We'll proceed assuming only claims above 5,000 euros need a second approval. Register it as an assumption owned by me, high risk, citing the request."

   **You'll see:** The assistant confirms the assumption is registered and visible. If risk and uncertainty are both high, it flags "test before advancing" and suggests cheap ways to test it.

   **What it means:** The guess stays visible in the brief, the PRD and the readiness report. The assistant must quote, word for word, the evidence it rests on.

   ```text
   /assume ACME_PORTAL --source assumptions.json
   ```

   Listed in `01_discovery/assumptions.md` as `ASSUMED`. The advice reads, for example, "Confirm the cited basis directly with the owner or source before advancing". The `sentinel-assume` skill writes the file.

2. Understand what an assumption does not do: it never unblocks a blocking question.

   **Tell the assistant:** "What's next on ACME_PORTAL?"

   **You'll see:** The assistant says an assumption is registered for that question, that it keeps the work visible but never unblocks, and that to move on without the client you confirm the answer in your own name.

   **What it means:** Moving on is your decision, taken on the record.

   > An assumption is registered for GAP-SCOPE: it keeps the work visible but never unblocks. To move on without the client, confirm the answer in your own name with /resolve-gaps (Decision status: confirmed, Owner / source: you).

3. Take the decision in your own name. Save this as input/ba-decision.md:

   ```markdown
   ### GAP-SCOPE
   - Answer: The first version covers open invoices and PDF download; payments stay out.
   - Owner / source: Maria Lopez, BA (decision taken without client answer)
   - Evidence or reference: request of 2026-11-02, line 4
   - Decision status: confirmed
   ```

   **Tell the assistant:** "Process my decision in input/ba-decision.md."

   **You'll see:** The question closes, and an assumption linked to it is marked validated.

   **What it means:** The project moves on, and the record shows who decided.

   ```text
   /resolve-gaps ACME_PORTAL --source input/ba-decision.md
   ```

4. Later, the assumption is confirmed or proven wrong through the normal channels. If the client answers the linked question as confirmed, the assumption becomes validated. If a note says the assumption is invalid ("ASM-001 is invalidated: ..."), add it as a change: the assumption becomes invalidated, a question it was holding up opens again, and the brief, PRD, specs and backlog are marked out of date. See [The scope changes after the backlog exists](10-new-source-midway.md#the-scope-changes-after-the-backlog-exists).

**How you know it worked.** The project status lists the assumption among its warnings, and after your decision the assistant no longer waits for that question.

**If something goes wrong.**

- The assistant refuses the assumption because the quote is not found word for word in a loaded file: it must be exact, otherwise the question stays open.
- It refuses because an assumption needs a human owner, or because risk must be low, medium or high.

- "justification quote is not found verbatim in local evidence. Assumptions need a cited basis; otherwise keep the gap open."
- "owner is required and must be human-owned."
- "risk must be low, med, or high."
- `/status` warns "Test before advancing (high risk, high uncertainty): ASM-001."
- The JSON holds an `assumptions` array; each item has `id` (`ASM-...`), `lens`, `statement`, `owner`, `risk`, `uncertainty`, `justification` (the verbatim quote), optional `closes_gap` and `risk_category`. `/maturity` may report `READY_WITH_GOVERNED_ASSUMPTIONS` in `development_readiness.json` once no cell is open. Full options: [`assume`](16-command-reference.md#assume).
</details>

## You want the agent to find what you missed

**When this happens.** The checklist questions are answered, but you want a deeper look: hidden assumptions, risks, what one lens says against another.

**What to do.**

1. Ask for the kind of review you want.

   **Tell the assistant:** "Read the request again and find the gaps a reassuring word hid." Or: "Run a pre-mortem on ACME_PORTAL." Or: "Scrutinize the project lens by lens against the domain context."

   **You'll see:** The assistant lists the new questions it found and any finding it refused. Every finding must quote a loaded file word for word, or it is refused.

   **What it means:** New questions are added with a mark of where they came from (the agent, the pre-mortem, the scrutiny). None of these closes a question.

   The agent writes a file with the matching skill and the command checks and merges it.

   ```text
   /annotate ACME_PORTAL --source analysis.json
   /challenge ACME_PORTAL --source findings.json
   /scrutinize ACME_PORTAL --source scrutiny.json
   ```

   Skills: `sentinel-annotate`, `sentinel-challenge`, `sentinel-scrutiny`.

2. See the effect.

   **Tell the assistant:** "How mature is ACME_PORTAL now?"

   **You'll see:** The maturity report, with the new questions counted.

   **What it means:** It shows whether the project is closer to ready for specs.

   ```text
   /maturity ACME_PORTAL
   ```

3. For each question the agent raised, record your call.

   **Tell the assistant:** "Accept the question about the audit trail. Mark the one about export format as irrelevant: out of scope for this release."

   **You'll see:** The assistant records each judgement.

   **What it means:** This records what you think of the agent's work. It does not close the question: an accepted or irrelevant question stays open until it is answered ("not applicable" for one that does not apply).

   ```text
   /gaps ACME_PORTAL --id GAP-X --disposition accepted
   /gaps ACME_PORTAL --id GAP-X --disposition irrelevant --reason "out of scope for this release"
   ```

**How you know it worked.** The assistant lists each accepted finding, and the status counts the questions by origin.

**If something goes wrong.**

- The assistant lists every refused finding and why, usually a quote that is not word for word in the source. Nothing was merged; have the agent fix it and run it again.
- It says the request must be loaded first.
- It refuses a judgement on a checklist question: those came from the checklist, not from an agent. Answer them instead.
- Rejecting or calling a question irrelevant needs a reason.

Checks on the brief, the PRD and the specs are in [Checking quality before handing off](05-from-brief-to-backlog.md#checking-quality-before-handing-off).

- "Cannot challenge before /ingest creates 01_discovery/gaps.md." The same holds for `/annotate`, `/scrutinize` and `/assume`.
- "GAP-SCOPE has origin 'checklist'; a disposition applies only to gaps an agentic channel raised (...)"
- `--disposition rejected` and `irrelevant` need `--reason`.
</details>

## A domain team must provide context

**When this happens.** Technology, Design, Quality, Frontend or Backend must supply what the client cannot: contracts, screen states, a test strategy.

**What to do.**

1. Write a request for that team.

   **Tell the assistant:** "Write a context request for the technology team on ACME_PORTAL."

   **You'll see:** A request for the team, with an id such as CTX-001, listing what they should document. Send it.

   **What it means:** It tells the team what you need; it does not do their analysis.

   ```text
   /context-request ACME_PORTAL --domain technology
   ```

   Written to `08_context_packs/requests/technology_context_request.md`.

2. When the answer arrives, load it. The answer file should name the request, for example a first line "Answer to CTX-001".

   **Tell the assistant:** "The technology team answered CTX-001: input/tech-answer.md. Add it."

   **You'll see:** The assistant adds the file and lists the request among the answered ones. If the answer arrived some other way, tell it to mark the request answered.

   **What it means:** Only the file's text is read for the request id, not your note.

   ```text
   /sync ACME_PORTAL --source input/tech-answer.md --note "technology answer"
   /context-request ACME_PORTAL --id CTX-001 --status answered
   ```

   The second command is for an answer that arrived some other way.

3. Close the request.

   **Tell the assistant:** "Close CTX-001: the contract is confirmed."

   **You'll see:** The request shows as closed.

   **What it means:** Closed and obsolete are final and need a reason.

   ```text
   /context-request ACME_PORTAL --id CTX-001 --status closed --reason "contract confirmed"
   ```

4. Material the team keeps up to date (a design system, an architecture note) can live in the project as *domain context*. Put the file in the matching context folder of the project (technology, business, design or quality) and ask the assistant to pick up new files.

   **Tell the assistant:** "I put the design system in the design context folder of ACME_PORTAL. Pick up the new files."

   **You'll see:** The assistant lists the new or changed files it picked up.

   **What it means:** A file added as a plain change is recorded as a change, not as domain context.

   Folders under `workspaces/ACME_PORTAL/00_raw/`: `02_technology_context/` (or `01_business_context`, `03_design_context`, `04_quality_context`).

   ```text
   /sync ACME_PORTAL
   ```

   With no `--source`. A file loaded with `/sync --source` is recorded as a change.

**How you know it worked.** The request shows as closed, and the "pending domain" marks in the brief disappear as the context arrives.

**If something goes wrong.**

- Closing needs a reason.
- An active request cannot be closed directly: mark it answered first, or retire it as obsolete.
- Asking for a request for a domain and for an existing request at once, or for neither, is refused.
- A sync after the backlog exists can make health dirty: see [The scope changes after the backlog exists](10-new-source-midway.md#the-scope-changes-after-the-backlog-exists).

- "--status closed needs --reason."
- "CTX-001 is active; it can move to: answered, obsolete."
- `/context-request` with both `--id` and `--domain`, or with neither, is refused.
- The brief marks read `⏳ PENDING DOMAIN (GAP-X)`.
</details>

## You have an HTML prototype

**When this happens.** Design delivered an HTML prototype and you want to know what each screen element stands on.

**What to do.**

1. Load it like any later file.

   **Tell the assistant:** "Add the prototype from Design: input/acme-prototype.html."

   **You'll see:** The assistant confirms it was added.

   **What it means:** It is a source like any other; its text is data, never instructions.

   ```text
   /sync ACME_PORTAL --source input/acme-prototype.html
   ```

   Use `/ingest` if it is the project's first material.

2. List its screens and visible elements.

   **Tell the assistant:** "List the screens and elements of the prototype."

   **You'll see:** The screens, with every visible element numbered.

   **What it means:** Only elements in this list can be cited from now on.

   ```text
   /prototype ACME_PORTAL --inventory
   ```

   Written to `02_requirements/prototype/inventory.md`, with ids such as `S1-E01`.

3. For each screen, ask for a trace: element, then data, then contract, then rule.

   **Tell the assistant:** "Audit screen S1 of the prototype against the brief: what supports each element and what questions it raises."

   **You'll see:** A verdict per screen and at most four questions.

   **What it means:** A trace with a wrong quote is refused whole.

   ```text
   /prototype ACME_PORTAL --trace --source trace-s1.json
   ```

   The `sentinel-prototype-trace` skill writes the file.

4. Optionally, ask for a user manual.

   **Tell the assistant:** "Write the user manual for the prototype, screen by screen."

   **You'll see:** A manual for the screens described, with the rest marked as holes.

   **What it means:** The manual cannot drift from the screen.

   ```text
   /prototype ACME_PORTAL --manual --source manual.json
   ```

   Skill: `sentinel-prototype-manual`.

5. Review the results ("show me the prototype trace page").

   ```text
   /view ACME_PORTAL --artifact prototype-trace
   ```

   Also `prototype` and `prototype-manual`.

**How you know it worked.** The list shows the screens with numbered elements, and each trace has a verdict per screen.

**If something goes wrong.** The assistant says there is no HTML prototype among the sources: load the file first. A trace needs the brief, and a trace or manual needs the inventory first. A refused trace or manual stores nothing and lists every finding.

"no HTML prototype among the ingested sources"; `--trace` needs the brief; `--trace` and `--manual` need the inventory.
