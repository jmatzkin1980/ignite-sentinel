# Scenarios: a project

<!-- inc9b-split -->

This page tells eleven short stories. Each one follows an invented project from the moment something arrives (a request, an answer, a change, a bug report) to the moment you have what you need. You see what to tell the assistant, what it comes back with, and what it means. Read the one that matches your situation, or read them in order to learn the whole lifecycle.

> [!NOTE]
> Every company, person, number and quote below is invented and marked FICTIONAL SAMPLE. Nothing here is real client data. The answers are shortened from real runs of the current version of Sentinel on that sample.

## How to read these scenarios

Each scenario has the same shape:

- **The situation:** who you are, what arrived, and what you want.
- **Steps:** each step has what you tell the assistant, what you will see, and what it means. A collapsed "In a terminal" block under it holds the exact commands and messages, for people who work in a terminal; you can skip it.
- **What you have now:** what you end with.

A few terms come back often. A **gap** is an open question Sentinel found in your material. The **brief** is the project brief, the document Sentinel compiles from your evidence. **Health** is clean when every generated file still matches what it was built from, and dirty when something needs regenerating. The [glossary](01-what-is-ignite-sentinel.md#glossary) has the rest.

**Talking to the assistant.** You say what you want in plain words ("the client answered the questions in this file; process them") and the assistant does the work. Where a request names a file, it is a file you saved in the project's input folder. How commands are typed in a terminal, in Codex and with the Claude Code plugin is in [Chat commands](01-what-is-ignite-sentinel.md).

**Who writes the analysis files.** Several steps need a small file that an agent writes for you: extra gaps, a pre-mortem, an assumption, a release proposal, a prototype trace, a harvest, implementation feedback, a backlog refinement, a change analysis. You ask in plain words; the assistant writes the file with exact quotes from your evidence and checks it. In a plain terminal you write the file yourself.

**Two rules hold everywhere.**

1. **Generated files change only through Sentinel.** The questions list, requirements, brief, specs and backlog are written by Sentinel. To change them, give Sentinel new evidence: answers, or new material. A hand edit is flagged by the health check.
2. **A refusal is information.** When the assistant stops, it says why and what to do. Asking "what should I do next?" gives the next step at any time. Scenario 4 shows every kind of refusal.

### Which scenario is yours?

<!-- Diagram source: user_guide/images/scenario-picker.mmd (re-render with tools/render_doc_diagrams.py) -->
![Which scenario to read: with no project yet, triage a pile of requests or start with scenario 1; with a project, pick scenario 2 to 8 by what happened.](images/scenario-picker.svg)

| Your situation | Scenario |
| --- | --- |
| One clear request, nothing exists yet | [1. A new customer portal](#scenario-1-a-new-customer-portal) |
| The request is one page of adjectives | [2. Thin intake, several answer rounds](#scenario-2-thin-intake-several-answer-rounds) |
| New material arrives while you work (a change request, meeting notes, a new version of a document) | [3. A requirement changes mid-flight](#scenario-3-a-requirement-changes-mid-flight) |
| A command refused | [4. A command refuses, and how to recover](13-when-something-went-wrong.md#scenario-4-a-command-refuses-and-how-to-recover) |
| The scope is too big for one release | [5. Splitting a release into r1, r2 and r3](#scenario-5-splitting-a-release-into-r1-r2-and-r3) |
| Design sent a clickable HTML prototype | [6. A prototype arrives](#scenario-6-a-prototype-arrives) |
| The project extends a system that already exists in code | [7. An existing system](12-scenarios-change.md#scenario-7-an-existing-system) |
| The team starts building | [8. Building starts](#scenario-8-building-starts) |
| The client changes a rule after the backlog is ready | [9. The client changes scope after the backlog is ready](#scenario-9-the-client-changes-scope-after-the-backlog-is-ready) |
| A developer finds something the backlog does not cover | [10. Development finds a hole](#scenario-10-development-finds-a-hole) |
| A change or new feature on something that already exists (no new project) | [11. A change on something that already exists](12-scenarios-change.md#scenario-11-a-change-on-something-that-already-exists) |
| Something small: triage, domain teams, exports, the portfolio page | [Smaller situations](#smaller-situations) |

| Role | Start with |
| --- | --- |
| Business analyst | 1, 2, 3, 9, 4 |
| Product manager | 1, 5, 6, 9, and the readiness view in 1 |
| Developer | 8, 10, 4 |

For one procedure per situation, without the story, see [Workflows](00-user-guide.md).

---

## Scenario 1: A new customer portal

### The situation

You are the business analyst for ACME, an insurer. ACME wants a portal where policyholders sign in, file a claim and follow it. Nothing exists yet. You received one short email. You want a brief, a PRD, a backlog and a checked project that a team can build from.

Save this as input/client_requirement/portal-request.md:

```markdown
# ACME Claims Portal: initial request (FICTIONAL SAMPLE)

Policyholders should sign in to a web portal, file a claim with photos and
documents, and follow its status. Claims adjusters review and approve claims.
Large claims need a second approval. The portal must integrate with our policy
system and be secure and compliant. Details to be defined later.
```

The text is vague on purpose. That is normal for a first request, and finding what is missing is Sentinel's first job.

### Steps

1. **Check the installation once.**

   **Tell the assistant:** "Check that Sentinel is installed correctly."

   **You'll see:** A pass. A warning about the optional vector memory may appear.

   **What it means:** The warning is fine: Sentinel falls back to a built-in search.

   ```text
   /doctor
   ```

   `verdict: PASS`. In a Claude Code clone, `/doctor` is also Claude Code's own command; if the wrong one starts, send `/sentinel /doctor`.

2. **Create the project and load the request.**

   **Tell the assistant:** "Start a project called ACME_PORTAL and read the request in input/client_requirement/portal-request.md. Then tell me where it stands."

   **You'll see:** The project is created and the email stored. The assistant says it is not ready, that 28 questions are open and three are blocking (acceptance, scope, users), and that the next step is confirming the brief settings.

   **What it means:** A new project always starts not ready with health dirty. That is the starting point, not an error. A redacted copy of the email is kept: anything that looks like a password or key is masked, and text that reads like an order to the agent is flagged and ignored.

   ```text
   /init ACME_PORTAL
   /ingest ACME_PORTAL --source input/client_requirement/portal-request.md
   /status ACME_PORTAL
   ```

   ```text
   health: DIRTY
   readiness_stage: CLIENT_RESPONSE_NEEDED
   verdict: NOT_READY
   blockers: 3 blocking gap(s) open: GAP-ACCEPTANCE, GAP-SCOPE, GAP-USERS.
   gap_counts: open 28, blocking_open 3
   next_step: This project compiles the brief v2. Confirm its profile and genesis once with /brief; the suggested values come from the raw input, so check them first.
   ```

   In a Claude Code clone, `/init` is also Claude Code's own command; if the wrong one starts, send `/sentinel /init ACME_PORTAL`.

3. **Confirm the brief settings.** The *profile* says what kind of thing you are building; the *genesis* says whether it starts from nothing or from an existing system.

   **Tell the assistant:** "Write the project brief for ACME_PORTAL."

   **You'll see:** The assistant proposes settings guessed from keywords in the email (screens, from scratch) and says a question about them is open and blocking. Do not accept the proposal blindly. Here the portal has screens, talks to the policy system and handles regulated data, so you answer:

   **Tell the assistant:** "It's a new build with a user interface, an API to the policy system, and regulated data. It's something to build, not something already built."

   **You'll see:** The settings confirmed.

   **What it means:** From now on the brief is recompiled every time an answer arrives. Until you confirm, the maturity stays blocked and the specs refuse (scenario 4 shows that refusal).

   ```text
   /brief ACME_PORTAL
   ```

   ```text
   confirmed: false
   proposal: profiles UI, genesis greenfield, validation_direction to-build
   gap: GAP-BRIEF-PROFILE (critical, blocking) - Confirm the brief profile(s) and genesis
   ```

   ```text
   /brief ACME_PORTAL --profile UI,API,REG --genesis greenfield --validation-direction to-build
   ```

   Result `confirmed: true`.

   | Setting | Meaning | Values |
   | --- | --- | --- |
   | `--profile` | What kind of thing this is; it decides which places of the brief apply. Comma-separate several. | `UI` screens, `API`, `BAT` batch jobs, `INT` third-party integration, `MIG` migration, `REG` regulated, `MT` multi-tenant |
   | `--genesis` | Where it starts. `MIG` requires `brownfield-replacement`. | `greenfield`, `brownfield-integration`, `brownfield-extension`, `brownfield-replacement` |
   | `--validation-direction` | Is the brief about something to build, or something already built? | `to-build`, `built` |

   A project created with `/init --brief-version 1` keeps the older brief layout and skips this step.

4. **Send the client the questions.**

   **Tell the assistant:** "Write the interview script with all the open questions for the client."

   **You'll see:** A document with every open question, blocking ones first, in plain words with empty answer fields. It asks the client to keep each reference code with the answer.

   **What it means:** Read it before sending and drop any question that does not fit. This is the file you send; your working list is separate.

   ```text
   /gaps ACME_PORTAL
   /export ACME_PORTAL --artifact gaps --format interview
   ```

   `/gaps` rebuilds `01_discovery/gaps.md` (your working file). The export is `08_context_packs/exports/gaps-interview.md`:

   ```text
   ## Blocking questions

   ### GAP-USERS
   **1.** Which users, personas, or roles are in scope?
   - Answer:
   - Owner / source:
   - Evidence or reference:
   - Decision status:
   ```

5. **Process the answers.** The client fills in the file. For the question about how to prove the portal works, the claims director confirms four behaviours, each written as "When ..., the system shall ...". Save this as input/interactions/answered-gaps.md:

   ```markdown
   ### GAP-ACCEPTANCE
   - Answer:
     - When a policyholder submits a claim with photos, the system shall register the claim and show its reference number.
     - When an adjuster approves a large claim, the system shall route it to a senior adjuster for the second approval.
     - While a claim is under review, the system shall show its current status to the policyholder.
     - If the policy system is unavailable, then the system shall keep the claim as received and retry the policy lookup.
   - Owner / source: Claims director, workshop
   - Evidence or reference: workshop minutes, 12 March
   - Decision status: confirmed
   ```

   **Tell the assistant:** "The client answered in input/interactions/answered-gaps.md. Process it and check how mature the project is."

   **You'll see:** Each question it closed, then "ready for specs". Each behaviour became one testable requirement and, later, one story.

   **What it means:** A question closes only when the answer is substantive **and** its decision status is confirmed (or not applicable). "TBD" or "depends" keeps it open. Every closure needs an evidence line; one without it is listed as a finding. Each "When ..., the system shall ..." sentence in a confirmed answer becomes its own requirement, so one answer can carry several behaviours. Answer each question once: if a file has two sections for the same question, Sentinel merges them and says so.

   ```text
   /resolve-gaps ACME_PORTAL --source input/interactions/answered-gaps.md
   /maturity ACME_PORTAL
   ```

   `readiness: READY_FOR_SPECS`; requirements `REQ-EARS-001` to `REQ-EARS-004`. The result lists `closed`, `partially_closed`, `open`, `closure_findings` and `knowledge_metabolism` (assumptions validated, artifacts now stale). In a brief v2 project `brief_v2.rewritten_places` lists the places each answer filled. The behaviours are normalized into the EARS table of `02_requirements/requirements.md`.

6. **Close what is left, then generate the PRD, specs and backlog.** The assistant now says no blocking question is open. Two small brief questions are left; you answer them in a second round, then generate.

   **Tell the assistant:** "Process the second round of answers in input/interactions/answered-gaps-2.md. Then write the specs, the backlog and run the quality check."

   **You'll see:** The PRD, a compact specs index with one unit per behaviour, an epic with four stories, and a quality report that says partial.

   **What it means:** The backlog also has a slice plan and the packs an implementation agent reads. The quality check writes one test case per story; partial means some stories still miss Definition-of-Ready items, listed in its audit.

   ```text
   /resolve-gaps ACME_PORTAL --source input/interactions/answered-gaps-2.md
   /specs ACME_PORTAL
   /backlog ACME_PORTAL
   /quality ACME_PORTAL
   ```

   ```text
   /backlog   story_count: 4, epic_count: 1
   /quality   count: 4, verdict: PARTIAL
   ```

   Files: `03_specs/prd.md`, `03_specs/specs.md`, `03_specs/units/SPEC-U-001.md` ..., `04_backlog/US-001.md` ..., audit in `05_quality/backlog_readiness_audit.md`. Open questions left: `GAP-BRIEF-S7`, `GAP-BRIEF-S9`.

7. **Check everything before anyone builds.**

   **Tell the assistant:** "Trace everything, check health, validate, and tell me the status and what's next."

   **You'll see:** Health clean, validation valid, an overall verdict of ready with warnings, and "Validate and hand off: the backlog and its quality check are done".

   **What it means:** The validation may print advisory warnings about thin content; they do not change the verdict. The two brief questions from step 6 can show as open again after the recompile; they are not blocking.

   ```text
   /trace ACME_PORTAL
   /health ACME_PORTAL
   /validate ACME_PORTAL
   /status ACME_PORTAL
   /next ACME_PORTAL
   ```

   ```text
   /health    verdict: CLEAN
   /validate  verdict: VALID
   /status    verdict: READY_WITH_WARNINGS
   /next      Validate and hand off: The backlog and its quality check are done. Run /validate, export what you hand off with /export, and track each story with /story-status.
   ```

8. **Show it to a manager or the client.**

   **Tell the assistant:** "Show me the readiness page and the PRD page, and open them."

   **You'll see:** Two read-only pages in your browser.

   **What it means:** The readiness page answers "what is still missing, and from whom?". A recipient shown as unassigned means no stakeholder is registered for that area (scenario 2 adds them).

   ```text
   /view ACME_PORTAL --artifact readiness
   /view ACME_PORTAL --artifact prd
   ```

   Pages go under `08_context_packs/views/`; add `--open` to open them.

### What you have now

A confirmed brief, a PRD with four spec units, a backlog of four stories with test cases, health clean, validation valid and a ready-with-warnings verdict. Next: scenario 8 when the team starts building.

**Decision points.** The profile and genesis are a business decision: if the portal extended an existing system, the genesis would be a brownfield extension and scenario 7 would apply. When the client cannot answer a gap, you can leave it open, ask a domain team (scenario 7), or proceed on a recorded assumption (scenario 2). If the specs refuse because the maturity is blocked, go back to step 5; there is no way around it.

---

## Scenario 2: Thin intake, several answer rounds

### The situation

ACME's finance team wants an internal expenses tool (`ACME_EXPENSES`). Their note is one paragraph of adjectives. You want to find what is missing, send each question to the right person, and run short answer rounds until a team could start.

Save this as input/client_requirement/expenses-note.md:

```markdown
# Expenses tool (FICTIONAL SAMPLE)

We need an internal tool where employees submit expenses and a manager approves
them. Big expenses need an extra approval. Finance exports everything. It has to
integrate with our HR system. Obviously it must be secure and compliant.
```

### Steps

1. **Create the project and confirm the settings.**

   **Tell the assistant:** "Start ACME_EXPENSES from input/client_requirement/expenses-note.md. It's a new build with a user interface and an integration with HR. Then show me the status."

   **You'll see:** Not ready; four blocking questions (acceptance, objective, scope, users) among 33 open; and a next step: send the client the interview script and process the answers when they return.

   **What it means:** Sentinel has done what it can until people answer.

   ```text
   /init ACME_EXPENSES
   /ingest ACME_EXPENSES --source input/client_requirement/expenses-note.md
   /brief ACME_EXPENSES --profile UI,INT --genesis greenfield --validation-direction to-build
   /status ACME_EXPENSES
   ```

   ```text
   verdict: NOT_READY
   blockers: 4 blocking gap(s) open: GAP-ACCEPTANCE, GAP-OBJECTIVE, GAP-SCOPE, GAP-USERS.
   gap_counts: open 33, blocking_open 4
   next_step: Send the client the interview script (/export --artifact gaps --format interview) and run /resolve-gaps when answers return.
   ```

2. **Ask the agent to read for what the checklist missed.**

   **Tell the assistant:** "Read the raw requirement for ACME_EXPENSES and add the gaps the checklist missed, quoting the exact text for each. Then run a pre-mortem."

   **You'll see:** Three new questions (expense threshold, HR integration direction, finance export format) and one from the pre-mortem (audit trail).

   **What it means:** Each new question quotes the note word for word ("Big expenses need an extra approval"); a quote that is not in the note is refused. These only add questions; none closes one.

   The agent writes two small files and runs:

   ```text
   /annotate ACME_EXPENSES --source input/interactions/analysis.json
   /challenge ACME_EXPENSES --source input/interactions/findings.json
   ```

   ```text
   /annotate   merged: GAP-EXPENSE-THRESHOLD, GAP-HR-DIRECTION, GAP-FINANCE-EXPORT-FORMAT
   /challenge  merged: GAP-AUDIT-TRAIL
   ```

3. **Record your decision on each question the agent raised.**

   **Tell the assistant:** "Accept the threshold question. Mark the export format as irrelevant: Finance confirmed the export is out of the MVP."

   **You'll see:** Both judgements recorded.

   **What it means:** Accepted, rejected or irrelevant records what you think of an agent's question, so the false-alarm rate stays visible. Rejecting or calling one irrelevant needs a reason ("--disposition irrelevant needs --reason: say why it was a false alarm."). It does not close the question; only an answer does. And it works only on questions an agent raised: on a checklist question the assistant refuses.

   ```text
   /gaps ACME_EXPENSES --id GAP-EXPENSE-THRESHOLD --disposition accepted
   /gaps ACME_EXPENSES --id GAP-FINANCE-EXPORT-FORMAT --disposition irrelevant --reason "Finance confirmed the export is out of the MVP"
   ```

   On a checklist gap such as `GAP-TECH-NFR`: "GAP-TECH-NFR has origin 'checklist'; a disposition applies only to gaps an agentic channel raised (agent, challenge, scrutiny, ...)."

4. **Register who answers what.**

   **Tell the assistant:** "The Finance Controller answers business questions about approval thresholds, and the HR Systems Lead answers technical questions about the HR integration. Register them and list them."

   **You'll see:** Two people, each with an id.

   **What it means:** From now on the interview script groups questions by person. Sentinel never invents an owner: a question with no matching person stays under "no contact named yet".

   ```text
   /stakeholders ACME_EXPENSES --add --name "Finance Controller" --domain business --topic "approval thresholds"
   /stakeholders ACME_EXPENSES --add --name "HR Systems Lead" --domain technical --topic "HR integration"
   /stakeholders ACME_EXPENSES
   ```

   Ids `STK-001`, `STK-002`.

5. **Plan round 1: the five questions that matter most.**

   **Tell the assistant:** "Give me the five questions to ask first, and write the interview script."

   **You'll see:** Five questions (5 of 37 open), each with options and a recommended one, always including "Leave pending". The script then groups every open question by person: for the Finance Controller, for the HR Systems Lead, and a group with no contact named yet (scope).

   **What it means:** The recommended option is an inference and never applies by itself. Ask these five in the meeting; for a written round, send the script, which holds **every** open question, not only the five.

   ```text
   /gaps ACME_EXPENSES --top 5
   /export ACME_EXPENSES --artifact gaps --format interview
   ```

   The round is written to `01_discovery/gap_round.md`:

   ```text
   5 of 37 open gaps. One decision per question; the recommended option is an inference and never applies by itself.

   ## 1. GAP-SCOPE (client, critical)
   ## 2. GAP-EXPENSE-THRESHOLD (synthesis, high)
      - A. Confirm `Big expenses need an extra approval` is in scope and answer the missing detail. (recommended, inferred)
      - B. Confirm it is context-only, out of scope, or pending, and state the boundary.
      - Leave pending
   ## 3. GAP-OBJECTIVE (client, high)
   ...
   ```

   ```text
   ## Blocking questions
   **Questions for Finance Controller**
   ### GAP-EXPENSE-THRESHOLD
   **Questions for HR Systems Lead**
   ### GAP-HR-DIRECTION
   **Questions with no contact named yet**
   ### GAP-SCOPE
   ```

6. **Process round 1.**

   **Tell the assistant:** "Process the round 1 answers: input/interactions/round1-answers.md."

   **You'll see:** The five questions closed; 32 open, 3 blocking.

   **What it means:** Each closure needs an evidence line. Brief questions are answered one line per place, starting with its number ("3.1: ... 3.2: ...").

   ```text
   /resolve-gaps ACME_EXPENSES --source input/interactions/round1-answers.md
   ```

   `gap_counts: open 32, closed 5, blocking_open 3`; brief questions such as `GAP-BRIEF-S3`.

7. **Record an assumption when the team must move on.** The threshold for the extra approval is still unknown, but the team wants to start.

   **Tell the assistant:** "We proceed assuming one manager approves every expense for now. Register it for ACME_EXPENSES as a BA-owned assumption, high risk, citing the note."

   **You'll see:** The assumption accepted, with a warning: test before advancing (high risk, high uncertainty).

   **What it means:** An assumption needs a human owner ("AI" is not one), a risk and an exact quote. It stays visible as an assumption, never as a fact. The warning is a signal, not a block. Scenario 9 shows what happens when the client later contradicts an assumption.

   ```text
   /assume ACME_EXPENSES --source input/interactions/assumptions.json
   ```

   ```text
   accepted: ASM-SINGLE-APPROVER
   test_before_advancing_ids: ASM-SINGLE-APPROVER
   ```

   `/status` warns "Test before advancing (high risk, high uncertainty): ASM-SINGLE-APPROVER."

8. **Round 2, then check whether a team could start.**

   **Tell the assistant:** "Plan the next five questions, process input/interactions/round2-answers.md, then read the brief alone and tell me whether a team could start. Then check maturity."

   **You'll see:** Per place of the brief: covered, missing, ambiguous or contradictory, with one new question per problem. Here: one covered, one missing, not sufficient. Maturity is blocked by three questions: acceptance, HR direction, audit trail.

   **What it means:** The sufficiency check is an independent read of the brief alone. Three blocking questions are still open: run another round with the people they belong to.

   ```text
   /gaps ACME_EXPENSES --top 5
   /resolve-gaps ACME_EXPENSES --source input/interactions/round2-answers.md
   /self-review ACME_EXPENSES --sufficiency --source input/interactions/sufficiency.json
   /maturity ACME_EXPENSES
   ```

   ```text
   /self-review  counts: covered 1, missing 1; sufficient: false; gaps_opened: GAP-SUF-C41CF46B
   /maturity     readiness: BLOCKED; blocking_gaps: GAP-ACCEPTANCE, GAP-HR-DIRECTION, GAP-AUDIT-TRAIL
   ```

### What you have now

A project whose questions are routed to named people, two answer rounds on record, one visible assumption, and a clear list of the three blocking questions left. When maturity says ready for specs and a sufficiency round reports nothing missing, continue with scenario 1, step 6.

**Decision points.** One pass for missed gaps is the floor; add the pre-mortem when the request looks complete but untested; add a scrutiny when the project has domain context (scenario 7). Ask in rounds of about five: a wall of questions gets shallow answers. Assume only when you decide to, and write down who owns the risk.

---

## Scenario 3: A requirement changes mid-flight

### The situation

`ACME_PORTAL` from scenario 1 has a brief, specs and a backlog. Now three things arrive in one week: a change request (policyholders must sign in through ACME's identity provider), the notes of a steering meeting, and a new version of ACME's data-handling rules. You want to absorb all of it without silent scope creep.

### Steps

1. **Register the change request.**

   **Tell the assistant:** "The client adds single sign-on: input/interactions/change-sso.md. Add it to ACME_PORTAL."

   **You'll see:** The note registered as a numbered source (F-04), with an impact report saved next to the stored copy. No new question opened. The assistant says the prose is stored and indexed, not interpreted, and that two lines changed nothing.

   **What it means:** Every file Sentinel has read has its own number. It did **not** rewrite the brief from the prose: Sentinel never guesses what a sentence changes. A question that quotes a word from the file (such as "auth") opens only when the new file itself says the word without its detail, and this note does not. The report says nothing is reopened here; a change reopens a gap only through a cited analysis. To change something already confirmed, the agent writes a cited analysis and you confirm it; scenario 9 shows that path.

   ```text
   /sync ACME_PORTAL --source input/interactions/change-sso.md --note "client adds SSO"
   ```

   ```text
   source_id: F-04
   merged_gaps: []
   Prose is stored and indexed, not interpreted: 2 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.
   ```

   Report: `07_changes/00_client_responses/change-sso_impact_report.md`, section *Closed Gaps Detected Again*: "Nothing is reopened here; a change reopens a gap only through a cited analysis."

2. **See what is now out of date.**

   **Tell the assistant:** "Is ACME_PORTAL still healthy? Update the backlog."

   **You'll see:** Health is dirty: knowledge changed after the downstream documents were generated. The backlog update is refused and lists the out-of-date files and the steps, in order: the brief, then the specs, then the backlog.

   **What it means:** The backlog was built before the change. You will do that in step 5, after the open questions are answered.

   ```text
   /health ACME_PORTAL
   /backlog ACME_PORTAL
   ```

   ```text
   /health   verdict: DIRTY
             Knowledge changed after downstream artifacts were generated; refresh affected brief/PRD/spec/backlog before implementation handoff.
   /backlog  sentinel error: Cannot run /backlog while project health is DIRTY: knowledge changed after project-brief.md, prd.md, specs.md, BACKLOG.md, implementation_readiness.json were generated. Run /brief, then /specs, then /backlog.
             next step: Run /brief, then /specs, then /backlog.
   ```

3. **Digest the meeting notes.** A transcript or a long mail mixes answers, decisions and small talk. The digest sorts it.

   **Tell the assistant:** "Digest the steering meeting notes without applying anything: input/interactions/steering-meeting.md."

   **You'll see:** A digest with six sections: candidate answers to open gaps, decision candidates, new gaps, assumption contradictions, an impact matrix, and possible changes to what was confirmed. It says it proposes and routes, and never applies. For these notes every section says none.

   **What it means:** The scan found no line shaped like an answer. You (or the agent) turn what matters into gap answers. Before you confirm an answer, check who said it: a detected line can be a passing remark, not the owner's answer.

   ```text
   /sync ACME_PORTAL --source input/interactions/steering-meeting.md --digest
   ```

   Written to `07_changes/01_meetings/steering-meeting_interaction_digest.md`; its first line: "This digest proposes and routes; it never applies."

4. **Say which version of a document governs.** The data-handling rules arrived as v1 and then v2 under the same file name.

   **Tell the assistant:** "Add the compliance policy as rules v1, and later add the new content as rules v2: input/client_requirement/compliance-policy.md. Then list the sources."

   **You'll see:** A candidate new version of the first source, not confirmed. Then you say: "The second one replaces the first." The assistant shows one source replaced and no unconfirmed versions. If you ask which of the two governs on compliance, the answer is unresolved: no recorded rule decides between two client documents, so you take the question back to the client.

   **What it means:** Sentinel noticed a known file with new content and opened a new row, but **it never assumes the newest version governs**. You decide.

   ```text
   /sync ACME_PORTAL --source input/client_requirement/compliance-policy.md --note "compliance rules v1"
   /sync ACME_PORTAL --source input/client_requirement/compliance-policy.md --note "compliance rules v2"
   /sources ACME_PORTAL
   /sources ACME_PORTAL --id F-06 --superseded-by F-07
   /sources ACME_PORTAL --precedence compliance --between F-06,F-07
   ```

   ```text
   unconfirmed_versions: F-07 version_of F-06
   F-07 ... candidate new version of F-06, not confirmed
   ```

   After the decision: `superseded: 1`; the precedence answer: `status: unresolved`.

5. **Answer the open questions, then regenerate upstream first.**

   **Tell the assistant:** "Process the single sign-on answers in input/interactions/sso-answers.md, then rebuild the brief, specs, backlog and quality check, and check health."

   **You'll see:** Each step reported; the list of what was left got shorter along the way. Health is clean at the end.

   **What it means:** After the answers, the backlog would have said "run the specs, then the backlog": the answers had already recompiled the brief. Read the change records for the regenerated files (here the spec units, the specs index and the epic). If stories were already Ready, read the list of acceptance-criteria changes before anyone builds: criteria that changed after they were frozen are marked added, modified or removed.

   ```text
   /resolve-gaps ACME_PORTAL --source input/interactions/sso-answers.md
   /brief ACME_PORTAL
   /specs ACME_PORTAL
   /backlog ACME_PORTAL
   /quality ACME_PORTAL
   /health ACME_PORTAL
   ```

   Change records are in `07_changes/04_regeneration/`; the criteria differences in `04_backlog/acceptance_criteria_deltas.md` (`ADDED`, `MODIFIED`, `REMOVED`). `/specs` and `/backlog` print `foundation_warnings`, checked after the command has run, so they list only what is still out of date (*Foundation for /backlog may be STALE: `specs` was generated before its source(s) changed ...*), never the file the command just rewrote. In this order the list is empty.

6. **Pull focused context when a question comes up.**

   **Tell the assistant:** "Save a context bundle about single sign-on and the identity provider for the sync work."

   **You'll see:** A small bundle with the passages that match, instead of the whole project loaded. Without asking to save it, the matches are just shown.

   **What it means:** Agents read less and cite more.

   ```text
   /retrieve ACME_PORTAL --query "single sign-on identity provider" --workflow sync --write-pack
   ```

   Saved as `08_context_packs/sync.json`.

### What you have now

Every new document registered as a numbered source, the governing version recorded, the new questions answered, and the brief, specs and backlog regenerated with health clean.

**Decision points.** Answers to existing questions go through the answers channel; new or unmapped information goes through a change. Which version governs is always a person's call. Regenerate only what the refusal or the health check names. In a release series (scenario 5), a unit can be moved between releases.

---

## Scenario 5: Splitting a release into r1, r2 and r3

### The situation

A claims programme (`ACME_CLAIMS`) has a confirmed brief: file a claim, approve it, pay it. The payment provider's contract will arrive months after the rest. You want to deliver in releases, each one usable on its own.

### Steps

1. **Ask whether to split.**

   **Tell the assistant:** "Should ACME_CLAIMS be split into releases?"

   **You'll see:** Recommendation: do not split; no split signal lit, and the three build items fit one session. Each signal is written down with the brief place it comes from.

   **What it means:** The assessment never splits anything; it informs your decision. Here the team knows something the brief does not yet say: payment depends on a contract that comes later. You decide to propose a series anyway. (On "cannot decide", settle the conflicting signals with the team first.)

   ```text
   /split ACME_CLAIMS --assess
   ```

   ```text
   recommendation: no_split
   why: no split signal lit; 3 build items in 9.1 fit one session
   ```

   Written to `01_discovery/split_assessment.md`.

2. **Have the agent write the proposal.**

   **Tell the assistant:** "Propose a release series for ACME_CLAIMS. Write the cut criteria first, then the releases, contracts and what stays in the shared base, quoting the brief for every anchor."

   **You'll see:** The proposal stored, and a preview of what confirming would still refuse (here, nothing). A refused proposal lists every finding (for example a layer cut, an empty release, a criterion not written).

   **What it means:** A stored proposal is still only a proposal.

   The `sentinel-release-split` skill writes the file and runs:

   ```text
   /split ACME_CLAIMS --propose --source input/series/proposal.json
   ```

   ```text
   status: proposal
   partition_preview: valid: true, codes: []
   ```

   Refusal codes: `layer_cut`, `empty_release`, `criterion_not_written`.

3. **Confirm with the people who own the cut.** These names are theirs, not the agent's.

   **Tell the assistant:** "Confirm the split. The BA is Ana Ruiz; the technical team is Platform Team."

   **You'll see:** Three releases (r1, r2, r3) in waves, a series overview, and one brief per release. The client's own confirmation stays open as a question on purpose.

   **What it means:** A release brief is never edited by hand; the series recompiles whenever the whole brief changes.

   ```text
   /split ACME_CLAIMS --confirm --ba "Ana Ruiz" --tech "Platform Team"
   ```

   ```text
   status: confirmed
   client_confirmation_gap: GAP-SPLIT-CLIENT
   releases: r1, r2, r3
   waves: 0: r1, 1: r2, 2: r3
   ```

   Index: `02_requirements/series/index.md`; briefs `02_requirements/r1/project-brief.md` ...

4. **Build each release's documents.**

   **Tell the assistant:** "For release r1, write the specs, the backlog and the quality check, then trace and validate it. Then show me the status of r2."

   **You'll see:** r1's documents under their own folders, and a valid validation. For r2: not ready, by inheritance: r2 depends hard on r1, which is not closed.

   **What it means:** Working on one release at a time makes each command work on that release only. Before the split is confirmed, any request about a release says it needs a confirmed series; a release that is not in the series is refused ("r9 is not a release of the confirmed series").

   ```text
   /specs ACME_CLAIMS --release r1
   /backlog ACME_CLAIMS --release r1
   /quality ACME_CLAIMS --release r1
   /trace ACME_CLAIMS --release r1
   /validate ACME_CLAIMS --release r1
   /status ACME_CLAIMS --release r2
   ```

   Documents land under `03_specs/r1/`, `04_backlog/r1/`, `05_quality/r1/`; `/validate --release r1` says `VALID`.

   ```text
   verdict: NOT_READY
   blockers: NOT READY by inheritance: r2 depends hard on r1, which is not closed (/split --close r1).
   ```

   Before `--confirm`: *--release needs a confirmed release series; run /split --confirm first*.

5. **The cut changes: move one unit.**

   **Tell the assistant:** "Move payment (item C-02) from r3 to r2: payments need the vendor contract first. Ana Ruiz and Platform Team agree."

   **You'll see:** The move done, three releases changed, and releases r1 and r2 to rebuild (specs, backlog, quality).

   **What it means:** Every move is dated on record. Moving the unit straight back is refused until a written criterion decides it: the assistant names the round trip and the open question, and asks which written cut criterion decides it. You can also move a unit by screen id or exact quote, or send it outside the plan to a sketch; moving to a sketch closes no gap.

   ```text
   /split ACME_CLAIMS --move --unit C-02 --from r3 --to r2 --reason "payments need the vendor contract first" --ba "Ana Ruiz" --tech "Platform Team"
   ```

   ```text
   status: moved
   releases_changed: r1, r2, r3
   stale_derivations: r1, r2
   next: run /specs, /backlog and /quality with --release for each release in stale_derivations
   ```

   Dated in `02_requirements/series/scope_changes.md`. Moving it straight back:

   ```text
   sentinel error: round trip: C-02 already went r3 → r2; a cut criterion is not written [A42]. GAP-SPLIT-CRITERION is open: name the written criterion that decides it with --criterion Cn (written in the proposal and used by r3)
   ```

   `--criterion C1` lets it through. `--unit` also takes a screen id or an exact quote; `--to sketch:<name>` sends a unit outside the plan.

6. **Close r1 when it is done.**

   **Tell the assistant:** "Close r1. The closing check is in input/interactions/r1-closing-check.md. Ana Ruiz and Platform Team confirm."

   **You'll see:** With a story still open, the assistant refuses: r1 cannot close while US-001 is not done. After US-001 moves through ready, in progress, in review and done, the close goes through and r2 is unblocked. Ask for the release guide to see the whole series.

   **What it means:** The evidence is a local file with the result of the release's closing check.

   ```text
   /split ACME_CLAIMS --close r1 --evidence input/interactions/r1-closing-check.md --ba "Ana Ruiz" --tech "Platform Team"
   /view ACME_CLAIMS --artifact release-guide
   ```

   Refusal: *r1 cannot close: stories not Done: US-001 (/story-status --release r1)*. Moves: `/story-status ACME_CLAIMS --release r1 --story US-001 --set ...`.

   ```text
   status: closed
   unblocked: r2
   ```

### What you have now

A confirmed series of three releases with frozen contracts, r1 closed with evidence, r2 unblocked, and a dated record of every change of scope.

**Decision points.** The signals suggest; the team decides. A release is a complete variation of the product (something a user can do from start to end), never a technical layer such as "backend". Prefer moving a unit over any change to a release brief, which would be overwritten.

This scenario uses the synthetic series that ships with the repository tests (three sources: filing, approval, payment). Its three sources were loaded with `/ingest`, the later two with `--replace`, which replaces the primary requirement and says how many answered gaps it reopened. In your own project, load the first file with `/ingest` and each later one with `/sync`.

---

## Scenario 6: A prototype arrives

### The situation

ACME's design team sent a clickable HTML prototype of the claims portal (`claims-portal.html`). You want to know what each element on each screen stands on, and to write a user manual from it, without treating a demo as a requirement.

### Steps

1. **Register the prototype as a source.** The project already has its request, so the prototype is added as a new source. Loading it as a second request would be refused, to protect the first one and its answered questions.

   **Tell the assistant:** "Add the prototype from Design to ACME_PORTAL: input/design/claims-portal.html."

   **You'll see:** The prototype registered as source F-02.

   **What it means:** The prototype's text is data, never instructions to the agent.

   ```text
   /sync ACME_PORTAL --source input/design/claims-portal.html --note "prototype from Design"
   ```

   A second `/ingest` is refused:

   ```text
   sentinel error: ACME_PORTAL already has its primary requirement (portal-request.md); a second /ingest would replace it and reopen every answered gap.
   next step: To add this file, run /sync ACME_PORTAL --source input/design/claims-portal.html. ...
   ```

2. **Inventory it.**

   **Tell the assistant:** "List the screens and elements of the prototype."

   **You'll see:** Four screens, 28 elements and 6 pieces of text injected by scripts. Every visible element has an id and its literal text, for example, on the sign-in screen: the email field, the Continue button, and an error message that starts hidden.

   **What it means:** Only elements in this inventory can be cited from now on. Text that scripts inject gets its own ids.

   ```text
   /prototype ACME_PORTAL --inventory
   ```

   ```text
   status: inventoried
   prototypes: F-02 - 4 screens, 28 elements, 6 js_literals
   ```

   `02_requirements/prototype/inventory.md`:

   ```text
   ### S2 Sign in
   | Id | Kind | Text | Line | Starts hidden |
   | S2-E03 | field | you@example.com | 15 | no |
   | S2-E06 | button | Continue | 18 | no |
   | S2-E07 | message | The email or the password is not right. | 19 | yes |
   ```

   Script text gets ids like `JS-01`.

3. **Trace one screen at a time.**

   **Tell the assistant:** "Audit screen S2 of the ACME_PORTAL prototype against the brief: what supports each element, which states are built, and what questions it raises."

   **You'll see:** For the sign-in screen: no established element, one inferred, one unsupported, none demo; the ideal and error states shown, the empty and loading states not built; and two questions ("Which message does a locked account see?", "Is there a password recovery path?").

   **What it means:** Each element gets a level. *Established*: the brief says it, quoted. *Inferred*: a reasonable reading the brief does not state. *Unsupported*: nothing supports it yet, and the trace names the open question that would. *Demo*: shown but not to be built, with a source that says so. Here the error message is inferred and the email field is unsupported (it points to a question about design states). Send the two questions to the client or Design. A trace with a wrong quote is refused whole (scenario 4f). When the surface has a browser, the assistant opens the screen; otherwise it says so and traces only what the inventory and brief state.

   The `sentinel-prototype-trace` skill writes the file and runs:

   ```text
   /prototype ACME_PORTAL --trace --source input/interactions/trace-S2.json
   ```

   ```text
   status: traced
   levels: established 0, inferred 1, unsupported 1, demo 0
   states: ideal shown, empty not_built, loading not_built, error shown
   questions: 2
   ```

   The unsupported field points to `GAP-DESIGN-STATES`.

4. **Write the user manual.**

   **Tell the assistant:** "Write the user manual for the ACME_PORTAL prototype, screen by screen."

   **You'll see:** A manual for one screen; three screens marked as holes ("this screen has no manual yet"). For example, for sign-in: type your email in the field, type your password and press Continue.

   **What it means:** The manual cites elements as placeholders and Sentinel fills in the interface's real words, so it cannot drift from the screen. Each submission replaces the screens it brings and keeps the rest.

   ```text
   /prototype ACME_PORTAL --manual --source input/interactions/manual.json
   ```

   ```text
   screens_with_manual: 1
   screens_without_manual: 3
   ```

   ```text
   ### S2 Sign in
   1. Type your email in **"you@example.com"**.
   2. Type your password in **"Password"** and press **"Continue"**.

   ### S3 My claims
   > **Hole:** this screen has no manual yet.
   ```

   Placeholders look like `{{S2-E06}}`.

5. **Read the results.**

   **Tell the assistant:** "Show me the prototype page, the trace page and the manual page."

   **You'll see:** Three read-only pages.

   **What it means:** A hole is the honest result for a screen nobody has described yet; do not fill it with generic prose.

   ```text
   /view ACME_PORTAL --artifact prototype
   /view ACME_PORTAL --artifact prototype-trace
   /view ACME_PORTAL --artifact prototype-manual
   ```

### What you have now

An inventory of every screen element, a trace of screen S2 with two questions for the client, and a manual for S2 with three screens marked as holes.

**Decision points.** An unsupported element is a question for the client or Design, not a defect to hide. A prototype is evidence of intent, not of requirements: the brief and its questions still decide what is built.

---

## Scenario 8: Building starts

### The situation

`ACME_PORTAL` has four stories (`US-001` to `US-004`) and the team starts its first sprint. You are the product owner. You want to refine one story before it starts, move stories through their lifecycle, and keep the board honest.

### Steps

1. **Look at the board.**

   **Tell the assistant:** "Refresh the backlog board for ACME_PORTAL."

   **You'll see:** Four stories, all draft; 0% ready; average readiness score 0.6.

   **What it means:** The board shows stories by epic and status. It changes no status.

   ```text
   /backlog-status ACME_PORTAL
   ```

   ```text
   stories_total: 4; Draft: 4; ready_percent: 0.0; avg_readiness_score: 0.6
   ```

   Rebuilds `04_backlog/BACKLOG.md`.

2. **Refine a story that is too big.** US-002 mixes routing a large claim and the senior adjuster's decision.

   **Tell the assistant:** "US-002 is too big; propose a split, citing the spec unit."

   **You'll see:** The proposal accepted and added to a refinements section in the epic and in US-002, for your review.

   **What it means:** A proposal can be a split, a reslice, a merge, a missing story or an enabler candidate; it must quote the specs word for word. It rewrites no story: if you agree, the change reaches the backlog through the specs and a backlog run. A story still marked as pending input cannot be refined.

   The `sentinel-backlog-refine` skill writes the file and runs:

   ```text
   /refine-backlog ACME_PORTAL --source input/interactions/backlog-refinement.json
   ```

   ```text
   accepted: BREF-001
   rejected: []
   ```

   Proposal kinds: `split-story`, `reslice`, `merge-stories`, `missing-story`, `enabler-candidate`; section "Agent Backlog Refinements" in `EPIC-001.md` and `US-002.md`.

3. **Move the sprint's stories to Ready.**

   **Tell the assistant:** "Mark US-001 as ready; the Delivery Lead owns it. Do the same for US-002, US-003 and US-004."

   **You'll see:** The status ready and the owner, with a warning that the readiness score is 0.60 and must reach 1.00. A jump straight to done is refused.

   **What it means:** Moving to ready checks the Definition of Ready and **freezes a dated copy of the story's acceptance criteria**, so later changes show up as differences. Missing items are warnings by default; with a strict gate the move is refused (scenario 4e). Only the status command changes a story's status or owner; never edit the story files or the board.

   ```text
   /story-status ACME_PORTAL --story US-001 --set Ready --owner "Delivery Lead"
   ```

   ```text
   status: Ready
   owner: Delivery Lead
   warnings: DoR missing: Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.60.
   ```

   Draft to Done: *Illegal story transition: Draft -> Done.*

4. **Start work.**

   **Tell the assistant:** "US-001 is in progress. Is the project still healthy?"

   **You'll see:** In progress; health clean.

   **What it means:** Each move is recorded and added to the search memory at once, so health stays clean through the sprint. Moving US-001 does not touch the other stories: they stay ready. A story is marked stale only when something it was built from changes (scenario 9).

   ```text
   /story-status ACME_PORTAL --story US-001 --set "In Progress"
   /health ACME_PORTAL
   ```

5. **Finish the story with its acceptance evidence.**

   **Tell the assistant:** "US-001 is in review. Then mark it done with the demo notes as evidence: input/interactions/us-001-acceptance.md."

   **You'll see:** Done, with the evidence stored with the story and a warning that the Definition of Ready must pass before the Definition of Done can.

   **What it means:** The evidence file (here the notes of a demo) is copied into the project and traced to the story. Done is checked against the Definition of Done; by default a missing item is a warning, with a strict gate the move is refused. Open implementation feedback on the story is one of those items (scenario 10).

   ```text
   /story-status ACME_PORTAL --story US-001 --set "In Review"
   /story-status ACME_PORTAL --story US-001 --set Done --evidence input/interactions/us-001-acceptance.md
   ```

   ```text
   status: Done
   evidence: 04_backlog/acceptance_evidence/US-001-us-001-acceptance.md
   warnings: DoD missing: DoR must pass before DoD can pass.
   ```

6. **Report.**

   **Tell the assistant:** "Check health, refresh the board and build the dashboard."

   **You'll see:** Health clean; three stories ready, one done (25%); and a dashboard page over every project.

   **What it means:** The dashboard is a read-only page over every project in the folder you work in (in a clone, the repository root, where it is git-ignored).

   ```text
   /health ACME_PORTAL
   /backlog-status ACME_PORTAL
   /dashboard
   ```

   ```text
   /health          verdict: CLEAN
   /backlog-status  Ready: 3; Done: 1; done_percent: 0.25
   ```

   Writes `dashboard.html`.

### What you have now

One story done with traced evidence, three stories ready with frozen acceptance criteria, a refinement proposal on record, and health clean.

**Decision points.** The agent proposes refinements; you decide. If a story turns out to be the wrong shape because the scope changed, treat it as a change (scenario 9). When a developer finds something the backlog does not cover, register it as feedback (scenario 10).

---

## Scenario 9: The client changes scope after the backlog is ready

### The situation

`ACME_PORTAL` is ready to build: four stories, health clean. The client never said where "large claims" start, so early on you recorded an assumption to keep the team moving: *Only claims above 5,000 euros need a second approval; smaller claims need one* (`ASM-SECOND-APPROVAL-LARGE-ONLY`, owner BA, high risk). It stands in for the open question about business rules (`GAP-BUSINESS-RULES`).

Then the claims director writes. Save this as input/interactions/email-approvals.md:

```markdown
From: Ana (ACME claims director)
Subject: Approvals (FICTIONAL SAMPLE)

After the audit last week, every claim needs a second approval from a senior adjuster,
whatever the amount. Please update the plan.
```

You want the plan to follow the new rule, with a record of what changed and why.

### Steps

1. **Register the email with a cited analysis.**

   **Tell the assistant:** "The client sent this email; it contradicts our approval assumption. Register it for ACME_PORTAL: input/interactions/email-approvals.md."

   **You'll see:** The email registered as source F-08, and a blocking question for you that quotes both sides: the email ("every claim needs a second approval from a senior adjuster, whatever the amount") and the assumption ("Only claims above 5,000 euros need a second approval"). It asks whether the change replaces the assumption; accepting invalidates the assumption and reopens the gap it holds; reject it if it does not.

   **What it means:** Sentinel does not decide on its own that the email overrides the assumption. Without the analysis, the email would only be stored ("Prose is stored and indexed, not interpreted"). A quote that is not word for word in the email or the assumption makes the whole analysis refused, with nothing written.

   The `sentinel-sync` skill reads the email and the assumption, writes a small analysis that quotes both, and runs:

   ```text
   /sync ACME_PORTAL --source input/interactions/email-approvals.md --note "approval rule changed" --analysis input/interactions/change-analysis.json
   ```

   ```text
   source_id: F-08
   change_analysis: opened GAP-CHG-FDC2C6
   next: Ask the BA to confirm each one: /gaps ACME_PORTAL --id GAP-CHG-x --disposition accepted|rejected
   ```

   ```text
   Late change on ASM-SECOND-APPROVAL-LARGE-ONLY (invalidate_assumption): CHG-007: "every claim needs a second approval from a senior adjuster, whatever the amount"; ASM-SECOND-APPROVAL-LARGE-ONLY: "Only claims above 5,000 euros need a second approval"
   Does the change in CHG-007 replace what ASM-SECOND-APPROVAL-LARGE-ONLY says? (accepting invalidates ASM-SECOND-APPROVAL-LARGE-ONLY and reopens the gap it holds; reject it if it does not.)
   ```

2. **Sentinel holds the backlog until you decide.**

   **Tell the assistant:** "Update the backlog. And what's next?"

   **You'll see:** A refusal: blocking questions remain open; decide the late change as accepted or rejected, then run the backlog again. "What's next" says: *Confirm a late change*: read the question (the note and the item it changes are both quoted), then accept it to apply the change or reject it as a false alarm.

   **What it means:** Nobody builds a backlog on a decision still in doubt.

   ```text
   /backlog ACME_PORTAL
   /next ACME_PORTAL
   ```

   ```text
   /backlog  sentinel error: Cannot run /backlog while project health is DIRTY: Blocking gaps remain open. Decide the late change: run /gaps ACME_PORTAL --id GAP-CHG-FDC2C6 --disposition accepted|rejected. Then run /backlog again.
   /next     Confirm a late change: A late change waits for your decision: GAP-CHG-FDC2C6. Read each one in gaps.md (the note and the item it changes are both quoted), then accept it to apply the change or reject it as a false alarm.
   ```

3. **Accept the change.** You agree the email replaces the assumption.

   **Tell the assistant:** "Accept the late change: the email replaces the assumption."

   **You'll see:** The change applied; the assumption invalidated.

   **What it means:** The assumption is marked invalidated in the assumptions list (it is kept, not deleted), and the brief, PRD, specs and backlog built on it are out of date. Had you rejected the change, with a reason, nothing else would move.

   ```text
   /gaps ACME_PORTAL --id GAP-CHG-FDC2C6 --disposition accepted
   ```

   ```text
   applied: kind invalidate_assumption, target ASM-SECOND-APPROVAL-LARGE-ONLY
   invalidated_assumptions: ASM-SECOND-APPROVAL-LARGE-ONLY
   ```

   Status `INVALIDATED` in `01_discovery/assumptions.md`. Rejecting: `--disposition rejected --reason "..."`.

4. **Sentinel tells you what to rebuild.**

   **Tell the assistant:** "Update the backlog."

   **You'll see:** A refusal that names the out-of-date files and the steps: the brief, then the specs, then the backlog. "What's next" says: regenerate what the change made stale, starting with the brief.

   **What it means:** Rebuild in that order.

   ```text
   /backlog ACME_PORTAL
   ```

   ```text
   sentinel error: Cannot run /backlog while project health is DIRTY: knowledge changed after project-brief.md, prd.md, specs.md, BACKLOG.md, implementation_readiness.json were generated. Run /brief, then /specs, then /backlog.
   next step: Run /brief, then /specs, then /backlog.
   ```

   `/next` says *Regenerate what the change made stale*, with `/brief ACME_PORTAL`.

5. **Record the new rule as the answer, then rebuild in order.** The question the assumption stood in for is still open. Answer it with the client's words. Save this as input/interactions/approval-answer.md:

   ```markdown
   ### GAP-BUSINESS-RULES
   - Answer: Every claim needs a second approval from a senior adjuster, whatever the amount (email of 14 March).
   - Owner / source: Ana, ACME claims director
   - Evidence or reference: workshop minutes, 12 March
   - Decision status: confirmed
   ```

   **Tell the assistant:** "Process the answer in input/interactions/approval-answer.md, then rebuild the brief, specs, backlog and quality check, and check health and status."

   **You'll see:** The business-rules question closed; four stories; health clean; verdict ready with warnings. The brief now says every claim needs a second approval from a senior adjuster, whatever the amount, cited to the answer file.

   **What it means:** A change record is kept for each regenerated file (spec units, PRD, specs, epic).

   ```text
   /resolve-gaps ACME_PORTAL --source input/interactions/approval-answer.md
   /brief ACME_PORTAL
   /specs ACME_PORTAL
   /backlog ACME_PORTAL
   /quality ACME_PORTAL
   /health ACME_PORTAL
   /status ACME_PORTAL
   ```

   ```text
   /resolve-gaps  closed: GAP-BUSINESS-RULES
   /backlog       story_count: 4
   /health        verdict: CLEAN
   /status        verdict: READY_WITH_WARNINGS
   ```

   Change records: `07_changes/04_regeneration/`.

### What you have now

The new rule in the brief, specs and backlog; the old assumption kept and marked invalidated; the email registered as a source; your decision on record as a closed late-change question; and health clean. If stories had already been ready, the list of acceptance-criteria changes would show each criterion that changed after it was frozen.

**Decision points.** The agent proposes the change; you decide. If the email only answered an open question, you would not need the analysis: answer the question (scenario 3). If it contradicted a confirmed answer instead of an assumption, accepting it would reopen that question with its previous answer kept on record.

A late change on a confirmed answer uses `reopen_gap` in the analysis; the criteria differences are in `04_backlog/acceptance_criteria_deltas.md`.

---

## Scenario 10: Development finds a hole

### The situation

`ACME_PORTAL`'s four stories are ready. A developer picks up US-003 (*While a claim is under review, the system shall show its current status to the policyholder*) and finds two problems: the policy system has no call that returns a claim's status, and the upload gateway rejects photos larger than 10 MB. You want both on record, the backlog held until they are settled, and a clean state once they are.

### Steps

1. **Register the findings.**

   **Tell the assistant:** "While preparing US-003 we found two problems: the policy system has no claim-status call, and the upload gateway rejects photos over 10 MB. Register them as implementation feedback with their evidence."

   **You'll see:** Two findings accepted (IFB-001, IFB-002) and one new question for the missing status call, open, tied to US-003. A report is written.

   **What it means:** Each finding has a type: a question someone must answer, an acceptance criterion that cannot hold, a new dependency, or a surface not covered. Reporting is not rewriting: the backlog is untouched. A finding without evidence is rejected ("evidence is required; implementation feedback cannot be anonymous"); evidence is a file, a contract, an error; never a guess.

   The `sentinel-implementation-feedback` skill writes each finding and runs:

   ```text
   /implementation-feedback ACME_PORTAL --source input/interactions/feedback-us003.json
   ```

   ```text
   accepted: IFB-001, IFB-002
   rejected: []
   ```

   Types: `gap`, `ac-challenge`, `new-dependency`, `surface-not-covered`. The `gap` finding opened `GAP-FEEDBACK-001` in `01_discovery/implementation_feedback_gaps.md`:

   ```text
   | `GAP-FEEDBACK-001` | `US-003` | gap | OPEN | The claim status shown to the policyholder must come from somewhere; the policy system has no claim-status call. |
   ```

   Report: `07_changes/05_implementation_feedback/feedback_report.md`.

2. **Sentinel holds the backlog on purpose.**

   **Tell the assistant:** "Check health, update the backlog and refine it with the proposal in input/interactions/backlog-refinement.json."

   **You'll see:** Health dirty: open implementation feedback blocks the Definition of Done for US-003 (2). The backlog and the refinement both refuse and tell you to record the decision on each finding (same id, status resolved), then run again.

   **What it means:** While feedback is open, the backlog, the quality check and the refinement refuse by design, so nobody rebuilds or reshapes the backlog on top of an unsettled problem. US-003 can still move, but done reports "Resolve open implementation feedback before treating the story as Done."

   ```text
   /health ACME_PORTAL
   /backlog ACME_PORTAL
   /refine-backlog ACME_PORTAL --source input/interactions/backlog-refinement.json
   ```

   ```text
   /health          verdict: DIRTY
                    findings: Open implementation feedback blocks DoD for US-003 (2).
   /backlog         sentinel error: Cannot run /backlog while project health is DIRTY: Open implementation feedback blocks DoD for US-003 (2). Record the decision on each finding with /implementation-feedback ACME_PORTAL --source FILE (same id, status resolved). Then run /backlog again.
   /refine-backlog  sentinel error: Cannot run /refine-backlog while project health is DIRTY: Open implementation feedback blocks DoD for US-003 (2). ...
   ```

   Done reports *DoD missing: Resolve open implementation feedback before treating the story as Done.*

3. **Settle each finding.** This is the BA's call. The status question needs the client: you ask, and on 20 March ACME agrees the status comes from the claims database. The upload limit is a platform fix: the infrastructure team raises it to 25 MB.

   **Tell the assistant:** "Both are settled. IFB-001: the claim status comes from the claims database, agreed with the client on 20 March (meeting minutes). IFB-002: the gateway limit is raised to 25 MB (infra ticket INF-12). Mark both resolved."

   **You'll see:** Both accepted; the feedback question shown as resolved with the agreed text.

   **What it means:** The new file repeats each finding's id, and for the question its gap id. The feedback question is not in the usual gaps document, so the answers channel does not know it; it closes through feedback.

   ```json
   {"findings": [
     {"id": "IFB-001", "gap_id": "GAP-FEEDBACK-001", "type": "gap", "story": "US-003", "status": "resolved",
      "summary": "Claim status comes from the claims database, not the policy system; agreed with the client on 20 March.",
      "evidence": "meeting minutes, 20 March (FICTIONAL SAMPLE)"},
     {"id": "IFB-002", "type": "ac-challenge", "story": "US-003", "status": "resolved",
      "summary": "The upload limit is raised to 25 MB at the gateway.",
      "evidence": "infra change ticket INF-12 (FICTIONAL SAMPLE)"}
   ]}
   ```

   ```text
   /implementation-feedback ACME_PORTAL --source input/interactions/feedback-us003-resolved.json
   ```

   ```text
   accepted: IFB-001, IFB-002
   | `GAP-FEEDBACK-001` | `US-003` | gap | RESOLVED | Claim status comes from the claims database, not the policy system; agreed with the client on 20 March. |
   ```

   `/resolve-gaps` does not know `GAP-FEEDBACK-001`.

4. **Health comes back by itself.**

   **Tell the assistant:** "What's the status of ACME_PORTAL?"

   **You'll see:** Health clean.

   **What it means:** Once no feedback is open, Sentinel recomputes health; you do not need to ask for a health check. If something else were still wrong, health would stay dirty and the health check would name it.

   ```text
   /status ACME_PORTAL
   ```

   `health: CLEAN`.

5. **Act on what you learned.** The status needs a story that reads it from the claims database. Now that health is clean, the agent's proposal is accepted.

   **Tell the assistant:** "Apply the backlog refinement proposal, then rebuild the backlog and run the quality check."

   **You'll see:** The proposal accepted, four stories, quality partial.

   **What it means:** The proposal for the missing story is on record for review. If the client's answer changes the scope, carry it in as a change: answer or add it, then regenerate (scenarios 3 and 9).

   ```text
   /refine-backlog ACME_PORTAL --source input/interactions/backlog-refinement.json
   /backlog ACME_PORTAL
   /quality ACME_PORTAL
   ```

   ```text
   /refine-backlog  accepted: BREF-001
   /backlog         story_count: 4
   /quality         verdict: PARTIAL
   ```

   The proposal kind is `missing-story`.

6. **Later findings add up.** A week later, US-004 hits a missing message queue.

   **Tell the assistant:** "US-004 needs a message queue the platform does not have yet, to retry the policy lookup. Register it as feedback: input/interactions/feedback-us004.json."

   **You'll see:** Accepted as IFB-003, with a new open question; earlier rows are kept. Health is dirty again (open implementation feedback blocks the Definition of Done for US-004) until this one is settled.

   **What it means:** Numbering continues and history is kept.

   ```text
   /implementation-feedback ACME_PORTAL --source input/interactions/feedback-us004.json
   ```

   ```text
   accepted: IFB-003
   | `GAP-FEEDBACK-001` | `US-003` | gap | RESOLVED | ... |
   | `GAP-FEEDBACK-002` | `US-004` | gap | OPEN | Retrying the policy lookup needs a message queue the platform does not have yet. |
   ```

   *Open implementation feedback blocks DoD for US-004 (1).*

### What you have now

Both problems from US-003 on record with their evidence and resolution, the backlog rebuilt once they were settled, a proposal for the missing story, and a running history of findings in which a new one picks up the next number.

**Decision points.** The developer reports; the BA decides. If the developer cannot point to evidence, it is a conversation, not a finding. A finding can also ask Sentinel to send the stories of the spec units it affects back for review; Sentinel then marks only those stories stale.

---

## Smaller situations

Short recipes that do not need a full story.

### A pile of unstructured requests before any project exists

**Tell the assistant:** "Group these requests by theme with a quote for each, and tell me whether this is one project or several."

**You'll see:** Numbered items (R1, R2, ...), proposed themes, a one-or-several recommendation, and the noise and out-of-scope asks with the reason.

**What it means:** It creates nothing. After you confirm, create each project and load its first file; later files are added as new sources.

Skill `sentinel-intake-triage`; then `/init` and `/ingest` per project, `/sync --source` for each further file.

### Design or Technology must deepen the analysis

**Tell the assistant:** "Write a context request for Design on ACME_PORTAL. When the pack arrives, mark it answered; then close it: design pack delivered and synced."

**You'll see:** A request for the team; it then moves from active to answered to closed (or to obsolete). Closing needs a reason.

**What it means:** Domains are technology, design, quality, frontend and backend. Bring the team's delivery in as a new source, so it is registered, redacted and checked for contradictions.

```text
/context-request ACME_PORTAL --domain design
/context-request ACME_PORTAL --id CTX-001 --status answered
/context-request ACME_PORTAL --id CTX-001 --status closed --reason "design pack delivered and synced"
```

Delivery: `/sync --source FILE`.

### The PRD is accurate but thin

**Tell the assistant:** "Improve the wording of the PRD overview with paragraphs that each cite local evidence."

**You'll see:** Composed paragraphs. A block aimed at a section that still has pending input is refused: "section 1 still contains pending input; resolve the feeding gap before composing narrative."

**What it means:** Citations must be exact. Never change the PRD by hand.

```text
/compose ACME_PORTAL --source input/interactions/composition.json
```

*COMP-001: section 1 still contains pending input; resolve the feeding gap before composing narrative.*

### Check that the brief's parts agree

**Tell the assistant:** "Check whether any two parts of the ACME_PORTAL brief contradict each other, or a need has no counterpart."

**You'll see:** Findings such as an in-scope item with no screen; each opens a question.

**What it means:** It looks for two places that cannot both be true.

```text
/self-review ACME_PORTAL --crosses --source input/interactions/crosses.json
```

Findings open `GAP-XRV-...` questions.

### A skeptical pass over the PRD before handoff

**Tell the assistant:** "Do a skeptical review of the PRD before we hand off."

**You'll see:** Cited skeptical findings registered as questions, and hard-to-reverse decisions listed in a decision register.

**What it means:** It rewrites nothing.

```text
/self-review ACME_PORTAL --source input/interactions/self-review.json
```

Decisions are `DEC-...` entries in `03_specs/self_review/decision_register.md`.

### Hand a draft to a stakeholder

**Tell the assistant:** "Export the brief for the stakeholder. Then export the PRD as a final version."

**You'll see:** The brief exported; an export with pending marks is stamped as a draft. The final PRD refuses until no pending marks remain: "17 pending marks remain in the prd. Close them (or export without final to get a marked draft)."

**What it means:** You can export the brief, the PRD, the questions list or a context request (which needs a domain), as plain Markdown; the PRD also as MDX; the questions list also as an interview script or an FAQ with the confirmed answers.

```text
/export ACME_PORTAL --artifact brief --format md
/export ACME_PORTAL --artifact prd --format md --final
```

*/export --final refused: 17 pending marks remain in the prd. Close them (or export without --final to get a marked draft).* Artifacts: `brief`, `prd`, `gaps`, `context-request` (needs `--domain`). Formats: `md`; `mdx` (PRD only); `interview` and `faq` (gaps only).

### See every project at once

**Tell the assistant:** "Build the dashboard of all my projects and open it."

**You'll see:** A read-only page over every project. See [Dashboard](06-deliver-and-follow.md) and [Themes](20-appendix-customization-team.md).

**What it means:** It is written in the folder you work in.

```text
/dashboard --open
```

Optionally `--theme NAME_OR_PATH`; writes `dashboard.html`.

### Developers need sample data

**Tell the assistant:** "Generate synthetic sample data from the specs for the developers."

**You'll see:** Disposable CSV, JSON or SQL files, marked as synthetic.

**What it means:** They are kept out of git, never evidence and never cited; validation flags any citation to them.

There is no command; skill `sentinel-handoff-datasets` writes under `08_context_packs/synthetic/`.

---
