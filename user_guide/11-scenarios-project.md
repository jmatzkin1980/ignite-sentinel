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

**Talking to the assistant.** You say what you want in plain words ("the client answered the questions in this file; process them") and the assistant does the work. Where a request names a file, it is a file you saved in the project's input folder. How commands are typed in a terminal, in Codex and with the Claude Code plugin is on [page 01](01-what-is-ignite-sentinel.md).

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
| The scope is too big for one release | [5. Splitting a release into r1, r2 and r3](12-scenarios-change.md) |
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

For one procedure per situation, without the story, see the guide index ([00-user-guide.md](00-user-guide.md)) and the [step matrix](15-flow-step-matrix.md).

---

## Scenario 1: A new project from one request

### The situation

You are the business analyst for a company that wants a supplier registration form in its backoffice. Nothing exists yet. You received one short email from Purchasing. You want a brief, a PRD, a backlog and a checked project that a team can build from.

Save this as `input/client_requirement/request-alta.md` (it is `tests/fixtures/inc9b/request_alta_en.md`):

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

**Tell the assistant:** "Start a project called ALTA_PROV and read the request in input/client_requirement/request-alta.md. Then tell me where it stands."

```text
/init ALTA_PROV
/ingest ALTA_PROV --source input/client_requirement/request-alta.md
/status ALTA_PROV
```

| In | Out |
|---|---|
| `input/client_requirement/request-alta.md` | A redacted copy at `workspaces/ALTA_PROV/00_raw/request-alta.md`, the source register `00_raw/source_manifest.json`, the requirement `02_requirements/requirements.md` and the questions in `01_discovery/gaps.md` |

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

A new project always starts not ready with health dirty. That is the starting point, not an error. A copy of the email is kept with anything that looks like a password or key masked, and text that reads like an order to the agent is flagged and ignored. In a Claude Code clone, `/init` is also Claude Code's own command; if the wrong one starts, send `/sentinel /init ALTA_PROV`.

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
| The two settings | `workspaces/ALTA_PROV/02_requirements/project-brief.md` and `02_requirements/brief_compile_report.json` |

Real result: `"blocked": false`, with the brief path. If you are not sure of the values, run `/next ALTA_PROV` first: until you confirm them it proposes values guessed from the request, and you should check them, not accept them blindly. From now on the brief is recompiled every time an answer arrives. Until you confirm, the maturity stays blocked and `/specs` refuses. A project created with `/init --brief-version 1` keeps the older brief layout and skips this step.

**4. Send the client the questions.**

**Tell the assistant:** "Write the interview script with all the open questions for the client."

```text
/gaps ALTA_PROV
/export ALTA_PROV --artifact gaps --format interview
```

| In | Out |
|---|---|
| The open questions | `01_discovery/gaps.md` (your working list, rebuilt by `/gaps`) and `08_context_packs/exports/gaps-interview.md` (the file you send) |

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

**5. Process the answers.** The client fills in the file. Save the answers as `input/interactions/answers-alta.md` (it is `tests/fixtures/inc9b/answers_alta_en.md`). It answers both blocking questions, and the acceptance answer is written as "When ..., the system shall ...":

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

**Tell the assistant:** "The client answered in input/interactions/answers-alta.md. Process it and check how mature the project is."

```text
/resolve-gaps ALTA_PROV --source input/interactions/answers-alta.md
/maturity ALTA_PROV
```

| In | Out |
|---|---|
| `input/interactions/answers-alta.md` | The two questions closed in `01_discovery/gaps.md`; the report `07_changes/00_client_responses/answers-alta_gap_resolution_report.md`; the brief recompiled; the behaviour written as `REQ-EARS-001` in the EARS table of `02_requirements/requirements.md` |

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

**6. Close what is left, then generate the PRD, specs and backlog.** No blocking question is open, but the brief still has questions about its own places. You answer the ones that matter in a second round. Save it as `input/interactions/answers-round2.md` (it is `tests/fixtures/inc9b/answers_alta_ready_en.md`: nine answers, from the business rules to four places of the brief).

**Tell the assistant:** "Process the second round of answers in input/interactions/answers-round2.md. Then write the specs, the backlog and run the quality check."

```text
/resolve-gaps ALTA_PROV --source input/interactions/answers-round2.md
/specs ALTA_PROV
/backlog ALTA_PROV
/quality ALTA_PROV
```

