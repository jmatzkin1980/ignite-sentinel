# Consolidate and deliver a change

<!-- inc9b-split -->

## A change on something that already exists

6. See whether the change is ready, class what is left and export the final brief.

   **Tell the assistant:** "Is CHG-001 ready?" Open questions that do not block are `construccion` by default and hold the change back; if one is not needed to build, say so: "The Purchasing area resolves GAP-SED-1A2B, it does not stop the build." Then: "Export the final brief of CHG-001."

   **You'll see:** A verdict (`READY`, `READY_WITH_WARNINGS` or `NOT_READY`) with what blocks it, and the brief of the change in the format of the project brief, sealed with status, date, verdict, coverage and deferred items. After the export, `/next --change` goes on to the specs.

   **What it means:** `--final` refuses while the verdict is `NOT_READY`: class each open question first (the message and `/next --change` name the command). The final brief is the milestone before `/specs --change`. If the change changes afterwards, the export is out of date and `/next --change` asks for it again. `/status --change` also tells you why a workspace is not `CLEAN`.

   ```text
   /status ACME_PORTAL --change CHG-001
   /gaps ACME_PORTAL --change CHG-001 --id GAP-SED-1A2B --impact operativo --reason "the Purchasing area resolves it"
   /export ACME_PORTAL --artifact brief --change CHG-001 --final
   ```

**Consolidating the brief before the final export.** When a closed decision changes a rule of the request (the design governs and the threshold is 1.000.000, not 5.000.000), the final brief must read as one text, not as the old rule next to the decision. Sentinel marks each element a decision touches as pending to consolidate, and `/next --change` says so (`consolidate`).

**Tell the assistant:** "Apply the decisions to the brief text for CHG-001" (it writes the new text of each element, using only words of the request and of your answer, and shows it to you). Then confirm each one: "Confirm the replacement of RN-02." If you answered that the request governs, nothing else is needed: the element stays as written. Only when a decision does change the content and you still want the request text: "Keep the request text for RN-04, the decision only affects the prototype." Finally: "Give me the final consolidated brief of CHG-001."

**You'll see:** For each element, its new text next to the decision it comes from; `/status --change` counts how many are included, modified, excluded or pending. The final brief carries the decisions applied with their `GAP` reference, the requirements as the literal text of the request (no EARS rows), what was left out only under 6.2 "No entra", and the annex `A.decisions` with the record of decisions. The working export (the draft) does not change.

**What it means:** A closed decision linked to an element that does not choose an option keeping the request text leaves the element pending to consolidate; the final export is refused until you confirm a replacement or keep the text, one element at a time, with your reason. The assistant never invents a sentence: a number, amount or date that is not in the request or in your answer, or a lost "no", is refused, and so is a "no" the request and your answer do not have, unless it declares an extension, which you confirm on its own. The consolidation table (`01_discovery/CHG-001/consolidation_control.md`) is internal; it is not part of what you send.

```text
/extract ACME_PORTAL --change CHG-001 --consolidate consolidation.md
/extract ACME_PORTAL --change CHG-001 --confirm-replacement RN-02
/extract ACME_PORTAL --change CHG-001 --keep-text RN-04 --gap GAP-DIS-3F9A1C07 --reason "the decision only affects the prototype"
/export ACME_PORTAL --artifact brief --change CHG-001 --final
```

The file has one block per element: `### RN-02`, `Decisión: GAP-…`, `Líneas: 31` and `Texto: …` (see the example in the skill `sentinel-project-brief`).

**The specification and the stories of the change.** Say "Give me the change specs an AI can build from" and the assistant runs `/specs --change CHG-001`: `03_specs/CHG-001/specs.md` has one section per functionality (the surface of the border the requirements act on), each with eight blocks (objective, as-is, to-be, interfaces it touches, no regression, decisions that affect it, assumptions and open items, order and dependencies). Every block quotes what is registered, with the line it comes from, and says `sin dato registrado` when there is nothing: it never invents. Then say "Slice the change into stories" (`/backlog --change CHG-001`): the units of one functionality and one Delta become one story, a group of more than 5 units is split by SPIDR, a new surface that stories use becomes an enabler that goes first, and the change has its own plan, `04_backlog/CHG-001/SLICE-PLAN.md`. Specs or backlog from a version before 0.32 are read as `old`, and `/next --change` asks to generate them again. A change split into releases (`/split --change`) is derived one release at a time with `--release rN`.

