# Scenarios: a change

<!-- inc9b-split -->

## Scenario 7: An existing system

### The situation

ACME wants customers to pay invoices in instalments (`ACME_BILLING`). The billing system already exists in code, on your machine. Before the brief says anything about the current architecture, you want what the code actually does, as cited evidence rather than recollection.

### Steps

1. **Start the project and tell the brief it extends an existing system.**

   **Tell the assistant:** "Start ACME_BILLING from input/client_requirement/billing-extension.md. It integrates with an existing billing system and has a user interface; it extends what exists. It's something to build."

   **You'll see:** The project created, the request loaded, and the brief settings confirmed.

   **What it means:** Settings that contradict each other are not confirmed: a migration on a greenfield build shows "profile MIG implies genesis brownfield-replacement, declared greenfield". If the brief documents something already built, say so; then differences between code and brief are reported, not treated as work to do.

   ```text
   /init ACME_BILLING
   /ingest ACME_BILLING --source input/client_requirement/billing-extension.md
   /brief ACME_BILLING --profile INT,UI --genesis brownfield-extension --validation-direction to-build
   ```

   `confirmed: true`. `--profile MIG --genesis greenfield` shows `confirmed: false` and *contradiction: profile MIG implies genesis brownfield-replacement, declared greenfield*. Use `--validation-direction built` for a brief of something already built.

2. **Have the agent harvest the code.**

   **Tell the assistant:** "Harvest the billing system at ../billing-api for ACME_BILLING. Read the code block by block and tag every claim."

   **You'll see:** A harvest in six blocks (inventory, architecture, data, integrations, security and constraints, operations). Every claim carries a tag: a *fact* read in a named file, an *inference* the code does not state, *not found* (looked for and not there), *out of code* (only a person can say, such as owners or SLAs), or a *divergence* (the documentation and the code disagree). For example: the billing API is a Flask app (fact, with its file); no client for the bank is present (not found); the README documents partial payments but the code rejects any amount below the invoice total (divergence).

   **What it means:** The code never leaves your machine; only structure and behaviour are recorded.

   The `sentinel-brownfield-harvest` skill writes a Markdown file:

   ```text
   ## B0 Inventory
   - repo: billing-api - services/billing-api

   ## B1 Architecture and components
   - [FACT billing-api:src/app.py] The billing API is a Flask app with an invoices blueprint.
   - [INFERRED] Invoices are issued by a nightly job, because its scheduler entry is named nightly-invoices.

   ## B3 Integrations
   - [NOT FOUND billing-api:src/clients/] No client for the bank is present.
   - [OUT OF CODE owners] Who owns the payment reconciliation process.
   - [DIVERGENCE billing-api:README.md] The README documents partial payments; the code rejects any amount below the invoice total.
   ```

   | Tag | Meaning |
   | --- | --- |
   | `[FACT repo:file]` | Read in that file |
   | `[INFERRED]` | A deduction the code does not state |
   | `[NOT FOUND where]` | Looked for and not there |
   | `[OUT OF CODE topic]` | Only a person can say. The topic is one of `owners`, `sla`, `volume`, `purpose_and_retention`, `regulation`, `negotiability`, `role_administration`, `flag_removal_date`, `latency_targets`, `why_without_adr`. |
   | `[DIVERGENCE repo:file]` | The documentation and the code disagree |

   The Spanish tags (`[HECHO]`, `[INFERIDO]`, `[NO ENCONTRADO]`, `[FUERA DEL CÓDIGO]`, `[DIVERGENCIA]`) work too.

3. **Register the harvest.**

   **Tell the assistant:** "Register the harvest: input/harvest/billing-harvest.md."

   **You'll see:** The harvest stored as source F-02, with the coverage (2 facts, 1 inference, 1 not found, 1 out of code, 1 divergence) and two new questions.

   **What it means:** The out-of-code topic became a low-severity question for a person; the divergence became a high-severity question for you ("Which governs: what is documented or what is built?"). A line without a tag is skipped. One badly tagged line rejects the whole file, with every reason. You can deliver one block at a time; each run adds its blocks, and a block delivered again replaces only that block. The first file must list the repositories.

   ```text
   /harvest ACME_BILLING --source input/harvest/billing-harvest.md
   ```

   ```text
   source_id: F-02
   repos: billing-api
   coverage: fact 2, inferred 1, not_found 1, out_of_code 1, divergence 1
   gaps_opened: GAP-HRV-18FF4AD1, GAP-HRV-A337BA02
   ```

   ```text
   sentinel error: Harvest rejected:
   - line 8: [fact] needs `repo:file`
   ```

   The repositories are listed in B0.

4. **Recompile the brief.**

   **Tell the assistant:** "Update the brief for ACME_BILLING."

   **You'll see:** The technical places of the brief now cite the harvest: the facts with their files, the inference marked as inferred, and a coverage line.

   **What it means:** The brief now rests on the code, not on recollection.

   ```text
   /brief ACME_BILLING
   ```

   ```text
   - The billing API is a Flask app with an invoices blueprint. (billing-api:src/app.py) [[sources § ... # F-02 ...]]
   - (inferred) Invoices are issued by a nightly job, because its scheduler entry is named nightly-invoices. (harvest B1)
   - Harvest coverage: facts 2 · inferred 1 · not found 1 · out of code 1 · divergences 1
   ```

5. **Check the request against the code.** Instalments are partial payments, and the code rejects them.

   **Tell the assistant:** "Do a technical scrutiny of ACME_BILLING against the harvest. Then check that the brief's own sentences hold against their sources."

   **You'll see:** A new question about partial payments. The anchor review grades each line: holds, says less, or says the opposite; failures open questions.

   **What it means:** Scrutiny reads the project's domain context (the harvest is part of it) and proposes questions; it never closes one.

   ```text
   /scrutinize ACME_BILLING --lens technical --source input/interactions/scrutiny.json
   /scrutinize ACME_BILLING --mode anchors --source ...
   ```

   `merged: GAP-SCRUTINY-PARTIAL-PAYMENT`; anchor failures open `GAP-ANC-...`.

6. **Ask the technology team for what only they know.**

   **Tell the assistant:** "Write a context request for the technology team. When their pack arrives, mark it answered, then close it: technology pack delivered and synced."

   **You'll see:** A cited request that tells the team what to document (owners, SLAs, volumes). It does not do their analysis. The request moves from active to answered to closed; closing without a reason is refused.

   **What it means:** Bring their delivery in as a new source.

   ```text
   /context-request ACME_BILLING --domain technology
   /context-request ACME_BILLING --id CTX-001 --status answered
   /context-request ACME_BILLING --id CTX-001 --status closed --reason "technology pack delivered and synced"
   ```

   Written to `08_context_packs/requests/technology_context_request.md`. Closing without `--reason`: *--status closed needs --reason.* Delivery: `/sync --source FILE`.