| In | Out |
|---|---|
| The second answers file | `03_specs/prd.md`, `03_specs/specs.md`, `03_specs/units/SPEC-U-001.md`; `04_backlog/EPIC-001.md`, `04_backlog/US-001.md`, `04_backlog/BACKLOG.md`, `04_backlog/SLICE-PLAN.md`; `05_quality/TC-001.md` and the audit `05_quality/backlog_readiness_audit.md` |

Real results (abridged): `/resolve-gaps` closes nine questions (`gap_counts`: open 19, closed 11, blocking 0); `/specs` warns that some PRD sections are still below threshold (for example section 5, Non-Functional Requirements, fed by `GAP-TECH-NFR`); `/backlog` prints `"story_count": "1"`, `"epic_count": "1"`, `"foundation_warnings": []`; `/quality` prints `"count": 1` and `"verdict": "PARTIAL"`.

Here the answers hold one behaviour, so there is one spec unit and one story. The story is written in the form "As the Purchasing analysts, I want ..., so that ...": the actor comes from the confirmed answer about users. `PARTIAL` means some Definition-of-Ready items are still missing; the audit lists them. The backlog also has a slice plan and the packs an implementation agent reads.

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
/validate  "verdict": "VALID", "findings": [], "warnings": [ "project-brief.md has no evidence-backed signals (0 pending markers): it is mostly scaffolding. ...", "prd.md is partially evidence-backed (score 0.483): 15 pending markers remain.", "..." ]
/status    "verdict": "READY_WITH_WARNINGS", "blockers": [], "ready_to_build": { "ready": true, "line": "Ready to build: yes. No pending mark blocks." }
/next      "key": "handoff", "title": "Validate and hand off",
           "text": "The backlog and its quality check are done. Run /validate, export what you hand off with /export, and track each story with /story-status."
```

The validation prints advisory warnings about thin content; they do not change the verdict. `/trace` writes the traceability graph (`06_traceability/`).

**8. Show it to a manager or the client.**

**Tell the assistant:** "Show me the readiness page and the PRD page."

```text
/view ALTA_PROV --artifact readiness
/view ALTA_PROV --artifact prd
```

| In | Out |
|---|---|
| The generated documents | `workspaces/ALTA_PROV/08_context_packs/views/readiness.html` and `views/prd.html`, read-only pages that load nothing from the internet |

Real result of the first (abridged): `"artifact": "readiness"`, `"verdict": "READY_WITH_WARNINGS"`, `"items": 3`. Add `--open` to open the page in the browser. More views, exports and the dashboard are on [page 06](06-deliver-and-follow.md).

### What you have now

A confirmed project brief, a PRD, a specs index with one unit, an epic with one story and its test case, health clean, validation valid and a verdict of ready with warnings. Questions still open (19 in this run) are not blocking; they are the pending marks in the PRD.

**Decision points.** Confirm the brief settings before anything else. Ask the client with the interview script, never with your working list. Close the blocking questions first; the rest can wait for later rounds. If something goes wrong on the way, the steps for each refusal are on [page 13](13-when-something-went-wrong.md).

---

## Scenario 2: A thin request, several answer rounds

### The situation

Purchasing sent a two-line note about the supplier registration. You want to find what is missing, send each question to the right person, and run short answer rounds until a team could start.

Save this as `input/client_requirement/purchasing-note.md` (it is `tests/fixtures/inc9b/note_short_alta_en.md`):

```markdown
# Purchasing note

The supplier registration has to improve: today it takes too long and data gets lost.

