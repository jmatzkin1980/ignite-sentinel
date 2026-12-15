# Scenarios: a project

<!-- inc9b-split -->

## When to use this page

Use it when you know what happened to your project (a first request, a vague note, a change from the client, a prototype from Design) and want the short story of what to ask and what comes out. Every scenario has the same three parts: the situation, what to ask the assistant, and what comes out, with the files and the real output. The steps behind each one are explained in pages [04](04-from-request-to-brief.md) to [10](10-new-source-midway.md).

> [!NOTE]
> Every company, person, number and quote below is invented. The example is **ALTA_PROV**, a supplier registration form for the Purchasing team. Nothing here is real client data. Every output on this page comes from a real run of these exact commands in an empty folder, with the fixture files in `tests/fixtures/inc9b/`. Long answers are abridged where marked, and paths start at `workspaces/` (the tool prints the full folder path). Sentinel writes each workspace in the language of its sources: these files are in English, so the outputs are in English.

## How to read these scenarios

Each scenario has the same shape:

- **The situation:** who you are, what arrived, and what you want.
- **What to ask the assistant:** one request in plain words, then the command it runs, for people who work in a terminal.
- **What comes out:** the files that appear and the real result. A table "In / Out" names the files that go in and the files that come out.
- **What you have now:** what you end with.