**The quality of the change's stories.** Say "Check the quality of this change's stories" and the assistant runs `/quality --change CHG-001`: it audits only the stories of the change, writes `05_quality/CHG-001/` (test cases and the readiness audit, in the change's language) and keeps the verdict in the change, so `/status --change CHG-001` shows it and the project's own `/quality` is untouched. `/next --change CHG-001` asks for it between the backlog and the validation; if you edit a story afterwards it asks again. In a workspace that only holds changes, "check the project quality" is refused and points to the same command with `--change`; so is `/maturity`, which measures a project brief that does not exist (see the change's readiness with `/next --change`).

```text
/quality ACME_PORTAL --change CHG-001
```

**The PRD of the change.** With the final brief current, "Generate the change PRD for CHG-001" runs `/specs --change CHG-001`, which writes `03_specs/CHG-001/prd.md` in the format of the project PRD, built from the consolidated final text, next to the specs. If the final brief is missing or stale it says the PRD is pending and tells you to export first. When the final brief changes, the PRD and the specs are out of date and `/next --change` asks for them again.

```text
/specs ACME_PORTAL --change CHG-001
```

**Moving on without an answer, delegating and reviewing.** Along the way you can decide things the questions do not force you to decide with the client.

**Tell the assistant:** "Record this as an assumption to validate with Design", "Confirm the extraction on my behalf", "Give me something to review the border with the client" and "We keep it as one change". Say who validates, and give the reason in your own words.

**You'll see:**

- An assumption closes its question as `assumed`: it is counted apart (`/status --change` shows how many are open and who validates them), the verdict warns about it without blocking, and the brief lists it. It is not a decision: it does not preload later questions and the decisions view shows it apart, as "to validate". When Design answers, you validate it (the question stays closed as an answer) or invalidate it (the question opens again).
- A delegation confirms the extraction, or a question, in your name. It carries your words, it is listed "to review" in the brief and the exports, and what Sentinel flagged (an extension of the request, a speculative mark such as 🔮 or "a confirmar") is held anyway and confirmed one by one. You ratify a delegated element with a plain confirmation.
- A clash between two decisions you already made is not resolved by the assistant: it opens a `GAP-CHQ-*` question that comes back to you. You answer it with `Opción: A` (the first decision governs) or `Opción: B`: the other decision is marked as replaced and stops showing as a fact.
- Two review views for people outside the tool: the border explained surface by surface (`borde`) and the decisions by domain (`decisiones`), with the FAQ and the interview of the change's questions.
- When the escalation warning says the request looks like several changes and you decide to keep it as one, you say so once, with your reason, and the warning stops repeating. The threshold follows the size of the request.

**What it means:** The assistant only transcribes what you said. An assumption, a delegation or a decision to keep one change is yours: it is never taken on your behalf.

```text
/assume ACME_PORTAL --change CHG-001 --source assumptions.json
/assume ACME_PORTAL --change CHG-001 --id ASM-HISTORIAL --validate --reason "Design confirmed it in the review"
/assume ACME_PORTAL --change CHG-001 --id ASM-HISTORIAL --invalidate --reason "Design does not accept it"
/extract ACME_PORTAL --change CHG-001 --confirm all --delegated --note "the BA delegated the confirmation"
/export ACME_PORTAL --artifact borde --change CHG-001
/export ACME_PORTAL --artifact decisiones --change CHG-001
/view ACME_PORTAL --artifact decisiones --change CHG-001
/sources ACME_PORTAL --change CHG-001 --keep-single --reason "the release ships together"
```

In an answer file, an assumption is `Estado de decisión: supuesto` with `Valida: Diseño` and a quote of the request as evidence (between quotation marks, at least 4 words); a delegated confirmation adds `Confirmado por: delegación del BA`, and you ratify it by answering again without that line. Processing the same assumption again never reopens or closes anything once it was validated or invalidated.

**If something goes wrong.** `/next --change CHG-001` always names the step in progress (`crosses`, `cross_new_surfaces`, `extract_inventory`, ...), and `/status --change CHG-001` shows the cross-reads and the coverage. `/brief --change CHG-001` compiles the change's brief (see [Scenario 11](12-scenarios-change.md#scenario-11-a-change-on-something-that-already-exists)); the change's specs are built with `/specs --change CHG-001` (a document organized by functionality, with only the data you registered), and its stories with `/backlog --change CHG-001`: stories cut by functionality under an epic of its own, with the preserved behavior as pass-to-pass criteria. If the project already has stories, the answer of each modified or removed requirement says which ones it affects (`Afecta`); those become `Stale`, or get a change request when they are already implemented. `/backlog` without `--change` is refused in a workspace that only has changes. Once the backlog exists, `/validate --change CHG-001` checks the change against its border (each answer names its surfaces with `Superficie`), and `/next --change CHG-001` tells you the next step of the change, ending in `done`. `/next` and `/status` also warn when the border looks too big for a change (several processes, new roles, a contract third parties use): the warning never blocks, you decide whether to split the change.