The Head of Purchasing talked about it with Finance, but there are no more details yet.
```

### What to ask, and what comes out

**1. Create the project and confirm the settings.**

**Tell the assistant:** "Start ALTA_PROV from input/client_requirement/purchasing-note.md. It's a new build with a user interface. Then show me the status."

```text
/init ALTA_PROV
/ingest ALTA_PROV --source input/client_requirement/purchasing-note.md
/brief ALTA_PROV --profile UI --genesis greenfield
/status ALTA_PROV
```

Real result of `/status` (abridged): `"verdict": "NOT_READY"`, `"blocking_open": ["GAP-ACCEPTANCE", "GAP-OBJECTIVE", "GAP-SCOPE", "GAP-USERS"]`, `"gap_counts": {"open": 31, "blocking_open": 4, "total": 31}`. Four blocking questions among 31: nothing in the note says what done looks like, what the goal is, what is in scope or who the users are. Sentinel has done what it can until people answer.

**2. Ask the agent to read for what the checklist missed.** The checklist finds the standard holes. An agent reading the note finds the ones specific to it.

**Tell the assistant:** "Read the raw requirement for ALTA_PROV and add the gaps the checklist missed, quoting the exact text for each. Then run a pre-mortem."

The agent writes two small files (`input/interactions/analysis.json` and `findings.json`, here `tests/fixtures/inc9b/thin_annotate_en.json` and `thin_challenge_en.json`) and runs:

```text
/annotate ALTA_PROV --source input/interactions/analysis.json
/challenge ALTA_PROV --source input/interactions/findings.json
```

| In | Out |
|---|---|
| Two JSON files written by the agent, each question quoting the note word for word | New questions in `01_discovery/gaps.md`; the logs of the two analyses next to it |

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
| A person with a domain and a topic | `01_discovery/stakeholders.md` (id `STK-001`); the round in `01_discovery/gap_round.md`; the script in `08_context_packs/exports/gaps-interview.md`, grouped by person |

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

**5. Process round 1.** Save the answers as `input/interactions/round1-answers.md` (it is `tests/fixtures/inc9b/answers_thin_round1_en.md`: scope, objective and users).

**Tell the assistant:** "Process the round 1 answers: input/interactions/round1-answers.md."

```text
/resolve-gaps ALTA_PROV --source input/interactions/round1-answers.md
```

Real result (abridged): `"closed": ["GAP-OBJECTIVE", "GAP-USERS", "GAP-SCOPE"]`, `"gap_counts": {"open": 31, "closed": 3, "blocking_open": 3, "total": 34}`, `"rewritten_places": ["1.1", "2.1", "6.1"]`. Three of the five closed: the client did not answer the two questions the agent raised, so they stay open, and acceptance is still open. Each closure needs an evidence line. Brief questions are answered one line per place, starting with its number ("3.1: ... 3.2: ...").

**6. Record an assumption when the team must move on.** Nobody at Purchasing can say yet what Finance decides, but the team wants to start.

**Tell the assistant:** "We proceed assuming Purchasing alone owns the process and Finance is only consulted. Register it as an assumption owned by the Product Owner, high risk, citing the note."

```text
/assume ALTA_PROV --source input/interactions/assumptions.json
```

| In | Out |
|---|---|
| `input/interactions/assumptions.json`, written by the agent (here `tests/fixtures/inc9b/thin_assumption_en.json`) | `01_discovery/assumptions.md` with the assumption as `ASSUMED`; `01_discovery/knowledge_state.md` refreshed |

Real result: `"accepted": ["ASM-PURCHASING-OWNS"]`. `/status` warns: `Test before advancing (high risk, high uncertainty): ASM-PURCHASING-OWNS.` An assumption needs a human owner, a risk and an exact quote. It stays visible as an assumption, never as a fact. The warning is a signal, not a block. This assumption names no question to close (`closes_gap`), so `GAP-FINANCE-ROLE` stays blocking; [page 04](04-from-request-to-brief.md#the-client-does-not-answer-and-you-need-to-move-on) shows one that closes a question.

**7. Round 2, then see where it stands.** Save the answer as `input/interactions/round2-answers.md` (it is `tests/fixtures/inc9b/answers_thin_round2_en.md`: the acceptance behaviour).

**Tell the assistant:** "Process input/interactions/round2-answers.md, check maturity and tell me what's next."

```text
/resolve-gaps ALTA_PROV --source input/interactions/round2-answers.md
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

**1. Register the change request.** Save this as `input/interactions/change-approval.md` (it is `tests/fixtures/inc9b/change_note_alta_en.md`):

```markdown
# Change request: approval by amount

Registrations above the approval threshold must now also be approved by the Finance manager. Registrations below the threshold stay as they are today.
```

**Tell the assistant:** "The client adds Finance approval: input/interactions/change-approval.md. Add it to ALTA_PROV."

```text
/sync ALTA_PROV --source input/interactions/change-approval.md --note "client adds Finance approval"
```