A few terms come back often. A **gap** is an open question Sentinel found in your material. The **brief** is the project brief, the document Sentinel compiles from your evidence. **Health** is clean when every generated file still matches what it was built from, and dirty when something needs regenerating. The [glossary](01-what-is-ignite-sentinel.md#glossary) has the rest.

**Talking to the assistant.** You say what you want in plain words ("the client answered the questions in this file; process them") and the assistant does the work. Where a request names a file, it is a file you received and saved in `../compras/`, a folder of yours outside the Sentinel root; Sentinel copies it once into the right kind folder of `1_sources/`. You can also drop a file straight into a kind folder of the project (for example `1_sources/meetings/`) and ask to scan: a bare `/sync ALTA_PROV` registers it in place. How commands are typed in a terminal, in Codex and with the Claude Code plugin is on [page 01](01-what-is-ignite-sentinel.md).

**Who writes the analysis files.** Several steps need a small file that an agent writes for you: extra gaps, a pre-mortem, an assumption, a release proposal, a prototype trace, a harvest, implementation feedback, a backlog refinement, a change analysis. You ask in plain words; the assistant writes the file with exact quotes from your evidence and checks it. In a plain terminal you write the file yourself.

**Two rules hold everywhere.**

1. **Generated files change only through Sentinel.** The questions list, requirements, brief, specs and backlog are written by Sentinel. To change them, give Sentinel new evidence: answers, or new material. A hand edit is flagged by the health check.
2. **A refusal is information.** When the assistant stops, it says why and what to do. Asking "what should I do next?" gives the next step at any time. [Scenario 4](13-when-something-went-wrong.md#scenario-4-a-command-refuses-and-how-to-recover) shows every kind of refusal.

### Which scenario is yours?

<!-- Diagram source: user_guide/images/scenario-picker.mmd (re-render with tools/render_doc_diagrams.py) -->
![Which scenario to read: with no project yet, triage a pile of requests or start with scenario 1; with a project, pick scenario 2 to 11 by what happened.](images/scenario-picker.svg)

| Your situation | Scenario |
| --- | --- |
| One clear request, nothing exists yet | [1. A new project from one request](#scenario-1-a-new-project-from-one-request) |
| The request is a few lines of adjectives | [2. A thin request, several answer rounds](#scenario-2-a-thin-request-several-answer-rounds) |
| New material arrives while you work (a change request, meeting notes, a new version of a document) | [3. A requirement changes mid-flight](#scenario-3-a-requirement-changes-mid-flight) |
| A command refused | [4. A command refuses, and how to recover](13-when-something-went-wrong.md#scenario-4-a-command-refuses-and-how-to-recover) |
| The scope is too big for one release | [5. Splitting a release into r1, r2 and r3](12-scenarios-change.md#scenario-5-splitting-a-release-into-r1-r2-and-r3) |
| Design sent a clickable HTML prototype | [6. A prototype arrives](#scenario-6-a-prototype-arrives) |
| The project extends a system that already exists in code | [7. An existing system](12-scenarios-change.md#scenario-7-an-existing-system) |
| The team starts building | [8. Building starts](#scenario-8-building-starts) |
| The client changes a rule after the backlog is ready | [9. The client changes scope after the backlog is ready](#scenario-9-the-client-changes-scope-after-the-backlog-is-ready) |
| A developer finds something the backlog does not cover | [10. Development finds a hole](#scenario-10-development-finds-a-hole) |
| A change or new feature on something that already exists (no new project) | [11. A change on something that already exists](12-scenarios-change.md#scenario-11-a-change-on-something-that-already-exists) |
| You inherit a project, or come back after weeks | [You take over a project](#situation-you-take-over-a-project-or-come-back-after-weeks) |
| The sponsor wants to see where the project stands | [You prepare the demo for the sponsor](#situation-you-prepare-the-demo-for-the-sponsor) |
| The scope is split and development gets one release at a time | [You hand a project to development, one release at a time](#situation-you-hand-a-project-to-development-one-release-at-a-time) |
| Something small: triage, domain teams, exports, the portfolio page | [Smaller situations](#smaller-situations) |

| Role | Start with |
| --- | --- |
| Business analyst | 1, 2, 3, 9, 4, and taking over a project |
| Product manager | 1, 5, 6, 9, the readiness view in 1, the sponsor demo and the hand-over by releases |
| Developer | 8, 10, 4 |

For one procedure per situation, without the story, see the guide index ([00-user-guide.md](00-user-guide.md)) and the [step matrix](15-flow-step-matrix.md).

---

## Scenario 1: A new project from one request

### The situation

You are the business analyst for a company that wants a supplier registration form in its backoffice. Nothing exists yet. You received one short email from Purchasing. You want a brief, a PRD, a backlog and a checked project that a team can build from.

Save this as `../compras/request-alta.md` (it is `tests/fixtures/inc9b/request_alta_en.md`):

```markdown
# Request: supplier registration with approval by amount

Purchasing needs a supplier registration form in the backoffice. The analyst enters the supplier's tax and bank details, and the system sends the registration for approval when the estimated purchase amount is above the threshold set by the Head of Purchasing.

Objective: reduce the supplier registration time from five days to one in the first quarter.

In scope: registration form, approvals queue and tax id validation. Out of scope: removing or editing suppliers.

Metric: average registration time measured on the monthly Purchasing report.
```

The text is short on purpose. Finding what is missing is Sentinel's first job.

### What to ask, and what comes out

**1. Check the installation once.**

**Tell the assistant:** "Check that Sentinel is installed correctly."

```text
/doctor
```

Real result (abridged): `"verdict": "PASS"`, and in `summary` `{"failures": 0, "warnings": 4}`. A warning about the optional vector memory can appear; it is fine, Sentinel falls back to its built-in search. In a Claude Code clone, `/doctor` is also Claude Code's own command; if the wrong one starts, send `/sentinel /doctor`.

**2. Create the project and load the request.**

**Tell the assistant:** "Start a project called ALTA_PROV and read the request in ../compras/request-alta.md. Then tell me where it stands."

```text
/init ALTA_PROV
/ingest ALTA_PROV --source ../compras/request-alta.md
/status ALTA_PROV
```

| In | Out |
|---|---|
| `../compras/request-alta.md` | A redacted copy at `workspaces/_own/projects/ALTA_PROV/1_sources/request/request-alta.md`, the source register `.sentinel/state/source_manifest.json`, the requirement `3_deliverables/brief/requirements.md` and the questions in `2_work/gaps.md` |

The file came from `../compras/`, outside the workspace, so Sentinel copies it once into `1_sources/request/`. A file you later drop yourself into a kind folder of the project (for example `1_sources/design/`) is the source itself, with no copy: a bare `/sync ALTA_PROV` registers it in place.

Real result of `/status` (abridged):

```json
{
  "project_id": "ALTA_PROV",
  "health": "DIRTY",
  "project_language": "en",
  "readiness_stage": "CLIENT_RESPONSE_NEEDED",
  "verdict": {
    "verdict": "NOT_READY",
    "blocking_open": ["GAP-ACCEPTANCE", "GAP-USERS"],
    "blockers": ["2 blocking gap(s) open: GAP-ACCEPTANCE, GAP-USERS."],
    "next_step": {
      "key": "brief_settings",
      "title": "Confirm the brief settings",
      "command": "/brief ALTA_PROV --profile UI --genesis greenfield"
    }
  },
  "gap_counts": { "open": 25, "blocking_open": 2, "total": 25 },
  "...": "..."
}
```

A new project starts not ready, with health `CLEAN` and a `pending` step (`/ingest`); once the request is loaded, health is `DIRTY` while blocking questions are open. That is the starting point, not an error. A copy of the email is kept with anything that looks like a password or key masked, and text that reads like an order to the agent is flagged and ignored. In a Claude Code clone, `/init` is also Claude Code's own command; if the wrong one starts, send `/sentinel /init ALTA_PROV`.

**3. Confirm the brief settings.** The *profile* says what kind of thing you are building; the *genesis* says whether it starts from nothing or from an existing system.

**Tell the assistant:** "It's a new backoffice form built from scratch, with a user interface. Write the project brief for ALTA_PROV."

```text
/brief ALTA_PROV --profile UI --genesis greenfield
```

| Setting | Meaning | Values |
| --- | --- | --- |
| `--profile` | What kind of thing this is; it decides which places of the brief apply. Comma-separate several. | `UI` screens, `API`, `BAT` batch jobs, `INT` third-party integration, `MIG` migration, `REG` regulated, `MT` multi-tenant |
| `--genesis` | Where it starts. `MIG` requires `brownfield-replacement`. | `greenfield`, `brownfield-integration`, `brownfield-extension`, `brownfield-replacement` |
| `--validation-direction` | Is the brief about something to build, or something already built? | `to-build`, `built` |

| In | Out |
|---|---|
| The two settings | `workspaces/_own/projects/ALTA_PROV/3_deliverables/brief/project-brief.md` and `.sentinel/state/brief/brief_compile_report.json` |

Real result: `"blocked": false`, with the brief path. If you are not sure of the values, run `/next ALTA_PROV` first: until you confirm them it proposes values guessed from the request, and you should check them, not accept them blindly. From now on the brief is recompiled every time an answer arrives. Until you confirm, the maturity stays blocked and `/specs` refuses. A project created with `/init --brief-version 1` keeps the older brief layout and skips this step.

**4. Send the client the questions.**

**Tell the assistant:** "Write the interview script with all the open questions for the client."

```text
/gaps ALTA_PROV
/export ALTA_PROV --artifact gaps --format interview
```

| In | Out |
|---|---|
| The open questions | `2_work/gaps.md` (your working list, rebuilt by `/gaps`) and `3_deliverables/exports/gaps-interview.md` (the file you send) |

Real result of `/gaps`: `"gap_counts": {"open": 30, "blocking_open": 2, "total": 30}`. Real start of the interview file (blocking questions first, empty answer fields, one reference code per question):

```text
# Interview Script - ALTA_PROV
...
## Blocking questions

**Business goals and rules**

### GAP-USERS

**1.** Which users, personas, or roles are in scope?

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:

**Quality and testing**

### GAP-ACCEPTANCE

**2.** What observable conditions prove the requirement is done?
...
```

Read it before sending and drop any question that does not fit.

**5. Process the answers.** The client fills in the file. Save the answers as `../compras/answers-alta.md` (it is `tests/fixtures/inc9b/answers_alta_en.md`). It answers both blocking questions, and the acceptance answer is written as "When ..., the system shall ...":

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

**Tell the assistant:** "The client answered in ../compras/answers-alta.md. Process it and check how mature the project is."

```text
/resolve-gaps ALTA_PROV --source ../compras/answers-alta.md
/maturity ALTA_PROV
```

| In | Out |
|---|---|
| `../compras/answers-alta.md` | The two questions closed in `2_work/gaps.md`; the report `2_work/answer_reports/answers-alta_gap_resolution_report.md`; the brief recompiled; the behaviour written as `REQ-EARS-001` in the EARS table of `3_deliverables/brief/requirements.md` |

Real result of `/resolve-gaps` (abridged):

```json
{
  "closed": ["GAP-USERS", "GAP-ACCEPTANCE"],
  "answered": [],
  "partially_closed": [],
  "open": ["GAP-BUSINESS-RULES", "GAP-PRD-PERSONA-DETAIL", "..."],
  "gap_counts": { "open": 28, "closed": 2, "blocking_open": 0, "total": 30 },
  "closure_findings": [],
  "brief_v2": { "rewritten_places": ["1.5", "2.1"], "...": "..." },
  "...": "..."
}
```

`/maturity` answers `"readiness": "READY_FOR_SPECS"` with `"blocking_gaps": []`. The result lists `closed`, `partially_closed`, `open`, `closure_findings` and `knowledge_metabolism` (assumptions validated, artifacts now stale); `brief_v2.rewritten_places` lists the places of the brief each answer filled.

A question closes only when the answer is substantive **and** its decision status is confirmed (or not applicable). "TBD" or "depends" keeps it open. Every closure needs an evidence line; one without it is listed as a finding. Each "When ..., the system shall ..." sentence in a confirmed answer becomes its own requirement, so one answer can carry several behaviours. Answer each question once: if a file has two sections for the same question, Sentinel merges them and says so.

**6. Close what is left, then generate the PRD, specs and backlog.** No blocking question is open, but the brief still has questions about its own places. You answer the ones that matter in a second round. Save it as `../compras/answers-round2.md` (it is `tests/fixtures/inc9b/answers_alta_ready_en.md`: nine answers, from the business rules to four places of the brief).

**Tell the assistant:** "Process the second round of answers in ../compras/answers-round2.md. Then write the specs, the backlog and run the quality check."

```text
/resolve-gaps ALTA_PROV --source ../compras/answers-round2.md
/specs ALTA_PROV
/backlog ALTA_PROV
/quality ALTA_PROV
```

| In | Out |
|---|---|
| The second answers file | `3_deliverables/prd/prd.md`, `3_deliverables/specs/specs.md`, `3_deliverables/specs/units/SPEC-U-001.md`; `3_deliverables/backlog/EPIC-001.md`, `3_deliverables/backlog/US-001.md`, `3_deliverables/backlog/BACKLOG.md`, `3_deliverables/backlog/SLICE-PLAN.md`; `3_deliverables/tests/TC-001.md` and the audit `2_work/quality/backlog_readiness_audit.md` |

Real results (abridged): `/resolve-gaps` closes nine questions (`gap_counts`: open 19, closed 11, blocking 0); `/specs` warns that some PRD sections are still below threshold (for example section 5, Non-Functional Requirements, fed by `GAP-TECH-NFR`); `/backlog` prints `"story_count": "1"`, `"epic_count": "1"`, `"foundation_warnings": []`; `/quality` prints `"count": 1` and `"verdict": "PARTIAL"`.

Here the answers hold one behaviour, so there is one spec unit and one story. The story is written in the form "As the Purchasing analysts, I want to send the supplier registration to the approvals queue of the Head of Purchasing when an analyst submits a supplier registration above the approval threshold": the actor comes from the confirmed answer about users, and the "so that ..." clause appears only when the objective is confirmed. `PARTIAL` means some Definition-of-Ready items are still missing; the audit lists them. The backlog also has a slice plan and the packs an implementation agent reads.

**7. Check everything before anyone builds.**

**Tell the assistant:** "Trace everything, check health, validate, and tell me the status and what's next."

```text
/trace ALTA_PROV
/health ALTA_PROV
/validate ALTA_PROV
/status ALTA_PROV
/next ALTA_PROV
```

Real results (abridged):

```text
/health    "verdict": "CLEAN", "findings": []
/validate  "verdict": "VALID", "findings": [], "warnings": [ "project-brief.md carries no evidence markers (`Evidence:`); its claims cite the source with `[[...]]`.", "prd.md is partially evidence-backed (score 0.483): 15 pending markers remain.", "..." ]
/status    "verdict": "READY_WITH_WARNINGS", "blockers": [], "ready_to_build": { "ready": true, "line": "Ready to build: yes. No pending mark blocks." }
/next      "key": "handoff", "title": "Validate and hand off",
           "text": "The backlog and its quality check are done. Run /validate, export what you hand off with /export, and track each story with /story-status."
```

The validation prints advisory warnings about thin content; they do not change the verdict. `/trace` writes the traceability graph (`3_deliverables/traceability`).

**8. Show it to a manager or the client.**

**Tell the assistant:** "Show me the readiness page and the PRD page."

```text
/view ALTA_PROV --artifact readiness
/view ALTA_PROV --artifact prd
```

| In | Out |
|---|---|
| The generated documents | `workspaces/_own/projects/ALTA_PROV/3_deliverables/views/readiness.html` and `views/prd.html`, read-only pages that load nothing from the internet |

Real result of the first (abridged): `"artifact": "readiness"`, `"verdict": "READY_WITH_WARNINGS"`, `"items": 3`, `"items_note": "workspace + stories + waves + releases: 3 board rows"`. Add `--open` to open the page in the browser. More views, exports and the dashboard are on [page 06](06-deliver-and-follow.md).

### What you have now

A confirmed project brief, a PRD, a specs index with one unit, an epic with one story and its test case, health clean, validation valid and a verdict of ready with warnings. Questions still open (19 in this run) are not blocking; they are the pending marks in the PRD.

**Decision points.** Confirm the brief settings before anything else. Ask the client with the interview script, never with your working list. Close the blocking questions first; the rest can wait for later rounds. If something goes wrong on the way, the steps for each refusal are on [page 13](13-when-something-went-wrong.md).

---

## Scenario 2: A thin request, several answer rounds

### The situation

Purchasing sent a two-line note about the supplier registration. You want to find what is missing, send each question to the right person, and run short answer rounds until a team could start.

Save this as `../compras/purchasing-note.md` (it is `tests/fixtures/inc9b/note_short_alta_en.md`):

```markdown
# Purchasing note

The supplier registration has to improve: today it takes too long and data gets lost.

The Head of Purchasing talked about it with Finance, but there are no more details yet.
```

### What to ask, and what comes out

**1. Create the project and confirm the settings.**

**Tell the assistant:** "Start ALTA_PROV from ../compras/purchasing-note.md. It's a new build with a user interface. Then show me the status."

```text
/init ALTA_PROV
/ingest ALTA_PROV --source ../compras/purchasing-note.md
/brief ALTA_PROV --profile UI --genesis greenfield
/status ALTA_PROV
```

Real result of `/status` (abridged): `"verdict": "NOT_READY"`, `"blocking_open": ["GAP-ACCEPTANCE", "GAP-OBJECTIVE", "GAP-SCOPE", "GAP-USERS"]`, `"gap_counts": {"open": 31, "blocking_open": 4, "total": 31}`. Four blocking questions among 31: nothing in the note says what done looks like, what the goal is, what is in scope or who the users are. Sentinel has done what it can until people answer.

**2. Ask the agent to read for what the checklist missed.** The checklist finds the standard holes. An agent reading the note finds the ones specific to it.

**Tell the assistant:** "Read the raw requirement for ALTA_PROV and add the gaps the checklist missed, quoting the exact text for each. Then run a pre-mortem."

The agent writes two small files (`../compras/analysis.json` and `findings.json`, here `tests/fixtures/inc9b/thin_annotate_en.json` and `thin_challenge_en.json`) and runs:

```text
/annotate ALTA_PROV --source ../compras/analysis.json
/challenge ALTA_PROV --source ../compras/findings.json
```

| In | Out |
|---|---|
| Two JSON files written by the agent, each question quoting the note word for word | New questions in `2_work/gaps.md`; the logs of the two analyses next to it |

Real results: `/annotate` answers `"merged": ["GAP-DATA-LOSS", "GAP-REGISTRATION-TIME"]` and `/challenge` answers `"merged": ["GAP-FINANCE-ROLE"]`. Each new question quotes the note ("data gets lost", "today it takes too long", "The Head of Purchasing talked about it with Finance"); a quote that is not in the note is refused. These only add questions; none closes one. The questions the agent raises with high severity block, like the checklist's.

**3. Record your decision on each question the agent raised.**

**Tell the assistant:** "Accept the Finance question. It is a real hole."

```text
/gaps ALTA_PROV --id GAP-FINANCE-ROLE --disposition accepted
```

Real result (abridged): `"origin": "challenge"`, `"disposition": "accepted"`, and the false-alarm rate per channel (`"challenge": {"raised": 1, "accepted": 1, "false_alarm_rate": 0.0}`). Accepted, rejected or irrelevant records what you think of an agent's question, so the false-alarm rate stays visible. Rejecting or calling one irrelevant needs a reason (`--reason`). It does not close the question; only an answer does. It works only on questions an agent raised: on a checklist question such as `GAP-USERS` the assistant refuses. Real refusal (exit 3):

```text
sentinel error: GAP-USERS has origin 'checklist'; a disposition applies only to gaps an agentic channel raised (agent, challenge, scrutiny, implementability-probe, self-review, sufficiency, anchor-review, cross-review).
```

**4. Register who answers what, then plan round 1.**

**Tell the assistant:** "The Head of Purchasing answers the questions about the supplier registration. Register them, then give me the five questions to ask first and write the interview script."

```text
/stakeholders ALTA_PROV --add --name "Head of Purchasing" --domain business --topic "supplier registration"
/gaps ALTA_PROV --top 5
/export ALTA_PROV --artifact gaps --format interview
```

| In | Out |
|---|---|
| A person with a domain and a topic | `2_work/stakeholders.md` (id `STK-001`); the round in `2_work/gap_round.md`; the script in `3_deliverables/exports/gaps-interview.md`, grouped by person |

Real start of `gap_round.md`:

```text
5 of 34 open gaps. One decision per question; the recommended option is an inference and never applies by itself.

## 1. GAP-SCOPE (client, critical)
## 2. GAP-DATA-LOSS (synthesis, high)
   - A. Confirm `data gets lost` is in scope and answer the missing `Information Needed` detail. (recommended, inferred)
   - B. Confirm `data gets lost` is context-only, out of scope, or pending, and state the boundary.
   - Leave pending
## 3. GAP-FINANCE-ROLE (synthesis, high)
...
```

The five are `GAP-SCOPE`, `GAP-DATA-LOSS`, `GAP-FINANCE-ROLE`, `GAP-OBJECTIVE` and `GAP-USERS`. The recommended option is an inference and never applies by itself. The script holds **every** open question, not only the five; from now on it groups them by person. Sentinel never invents an owner: a question with no matching person stays under "Questions with no contact named yet" (here, scope and acceptance).

**5. Process round 1.** Save the answers as `../compras/round1-answers.md` (it is `tests/fixtures/inc9b/answers_thin_round1_en.md`: scope, objective and users).

**Tell the assistant:** "Process the round 1 answers: ../compras/round1-answers.md."

```text
/resolve-gaps ALTA_PROV --source ../compras/round1-answers.md
```

Real result (abridged): `"closed": ["GAP-OBJECTIVE", "GAP-USERS", "GAP-SCOPE"]`, `"gap_counts": {"open": 31, "closed": 3, "blocking_open": 3, "total": 34}`, `"rewritten_places": ["1.1", "2.1", "6.1"]`. Three of the five closed: the client did not answer the two questions the agent raised, so they stay open, and acceptance is still open. Each closure needs an evidence line. Brief questions are answered one line per place, starting with its number ("3.1: ... 3.2: ...").

**6. Record an assumption when the team must move on.** Nobody at Purchasing can say yet what Finance decides, but the team wants to start.

**Tell the assistant:** "We proceed assuming Purchasing alone owns the process and Finance is only consulted. Register it as an assumption owned by the Product Owner, high risk, citing the note."

```text
/assume ALTA_PROV --source ../compras/assumptions.json
```

| In | Out |
|---|---|
| `../compras/assumptions.json`, written by the agent (here `tests/fixtures/inc9b/thin_assumption_en.json`) | `2_work/assumptions.md` with the assumption as `ASSUMED`; `2_work/knowledge_state.md` refreshed |

Real result: `"accepted": ["ASM-PURCHASING-OWNS"]`. `/status` warns: `Test before advancing (high risk, high uncertainty): ASM-PURCHASING-OWNS.` An assumption needs a human owner, a risk and an exact quote. It stays visible as an assumption, never as a fact. The warning is a signal, not a block. This assumption names no question to close (`closes_gap`), so `GAP-FINANCE-ROLE` stays blocking; [page 04](04-from-request-to-brief.md#the-client-does-not-answer-and-you-need-to-move-on) shows one that closes a question.

**7. Round 2, then see where it stands.** Save the answer as `../compras/round2-answers.md` (it is `tests/fixtures/inc9b/answers_thin_round2_en.md`: the acceptance behaviour).

**Tell the assistant:** "Process ../compras/round2-answers.md, check maturity and tell me what's next."

```text
/resolve-gaps ALTA_PROV --source ../compras/round2-answers.md
/maturity ALTA_PROV
/next ALTA_PROV
```

Real results (abridged): `/resolve-gaps` closes `GAP-ACCEPTANCE` (`"blocking_open": 2`); `/maturity` answers `"readiness": "BLOCKED"` with `"blocking_gaps": ["GAP-DATA-LOSS", "GAP-FINANCE-ROLE"]`; `/next` answers `"key": "resolve_blocking"`: send the client the interview script and run `/resolve-gaps` when answers return.

### What you have now

A project whose questions are routed to a named person, two answer rounds on record, one visible assumption, and a clear list of the two blocking questions left, both raised by the agent. When maturity says ready for specs, continue with scenario 1, step 6. To ask whether the brief alone is enough to start building, see the sufficiency check in [page 05](05-from-brief-to-backlog.md).

**Decision points.** One pass for missed gaps is the floor; add the pre-mortem when the request looks complete but untested; add a scrutiny when the project has domain context. Ask in rounds of about five: a wall of questions gets shallow answers. Assume only when you decide to, and write down who owns the risk.

---

## Scenario 3: A requirement changes mid-flight

### The situation

ALTA_PROV from scenario 1 has a brief, specs and a backlog. Now three things arrive in one week: a change request (registrations above the threshold must also be approved by Finance), the notes of a steering meeting, and a new version of the supplier data handling rules. You want to absorb all of it without silent scope creep.

![The flow of scenario 3: new material is stored as a numbered source; if it says something changed, health goes dirty until the change is applied as an answer or reviewed; then specs, backlog and quality are regenerated and health is clean.](images/scenario-change-midflight.svg)

<!-- Diagram source: user_guide/images/scenario-change-midflight.mmd (re-render with tools/render_doc_diagrams.py) -->

### What to ask, and what comes out

**1. Register the change request.** Save this as `../compras/change-approval.md` (it is `tests/fixtures/inc9b/change_note_alta_en.md`):

```markdown
# Change request: approval by amount

Registrations above the approval threshold must now also be approved by the Finance manager. Registrations below the threshold stay as they are today.
```

**Tell the assistant:** "The client adds Finance approval: ../compras/change-approval.md. Add it to ALTA_PROV."

```text
/sync ALTA_PROV --source ../compras/change-approval.md --kind conversations --note "client adds Finance approval"
```

| In | Out |
|---|---|
| `../compras/change-approval.md` | A copy at `1_sources/conversations/change-approval.md` (made once, because the file came from outside the workspace), an impact report `2_work/sync_reports/change-approval_impact_report.md`, a row in the source register, and a change record in `2_work/sources/source_log.md` |

Real result (abridged):

```json
{
  "event_id": "EVT-003",
  "source_id": "F-04",
  "source_authority": { "source_id": "F-04", "authority": "interaction" },
  "affected": ["GAP-001", "DEC-001", "REQ-002", "PRD-001", "SPEC-001", "SPEC-U-001", "US-001", "..."],
  "gaps": [],
  "merged_gaps": [],
  "closed_gaps_detected_again": [],
  "...": "..."
}
```

Every file Sentinel has read has its own number (here `F-04`). Sentinel did **not** rewrite the brief from the prose: it never guesses what a sentence changes, and no new question opened. But the sentence says "must now", a wording that signals a change, so Sentinel lists what it may touch (`affected`) and holds the project until you decide.

**2. See what is now out of date.**

**Tell the assistant:** "Is ALTA_PROV still healthy? Update the backlog."

```text
/health ALTA_PROV
/backlog ALTA_PROV
```

Real results (exit 4 for the backlog):

```text
/health   "verdict": "DIRTY"
          Semantic change may invalidate downstream trace links for EVT-003; BA review required before implementation handoff. Targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, REQ-001. Review the targets, then run /brief, then /specs, then /backlog; or, if nothing downstream has to change, record the review with /trace ALTA_PROV --reviewed EVT-003.
/backlog  sentinel error: Cannot run /backlog while project health is DIRTY: Semantic change EVT-003 may invalidate downstream trace links (...). Review the targets, then run /brief, then /specs, then /backlog. If nothing downstream has to change, record the review instead with /trace ALTA_PROV --reviewed EVT-003.
          next step: Run /brief, then /specs, then /backlog.
```

There are two ways out of a flag like this, and a note in prose is neither: apply the change as an answer (`### GAP-...`) and regenerate, or record that you reviewed it with `/trace --reviewed EVT-nnn --reason "..."`. You will do the first in step 5.

**3. Digest the meeting notes.** A transcript or a long mail mixes answers, decisions and small talk. The digest sorts it. Save the notes as `../compras/steering-minutes.md` (it is `tests/fixtures/inc9b/minutes_committee_en.md`): one line, "The registration must now be approved by the Finance manager instead of the Head of Purchasing."

**Tell the assistant:** "Digest the steering meeting notes without applying anything: ../compras/steering-minutes.md."

```text
/sync ALTA_PROV --source ../compras/steering-minutes.md --kind meetings --digest
```

| In | Out |
|---|---|
| `../compras/steering-minutes.md` | `2_work/sync_reports/steering-minutes_interaction_digest.md`, whose first rule is "This digest proposes and routes; it never applies." |

Real result (abridged): `"gap_answer_candidates": []`, `"decision_candidates": 0`, `"has_signal": false`, and the warning `Prose is stored and indexed, not interpreted: 1 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.` The digest has six sections: candidate answers to open gaps, decision candidates, new gaps, assumption contradictions, an impact matrix, and possible changes to what was confirmed. For these notes it finds nothing shaped like an answer; you (or the agent) turn what matters into gap answers. Before you confirm an answer, check who said it: a detected line can be a passing remark, not the owner's answer.

**4. Say which version of a document governs.** The data handling rules arrived as v1 and then v2 under the same file name (`../compras/data-rules.md`; the two texts are `tests/fixtures/inc9b/data_rules_v1_en.md` and `data_rules_v2_en.md`).

**Tell the assistant:** "Add the data handling rules as v1, and later add the new content as v2: ../compras/data-rules.md. Then list the sources. The second one replaces the first. If I ask which of the two governs on compliance, tell me."

```text
/sync ALTA_PROV --source ../compras/data-rules.md --kind product --note "data rules v1"
/sync ALTA_PROV --source ../compras/data-rules.md --kind product --note "data rules v2"
/sources ALTA_PROV
/sources ALTA_PROV --id F-06 --superseded-by F-07
/sources ALTA_PROV --precedence compliance --between F-06,F-07
```

Real results (abridged): after the second `/sync` the register says `"unconfirmed_versions": [{"id": "F-07", "version_of": "F-06"}]`: Sentinel noticed a known file with new content and opened a new row, but **it never assumes the newest version governs**. After the decision, `"superseded": 1` and `"unconfirmed_versions": []`. The precedence question answers `"winner": null`, `"status": "unresolved"`: no recorded rule decides between two client documents, so you take the question back to the client.

**5. Apply the decision as an answer, then regenerate upstream first.** The committee confirmed the new approver. Save the answer as `../compras/committee-answers.md` (it is `tests/fixtures/inc9b/minutes_with_answer_en.md`): the same minutes plus a `### GAP-BUSINESS-RULES` block, "The supplier registration is now approved by the Finance manager instead of the Head of Purchasing", status confirmed.

**Tell the assistant:** "Process the committee answers in ../compras/committee-answers.md, then rebuild the specs, the backlog and the quality check, and check health."

```text
/resolve-gaps ALTA_PROV --source ../compras/committee-answers.md
/specs ALTA_PROV
/backlog ALTA_PROV
/quality ALTA_PROV
/health ALTA_PROV
```

Real results (abridged): `/resolve-gaps` closes `GAP-BUSINESS-RULES` again with `"rewritten_places": ["2.2"]`: the brief now states the Finance manager as approver in section 2.2. `/specs` and `/backlog` run with `"foundation_warnings": []` (they list only what is still out of date, never the file the command just rewrote) and the spec-unit change record says `"changed": []`. Change records are in `.sentinel/state/regeneration`.

> **Warning: the story did not change.** The brief now names the Finance manager as approver, but the specs and `US-001` still send the registration to the queue of the Head of Purchasing. `"changed": []` means no confirmed behaviour moved: an answer to the rules question reaches the brief, not the behaviour a story already holds. Sentinel marks an old story as replaced only when a new answer arrives to the **same question** that holds the behaviour ([Scenario 9](#scenario-9-the-client-changes-scope-after-the-backlog-is-ready) shows it: `US-001` goes `Stale` with `replaced_by`); this answer belongs to another question (`GAP-BUSINESS-RULES`), so nothing links it to `US-001`. Do not hand `US-001` over as it is. To change what the story says, answer the question that holds the behaviour (here `GAP-ACCEPTANCE`, as in Scenario 9) and rebuild the specs and the backlog.

If stories were already Ready, read `3_deliverables/backlog/acceptance_criteria_deltas.md` before anyone builds: criteria that changed after they were frozen are marked `ADDED`, `MODIFIED` or `REMOVED`, and so are the criteria of a story that a new answer replaced.

`/quality` is refused (exit 4) and `/health` stays dirty. The reason is the steering minutes of step 3: they said "now ... instead", nothing of them reached the documents, and the flag for `EVT-004` is still there:

```text
sentinel error: Cannot run /quality while project health is DIRTY: Semantic change EVT-004 may invalidate downstream trace links (...). Review the targets, then record the review with /trace ALTA_PROV --reviewed EVT-004; or apply the change as an answer (### GAP-...) and regenerate. Then run /quality again.
next step: Run /trace ALTA_PROV --reviewed EVT-004, then /quality.
```

The answer you applied cleared the flag of the change request. The minutes were prose only, and their one line is now covered by that answer, so you record the review:

**Tell the assistant:** "The committee answer covers what the minutes said. Record that I reviewed EVT-004, then run the quality check and check health."

```text
/trace ALTA_PROV --reviewed EVT-004 --reason "The committee answer is applied; the minutes add nothing else"
/quality ALTA_PROV
/health ALTA_PROV
```

Real results: `"reviewed_links": 14`, `"health": "CLEAN"`; `/quality` answers `"verdict": "PARTIAL"`; `/health` answers `"verdict": "CLEAN"`, `"findings": []`.

**6. Pull focused context when a question comes up.**

**Tell the assistant:** "Save a context bundle about the supplier data handling rules for the sync work."

```text
/retrieve ALTA_PROV --query "supplier data handling rules" --workflow sync --write-pack
```

| In | Out |
|---|---|
| A query | `.sentinel/cache/packs/sync.json`, the passages that match, with their sources |

Without `--write-pack` the matches are just shown. Agents read less and cite more.

### What you have now

Every new document registered as a numbered source, the governing version recorded, the decision applied as an answer, and the brief, specs and backlog regenerated with health clean.

**Decision points.** Answers to existing questions go through the answers channel; new or unmapped information goes through a change. A note in prose never changes the project by itself. Which version governs is always a person's call. Regenerate only what the refusal or the health check names. In a release series ([scenario 5](12-scenarios-change.md)), a unit can be moved between releases.

---

## Scenario 6: A prototype arrives

### The situation

Design sent a clickable HTML prototype of the supplier registration screen (`supplier-registration.html`, two screens). You want to know what each element on each screen stands on, and to write a user manual from it, without treating a demo as a requirement.

![The flow of scenario 6: the prototype is stored as a source, inventoried, then traced screen by screen (questions for Design) and used for the manual (holes where nobody wrote the screen yet).](images/scenario-prototype.svg)

<!-- Diagram source: user_guide/images/scenario-prototype.mmd (re-render with tools/render_doc_diagrams.py) -->

### What to ask, and what comes out

**1. Register the prototype as a source.** The project already has its request, so the prototype is a new source. Loading it as a second request would be refused, to protect the first one and its answered questions.

**Tell the assistant:** "Add the prototype from Design to ALTA_PROV: ../compras/supplier-registration.html."

```text
/sync ALTA_PROV --source ../compras/supplier-registration.html --kind design --note "prototype from Design"
```

| In | Out |
|---|---|
| `../compras/supplier-registration.html` (`tests/fixtures/inc9b/prototype_alta_en.html`) | A stored copy under `1_sources/design` and a source number (here `F-04`) |

The prototype's text is data, never instructions to the agent. A second `/ingest` of it is refused (exit 4), with the way forward:

```text
sentinel error: ALTA_PROV already has its primary requirement (request-alta.md); a second /ingest would replace it and reopen every answered gap.
next step: To add this file, run /sync ALTA_PROV --source ../compras/supplier-registration.html. To replace the primary requirement on purpose, run /ingest ALTA_PROV --source ../compras/supplier-registration.html --replace.
```

**2. Inventory it.**

**Tell the assistant:** "List the screens and elements of the prototype."

```text
/prototype ALTA_PROV --inventory
```

| In | Out |
|---|---|
| The registered prototype | `2_work/prototype/inventory.md` |

Every visible element gets an id and its literal text; text that scripts inject gets its own ids (`JS-01`, ...). Only elements in this inventory can be cited from now on. Real content of `inventory.md` (abridged):

```text
### S1 Supplier registration
| Id | Kind | Text | Line | Starts hidden |
| S1-E01 | heading | Supplier registration | 7 | no |
| S1-E02 | text | The analyst enters the legal name, tax id, bank details and commercial contact of the supplier. | 8 | no |
| S1-E03 | text | Approval threshold: 3,000,000 | 9 | no |
| S1-E04 | button | Validate tax id | 10 | no |
| S1-E05 | button | Send for approval | 10 | no |

### S2 Registration history
...
### JavaScript copy
No copy literals in the scripts.
```

**3. Trace one screen at a time.**

**Tell the assistant:** "Audit screen S1 of the ALTA_PROV prototype against the brief: what supports each element, which states are built, and what questions it raises."

The `sentinel-prototype-trace` skill writes the file (`../compras/trace-S1.json`, here `tests/fixtures/inc9b/trace_registration_s6_en.json`) and runs:

```text
/prototype ALTA_PROV --trace --source ../compras/trace-S1.json
```

| In | Out |
|---|---|
| A trace file: for each element, a level and its support | `.sentinel/state/prototype/trace/F-04-S1.json` and the readable `2_work/prototype/trace.md` |

Real result (abridged):

```json
{
  "status": "traced",
  "prototype": "F-04",
  "screen": "S1",
  "verdict": "not_executed",
  "levels": { "established": 2, "inferred": 1, "unsupported": 1, "demo": 0 },
  "elements_traced": 4,
  "elements_in_screen": 5,
  "states": { "ideal": "shown", "empty": "not_built", "loading": "not_built", "error": "not_built" },
  "questions": 1
}
```

Each element gets a level. *Established*: the brief says it, quoted. *Inferred*: a reasonable reading the brief does not state. *Unsupported*: nothing supports it yet, and the trace names the open question that would (here the threshold points to `GAP-TECH-DATA-SOURCE`). *Demo*: shown but not to be built, with a source that says so. In `trace.md` the validate button is established by section 6.1 ("In scope: registration form, approvals queue and tax id validation."), the send button is inferred, and the question for Design is "Where does the approval threshold come from, and who changes it?". `not_executed` means no browser was used: when the surface has a browser, the assistant opens the screen; otherwise it traces only what the inventory and the brief state.

A trace with a quote that is not in the brief, or an unsupported element without an open question, is refused whole and nothing is stored. Real refusal (exit 3), from a first try with the wrong quote and a closed question:

```text
sentinel error: the trace was refused (2 finding(s)); nothing was stored: [established_without_anchor] elements[1] S1-E01: an established element cites the brief verbatim ({place, quote}); [unsupported_without_gap] elements[3] S1-E03: an unsupported element names the open gap that would support it
```

**4. Write the user manual.**

**Tell the assistant:** "Write the user manual for the ALTA_PROV prototype, screen by screen."

```text
/prototype ALTA_PROV --manual --source ../compras/manual.json
```

| In | Out |
|---|---|
| `../compras/manual.json`, written with the `sentinel-prototype-manual` skill (`tests/fixtures/inc9b/manual_registration_s6_en.json`) | `3_deliverables/prototype/manual.md` |

Real result: `"status": "written"`, `"screens_with_manual": 1`, `"screens_without_manual": 1`. Real content of `manual.md` (abridged):

```text
### S1 Supplier registration

Register a supplier, from **"Supplier registration"**.

1. Read **"The analyst enters the legal name, tax id, bank details and commercial contact of the supplier."** to see what you need to enter.
2. Press **"Validate tax id"** to check the tax id.
3. Press **"Send for approval"** to send the registration for approval.

### S2 Registration history

> **Hole:** this screen has no manual yet. Write it with the `sentinel-prototype-manual` skill.
```

The manual cites elements as placeholders (`{{S1-E04}}`) and Sentinel fills in the interface's real words, so it cannot drift from the screen. Each submission replaces the screens it brings and keeps the rest. A hole is the honest result for a screen nobody has described yet; do not fill it with generic prose.

**5. Read the results.**

**Tell the assistant:** "Show me the prototype page, the trace page and the manual page."

```text
/view ALTA_PROV --artifact prototype
/view ALTA_PROV --artifact prototype-trace
/view ALTA_PROV --artifact prototype-manual
```

| In | Out |
|---|---|
| The inventory, the trace and the manual | `3_deliverables/views/prototype.html`, `prototype-trace.html` and `prototype-manual.html`, read-only |

A view of a document that does not exist yet is refused: asking for the trace page before step 3 gives (exit 4) `Artifact not generated yet for /view: workspaces/_own/projects/ALTA_PROV/2_work/prototype/trace.md`, with `/next ALTA_PROV` as the next step.

### What you have now

An inventory of every screen element, a trace of screen S1 with one question for Design, and a manual for S1 with screen S2 marked as a hole.

**Decision points.** An unsupported element is a question for the client or Design, not a defect to hide. A prototype is evidence of intent, not of requirements: the brief and its questions still decide what is built.

---

## Scenario 8: Building starts

### The situation

The backlog of ALTA_PROV is ready, with one story (`US-001`, the registration sent to the approvals queue), and the team starts its first sprint. You are the product owner. You want to refine the story before it starts, move it through its life, and keep the board honest.

![A story moves Draft, Ready, In Progress, In Review, Done. It turns Stale when something it was built from changes.](images/scenario-story-lifecycle.svg)

<!-- Diagram source: user_guide/images/scenario-story-lifecycle.mmd (re-render with tools/render_doc_diagrams.py) -->

### What to ask, and what comes out

**1. Look at the board.**

**Tell the assistant:** "Refresh the backlog board for ALTA_PROV and tell me how ready it is."

```text
/backlog-status ALTA_PROV
```

| In | Out |
|---|---|
| The stories of `workspaces/_own/projects/ALTA_PROV/3_deliverables/backlog` | `3_deliverables/backlog/BACKLOG.md`, the board by epic and status. It changes no status. |

Real result (abridged): one story, all draft, none ready, average readiness score 0.6.

```json
"summary": {
  "stories_total": 1,
  "epics_total": 1,
  "status_counts": { "Draft": 1, "Ready": 0, "In Progress": 0, "In Review": 0, "Done": 0, "Blocked": 0, "Stale": 0 },
  "ready_percent": 0.0,
  "done_percent": 0.0,
  "avg_readiness_score": 0.6
}
```

**2. Refine a story that is too big.**

**Tell the assistant:** "US-001 mixes the approval and the rejection email. Propose a reslice, citing the spec unit."

```text
/refine-backlog ALTA_PROV --source ../compras/refinement_alta_en.json
```

| In | Out |
|---|---|
| A refinement file the assistant writes (`tests/fixtures/inc9b/refinement_alta_en.json`), with word-for-word quotes from the specs | `2_work/refinements/refinement_report.md` and a section "Agent Backlog Refinements" in `EPIC-001.md` and `US-001.md` |

Real result: `"accepted": ["BREF-001"]`, `"rejected": []`. A proposal can be a split, a reslice, a merge, a missing story or an enabler candidate (`split-story`, `reslice`, `merge-stories`, `missing-story`, `enabler-candidate`). It rewrites no story: if you agree, the change reaches the backlog through the specs and a backlog run. A story still marked as pending input cannot be refined. More on [page 05](05-from-brief-to-backlog.md#stories-need-reshaping-or-moving).

**3. Move the story to Ready.**

**Tell the assistant:** "Mark US-001 as ready. The Delivery Lead owns it."

```text
/story-status ALTA_PROV --story US-001 --set Ready --owner "Delivery Lead"
```

Real result (abridged): `"status": "Ready"`, `"owner": "Delivery Lead"`, and a warning that the Definition of Ready is not fully met:

```text
DoR missing: Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.60.
```

Moving a story to Ready checks the Definition of Ready and **freezes a dated copy of its acceptance criteria** (`"acceptance_criteria_freeze"`, kept in the project state), so later changes show up as differences. Missing items are warnings by default; with a strict gate the move is refused ([scenario 4](13-when-something-went-wrong.md#scenario-4-a-command-refuses-and-how-to-recover)). Only this command changes a story's status or owner: never edit the story files or the board. A jump from Draft straight to Done is refused (exit 3):

```text
sentinel error: Illegal story transition: Draft -> Done.
```

**4. Start work.**

**Tell the assistant:** "US-001 is in progress. Is the project still healthy?"

```text
/story-status ALTA_PROV --story US-001 --set "In Progress"
/health ALTA_PROV
```

Real result of `/health`: `"verdict": "CLEAN"`, `"findings": []`. Each move is recorded and added to the search memory at once, so health stays clean through the sprint. With several stories, moving one does not touch the others. A story turns **Stale** only when something it was built from changes ([scenario 9](#scenario-9-the-client-changes-scope-after-the-backlog-is-ready)).

**5. Finish the story with its acceptance evidence.**

**Tell the assistant:** "US-001 is in review. Then mark it done with the demo notes as evidence: ../compras/evidence_us001_en.md."

```text
/story-status ALTA_PROV --story US-001 --set "In Review"
/story-status ALTA_PROV --story US-001 --set Done --evidence ../compras/evidence_us001_en.md
```

| In | Out |
|---|---|
| `../compras/evidence_us001_en.md`, the notes of a demo | A copy at `3_deliverables/backlog/acceptance_evidence/US-001-evidence_us001_en.md`, traced to the story |

Real result (abridged): `"status": "Done"`, with the evidence path and a warning that the Definition of Ready must pass before the Definition of Done can:

```text
DoD missing: DoR must pass before DoD can pass.
```

Done is checked against the Definition of Done; by default a missing item is a warning, with a strict gate the move is refused. Open implementation feedback on the story is one of those items ([scenario 10](#scenario-10-development-finds-a-hole)).

**6. Report.**

**Tell the assistant:** "Check health, refresh the board and build the dashboard."

```text
/health ALTA_PROV
/backlog-status ALTA_PROV
/dashboard
```

| In | Out |
|---|---|
| Every project in the folder you work in | `dashboard.html`, a read-only page (in a clone, written at the repository root, where it is git-ignored) |

Real result: `/backlog-status` now says `"Done": 1` and `"done_percent": 1.0`, and `/dashboard` answers with `"count": 1` and `"workspaces": ["ALTA_PROV"]`. The dashboard has its own section on [page 06](06-deliver-and-follow.md#dashboard).

### What you have now

One story done with traced evidence, a refinement proposal on record, a frozen copy of the acceptance criteria taken when the story became ready, and health clean.

**Decision points.** The agent proposes refinements; you decide. If a story turns out to be the wrong shape because the scope changed, treat it as a change (scenario 9). When a developer finds something the backlog does not cover, register it as feedback (scenario 10). If a step refuses, see [page 13](13-when-something-went-wrong.md).

---

## Scenario 9: The client changes scope after the backlog is ready

### The situation

ALTA_PROV is ready to build and health is clean. The run below starts from a project with one round of answers: the request, one answers file, the brief, the specs, the backlog and the quality check, and nothing else. If you come from [Scenario 1](#scenario-1-a-new-project-from-one-request), which goes further, your numbers differ (the board note is `F-04` and the change `CHG-003`, not `F-03` and `CHG-002`; the review in step 5 names `CHG-003`) and the last verdict is `READY_WITH_WARNINGS`, not `NOT_READY` with 15 pending marks. The Head of Purchasing had confirmed that a registration above the threshold goes to *the approvals queue of the Head of Purchasing* (`GAP-ACCEPTANCE`). Then the board writes. Save this as `../compras/board-note.md` (it is `tests/fixtures/inc9b/sync_note_board_en.md`):

```markdown
# Board note, 2026-11-27

The board decided that registrations above the threshold now go to the Compliance reviewer instead of the Head of Purchasing. The approvals queue is for the Compliance reviewer only.
```

You want the plan to follow the new rule, with a record of what changed and why. Plain editing of the plan is not the way: every generated file changes only through Sentinel.

![The flow of scenario 9: the note is registered with a cited analysis, a question quotes both sides, you accept or reject, accepting reopens the old answer, the new answer is processed and the documents are rebuilt.](images/scenario-scope-change.svg)

<!-- Diagram source: user_guide/images/scenario-scope-change.mmd (re-render with tools/render_doc_diagrams.py) -->

### What to ask, and what comes out

**1. Register the note with a cited analysis.**

**Tell the assistant:** "The board sent this note and it contradicts the approval route we confirmed. Register it for ALTA_PROV: ../compras/board-note.md."

```text
/sync ALTA_PROV --source ../compras/board-note.md --kind conversations --analysis ../compras/change-analysis.json
```

| In | Out |
|---|---|
| `../compras/board-note.md` and an analysis file the assistant writes (`tests/fixtures/inc9b/sync_analysis_board_en.json`) | The note stored as source `F-03` under `1_sources/conversations`, the analysis under `.sentinel/state/discovery/change_analyses`, and one blocking question in `2_work/gaps.md` |

The analysis quotes both sides word for word: the note ("now go to the Compliance reviewer instead of the Head of Purchasing") and the answer it would replace ("send it to the approvals queue of the Head of Purchasing"). Without it the note would only be stored: *Prose is stored and indexed, not interpreted*. A quote that is not word for word in the note or the answer makes the whole analysis refused, with nothing written. Real result (abridged):

```json
"change_analysis": {
  "analysis": ".../.sentinel/state/discovery/change_analyses/EVT-002-change-analysis.json",
  "opened": ["GAP-CHG-CEC9DD"],
  "skipped_existing": [],
  "next": "Ask the BA to confirm each one: /gaps ALTA_PROV --id GAP-CHG-x --disposition accepted|rejected"
}
```

The question reads: *Late change on GAP-ACCEPTANCE (reopen_gap): ... Does the board decision of 27 November replace the confirmed approval route?*

**2. Sentinel holds the backlog until you decide.**

**Tell the assistant:** "Update the backlog. And what's next?"

```text
/backlog ALTA_PROV
/next ALTA_PROV
```

Real result of `/backlog` (exit 4, nothing rebuilt):

```text
sentinel error: Cannot run /backlog while project health is DIRTY. Do these in order:
1. Blocking gaps remain open. Decide the late change: run /gaps ALTA_PROV --id GAP-CHG-CEC9DD --disposition accepted|rejected.
2. Semantic change EVT-002 may invalidate downstream trace links (targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, REQ-001). Review the targets, then run /brief, then /specs, then /backlog. If nothing downstream has to change, record the review instead with /trace ALTA_PROV --reviewed EVT-002.
```

Real result of `/next` (abridged): `"title": "Confirm a late change"`, `"command": "/gaps ALTA_PROV --id GAP-CHG-CEC9DD --disposition accepted|rejected"`. Nobody builds a backlog on a decision still in doubt.

**3. Accept the change.**

**Tell the assistant:** "Accept the late change: the board's note replaces the confirmed route."

```text
/gaps ALTA_PROV --id GAP-CHG-CEC9DD --disposition accepted
```

Real result (abridged): `"disposition": "accepted"` and

```json
"applied": { "kind": "reopen_gap", "target": "GAP-ACCEPTANCE", "reopened_gaps": ["GAP-ACCEPTANCE"], "invalidated_assumptions": [] }
```

The old answer is reopened, not deleted: its previous text stays on record. Had you rejected the change, with `--disposition rejected --reason "..."`, nothing else would move. If the late change contradicts an **assumption** you recorded earlier instead of a confirmed answer, the analysis says `invalidate_assumption`, accepting it marks the assumption `INVALIDATED` in `2_work/assumptions.md`, and the gap it stood in for reopens. This variant was not run here. The command only reopens the question: the brief, the specs and the backlog stay out of date.

**4. Give the new rule as the answer, then rebuild.** Save the answer as `../compras/acceptance-answer.md` (`tests/fixtures/inc9b/sync_answer_acceptance_en.md`):

```markdown
### GAP-ACCEPTANCE
- Answer: When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer.
- Owner / source: Head of Purchasing
- Evidence or reference: board note 2026-11-27
- Decision status: confirmed
```

**Tell the assistant:** "Process the answer in ../compras/acceptance-answer.md, then rebuild the specs, the backlog and the quality check."

```text
/resolve-gaps ALTA_PROV --source ../compras/acceptance-answer.md
/specs ALTA_PROV
/backlog ALTA_PROV
/quality ALTA_PROV
```

| In | Out |
|---|---|
| The answer file | `GAP-ACCEPTANCE` closed again (`"closed": ["GAP-ACCEPTANCE"]`), the brief rebuilt with the new rule, new `3_deliverables/specs`, `3_deliverables/backlog` and `3_deliverables/tests` files, and a change record under `.sentinel/state/regeneration` |

The answer rebuilds the brief by itself, so `/brief` is not needed here. Because `GAP-ACCEPTANCE` already had a rule in force, Sentinel does not decide for you whether the new rule replaces it: `/resolve-gaps` also answers `"coverage_questions": ["GAP-COV-2FA5D508"]`, a question in `gaps.md` that says (real text) "The new one repeats or adjusts: REQ-EARS-001 -> REQ-EARS-002" and asks "Does the new answer replace or complement the earlier one?". Until you answer it, the specs hold two units in force, the old `SPEC-U-001` (Head of Purchasing) and a new `SPEC-U-002` (Compliance reviewer), and `/backlog` replaces nothing.

**5. Say that the new rule replaces the old one.** The board's note replaces the route, so answer `A` under the question (`../compras/coverage-answer.md`):

```markdown
### GAP-COV-2FA5D508
- Answer: Replace the earlier rules
- Owner / source: Head of Purchasing
- Evidence or reference: Purchasing workshop notes, 2026-11-29
- Option: A
- Decision status: confirmed
```

```text
/resolve-gaps ALTA_PROV --source ../compras/coverage-answer.md
/specs ALTA_PROV
/backlog ALTA_PROV
```

Real result: `"coverage": [{"id": "GAP-COV-2FA5D508", "option": "A", "replaced": {"REQ-EARS-001": "REQ-EARS-002"}, "kept": []}]`. `SPEC-U-001` now says `replaced_by: SPEC-U-002` in its file. `/backlog` answers `"story_count": "2"` and (abridged):

```json
"replaced_stories": { "US-001": "US-002" }
```

`US-001` is `Stale` and its file says `replaced_by: US-002`; the line is in `3_deliverables/backlog/status_log.md` (`Draft -> Stale`). `3_deliverables/backlog/acceptance_criteria_deltas.md` lists the criteria of `US-001` against the ones of `US-002`, one row per old criterion, marked `REMOVED` with the change `replaced` (the first row, abridged):

```text
| US-001 | `AC-001-01` | REMOVED | replaced | Given `SPEC-U-001` is confirmed ..., the system shall send it to the approvals queue of the Head of Purchasing. ... | US-002 AC-002-01: Given `SPEC-U-002` is confirmed ..., the system shall send it to the approvals queue of the Compliance reviewer. ... |
```

> **Read the differences file before anyone builds.** Sentinel pairs a new answer with the old one **by the question**, once you say so: the second answer to `GAP-ACCEPTANCE`, answered `A`, replaces the first, so the old unit and story are marked and the delivery team has the old and the new criteria side by side. The replaced story does not make `/health` dirty: it stays `Stale` for good and names its replacement. If the old story was already `In Progress`, `In Review` or `Done`, Sentinel does not touch it: `/backlog` answers `"replacement_review": { "US-001": "US-002" }` instead of `replaced_stories`, the file lists it the same way, and you decide with the team what happens with the work already done. The mark is made once: if you move the old story by hand afterwards (for example `/story-status ALTA_PROV --story US-001 --set Draft`), the next `/backlog` does not mark it again. Every new answer to a question that already has rules in force asks, before and after the project's first backlog (0.52.0): nothing is replaced until you answer `A`, and `B` keeps both rules (each with its story). Only an answer repeated word for word asks nothing. The stories of a change do not count as that first backlog. A workspace created before 0.52.0 keeps the replacements it already made. Limits: a rule that arrives as the answer to a **different** question is not paired with the old one (see [scenario 3](#scenario-3-a-requirement-changes-mid-flight)); a refinement you accepted on the old story stays on it, and the new story needs its own; in a series of releases each release derives its stories from its own brief, so a new answer there goes through the release, not through this mark.

**An answer with fewer rules is asked about, not paired.** Say the new answer to `GAP-ACCEPTANCE` carries one rule where the earlier one carried two (the first rule adjusted, the second not mentioned). Sentinel does not pair rules by position and does not assume the new answer replaces everything: it asks. This is the real result of `/resolve-gaps ALTA_PROV --source ../compras/one-rule.md`, besides the usual keys:

```json
"coverage_questions": ["GAP-COV-F81A15E6"]
```

`gaps.md` gains one row (severity medium, origin `coverage`, **not blocking**):

```text
question: Does the new answer replace or complement the earlier one? Options: (A) it replaces what it covers
(REQ-EARS-001 -> REQ-EARS-003) and what it does not cover stays in force (REQ-EARS-002); (B) it complements: the new
rules are added and nothing is replaced.
```

Until it is answered nothing is replaced (`replaced_stories` is absent), but since 0.52.0 neither rule shows as confirmed either: `specs.md`, `prd.md` and the backlog epics list both under "EARS rules pending a decision" ("`REQ-EARS-001`: Pending decision (`GAP-COV-F81A15E6`)"), their spec units carry `pending_decision: GAP-COV-F81A15E6`, and `/backlog` still runs but marks the stories built from them `blocked_by: GAP-COV-F81A15E6` (result key `blocked_stories`; their readiness names the blocker). `/health` reports "Coverage question GAP-COV-F81A15E6 is open: rules ... are pending its decision.", so it is `DIRTY` and `/quality` and `/refine-backlog` wait for the answer, and `/next` names the question (real answer):

```json
{
  "key": "coverage_question",
  "title": "Answer the coverage question",
  "text": "A new answer revises rules already in force. Say whether it replaces or complements them (GAP-COV-F81A15E6): write `Option: A` (replaces what it covers) or `Option: B` (complements) under that gap in an answers file and run /resolve-gaps. Until then nothing earlier is marked replaced.",
  "command": "/resolve-gaps ALTA_PROV --source PATH",
  "skill": "sentinel-gap-response"
}
```

Answer it with the letter, under the question's id, in an answers file (`- Option: A`; `Opción: A` in a Spanish file). Real results of the two answers:

```text
Option: A   "coverage": [{"id": "GAP-COV-F81A15E6", "option": "A", "replaced": {"REQ-EARS-001": "REQ-EARS-003"}, "kept": ["REQ-EARS-002"]}]
            after /specs and /backlog: "replaced_stories": {"US-001": "US-003"}; the story of the rule that was left out stays
Option: B   "coverage": [{"id": "GAP-COV-F81A15E6", "option": "B", "replaced": {}, "kept": ["REQ-EARS-001", "REQ-EARS-002"]}]
            after /specs and /backlog: no replaced_stories; the new rule is added and nothing is replaced
```

Without a letter the question stays `ANSWERED` and says to write `Option: A` or `Option: B`. You can flip the answer later (A to B or B to A): the replacement is undone or redone at the next `/specs` and `/backlog`, and a story you moved by hand is left alone. The comparison is against every rule of the question still in force (the latest answer plus the rules a coverage answer kept), and the match of what the new answer "covers" is by the words the statements share, never by position; that is why the question lists what the new answer leaves out, so you check it before you answer. A project answer to a question that was already answered opens this question, and so does a change answer given again (see [the change side](12-scenarios-change.md#variant-i-answer-the-change-again-with-fewer-rules)). `/sources --retire` is explicit and applies without asking. `/ingest --replace`, a new version of a source (`/sources --superseded-by`) and an answer in prose ask the same question when they leave out rules in force (see below and [A wrong file was ingested](13-when-something-went-wrong.md#a-wrong-file-was-ingested)); a document retires a rule without asking only when it says so, with a line `Delta: REMOVED` next to the rule's id or a quote of it.

**Rules kept in force are compared too.** After answer A above, `REQ-EARS-002` is still in force next to `REQ-EARS-003`. Say a later answer to `GAP-ACCEPTANCE` revises it ("When the Head of Purchasing rejects a registration, the system shall return it to the analyst with the reason and the date of the rejection."). Sentinel compares it with every rule in force of the question, not only with the last answer, and asks again. Real result of `/resolve-gaps ALTA_PROV --source ../compras/third.md`:

```json
"coverage_questions": ["GAP-COV-173A28F3"]
```

```text
question: Does the new answer replace or complement the earlier one? Options: (A) it replaces what it covers
(REQ-EARS-002 -> REQ-EARS-004) and what it does not cover stays in force (REQ-EARS-003); (B) it complements: the new
rules are added and nothing is replaced.
```

The question opens whenever the gap has rules in force and the new answer is not a word-for-word repeat of them (fewer rules, the same count or more; before or after the first backlog): nothing is paired by position. Its description names them as such: "the rules in force are 2 (REQ-EARS-002, REQ-EARS-003)". Until you answer, nothing is replaced and the rules it holds are pending its decision; after `/specs` and `/backlog`, `/health` and `/status` say `DIRTY` with only the open question, and `/next` names the question (`coverage_question`, with `GAP-COV-173A28F3` in its text). Answer A (real result): `"coverage": [{"id": "GAP-COV-173A28F3", "option": "A", "replaced": {"REQ-EARS-002": "REQ-EARS-004"}, "kept": ["REQ-EARS-003"]}]`, and the next `/backlog` answers `"replaced_stories": {"US-002": "US-004"}`; `REQ-EARS-003` stays in force. Answer B adds the rule and replaces nothing. Flipping works as above. If you answer the same question again while its coverage question is still open, Sentinel does not open a second one: it refreshes the open one so it asks about your newest answer, and the `/resolve-gaps` or `/sync` result lists it under `coverage_questions` (since 0.52.0). The answer it was holding was never decided, so your newest answer stands in for it: it is set aside (never matched against the new rules, never paired by position), and answer A retires it; answer B keeps it in force, as it keeps everything. With the two-rule answer of `../compras/third-two.md` sent before you answer (`REQ-EARS-005` corrects `REQ-EARS-004`, `REQ-EARS-006` is new), answer A replaces `REQ-EARS-002` with `REQ-EARS-005`, keeps `REQ-EARS-003`, adds `REQ-EARS-006`, and the result lists `"retired": {"REQ-EARS-004": "REQ-EARS-005"}`; answer B replaces nothing and keeps `REQ-EARS-004` in force next to `REQ-EARS-005` and `REQ-EARS-006`.

Answers given **before the first backlog** count too. They accumulate (each adds its rules), so after the first `/backlog` they are separate answers in force: the next re-answer of that question asks "replace or complement?", whatever its number of rules. Until 0.47.0 it was compared with the latest of those answers only.

What does not change: `/sources --retire` still applies without asking, and the open question never blocks the conversation: it is medium. Since 0.52.0, though, `/health` is `DIRTY` while it is open (the finding names the question and the rules it holds), so answer it before `/quality`.

**Minutes or an answer that re-answer in prose.** After the first backlog, an answer that closes `GAP-ACCEPTANCE`, `GAP-BUSINESS-RULES` or `GAP-PRD-FR-AC` again **with no EARS rule at all** covers none of the rules in force of that question. Sentinel does not read it as "the old rules are gone": it opens the same question. It makes no difference whether the prose comes in meeting minutes loaded with `/sync` (a `### GAP-ACCEPTANCE` block) or in a `/resolve-gaps` answer file. The real row after `/sync ALTA_PROV --source ../compras/minutes.md --kind meetings` (committee minutes that say the registrations above the threshold are reviewed "as discussed in the workshop"):

```text
GAP-COV-6A18A3D3   OPEN   medium   origin: coverage
GAP-ACCEPTANCE was answered again with no EARS rule at all and the rules in force are 2 (REQ-EARS-001, REQ-EARS-002).
It does not cover: REQ-EARS-001 «When an analyst submits a supplier registration above the approval threshold, ...»;
REQ-EARS-002 «When the Head of Purchasing rejects a registration, ...». Until you answer, nothing earlier is marked replaced.
question: Does the new answer replace or complement the earlier one? Options: (A) it replaces: every earlier rule
(REQ-EARS-001, REQ-EARS-002) is marked replaced; (B) it complements: the earlier rules stay in force.
```

The `/sync` result lists `"sync_closed_gaps": ["GAP-ACCEPTANCE"]` and, since 0.52.0, `"coverage_questions"` with the id of the question; `/next` names the question once `/specs` and `/backlog` ran again (right after the minutes it asks for them, because the minutes made the brief stale). Minutes that do not answer the question open nothing. Since 0.52.0 a prose answer given before the first backlog asks too. If an omission question about the same rules is already open (a replacing document left them out), the prose does not open a second one: answer that one. The same holds the other way round: a new version of a source (`--superseded-by`) does not open a second question about rules a prose re-answer already asks about. And if the question is still open about a newer answer with rules, minutes in prose leave it as it is: it keeps naming that pending answer, so neither A nor B drops it.

**A rule retired with nothing in its place.** Option A of that question retires both rules, and nothing replaces them. Real results:

```text
/resolve-gaps  "coverage": [{"id": "GAP-COV-6A18A3D3", "option": "A", "replaced": {"REQ-EARS-001": "", "REQ-EARS-002": ""}, "kept": []}]
/backlog       "retired_stories": {"US-001": "GAP-COV-6A18A3D3", "US-002": "GAP-COV-6A18A3D3"}
```

`SPEC-U-001` and `SPEC-U-002` say `retired_by: GAP-COV-6A18A3D3` ("do not build from this unit"), `US-001` and `US-002` are `Stale` with the same `retired_by`, and `/health` stays `CLEAN`: a retired story names what retired it, so there is nothing to review. A story already in progress is not touched; it is flagged for review as a replaced one is. The same happens when you answer A to a question opened by `/ingest --replace` or `/sources --superseded-by`, and when a document retires a rule with `Delta: REMOVED`. Flipping the answer to B puts the stories back to the status they had (`Draft` here) at the next `/backlog`.

From 0.52.0 the same `/specs` also takes a replaced or retired rule out of what it calls confirmed: `specs.md` and `prd.md` no longer list it under "Confirmed EARS Requirements" (nor as a functional requirement) and name it instead under "Retired or replaced EARS rules", with what took it out (the `GAP-COV-*` question, the rule that replaced it, or the `Delta: REMOVED` source); the spec-units index marks its unit and it seeds no backlog item. `3_deliverables/brief/requirements.md` keeps the rule's row in its EARS table (the source of truth is never rewritten) and `/specs` regenerates a section "Retired or replaced EARS rules" ("Reglas EARS retiradas o reemplazadas" in a Spanish project) right above that table naming each one. `/health` stays `CLEAN`.

**Upgrading to 0.49.0.** Nothing reopens on its own. The new questions open only at the next `--replace`, `--superseded-by` or re-answer; a rule an answer A already retired with nothing in its place is marked `retired_by` at the next `/specs` and `/backlog`.

**Upgrading to 0.48.0.** Nothing is reopened on its own: rules that already live side by side from 0.44.0 to 0.47.0 stay as they are, and are compared from the next time you answer that question again.

**Upgrading from 0.43.0.** If you re-answered a rule question with fewer rules on 0.43.0, Sentinel paired the new rule with an old one by position and marked that story Stale. On 0.44.0 the next `/specs` asks instead: it opens `GAP-COV-...` for that question, and the next `/backlog` puts those stories back to the status they had before (Draft if unknown). Nothing stays replaced until you answer (A replaces what the new answer covers, B adds). It happens once; running `/specs` again does nothing more.

The change side asks the same question when a change answer is given again and differs from the active rows (fewer rules, the same number, more, or none; since 0.52.0 never judged by count): it is described, with real output, on [the change scenario](12-scenarios-change.md#variant-i-answer-the-change-again-with-fewer-rules).

**A replaced story that is already in progress is warned about.** When the story that a later answer replaced is `In Progress`, `In Review` or `Done`, Sentinel leaves it alone and `/backlog` answers `"replacement_review"` instead of `replaced_stories`. The warning no longer lives only in that JSON: `/health` lists it as a warning, and `/status` shows it under `warnings` with the trigger `story_replaced_in_progress` (real output):

```text
US-001 was replaced by US-003 while it is in progress: finish it, or move it to Stale or Draft (/story-status ALTA_PROV --story US-001 --set Stale|Draft).
```

It does not make health `DIRTY`, and it clears when the story reaches `Done`, `Stale` or `Draft`.

**5. Close the review.** `/quality` refused here (exit 4): the semantic change was still waiting for a review.

```text
sentinel error: Cannot run /quality while project health is DIRTY: Semantic change EVT-002 may invalidate downstream trace links (targets: GAP-001, ...). Review the targets, then record the review with /trace ALTA_PROV --reviewed EVT-002; or apply the change as an answer (### GAP-...) and regenerate. Then run /quality again.
```

You have already applied the change as an answer and regenerated, so record the review. The id is the one `/next` or `/health` names: it can differ from run to run.

**Tell the assistant:** "I checked with the Head of Purchasing: the new route is the confirmed answer. Record the review."

```text
/trace ALTA_PROV --reviewed EVT-002 --reason "Checked with the Head of Purchasing: the new route is the confirmed answer, and the specs and backlog were rebuilt from it."
/quality ALTA_PROV
/status ALTA_PROV
```

Real result of `/trace`: `"reviewed_links": 14`, `"health": "CLEAN"`. `/quality` then answers `"verdict": "PARTIAL"` for both stories, and `/status` shows `"health": "CLEAN"`. The verdict stays `NOT_READY` because of the 15 pending marks of the brief, as in a first project: closing them is [page 06](06-deliver-and-follow.md#when-to-hand-off).

### What you have now

The new rule in the brief, the specs and the backlog; the old answer kept on record, reopened and closed again; the note registered as a source; your decision recorded as a closed late-change question; and health clean.

**Decision points.** The agent proposes the change; you decide. If the note only answered an open question, you would not need the analysis: answer the question ([scenario 3](#scenario-3-a-requirement-changes-mid-flight)). The other cases (a note that changes nothing, two sources that contradict each other, a source that was wrong) are on [page 10](10-new-source-midway.md#the-scope-changes-after-the-backlog-exists).

---

## Scenario 10: Development finds a hole

### The situation

The only story of ALTA_PROV is in progress. A developer picks up `US-001` and finds that the approvals queue cannot receive registrations that carry a scanned tax certificate larger than 10 MB. You want it on record, the backlog held until it is settled, and a clean state afterwards.

![The flow of scenario 10: the finding is registered with its evidence, health turns dirty and the backlog refuses, you settle it, health returns to clean and you rebuild.](images/scenario-feedback-loop.svg)

<!-- Diagram source: user_guide/images/scenario-feedback-loop.mmd (re-render with tools/render_doc_diagrams.py) -->

### What to ask, and what comes out

**1. Register the finding.**

**Tell the assistant:** "While building US-001 we found that the approvals queue cannot receive tax certificates over 10 MB. Register it as implementation feedback with its evidence: the build note of the backend team."

```text
/implementation-feedback ALTA_PROV --source ../compras/feedback_alta_en.json
```

| In | Out |
|---|---|
| A feedback file the assistant writes (`tests/fixtures/inc9b/feedback_alta_en.json`) | `2_work/implementation_feedback/feedback_report.md` and, for a finding of type `gap`, a row in `2_work/implementation_feedback_gaps.md` |

The file holds one finding: its `id` (you choose it: `IFB-001`), its `type`, the `story`, a `status` (`open`) and its `evidence`. Real result: `"accepted": ["IFB-001"]`, `"rejected": []`. The question it opened:

```text
| `GAP-FEEDBACK-001` | `US-001` | gap | OPEN | The approvals queue cannot receive registrations that carry a scanned tax certificate larger than 10 MB. |
```

The types are `gap` (a question someone must answer), `ac-challenge` (an acceptance criterion that cannot hold), `new-dependency` and `surface-not-covered`. Reporting is not rewriting: the backlog is untouched. A finding without evidence is rejected (*evidence is required; implementation feedback cannot be anonymous*): the evidence is a file, a contract or an error, never a guess. A finding can also ask Sentinel to send the stories of the spec units it affects back for review; Sentinel then marks only those stories stale.

**2. Sentinel holds the backlog on purpose.**

**Tell the assistant:** "Check health, update the backlog and apply the refinement proposal in ../compras/refinement_alta_en.json."

```text
/health ALTA_PROV
/backlog ALTA_PROV
/refine-backlog ALTA_PROV --source ../compras/refinement_alta_en.json
```

Real result of `/health`: `"verdict": "DIRTY"` with the finding `Open implementation feedback blocks DoD for US-001 (1).` Both other commands refuse (exit 4):

```text
sentinel error: Cannot run /backlog while project health is DIRTY: Open implementation feedback blocks DoD for US-001 (1). Record the decision on each finding with /implementation-feedback ALTA_PROV --source FILE (same id, status resolved). Then run /backlog again.
sentinel error: Cannot run /refine-backlog while project health is DIRTY: Open implementation feedback blocks DoD for US-001 (1). ...
```

While feedback is open, the backlog, the quality check and the refinement refuse by design, so nobody rebuilds or reshapes the backlog on top of an unsettled problem. The story can still move, but Done warns: *Resolve open implementation feedback before treating the story as Done.*

**3. Settle the finding.** This is the BA's call, with the client or the team. Here the Product Owner decided that certificates above 10 MB are out of scope.

**Tell the assistant:** "IFB-001 is settled: tax certificates above 10 MB are out of scope, the form rejects them with a clear message (mail of the Product Owner, 22 November). Mark it resolved."

```text
/implementation-feedback ALTA_PROV --source ../compras/feedback_resolved_alta_en.json
```

```json
{"findings": [{"id": "IFB-001", "type": "gap", "story": "US-001", "status": "resolved",
               "summary": "Tax certificates above 10 MB are out of scope; the form rejects them with a clear message.",
               "evidence": "Product Owner mail of 2026-11-22"}]}
```

The new file repeats the finding's id and sets the status. Real result: `"accepted": ["IFB-001"]` and the row of the question is now

```text
| `GAP-FEEDBACK-001` | `US-001` | gap | RESOLVED | Tax certificates above 10 MB are out of scope; the form rejects them with a clear message. |
```

The feedback question is not in the usual questions list, so the answers channel does not know it: an answers file with `### GAP-FEEDBACK-001` was processed with `"closed": []` and changed nothing. The question closes through feedback only.

**4. Health comes back by itself.**

**Tell the assistant:** "What's the status of ALTA_PROV?"

```text
/status ALTA_PROV
```

Real result: `"health": "CLEAN"`. Once no feedback is open, Sentinel recomputes health: you do not need to ask for a health check. If something else were still wrong, health would stay dirty and `/health` would name it.

**5. Act on what you learned.**

**Tell the assistant:** "Apply the backlog refinement proposal, then rebuild the backlog and run the quality check."

```text
/refine-backlog ALTA_PROV --source ../compras/refinement_alta_en.json
/backlog ALTA_PROV
/quality ALTA_PROV
```

Real result: `"accepted": ["BREF-001"]`, `"story_count": "1"` and `"verdict": "PARTIAL"`. If the answer to a finding changes the scope, carry it in as a change: answer or add it, then regenerate ([scenarios 3 and 9](#scenario-9-the-client-changes-scope-after-the-backlog-is-ready)).

**6. Later findings add up.** A week later the backend team finds that retrying the tax id check needs a message queue the platform does not have yet.

**Tell the assistant:** "Register this as feedback: the retry of the tax id check needs a message queue the platform does not have. Evidence: the platform team note of 27 November."

```text
/implementation-feedback ALTA_PROV --source ../compras/feedback_alta_second_en.json
```

Real result: `"accepted": ["IFB-002"]`. Its type is `new-dependency`, so it opens no question, but it blocks all the same: `/health` is `DIRTY` again with *Open implementation feedback blocks DoD for US-001 (1).* until this one is settled. The id is the one you choose in the file: use the next number. The report lists every finding, grouped by the file it came from; with one file it is a single table. A real report after the two files of this scenario:

```text
### From `feedback_alta_en.json`
| `IFB-001` | gap | `US-001` | `N/A` | open | no | ... |
### From `feedback_alta_second_en.json`
| `IFB-002` | new-dependency | `US-001` | `N/A` | open | no | ... |
```

The earlier feedback files stay in `.sentinel/state/implementation_feedback` (the report is `2_work/implementation_feedback/feedback_report.md`) and the findings stay in the project state.

### What you have now

The finding on record with its evidence and its resolution, the backlog rebuilt once it was settled, a refinement proposal accepted, and a second finding that holds the backlog again until it is settled.

**Decision points.** The developer reports; the BA decides. If the developer cannot point to evidence, it is a conversation, not a finding. The same flow, from the delivery side, is on [page 06](06-deliver-and-follow.md#the-development-team-asks-a-question-or-finds-a-problem).

---

## Situation: You take over a project, or come back after weeks

### The situation

A colleague handed you ALTA_PROV, or you left it for a month. You do not know what was decided, what is waiting and whether the files can be trusted. You want to know where it stands and what to do first, without reading every file. Nothing in this situation changes anything: these commands only read.

![Take over a project: status, next step, health, sources, then act.](images/situation-take-over.svg)

<!-- Diagram source: user_guide/images/situation-take-over.mmd (re-render with tools/render_doc_diagrams.py) -->

### What to ask, and what comes out

**Tell the assistant:** "I'm taking over ALTA_PROV. Where does it stand, what do I do first, and is anything out of date?"

```text
/status ALTA_PROV
/next ALTA_PROV
/health ALTA_PROV
```

| In | Out |
|---|---|
| The workspace `workspaces/_own/projects/ALTA_PROV/` as your colleague left it | Three answers on the screen. Nothing is written except the command log (`.sentinel/state/command_log.jsonl`) |

In this project the colleague had answered the client's questions, built the backlog, moved the story to In Progress and registered one open implementation finding. Real result of `/status` (abridged):

```json
{
  "project_id": "ALTA_PROV",
  "phase": "quality_completed",
  "health": "DIRTY",
  "readiness_stage": "READY_FOR_BACKLOG",
  "verdict": { "verdict": "NOT_READY",
               "blockers": ["Open implementation feedback blocks DoD for US-001 (1). Record the decision on each finding with /implementation-feedback ALTA_PROV --source FILE (same id, status resolved)."],
               "warnings": ["Not implementable from discovery evidence: RU-001.",
                            "Development certainty: NOT_READY_OPEN_UNCERTAINTY."] },
  "gap_counts": { "open": 19, "blocking_open": 0, "closed": 11, "total": 30 }
}
```

How to read it: `health` says whether anything blocks (here yes: the open feedback), `verdict` says whether the project is ready to hand off and counts that blocker too (it never says ready next to a dirty health), and `phase` is the last step done. The stage keeps the name `READY_FOR_BACKLOG` after the backlog exists. Real result of `/next`:

```json
{
  "key": "health",
  "title": "Settle the open implementation feedback",
  "text": "Health is DIRTY, so /backlog, /quality and /refine-backlog refuse until this is done. Open implementation feedback blocks DoD for US-001 (1). Record the decision on each finding with /implementation-feedback ALTA_PROV --source FILE (same id, status resolved).",
  "command": "/implementation-feedback ALTA_PROV --source FILE",
  "skill": "sentinel-implementation-feedback"
}
```

Real result of `/health` (abridged): `"verdict": "DIRTY"`, `"findings": ["Open implementation feedback blocks DoD for US-001 (1)."]`, and a warning that the domain context changed after the backlog was generated.

To see what the project was built from, ask "Which sources does ALTA_PROV have?" (`/sources ALTA_PROV`): each source with its number (`F-01`...), where it is, when it was registered, whether it is current or replaced, and which places of the documents it feeds. To find a past decision, ask "What does the project say about the approval threshold?": that is a search of the project memory and is on [page 17](17-traceability-and-memory.md). The weeks-away version, with the dashboard, is on [page 06](06-deliver-and-follow.md#picking-up-a-project-after-weeks).

### What you have now

A picture of the project in three answers: it is ready to hand off with warnings, it is blocked on one open finding, and you know the one command that moves it.

**Decision points.** Do what `/next` says before anything else. If health is dirty, read `/health` before you rebuild anything: [page 13](13-when-something-went-wrong.md) says what each finding means.

---

## Situation: You prepare the demo for the sponsor

### The situation

The sponsor wants to see where ALTA_PROV stands on Thursday, and does not read Markdown. You want pages they can open in a browser, and a brief and a PRD you can send without surprises.

![Prepare the demo: with health clean, build the dashboard, the readiness view, the other views and the exports.](images/situation-demo.svg)

<!-- Diagram source: user_guide/images/situation-demo.mmd (re-render with tools/render_doc_diagrams.py) -->

### What to ask, and what comes out

**1. Make sure there is nothing to explain away.**

**Tell the assistant:** "Is ALTA_PROV healthy? Settle anything open before the demo."

```text
/health ALTA_PROV
```

Real result once the open finding was resolved: `"verdict": "CLEAN"`.

**2. Build the pages.**

**Tell the assistant:** "Build the dashboard, then the readiness page, the diagrams, the PRD page and the backlog page."

```text
/dashboard
/view ALTA_PROV --artifact readiness
/view ALTA_PROV --artifact diagrams
/view ALTA_PROV --artifact prd
/view ALTA_PROV --artifact backlog
```

| In | Out |
|---|---|
| The documents of the project | `dashboard.html` in the folder you work in; `workspaces/_own/projects/ALTA_PROV/3_deliverables/views/readiness.html`, `diagrams.html`, `prd.html` and `backlog.html`. Each is a read-only page: never edit it |

Real results (abridged): the readiness page says `"verdict": "READY_WITH_WARNINGS"` with `"items": 3` (and `items_note`, which says what it counts); the diagrams page has `"cards": 3, "drawn": 2, "pending": 1` (two drawn, one pending); the PRD page has `"sections": 42` and `"citations": 28`; the backlog page `"sections": 11`; the dashboard `"count": 1`. Add `--open` to `/dashboard` or `/view` to open the page in the browser.

Two views refuse here because there is nothing to show yet (exit 4, *Artifact not generated yet for /view*): `release-guide` (it exists only for a project split into releases, see the next situation) and `prototype-manual` (it needs a prototype, see [scenario 6](#scenario-6-a-prototype-arrives)). Both name `/next` as the way forward.

**3. Export what you will send.**

**Tell the assistant:** "Export the brief for the sponsor. Then export the PRD as a final version."

```text
/export ALTA_PROV --artifact brief --format md
/export ALTA_PROV --artifact prd --format md --final
```

Real result of the first (abridged): `"deliverable": "final"`, `"pending_marks": 0`, written to `3_deliverables/exports/project-brief.md`. The second refuses (exit 4):

```text
sentinel error: /export --final refused: 15 pending marks remain in the prd. Close them (or export without --final to get a marked draft).
```

An export that still has pending marks and no `--final` is stamped as a **draft**. Send the draft with that word on it, or close the questions the marks name first ([when to hand off](06-deliver-and-follow.md#when-to-hand-off)). There is **no export of the backlog, the stories or the test cases**, and no Jira or Azure DevOps link: show the backlog through the `backlog` view or the board file `3_deliverables/backlog/BACKLOG.md`.

### What you have now

A dashboard, a readiness page, a diagrams page, a PRD page and a backlog page to open in a browser, a final brief and a clear answer on the PRD: not final until its marks are closed. More on [page 06](06-deliver-and-follow.md#showing-progress-to-the-sponsor-or-the-client).

**Decision points.** Show the verdict as it is. A sponsor who sees `READY_WITH_WARNINGS` and the three open items trusts the next demo more than one who finds them later.

---

## Situation: You hand a project to development, one release at a time

### The situation

The Supplier Portal is too big for one release. You confirmed three releases: r1 (online supplier registration), r2 (Compliance approval) and r3 (payment setup). You hand the team r1 now, and r2 only when r1 is closed. This is the series of [page 09](09-big-changes-in-releases.md): here is only the hand-over.

![Hand over a series: derive r1, hand over its files and the release guide, the team builds, close r1 with evidence, r2 is unblocked.](images/situation-handoff-releases.svg)

<!-- Diagram source: user_guide/images/situation-handoff-releases.mmd (re-render with tools/render_doc_diagrams.py) -->

### What to ask, and what comes out

**1. Derive the files of the first release.**

**Tell the assistant:** "Build the PRD, the specs, the backlog and the quality check for release r1."

```text
/specs ALTA_PROV --release r1
/backlog ALTA_PROV --release r1
/quality ALTA_PROV --release r1
```

| In | Out |
|---|---|
| The confirmed series | `3_deliverables/releases/R1/specs` (`prd.md`, `specs.md`), `3_deliverables/releases/R1/backlog` (`BACKLOG.md`, `EPIC-001.md`, `US-001.md`, `SLICE-PLAN.md`), `3_deliverables/releases/R1/tests` (`TC-001.md`, `backlog_readiness_audit.md`) and `3_deliverables/releases/R1/project-brief.md` |

These folders are what you hand to the team for r1: it needs nothing from `r2` or `r3`.

**2. Give the sponsor and the team the map.**

**Tell the assistant:** "Build the release guide, so everyone sees what comes in which release."

```text
/view ALTA_PROV --artifact release-guide
```

Real result (abridged): `"artifact": "release-guide"`, `"sections": 7`, written to `3_deliverables/views/release-guide.html` from `3_deliverables/releases/release-guide.md`. The guide lists the waves, each release with its goal and what it depends on, the frozen contracts between releases and the coverage matrix. A release that depends on one still open is marked *NOT READY by inheritance*. The guide is read with `/view`: `/export --artifact release-guide` is refused (exit 3) and names `/view`.

**3. Say what the handover is, and what it is not.** Real result of `/status ALTA_PROV --release r1`: the verdict is `NOT_READY` (*14 pending marks block*), so what you hand over for r1 is a **draft**, and `/export --artifact brief --format md` says `"deliverable": "draft"`. `/export` takes no `--release`: it exports the project brief only, and the PRD of a split project does not exist as a whole, so `/export --artifact prd` refuses with *3_deliverables/prd/prd.md is missing* and names `/specs ALTA_PROV`. Hand over the files of the release folders. There is no export of the backlog, the stories or the test cases.

**4. Follow the build, release by release.**

**Tell the assistant:** "US-001 of r1 is ready, owned by the Delivery Lead. Then it is in progress."

```text
/story-status ALTA_PROV --release r1 --story US-001 --set Ready --owner "Delivery Lead"
/story-status ALTA_PROV --release r1 --story US-001 --set "In Progress"
```

Real result: `"previous_status": "Draft"`, `"status": "Ready"`, then `"In Progress"`. Every command that works on a story takes `--release r1`.

**5. The team finds a hole.** In a project that is not split, this is `/implementation-feedback` (scenario 10). In a split project the finding belongs to the release the team is building:

```text
/implementation-feedback ALTA_PROV --release r1 --source ../compras/feedback_alta_en.json
```

Real result: `"accepted": ["IFB-001"]`, the copy under `.sentinel/state/releases/r1/implementation_feedback` and the report under `2_work/releases/R1/implementation_feedback`, and the questions a `gap` finding opens in `2_work/releases/R1/implementation_feedback_gaps.md`. The feedback stays in the release: the findings, the Definition-of-Done block and the questions belong to `r1`, so the project's `/health` is the same before and after (`CLEAN` here), while the release's own Definition of Done and `/split --close r1` do see them. An unknown release is refused with exit 3 (`r9 is not a release of the confirmed series`) and the next step `Run /next ALTA_PROV --release r1.`

A note that is not a finding of the team can still come in as a new source: `/sync ALTA_PROV --source ../compras/build-note.md --kind conversations --note "build note r1"` was accepted, stored as source `F-03` with `affected` listing the places it touches, and warned *Prose is stored and indexed, not interpreted*; health stayed clean. A note changes nothing by itself. To make it change the plan, use the cited analysis of [scenario 9](#scenario-9-the-client-changes-scope-after-the-backlog-is-ready) or an answer.

**6. Close the release.**

**Tell the assistant:** "US-001 is in review and done, with the closing check as evidence. Close release r1."

```text
/story-status ALTA_PROV --release r1 --story US-001 --set "In Review"
/story-status ALTA_PROV --release r1 --story US-001 --set Done --evidence ../compras/r1-closing-check.md
/split ALTA_PROV --close r1 --evidence ../compras/r1-closing-check.md --ba "Ana Ruiz" --tech "Platform Team"
```

Real result of the close: `"status": "closed"`, the date, the story `US-001`, the evidence hash, `"unblocked": ["r2"]`, and the guide recompiled with r1 `closed ... (evidence r1-closing-check.md)`. A release cannot close while a story is not Done, nor without evidence and the names of the BA and the technical team (page 09, step 6). `/next ALTA_PROV --release r2` now says *Prepare PRD and specs* with `/specs ALTA_PROV --release r2`.

### What you have now

The files of r1 handed over, a release guide the sponsor can open, r1 closed with its evidence, and r2 unblocked. Moving scope between releases, a unit that lands on a closed release and splitting a change are on [page 09](09-big-changes-in-releases.md).

**Decision points.** Close a release only with real evidence; the next one starts from what it froze. If the client asks for more in a closed release, it is a change: [page 09, step 9](09-big-changes-in-releases.md#9-a-new-unit-lands-on-a-closed-release). A closed release is read-only: `/specs`, `/backlog`, `/story-status`, `/quality`, `/trace` and `/implementation-feedback` with `--release r1` are refused (exit 4); `/status`, `/view`, `/health`, `/validate` and `/next` still work (`/next` says "Release r1 is closed" and names `/status ALTA_PROV --release r1`).

---

## Smaller situations

Short recipes that do not need a full story. Each one is a real run on ALTA_PROV unless it says otherwise.

### A pile of unstructured requests before any project exists

**Tell the assistant:** "Group these requests by theme with a quote for each, and tell me whether this is one project or several."

**You'll see:** Numbered items (R1, R2, ...), proposed themes, a one-or-several recommendation, and the noise and out-of-scope asks with the reason.

**What it means:** It creates nothing. After you confirm, create each project and load its first file; later files are added as new sources.

Skill `sentinel-intake-triage`; then `/init` and `/ingest` per project, `/sync --source` for each further file. This is a skill, not a command, so there is no run to show. More on [page 04](04-from-request-to-brief.md).

### Design or Technology must deepen the analysis

**Tell the assistant:** "Write a context request for Design on ALTA_PROV. When the pack arrives, mark it answered; then close it: design pack delivered and synced."

```text
/context-request ALTA_PROV --domain design
/context-request ALTA_PROV --id CTX-001 --status answered
/context-request ALTA_PROV --id CTX-001 --status closed --reason "design pack delivered and synced"
```

**You'll see:** A request for the team at `2_work/context_requests/design_context_request.md` (real result: `"context_request_id": "CTX-001"`); it then moves from `active` to `answered` to `closed`, or to `obsolete`. Closing needs a reason.

**What it means:** The domains are technology, design, quality, frontend and backend. Bring the team's delivery in as a new source (`/sync --source FILE`), so it is registered, redacted and checked for contradictions.

### The client's answers did not close what you expected

**Tell the assistant:** "I processed the answers in ../compras/answers_edge_en.md. Why are GAP-USERS and GAP-TECH-NFR still open, and why did the report flag GAP-ACCEPTANCE?"

```text
/resolve-gaps ALTA_PROV --source ../compras/answers_edge_en.md
```

**You'll see:** In a real run with a file that mixed the cases, `closed` listed `GAP-TECH-DATA-SOURCE`; `answered` listed `GAP-USERS` (its evidence was "example screen from the current practice") and `GAP-TECH-NFR` (`Closure reason: by_baseline` outside a change); `partially_closed` listed `GAP-QUALITY` (`resolved_by_inference`), `GAP-ACCEPTANCE` (`by_decision` without a `DEC-*` id) and `GAP-BUSINESS-RULES` (an unknown closure reason). The report's findings named both wrong reasons and an `Option:` line on a question with no options.

**What it means:** The status of each question says what is missing; the [table on page 13](13-when-something-went-wrong.md#an-answer-did-not-close-its-question) gives the fix for each note. A closure reason the findings flag does not close the question: correct the reason and run `/resolve-gaps` again. A question that did close on a false premise is reopened as in [An answer closed a question it should not have](13-when-something-went-wrong.md#an-answer-closed-a-question-it-should-not-have).

### The client answered again with fewer rules than were decided

**Tell the assistant:** "The client answered the acceptance question again with only one of the two rules. Does that drop the other one?"

**You'll see:** No. The question closes with the new answer, and Sentinel opens a coverage question `GAP-COV-*` (not blocking) asking whether the new answer replaces or complements the rules in force; `/next` names it as `coverage_question`. Answer `Option: A` (replace what the new answer covers, keep the rest) or `Option: B` (keep all and add the new one) under that id and run `/resolve-gaps` again.

**What it means:** A shorter answer never retires a decision by itself. More in [A revised rule did not replace the old one](13-when-something-went-wrong.md#a-revised-rule-did-not-replace-the-old-one).

### The PRD is accurate but thin

**Tell the assistant:** "Improve the wording of the PRD overview with paragraphs that each cite local evidence."

```text
/compose ALTA_PROV --source ../compras/composition_alta_en.json
```

**You'll see:** Real result: `"accepted": ["COMP-001"]`. The paragraph appears in the PRD under "Agent Composition", with `Origin: agent` and its citations. A block aimed at a section that still has pending input is refused (exit 3):

```text
sentinel error: No PRD composition blocks were accepted: COMP-001: section 2 still contains pending input; resolve the feeding gap before composing narrative. Details in 2_work/compositions/composition_report.md.
```

**What it means:** Citations must be exact. Never change the PRD by hand. More on [page 05](05-from-brief-to-backlog.md#polish-the-prd-wording).

### Check that the brief's parts agree

**Tell the assistant:** "Check whether any two parts of the ALTA_PROV brief contradict each other, or a need has no counterpart."

```text
/self-review ALTA_PROV --crosses --source ../compras/crosses_alta_en.json
```

**You'll see:** Real result: `"counts": {"conflict": 0, "missing": 1}` and `"gaps_opened": ["GAP-XRV-49767003"]`. The finding was a rule of section 2.2 ("A supplier without a tax number is rejected.") with no step in the process of section 3.2.

**What it means:** It looks for two places that cannot both be true, and each finding opens a `GAP-XRV-...` question; the brief is never edited. Without a file the command refuses (exit 3, */self-review needs --source PATH*), and a file without a `crosses` list too (*The payload needs a non-empty `crosses` list.*). For a change, the same check is `--change CHG-nnn`: [page 07](07-open-a-change.md).

### A skeptical pass over the PRD before handoff

**Tell the assistant:** "Do a skeptical review of the PRD before we hand off."

```text
/self-review ALTA_PROV --source ../compras/self_review_alta_en.json
```

**You'll see:** Real result: one question registered (`"merged": ["GAP-SELFREVIEW-BASELINE"]`: *Which measured baseline supports the five days the PRD gives as today's registration time?*) and one hard-to-reverse decision (`"decisions": ["DEC-009"]`: the Head of Purchasing as the only approver).

**What it means:** It rewrites nothing. Decisions are `DEC-...` entries in `2_work/self_review/decision_register.md`, in the status `pending_review`, and the report is `2_work/self_review/self_review_report.md`. The quotes must be word for word from the brief, the PRD or the specs. Before `/specs` the command refuses (exit 4, *Cannot self-review before /specs creates PRD/spec artifacts.*).

### Hand a draft to a stakeholder

**Tell the assistant:** "Export the PRD for the stakeholder. Then export it as a final version."

```text
/export ALTA_PROV --artifact prd --format md
/export ALTA_PROV --artifact prd --format md --final
```

**You'll see:** The first works and says `"deliverable": "draft"`, `"pending_marks": 15`, written to `3_deliverables/exports/prd.md` with a draft banner. The second refuses (exit 4): *15 pending marks remain in the prd. Close them (or export without --final to get a marked draft).*

**What it means:** You can export the brief, the PRD, the questions list or a context request (which needs a domain), as plain Markdown; the PRD also as MDX; the questions list also as an interview script or an FAQ with the confirmed answers. `/export ALTA_PROV --artifact gaps --format interview` wrote `3_deliverables/exports/gaps-interview.md`. Artifacts: `brief`, `prd`, `gaps`, `context-request` (needs `--domain`), and for changes `borde`, `decisiones` and `release-guide` (read with `/view`). Formats: `md`; `mdx` (PRD only); `interview` and `faq` (gaps only).

### See every project at once

**Tell the assistant:** "Build the dashboard of all my projects and open it."

```text
/dashboard --open
```

**You'll see:** A read-only page over every project, `dashboard.html`, in the folder you work in. Optionally `--theme NAME_OR_PATH`. See [Dashboard](06-deliver-and-follow.md#dashboard) and [Themes](20-appendix-customization-team.md).

**What it means:** It is written where you run the command, not inside a project.

### Developers need sample data

**Tell the assistant:** "Generate synthetic sample data from the specs for the developers."

**You'll see:** Disposable CSV, JSON or SQL files, marked as synthetic.

**What it means:** They are kept out of git, never evidence and never cited; validation flags any citation to them. There is no command; skill `sentinel-handoff-datasets` writes under `3_deliverables/synthetic`.

---

**Next:** [Scenarios: a change](12-scenarios-change.md) · [Guide index](00-user-guide.md)
