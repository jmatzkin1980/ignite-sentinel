# Ignite Sentinel user guide

Tell the assistant where you are and what you want to end up with, and use this page to find the part of the guide that covers it. Everything in the guide is written so that you can ask in plain words first; the exact commands come second.

## I am at ... and I want to get ...

**Where you start**

| I am at | Read first |
|---|---|
| **An initial requirement.** I have a request (a note, an email, minutes) and nothing else. | [Your first project](03-first-project.md), then [From request to brief](04-from-request-to-brief.md) |
| **A project already started.** The team has a request, minutes or a backlog and Sentinel has never seen them. | [Where do I start?](01-what-is-ignite-sentinel.md#where-do-i-start), then [If the project was already started](03-first-project.md#if-the-project-was-already-started) |

**Where you want to arrive**

| I want to get | Read | Ask the assistant |
|---|---|---|
| **User stories** with acceptance criteria and test cases | [From brief to backlog](05-from-brief-to-backlog.md) | "Build the PRD, the specs and the backlog for ALTA_PROV." |
| **Diagrams** to review with the client | [Artifact views](06-deliver-and-follow.md#artifact-views) | "Show me the diagrams of ALTA_PROV." |
| **A user manual** of a prototype | [User manual from a prototype](06-deliver-and-follow.md#user-manual-from-a-prototype) | "Write the user manual of the prototype, screen by screen, and show it." |
| **A release summary** for the sponsor | [Release summary](06-deliver-and-follow.md#release-summary) and [Big changes in releases](09-big-changes-in-releases.md) | "Show me the release summary." |

Something else is going on? Pick the situation:

| Situation | Read |
|---|---|
| A change on something that already exists | [Open a change](07-open-a-change.md), then [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md) |
| The scope is too big for one delivery | [Big changes in releases](09-big-changes-in-releases.md) |
| A meeting note, an email or a new version of a document arrives midway | [A new source midway](10-new-source-midway.md) |
| A file, an answer or a command went wrong | [When something went wrong](13-when-something-went-wrong.md) |
| I want a worked example close to mine | [Scenarios: a project](11-scenarios-project.md), [Scenarios: a change](12-scenarios-change.md) |

## Find your situation, stage by stage

Each row is a situation you can meet, what to tell the assistant, and the page with the detail. When you are not sure where you are, ask "What should I do next on ALTA_PROV?": `/next` names the step for the state the project is in.

### 1. Setup and the first documents

| I am in this situation | Ask the assistant | See |
|---|---|---|
| Sentinel is not installed, or I don't know which install fits my tool | "Check that Sentinel is installed and working." | [Install](02-install.md#which-path-is-mine) |
| The installation check fails or warns | "Run the installation check and explain each line." | [Reading a /doctor result](02-install.md#reading-a-doctor-result), [Troubleshooting](02-install.md#troubleshooting) |
| `/setup --status` says mismatch | "Turn semantic memory on again." | [Turning on semantic memory](02-install.md#turning-on-semantic-memory) |
| I have a pile of requests and don't know if it is one project or several | "Triage these requests: one project or several?" | [A pile of unstructured requests](11-scenarios-project.md#a-pile-of-unstructured-requests-before-any-project-exists) |
| I have one request and want to start | "Create the project ALTA_PROV for COMPRAS and load the request." | [Create the project](03-first-project.md#1-create-the-project), [Load the request](03-first-project.md#2-load-the-request) |
| The project was already started outside Sentinel | "Start ALTA_PROV from what the team already has." | [If the project was already started](03-first-project.md#if-the-project-was-already-started) |
| The client sent the request as a PDF, a spreadsheet or slides | Convert it to Markdown or `.docx`, then "Load the request." | [A file format is refused](13-when-something-went-wrong.md#a-file-format-is-refused-exit-3) |
| I dropped a file in `1_sources` and it is not among the sources | "List the sources of ALTA_PROV." | [A file in 1_sources was not picked up](13-when-something-went-wrong.md#a-file-in-1_sources-was-not-picked-up) |
| The folder scan stopped on one file | "The scan stopped on a file: what do I do with it?" | [A scan stopped on one file](13-when-something-went-wrong.md#a-scan-stopped-on-one-file) |
| I loaded minutes or a harvest before the request | "Load the request first, then the minutes again." | [Files loaded before the request](13-when-something-went-wrong.md#files-loaded-before-the-request) |
| A file from outside the workspace is refused without its kind | Say what the file is: "It is a mail thread." | [A file from outside needs its kind](13-when-something-went-wrong.md#a-file-from-outside-needs-its-kind-exit-3) |
| I loaded the same file twice | Nothing to do: the second load reports `already_loaded`. | [The same file twice](13-when-something-went-wrong.md#the-same-file-twice) |
| The request landed as minutes, or a file has no kind | "F-01 is the request." | [The request sits in the wrong folder](13-when-something-went-wrong.md#the-request-sits-in-the-wrong-folder-or-a-file-has-no-kind) |
| I loaded the wrong file | "F-02 was a mistake: take it out." | [A wrong file was ingested](13-when-something-went-wrong.md#a-wrong-file-was-ingested) |
| The workspace comes from an older Sentinel | "Show me what moving ALTA_PROV would do", then "Move it." | [An old workspace must be migrated](13-when-something-went-wrong.md#an-old-workspace-must-be-migrated) |
| A document is shared by several projects of the client | "Add this policy to the COMPRAS library and link it to ALTA_PROV." | [Several projects for the same client](06-deliver-and-follow.md#several-projects-for-the-same-client), [The client library refuses](13-when-something-went-wrong.md#the-client-library-refuses) |

### 2. Questions and answers

| I am in this situation | Ask the assistant | See |
|---|---|---|
| The request is a few lines long | "Load this short note and tell me what is missing." | [The request is only a few lines long](04-from-request-to-brief.md#the-request-is-only-a-few-lines-long) |
| I have a meeting with the client | "Prepare the questions for Thursday's meeting." | [Preparing a meeting](04-from-request-to-brief.md#preparing-a-meeting-and-processing-the-minutes) |
| The client answered | "The client answered: process the answers." | [The client sent answers](04-from-request-to-brief.md#the-client-sent-answers) |
| An answer did not close its question | "Why is GAP-USERS still open after the answers?" | [An answer did not close its question](13-when-something-went-wrong.md#an-answer-did-not-close-its-question) |
| A question closed but should not have | "Is the closure of GAP-ACCEPTANCE valid?" | [An answer closed a question it should not have](13-when-something-went-wrong.md#an-answer-closed-a-question-it-should-not-have) |
| The client gave two different answers to one question | "Which answer counts for GAP-BUSINESS-RULES?" | [Two answers disagree](13-when-something-went-wrong.md#two-answers-to-the-same-question-disagree) |
| The client answered with fewer rules than were decided | "Does that drop the other rule?" | [A revised rule did not replace the old one](13-when-something-went-wrong.md#a-revised-rule-did-not-replace-the-old-one) |
| Two sources contradict each other | "The minutes contradict the request: what now?" | [Two sources contradict each other](10-new-source-midway.md#two-sources-contradict-each-other) |
| The client does not answer and the work must move on | "Record an assumption for GAP-TECH-NFR, owner Head of Purchasing." | [The client does not answer](04-from-request-to-brief.md#the-client-does-not-answer-and-you-need-to-move-on) |
| An assumption is refused because the question is closed | "Register the assumption without closing the gap." | [An assumption is refused](13-when-something-went-wrong.md#an-assumption-is-refused-because-its-question-is-closed) |
| The project may already say the answer | "Does the project already say who approves registrations?" | [The knowledge base has no answer](13-when-something-went-wrong.md#the-knowledge-base-has-no-answer-or-a-kb-answer-is-refused) |
| I want the agent to find what I missed | "Challenge the request: what is it not saying?" | [You want the agent to find what you missed](04-from-request-to-brief.md#you-want-the-agent-to-find-what-you-missed) |
| I marked an agent's question as a false alarm and it still blocks | "Close GAP-X as not applicable." | [An agent's question still blocks](13-when-something-went-wrong.md#an-agents-question-you-marked-as-a-false-alarm-still-blocks) |
| Design or Technology must add context | "Ask Technology for context on the ERP integration." | [A domain team must provide context](04-from-request-to-brief.md#a-domain-team-must-provide-context) |
| A prototype arrived | "Here is the prototype: inventory its screens." | [You have an HTML prototype](04-from-request-to-brief.md#you-have-an-html-prototype) |
| A note, an email or a new version of a document arrives midway | "Load these minutes into ALTA_PROV." | [A new source midway](10-new-source-midway.md#something-changed-after-a-meeting-or-an-email) |
| A source turned out to be wrong or outdated | "F-03 is outdated: retire it." | [A source was wrong or is outdated](10-new-source-midway.md#a-source-was-wrong-or-is-outdated) |
| A wrong answer was applied | "The answer to GAP-USERS was wrong: fix it." | [A wrong answer was applied](13-when-something-went-wrong.md#a-wrong-answer-was-applied) |

### 3. The brief

| I am in this situation | Ask the assistant | See |
|---|---|---|
| The brief keeps asking for its settings | "Confirm the brief settings: UI, greenfield." | [Confirm the brief settings](03-first-project.md#3-confirm-the-brief-settings), [The brief settings are not confirmed](13-when-something-went-wrong.md#the-brief-settings-are-not-confirmed) |
| I want to know if it is ready for specs | "Is ALTA_PROV ready for specs?" | [Is it ready for specs?](04-from-request-to-brief.md#is-it-ready-for-specs) |
| Maturity says BLOCKED but nothing failed | "What blocks the specs?" | [Maturity or brief says blocked](13-when-something-went-wrong.md#maturity-or-brief-says-blocked-yet-the-command-succeeded) |
| The request is mature, with numbered rules | "Extract the request element by element." | [A mature request with numbered rules](04-from-request-to-brief.md#a-mature-request-with-numbered-rules) |
| The final export of the brief is refused | "Export the brief as a draft." | [The final export is refused](13-when-something-went-wrong.md#the-final-export-of-the-brief-is-refused) |
| A closed context request is active again | "Retire CTX-001 again." | [A closed context request is active again](13-when-something-went-wrong.md#a-closed-context-request-is-active-again) |

### 4. PRD, specs and backlog

| I am in this situation | Ask the assistant | See |
|---|---|---|
| The questions are closed and I want the documents | "Build the PRD, the specs and the backlog for ALTA_PROV." | [Write the PRD and the specs](05-from-brief-to-backlog.md#write-the-prd-and-the-specs), [Write the backlog](05-from-brief-to-backlog.md#write-the-backlog) |
| The specs refuse because questions are still blocking | "What blocks the specs?" | [The specs refuse](13-when-something-went-wrong.md#the-specs-refuse-because-questions-are-still-blocking-exit-4) |
| The backlog won't run: health is DIRTY | "What should I do next on ALTA_PROV?" | [Refusals while health is DIRTY](13-when-something-went-wrong.md#backlog-quality-and-refinement-refuse-while-health-is-dirty-exit-4) |
| The PRD is accurate but thin | "Improve the wording of the PRD's context section." | [Polish the PRD wording](05-from-brief-to-backlog.md#polish-the-prd-wording) |
| Stories are too big, or must move | "US-003 is too big: propose a split." | [Stories need reshaping or moving](05-from-brief-to-backlog.md#stories-need-reshaping-or-moving) |
| A story won't move to Done | "Why can't US-001 move to Done?" | [A story move is refused](13-when-something-went-wrong.md#a-story-move-or-a-story-id-is-refused-exit-3) |
| I need the test cases and the quality check | "Check the quality of the stories and write the test cases." | [Check quality](05-from-brief-to-backlog.md#check-quality-and-write-the-test-cases) |
| The brief changed after the specs | "The brief changed: what must I regenerate?" | [When the brief changes after the specs](05-from-brief-to-backlog.md#when-the-brief-changes-after-the-specs) |
| The client changed scope after the backlog was ready | "The board changed the scope: update ALTA_PROV." | [The scope changes after the backlog exists](10-new-source-midway.md#the-scope-changes-after-the-backlog-exists) |
| Someone edited a generated file by hand | "Someone edited US-002 by hand: what now?" | [Someone edited a generated file](13-when-something-went-wrong.md#someone-edited-a-generated-file-by-hand) |
| A story file was deleted | Restore it from git, then "Check the health of ALTA_PROV." | [A file was deleted or is corrupted](13-when-something-went-wrong.md#a-file-was-deleted-or-is-corrupted) |

### 5. Changes and releases

| I am in this situation | Ask the assistant | See |
|---|---|---|
| Something already built must change | "Open a change for ALTA_PROV: approval by amount." | [Open a change](07-open-a-change.md#1-open-the-change) |
| The existing system's code is on my machine | "Harvest the existing system for CHG-001." | [When the code is on your machine](07-open-a-change.md#when-the-code-is-on-your-machine) |
| The change is ready to consolidate | "Is CHG-001 ready? Consolidate its brief." | [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md#1-see-whether-the-change-is-ready) |
| The change won't close | "CHG-001 is done: close it, I am María." | [Closing a change is refused](13-when-something-went-wrong.md#closing-a-change-is-refused-exit-3-or-4) |
| The change is closed and I need to add something | "Open a change for ALTA_PROV: ..." | [The change is closed](13-when-something-went-wrong.md#the-change-is-closed-exit-4) |
| The scope is too big for one delivery | "Should ALTA_PROV be split into releases?" | [Ask whether to split](09-big-changes-in-releases.md#1-ask-whether-to-split) |
| A release command refuses, or a release is closed | "What is next for release r1?" | [A release command is refused](13-when-something-went-wrong.md#a-release-command-is-refused-or-a-closed-release-is-not-stopped-exit-3-or-4) |
| I can't tell whether to answer questions or open a change | "Is this an answer or a change?" | [Answering questions or adding a change](10-new-source-midway.md#choosing-between-answering-questions-and-adding-a-change) |

### 6. Delivery and follow-up

| I am in this situation | Ask the assistant | See |
|---|---|---|
| Can we hand this off? | "Can we hand ALTA_PROV off? What is still missing?" | [When to hand off](06-deliver-and-follow.md#when-to-hand-off) |
| Development found a problem in a story | "Register this as implementation feedback with its evidence." | [Development finds a hole](11-scenarios-project.md#scenario-10-development-finds-a-hole) |
| The sponsor wants to see progress | "Show me the release summary." | [Showing progress](06-deliver-and-follow.md#showing-progress-to-the-sponsor-or-the-client) |
| I come back to a project after weeks | "Where is ALTA_PROV and what is next?" | [Picking up a project after weeks](06-deliver-and-follow.md#picking-up-a-project-after-weeks) |
| I want every project at a glance | "Show me the dashboard." | [Dashboard](06-deliver-and-follow.md#dashboard) |
| A command says the workspace is busy | Wait for the other command to end, then run it again. | [The workspace is busy](13-when-something-went-wrong.md#the-workspace-is-busy-exit-6) |

## The five parts and the appendix

| Part | Pages | What you find |
|---|---|---|
| **1. Get started** | [01 What is Ignite Sentinel](01-what-is-ignite-sentinel.md), [02 Install](02-install.md), [03 Your first project](03-first-project.md) | The idea, the install path for your tool, a first run end to end |
| **2. A new project** | [04 From request to brief](04-from-request-to-brief.md), [05 From brief to backlog](05-from-brief-to-backlog.md), [06 Deliver and follow](06-deliver-and-follow.md) | Questions, answers and the brief; PRD, specs, backlog and test cases; hand-off, tracking and the pages to review |
| **3. Changes and new sources** | [07 Open a change](07-open-a-change.md), [08 Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md), [09 Big changes in releases](09-big-changes-in-releases.md), [10 A new source midway](10-new-source-midway.md) | What to do when something already built changes, or new material arrives |
| **4. Examples and recovery** | [11 Scenarios: a project](11-scenarios-project.md), [12 Scenarios: a change](12-scenarios-change.md), [13 When something went wrong](13-when-something-went-wrong.md) | Worked situations with real output, and how to recover |
| **5. Reference** | [14 Artifact reference](14-what-each-step-produces.md), [15 Flow and step matrix](15-flow-step-matrix.md), [16 Command reference](16-command-reference.md), [17 Traceability and memory](17-traceability-and-memory.md) | Every file, every command, how items link and how search works |
| **Appendix** | [18 Integrations](18-appendix-integrations.md), [19 Security and administration](19-appendix-security-admin.md), [20 Customization and team](20-appendix-customization-team.md) | Claude Code, Codex and Kilo Code in detail; IT and security; themes and team use |

New words (gap, brief, health, genesis) are explained in the [glossary](01-what-is-ignite-sentinel.md#glossary). Back to the [README](../README.md).

**Next:** [What is Ignite Sentinel](01-what-is-ignite-sentinel.md)