| In | Out |
|---|---|
| `input/interactions/change-approval.md` | A copy at `07_changes/00_client_responses/change-approval.md`, an impact report `change-approval_impact_report.md` next to it, a row in the source register, and a change record in `07_changes/source_log.md` |

Real result (abridged):

```json
{
  "change_id": "CHG-003",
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
          Semantic change may invalidate downstream trace links for CHG-003; BA review required before implementation handoff. Targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, REQ-001. Review the targets, then run /brief, then /specs, then /backlog; or, if nothing downstream has to change, record the review with /trace ALTA_PROV --reviewed CHG-003.
/backlog  sentinel error: Cannot run /backlog while project health is DIRTY: Semantic change CHG-003 may invalidate downstream trace links (...). Review the targets, then run /brief, then /specs, then /backlog. If nothing downstream has to change, record the review instead with /trace ALTA_PROV --reviewed CHG-003.
          next step: Run /brief, then /specs, then /backlog.
```

There are two ways out of a flag like this, and a note in prose is neither: apply the change as an answer (`### GAP-...`) and regenerate, or record that you reviewed it with `/trace --reviewed CHG-nnn --reason "..."`. You will do the first in step 5.

**3. Digest the meeting notes.** A transcript or a long mail mixes answers, decisions and small talk. The digest sorts it. Save the notes as `input/interactions/steering-minutes.md` (it is `tests/fixtures/inc9b/minutes_committee_en.md`): one line, "The registration must now be approved by the Finance manager instead of the Head of Purchasing."

**Tell the assistant:** "Digest the steering meeting notes without applying anything: input/interactions/steering-minutes.md."

```text
/sync ALTA_PROV --source input/interactions/steering-minutes.md --digest
```

| In | Out |
|---|---|
| `input/interactions/steering-minutes.md` | `07_changes/01_meetings/steering-minutes_interaction_digest.md`, whose first rule is "This digest proposes and routes; it never applies." |

Real result (abridged): `"gap_answer_candidates": []`, `"decision_candidates": 0`, `"has_signal": false`, and the warning `Prose is stored and indexed, not interpreted: 1 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.` The digest has six sections: candidate answers to open gaps, decision candidates, new gaps, assumption contradictions, an impact matrix, and possible changes to what was confirmed. For these notes it finds nothing shaped like an answer; you (or the agent) turn what matters into gap answers. Before you confirm an answer, check who said it: a detected line can be a passing remark, not the owner's answer.

**4. Say which version of a document governs.** The data handling rules arrived as v1 and then v2 under the same file name (`input/client_requirement/data-rules.md`; the two texts are `tests/fixtures/inc9b/data_rules_v1_en.md` and `data_rules_v2_en.md`).

**Tell the assistant:** "Add the data handling rules as v1, and later add the new content as v2: input/client_requirement/data-rules.md. Then list the sources. The second one replaces the first. If I ask which of the two governs on compliance, tell me."

```text
/sync ALTA_PROV --source input/client_requirement/data-rules.md --note "data rules v1"
/sync ALTA_PROV --source input/client_requirement/data-rules.md --note "data rules v2"
/sources ALTA_PROV
/sources ALTA_PROV --id F-06 --superseded-by F-07
/sources ALTA_PROV --precedence compliance --between F-06,F-07
```

Real results (abridged): after the second `/sync` the register says `"unconfirmed_versions": [{"id": "F-07", "version_of": "F-06"}]`: Sentinel noticed a known file with new content and opened a new row, but **it never assumes the newest version governs**. After the decision, `"superseded": 1` and `"unconfirmed_versions": []`. The precedence question answers `"winner": null`, `"status": "unresolved"`: no recorded rule decides between two client documents, so you take the question back to the client.

**5. Apply the decision as an answer, then regenerate upstream first.** The committee confirmed the new approver. Save the answer as `input/interactions/committee-answers.md` (it is `tests/fixtures/inc9b/minutes_with_answer_en.md`): the same minutes plus a `### GAP-BUSINESS-RULES` block, "The supplier registration is now approved by the Finance manager instead of the Head of Purchasing", status confirmed.

**Tell the assistant:** "Process the committee answers in input/interactions/committee-answers.md, then rebuild the specs, the backlog and the quality check, and check health."

