# When something went wrong

## When to use this page

Use it after a mistake or a refusal: a command stopped and printed an error, a wrong file went in, a wrong answer was applied, someone edited a file by hand, or a file is missing. Each case says what happened, what to ask, what to run and what to check.

The rule behind all of them is the same: fix the cause through the command that owns it, never by patching a generated file. A refusal is not a failure of the tool. The command checked something and stopped before it wrote anything.

The example is **ALTA_PROV**, the made-up supplier registration project of [From request to brief](04-from-request-to-brief.md). Commands are written in chat form. In a terminal, prefix them with `python -m sentinel`; in Codex and with the plugin, with `sentinel `. Every output on this page comes from a real run in an empty folder (Sentinel 0.41.0); where a path is shortened, it says so.

## Ask it like this

| You say | Section |
|---|---|
| "The assistant stopped. What should I do next on ALTA_PROV?" | [A command refused](#a-command-refused) |
| "I loaded the wrong first request. Replace it with ../compras/the-right-request.md." | [A wrong file was ingested](#a-wrong-file-was-ingested) |
| "The file F-05 was loaded by mistake. Stop using it." | [A wrong file was ingested](#a-wrong-file-was-ingested) |
| "The client sent the request as a PDF. Load it." | [Loading files went wrong](#loading-files-went-wrong) |
| "I dropped five files in 1_sources and the scan stopped (or missed some)." | [A scan stopped on one file](#a-scan-stopped-on-one-file) |
| "This workspace is from an old Sentinel. Move it." | [An old workspace must be migrated](#an-old-workspace-must-be-migrated) |
| "The answer to the question about users was wrong. Reopen it: the premise was false." | [A wrong answer was applied](#a-wrong-answer-was-applied) |
| "The client's answer did not close the question, or closed one it should not have." | [A wrong answer was applied](#a-wrong-answer-was-applied) |
| "The brief still asks for its settings" or "Maturity says BLOCKED but nothing failed." | [The brief, an export or the knowledge base surprised you](#the-brief-an-export-or-the-knowledge-base-surprised-you) |
| "Someone edited a file by hand. Check the health of ALTA_PROV." | [Someone edited a generated file by hand](#someone-edited-a-generated-file-by-hand) |
| "The brief is gone. Write it again." | [A file was deleted or is corrupted](#a-file-was-deleted-or-is-corrupted) |
| "The backlog won't run. Why, and what do I do?" | [Health is DIRTY](#backlog-quality-and-refinement-refuse-while-health-is-dirty-exit-4) |

## A command refused

**When this happens.** The assistant stopped and told you it cannot do something.

**Tell the assistant:** "What should I do next on ALTA_PROV?"

**You'll see:** One next step, with the reason.

```text
/next ALTA_PROV
```

**What it means:** A refusal prints two lines on standard error, in the language of the workspace: `sentinel error: ...` says what is wrong, and `next step: ...` says what to run. When the step is a command, the line ends with `(skill: ...)`: the assistant loads that skill before it tries again, because the skill holds the exact format of the file the command reads. The exit code tells you which kind of refusal it is:

<!-- Diagram source: user_guide/images/gate-refused.mmd (re-render with tools/render_doc_diagrams.py) -->
![What to do for each exit code: 2 fix the command line, 3 fix the input, 4 run the missing step, 5 read the verdict, 6 wait, 1 report a bug.](images/gate-refused.svg)

| Code | What it means | Common causes | What to do |
|---|---|---|---|
| 2 | The command line is wrong. Printed by the argument parser, with its usage lines (for a mistyped option: `unrecognized arguments: ...`) and without `next step:`. | A required option is missing (`--set` on `/story-status`, `--source` on most commands, `--artifact`); a value outside the list; two `/split` or `/prototype` modes at once. | Fix the command; see the [command reference](16-command-reference.md). |
| 3 | The input is wrong. Nothing was written. | A `--source` or `--override` file that does not exist, or a folder; a file that is not UTF-8 or not a supported format; an invalid project id; a story id that does not exist, an illegal story move or a status that is not on the list; an agent file with a quote that is not word for word; options that belong together used alone (`/gaps --disposition` without `--id`, `/prototype --trace` without `--source`); a disposition on a checklist question; a damaged `state.json`; a damaged workspace file. | Fix what the message names and run again. A path is read from the folder you run Sentinel from. |
| 4 | A step is missing first. | No workspace yet; anything that needs the request before `/ingest`; `/specs` while maturity is `BLOCKED`; `/backlog`, `/quality` or `/refine-backlog` while health is `DIRTY`; `/story-status` before `/backlog`; `/quality` before any story (`Cannot generate quality artifacts without backlog user stories.`); `/export --final` with pending marks; an export of a document that was not generated yet; `/split --confirm` without a proposal; a strict gate in `sentinel.config.yaml`; a second `/ingest` of the first request. | Do the step the message or `/next` names. |
| 5 | A check gave an unfavourable verdict. The full result is still printed. | `/validate` is not `VALID`; `/doctor` is not `PASS`. | Read the findings. To go ahead on purpose, record cited decisions with `/validate ALTA_PROV --override PATH`: your reason is kept and the verdict is not faked. |
| 6 | Another command is working on the same project. | A second chat or terminal runs a command on the same workspace. | Wait for it and run again (the wait is 10 seconds by default); see [the workspace lock](19-appendix-security-admin.md#the-workspace-lock). |
| 1 | An unexpected error with a traceback. | A genuine bug. | Keep the text and report it. |

The full table is in [exit codes](16-command-reference.md#exit-codes), and the conditions per command are in the [gate matrix](16-command-reference.md#gate-matrix). Read the code with `echo $?` (Unix shells) or `$LASTEXITCODE` (PowerShell). Over MCP and in the plugin, the assistant sees the same text.

**How you know it worked.** The step you retried runs, and `/next` moves on. If the same refusal comes back after you did the step, ask for the full status and read the question counts: a question you thought closed may only be answered, not confirmed.

```text
/status ALTA_PROV --full
```

**Do not retry hoping for a different answer.** Every refusal names a missing step; do that step.

## Scenario 4: A command refuses, and how to recover

You asked for something and the assistant stopped. This scenario shows each kind of refusal as it really reads, what it means, and the one thing to do. Three questions always help: "What should I do next?", "What's the status?" and "Give me the full status." The first gives the one next step; the second leads with the verdict and what blocks it; the third adds the details.

```text
/next ALTA_PROV
/status ALTA_PROV
/status ALTA_PROV --full
```

### The refusals follow the language of the workspace

Sentinel writes the refusal in the language of the project (`project_language` in `/status`). The same refusal as the one in the specs case below, in a workspace whose request is in Spanish:

```text
sentinel error: No se puede generar specs mientras la madurez de los requisitos está BLOQUEADA por GAP-USERS, GAP-ACCEPTANCE, GAP-BRIEF-PROFILE. Confirmá los ajustes del brief (GAP-BRIEF-PROFILE): corré /brief ALTA_PROV --profile UI --genesis greenfield. Cerrá GAP-USERS, GAP-ACCEPTANCE con las respuestas del cliente: corré /resolve-gaps ALTA_PROV --source ANSWERS.
next step: Corré /brief ALTA_PROV --profile UI --genesis greenfield, y después /resolve-gaps ALTA_PROV --source ANSWERS, y después /specs ALTA_PROV. (skill: sentinel-project-brief)
```

The finding lines that `/health`, `/status`, `/next` and `/validate` print follow the same language, and so does the header of a refusal that lists several findings (`No se puede correr /backlog mientras la salud del proyecto está DIRTY. Hacé esto en orden:`). In a Spanish workspace the `findings`, `warnings` and `health_blockers[].finding` of the JSON hold Spanish text too (the keys stay the same, and there is no English copy next to them). Command names, ids and file names stay as they are. This holds for every refusal, in both directions: an unknown story id, an illegal story move, a folder passed as `--source` or an unknown change id are Spanish in a Spanish workspace and English in an English one. A refusal that comes before the request is loaded has no language to follow yet and is written in English. Known limit: this includes an invalid project id (`invalid PROJECT_ID 'alta prov': use 1-64 letters, digits, '_' or '-', starting with a letter or digit (for example ALTA_PROV)`) and every `/setup` message: there is no workspace yet, so no language to follow. The next step or the example in the message is the fix.

### Nothing is there yet (exit 4)

**Tell the assistant:** "Show me the status of ALTA_PROV." (before creating it) or "Write the specs." (before loading a request)

**You'll see:** The assistant says the project does not exist and offers to create it, or that no request is loaded yet and asks for the first file.

**What it means:** Do what it says: create the project, then load the first file. Anything that needs the request refuses with exit 4 until `/ingest` has run: `/specs`, `/export --artifact gaps --format interview`, `/gaps --top`. The one exception is `/maturity`: before `/ingest` it does not refuse, it answers `BLOCKED` with an empty list of blockers.

```text
/status ALTA_PROV
```

```text
sentinel error: Workspace not found: ALTA_PROV. Run /init ALTA_PROV first.
next step: Run /init ALTA_PROV first. (skill: sentinel-discovery)
```

```text
/export ALTA_PROV --artifact gaps --format interview
```

```text
sentinel error: 2_work/gaps.md is missing, so gaps cannot be exported: it was not generated yet.
next step: /ingest ALTA_PROV --source PATH (skill: sentinel-discovery)
```

```text
/specs ALTA_PROV
```

```text
sentinel error: Cannot generate downstream artifacts before /ingest creates discovery artifacts.
next step: Run /ingest first. (skill: sentinel-discovery)
```

A second request is also refused: it would replace the first one and reopen every answered question (exit 4). Add the file as a later source, or replace the first one on purpose (see [A wrong file was ingested](#a-wrong-file-was-ingested)):

```text
sentinel error: ALTA_PROV already has its primary requirement (request_alta_en.md); a second /ingest would replace it and reopen every answered gap.
next step: To add this file, run /sync ALTA_PROV --source ../compras/request_alta_en.md. To replace the primary requirement on purpose, run /ingest ALTA_PROV --source ../compras/request_alta_en.md --replace.
```

### The specs refuse because questions are still blocking (exit 4)

**Tell the assistant:** "Write the specs for ALTA_PROV."

**You'll see:** A refusal: the requirement maturity is blocked. A blocking question is open, or the brief settings were never confirmed. The message names both and the commands that close them.

**What it means:** There is no way around a blocking question. Confirm the brief settings (the assistant suggests them from the request; check them first), then send the client the interview script and process the answers ([From request to brief](04-from-request-to-brief.md#the-client-sent-answers)).

```text
/specs ALTA_PROV
```

```text
sentinel error: Cannot generate specs while requirement maturity is BLOCKED by GAP-USERS, GAP-ACCEPTANCE, GAP-BRIEF-PROFILE. Confirm the brief settings (GAP-BRIEF-PROFILE): run /brief ALTA_PROV --profile UI --genesis greenfield. Close GAP-USERS, GAP-ACCEPTANCE with the client's answers: run /resolve-gaps ALTA_PROV --source ANSWERS.
next step: Run /brief ALTA_PROV --profile UI --genesis greenfield, then /resolve-gaps ALTA_PROV --source ANSWERS, then /specs ALTA_PROV. (skill: sentinel-project-brief)
```

`/next` gives the first of those steps alone, with the command to copy.

### `/backlog`, `/quality` and refinement refuse while health is DIRTY (exit 4)

**Tell the assistant:** "Update the backlog."

**You'll see:** A refusal that says why and what to do, with the first step to run. The guard does not trust a stored value: at that moment it computes the state of the workspace and refuses if any finding that blocks is there right now (exit 4, with the next step). The 19 findings that block are in the tables below and in the next section; `/health` lists them, and the refusal says which fix goes with each. A node that is only waiting to be indexed never stops these commands.

| Finding | Fix |
|---|---|
| `Blocking gaps remain open.` | Answer them (`/resolve-gaps`), or decide a late change (`/gaps --id GAP-CHG-... --disposition accepted` or `rejected`). |
| `knowledge changed after ... were generated` | Regenerate what it names, in the order it gives: for example `/specs`, then `/backlog`. |
| `Semantic change EVT-nnn may invalidate downstream trace links` | Rebuild the documents, or record your review (below). |
| `Backlog contains Stale stories after source changes: US-001.` | Review each story and move it back with `/story-status ALTA_PROV --story US-001 --set Draft` (or `Ready`). Regenerating the backlog does not clear it. The refusal appears at once, without running `/health` first. |
| `Open implementation feedback blocks DoD for US-001 (1).` | Record the decision on each finding with a new `/implementation-feedback` file (same id, status resolved); in a release, `/implementation-feedback ALTA_PROV --release rN --source FILE`. This blocks the backlog, the quality check and the refinement on purpose. Feedback recorded in a release blocks that release, not the project. |

`CHG-nnn is not indexed in memory.` is not in this table on purpose: it does not block. It is a `pending` line (see [What a health line means](#what-a-health-line-means-blocks-warns-or-is-pending)): `/reindex ALTA_PROV` clears it, usually because the local memory was lost (a moved or cloned workspace). One case `/reindex` does not clear: see [A wrong file was ingested](#a-wrong-file-was-ingested).

Never edit a file to silence a finding.

**Something changed upstream.** Real case: after the client's third round of answers, `/specs` had been generated before the answers reached the brief. Health was `DIRTY`, and `/backlog` stopped:

```text
/backlog ALTA_PROV
```

```text
sentinel error: Cannot run /backlog while project health is DIRTY: knowledge changed after prd.md, specs.md were generated. Run /specs, then /backlog.
next step: Run /specs, then /backlog. (skill: sentinel-specs)
```

Run what it says. When the specs are regenerated, `/backlog` runs: regenerating the backlog is what clears the finding. `/quality` and `/refine-backlog` keep refusing until it has. The same refusal follows `/resolve-gaps` when its answers recompiled the brief after the specs were generated. Answers that moved no gap (for example an answer under an id that is not in `gaps.md`) mark nothing stale. `/next` names the first command of the list:

```json
{
  "key": "health",
  "title": "Regenerate what the change made stale",
  "text": "Health is DIRTY, so /backlog, /quality and /refine-backlog refuse until this is done. Knowledge changed after prd.md, specs.md were generated. Run /specs, then /backlog.",
  "command": "/specs ALTA_PROV",
  "skill": "sentinel-specs"
}
```

When `/specs` has run and only the backlog is left to regenerate, `/backlog` is allowed to run (it clears that finding itself), and `/next` says so instead of saying that everything refuses (real output):

```json
{
  "key": "health",
  "title": "Regenerate what the change made stale",
  "text": "Health is DIRTY, but only with what /backlog clears itself: /backlog runs now; /quality and /refine-backlog wait until it finishes. Knowledge changed after BACKLOG.md was generated. Run /backlog.",
  "command": "/backlog ALTA_PROV",
  "skill": "sentinel-backlog"
}
```

`/next` names the health step whenever `/status` says `DIRTY`, whatever the blocking finding. When nothing blocks, `/next` names the real next step of the flow and adds the key `pending` if something waits (below).

**Several findings at once.** The refusal numbers each finding with its fix, in the order to do them (an open blocking gap first, stale stories before the regeneration). Real case: an open finding from the delivery team and a new round of answers:

```text
sentinel error: Cannot run /backlog while project health is DIRTY. Do these in order:
1. Open implementation feedback blocks DoD for US-001 (1). Record the decision on each finding with /implementation-feedback ALTA_PROV --source FILE (same id, status resolved).
2. Knowledge changed after prd.md, specs.md, BACKLOG.md, implementation_readiness.json were generated. Run /specs, then /backlog.
next step: Run /implementation-feedback ALTA_PROV --source FILE, then /specs, then /backlog. (skill: sentinel-implementation-feedback)
```

For `/quality` the list ends with a last item, `3. Run /quality again.` After the feedback was resolved with a new file, `/specs` and `/backlog` ran and `/health` was `CLEAN` again. With one finding, the refusal is a single line, for example: *Blocking gaps remain open. Decide the late change: run /gaps ALTA_PROV --id GAP-CHG-... --disposition accepted|rejected. Then run /backlog again.* Right after a command that wrote, `state.json` holds the computed health as a cache; the guards never read it, so a stale `DIRTY` with no finding behind it does not stop anything.

**The note changed the meaning of something.** A note loaded with `/sync` used words that signal a change of meaning ("now", "instead", "out of scope"). `/health`, `/next` and `/backlog` name the change and the two ways out:

- Something downstream has to change: run `/brief`, then `/specs`, then `/backlog`; regenerating them after the change clears the finding.
- Nothing has to change: record your review with a short reason.

A later `/sync` without those words does not clear it, and neither does a note in plain prose: only a regeneration that applied the change, or your recorded review, does.

```text
/sync ALTA_PROV --source ../compras/minutes_committee_en.md --kind meetings
/backlog ALTA_PROV
```

```text
sentinel error: Cannot run /backlog while project health is DIRTY: Semantic change EVT-006 may invalidate downstream trace links (targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, REQ-001). Review the targets, then run /brief, then /specs, then /backlog. If nothing downstream has to change, record the review instead with /trace ALTA_PROV --reviewed EVT-006.
next step: Run /brief, then /specs, then /backlog. (skill: sentinel-project-brief)
```

**Tell the assistant:** "I checked with the Product Owner: nothing downstream changes. Record the review of EVT-006."

**You'll see:** The change, how many links you marked as reviewed (14), and health clean.

```text
/trace ALTA_PROV --reviewed EVT-006 --reason "Checked with the Product Owner: nothing downstream changes."
```

```json
{
  "event_id": "EVT-006",
  "reviewed_links": 14,
  "at": "2026-11-28T21:12:34+00:00",
  "reason": "Checked with the Product Owner: nothing downstream changes.",
  "health": "CLEAN"
}
```

Use the id that `/health` names (`EVT-nnn` for a note loaded with `/sync`). Any other id is refused (exit 3): `sentinel error: CHG-001 is not the change waiting for review; /health names EVT-006.`, with the next step `Run /trace ALTA_PROV --reviewed EVT-006.`

**How you know it worked.** `/health ALTA_PROV` no longer reports the knowledge change, and `/backlog` and `/quality` run.

### What a health line means: blocks, warns or is pending

Every line that `/health` can print has a class, and the five screens (`/status`, `/next`, `/validate`, `/health` and the guard of `/backlog`, `/quality` and `/refine-backlog`) read the same result, so they agree on it:

| Class | What it does | Examples |
|---|---|---|
| **Blocks** | `health` is `DIRTY`; `/backlog`, `/quality` and `/refine-backlog` refuse (exit 4); the `/status` verdict lists it as a blocker; `/next` names its step. | `Blocking gaps remain open.`, `Knowledge changed after ...`, `Open implementation feedback blocks DoD ...`, `US-001 has no parent trace.`, `Metric without explicit source detected in note.md.`, `Backlog contains Stale stories ...` |
| **Warns** | Listed in `warnings`; nothing refuses (except a drift line under `drift_gate.strict`, which blocks: see below). | A hand edit of a generated file, a derived file that may have drifted, a story replaced while in progress, a Stale story of a change |
| **Pending** | Listed in `pending` (the key is there only when something waits); health stays `CLEAN` and nothing refuses. The line says which step finishes it. | `NOTE-003 is not indexed in memory.` (run `/reindex ALTA_PROV`), `Nothing has been ingested yet.` (a project just created: run `/ingest`) |

The 19 findings that block, grouped by what clears them: open gaps (`/resolve-gaps`, `/gaps`), including an open "replace or complement?" question that holds rules (`Coverage question GAP-COV-... is open: rules ... are pending its decision.`; `/backlog` still runs then and marks the stories it holds `blocked_by`, while `/quality` and `/refine-backlog` wait); stale documents and semantic changes (regenerate, or `/trace --reviewed`); stale stories (`/story-status`); open implementation feedback (`/implementation-feedback`); and the integrity findings: a metric with no source, a path outside the workspace or missing, a raw input without its seeds, log or lens review, a story with no parent trace, a criterion with no parent story, a requirement with no downstream trace, a story that is not in an epic, a backlog privacy finding, a strict needs-context check and a strict knowledge-base lookup check (`needs_context_gate.kb_strict`). With `drift_gate.strict: true` in `sentinel.config.yaml`, a derived file that drifted or cannot be verified blocks too, and its step is the command that regenerates that file: `/specs` when the brief changed after the specs, `/backlog` when the specs changed after the backlog (`/backlog` runs to clear its own drift).

Real result, in a project whose backlog was written, after a note with a metric and no source was dropped into `3_deliverables/specs`:

```text
/quality ALTA_PROV
```

```text
sentinel error: Cannot run /quality while project health is DIRTY: Metric without explicit source detected in note.md. Fix it with the command that owns that artifact (never by hand); /health ALTA_PROV lists it. Then run /quality again.
next step: Run /health ALTA_PROV, then /quality. (skill: sentinel-health)
```

`/status`, `/health`, `/validate` and `/next` say the same: `DIRTY`, the same finding and the same step. When the cause is gone, all say `CLEAN`.

A node that is not in the memory index is only pending. Real result of `/health` for the project above after a node `NOTE-003` was added to the graph and not indexed:

```json
{
  "verdict": "CLEAN",
  "findings": [],
  "warnings": [],
  "pending": ["NOTE-003 is not indexed in memory."]
}
```

`/next` keeps naming the real next step and adds the same `pending` list; `/validate` adds one warning, `pending: NOTE-003 is not indexed in memory. Next step: /reindex ALTA_PROV.` (in a Spanish workspace, `pendiente: ...`). After `/reindex ALTA_PROV` the key `pending` is gone.

### A story move or a story id is refused (exit 3)

**Tell the assistant:** "Mark US-001 as done." or "Mark US-009 as ready."

**You'll see:** The move from Draft to Done is not allowed; or the story does not exist, and the message lists the stories that do.

**What it means:** Stories move one step at a time, and `In Review` comes before `Done`:

| From | Allowed next |
|---|---|
| Draft | Ready, Blocked, Stale |
| Ready | Draft, In Progress, Blocked, Stale |
| In Progress | In Review, Blocked, Stale |
| In Review | In Progress, Done, Blocked, Stale |
| Done | Stale |
| Blocked | Draft, Ready, In Progress, Stale |
| Stale | Draft, Ready, Blocked |

```text
/story-status ALTA_PROV --story US-001 --set Done
```

```text
sentinel error: Illegal story transition: Draft -> Done. From Draft you can move to: Ready, Blocked, Stale.
next step: /story-status ALTA_PROV --story US-001 --set Ready or /story-status ALTA_PROV --story US-001 --set Blocked or /story-status ALTA_PROV --story US-001 --set Stale (skill: sentinel-backlog)
```

The refusal lists the states the story can move to from where it is, as ready-to-run commands. A Definition-of-Ready or Definition-of-Done refusal (exit 4) ends with `next step: /quality ALTA_PROV`, the command that shows which items are missing.

```text
/story-status ALTA_PROV --story US-009 --set Ready
```

```text
sentinel error: Story does not exist: US-009. Known stories: US-001.
next step: /backlog-status ALTA_PROV (skill: sentinel-backlog)
```

A status that is not on the list is refused the same way: `Invalid story status 'Banana'. Allowed: Draft, Ready, In Progress, In Review, Done, Blocked, Stale.` Before the backlog exists, the same command is a missing step (exit 4): `Story does not exist: US-009. Run /backlog before /story-status.`

By default, a move to Ready or Done that misses Definition-of-Ready or Definition-of-Done items goes through with warnings that read `DoR missing: ...`. If the project is set to a strict gate (`backlog_gate: strict: true` in `sentinel.config.yaml`), the move is refused with exit 4 and lists what is missing: acceptance classifications, the implementation readiness score, a human owner. Fix them upstream (usually a gap or missing domain context), regenerate the backlog if needed, then move the story again. In the real run below, the threshold was raised to 1.5 so that a story with the score 1.00 fails:

```text
sentinel error: DoR gate blocks Ready: Implementation readiness must be Ready With Domain Evidence and score >= 1.50; current score is 1.00.
```

Three more cases of the same family:

- **A story already Done.** Done moves only to `Stale`; asking for `Done` again is refused (exit 3) like any illegal move. Work that reopens a finished story is a change: mark the story `Stale` and let the change bring it back.
- **`--evidence "..."` or another placeholder.** Refused (exit 3): `--evidence` takes a real file path.
- **Evidence is recorded only if the move is accepted.** With `backlog_gate.strict: true`, a move to `Done` refused for its Definition of Done copies and traces nothing: the story keeps its status and the `--evidence` file is not stored. Fix the missing items and run the same move again with the evidence.

A story that is `Stale` stops `/backlog`, `/quality` and `/refine-backlog` at once (the guard computes it; you do not need to run `/health` first), including a project story that a change marked `Stale`. Review it and move it back with `/story-status ALTA_PROV --story US-001 --set Draft`.

### A file the agent wrote was rejected (exit 3)

**Tell the assistant:** "Add the gap about duplicate suppliers, quoting the request."

**You'll see:** A refusal: the quote is not found word for word in the raw input. An agent must cite real text, never invent it. For a prototype trace, the refusal names the element and the exact text it must quote. Every reason is listed and nothing was stored.

**What it means:** Fix all of them and submit again. Never paraphrase a quote to get past the check: shorten it to the exact words in the source, or drop the finding.

```text
/annotate ALTA_PROV --source ../compras/annotate_bad_quote_en.json
```

```text
sentinel error: GAP-SUPPLIER-DUPLICATES: the evidence quote is not found verbatim in the raw input. An agent must cite real text, never invent it.
```

### Another prerequisite is missing (exit 3 or 4)

**Tell the assistant:** "Confirm the release split." (no proposal yet) / "Draw the diagrams." (no brief yet) / "Export the design context request." (nobody asked for it yet) / "Export the PRD as final." (marks still pending) / "Add everything in ../compras." (a folder) / "Validate, with the decisions in decisions.json." (the file is not there)

**You'll see:** Each time, a plain statement of what is missing and, in most cases, the step to run.

**What it means:** Run the step the assistant names. All of these are real messages:

```text
sentinel error: /split --confirm needs a stored proposal; run /split --propose first
```

```text
sentinel error: /view diagrams needs the brief: workspaces/_own/projects/ALTA_PROV/3_deliverables/brief/project-brief.md does not exist.
next step: Run /brief ALTA_PROV first. (skill: sentinel-project-brief)
```

```text
sentinel error: 2_work/context_requests/design_context_request.md is missing, so context-request cannot be exported: it was not generated yet.
next step: /context-request ALTA_PROV --domain design (skill: sentinel-domain-request)
```

```text
sentinel error: /export --final refused: 17 pending marks remain in the prd. Close them (or export without --final to get a marked draft).
```

```text
sentinel error: --source must be a file, not a folder: ../compras
next step: Pass the file itself.
```

That is what `/ingest --source ../compras` answers. `/sync --source ../compras`, which is what "add everything in ../compras" asks for once the project is running, answers (exit 3):

```text
sentinel error: --source must be a file, not a folder: ../compras
next step: Pass one file at a time (a file from outside the workspace with --kind KIND), or drop the files in 1_sources/<kind>/ and run /sync without --source: it registers the new or modified ones.
```

```text
sentinel error: --override file not found: ../compras/nofile.json
next step: Check the path; it is read relative to the folder you run Sentinel from (C:\...\w1).
```

```text
sentinel error: /prototype --trace needs --source TRACE.json (written with the sentinel-prototype-trace skill)
```

(The folder in the `--override` message is shortened.) For a folder of new files, drop them into the kind folders of `1_sources/` (for example `1_sources/meetings/`) and ask to scan instead: `/sync` without `--source` registers new or modified files in place, with no copy.

### The workspace only holds a change (exit 4)

A workspace that holds only changes has no project brief, no project specs and no project backlog. The commands that need them refuse and name the form that takes `--change`. The refusals of each command are on [Consolidate and deliver a change](08-consolidate-and-deliver-a-change.md#3-specs-and-prd-of-the-change) (`/specs`, `/backlog`, `/quality`, `/brief`, `/maturity`) and [what you can look at and send](08-consolidate-and-deliver-a-change.md#what-you-can-look-at-and-send) (`/view`, `/export`); [Open a change](07-open-a-change.md) opens the change they need. When every change is closed, `/next` says *Open a new change* and names `/ingest ALTA_PROV --source PATH --change`. Two situations in the split of a change confuse:

- **`/split --move` and `--close` with `--change` do work.** They are refused only when their own prerequisite is missing, which is the ordinary gate (exit 4), not a "not available" refusal:

  ```text
  /split ALTA_PROV --move --unit X --from r1 --to r2 --reason r --ba a --tech t --change CHG-001
  ```

  ```text
  sentinel error: /split --move needs a confirmed series; run /split --confirm first
  ```

  Confirming needs a stored proposal (`/split --propose` first), and `--close` needs `--ba` and `--tech` (exit 3).
- **A warning can say "split" while the assessment says "no split".** When the border of a change adds a new role, `/next --change` carries a warning that asks the BA to decide: split the change, or keep it as one. The split assessment is a separate check of size and signals, and it can answer that no signal is lit (`"recommendation": "no_split"`, `"why": ["no split signal lit", ...]`). Both are true: the warning asks for your decision, the assessment informs it. [Big changes in releases](09-big-changes-in-releases.md) shows both outputs in one run.

### The change is closed (exit 4)

A closed change is read-only, and so are its own sources. A mutating command with `--change CHG-001`, or a change to one of its rows, is refused:

```text
sentinel error: CHG-001 is closed (2026-12-10): read-only
sentinel error: F-07 is a source of CHG-001, which is closed (2026-12-10): read-only
```

Nothing is wrong: the close froze them on purpose. New work on the same area goes into a new change ("Open a change for ALTA_PROV: ..."); a row that lives in the project's own folders stays editable. To hand the change's brief out again, ask for its export: `/export ALTA_PROV --artifact brief --change CHG-001` gives the copy sealed at close, byte for byte. If that sealed file is missing or was edited, the export refuses rather than re-render it. A change whose close recorded no hash (an earlier version closed it) gets its copy marked `verified: false`. See [closing a change in page 08](08-consolidate-and-deliver-a-change.md#5-quality-of-the-change-stories).

What still works on a closed change: `/status`, `/next` (key `closed`), `/view` and `/validate` with `--change CHG-001`, and the sealed `/export --artifact brief`. A second `/change --close CHG-001` answers `CHG-001 is already closed (DATE): it is read-only` (exit 4).

### Closing a change is refused (exit 3 or 4)

**Tell the assistant:** "CHG-001 is done: close it, I am María."

**You'll see:** A refusal that lists every unmet gate of the close at once, each with the command that fixes it; the `next step:` line is the first of those commands. Nothing is sealed or moved. Its shape (the ids vary):

```text
sentinel error: CHG-001 cannot be closed: 2 unmet condition(s). quality: there is no current quality audit of the stories (run /quality ALTA_PROV --change CHG-001) | impact: impact cells still pending: F-03:brief/4.2 (run /sources ALTA_PROV --id F-03 --cell brief/4.2 --mark reviewed --reason "TEXT")
```

**What it means:** Run each listed command (replace `TEXT` with your reason: a placeholder reason is refused) (the five gates and their fixes are in [page 08](08-consolidate-and-deliver-a-change.md#5-quality-of-the-change-stories)), then close again. The other refusals of the close:

| Refusal | Exit | Fix |
|---|---|---|
| `--close takes a change id (CHG-NNN), not 'CHG-1'` (in the workspace language) | 3 | Use the id `/status ALTA_PROV` lists |
| `/change --close needs --by NAME: who closes the change` (an empty `--by`, or a placeholder such as `...`) | 3 | Give the real name of the person who closes it; nothing is written before the refusal |
| `CHG-009 is not an open change of ALTA_PROV`, with the known changes as next step | 4 | Use one of the ids it lists |
| A governed file of the change was edited by hand (named in the refusal) | 4 | Run the command the refusal names (`/gaps`, `/brief` or `/specs` with `--change CHG-001`), carry the edit through `/resolve-gaps --change` if you still need it, then close again |
| `CHG-001 is not closed: the project backlog already has US-003.md; nothing moved` | 4 | A story file with the same name is already in `3_deliverables/backlog/`; settle that file, then close again |

`/next --change` proposes `/change ALTA_PROV --close CHG-001 --by "..."`: replace `"..."` with the real name, because the command with the placeholder is refused.

**A hand edit inside the change blocks the close.** The change's own questions, brief, PRD and specs (`4_changes/CHG-nnn/2_work/gaps.md`, `.../3_deliverables/brief/project-brief.md`, `.../prd/`, `.../specs/`) are governed like the project's. After a hand edit, `/health` warns about the file, and `/change --close` is refused (exit 4) naming it, with the command that owns it as the next step (`/gaps`, `/brief` or `/specs` with `--change CHG-001`). That command rewrites the file from the governed state and keeps the edited text in `.sentinel/cache/hand_edits/`; carry anything you still need through `/resolve-gaps --change`, then close again.

### A release command is refused, or a closed release is not stopped (exit 3 or 4)

**Tell the assistant:** "Build the specs of release r1." / "What is next for r1 of CHG-001?"

**You'll see:** One of these refusals, each with the command to run:

| Refusal | Exit | What it means |
|---|---|---|
| `--release needs a confirmed release series; run /split --confirm first` | 4 | The project has no confirmed series yet ([page 09](09-big-changes-in-releases.md#3-confirm-it)). For a change: `this needs a confirmed release series; run /split --confirm first`. |
| `'x' is not a release id (r<N> or r<N>.<M>)` | 3 | Write the release as `r1`, `r2.1`. |
| `r9 is not a release of the confirmed series`, next step `Run /next ALTA_PROV --release r1.` | 3 | Use a release of the series; `/view ALTA_PROV --artifact release-guide` lists them. |
| `--release with --change exists for /specs and /backlog; for the rest run /next ALTA_PROV --change CHG-001` | 3 | `/next`, `/status`, `/validate` and `/quality` take `--change` or `--release`, never both. For a change, `--change` alone already covers its releases. |

A closed release of a project is read-only, like a closed change. After `/split ALTA_PROV --close r1`, `/specs`, `/backlog`, `/story-status`, `/quality`, `/trace` and `/implementation-feedback` with `--release r1` are refused (exit 4):

```text
sentinel error: r1 is closed (2026-12-10): it is read-only; /specs does not change it
next step: /status ALTA_PROV --release r1
```

Nothing is wrong: the close froze it on purpose. `/status`, `/view`, `/health`, `/validate` and `/next` with `--release r1` still work, and `/next` answers `Release r1 is closed` (key `release_closed`, command `/status ALTA_PROV --release r1`). New work goes to an open release (`/split --move`) or into a change. Under `--release`, the text of `/next` carries `--release` like its `command`.

### The validation or the installation check is not green (exit 5)

**Tell the assistant:** "Validate ALTA_PROV."

**You'll see:** Invalid, with a finding. Here the backlog exists without its quality audit, because the quality check was never run.

**What it means:** Invalid is a structural problem. Fix each finding with the step that owns it and validate again. Advisory warnings about thin content do not change the verdict. `--override PATH` takes a file of cited `DEC-*` decisions; it records your reasons, and it does not turn the verdict green. For the installation check, fix what it lists; a missing optional extra is only a `WARN` and keeps `PASS`.

```text
/validate ALTA_PROV
```

```text
verdict: INVALID
findings: Backlog exists without backlog_readiness_audit.
```

That is the start of the result (abridged): the real output continues with `semantic_quality` for each document and the advisory warnings, and ends with exit code 5. Run `/quality ALTA_PROV` and validate again.

### The workspace is busy (exit 6)

Only one command runs at a time per project. A second one waits (10 seconds by default; `SENTINEL_LOCK_TIMEOUT` changes it) and then stops with a message naming the command that holds the project. Nothing was changed. Wait and try again. Real message, with a short wait:

```text
sentinel error: Workspace ALTA_PROV is busy: /backlog (pid 721204) since 2026-11-28T17:59:22 holds it (waited 2 s).
next step: Wait for /backlog to finish, then run this command again.
```

The lock belongs to the operating system, so a command that crashed never leaves it behind.

### A command takes too long

A command such as `/ingest`, `/brief`, `/sync` or `/reindex` normally ends in seconds to a minute, even with the optional LanceDB index installed. If one has run for several minutes with no output, the step that stalled is almost always the search index (LanceDB) on a machine with very little free memory. A hang was not reproduced in the tests of 0.43.0 (sixteen full runs, some under a memory cap, eight at the same time), so treat this as a precaution, not a known defect. What to do:

1. **Stop it.** Press Ctrl+C in the terminal; if it does not end, close the terminal or end the `python` process in the Task Manager. In an agent session, interrupt the command.
2. **Run it again with the JSON index.** In PowerShell: `$env:SENTINEL_MEMORY_BACKEND = "json"`, then the same command. (Linux or macOS: `export SENTINEL_MEMORY_BACKEND=json`.) The variable lasts for that terminal window.
3. **Know what you give up.** With the JSON index, `/retrieve` and the packs lose the vector candidates (semantic retrieval): the search is lexical over the full JSON index. The traceability, the quotes and the results of the commands are the same; the search is slower on a very large workspace. [When memory runs in degraded mode](17-traceability-and-memory.md#when-memory-runs-in-degraded-mode) shows the real `/doctor` and `/health` in that mode.
4. **Come back later.** When the machine has memory again, close that terminal (or remove the variable) and run `/reindex PROJECT_ID` to rebuild the index.

**The lock file.** A command you stopped may leave `workspaces/<client>/projects/<PROJECT_ID>/.sentinel/cache/lock` behind, with the old command named in it. The file is not the lock: the lock belongs to the operating system and is released when the process ends, so there is nothing to clear and the next command runs. If the next command still stops with exit 6 ("Workspace ... is busy"), the old process is still alive: read the pid in the message, end that process, and run the command again. Do not delete the file to "release" it; deleting it releases nothing ([The workspace lock](19-appendix-security-admin.md#the-workspace-lock)).

### `/setup` refusals (exit 3 and 4)

`/setup --semantic-memory` is the one command that may use the network (it downloads a model). It refuses with exit 4 when the Python package it needs is missing, and the next step is the install command to run with the same Python that runs Sentinel. Real message on a machine without it (the path to Python is shortened):

```text
sentinel error: model2vec is not installed; run & "C:\...\python.exe" -m pip install model2vec sentence-transformers, then retry. Install with the same Python that runs Sentinel.
next step: & "C:\...\python.exe" -m pip install model2vec sentence-transformers
```

It exits 3 for bad input: a folder passed to `--offline-from` that does not exist or lacks the model files (checked before the package, and named: `config.json missing in DIR; nothing was activated`), a failed download, or a file whose checksum does not match (the last two were not run here: a real run would download). `/setup` with neither `--semantic-memory` nor `--status` also exits 3 and names both. Known limit: `/setup` messages are English only. `/setup --status` (the short form of `/setup --semantic-memory --status`) re-verifies the installed model with no network. More in [Traceability and memory](17-traceability-and-memory.md).

## Loading files went wrong

These are the refusals and surprises of bringing files in: `/ingest`, `/sync`, `/sources --load`, `/harvest` and `/library`. A refused file leaves nothing behind unless the case says otherwise. Before you retry, ask "List the sources of ALTA_PROV" (`/sources ALTA_PROV`): every file that went in has an `F-NN` row, and a file without one was not read.

### A file format is refused (exit 3)

**Tell the assistant:** "The client sent the request as a PDF. Load it."

**You'll see:** A refusal with the next step to convert the file:

```text
sentinel error: request.pdf: not UTF-8 text and not a supported document (supported: .md, .txt, .html, .htm, .docx, .xlsx, .pptx). Convert it to Markdown first.
next step: Convert the file to Markdown (.md) and run the command again with the .md file.
```

**What it means:** Sentinel reads `.md`, `.txt`, `.html`, `.htm`, `.docx`, `.xlsx` and `.pptx`, nothing else. A PDF (by extension or by content) or an image is refused by `/ingest`, `/sync --source`, `/sources --load` and `/library --add`, and nothing is registered. Convert the file on your machine to Markdown (or save it as `.docx`) and load that file. For a prototype that has no text (Figma, images, a JavaScript app), ask for an HTML or text export, or record it as pending. A text file saved as UTF-16 (what PowerShell `>` writes) is refused with `--source is not UTF-8 text` and a next step: save it as UTF-8. A UTF-8 text file with another extension is accepted and stored as Markdown, with a `source_format.warning` in the result.

### A file in 1_sources was not picked up

**Tell the assistant:** "I dropped the supplier norm in 1_sources/regulations. Is it loaded?"

**You'll see:** The assistant lists the sources and the file is not there.

**What it means:** The scan (`/sync ALTA_PROV`, no `--source`) reads `.md`, `.txt`, `.html`, `.htm`, `.docx`, `.xlsx` and `.pptx`. A PDF or an image in a kind folder is not loaded: the result lists it under `refused` with `status: unsupported`, its reason and the next step, and the scan exits 3. `/doctor` warns about it (`unsupported files in 1_sources`) and `/status` and `/next` say `Not loaded: ...`. Convert it and drop the converted file in the same folder, then scan again. The original can stay where it is; it is never read, and the warning stays until you remove it.

### A scan stopped on one file

**Tell the assistant:** "I dropped five files in 1_sources and the scan stopped."

**You'll see:** The scan goes on and registers every file it can read. It lists the others under `refused`, each with `status: unreadable`, a reason that names the file and the next step, and it ends with exit 3:

```text
notes.md: not UTF-8 text; save it as UTF-8 or convert it to Markdown.
```

**What it means:** One file could not be read as text (usually a `.md` or `.txt` saved as UTF-16). It left no row behind; the rest of the files are registered, each with its event. To recover:

1. Find the file the message names in its kind folder.
2. Save it as UTF-8 (or remove it) and scan again: `/sync ALTA_PROV`.
3. Check that every file now has its row: "List the sources of ALTA_PROV" (`/sources ALTA_PROV`).

### Files loaded before the request

**Tell the assistant:** "Load the minutes and the SAD." (before the request is loaded)

**What it means:** The request goes in first, with `/ingest`. Before it:

- A scan with new files, a `/sync --source FILE` and a `/harvest` are refused (exit 4, a gate): `No request is loaded yet: /sync and /harvest register nothing before /ingest. Load the request first.` Nothing is registered. The next step reads `/ingest ALTA_PROV --source 1_sources/request/<file>`; `/ingest` reads that project-relative path as it is.
- `/prototype --inventory` works before `/ingest`: it only reads the HTML.

### A file from outside needs its kind (exit 3)

**Tell the assistant:** "Add ../compras/mail-accounts-payable.md to ALTA_PROV. It is a mail thread."

Saying what the file is lets the assistant pick the kind (`conversations` for a mail thread). Without a kind, `/sync` refuses a file from outside the workspace (exit 3) and lists the nine kinds (`/sources --load` with neither `--kind` nor `--role` asks for a `--role`); a kind that is not one of them is refused the same way by both:

```text
sentinel error: a file from outside the workspace needs --kind KIND; kinds: request, answers, meetings, conversations, design, technology, regulations, product, quality
```

A file already in `1_sources/` keeps its folder's kind: a different `--kind` is not applied (exit 0, a `sentinel warning:` names the `/sources ALTA_PROV --id F-NN --kind KIND` that moves it).

### The same file twice

**Tell the assistant:** "Add the committee minutes again." (they are already loaded)

`/sync --source` with content already loaded writes nothing and answers `already_loaded` with its `F-NN` and its event (exit 0). A `--kind` that is not one of the nine kinds is refused (exit 3) as for any file. A `--note` or `--digest` is not applied, and a note on stderr says so and names the `F-NN` that already holds the content: to add a note to a loaded file, write the note in its own file. In a scan, a copy of a loaded file under another name or folder joins the same row and is listed under `duplicate_content`; you can delete the copy. A second `/ingest` is refused (exit 4) whatever the file: see [Nothing is there yet](#nothing-is-there-yet-exit-4).

### The request sits in the wrong folder, or a file has no kind

**Tell the assistant:** "F-01 is the request, not meeting minutes."

A file inside `1_sources/` always takes its folder's kind, even for `/ingest`: a request dropped in `1_sources/meetings/` becomes the request with kind `meetings` and authority `minutes`, and a warning on stderr names the `/sources ALTA_PROV --id F-01 --kind request` that makes it a request. A file at the root of `1_sources/` registers as `unsorted`, and `/next` asks you to sort it. Both are fixed the same way, and the file moves into that folder (the old path stays as an alias):

```text
/sources ALTA_PROV --id F-01 --kind request
```

### An old workspace must be migrated

**Tell the assistant:** "This workspace is from an old Sentinel. Show me what moving ALTA_PROV would do." Then, after reading the report: "Move it."

**You'll see:** On a workspace in the 0.5x layout (numbered folders `00_raw/`, `01_discovery/`), every command except `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next` refuses with exit 3 (`this workspace uses the 0.5x layout; run /migrate ALTA_PROV [--apply]`, in the workspace's language); `/status` and `/next` show only that notice. A workspace in layout 2 says `run /migrate ALTA_PROV --apply`.

```text
/migrate ALTA_PROV
/migrate ALTA_PROV --client COMPRAS --apply
```

The first writes only the report (`2_work/migration_report.md`); the second moves the files, with a backup. What can go wrong:

- **Exit 2, `/migrate moved nothing: N destination(s) of the new layout already exist with other content`.** Someone half-moved the workspace by hand. Resolve each file listed under `conflicts` and run `--apply` again. The dry run lists the same conflicts and exits 0.
- **Exit 6, `/migrate was interrupted at step N (...); nothing was lost`.** Another program holds a file open (antivirus, OneDrive, an editor). Close it and run `--apply` again: it resumes from its journal.
- **Exit 3, `there is neither a 0.5x nor a migrated workspace for ...`.** Check the project id; `/dashboard` lists the projects.
- **Files under `not_registered`.** They were moved but are not sources yet, and `/next` does not mention them. Run `/sync ALTA_PROV` once after the migration.
- **Exit 3, `ALTA_PROV is already migrated and lives under client 'COMPRAS', not 'OTHER'; nothing was moved`.** A `--client` that differs from the client of an already migrated project is refused; the next step is the same `/migrate` with its own client. The same client again is a no-op (`already_v3`).

### The client library refuses

**Tell the assistant:** "Put the supplier catalogue in the COMPRAS library."

`/library` needs the client folder to exist: `unknown client 'COMPRAS': there is no workspaces/COMPRAS/ with a client marker` means no project was created with `--client COMPRAS` yet; create one first (`/init ALTA_PROV --client COMPRAS`). `_own` is reserved and never suggested as `--client`: it appears with the first `/init` without `--client`, and that is the next step the refusal names. `--add` needs `--kind`; re-adding the same content returns the same `L-NN` (`reused: true`). `--promote` refuses a source that is already linked, not current or edited since it was registered (exit 3); there is no unlink, so keep the linked row.

## A wrong file was ingested

**Tell the assistant:** "I loaded the wrong first request. Replace it with ../compras/the-right-request.md." or "The file F-05 was loaded by mistake. Stop using it."

**If it was the first file (`/ingest`)** and it is not the client requirement you meant, replace the primary requirement on purpose:

```text
/ingest ALTA_PROV --source ../compras/the-right-request.md --replace
```

Gaps are rebuilt from the new file, but nothing you decided is dropped. The EARS rules decided so far stay in `requirements.md` (their ids are never reused), the open `GAP-COV-*` and `GAP-SPLIT-*` questions stay in `gaps.md` with their status, and an answered gap whose rules are kept stays `CLOSED` with its answer. The other answered gaps open again: the result lists them (`gaps_reopened`), counts them (`answered_gaps_reopened`) and names the saved answer files under `1_sources/answers` that answer them. Real result of replacing `request_alta_v1_en.md` with itself after `answers.md` decided `GAP-USERS` in prose and `GAP-ACCEPTANCE` with two rules (abridged, paths shortened):

```json
"replaced": {
  "previous_raw_input": "1_sources/request/request_alta_v1_en.md",
  "answered_gaps_reopened": 1,
  "saved_answers": [".../1_sources/answers/answers.md"],
  "next_step": "Re-apply the answers of the reopened gaps (GAP-USERS) with /resolve-gaps ALTA_PROV --source FILE, one file at a time (an answer identical to the rules in force changes nothing): .../answers.md",
  "rules_carried": ["REQ-EARS-001", "REQ-EARS-002"],
  "gaps_reopened": ["GAP-USERS"]
}
```

`saved_answers` lists only the answer files you sent to `/resolve-gaps` for the project, never Sentinel's own `*_gap_resolution_report.md` nor the responses a change keeps (`--change`). Re-apply the answers that still hold with `/resolve-gaps`. An answer whose rules are the same as the rules in force of its gap changes nothing: no new `REQ-EARS-*` id, and the next `/backlog` replaces no story (re-applying `answers.md` here only answers `GAP-USERS` again). When nothing reopened, `next_step` says so and there is nothing to re-apply.

**When the new file leaves something out.** If the new file no longer mentions an element whose rules are in force, Sentinel does not drop those rules and does not keep them in silence: it asks. Real result of replacing a request that described the approval workflow with one that does not (`REQ-EARS-001` came from it; a coverage question `GAP-COV-F81A15E6` was open):

```json
"replaced": {
  "previous_raw_input": "1_sources/request/request_alta_v1_en.md",
  "answered_gaps_reopened": 1,
  "saved_answers": [".../answers.md", ".../one-rule.md"],
  "rules_carried": ["REQ-EARS-002"],
  "rules_retired": [],
  "questions_opened": ["GAP-COV-C98DC462"],
  "questions_carried": ["GAP-COV-F81A15E6"],
  "questions_retired": [],
  "questions_released": [],
  "gaps_reopened": ["GAP-USERS"]
}
```

```text
GAP-COV-C98DC462   OPEN   medium
v2.md replaces the document and no longer mentions what GAP-ACCEPTANCE decided: the rules in force are 1 (REQ-EARS-001).
It leaves out: REQ-EARS-001 «When an analyst submits a supplier registration above the approval threshold, ...».
question: Does the new document replace or complement what was decided? Options: (A) it replaces: the rules it no longer
mentions are retired (REQ-EARS-001); (B) it complements: they stay in force.
```

`rules_carried` are the rules that stay in force without a question: the client decided them in answers, not the old document, or the new file still mentions what they rest on. An element that is only reworded asks nothing. Answer the question like any coverage question (`Option: A` or `Option: B` under its id): A retires the rule and its story goes `Stale` with `retired_by` at the next `/backlog`, B keeps it. It never blocks; right after the replace, `/next` names the reopened gaps first. If the new file retires a rule on purpose, say so on one line, with the rule's id or a quote of it (20+ characters): `- Delta: REMOVED REQ-EARS-001 (the approvals queue of the Head of Purchasing)`. Then the rule is retired without asking (`"rules_retired": ["REQ-EARS-001"]`, `"questions_opened": []`). If a later replace mentions the element again, the question has nothing left to ask: it closes as no longer needed and the result lists it under `questions_released` (real result of replacing `v2.md` with `request_alta_v1_en.md` again: `"questions_released": ["GAP-COV-C98DC462"]`, `"rules_carried": ["REQ-EARS-001", "REQ-EARS-002"]`); if the element goes missing once more, it is asked again. Answering the gap again with rules that repeat or adjust every rule the question names closes it the same way. This applies before the first backlog too: the rules a replace would leave out are already decided.

**If it came in later (`/sync`, or any other source)**, retire its source row so it stops governing. First list the sources to get the number:

```text
/sources ALTA_PROV
/sources ALTA_PROV --id F-05 --retire --reason "wrong file, loaded by mistake"
```

**You'll see:** The row with `"validity": "retired"` and your reason, and the list of what the search memory marked `retired` (kept, but out of the default search):

```json
"memory_removed": [
  "CTX-07-CHANGES-01-MEETINGS-MINUTES-MD",
  "EVT-001"
]
```

Use `--replacement F-NN` when another row takes its place. Retiring does not delete any file:

- The file under `1_sources` (or `4_changes/CHG-nnn/1_sources` for a change) stays on disk for audit, and its text stays in the local memory marked `retired`. `/retrieve` and context packs stop returning it by default (`--include-history` or `--as-of` still reach it), and `/reindex` (with or without `--full`) keeps the mark. If you retired the wrong row, `/sources ALTA_PROV --id F-05 --current` brings it back at once; no `/reindex` is needed.
- Sentinel's own reports about the file (its impact report, for example) stay in memory: they record what happened.
- A retired source reaches every document: its row gets a `pending` impact cell for each one. Review each cell and close it with `/sources ALTA_PROV --id F-05 --cell DOCUMENT/SECTION --mark reviewed --reason "..."` (or `updated` after you regenerated it).
- A note that used words of meaning change also left a semantic review. Retiring the file does not clear it: record `/trace ALTA_PROV --reviewed EVT-001 --reason "..."` (see [the semantic change](#backlog-quality-and-refinement-refuse-while-health-is-dirty-exit-4)).
- A file that came in through `/sync` has its own change record (an event, `EVT-001` here); it is marked `retired` in memory with the file, and `/health` does not ask for its index while the source stays retired. Real result right after the retire and the review: `/health` is `CLEAN` and `/backlog` runs. `/reindex` has nothing to clear and nothing sends you to it.
- Gaps the wrong file opened stay in `gaps.md` until you close them. Close each one with an answer file whose decision status is `not applicable`, and say why in the answer (`tests/fixtures/inc9b/close_retired_gap_en.md` is a working example):

  ```markdown
  ### GAP-QUALITY
  - Answer: Not applicable: this question came from F-05, a file loaded by mistake and now retired.
  - Owner / source: BA
  - Evidence or reference: /sources ALTA_PROV, F-05 retired
  - Decision status: not applicable
  ```

  ```text
  /resolve-gaps ALTA_PROV --source ../compras/close-retired-gaps.md
  ```

  The gap closes as out of scope: the result lists `GAP-QUALITY` under `closed`, and `decisions.md` records it as a `non-goal` decision. A disposition (`/gaps ALTA_PROV --id GAP-X --disposition irrelevant --reason "..."`) does not close anything: it only records that a gap an agent raised was a false alarm, and it is refused for gaps from the checklist, a contradiction or `/sync` (exit 3): `sentinel error: GAP-QUALITY-HANDOFF has origin 'checklist'; a disposition applies only to gaps an agentic channel raised (...)`.

**How you know it worked.** `/sources ALTA_PROV` shows the row as retired; a search for a phrase from the wrong file (`/retrieve ALTA_PROV --workflow discovery --query "..."`) no longer returns it; the pending cells are closed (`sources.impact_pending` in `/status` counts the rest).

## A wrong answer was applied

**Tell the assistant:** "The answer to the question about users was wrong. Reopen it: the premise was false."

`/resolve-gaps` closed a gap with an answer that turned out to be wrong (a wrong value, a misunderstanding, an answer meant for another gap). Do not edit `gaps.md`. Reopen the gap through the same channel, with a response file that holds a block for it (`tests/fixtures/inc9b/reopen_users_en.md`):

```markdown
### GAP-USERS
- Answer: The users we confirmed were for the old onboarding portal, not for supplier registration.
- Owner / source: Head of Purchasing
- Evidence or reference: email of 2026-11-20
- Decision status: pending
- Closure reason: reopened_false_premise
```

```text
/resolve-gaps ALTA_PROV --source ../compras/reopen-users.md
/maturity ALTA_PROV
```

**You'll see:** The gap in the `open` list of the result, and the old closure kept in the resolution report: *The users we confirmed were for the old onboarding portal, not for supplier registration. _[reopened (false premise); previous closure kept: answered]_*. In `gaps.md` the gap is `OPEN` again and its response block is empty.

Ask the question again and apply the right answer in the next round. In a Spanish workspace the label is `Motivo de cierre`.

**How you know it worked.** The gap is `OPEN` in `gaps.md`; `/next ALTA_PROV` names it again if it blocks (key `resolve_blocking`, "Waiting for client answers").

### A revised rule did not replace the old one

**Tell the assistant:** "I answered the acceptance question again with the corrected rule. Why is the old rule still there?"

When you answer a rule question again and the earlier rules come from more than one answer (a coverage answer kept one in force), Sentinel does not pair the new rule with an old one: it opens a coverage question and replaces nothing until you choose. After `/specs ALTA_PROV` and `/backlog ALTA_PROV`, `/next ALTA_PROV` shows it (real output, from [the project scenario](11-scenarios-project.md)):

```json
{
  "key": "coverage_question",
  "title": "Answer the coverage question",
  "text": "A new answer revises rules already in force. Say whether it replaces or complements them (GAP-COV-173A28F3): write `Option: A` (replaces what it covers) or `Option: B` (complements) under that gap in an answers file and run /resolve-gaps. Until then nothing earlier is marked replaced.",
  "command": "/resolve-gaps ALTA_PROV --source PATH",
  "skill": "sentinel-gap-response"
}
```

**How you know it worked.** Answer `- Option: A` under `### GAP-COV-173A28F3` and run `/resolve-gaps`, `/specs` and `/backlog`: the result lists `"replaced": {"REQ-EARS-002": "REQ-EARS-004"}` and `/backlog` answers `"replaced_stories": {"US-002": "US-004"}`. `/health` stays `CLEAN` the whole time.

The same question opens before any backlog exists. The client answers `GAP-ACCEPTANCE` again with one of the two rules already in force: the gap closes, `coverage_questions` lists the new `GAP-COV-*`, and `/next` names `coverage_question`. `Option: A` replaces the rules the new answer covers (a rule counts as covered when its text is close enough to a new one) and keeps the rest (the result lists them under `coverage.kept`); `Option: B` keeps every earlier rule and adds the new one. Until you answer, nothing earlier is marked replaced and nothing blocks. Running the same answers file again opens no second question.

### An answer did not close its question

**Tell the assistant:** "I processed the client's answers. Why is GAP-SCOPE still open?"

Read the status the result gives the question and the note in `gaps.md` (or `## Findings` in the answer report):

| Status and note | Cause | What to do |
|---|---|---|
| `ANSWERED`, *awaiting-confirmation* | A real answer with `Decision status: pending`. A critical or high question still blocks. | Get the decision confirmed and send it again with `confirmed`. |
| `PARTIALLY_CLOSED`, *confirmed-but-vague* | The answer is a deferral (`TBD`, `depende`, `?`) or shorter than 15 characters. | Ask for specifics. |
| `PARTIALLY_CLOSED`, *confirmed-tbd* | Confirmed, but the text still says TBD, TBC or "to be defined". | Ask for the value. |
| `PARTIALLY_CLOSED`, *ambiguous: answer present but no recognizable decision status* | `Decision status` is empty or a word Sentinel does not know. | Use `confirmed`, `pending` or `not applicable`. |
| `ANSWERED`, *example-source* | The evidence is an example, sample data or the current practice. | Cite the source that governs the rule. |
| `PARTIALLY_CLOSED`, *resolved-by-inference* | `Closure reason: resolved_by_inference`. | Ratify it with a confirmed answer without that reason. |
| `PARTIALLY_CLOSED`, *closure reason not valid* | An unknown closure reason, or `by_decision` without a `DEC-*` id in the evidence. | Use a reason from the vocabulary, or cite the `DEC-*` id. |
| `ANSWERED`, *drafted by an agent and nobody signed it* | An agent-drafted answer with no person in `Owner / source`. | Name who decides in `Owner / source:` and run `/resolve-gaps` again. |
| `ANSWERED`, *by_baseline only applies within a change* | `Closure reason: by_baseline` outside a change. | Drop the reason, or answer inside the change with `--change`. |
| `ANSWERED`, option note | An option question (`GAP-COV-*`, `GAP-CHQ-*`) without a valid `Option:` letter, or with two. | Write one `Option:` letter. |
| Not in any list, `unknown_gap_ids` | The `### GAP-...` id is not in `gaps.md`. | Copy the id from the interview script. |

None of these is an error: the command exits 0 and nothing else moves.

### An answer closed a question it should not have

**Tell the assistant:** "GAP-ACCEPTANCE closed, but the report has a finding about it. Is that closure valid?"

Read `## Findings` in `2_work/answer_reports/<file>_gap_resolution_report.md` after each round. A confirmed answer with an unknown closure reason (*unknown closure reason 'decided_somehow'; use one of ...*), with `by_decision` and no `DEC-*` id (*closure 'by_decision' must cite a DEC-\* id.*), or drafted by an agent with no person in `Owner / source` does not close its question: see the table in [An answer did not close its question](#an-answer-did-not-close-its-question), fix the answer and run `/resolve-gaps` again. If a question did close and should not have, because its premise was false, reopen it with `Closure reason: reopened_false_premise` (above), then send the corrected answer.

### Two answers to the same question disagree

**Tell the assistant:** "The client answered GAP-QUALITY twice in the same file. Which one counts?"

Both, merged. When the two sections give different decision statuses the question does not close (`PARTIALLY_CLOSED`) and the report says *answered in 2 sections with different decision statuses (confirmed; pending); the answers were merged and the gap does not close. Give one decision status for the whole answer.* Ask the client which one holds, write one section with one status and run `/resolve-gaps` again. When two *sources* contradict each other (not two answers), Sentinel opens a blocking question instead; see [Evidence and sources](04-from-request-to-brief.md#evidence-and-sources).

### An assumption is refused because its question is closed

**Tell the assistant:** "Register the assumption about the threshold for GAP-BUSINESS-RULES."

```text
sentinel error: ASM-RULES: closes_gap GAP-BUSINESS-RULES is already CLOSED; an assumption cannot close it again.
next step: leave the assumption without closes_gap or reopen the gap with /resolve-gaps ALTA_PROV --source ANSWERS (a ### GAP-BUSINESS-RULES section with `Closure reason: reopened_false_premise`)
```

**What it means:** The question is already decided. Remove `closes_gap` from the file to keep the assumption on record, or reopen the question with `Closure reason: reopened_false_premise` through `/resolve-gaps`, as the next step says, and then register the assumption. It works for any question, checklist or agent-raised.

### An agent's question you marked as a false alarm still blocks

**Tell the assistant:** "I rejected GAP-AGENT-APPROVAL-SLA as a false alarm. Why does maturity still list it?"

A disposition (`accepted`, `rejected`, `irrelevant`) records your judgement of the agent's work and feeds its false-alarm rate; it never changes the question. A critical or high question you rejected stays `OPEN` and keeps `/maturity` `BLOCKED`. Close it with an answer: `Decision status: not applicable` and the reason, through `/resolve-gaps`. The one exception is a late change `GAP-CHG-*`, where the disposition applies or discards the change.

## The brief, an export or the knowledge base surprised you

Discovery cases that are not a wrong answer: the brief settings, a blocked result that exits 0, a refused final export, a context request that came back, and the knowledge base.

### The brief settings are not confirmed

**Tell the assistant:** "I ran the brief with the UI profile. Why does it still ask for the settings?"

`/brief` saves what you pass, writes the brief and exits 0, but settings with a missing value or a contradiction (`MIG` with `greenfield`) are not confirmed: a `sentinel warning:` line on standard error says what is missing and proposes values, `GAP-BRIEF-PROFILE` stays open and blocks, and `/next` keeps answering *Confirm the brief settings*. Run `/brief ALTA_PROV --profile UI --genesis greenfield` (or your own consistent pair). An unknown value is refused instead (exit 3): `unknown profile: XX; use UI, API, BAT, INT, MIG, REG, MT` or `unknown genesis: foo; use one of greenfield, brownfield-integration, brownfield-extension, brownfield-replacement`.

### `/maturity` or `/brief` says blocked, yet the command succeeded

**Tell the assistant:** "Maturity finished without error. Can I write the specs?"

Read the answer, not the exit code. `/maturity` exits 0 with `"readiness": "BLOCKED"` and the list in `blocking_gaps` (before `/ingest` the list is empty and nothing is measured yet). `/brief` exits 0 with `"blocked": true` when a check stopped the brief phase: a confirmed answer the brief does not carry (`self_correction.findings`), or a strict gate in `sentinel.config.yaml` (`brief_gate`, `implementability_gate`). `/next` names the step: *Waiting for client answers* (`resolve_blocking`) or *Fix what stopped the brief* (`fix_brief`). `/specs` is the command that refuses (exit 4).

### The final export of the brief is refused

**Tell the assistant:** "Export the brief for the client as final."

```text
sentinel error: /export --final refused: 14 pending marks remain in the brief (51 deferred marks do not block). Close them (or export without --final to get a marked draft).
```

**What it means:** Client marks (`⏳ PENDING`) block a final export; domain marks (`⏳ PENDING DOMAIN`) are counted as deferred and do not. Close the questions behind the client marks with `/resolve-gaps`, or send the draft: `/export ALTA_PROV --artifact brief` writes the same file with a draft banner. `--format mdx` is only for the PRD, and `interview` and `faq` only for the gaps (exit 3 otherwise).

### A closed context request stays closed

**Tell the assistant:** "CTX-001 was obsolete. Why did the new request not come back?"

Running `/context-request ALTA_PROV --domain technology` again for a domain whose request is closed or obsolete leaves it as it is: those are final states, and the result reports the request as skipped (*CTX-001 is obsolete (a final state): it is not reopened or regenerated*). To ask for that domain again, use another domain or ask for it in a new source. A request that is only `answered` is rewritten and moves back to `active`; `ctx_lifecycle.json` records the step as `context-request (regenerated)`. If that was not intended, retire it with `/context-request ALTA_PROV --id CTX-001 --status obsolete --reason "asked again by mistake"` (an `active` request may move to `obsolete`).

### The knowledge base has no answer, or a KB answer is refused

**Tell the assistant:** "Does the project already say who approves a registration? If it does, accept it for GAP-APPROVER-ABSENCE in my name."

`/knowledge ALTA_PROV --search "..."` with `"evidence": "none"` means nothing in the project states it: the question goes to the client or stays `[PENDING INPUT]`; it is never answered from memory. An empty ledger answers `pieces: []` with the next step `/reindex ALTA_PROV`. An unknown piece id is refused (exit 3, `unknown piece 'nope:x' in project ALTA_PROV`, next step `/knowledge ALTA_PROV --list`). `/gaps --accept-kb` refuses (exit 3, nothing written) when the gap is already closed, `--by` is missing or names an agent, the piece is not one of that gap's candidates or is no longer current, confirmed and cited, or the gap has its own closure path (the brief settings, a coverage or option question, a late change). The message names the next step: another candidate, or `/resolve-gaps` with the client's answer.

## Someone edited a generated file by hand

<a id="you-edited-a-file-by-hand"></a>

**When this happens.** You (or a colleague, or a script) changed a file that Sentinel writes, such as the open-questions list, the brief, the specs or a story, in the project or inside a change. These are *governed artifacts*: only the command that owns each one should change it. The [artifact reference](14-what-each-step-produces.md) says which command writes each file.

**Tell the assistant:** "Check the health of ALTA_PROV."

```text
/health ALTA_PROV
```

**You'll see:** A warning that a governed file was edited outside Sentinel, naming it, and telling you to revert the edit or carry it through the owning command or as a change. A hand edit is a warning only: the verdict stays `CLEAN` and nothing is reverted. The one command that refuses because of it is `/change --close`, for a hand edit inside that change ([closing a change is refused](#closing-a-change-is-refused-exit-3-or-4)). Real result after one line was added by hand to `3_deliverables/brief/project-brief.md` and to `3_deliverables/backlog/US-001.md` (abridged):

```json
{
  "verdict": "CLEAN",
  "findings": [],
  "warnings": [
    "Governed artifact edited outside the CLI: 3_deliverables/brief/project-brief.md. Its bytes differ from the last command-produced version; revert the edit, or carry the change through the owning Sentinel command or /sync instead of hand-editing. The next mutating command keeps a copy under .sentinel/cache/hand_edits/ before it may change the file.",
    "Governed artifact edited outside the CLI: 3_deliverables/backlog/US-001.md. Its bytes differ from ...",
    "Derived artifact `specs` may have DRIFTED: its source(s) changed since generation: 3_deliverables/brief/project-brief.md. ..."
  ]
}
```

`/status` showed `"health": "CLEAN"` as well. The verdict turns `DIRTY` for other reasons (see [health is DIRTY](#backlog-quality-and-refinement-refuse-while-health-is-dirty-exit-4)), not for the edit.

**What it means:** A hand edit is never absorbed in silence:

- Before a mutating command runs, Sentinel copies every hand-edited file to `.sentinel/cache/hand_edits/<timestamp>-<command>/`.
- If the command then changes that file, it prints a `sentinel warning:` on standard error naming the file and the copy. A command that does not touch the file leaves it flagged.

Real case: a line was added to `2_work/gaps.md`, and then `/resolve-gaps` rewrote that file:

```text
sentinel warning: /resolve-gaps changed hand-edited 2_work/gaps.md; the edited text is kept in .sentinel/cache/hand_edits/2026-11-28T210429Z-resolve-gaps/. Carry the change through the owning command or /sync, then delete the copy.
```

From then on `/health` warns about every kept copy whose text is no longer in the file: *Hand edit of 2_work/gaps.md was changed by a later command; the edited text is kept at .sentinel/cache/hand_edits/2026-11-28T210429Z-resolve-gaps/2_work/gaps.md. Carry the change through the owning Sentinel command or /sync, then delete that copy to clear this warning.* The copies live in `.sentinel/cache/`, which is not in git and exists only on the machine that ran the command.

Then pick one:

- **Revert it**: undo the edit (from git, or your editor's history) and run `/health` again.
- **Carry it through the owning command**: if the edit held real new information, take it from the file or from its copy, put it where it belongs and let the command rewrite the file. Then delete the copy.

| Your edit was | Tell the assistant | Command |
|---|---|---|
| A client answer | "Process this as the client's answer." | `/resolve-gaps` |
| New information or a decision | "Add this as a new source." | `/sync --source` |
| Better PRD wording | "Compose this into the PRD with citations." | `/compose` |
| A backlog change | "Refine the backlog" or "move the story." | `/refine-backlog` or `/story-status` |

**How you know it worked.** `/health` no longer reports the hand edit or a kept copy. After the folder under `.sentinel/cache/hand_edits/` was deleted, the real `/health` no longer listed the warning.

**If something goes wrong.**

- The health check keeps saying the edited text was changed by a later command and is kept somewhere: delete that copy once you carried the change.
- In Claude Code, an agent that tries to edit a governed file is stopped by a hook that names the owning command. That is expected.
- Do not read a change in a file as a hand edit when a command wrote it. Commands that only read (`/status`, `/next`, `/validate`, `/dashboard`) do not rewrite your documents: they only add to the audit trail (`.sentinel/state/command_log.jsonl`, `.sentinel/state/command_protocol_log.md` and the `last_command` entry of `.sentinel/state/state.json`, whose previous copy is `.sentinel/state/state.json.bak`). `/health` refreshes its own report (`.sentinel/state/health_report.json` and `2_work/health/health_report.md`), and `/view` writes the page it builds under `3_deliverables/views`.

## A file was deleted or is corrupted

**Tell the assistant:** "The brief is gone. Write it again." (or the PRD, the specs, the backlog)

Regenerate the file with the command that owns it. The [artifact reference](14-what-each-step-produces.md) has a "Written by" column for every file. Real case: `3_deliverables/brief/project-brief.md` was deleted.

```text
/health ALTA_PROV
/validate ALTA_PROV
```

`/health` reports it as `DIRTY`: `REQ-002 points to a path that does not exist: 3_deliverables/brief/project-brief.md.` `/validate` fails (exit 5) with `REQ-002 points to missing artifact: <path>`. Run the command that writes the file:

```text
/brief ALTA_PROV --profile UI --genesis greenfield
```

`/health` is `CLEAN` again, with one warning that the specs may have drifted from the regenerated brief, and `/next` names the step: `/specs ALTA_PROV`. Regenerating a document marks what hangs from it as stale; run the commands it names, in order.

**A deleted story file.** When `3_deliverables/backlog/US-002.md` is deleted, `/health` turns `DIRTY` (`US-002 points to a path that does not exist: 3_deliverables/backlog/US-002.md.`, and the same for its criterion `AC-002`), `/validate` is `INVALID` (exit 5), and `/next` names `/backlog`. Ask "Rebuild the backlog of ALTA_PROV" (`/backlog ALTA_PROV`): it is the one command that runs through that `DIRTY`, because the story files are the only thing blocking, and it writes `US-002.md` again with the status the story had. If anything else blocks health, `/backlog` refuses as usual (exit 4): fix that first. Keep the workspace in git anyway: a file you deleted that no command owns (a source) comes back only from git or a backup.

Two kinds of file cannot be regenerated, because they are the input, not the output:

- **Raw evidence** under `1_sources/` (and `4_changes/CHG-nnn/1_sources/` for a change): restore it from git or your backup, or bring the original in again with `/sync --source`. A file whose secrets were masked keeps its unmasked original only in `.sentinel/cache/originals/<F-NN>/`, on the machine that loaded it.
- **`state.json`** (the project's state): while it does not parse, every command refuses with exit 3 and names the fix. While it is missing, commands refuse the same way once the workspace has artifacts or a backup exists. Every state update first copies the previous file to `.sentinel/state/state.json.bak`: copy that file back to `.sentinel/state/state.json` (you lose at most the last update), or restore it from git. The backup sits in `.sentinel/state/`, which is versioned with the project; the hand-edit copies sit in `.sentinel/cache/`, which is git-ignored and exists only on the machine that ran the command. A workspace with no artifacts yet can be recreated with `/init`. `/doctor` lists the workspaces whose `state.json` is missing or damaged.

Real refusals (exit 3):

```text
sentinel error: workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json is not valid JSON: Extra data at line 342, column 1. The state before the last update is in workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json.bak.
next step: Keep the broken file aside if you want to inspect it, then copy workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json.bak to workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json (or restore workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json from git), then run the command again.
```

```text
sentinel error: workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json is missing. Sentinel will not rebuild it, because a new state would lose the project's phase, settings and story lifecycle. The state before the last update is in workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json.bak.
next step: Copy workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json.bak to workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json (or restore workspaces/_own/projects/ALTA_PROV/.sentinel/state/state.json from git), then run the command again.
```

After the backup was copied back, `/status` ran normally in both cases.

Any other workspace JSON file that Sentinel reads and that does not parse stops the command with exit 3 and its name. The `next step:` says which fix applies: restore it from git or a backup, or regenerate it with the command that writes it; delete `.sentinel/cache/derived/state.json` (the next command rebuilds it); for a file under `.sentinel/cache/memory`, run `/reindex ALTA_PROV`.

```text
sentinel error: .sentinel/state/discovery/knowledge_state.json in workspace ALTA_PROV is not valid JSON: Expecting property name enclosed in double quotes at line 1, column 2.
next step: Restore .sentinel/state/discovery/knowledge_state.json from git or a backup, or regenerate it by running the command that writes it again.
```

Then run `/health ALTA_PROV` and `/validate ALTA_PROV`.

**How you know it worked.** The checks no longer report the problem, and the assistant gives a normal next step. If a command prints a traceback instead of `sentinel error:`, that is a bug (exit 1): keep the text and report it.

## Next

- [From request to brief](04-from-request-to-brief.md) and [From brief to backlog](05-from-brief-to-backlog.md): the steps the refusals send you back to.
- [A new source arrives midway](10-new-source-midway.md): when the decision changes the scope, and for retiring or replacing a source.
- [Artifact reference](14-what-each-step-produces.md): which command writes each file.
- [Command reference](16-command-reference.md): exit codes and the gate matrix.

---

**Next:** [Artifact reference](14-what-each-step-produces.md) · [Guide index](00-user-guide.md)