### What you have now

A brief whose technical places cite the code, two questions from the harvest (one for a person, one for you), a scrutiny question about partial payments, and a tracked request to the technology team.

**Decision points.** When the documentation and the code disagree, you decide which governs and record it by answering the question. Never ask the code what only a person knows; route it to an owner (scenario 2, step 4). For a greenfield project there is nothing to harvest.

---

## Scenario 11: A change on something that already exists

### The situation

Purchasing runs a supplier backoffice that is already in production. The registration form is long, and analysts lose what they typed when a piece of data is missing or the session closes. The head of Purchasing asks for a "Save draft" button. This is not a new project: the system exists, and one piece of it changes. You want the change matured on its own, with its own questions and a clear border around what it touches, without a PRD. The project is `COMPRAS_PORTAL`.

Save the request as input/change-draft.md:

```markdown
# Request: save a draft in the supplier registration form (FICTIONAL SAMPLE)

The supplier registration form in the Purchasing backoffice is long (tax, bank and contact data, attached documents) and today it can only be submitted complete. Analysts lose what they typed when a piece of data is missing or the session closes.

We need a "Save draft" button on that form so the analyst can save what is typed even if incomplete, and later list their drafts and resume them to finish the registration.

The normal submit has to keep working as today. The existing system is already in production.
```

### Steps

1. **Open the change.**

   **Tell the assistant:** "This is a change on something that already exists, not a new project. Open it for COMPRAS_PORTAL: input/change-draft.md."

   **You'll see:** A change, `CHG-001`, with four open questions, three of them blocking: the objective, the users, the scope, and what the product does today against what it should do. Nothing else yet.

   **What it means:** A change matures apart from the project. It gets a short scope round first; the longer review questions come later, once you know what the change touches. The project's own requirement and questions are not touched.

   ```text
   /ingest COMPRAS_PORTAL --source input/change-draft.md --change
   ```

   ```text
   change_id: CHG-001
   gaps_path: workspaces/COMPRAS_PORTAL/01_discovery/CHG-001/gaps.md
   round: scope
   ```

   The questions are in `01_discovery/CHG-001/gaps.md`: `GAP-OBJECTIVE`, `GAP-USERS`, `GAP-SCOPE` and `GAP-PRODUCT-ASIS-TOBE`.

2. **Get the questions to send.**

   **Tell the assistant:** "Regenerate the questions of CHG-001 for COMPRAS_PORTAL."

   **You'll see:** The change's questions file, rewritten.

   **What it means:** Send the head of Purchasing the open questions, as in scenario 2.

   ```text
   /gaps COMPRAS_PORTAL --change CHG-001
   ```

3. **Record the scope as a border.** The answer to the scope question lists every surface the change touches, one per line: the zone (`nuevo`, `adyacente` or `preservado`), the type of surface and its name. Save this as input/scope.md:

   ```markdown
   ### GAP-SCOPE
   - Answer: Only the supplier registration form in the Purchasing backoffice.
   - Borde:
     - nuevo | pantalla | Save draft button on the supplier registration form
     - nuevo | pantalla | My drafts list
     - adyacente | endpoint | Current submit of the supplier registration
     - adyacente | dato | Suppliers table
     - preservado | proceso | Full submit of the registration
   - Owner / source: Head of Purchasing
   - Evidence or reference: purchasing workshop notes, 2026-11-18
   - Decision status: confirmed
   ```

   **Tell the assistant:** "Process the answers in input/scope.md for change CHG-001 of COMPRAS_PORTAL."

   **You'll see:** The scope question closed, the border confirmed with its five surfaces, and a new round of review questions opened for the change. Because the border has screens, those include the design and frontend questions. A border with no screen (for example only a process and a data table) opens none of them.

   **What it means:** The border is what scopes the review. Zones say how much of the system the change reaches: `nuevo` is built, `adyacente` is touched, `preservado` must keep working as it does. The types are `pantalla`, `proceso`, `endpoint`, `dato`, `rol`, `integracion` and `regla`. A line can carry a fourth field, a short alias (`nuevo | pantalla | Save draft button on the supplier registration form | draft button`), to repeat in `Superficie` instead of the long name; Sentinel always stores the name. One line that does not follow the format rejects the whole file and nothing is written: fix the line and process the file again. Later answers to a question with lettered options carry `- Opción: B` (`Option:` in English files); without it an answer that names several options does not close.

   ```text
   /resolve-gaps COMPRAS_PORTAL --source input/scope.md --change CHG-001
   ```

   ```text
   change_id: CHG-001
   round: lenses
   closed: GAP-SCOPE
   open: GAP-OBJECTIVE, GAP-USERS, GAP-PRODUCT-ASIS-TOBE
   ```

   The answer is stored under `07_changes/00_client_responses/`, and each border line cites it.

4. **Answer the rest.** Keep going as in scenario 2: regenerate the change's questions, send them, process the answers with the same `--change CHG-001`.

