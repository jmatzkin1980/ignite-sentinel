# Open a change

<!-- inc9b-split -->

## The system already exists

**When this happens.** The project extends, integrates with or replaces a system whose code you have on your machine (*brownfield*).

**What to do.**

1. Say so.

   **Tell the assistant:** "This extends an existing system. Set the brief as an API project, brownfield extension."

   **You'll see:** The brief settings confirmed.

   **What it means:** Add "document what exists" if the brief should describe what is built rather than what will be built.

   ```text
   /brief ACME_PORTAL --profile API --genesis brownfield-extension
   ```

   Add `--validation-direction built` for the second case.

2. Ask the assistant to read the code.

   **Tell the assistant:** "Harvest the billing code at ../billing-api for ACME_PORTAL, block by block, tagging every claim."

   **You'll see:** A harvest in blocks B0 to B5; each line is tagged as a fact with its file, an inference, not found, out of code, or a divergence.

   **What it means:** The code never leaves your machine.

   Skill: `sentinel-brownfield-harvest`.

3. Load it.

   **Tell the assistant:** "Register the harvest: input/harvest.md."

   **You'll see:** The coverage per tag and the questions opened.

   **What it means:** Facts feed the technology section of the brief. Topics outside the code become non-blocking domain questions. Each difference between a README and the code opens a high-severity question.

   ```text
   /harvest ACME_PORTAL --source harvest.md
   ```

**How you know it worked.** The brief shows the harvest coverage per tag.

**If something goes wrong.** The assistant rejects the harvest and lists each bad line, for example a fact without its file, or a repository not declared in the inventory block. One bad line rejects the whole file. You may deliver one block at a time: the first file needs the inventory block, and a block delivered again replaces that block only.

"Harvest rejected" lists each bad line. The first file needs B0.

## A change on something that already exists

**When this happens.** The request is a change or a new feature on a system that is already running, and you want it matured on its own, with its own questions, without touching the project's artifacts. A note that only updates what you are already maturing is not this: use [Something changed after a meeting or an email](10-new-source-midway.md#something-changed-after-a-meeting-or-an-email).

**What to do.**

1. Open the change.

   **Tell the assistant:** "This is a change on something that already exists. Open it for ACME_PORTAL: input/change-note.md."

   **You'll see:** A change, `CHG-001`, with only the short scope round: objective, users, scope, and what the product does today against what it should do.

   **What it means:** The change matures apart from the project; nothing of the project is rewritten.

   ```text
   /ingest ACME_PORTAL --source input/change-note.md --change
   ```

2. Load what the system already says, saying what each document is.

   **Tell the assistant:** "Here is the architecture document of the current system: input/sad.md. It is the baseline of CHG-001 for ACME_PORTAL." Other roles: "this is the prototype of the new design" (`diseno_nuevo`), "this is the brief of the previous release" (`plan_previo`).

   **You'll see:** The document registered as a source with its role, and its `F-NN`. If the request cites another version of it, a blocking question opens asking which version governs.

   **What it means:** Only a document registered as the baseline can close a question `by_baseline`; a file copied by hand into `00_raw/` never does. If nothing is built yet, tell the assistant to waive the baseline and give the reason.

   ```text
   /sources ACME_PORTAL --load input/sad.md --role linea_de_base --change CHG-001
   /sources ACME_PORTAL --change CHG-001 --no-baseline --reason "nothing is built yet"
   ```

   The second line is the alternative when there is no baseline.