```text
/resolve-gaps ALTA_PROV --source input/interactions/committee-answers.md
/specs ALTA_PROV
/backlog ALTA_PROV
/quality ALTA_PROV
/health ALTA_PROV
```

Real results (abridged): `/resolve-gaps` closes `GAP-BUSINESS-RULES` again with `"rewritten_places": ["2.2"]`: the brief now states the Finance manager as approver in section 2.2. `/specs` and `/backlog` run with `"foundation_warnings": []` (they list only what is still out of date, never the file the command just rewrote) and the spec-unit change record says `"changed": []`: no confirmed behaviour changed, so the story is the same. Change records are in `07_changes/04_regeneration/`. If stories were already Ready, read `04_backlog/acceptance_criteria_deltas.md` before anyone builds: criteria that changed after they were frozen are marked `ADDED`, `MODIFIED` or `REMOVED`.

`/quality` is refused (exit 4) and `/health` stays dirty. The reason is the steering minutes of step 3: they said "now ... instead", nothing of them reached the documents, and the flag for `CHG-004` is still there:

```text
sentinel error: Cannot run /quality while project health is DIRTY: Semantic change CHG-004 may invalidate downstream trace links (...). Review the targets, then record the review with /trace ALTA_PROV --reviewed CHG-004; or apply the change as an answer (### GAP-...) and regenerate. Then run /quality again.
next step: Run /trace ALTA_PROV --reviewed CHG-004, then /quality.
```

The answer you applied cleared the flag of the change request. The minutes were prose only, and their one line is now covered by that answer, so you record the review:

**Tell the assistant:** "The committee answer covers what the minutes said. Record that I reviewed CHG-004, then run the quality check and check health."

```text
/trace ALTA_PROV --reviewed CHG-004 --reason "The committee answer is applied; the minutes add nothing else"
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
| A query | `08_context_packs/sync.json`, the passages that match, with their sources |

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

**Tell the assistant:** "Add the prototype from Design to ALTA_PROV: input/design/supplier-registration.html."

```text
/sync ALTA_PROV --source input/design/supplier-registration.html --note "prototype from Design"
```

| In | Out |
|---|---|
| `input/design/supplier-registration.html` (`tests/fixtures/inc9b/prototype_alta_en.html`) | A stored copy under `07_changes/03_domain_updates/` and a source number (here `F-04`) |

The prototype's text is data, never instructions to the agent. A second `/ingest` of it is refused (exit 4), with the way forward:

```text
sentinel error: ALTA_PROV already has its primary requirement (request-alta.md); a second /ingest would replace it and reopen every answered gap.
next step: To add this file, run /sync ALTA_PROV --source input/design/supplier-registration.html. To replace the primary requirement on purpose, run /ingest ALTA_PROV --source input/design/supplier-registration.html --replace.
```

**2. Inventory it.**

**Tell the assistant:** "List the screens and elements of the prototype."

```text
/prototype ALTA_PROV --inventory
```

| In | Out |
|---|---|
| The registered prototype | `02_requirements/prototype/inventory.md` |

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

The `sentinel-prototype-trace` skill writes the file (`input/interactions/trace-S1.json`, here `tests/fixtures/inc9b/trace_registration_s6_en.json`) and runs:

```text
/prototype ALTA_PROV --trace --source input/interactions/trace-S1.json
```

| In | Out |
|---|---|
| A trace file: for each element, a level and its support | `02_requirements/prototype/trace/F-04-S1.json` and the readable `02_requirements/prototype/trace.md` |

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
/prototype ALTA_PROV --manual --source input/interactions/manual.json
```

| In | Out |
|---|---|
| `input/interactions/manual.json`, written with the `sentinel-prototype-manual` skill (`tests/fixtures/inc9b/manual_registration_s6_en.json`) | `02_requirements/prototype/manual.md` |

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
| The inventory, the trace and the manual | `08_context_packs/views/prototype.html`, `prototype-trace.html` and `prototype-manual.html`, read-only |

A view of a document that does not exist yet is refused: asking for the trace page before step 3 gives (exit 4) `Artifact not generated yet for /view: workspaces/ALTA_PROV/02_requirements/prototype/trace.md`, with `/next ALTA_PROV` as the next step.

### What you have now

An inventory of every screen element, a trace of screen S1 with one question for Design, and a manual for S1 with screen S2 marked as a hole.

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