5. **Let what the system already says answer.** In the sample, right after the scope round, some review questions are answered by the documentation of the system that is already in production: its architecture document, its operations manual. Load each one as the baseline of the change; do not copy it into `00_raw/` by hand, because a file Sentinel did not register never closes a question. Then the answer to a question can close it by pointing at the exact sentence. Save this as input/baseline.md (one block per question; here it shows two of the six):

   ```markdown
   ### GAP-TECH-NFR
   - Answer: The service keeps the performance requirement already in force.
   - Owner / source: Architecture
   - Evidence or reference: `00_raw/06_baseline/sad-compras.md` "responde en menos de dos segundos al percentil 95 en horario pico"
   - Decision status: confirmed
   - Closure reason: by_baseline

   ### GAP-QUALITY
   - Answer: The existing regression practice applies to this change.
   - Owner / source: Head of Purchasing
   - Evidence or reference: `00_raw/06_baseline/manual-compras.md` "pruebas de regresión del alta completa antes de salir a producción"
   - Decision status: confirmed
   - Closure reason: by_baseline
   ```

   **Tell the assistant:** "Here are the architecture document and the operations manual of the current system: input/sad-compras.md and input/manual-compras.md. Load them as the baseline of CHG-001 for COMPRAS_PORTAL, then close the review questions that they answer, quoting them, and show me each quote before processing."

   **You'll see:** The questions the documents answer, closed with the reason `by_baseline`. In the sample, six of the 16 open review questions close (technical performance, governance constraints, glossary, delivery readiness, rollout environments and quality), leaving 10 open, 3 of them blocking. The three blocking questions left open are the objective, the users and acceptance, which no document answers.

   **What it means:** A question closes by the baseline only inside a change, only when you confirmed the answer, only when the cited file is a current source registered as the baseline (`linea_de_base`), and only when the quote is a literal piece of that file, at least 20 characters long. A file copied by hand into `00_raw/`, the harvest (it is Sentinel's reading, not a source), a prior plan or the design of what is new is rejected, and the message says which and how to register it. The assistant asks which role a document has when you do not say. Before the lenses, `/next` asks for the baseline; if nothing is built yet, you can waive it with a reason. Copy the sentence; do not paraphrase it. The note of the change itself never counts: it is the request, not the system. If the quote is not found, the question stays answered but open, with a message saying why; nothing closes by itself. When the assistant is not sure a document really answers a question, it should ask you instead of closing it.

   ```text
   /sources COMPRAS_PORTAL --load input/sad-compras.md --role linea_de_base --change CHG-001
   /sources COMPRAS_PORTAL --load input/manual-compras.md --role linea_de_base --change CHG-001
   /resolve-gaps COMPRAS_PORTAL --source input/baseline.md --change CHG-001
   ```

   ```text
   closed: GAP-QUALITY, GAP-TECH-NFR, GAP-GOVERNANCE-CONSTRAINTS, GAP-PRD-GLOSSARY-GOVERNANCE, GAP-DELIVERY-READINESS, GAP-PRD-ROLLOUT-ENVIRONMENTS
   gap_counts: open 10, closed 7, blocking_open 3, total 17
   ```

   Each load answers with the `F-NN` and the stored path (`00_raw/06_baseline/...`); the same content loaded twice reuses its `F-NN`. If the request cites another version of a loaded document (name or sha), a blocking `GAP-VER-xxxxxx` opens in the change: answer which version governs. The format is `` `path under 00_raw/` "literal quote" ``, with `- Closure reason: by_baseline` (in Spanish files, `Motivo de cierre`). Without `--change`, `by_baseline` never closes a question. With nothing built, `/sources COMPRAS_PORTAL --change CHG-001 --no-baseline --reason "the system is new"` waives the baseline step.

6. **Optionally, read the documents for functional detail.** If the manual describes screens, flows and rules, you can have the assistant read it into a harvest and send its questions to the change.

   **Tell the assistant:** "Read the operations manual as a harvest for COMPRAS_PORTAL and put its questions in CHG-001."

   **You'll see:** The harvest registered as a source, with the count of claims per tag and the questions it opened (one per topic the document cannot say, such as who owns the glossary), all inside the change.

   **What it means:** A harvest can list documents next to repositories, and has blocks for screens (B6), flows (B7) and rules and roles (B8). On a workspace that only has changes, the harvest needs the change: without it the command refuses and names the one to use. Inside a change, a divergence between the documents and what is built opens a question in the change's language that adds a third way out: "Which governs: what is built, what the request says, or does it have to be built or fixed in this change?". A harvest of the project keeps the shorter question (scenario 7).

   ```text
   /harvest COMPRAS_PORTAL --source input/harvest.md --change CHG-001
   ```

   ```text
   blocks_delivered: B6, B8
   coverage: fact 1, out_of_code 1
   gaps_opened: GAP-HRV-3763E999
   change_id: CHG-001
   ```

   The file starts with `## B0 Inventory` and a line `- doc: manual-compras — 00_raw/06_baseline/manual-compras.md`; each claim cites `[HECHO manual-compras:manual-compras.md]`. Without `--change`: `COMPRAS_PORTAL only has changes: the harvest gaps need a change` (in Spanish, `COMPRAS_PORTAL sólo tiene cambios: los gaps del harvest necesitan un cambio`), exit 4.

   **Cross the request with the design and with itself.** The change asks for the cross-read of the request against itself, and, if a prototype or design for the change is loaded (`/sources ... --role diseno_nuevo --change CHG-001`), for the one against the design; with no prototype loaded the design cross-read does not apply and `/next` does not ask for it. A cross-read in which you found nothing is recorded with one claim `- [SIN HALLAZGOS] what you read`, and one that does not apply is waived with `--skip --reason`; both also work when a cross-read went stale.

   **Tell the assistant:** "Cruzá el pedido con el prototipo."

   **You'll see:** The cross-read recorded with its count per tag, and a blocking question for every divergence or contradiction; what the design does not back, or only the design has, is a non-blocking question that flags its element in the extraction.

   **What it means:** Every claim cites the request and the design word for word, and each quote is checked against its source. The cross-read with the existing system is the harvest of step 6. `/next --change` asks for them (or a waiver with its reason) before the request is inventoried; a cross-read also goes stale when a new request or prototype is loaded after it was recorded.

   **A question you already decided, and the lens coherence.** Two more things happen around the cross-reads. If a cross-read finds a question you already decided in this change (the threshold the design contradicts, which you settled when you answered the divergence), it comes back as `PRE_DECIDED`: your earlier answer is loaded, the question names where it came from and does not block, and `/status --change` and `/next --change` list it under `pre_decided`. Tell the assistant: "Yes, the earlier answer holds for GAP-CON-1A2B" and it is closed with that decision. Then, once the three cross-reads and the new surfaces are decided and before the extraction, `/next --change` names the `coherence` step: the assistant reads the view of the change by lenses that Sentinel wrote at `01_discovery/CHG-001/coherence/view.md` and reports what does not fit between them (a new screen that no endpoint feeds, for example), each with its literal quotes; each one opens a question. `/next --change` does not move on to the extraction until the step is recorded or waived with a reason.

   ```text
   /gaps COMPRAS_PORTAL --change CHG-001 --id GAP-CON-1A2B --accept-prior
   /self-review COMPRAS_PORTAL --crosses --change CHG-001 --source input/coherence.json
   ```

7. **Compile the brief of the change.** With the border confirmed and the baseline read, the change has enough to be written down as one document.

   **Tell the assistant:** "Compile the brief of CHG-001 for COMPRAS_PORTAL and tell me what is still open."

   **You'll see:** A brief of the change with nine sections: context and baseline, problem and result, border, as-is to to-be process, per lens, preserved behavior, rules and acceptance, blast radius and impact, and what is pending. In the sample, the border lists the two new screens and the two adjacent surfaces, the preserved behavior is the full submit, and the baseline section names the two documents the closed questions quoted. Three places say `⏳ PENDING` because a blocking question is still open: the objective, the users and acceptance. Section 9 lists all 10 open questions and says which of them block. If you ran the optional harvest of step 6, its question (`GAP-HRV-…`) is also there: one more deferred mark and one more row in section 9; the harvest's context (B1) and technical (B5) facts are quoted in sections 1 and 5.

   **What it means:** Every line cites where it comes from (the request, the answer that confirmed the border, the quoted baseline file); nothing is invented, so a question nobody answered is a visible mark and never a guess. A mark `⏳ PENDING (GAP-X)` blocks. A mark `⏳ PENDING DOMAIN (GAP-X)` is deferred to the domain review and does not block. A third mark, `⏳ PENDING EXTRACTION`, appears only when a section of the brief has no line at all although the request covers that topic. Its absence does not mean the request's content was extracted: Sentinel does not measure that. It is deferred too, and it blocks the final export (see the variant at the end of this scenario). A change written in Spanish shows the same marks as `⏳ PENDIENTE`, `⏳ PENDIENTE DOMINIO` and `⏳ PENDIENTE DE EXTRACCIÓN`: a change speaks the language of its request. Where a divergence found by a harvest was settled by the baseline, the brief shows the answer and, below it, "Baseline support: «quote»". This is not the product's brief and not a PRD, and the project is untouched. The brief is rebuilt from the answers each time you run it; do not edit it by hand.

   ```text
   /brief COMPRAS_PORTAL --change CHG-001
   ```

   ```text
   change_id: CHG-001
   path: workspaces/COMPRAS_PORTAL/02_requirements/CHG-001/project-brief.md
   summary: pending 10, blocking_open 3
   ```

   The sections are in `02_requirements/CHG-001/project-brief.md` and the counts per section in `change_brief_report.json` next to it. Without `--change`, a workspace that only has changes refuses `/brief` and names the change to use. `--change` takes no `--profile`, `--genesis`, `--validation-direction` or `--brief-version`.

8. **Read it and send it.** To review it with someone, open it as a page. To send it, export it.

   **Tell the assistant:** "Show me the brief of CHG-001 as a page, then export it so I can send it."

   **You'll see:** A read-only page, `08_context_packs/views/CHG-001-brief.html`, and a Markdown copy, `08_context_packs/exports/CHG-001-project-brief.md`. The copy starts with a banner that says it is a draft, because three blocking marks remain.

   **What it means:** A draft is a working document, not a deliverable. When the three blocking questions are answered (as in scenario 2, with `--change CHG-001`), compile the brief again and ask for the final export. While a blocking mark remains the final export refuses and says how many; the deferred marks (domain and pending extraction alike) are counted, but only the pending extraction ones also stop it, because they mean the brief does not hold what the request says. When some are left, the draft banner lists the sections.

   ```text
   /view COMPRAS_PORTAL --artifact brief --change CHG-001
   /export COMPRAS_PORTAL --artifact brief --change CHG-001
   /export COMPRAS_PORTAL --artifact brief --change CHG-001 --final
   ```

   ```text
   path: workspaces/COMPRAS_PORTAL/08_context_packs/exports/CHG-001-project-brief.md
   deliverable: draft
   pending_marks: 3
   deferred_marks: 7
   ```

   The last command is refused (exit 4): `/export --final refused: 3 pending marks remain in the brief (7 deferred marks do not block). Close them (or export without --final to get a marked draft).` `--artifact gaps --change CHG-001 --format interview` exports the open questions of the change to send to the client. Both commands accept only `brief` and `gaps` with `--change`.

9. **Answer the blocking questions with requirements, and say what each one does to the system and where.** The functional questions (acceptance, business rules, as-is to to-be) are best answered with EARS sentences ("When ..., the system shall ..."; "If ..., the system shall ..."). In a change, each one of those answers also carries a `Delta` line: `ADDED` (new behavior), `MODIFIED` (existing behavior that changes), `REMOVED` (existing behavior that goes away) or `UNCHANGED` (existing behavior that must stay as it is), and a `Superficie` line: the surface or surfaces of the border it touches, by the names you gave in step 3, separated by `;`. Save this as input/ears.md (the objective and the users are plain prose and need no Delta):

   ```markdown
   ### GAP-OBJECTIVE
   - Answer: Let the Purchasing analyst save what is typed in the supplier registration even if incomplete, and resume it later without losing data.
   - Owner / source: Head of Purchasing
   - Evidence or reference: purchasing workshop notes, 2026-11-18
   - Decision status: confirmed

   ### GAP-USERS
   - Answer: The Purchasing analysts who load supplier registrations in the backoffice; the Head of Purchasing reviews the pending ones of the team.
   - Owner / source: Head of Purchasing
   - Evidence or reference: purchasing workshop notes, 2026-11-18
   - Decision status: confirmed

   ### GAP-ACCEPTANCE
   - Answer: When the analyst saves an incomplete registration, the system shall keep the data typed. When the analyst opens the list of incomplete registrations, the system shall list their saved registrations.
   - Owner / source: Head of Purchasing
   - Evidence or reference: purchasing workshop notes, 2026-11-18
   - Delta: ADDED
   - Superficie: Save draft button on the supplier registration form; My drafts list
   - Decision status: confirmed

   ### GAP-BUSINESS-RULES
   - Answer: If a draft is older than 30 days, the system shall delete it.
   - Owner / source: Head of Purchasing
   - Evidence or reference: purchasing workshop notes, 2026-11-18
   - Delta: ADDED
   - Superficie: Suppliers table
   - Decision status: confirmed

   ### GAP-PRODUCT-ASIS-TOBE
   - Answer: When the user submits a complete registration, the system shall keep validating all the mandatory fields.
   - Owner / source: Head of Purchasing
   - Evidence or reference: purchasing workshop notes, 2026-11-18
   - Delta: UNCHANGED
   - Superficie: Current submit of the supplier registration
   - Decision status: confirmed
   ```

   **Tell the assistant:** "Process the answers in input/ears.md for change CHG-001 of COMPRAS_PORTAL. The Delta of each requirement is the one I wrote; do not change it."

   **You'll see:** The objective, the users, acceptance, business rules and the as-is to to-be question closed, no blocking question left, and four requirements written down for the change, each with its Delta: three `ADDED` and one `UNCHANGED`. The brief of the change, compiled again, shows 5 pending questions and none of them blocking.

   **What it means:** The Delta and the surfaces are yours: Sentinel can propose a value from the wording but never fixes it, and it checks each surface name against the border (a name outside the border keeps the answer open, with `surface_findings` and the candidates). The surfaces travel into the requirements, the units and the stories. An EARS answer of a change with no Delta, or with a value outside the four, does not close the question; it stays answered with a message saying why. Any answer phrased as EARS ("el sistema debe" or "the system shall") needs a Delta and a `Superficie`, except the scope question (`GAP-SCOPE`); plain prose (objective, users) needs none. If you answer a question again, the same sentence keeps its requirement and takes the new Delta; a reworded sentence replaces the old requirement, which moves to a "Superseded requirements" table. One answer with several sentences becomes one requirement per sentence.

   ```text
   /resolve-gaps COMPRAS_PORTAL --source input/ears.md --change CHG-001
   /brief COMPRAS_PORTAL --change CHG-001
   ```

   ```text
   closed: GAP-OBJECTIVE, GAP-USERS, GAP-PRODUCT-ASIS-TOBE, GAP-BUSINESS-RULES, GAP-ACCEPTANCE
   gap_counts: open 5, closed 12, blocking_open 0, total 17
   ears_rows: REQ-EARS-001, REQ-EARS-002, REQ-EARS-003, REQ-EARS-004
   summary: pending 5, blocking_open 0
   ```

   The requirements are in `02_requirements/CHG-001/requirements.md`, a table with pattern, Delta, statement, the question each came from, `Afecta` and `Superficie`. Spanish answers use "Cuando ..., el sistema debe ..." and "Si ..., el sistema debe ...". The counts above include the baseline closures of step 5.

10. **Write the specs of the change.** With the brief written and no blocking question left, the change can be turned into execution units.

    **Tell the assistant:** "Generate the specs of CHG-001 for COMPRAS_PORTAL."

    **You'll see:** `03_specs/CHG-001/specs.md` as a document an AI can build from, organized by functionality: one `FUN-nn` section per surface the change acts on (here the new Save draft button, and the Suppliers table), each with eight blocks (objective, as-is, to-be, interfaces it touches, no regression, decisions that affect it, assumptions and open items, order and dependencies). Every block quotes only what is registered, with the line it comes from (for example `pedido.md:L31`); a block with nothing registered says `sin dato registrado`, and nothing is invented to fill it. Below them, the traceability table (unit, requirement, element, citation, surface, question) and the preserved behavior. The three units, `SPEC-U-001` to `SPEC-U-003`, one per `ADDED` requirement, are in `units/`, each citing the lines of its element. The requirement marked `UNCHANGED` is not a unit: it is listed apart, under preserved behavior, as what must keep working. The PRD of the change, `03_specs/CHG-001/prd.md`, is written next to them when the final brief is current (see "When a decision changes a rule of the request" below); otherwise the result says it is pending.

    **What it means:** A change gets the units of what it adds, modifies or removes, grouped by the part of the system they touch, and a list of what it must not break. The text of each block is the BA's: what the request said, what you decided and what you consolidated, never a rewrite by the assistant. Its PRD is built from the consolidated final text, not from the project's. Sentinel refuses if the brief of the change is missing, if a blocking question is open, or if the change has no `ADDED`, `MODIFIED` or `REMOVED` requirement. The unit numbers are reserved per project, so a later change never reuses one. Specs written by a version before 0.32 have no functionalities: `/next --change` asks to generate specs and backlog again.

    ```text
    /specs COMPRAS_PORTAL --change CHG-001
    ```

    ```text
    path: 03_specs/CHG-001/specs.md
    units: SPEC-U-001, SPEC-U-002, SPEC-U-003
    preserved: REQ-EARS-001
    by_delta: ADDED 3
    next_step: Review 03_specs/CHG-001/specs.md; then /backlog --change derives the stories.
    ```

    The units are in `03_specs/CHG-001/units/` and the report in `change_specs_report.json` next to `specs.md`. Without `--change`, `/specs` keeps writing the PRD and specs of the project; with `--change` the PRD of the change goes to `03_specs/CHG-001/prd.md`.

11. **Derive the stories of the change.** With the specs written and the units current, the change can become backlog.

    **Tell the assistant:** "Generate the backlog of CHG-001 for COMPRAS_PORTAL."

    **You'll see:** An epic of its own, `EPIC-CHG-001`, and two stories, `US-001` and `US-002`: Sentinel cuts the change by functionality and delta, not one story per unit. The Save draft button's two units travel in one story, and the Suppliers table's unit in the other. Each story traces to the change, its units and its requirements, lists the units it covers in `source_units`, and carries one acceptance criterion per unit, plus the preserved behavior as pass-to-pass criteria: the `UNCHANGED` requirements (the full submit keeps validating all the mandatory fields) as behavior the story must not break. The change also has its own implementation order, `04_backlog/CHG-001/SLICE-PLAN.md`. In the sample the project has no stories yet, so the change affects none: no change request and nothing marked stale.

    **What it means:** A change gets its own epic and stories, next to the project's and apart from them: the project's epic and phase are not touched, and its stories are not rewritten (only a `Stale` status or the `modificada_por` key can appear on them). A story is a vertical slice: the units of one functionality with the same Delta, so that a story can be built and tested on its own. If a group goes over 5 units, Sentinel splits it by the SPIDR axes of the slicing model (happy path, interface states, data and external dependencies, rules and regression, quality evidence) and says which axis and why; a story that is already in progress, in review, blocked or done is never regrouped away: it keeps its units; a new surface accepted from a cross-read that stories use becomes an enabler that goes first (a new surface you added by hand in the border gets none). Each story says in its frontmatter which change, which units and which Delta it comes from. Sentinel refuses if the change has no specs, if a blocking question is open, or if the requirements changed after `/specs --change` (run it again). The story numbers come from the same registry as the project's, so they are never reused. `/backlog` without `--change` is refused in a workspace that only has changes, and names the change to use.

    ```text
    /backlog COMPRAS_PORTAL --change CHG-001
    ```

    ```text
    change_id: CHG-001
    epic: EPIC-CHG-001
    path: 04_backlog/EPIC-CHG-001.md
    stories: US-001, US-002
    slice_plan: 04_backlog/CHG-001/SLICE-PLAN.md
    change_requests: []
    stale: []
    warnings: []
    pass_to_pass: REQ-EARS-001
    next_step: Review the board 04_backlog/BACKLOG.md and the stories of CHG-001 in 04_backlog/EPIC-CHG-001.md.
    ```

    The stories are in `04_backlog/US-NNN.md`, the readiness items in `08_context_packs/implementation_readiness.json`, and the report in `08_context_packs/CHG-001/backlog_report.json` next to `backlog_generation.json`. `--change` does not combine with `--release` (exit 3).

12. **Validate the change and ask what is next.** With the stories derived, check that everything the change wrote stays inside its border.

    **Tell the assistant:** "Validate CHG-001 for COMPRAS_PORTAL and tell me what is next."

    **You'll see:** The verdict `VALID` with four checks, all `PASS`, and no warnings. The next step of the change is `done`, with no command, and its text says what `done` means: the pieces Sentinel registered are up to date, the extraction covers every element of the request (`N of N`), and each preserved surface has its UNCHANGED row. If an artifact did not exist yet, its check would say `SKIP` and the next step would be the command that makes it.

    **What it means:** The checks are: every unit cites the change brief and points at a current requirement (`unit_citations`); every `UNCHANGED` requirement is a pass-to-pass criterion in the stories (`preserved_pass_to_pass`); every requirement names surfaces of the border (`rows_have_surfaces`); and every story stays inside the border (`stories_inside_border`). A finding makes the verdict `INVALID` and the command exits 5, with each finding naming what to fix. `/validate` does not rewrite anything.

    ```text
    /validate COMPRAS_PORTAL --change CHG-001
    /next COMPRAS_PORTAL --change CHG-001
    ```

    ```text
    change_id: CHG-001
    verdict: VALID
    checks: unit_citations PASS, preserved_pass_to_pass PASS, rows_have_surfaces PASS, stories_inside_border PASS
    warnings: []
    ```

    ```text
    change_id: CHG-001
    key: done
    title: Change up to date: request covered
    text: The pieces of CHG-001 are up to date. The extraction covers 9 of 9 (Rules 3 of 3, Criteria 2 of 2, Sections 4 of 4) and each preserved surface has its UNCHANGED row.
    command:
    warnings: []
    ```

    `/status COMPRAS_PORTAL --change CHG-001` shows the same step under `next_action`, with the round and the gap counts. The sequence of a change is scope, baseline, lenses, the extraction steps (inventory, proposals, confirmation, what is preserved), brief, requirements, specs, backlog, validate, done; it never asks for a PRD. The extraction steps come from the coverage of the request (`/extract`): `done` needs every element of the request confirmed and every preserved surface covered by an UNCHANGED row, and `--final` is refused while the request is not fully extracted. Without `--change`, `/next` and `/status` list each change under `changes` and, in a workspace that only has changes, show the first pending one. In a workspace that only has changes, a change that is done adds no warning to the `/status` verdict (its coverage is measured in its step); while a change is pending the verdict is `NOT_READY` and lists that change's blockers, never "Discovery has not run". `/validate` without `--change` in a workspace that only has changes is refused (exit 4) and names the change to use. `--change` does not combine with `--release` (exit 3).

### Escalation warnings: when the change looks too big

Some borders say the change is bigger than a change. Sentinel warns, but never blocks and never decides: you do. The warnings are computed from the confirmed border and the requirements, and shown by `/next`, `/status` and `/validate --change`. They are:

| Warning | When |
|---|---|
| `several_processes` | The border has two or more processes, or a new or adjacent integration. |
| `new_actors` | The border adds a role in the `nuevo` zone. |
| `third_party_contract` | A `MODIFIED` or `REMOVED` requirement touches an adjacent endpoint or integration, a contract others rely on. |

In the sample, say the head of Purchasing also wants a new role who approves the drafts, so the scope answer has `- nuevo | rol | Draft approver` instead of the drafts list (the other border surfaces stay).

**Tell the assistant:** "What is next for CHG-001?"

**You'll see:** The usual next step (the blocking questions), and with it one warning that names the new role.

```text
/next COMPRAS_PORTAL --change CHG-001
```

```text
change_id: CHG-001
key: lenses
title: Close the change's blocking questions
text: CHG-001 has 3 blocking gap(s) open: answer them in 01_discovery/CHG-001/gaps.md and run /resolve-gaps.
command: /resolve-gaps COMPRAS_PORTAL --source PATH --change CHG-001
warnings: new_actors: The change border adds new roles: Draft approver. The BA decides: split the change into releases with /split COMPRAS_PORTAL --change CHG-001 --propose, or keep it as one change
```

The warning does not stop any command. Splitting the change into releases (one for the base flow, another for the approval; ask "split this change into releases" and the agent runs `/split COMPRAS_PORTAL --assess --change CHG-001`, then `--propose` and `--confirm`) or keeping it as one change (`--keep-single`) is your call; the warning stays visible while the border says it. Once the series is confirmed, say "build the specs of r1" and "slice r1 into stories" (`/specs` and `/backlog COMPRAS_PORTAL --change CHG-001 --release r1`); when its stories are Done, "close r1" (`/split --close r1 --change CHG-001`) turns what r1 delivered into preserved behavior of r2, whose specs are then built the same way. `/next` names the release it waits for.

### Variant: the project already has stories

Say the supplier backoffice was itself built with Sentinel, and its backlog exists. The change then touches stories that are already there, and the answer to a `MODIFIED` or `REMOVED` requirement has to say which. In this variant the project's `US-001` ("when the analyst submits a complete registration, the system shall create the supplier") is `Done`, and the change modifies that submit so that it also deletes the draft it came from. The ids differ from the walkthrough above, because the project's own answers took the first numbers: here the change is `CHG-003`.

1. **Answer a modified requirement without saying what it affects.**

   **Tell the assistant:** "Process the answers in input/change-answers.md for change CHG-003 of COMPRAS_PORTAL." The answer to `GAP-BUSINESS-RULES` has `- Delta: MODIFIED` and no `Afecta` line.

   **You'll see:** The other four answers close; this one stays answered, with a message: `Affects is missing (US-nnn stories or `none`) for a MODIFIED Delta; candidates: none`. When the evidence of the answer mentions an existing story, it is listed as a candidate.

   **What it means:** Once a workspace has stories, a `MODIFIED` or `REMOVED` requirement must say which stories it affects, with `- Afecta: US-001, US-007` (`- Affects:` works too in English files) or `- Afecta: ninguna` when it affects none. Sentinel proposes candidates but never fills the line in: you decide. On `ADDED` and `UNCHANGED` the line is ignored.

2. **Say what it affects.** Answer again, same sentence, with `- Affects: US-001`.

   **You'll see:** `GAP-BUSINESS-RULES` closed, and the requirement `REQ-EARS-005` written with its `Afecta` column.

   ```text
   /resolve-gaps COMPRAS_PORTAL --source input/change-answers.md --change CHG-003
   /resolve-gaps COMPRAS_PORTAL --source input/affects.md --change CHG-003
   ```

   ```text
   closed: GAP-OBJECTIVE, GAP-USERS, GAP-PRODUCT-ASIS-TOBE, GAP-ACCEPTANCE
   answered: GAP-BUSINESS-RULES
   affects_findings: GAP-BUSINESS-RULES: Affects is missing (US-nnn stories or `none`) for a MODIFIED Delta; candidates: none
   ```

   ```text
   closed: GAP-BUSINESS-RULES
   ears_rows: REQ-EARS-005
   gap_counts: open 13, closed 6, blocking_open 0, total 19
   ```

3. **Compile the brief, write the specs and the backlog of the change.**

   **Tell the assistant:** "Compile the brief of CHG-003, generate its specs and then its backlog."

   **You'll see:** Two units (`SPEC-U-003` added, `SPEC-U-004` modified) and two stories: `US-003` (new behavior) and `US-004`, which is a *change request* on `US-001`. `US-001` stays `Done`; it only gains `modificada_por: US-004`, so whoever reads it knows it has a pending change. `stale` is empty, because the story the change affects was already implemented.

   **What it means:** What happens to an affected story depends on how far it got. `Draft`, `Ready` and `Blocked` stories become `Stale`: nothing was built. They stay `Stale` (project health turns `DIRTY`) until you move them with `/story-status`, for example back to `Draft`. `In Progress` and `In Review` stories stay as they are, the new story is a change request, and the output carries a warning to coordinate with whoever is implementing it. `Done` stories stay `Done`, and the new story is a change request. A change request has `type: change_request` and `modifica: [US-001]` in its frontmatter, and the traceability graph has a `modifies` edge from it to the original. A `REMOVED` requirement whose stories are all not implemented makes no story: the stories are marked `Stale` and nothing else. The project's `/backlog` keeps these stories when it runs again, and keeps `modificada_por`.

   ```text
   /brief COMPRAS_PORTAL --change CHG-003
   /specs COMPRAS_PORTAL --change CHG-003
   /backlog COMPRAS_PORTAL --change CHG-003
   ```

   ```text
   units: SPEC-U-003, SPEC-U-004
   preserved: REQ-EARS-003
   by_delta: ADDED 1, MODIFIED 1
   ```

   ```text
   change_id: CHG-003
   epic: EPIC-CHG-003
   path: 04_backlog/EPIC-CHG-003.md
   stories: US-003, US-004
   change_requests: US-004
   stale: []
   warnings: []
   pass_to_pass: REQ-EARS-003
   ```

   `04_backlog/US-004.md` has `type: change_request`, `change: CHG-003`, `delta: MODIFIED` and `modifica: US-001`.

### Variant: the request already says everything

Sometimes the request is not a note but a finished document: objective, users, process, rules and acceptance criteria are all written. Say the Head of Purchasing sends "Request: supplier registration with approval by amount", with a border of one new process (approval by amount), one adjacent data (the suppliers table) and one preserved process (registration with a low amount). This runs in its own project, `COMPRAS_ALTAS`, so the change is `CHG-001`.

**Tell the assistant:** "Open this request as a change for COMPRAS_ALTAS, record its scope, and compile the brief."

**You'll see:** After the scope round, no question asks for the rules or the acceptance criteria: the request already gives them (an itemized "Acceptance criteria" heading, or CA-/AC- ids, count as the acceptance signal). Compiled before the extraction, the brief has two sections with `⏳ PENDING EXTRACTION: the request covers this and it is not in the brief yet`, section 2 (problem and result) and section 4 (process), and section 9 adds `extraction pending: §2, §4`. The marks block nothing by themselves, but they stop the final export. The next step is `extract_inventory`.

**What it means:** Sentinel does not write the rules of the request into the brief on its own and does not invent a question to ask for them: the BA transcribes them through `/extract` (inventory, cited proposals, confirmation by section). Until the request is extracted the marks stay and `--final` is refused: a mature request cannot produce a final change-brief export before then. A draft export is allowed and lists the sections. Once the extraction is confirmed, the sections are filled and the marks clear: a section whose elements were all discarded says so and points to section 9, where each discard keeps its reason. After the brief, the step is `requirements` only while no row carries ADDED, MODIFIED or REMOVED.

**The same on a new project (IMP-420).** A mature request for a project with nothing built (numbered rules, criteria, stories or decisions) gets the same treatment without a change. Tell the assistant: "This brief has numbered rules and a prototype: cross it with the prototype and with itself, then go through every rule." `/next COMPRAS_ALTAS` names `crosses`, then `extract_inventory`, `extract_proposals` and `extract_confirm`, and finally `brief` again, so the brief transcribes what you confirmed (the rows enter the project's requirements table as `EXT:` rows). The commands are `/cross COMPRAS_ALTAS --kind contradicciones --claims cruce_contradicciones.md` and `/extract COMPRAS_ALTAS`, with no `--change`. A request without written ids, a project that already has specs, and a project on the brief v1 see none of it.

```text
/ingest COMPRAS_ALTAS --source input/change-approval.md --change
/resolve-gaps COMPRAS_ALTAS --source input/scope-approval.md --change CHG-001
/brief COMPRAS_ALTAS --change CHG-001
/export COMPRAS_ALTAS --artifact brief --change CHG-001
/export COMPRAS_ALTAS --artifact brief --change CHG-001 --final
/next COMPRAS_ALTAS --change CHG-001
```

```text
extraction_pending: 2, 4
```

```text
deliverable: draft
pending_marks: 0
extraction_pending: 2, 4
deferred_marks: 12
```

`pending_marks` is the blocking count only; the extraction sections are reported apart. The draft banner reads "DRAFT — this is a working document, not a deliverable. Also, the request content is not yet extracted in §2, §4." The final export is refused (exit 4): `/export --final refused: 2 section(s) of the brief not yet extracted from the request (§2, §4).` Export without `--final` to get a marked draft.

```text
change_id: CHG-001
key: extract_inventory
title: Inventory the request
text: Run /extract COMPRAS_ALTAS --change CHG-001: Sentinel lists each rule, criterion, story, decision and section of the request of CHG-001; that inventory is the denominator of the coverage.
command: /extract COMPRAS_ALTAS --change CHG-001
```

From there the steps follow the extraction: `extract_proposals` (fill the worksheet, `/extract … --proposals FILE`), `extract_confirm` (`--confirm SECTION` or `--confirm all`; a flagged element is confirmed with `--confirm-item ID`), `extract_orphans` when an element left the request but its rows still stand (`--reject-item ID --reason "…"`), and `preserved` until each preserved surface has its UNCHANGED row. If Sentinel cannot read a registered request file, the step is `extract_unreadable`: load a readable copy with `/sources … --load FILE --role pedido --change CHG-001` and mark the unreadable one as superseded.

**When you delegate and review.** Suppose the design cross-read left two questions: a divergence between the request and the prototype, and something only the prototype shows (the auditor's history as a tab of the supplier detail). Design will not answer until next week, and you want to move on.

**Tell the assistant:** "On the divergence, the request governs: confirm it on my behalf. On the history tab, record it as an assumption to validate with Design; the basis is the request line that says the auditor wants to see who approved each registration and when." Then: "Give me something to review the border with the client."

**You'll see:** The divergence closes with the answer you gave, marked "confirmed by BA delegation" and listed to review. The history question closes as an assumption: `/status --change` counts one open assumption and the verdict warns about it without blocking. The assistant wrote the answer file with `Estado de decisión: supuesto`, `Valida: Diseño` and the literal quote, and the `borde` export (the border explained surface by surface, with its open doubts) and the `decisiones` export (the decisions by domain, the delegated one marked, the assumption in its own section "to validate").

**What it means:** Nothing was decided for you without your words: the delegation and the assumption carry them. If Design rejects the history tab, tell the assistant: "Design does not accept it; invalidate the assumption." The question opens again and the warning disappears from the verdict.

```text
/resolve-gaps COMPRAS_ALTAS --source input/answers.md --change CHG-001
/export COMPRAS_ALTAS --artifact borde --change CHG-001
/export COMPRAS_ALTAS --artifact decisiones --change CHG-001
/assume COMPRAS_ALTAS --change CHG-001 --id ASM-SRD-1A2B3C4D --invalidate --reason "Design does not accept it"
```

**When a decision changes a rule of the request.** Suppose the design cross-read left a divergence (the request says an approval above 5.000.000, the prototype says 1.000.000) and you answered it: "the design governs: the approval threshold is 1.000.000." The rule `RN-02` of the request still says 5.000.000, so Sentinel will not export a final brief that holds both. `/next --change` says `consolidate`.

**Tell the assistant:** "Apply the decisions to the brief text." Then "Confirm the replacement of RN-02." Then "Give me the final consolidated brief" and "Generate the change PRD."

**You'll see:** `RN-02` rewritten as "Un alta con monto anual estimado mayor a 1.000.000 requiere aprobación de la jefa de Compras" (every word from the rule and from your answer), `/status --change` with one element modified, the final brief with that text and a reference to the decision, the rule about exterior suppliers only under 6.2 "No entra", the annex `A.decisions`, and `03_specs/CHG-001/prd.md`.

**What it means:** The final brief reads as one text. Had you answered that the request governs, nothing would be needed: the element stays as written and is already included. "Keep the request text" is only for a decision that does change the content and whose text you still want to keep, for example "the decision only affects the prototype", with your reason. Nothing is rewritten for you without your confirmation, one element at a time.

```text
/extract COMPRAS_ALTAS --change CHG-001 --consolidate consolidation.md
/extract COMPRAS_ALTAS --change CHG-001 --confirm-replacement RN-02
/export COMPRAS_ALTAS --artifact brief --change CHG-001 --final
/specs COMPRAS_ALTAS --change CHG-001
```

### Variant: the request changes while the change is open

Say the head of Purchasing sends a second version of the request after the cross-reads: the approval threshold went from 5.000.000 to 3.000.000.

**Tell the assistant:** "The client sent version 2 of the request for CHG-001, and it replaces the first one. Cross only what changed."

**You'll see:** The assistant loads it as the request and, because you said it replaces the first, confirms the version. Sentinel writes `01_discovery/CHG-001/sync_report.md`: the claims whose quote is still in the new text are carried with their questions and answers; the one about the threshold, whose quote no longer exists, is marked to read again. `/next --change CHG-001` asks for `crosses` with `--delta`. The assistant writes a file with only the new claim (the divergence with the prototype now reads 3.000.000), records it, and the step moves on; the other claims and answers did not move.

**What it means:** A new version does not make you cross everything again, and nothing was decided for you: had you not said which version governs, the file would have stayed a candidate and `/next --change` would have named it once with the command to confirm it. For a last review, "Challenge the change CHG-001: what is nobody asking?" opens its questions in the change and leaves `challenge_report.md` beside the gaps.

```text
/sync COMPRAS_ALTAS --change CHG-001 --source v2/pedido.md --role pedido --supersedes F-02
/cross COMPRAS_ALTAS --change CHG-001 --kind diseno --claims cruce_delta.md --delta
/challenge COMPRAS_ALTAS --source findings.json --change CHG-001
```

### What you have now

A change, `CHG-001`, with its own questions, a confirmed border (and a warning if it looks too big), a review round scoped to what the change touches, the questions the existing documentation answers already closed with its own quotes, and a brief of the change that cites every line and marks what is still open, its requirements with the Delta you declared, and the specification of what it adds by functionality, with the preserved behavior listed apart, and an epic with its stories cut by functionality (the units of one functionality travel together), each with the preserved behavior as a pass-to-pass criterion, and its own slice plan, a `VALID` verdict from `/validate --change` and `done` as the next step (`done` means the registered pieces are up to date, every element of the request is extracted and every preserved surface has its UNCHANGED row). Every requirement, unit and story names the border surfaces it touches. The project's own epic and stories are exactly as they were.

**What this does not do yet.** The stories of a change are derived and traced, but nothing marks them as built: their status moves with `/story-status`, like any other story. Seven checks that only make sense for a whole project (the PRD ones and the one about backlog enablers) never apply to a change.

**Decision points.** If the request is a new product, or the existing system is not involved, it is a project: scenario 1. If the client changes a rule of a project whose backlog is already built, it is scenario 9.

Use `--change` only on `/ingest`, `/gaps`, `/resolve-gaps`, `/harvest`, `/sources`, `/extract`, `/cross`, `/brief`, `/specs`, `/backlog`, `/validate`, `/next`, `/status`, `/view`, `/export`, `/sync`, `/challenge`, `/scrutinize` and `/annotate`. The id (`CHG-001`) comes from the `/ingest` output.

---
