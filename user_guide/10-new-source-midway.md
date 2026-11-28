# A new source midway

<!-- inc9b-split -->

## Something changed after a meeting or an email

**When this happens.** New information arrives that is not an answered interview script: meeting notes, an email, a chat thread, a late blocker, a new version of a document.

**What to do.**

1. Load it as a traced change.

   **Tell the assistant:** "Add the notes of the steering meeting to ACME_PORTAL: input/meeting-notes.md."

   **You'll see:** What the change may affect, the questions it closed, new questions it opened, and any contradiction with other sources.

   **What it means:** Read the new questions: Sentinel's checklist runs on the note too.

   ```text
   /sync ACME_PORTAL --source input/meeting-notes.md --note "steering meeting"
   ```

2. **A late change to something already confirmed** (a note that reverses scope, a decision that replaces an assumption) does not reopen anything by itself. Ask the assistant to read the note and prove the change with quotes.

   **Tell the assistant:** "This board note may reverse a decision we already confirmed: input/board-note.md. Analyse it with quotes and register it."

   **You'll see:** For each change the analysis proves, a blocking question quoting both sides, and a request to confirm a late change.

   **What it means:** You decide each one. Accepting applies the change: the confirmed question reopens (its old answer stays on record) or the assumption is invalidated, and the brief and PRD are marked out of date. Rejecting closes it as a false alarm.

   ```text
   /sync ACME_PORTAL --source input/board-note.md --analysis change-analysis.json
   /gaps ACME_PORTAL --id GAP-CHG-3F9A1C --disposition accepted
   /gaps ACME_PORTAL --id GAP-CHG-3F9A1C --disposition rejected --reason "restates the old draft"
   ```

   The `sentinel-sync` skill writes the analysis; `/next` answers *Confirm a late change*. Answer the reopened question with `/resolve-gaps`.

