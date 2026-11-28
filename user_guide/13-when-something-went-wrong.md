# When something went wrong

This page is for the moment after a mistake: a wrong file went in, a wrong answer was applied, someone edited a file by hand, a file is gone, or a command refused. Each case says what happened, what to run, and what to check. The rule behind all of them is the same: fix the cause through the command that owns it, never by patching a generated file.

Examples use the project `ACME_PORTAL`. Commands are written in chat form; in a terminal, prefix them with `python -m sentinel`.

## A wrong file was ingested

**If it was the first file (`/ingest`)** and it is not the client requirement you meant, replace the primary requirement on purpose:

```text
/ingest ACME_PORTAL --source input/the-right-request.md --replace
```

Gaps are rebuilt from the new file, so answered gaps open again. The result lists the saved answer files under `07_changes/00_client_responses/`; re-apply them with `/resolve-gaps`.

**If it came in later (`/sync`, or any other source)**, retire its source row so it stops governing:

```text
/sources ACME_PORTAL
/sources ACME_PORTAL --id F-04 --retire --reason "wrong file, loaded by mistake"
```

Use `--replacement F-NN` when another row takes its place. Retiring does not delete any file:

- The copy under `00_raw/` or `07_changes/` stays on disk for audit, but its text leaves the local memory. `/retrieve` and context packs stop returning it, and `/reindex` (with or without `--full`) skips it. The result lists the memory ids removed in `memory_removed`. If you retired the wrong row, `/sources ACME_PORTAL --id F-04 --current` brings it back, then run `/reindex ACME_PORTAL`.
- Sentinel's own reports about the file (its impact report, for example) stay in memory: they record what happened.
- A retired source reaches every document: its row gets a `pending` impact cell for each one. Review each cell and close it with `/sources ACME_PORTAL --id F-04 --cell DOCUMENT/SECTION --mark reviewed --reason "..."` (or `updated` after you regenerated it).
- Gaps the wrong file opened stay in `gaps.md` until you close them. Close each one with an answer file whose decision status is `not applicable`, and say why in the answer:

  ```markdown
  ### GAP-X
  - Answer: Not applicable: this question came from F-04, a file loaded by mistake and now retired.
  - Owner / source: BA
  - Evidence or reference: /sources ACME_PORTAL, F-04 retired
  - Decision status: not applicable
  ```

  ```text
  /resolve-gaps ACME_PORTAL --source input/interactions/close-retired-gaps.md
  ```

  The gap closes as out of scope (a non-goal in the decisions). A disposition (`/gaps ACME_PORTAL --id GAP-X --disposition irrelevant --reason "..."`) does not close anything: it only records that a gap an agent raised was a false alarm, and it is refused for gaps from the checklist, a contradiction or `/sync`.

**Check:** `/sources ACME_PORTAL` shows the row as retired; `/retrieve` on a phrase from the wrong file no longer returns it; `/status ACME_PORTAL` no longer warns about its open cells once they are closed.

## A wrong answer was applied

`/resolve-gaps` closed a gap with an answer that turned out to be wrong (a wrong value, a misunderstanding, an answer meant for another gap). Do not edit `gaps.md`. Reopen the gap through the same channel, with a response file that holds a block for it:

```markdown
### GAP-PAYMENT-LIMITS
- Answer: The limit we confirmed was for another product.
- Owner / source: Client PM
- Evidence or reference: email of 2026-05-12
- Decision status: pending
- Closure reason: reopened_false_premise
```

```text
/resolve-gaps ACME_PORTAL --source input/interactions/reopen-payment-limits.md
/maturity ACME_PORTAL
```

The gap goes back to `OPEN`, and the earlier closure stays on record in its resolution note. Ask the question again and apply the right answer in the next round. In a Spanish workspace the label is `Motivo de cierre`.

**Check:** the gap is `OPEN` in `gaps.md`; `/status ACME_PORTAL` names it again if it blocks.

## Someone edited a generated file by hand

Generated files (the gaps, the requirements, the brief, specs, backlog) change only through commands. A hand edit is never absorbed in silence:

- Before a mutating command runs, Sentinel copies every hand-edited file to `.sentinel/hand_edits/<timestamp>-<command>/`.
- If the command then changes that file, it prints a `sentinel warning:` on stderr naming the file and the copy. A command that does not touch the file leaves it flagged.