3. Answer the scope with a border, then keep answering.

   **Tell the assistant:** "Process the answers in input/scope.md for change CHG-001 of ACME_PORTAL." To get the change's questions again: "Regenerate the questions of CHG-001."

   **You'll see:** With a valid `Borde:` block, the review round opens, scoped to the change and its border.

   **What it means:** One bad border line rejects the whole file and nothing is written. When a question offers lettered options, the answer names its choice in an `Opción:` line (`Option:` in English); an answer that names several options without that line does not close. The person in `Owner / source` decides; if someone else wrote the text, add `Redactado por:` (`Drafted by:`), and the report shows who decided and who drafted. If the request itself cites an earlier version of itself, the question for the version governing offers it as option (D) or does not open. The full walkthrough, with the border format, is [Scenario 11](12-scenarios-change.md#scenario-11-a-change-on-something-that-already-exists).

   ```text
   /resolve-gaps ACME_PORTAL --source input/scope.md --change CHG-001
   /gaps ACME_PORTAL --change CHG-001
   ```

4. Cross the request with the existing system, the prototype and itself.

   **Tell the assistant:** "Compare the request of CHG-001 with the existing system" (it reads the code and the baseline), "cross the request with the prototype" and "check whether the request contradicts itself." If there is no prototype, or you read it and found nothing, say so: the cross-read is waived with a reason, or recorded as read with nothing found.

   **You'll see:** For each cross-read, a count per tag: `RESPALDADO` (the design backs it), `SIN RESPALDO EN DISEÑO` (the request asks for it and the design does not show it), `SOLO EN DISEÑO` (the design shows it and the request does not mention it), `DIVERGENCIA`, `CONTRADICCIÓN` or `SIN HALLAZGOS`. Every divergence and contradiction opens a blocking question; the other two flag their element for the extraction. The not-found parts of the harvest come back as candidate new surfaces, and the assistant asks you to accept or decline each.

   **What it means:** Every finding quotes the request and the design word for word, and Sentinel checks each quote against the document. The cross-read goes stale if you load a new request or prototype afterwards. Sentinel asks for all three before it inventories the request.

   ```text
   /harvest ACME_PORTAL --source harvest.md --change CHG-001
   /cross ACME_PORTAL --change CHG-001 --kind diseno --claims cruce_diseno.md
   /cross ACME_PORTAL --change CHG-001 --kind contradicciones --skip --reason "the request has no contradictions to cross"
   /cross ACME_PORTAL --change CHG-001 --accept-new NEW-1A2B3C --type pantalla --name "Historial de aprobaciones"
   ```

   The claims file and its tags are in the [`/cross`](16-command-reference.md#cross) entry.

   **Already decided.** If a question the cross-read opens is one you already decided in this change (a contradiction that an earlier divergence answered, say), Sentinel does not ask it twice: it is born `PRE_DECIDED`, with your earlier answer loaded and its source named, and it does not block. To confirm it, tell the assistant "Yes, the earlier answer holds for GAP-CON-1A2B"; to change it, answer it again; to refuse the earlier answer, answer it as pending. A suggestion that only looks like an earlier answer, or something the request already asked Design for (`PD-nn`), is shown on the question but never confirmed for you: `--accept-prior` refuses it and you answer it in the file. A question counts as already decided only when the earlier decision covers it (the same quoted statement or the same rule of the request); a critical one stays open. If you send the file back with that section untouched, it stays pending and Sentinel reminds you how to confirm it. If you later reopen or change the earlier decision, the questions that took it are updated: reopened ones go back to open, changed ones show the new answer marked as changed.

   ```text
   /gaps ACME_PORTAL --change CHG-001 --id GAP-CON-1A2B --accept-prior
   ```

   **Do the lenses agree?** Once the three cross-reads and the new surfaces are decided, `/next --change` asks for one more reading before the extraction (`coherence`). Tell the assistant: "Check whether the lenses of CHG-001 agree." It reads a view of the change by lenses (scope, business, product, design, technical) that Sentinel writes at `01_discovery/CHG-001/coherence/view.md`, looks for conflicts and for missing counterparts (a screen with no endpoint, a rule with no step), and reports each with literal quotes. Each one opens a question. Deterministic checks run alongside; their warnings are leads, not questions. If you read it and found nothing, or it does not apply, say so and give the reason: the step is recorded as read or waived. If the change moves afterwards, the reading goes stale and `/next --change` asks for it again. What moves it includes the request, the border, the cross-reads, a harvest (the harvest is shared by the whole workspace, so a harvest run for another change also does) and the language of the change; a waive (`--skip --reason`) clears the step on a change that was already finished before this reading existed.

   ```text
   /self-review ACME_PORTAL --crosses --change CHG-001
   /self-review ACME_PORTAL --crosses --change CHG-001 --source crosses.json
   /self-review ACME_PORTAL --crosses --change CHG-001 --skip --reason "nothing to cross in this change"
   ```

   The first line only builds the view and reports the checks. A file with `{"crosses": []}` records a reading that found nothing; one rejected cross rejects the whole file.

   **A new source arrives halfway.** The client sends version 2 of the request (or a new prototype, or the baseline you were missing) after some cross-reads are recorded.

   **Tell the assistant:** "The client sent a new version of the request for CHG-001; it replaces the first one." The assistant loads it with the role it plays and asks you which version governs before it confirms: the newest never wins on its own. Then: "Cross only what the new request touched."

   **You'll see:** A report, `01_discovery/CHG-001/sync_report.md`, with the claims Sentinel carried (their quote is still literal in the new version, so their questions and answers stay as they were), the claims and elements to read again, and the exact command to record them. `/next --change CHG-001` asks for `crosses` with `--delta`; a design version always asks for it. If you did not confirm which version governs, `/next --change` names it once, with the command.

   **What it means:** Nothing is crossed again from scratch. The delta replaces only the touched claims; a question you already answered stays answered unless its claim changed. A baseline loaded after the harvest asks for the harvest again.

   ```text
   /sync COMPRAS_ALTAS --change CHG-001 --source v2/pedido.md --role pedido --supersedes F-02
   /cross COMPRAS_ALTAS --change CHG-001 --kind diseno --claims cruce_delta.md --delta
   /sources COMPRAS_ALTAS --id F-02 --superseded-by F-07
   ```

   `/sync --change` without `--source` scans the shared role folders (the files not yet registered; it skips those of another change), so confirm with the BA which change they belong to. Confirming with `/sources --superseded-by` runs the same report.

   **Challenge the change.** Before the lenses close, you can ask what nobody is asking. Tell the assistant: "Challenge the change CHG-001: what is nobody asking?" (or "scrutinize it by lens", "read it for meaning"). The assistant writes its findings quoting only the change's own text (the request, your answers, the brief, the baseline and the design) and Sentinel checks each quote. The questions open in the change (`01_discovery/CHG-001/gaps.md`), the report is `challenge_report.md` (or `scrutiny_report.md`, `agent_annotation_log.md`) next to it, and a blocking question makes `/next --change` ask for the lenses again. The project's own gaps do not move.

   ```text
   /challenge COMPRAS_ALTAS --source findings.json --change CHG-001
   /scrutinize COMPRAS_ALTAS --source scrutiny.json --change CHG-001
   /annotate COMPRAS_ALTAS --source analysis.json --change CHG-001
   ```

   The implementability probe and the anchors review do not go with `--change`.

5. Extract the request element by element.

   **Tell the assistant:** "Go through everything the request of CHG-001 says and propose what each element becomes."

   **You'll see:** The list of rules, criteria, stories and decisions of the request with the lines of each, a reading plan in batches, a cited proposal for each (with the lines the assistant read) and the coverage (how many are confirmed out of the total).

   **What it means:** Nothing is confirmed on your behalf. You confirm by section, and a section goes into the brief with the literal text of the request. What Sentinel flagged (a contradiction with the baseline, an element the design does not back) you confirm one by one; an element read only in part is not confirmed until the reading is completed ("Completar las lecturas parciales"). To check the work, ask "re-read a sample of what we confirmed": each element that differs goes back to proposed. The change is `done` only with the whole request covered.

   ```text
   /extract ACME_PORTAL --change CHG-001
   /extract ACME_PORTAL --change CHG-001 --proposals proposals.md
   /extract ACME_PORTAL --change CHG-001 --confirm all
   /extract ACME_PORTAL --change CHG-001 --confirm-item RN-04
   /extract ACME_PORTAL --change CHG-001 --verify --sample 10
   /extract ACME_PORTAL --change CHG-001 --verify-result verification.md
   ```

## Next

- [Flow and step matrix](15-flow-step-matrix.md)
- [Consolidate and deliver the change](08-consolidate-and-deliver-a-change.md)