3. If the file is a new version of an existing document, say which version governs. Sentinel never assumes the newest wins. See [Two sources contradict each other](#two-sources-contradict-each-other).

4. Regenerate what the change touched, in the order the assistant gives, then check.

   **Tell the assistant:** "Rebuild what the change made stale, then check the health of ACME_PORTAL."

   **You'll see:** Each rebuilt document, then a health check.

   **What it means:** Health is clean again once the stale documents are regenerated.

   ```text
   /health ACME_PORTAL
   ```

   Regenerate in the order `/next` or the refusal message gives.

**How you know it worked.** The change is stored with an impact report, and health is clean again once the stale documents are regenerated.

**If something goes wrong.**

- The assistant says it takes one file at a time, not a folder. To pick up every new or changed file in the input folders, ask it to scan them.
- An analysis whose quotes are not found in the note or the target is refused as a whole; nothing is written.
- Do not fix the brief, specs or backlog by hand. See [You edited a file by hand](13-when-something-went-wrong.md#you-edited-a-file-by-hand).
- After the backlog exists, a change usually makes health dirty: see [The scope changes after the backlog exists](#the-scope-changes-after-the-backlog-exists).

- "--source must be a file, not a folder": pass one file at a time, or run `/sync ACME_PORTAL` with no `--source`.
- The change is stored under `07_changes/`.
</details>

## Two sources contradict each other

**When this happens.** The request says one thing and a later document says another: "The invoice history is 12 months." against "The invoice history is 24 months."

**What to do.**

1. Load the later document as usual.

   **Tell the assistant:** "Add the steering minutes to ACME_PORTAL: input/steering-minutes.md."

   **You'll see:** A blocking question that quotes both lines with their sources and asks which value governs ("Which value governs for 'the invoice history'? Both sources stay anchored until someone decides."). A subject only one source mentions is not a contradiction.

   **What it means:** Sentinel compares short statements by subject across every source. A list of all contradictions is kept for you.

   ```text
   /sync ACME_PORTAL --source input/steering-minutes.md --note "steering meeting"
   ```

   The question is `GAP-CTR-...`, quoting `F-01 line 7` and `F-04 line 5`. `01_discovery/contradictions.md` lists every contradiction.

2. Ask which source governs on this kind of topic.

   **Tell the assistant:** "Which source wins for business topics between the request and the steering minutes?"

   **You'll see:** The winner (here the minutes) or "unresolved": no rule settles it and a person decides. Asking changes nothing.

   **What it means:** Sentinel applies fixed precedence rules, for example "Minutes govern business." and "A spec governs over an example; an example never closes a rule." They depend on the kind of source, taken from the file's path: a path that says meeting or minutes is meeting minutes, mail or slack is a mail or chat note, and client, response or interaction is a client document. For a file whose path says none of this, the kind stays unset and the assistant tells you so: tell it the kind ("F-04 is meeting minutes") and ask again.

   ```text
   /sources ACME_PORTAL
   /sources ACME_PORTAL --precedence business --between F-01,F-04
   /sources ACME_PORTAL --id F-04 --authority minutes
   ```

   Each file is a numbered source (`F-01`, `F-02`, ...). The `/sync` message for an unset kind: "F-04 has no source kind (authority `unclassified`), so no precedence rule can settle a contradiction it takes part in. Set it: /sources ACME_PORTAL --id F-04 --authority KIND (minutes, decision_record, client_document, interaction, tech_lead, spec, ...)."

3. Settle it. The contradiction is a question like any other. Save this as input/history-decision.md:

   ```markdown
   ### GAP-CTR-4BA12C
   - Answer: The invoice history is 24 months; the steering meeting of 2026-11-12 replaced the 12 months of the request.
   - Owner / source: Head of Billing
   - Evidence or reference: steering minutes 2026-11-12
   - Decision status: confirmed
   ```

   **Tell the assistant:** "Process the decision in input/history-decision.md."

   **You'll see:** The contradiction question closes, and the assistant no longer waits for it.

   **What it means:** The value that governs and who decided are on record.

   ```text
   /resolve-gaps ACME_PORTAL --source input/history-decision.md
   ```

4. If the old document is now obsolete as a whole, say so.

   **Tell the assistant:** "The original request is superseded by the steering minutes."

   **You'll see:** The assistant marks the old source as replaced.

   **What it means:** Or retire it (see [A source was wrong or is outdated](#a-source-was-wrong-or-is-outdated)).

   ```text
   /sources ACME_PORTAL --id F-01 --superseded-by F-04
   ```

**How you know it worked.** The contradiction question shows as closed and the assistant no longer waits for it.

**If something goes wrong.**

- The answer is "unresolved" even though one document is clearly the minutes: its kind is unset or wrong. Check the source list and correct the kind. The contradiction question says the same when one of its sources has no kind.
- Precedence is asked for one of nine topics; any other topic is refused with the list, and the two sources must be named.

- `--precedence` takes one of `business`, `scope`, `stack_to_be`, `behavior`, `api`, `compliance`, `legacy`, `design`, `rule`; it needs `--between` and takes no other option.
- Authorities: `minutes`, `decision_record`, `tech_lead`, `built`, `prototype`, `prototype_signoff`, `api_contract`, `norm`, `external_review`, `legacy_artifact`, `reconstruction`, `spec`, `example`, `own_artifact`, `client_document`, `interaction`, `unclassified`.
- While a contradiction is open, a resolved precedence gives an interim value marked `⏳` in the brief; an unresolved one gives none. A source that declares itself a draft only adds proposals, never facts. A source that cites a document never delivered opens a `GAP-CND-...` question. Rules: `sentinel/templates/source_routing.json`; options: [`sources`](16-command-reference.md#sources).
</details>

## A source was wrong or is outdated

**When this happens.** A loaded document turns out to be wrong, loaded by mistake, or replaced by a newer agreement, and it must stop counting.

**What to do.**

1. Find its number.

   **Tell the assistant:** "List the sources of ACME_PORTAL."

   **You'll see:** Every loaded file with its number, kind and status (current, replaced or retired).

   **What it means:** You need the number to retire the right one.

   ```text
   /sources ACME_PORTAL
   ```

2. Retire it, with the reason.

   **Tell the assistant:** "Retire the outdated deck F-06: it was replaced by the commercial agreement, F-07."

   **You'll see:** The source shown as retired with your reason, and the list of what was removed from Sentinel's search memory.

   **What it means:** The file stays on disk for audit, but its text no longer comes back in searches or context bundles. Every document gets a pending review item ("Content that relied on F-06") to check. Questions the file opened stay open: answer them ("not applicable" if they no longer apply). Facts already confirmed from it are not undone; if something confirmed was wrong, reopen it as described in [When something went wrong](13-when-something-went-wrong.md#a-wrong-answer-was-applied).

   ```text
   /sources ACME_PORTAL --id F-06 --retire --reason "outdated deck, replaced by the commercial agreement" --replacement F-07
   /sources ACME_PORTAL --id F-06 --cell brief/business --mark reviewed --reason "nothing relied on it"
   ```

   `--replacement` is optional. The text leaves the search memory: `/retrieve` and context packs stop returning it, and `/reindex` skips it.

3. If you retired the wrong one, bring it back.

   **Tell the assistant:** "Bring F-06 back, I retired it by mistake."

   **You'll see:** The source is current again and the search memory is rebuilt.

   **What it means:** Nothing is lost.

   ```text
   /sources ACME_PORTAL --id F-06 --current
   /reindex ACME_PORTAL
   ```

**How you know it worked.** The source list shows the row as retired with your reason, and a search for a phrase from that file no longer returns it.

**If something goes wrong.**

- The assistant needs a reason to retire a source, and only one change of validity at a time (replace, retire, expire or restore).
- For a wrong first request, replace it instead: see [When something went wrong](13-when-something-went-wrong.md#a-wrong-file-was-ingested).

- "--retire needs --reason: say why the source is dead."
- "Pass only one of --superseded-by, --retire, --expire or --current."
- For a wrong first request use `/ingest --replace`.
</details>

## The scope changes after the backlog exists

**When this happens.** The backlog is written, and a decision changes what the project knows: an assumption proven wrong, a new data source, a changed rule.

**What to do.** Tell the assistant about the change, then let it walk you through the steps. It always knows which step is next.

1. Load the decision.

   **Tell the assistant:** "The sponsor sent a note that changes the scope: input/sponsor-note.md. Add it to ACME_PORTAL."

   **You'll see:** The assistant confirms the note was added and warns that the brief, the PRD, the specs and the backlog are now out of date. The project health shows as dirty.

   **What it means:** *Health* is Sentinel's structural check: clean means nothing is out of date or broken. Dirty means the documents no longer match what the project knows, so they must be regenerated.

   ```text
   /sync ACME_PORTAL --source input/sponsor-note.md --note "sponsor note"
   ```

2. Try to update the backlog.

   **Tell the assistant:** "Update the backlog for ACME_PORTAL."

   **You'll see:** The assistant refuses and explains why: what the project knows changed after the brief, PRD, specs and backlog were generated. It lists the steps to do, in order: the brief, then the specs, then the backlog.

   **What it means:** This is expected, not a failure. Sentinel will not build a backlog on documents that are older than the change.

   ```text
   /backlog ACME_PORTAL
   ```

   > sentinel error: Cannot run /backlog while project health is DIRTY: knowledge changed after project-brief.md, prd.md, specs.md, BACKLOG.md, implementation_readiness.json were generated. Run /brief, then /specs, then /backlog.

3. Run the steps it named.

   **Tell the assistant:** "Go ahead: regenerate the brief, then the specs, then the backlog."

   **You'll see:** The assistant does each step and reports it. After each one, the list of what is left gets shorter. When the brief and the specs are regenerated, the backlog runs, and regenerating the backlog clears the last finding.

   **What it means:** The documents match the change again. Asking "what next?" at any point gives the same next step.

   ```text
   /brief ACME_PORTAL
   /specs ACME_PORTAL
   /backlog ACME_PORTAL
   ```

   `/next` names the same next command at every step.

4. Check quality again.

   **Tell the assistant:** "Check the quality of the backlog again."

   **You'll see:** The quality report. If the backlog has not been regenerated yet, the assistant tells you to do that first. The same goes for refining the backlog.

   **What it means:** Quality is only checked on a backlog that is up to date with the change.

   ```text
   /quality ACME_PORTAL
   ```

   Until `/backlog` has run, it refuses ("Run /backlog, then /quality."), and so does `/refine-backlog`.

5. **Stale stories.** When the change touches a part of the specs, the stories built from it are marked stale, and the assistant refuses to update the backlog until you review them.

   **Tell the assistant:** "Story US-001 is stale after the change. I reviewed it; put it back to draft."

   **You'll see:** The assistant explains that the backlog contains stale stories after the source change (it names them, for example US-001), and that regenerating does not clear them. After your instruction it confirms the story is back to draft.

   **What it means:** A person has to look at each affected story and decide what happens to it. A stale story can go back to draft, to ready or to blocked, never straight to done. Only a real change makes a story stale: moving another story forward never does.

   ```text
   /story-status ACME_PORTAL --story US-001 --set Draft
   ```

   The refusal and `/next` give the exact command.

6. **A change of meaning.** When the note uses words that signal a change of meaning ("now", "instead", "must not", "replaces", "out of scope", and similar), Sentinel also asks you to check the links between the documents that this change may touch.

   **Tell the assistant:** "I checked with the Product Owner: no story covers document upload, so nothing downstream has to change. Record that review."

   **You'll see:** Before this, the assistant says it cannot update the backlog while a change of meaning is waiting for review, and lists what the change may touch (the questions, decisions, brief, PRD and specs). After your instruction it shows the change, how many links you marked as reviewed, and that the project is clean if nothing else is open.

   **What it means:** You read the change against those documents. If they have to change, regenerating them after the change clears the finding. If nothing has to change, your short reason is recorded instead. A later source without those words does not clear the finding for you.

   `/health` and the `/backlog` refusal say:

   > sentinel error: Cannot run /backlog while project health is DIRTY: Semantic change CHG-007 may invalidate downstream trace links (targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, SPEC-U-002). Review the targets, then run /brief, then /specs, then /backlog. If nothing downstream has to change, record the review instead with /trace ACME_PORTAL --reviewed CHG-007.

   `/next` gives the same text, titled *Review the semantic change*. To record the review:

   ```text
   /trace ACME_PORTAL --reviewed CHG-007 --reason "Checked with the Product Owner: no story covers document upload."
   ```

**How you know it worked.** The assistant tells you the project is clean and the quality check runs. Asking "what next?" returns to the normal backlog steps.

**If something goes wrong.**

- The assistant refuses to update the backlog and lists several problems: each comes with its fix, in the order to do them, and it ends by saying to run the backlog again. Do them in that order.
- The assistant refuses because of an open blocking question or open feedback from the development team: deal with that first, as it explains.
- The assistant says the change you named is not the one waiting for review, and gives the right one: use the one it names. If it says no change is waiting for review, there is nothing to record.

- `/backlog` refuses with several findings: it lists each one with its fix and ends with "Run /backlog again." The `next step:` line chains the same commands.
- `/trace --reviewed` answers "CHG-009 is not the change waiting for review; /health names CHG-007.": use the id `/health` gives. "No semantic change is waiting for review" means there is nothing to record.

The refusal and `/next` use the same list, built from the `/health` findings: `/reindex` for a record not indexed in memory, the `GAP-CHG` decision or `/resolve-gaps` for a blocking question, `/implementation-feedback` for open feedback, `/story-status ... --set Draft` for each `Stale` story, then the regeneration chain (`/brief`, `/specs`, `/backlog`) for a knowledge change or a change of meaning. `/backlog`, `/quality` and `/refine-backlog` check the staleness markers even when `state.json` says `CLEAN`, so a command that set health on its own criteria cannot let them run on specs older than the brief. The review is stored in `state.json#suspicious_trace_links.reviewed` and on each flagged edge of the traceability graph (`review_status: reviewed`).

## Choosing between answering questions and adding a change

Use the answers channel when the file has answered question sections: the goal is to close known questions.

Use a change (adding a source) when the information is new or not tied to a question: a meeting note, an email, a new document version, a prototype. The goal is to register it and see its impact. Prose is stored, not interpreted; to change something already confirmed, add a cited analysis (scenario 9).

Often you use both: the answers first, then a change for what goes beyond them.

Use `/resolve-gaps` for `### GAP-...` sections that someone answered. Use `/sync` for new information; add `--analysis` for a cited analysis.

Where each of the 39 commands appears. "S" is the smaller situations. For flags, gates and outputs see the [command reference](16-command-reference.md).

| Command | Scenario | Command | Scenario |
| --- | --- | --- | --- |
| `/doctor` | 1, 4 | `/stakeholders` | 2 |
| `/init` | 1, 2, 4, 7 | `/sources` | 3 |
| `/ingest` | 1, 2, 6, 7 | `/context-request` | 7, S |
| `/gaps` | 1, 2, 9 | `/export` | 1, 2, S |
| `/annotate` | 2, 4 | `/specs` | 1, 3, 4, 5, 9 |
| `/challenge` | 2 | `/compose` | S |
| `/scrutinize` | 7 | `/self-review` | 2, S |
| `/assume` | 2 | `/backlog` | 1, 3, 4, 5, 9, 10 |
| `/resolve-gaps` | 1, 2, 3, 9 | `/refine-backlog` | 8, 10 |
| `/maturity` | 1, 2 | `/backlog-status` | 8 |
| `/brief` | 1, 2, 3, 4, 7, 9 | `/story-status` | 4, 5, 8, 10 |
| `/harvest` | 7 | `/implementation-feedback` | 10 |
| `/split` | 5 | `/quality` | 1, 3, 5, 9 |
| `/prototype` | 6 | `/trace` | 1, 4, 5 |
| `/sync` | 3, 6, 9 | `/health` | 1, 3, 4, 8, 9, 10 |
| `/retrieve` | 3, S | `/validate` | 1, 4, 5 |
| `/reindex` | 4, S | `/status` | 1, 2, 4, 5, 9 |
| `/view` | 1, 5, 6 | `/next` | 1, 4, 9, 10 |
| `/dashboard` | 8, S | `/extract` | 11 |
| `/cross` | 11 | | |

Modes and flags, and where they appear: `/gaps --top` and `--disposition` (2, 9); `/scrutinize --lens` and `--mode anchors` (7); `/self-review --sufficiency` (2) and `--crosses` (S); `/sync --digest` (3) and `--analysis` (9); `/export --format interview` (1, 2) and `--final` (S); `--release rN` (5); `/prototype --inventory|--trace|--manual` (6); `/split --assess|--propose|--confirm|--move|--close` (5); `/context-request --id --status` (7, S); `/ingest --replace` (5); `/trace --reviewed` (4).