```text
/health ACME_PORTAL
```

`/health` warns about a hand edit of any checksummed file, and about every kept copy whose text is no longer in the file. Then pick one:

- **Revert it**: undo the edit (from git, or your editor's history) and run `/health` again.
- **Carry it through the owning command**: if the edit held real new information, take it from the file or from its copy under `.sentinel/hand_edits/`, put it where it belongs and let the command rewrite the file. A client answer goes through `/resolve-gaps`; new evidence through `/sync --source`; a PRD addition through `/compose`; a backlog change through `/refine-backlog`. The [artifact reference](14-what-each-step-produces.md) says which command writes each file. Then delete the copy.

**Check:** `/health` no longer reports the hand edit or a kept copy.

## A file was deleted or is corrupted

Regenerate it with the command that owns it. The [artifact reference](14-what-each-step-produces.md) has a "Written by" column for every file. For example, a missing `02_requirements/project-brief.md` makes `/validate` fail with a finding like "`<node>` points to missing artifact: `<path>`" (`/health` reports it as "points to a path that does not exist"); `/brief ACME_PORTAL` writes it again.

Two kinds of file cannot be regenerated, because they are the input, not the output:

- **Raw evidence** under `00_raw/` and the copies under `07_changes/`: restore them from git or your backup, or bring the original in again with `/sync --source`.
- **`state.json`** (the project's state): while it does not parse, every command refuses with exit 3 and names the fix. While it is missing, commands refuse the same way once the workspace has artifacts or a backup exists. Every state update first copies the previous file to `.sentinel/state.json.bak`: copy that file back to `state.json` in the workspace folder (you lose at most the last update), or restore it from git or your backup. `.sentinel/` is git-ignored, so that backup, like the hand-edit copies under `.sentinel/hand_edits/`, exists only on the machine that ran the last command: after a clone or a pull on another machine, restore from git. A workspace with no artifacts yet can be recreated with `/init`. `/doctor` lists the workspaces whose `state.json` is missing or damaged.

Any other workspace JSON file that does not parse stops the command with exit 3 and its name. Restore it from git, or regenerate it with the command that writes it; for a file under `memory.lancedb/`, run `/reindex ACME_PORTAL`. The `next step:` line says which.

Then run `/health ACME_PORTAL` and `/validate ACME_PORTAL`.

## A command refused

A refusal is not a failure of the tool: the command checked something and stopped before writing. Read the two lines it printed, `sentinel error: ...` and `next step: ...`, then the exit code:

- **2**: the command line is wrong (a missing option, an unknown value).
- **3**: the input is wrong (a file that does not exist, a refused payload, a bad id, a missing or damaged `state.json`). Nothing was stored.
- **4**: a prerequisite is missing (no workspace, nothing ingested yet, health `DIRTY`, maturity `BLOCKED`). Run the step it names.
- **5**: `/validate` or `/doctor` gave an unfavourable verdict; the findings are printed.
- **6**: another command is using the workspace; wait and run again.

The full table is in [exit codes](16-command-reference.md#exit-codes), the conditions per command in the [gate matrix](16-command-reference.md#gate-matrix), and a decision chart in [A gate refused](13-when-something-went-wrong.md#a-command-refused). When in doubt, `/next ACME_PORTAL` prints the next step alone.

### `/backlog` refuses with health `DIRTY` after a change

A `/sync` that changes what the project knows (an invalidated assumption, for example) marks the brief, PRD, specs and backlog stale, and health turns `DIRTY`. `/backlog` then refuses with `knowledge changed after ... were generated` and names the commands to run, in order:

```text
/brief ACME_PORTAL
/specs ACME_PORTAL
/backlog ACME_PORTAL
```

Once the brief and specs are regenerated, the stale backlog is the only finding left and `/backlog` runs: regenerating the backlog is what clears it. `/quality` and `/refine-backlog` keep refusing until it has. When more than one thing keeps health `DIRTY`, the refusal lists each finding with its fix, numbered in the order to do them (an open blocking gap first, `Stale` stories before the regeneration), and `/next` names the first command of that list.

The same refusal follows `/resolve-gaps` when its answers recompiled the brief after the specs were generated: `/backlog` says "Run /specs, then /backlog." even though `/resolve-gaps` left health `CLEAN`. Answers that moved no gap (for example an answer under an id that is not in `gaps.md`) mark nothing stale.

**Check:** `/health ACME_PORTAL` no longer reports the knowledge change and `/quality ACME_PORTAL` runs.

### `/health` says a semantic change may invalidate trace links

The note you loaded with `/sync` used words that signal a change of meaning ("now", "instead", "out of scope"...). `/health` and `/backlog` name the change and the two ways out:

- something downstream has to change: run `/brief`, then `/specs`, then `/backlog`; regenerating them after the change clears the finding;
- nothing has to change: record your review, `/trace ACME_PORTAL --reviewed CHG-005 --reason "..."`.

A later `/sync` without those words does not clear it.

**Check:** `/health ACME_PORTAL` no longer reports the semantic change.

## Next

- [Workflows: what to do in each situation](00-user-guide.md)
- [Artifact reference](14-what-each-step-produces.md)
- [Command reference](16-command-reference.md)

<!-- inc9b-split -->

## A command refused

**When this happens.** The assistant stopped and told you it cannot do something.

**What to do.** Read what it says is wrong and the next step it names. Most refusals name the step, and when the step is a command the line ends with `(skill: ...)`: the assistant loads that skill before it tries again (it holds the exact format of the file the command reads). If not, ask "what should I do next?": it gives the one step that unblocks the project.

**Tell the assistant:** "What should I do next on ACME_PORTAL?"

**You'll see:** One next step, with the reason.

**What it means:** Refusals are information, not failures. They group into these kinds:

<!-- Diagram source: user_guide/images/gate-refused.mmd (re-render with tools/render_doc_diagrams.py) -->
![What to do for each exit code, from 1 (an unexpected error to report) to 6 (another command holds the workspace, wait and retry).](images/gate-refused.svg)

| What happened | What to do |
|---|---|
| The request was malformed (a missing detail, a value outside the list) | Say it again with the missing detail. |
| The input is wrong (a file that does not exist, is not text, or is a folder; a quote that is not word for word; an illegal story move). Nothing was written. | Fix what the assistant names and try again. |
| A step is missing first (no project yet, no request loaded, the brief settings not confirmed, health dirty, no stories yet, pending marks for a final export) | Do the step it names. After a change, see [The scope changes after the backlog exists](10-new-source-midway.md#the-scope-changes-after-the-backlog-exists). |
| A check gave an unfavourable verdict | Read the findings. To go ahead on purpose, record a cited decision: your reason is kept, the verdict is not faked. |
| Another chat or terminal is working on the same project | Wait and try again. |
| An unexpected error | Keep the text it printed and report it. |

**How you know it worked.** The step you retried runs, and the next step moves on.

**If something goes wrong.** If the same refusal comes back after you did the step, ask for the full status and read the question counts: a question you thought closed may only be answered, not confirmed. More cases in plain words: [When something went wrong](13-when-something-went-wrong.md#a-command-refused).

Read the `sentinel error:` line, then the `next step:` line. `/next ACME_PORTAL` prints the one step that unblocks the project.

| Code | What it means | Common causes | What to do |
|---|---|---|---|
| 2 | The command line is wrong. | A required option is missing (`--source` on most commands, `--artifact`, `--story`, `--set`); a value outside the list; two `/split` or `/prototype` modes at once. | Fix the command; see the [command reference](16-command-reference.md). |
| 3 | The input is wrong. Nothing was written. | A `--source` file that does not exist, or a folder; a file that is not UTF-8 or not a supported format; an invalid project id; an unknown profile or genesis; an agent file with a quote that is not word for word; options that go together used alone (`/gaps --disposition` without `--id`, `/stakeholders` fields without `--add`, `/split --propose` or `/prototype --trace`/`--manual` without `--source`); a disposition on a checklist question; an illegal story move; a damaged `state.json`. | Fix what the message names and run again. A path is read from the folder you run Sentinel from. For `state.json`, see [When something went wrong](13-when-something-went-wrong.md#a-file-was-deleted-or-is-corrupted). |
| 4 | A step is missing first. | No workspace yet; anything before `/ingest`; `/compose` or `/self-review` before `/specs`; `/refine-backlog` or `/implementation-feedback` before `/backlog`; `/self-review --sufficiency`/`--crosses`, `/split` or `/prototype --trace` without a brief; `/view` of a document not generated yet; maturity `BLOCKED` (often the brief settings: see [A new request arrives](04-from-request-to-brief.md#a-new-request-arrives)); health `DIRTY` for `/backlog`, `/quality` or `/refine-backlog`; `/quality` with no stories; `/export --final` with pending marks; a strict gate in `sentinel.config.yaml`. | Do the step the message or `/next` names. |
| 5 | A check gave an unfavourable verdict. | `/validate` is not `VALID`; `/doctor` is not `PASS`. | Read the findings. To go ahead on purpose: `/validate ACME_PORTAL --override decisions.json`. |
| 6 | Another command is working on the same project. | A second chat or terminal runs a command on the same workspace. | Wait and run again (10 seconds); see [the workspace lock](19-appendix-security-admin.md#the-workspace-lock). |
| 1 | An unexpected error. | A genuine bug. | Keep the text and report it. |

If the same refusal returns: `/status ACME_PORTAL --full` and read the gap counts.

## You edited a file by hand

**When this happens.** You (or a colleague, or a script) changed a file that Sentinel writes, such as the open-questions list, the brief, the specs or a story. These are *governed artifacts*: only the command that owns each one should change it.

**What to do.**

1. See what Sentinel noticed.

   **Tell the assistant:** "Check the health of ACME_PORTAL."

   **You'll see:** A warning that a governed file was edited outside Sentinel, naming it, and telling you to revert the edit or carry it through the owning command or as a change.

   **What it means:** Before the next command that writes files, Sentinel keeps a copy of every hand-edited file. If that command then rewrites the file, it says where the edited text is kept. Your text is never lost.

   ```text
   /health ACME_PORTAL
   ```

   "Governed artifact edited outside the CLI: 01_discovery/gaps.md. Its bytes differ from the last command-produced version; revert the edit, or carry the change through the owning Sentinel command or /sync instead of hand-editing."

   > sentinel warning: /gaps changed hand-edited 01_discovery/gaps.md; the edited text is kept in .sentinel/hand_edits/2026-11-18T012830Z-gaps/. Carry the change through the owning command or /sync, then delete the copy.

   The copies live in `.sentinel/`, which is not in git.

2. Carry the change through the proper channel, using the text from the file or its kept copy.

   | Your edit was | Tell the assistant |
   |---|---|
   | A client answer | To process it as an answer |
   | New information or a decision | To add it as a change |
   | Better PRD wording | To compose it into the PRD with citations |
   | A backlog change | To refine the backlog, or to move the story |

   Then delete the kept copy. Or, if the edit was a mistake, undo it (from git or your editor's history).

   `/resolve-gaps`, `/sync --source`, `/compose`, `/refine-backlog` or `/story-status`.

**How you know it worked.** The health check no longer reports the hand edit or a kept copy.

**If something goes wrong.**

- The health check keeps saying the edited text was changed by a later command and is kept somewhere: delete that copy once you carried the change.
- In Claude Code, an agent that tries to edit a governed file is stopped by a hook that names the owning command. That is expected.
- The kept copies exist only on the machine that ran the command.

More detail: [When something went wrong](13-when-something-went-wrong.md#someone-edited-a-generated-file-by-hand).

`/health` says "Hand edit of 01_discovery/gaps.md was changed by a later command; the edited text is kept at ...".

## Something broke

**When this happens.** A wrong file went in, a wrong answer was applied, or a file is missing or damaged.

**What to do.** [When something went wrong](13-when-something-went-wrong.md) covers each case. The three most common:

- **You loaded the wrong file.**

  **Tell the assistant:** "I loaded the wrong first request. Replace it with input/the-right-request.md."

  **You'll see:** The new request replaces the first one; answered questions open again, and the result lists the saved answer files so you can apply them again.

  **What it means:** If the wrong file came later, retire it instead (see [A source was wrong or is outdated](10-new-source-midway.md#a-source-was-wrong-or-is-outdated)). [Details](13-when-something-went-wrong.md#a-wrong-file-was-ingested).

  ```text
  /ingest ACME_PORTAL --source input/the-right-request.md --replace
  ```

- **A wrong answer closed a question.** Do not edit the questions list. Ask the assistant to reopen it.

  **Tell the assistant:** "The answer to the question about users was wrong. Reopen it: the premise was false."

  **You'll see:** The question opens again, and the old closure stays on record.

  **What it means:** [Details](13-when-something-went-wrong.md#a-wrong-answer-was-applied).

  Send an answer file for that question with `Decision status: pending` and `Closure reason: reopened_false_premise`, then `/resolve-gaps`.

- **A file is missing or damaged.** Ask the assistant to generate it again (the brief or the PRD). The original sources and the project state cannot be regenerated: restore them from git or a backup. [Details](13-when-something-went-wrong.md#a-file-was-deleted-or-is-corrupted).

  Run the command that writes it again (`/brief`, `/specs`). Sources are under `00_raw/` and `07_changes/`, plus `state.json`.

Then ask for a health check and a validation.

```text
/health ACME_PORTAL
/validate ACME_PORTAL
```

**How you know it worked.** The checks no longer report the problem, and the assistant gives a normal next step.

**If something goes wrong.** If a command prints a traceback, that is a bug: keep the text and report it.

## Scenario 4: A command refuses, and how to recover

### The situation

You asked for something and the assistant stopped. This scenario shows each kind of refusal, what it means, and the one thing to do. The project is `ACME_PORTAL`.

Three questions always help: "What should I do next?", "What's the status?" and "Give me the full status." The first gives the one next step; the second leads with the verdict and what blocks it; the third adds the details.

```text
/next ACME_PORTAL
/status ACME_PORTAL
/status ACME_PORTAL --full
```

### 4a. The project or its first source is missing

**Tell the assistant:** "Show me the status of ACME_PORTAL." (before creating it) or "Write the specs." (before loading a request)

**You'll see:** The assistant says the project does not exist and offers to create it, or that no request is loaded yet and asks for the first file.

**What it means:** Do what it says: create the project, then load the first file.

```text
sentinel error: Workspace not found: ACME_PORTAL. Run /init ACME_PORTAL first.
```

```text
sentinel error: Cannot generate downstream artifacts before /ingest creates discovery artifacts.
next step: Run /ingest first.
```

### 4b. The specs refuse because questions are still blocking

**Tell the assistant:** "Write the specs for ACME_PORTAL."

**You'll see:** A refusal: the requirement maturity is blocked. A blocking question is open. If the brief settings were never confirmed, the assistant says so and suggests settings guessed from the request; check them, then confirm. If the specs still refuse, it says it is waiting for client answers and tells you to send the interview script and process the answers (scenario 1, steps 4 and 5).

**What it means:** There is no way around a blocking question.

```text
/specs ACME_PORTAL
```

```text
sentinel error: Cannot generate specs while requirement maturity is BLOCKED.
```

`/next` says *Confirm the brief settings* with a suggested command:

```text
/brief ACME_PORTAL --profile UI,API --genesis greenfield
```

Then: *Waiting for client answers: Send the client the interview script (/export --artifact gaps --format interview) and run /resolve-gaps when answers return.*

### 4c. The backlog, the quality check or the refinement refuses because health is dirty

**Tell the assistant:** "Update the backlog."

**You'll see:** A refusal that says why and what to do, with the first step to run. Four forms:

- **Something changed upstream.** It names the out-of-date files and the steps that rebuild them, in order. Do exactly those. The quality check and the refinement wait until the backlog has run.
- **The note changed the meaning of something.** A note with words such as "now", "instead" or "out of scope" asks you to check the links of that change. It lists what the change may touch. If the documents have to change, rebuild them in order; that clears it. If nothing has to change, record your review with a short reason.

  **Tell the assistant:** "I checked with the Product Owner: no story covers document upload; nothing downstream changes. Record the review."

  **You'll see:** The change, how many links you marked as reviewed (29), and health clean.
- **Something else keeps health dirty.** The refusal lists each finding with its fix, in the order to do them, and ends by telling you to run the backlog again. With one finding it is a single line (for example: decide the late change as accepted or rejected, then run the backlog again). The fixes, by finding:

  | Finding | Fix |
  | --- | --- |
  | Blocking questions remain open | Answer them, or decide a late change (scenario 9). |
  | The backlog contains stale stories after source changes | Review each story and move it back to ready (or draft). Regenerating the backlog does not clear it. |
  | Open implementation feedback blocks the Definition of Done | Resolve the findings with a new feedback file (scenario 10). This blocks the backlog, the quality check and the refinement on purpose. |
  | A change is not indexed in memory | Ask the assistant to rebuild the search memory. Commands index the records they add, so this usually means the local memory was lost (a moved or cloned workspace). |
- **Health was set dirty and nothing explains it any more.** The assistant tells you to recompute health, then run the backlog again.

Never edit a file to silence a finding.

```text
sentinel error: Cannot run /backlog while project health is DIRTY: knowledge changed after project-brief.md, prd.md, specs.md, BACKLOG.md, implementation_readiness.json were generated. Run /brief, then /specs, then /backlog.
```

`/quality` and `/refine-backlog` wait until `/backlog` has run (their list ends `... then /backlog, then /quality.`). `/next` gives the same steps.

Change of meaning:

```text
sentinel error: Cannot run /backlog while project health is DIRTY: Semantic change CHG-007 may invalidate downstream trace links (targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, SPEC-U-002). Review the targets, then run /brief, then /specs, then /backlog. If nothing downstream has to change, record the review instead with /trace ACME_PORTAL --reviewed CHG-007.
```

```text
/trace ACME_PORTAL --reviewed CHG-007 --reason "Checked with the Product Owner: no story covers document upload; nothing downstream changes."
```

```text
change_id: CHG-007
reviewed_links: 29
health: CLEAN
```

Several findings:

```text
sentinel error: Cannot run /backlog while project health is DIRTY. Do these in order:
1. Open implementation feedback blocks DoD for US-003 (2). Record the decision on each finding with /implementation-feedback ACME_PORTAL --source FILE (same id, status resolved).
2. Backlog contains Stale stories after source changes: US-001. Review each story against the change, then move it back: run /story-status ACME_PORTAL --story US-001 --set Draft.
3. Run /backlog again.
next step: Run /implementation-feedback ACME_PORTAL --source FILE, then /story-status ACME_PORTAL --story US-001 --set Draft, then /backlog.
```

Single finding: *Blocking gaps remain open. Decide the late change: run /gaps ACME_PORTAL --id GAP-CHG-FDC2C6 --disposition accepted|rejected. Then run /backlog again.*

| Finding | Fix |
| --- | --- |
| `Blocking gaps remain open.` | `/resolve-gaps`, or `/gaps --id GAP-CHG-... --disposition` (scenario 9). |
| `Backlog contains Stale stories after source changes: US-001.` | `/story-status ... --set Ready` (or `Draft`). |
| `Open implementation feedback blocks DoD for US-003 (2).` | A new `/implementation-feedback` file (scenario 10). |
| `CHG-007 is not indexed in memory.` | `/reindex ACME_PORTAL`. |

Last form: *Run /health to recompute project health, then run /backlog again.*

### 4d. The quality check before any story

**Tell the assistant:** "Run the quality check."

**You'll see:** It cannot run without stories in the backlog.

**What it means:** Write the backlog first.

```text
sentinel error: Cannot generate quality artifacts without backlog user stories.
```

### 4e. A story move is refused

**Tell the assistant:** "Mark US-001 as done."

**You'll see:** The move from draft to done is not allowed.

**What it means:** Stories move one step at a time:

| From | Allowed next |
| --- | --- |
| Draft | Ready, Blocked, Stale |
| Ready | Draft, In Progress, Blocked, Stale |
| In Progress | In Review, Blocked, Stale |
| In Review | In Progress, Done, Blocked, Stale |
| Done | Stale |
| Blocked | Draft, Ready, In Progress, Stale |
| Stale | Draft, Ready, Blocked |

By default a move to Ready or Done that misses Definition-of-Ready or Definition-of-Done items goes through with warnings. If the project is set to a strict gate, the move is refused and lists the missing items (acceptance classifications, implementation readiness score, a human owner). Fix them upstream (usually a gap or missing domain context), regenerate the backlog if needed, then move the story again.

```text
sentinel error: Illegal story transition: Draft -> Done.
```

Warnings read `DoR missing: ...`. With `backlog_gate: strict: true` in `sentinel.config.yaml`:

```text
sentinel error: DoR gate blocks Ready: Acceptance criteria must include fail-to-pass, pass-to-pass, and evidence classifications.; Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.40.; Assign a human owner with /story-status --owner before treating the story as Ready.
```

### 4f. A file the agent wrote was rejected

**Tell the assistant:** "Add the gap about photo size, quoting the request."

**You'll see:** A refusal: the quote is not found word for word in the raw input. An agent must cite real text, never invent it. Or, for a prototype trace, the refusal names the element and the exact text it must quote. Every reason is listed and nothing was stored.

**What it means:** Fix all of them and submit again. Never paraphrase a quote to get past the check: shorten it to the exact words in the source, or drop the finding.

```text
sentinel error: GAP-PHOTO-SIZE: the evidence quote is not found verbatim in the raw input. An agent must cite real text, never invent it.
```

```text
sentinel error: the trace was refused (1 finding(s)); nothing was stored: [quote_mismatch] elements[1] S2-E07: element_quote must be the literal text of S2-E07: 'The email or the password is not right.'
```

### 4g. A prerequisite is missing

**Tell the assistant:** "Confirm the release split." (no proposal yet) / "Trace the prototype." (no trace file) / "Draw the diagrams." (no brief yet) / "Add everything in the input folder." (a folder)

**You'll see:** Each time, a plain statement of what is missing (a stored proposal, a trace file, the brief) and the step to run; for a folder, it asks for one file at a time, or to scan the input and context folders for new or modified files.

**What it means:** Run the step the assistant names.

```text
sentinel error: /split --confirm needs a stored proposal; run /split --propose first
sentinel error: /prototype --trace needs --source TRACE.json (written with the sentinel-prototype-trace skill)
sentinel error: /view diagrams needs the brief: workspaces/ACME_PORTAL/02_requirements/project-brief.md does not exist.
next step: Run /brief ACME_PORTAL first.
sentinel error: --source must be a file, not a folder: input
next step: Pass one file at a time, or run /sync without --source to scan the input and context folders for new or modified files.
```

### 4h. The validation or the installation check is not green

**Tell the assistant:** "Validate ACME_PORTAL."

**You'll see:** Invalid, with a finding: here the backlog exists without its quality audit, because the quality check was never run.

**What it means:** Invalid is a structural problem. Fix each finding with the step that owns it and validate again. Advisory warnings about thin content do not change the verdict. If you decide to go ahead despite a finding, record your reasons as cited decisions; that does not turn the verdict green. For the installation check, fix what it lists; a missing optional extra is only a warning and still passes.

```text
/validate ACME_PORTAL
```

```text
verdict: INVALID
findings: Backlog exists without backlog_readiness_audit.
```

`--override PATH` takes a file of cited `DEC-*` decisions. For `/doctor`: a missing optional extra is only a `WARN` and keeps `PASS`.

### 4i. The workspace is busy

Only one command runs at a time per project. A second one waits (10 seconds by default) and then stops with a message naming the command that holds the project. Nothing was changed. Wait and try again.

| Exit | Meaning |
| --- | --- |
| 0 | Success |
| 1 | Unexpected error with a traceback: a bug, report it |
| 2 | Wrong usage: a mistyped command or flag (`unrecognized arguments: ...`) |
| 3 | Invalid input: a malformed or missing file, an illegal story move, a rejected proposal, a missing `--reason` or `--source` |
| 4 | Gate refusal: a missing prerequisite or the project's state (phase, health, maturity) |
| 5 | Unfavourable verdict: `/validate` not `VALID`, `/doctor` not `PASS` |
| 6 | Workspace busy (the wait is set by `SENTINEL_LOCK_TIMEOUT`) |

Read it with `echo $?` (Unix shells) or `$LASTEXITCODE` (PowerShell).

**Decision point.** Do not retry hoping for a different answer. Every refusal names a missing step; do that step.

---
