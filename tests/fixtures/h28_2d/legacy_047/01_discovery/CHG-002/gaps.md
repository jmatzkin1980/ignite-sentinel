# Discovery Gaps - ALTA_PROV

Document version: `1.0`
Project: `ALTA_PROV`
Parent requirement: `CHG-002`
Audience: Client stakeholders, Product, Technology, Design, Quality, and Delivery.
Purpose: collect missing or ambiguous information so the requirement can mature into a project brief, PRD, specs, backlog, acceptance criteria, and tests.

## How To Respond

Please answer directly under each gap. A short answer is fine if it is precise. If a question belongs to another team, name the owner and add any known partial answer.

Suggested response format:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status: confirmed / pending / not applicable

Answers are not written in this file: they go in a separate file (for example `input/respuestas/CHG-nnn-answers.md`) and are processed with `/resolve-gaps P --source FILE --change CHG-nnn`.

When answering GAP-SCOPE of a change, add the border below the answer: one `zone | type | name` line per surface.
Zones: new, adjacent, preserved. Types: screen, process, endpoint, data, role, integration, rule.
An optional fourth field, `alias`, gives a short name to repeat in Surface (up to 40 characters, no `;` or `|`, no accents, unique in the border): `zone | type | name | alias`. Surface accepts the name or the alias and always stores the name.

    - Border:
      - new | screen | "Save draft" button in the supplier registration
      - adjacent | endpoint | Current submission of the supplier registration
      - preserved | process | Full submission of the registration

To close a gap with what the baseline already says, confirm the answer and add the reason with its citation (a path under 00_raw/ and a literal quote of at least 20 characters):

    - Decision status: confirmed
    - Evidence or reference: `00_raw/06_baseline/sad-purchasing.md` "responds in under two seconds"
    - Closure reason: by_baseline

It only closes from a source loaded as the baseline (/sources ... --load ... --role linea_de_base).

If the answer is in EARS ("When ..., the system shall ..."), declare what it does to the existing system; without this line the answer is not confirmed:

    - Delta: ADDED | MODIFIED | REMOVED | UNCHANGED (only if the answer is in EARS)
    - Affects: US-003, US-007 | none (only if the Delta is MODIFIED or REMOVED and the project already has stories)
    - Surface: "Save draft" button in the supplier registration; Current submission of the supplier registration (one or more of the border, separated by `;`; required on every EARS answer of a change)
If the question gives options (A), (B), (C), write the chosen one in its own field and do not copy the others into the answer: `- Option: B`. A confirmed answer that names several options does not close.
If an agent prepared the answer, say so in `- Drafted by: agent` and leave whoever decides in `Owner / source`; unnamed, it closes as decided by «BA (unnamed)».
If nobody can decide now and the BA accepts to go on with an assumption: `- Decision status: assumption`, `- Validates with: <domain or person>` and, in `Evidence or reference`, a literal quote in quotation marks from a local source. The question closes as an assumption to validate; do not use «confirmed» together with «to validate» in the text.

## Client Response Sections

### GAP-OBJECTIVE - Expected Outcome

- Lens: `business`
- Severity: `high`
- Status: `CLOSED`
- Related requirement: `CHG-002`

Brief description:
Business objective or expected outcome is not explicit.

Why it matters (risk if left open):
Without the expected outcome, downstream agents may optimize for the requested feature instead of the real business result.

What answering this unblocks:
Brief section 1 (identity & objective) and the PRD problem statement; everything downstream optimizes toward this.

Question:
What business outcome should this requirement achieve?

Expected response format:
One sentence naming the business outcome (not the feature) and how success is recognized.

Example of a useful answer:
The goal is to reduce manual review time for operations analysts by making high-risk cases visible before the daily standup.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-USERS - Users And Actors

- Lens: `business`
- Severity: `high`
- Status: `CLOSED`
- Related requirement: `CHG-002`

Brief description:
Target users or personas are not explicit.

Why it matters (risk if left open):
Design, permissions, journeys, acceptance criteria, and rollout can change depending on who uses or operates the capability.

What answering this unblocks:
Brief section 2 (actors) and PRD personas; it drives journeys, permissions, and acceptance criteria.

Question:
Which users, personas, or roles are in scope?

Expected response format:
List of primary/secondary actors with role and whether they use or operate the capability.

Example of a useful answer:
Primary users are operations analysts. Supervisors only review summary status. The compliance team consumes audit evidence but does not use the screen.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-SCOPE - Scope Boundaries

- Lens: `product`
- Severity: `critical`
- Status: `CLOSED`
- Related requirement: `CHG-002`

Brief description:
Scope boundaries are not explicit.

Why it matters (risk if left open):
Clear boundaries prevent the PRD, specs, and backlog from including unintended work.

What answering this unblocks:
Brief scope boundaries and PRD scope/non-goals; it keeps specs and backlog from absorbing unintended work.

Question:
What is explicitly in scope and out of scope?

Expected response format:
In-scope vs out-of-scope bullets and what must keep working.

Example of a useful answer:
In scope: daily dashboard risk indicator. Out of scope: historical reporting, billing, and workforce scheduling. Existing filters must keep working.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-PRODUCT-ASIS-TOBE - Current And Target Process

- Lens: `product`
- Severity: `medium`
- Status: `CLOSED`
- Related requirement: `CHG-002`

Brief description:
Current state and target state are not both explicit enough to compare impact.

Why it matters (risk if left open):
The delta between current and target behavior drives impact analysis and backlog slicing.

What answering this unblocks:
Brief section 3 (as-is/to-be) and backlog slicing.

Question:
What is the current process, target process, and exact delta between them?

Expected response format:
Current behavior vs target behavior, stated as a delta.

Example of a useful answer:
Today analysts open each queue to infer risk. To-be: the list shows risk directly so they can prioritize before opening details.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BUSINESS-RULES - Business Rules

- Lens: `business`
- Severity: `medium`
- Status: `CLOSED`
- Related requirement: `CHG-002`

Brief description:
Business rules, exclusions, or decision rules are not explicit enough for downstream slicing.

Why it matters (risk if left open):
Rules and exceptions determine validations, edge cases, and acceptance criteria.

What answering this unblocks:
PRD functional requirements/ACs, specs business rules, and Quality edge cases.

Question:
Which rules, exceptions, validations, fallbacks, or exclusions govern the behavior?

Expected response format:
Rules in EARS form when they describe behavior: If <condition/rule>, then the system shall <response>; include thresholds and exceptions.

Example of a useful answer:
A queue is high risk when more than 10 cases are within 30 minutes of SLA breach or any case is already breached.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BUSINESS-RULE-WEAK-WORD-SMELL - Vague Business Rules

- Lens: `business`
- Severity: `low`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Business rules are named with weak wording instead of explicit thresholds, exceptions, or decision logic.

Evidence that triggers the question:
The input mentions "She should name a delegate who approves in her place while she is away." but does not describe the missing information for this gap.

Why it matters (risk if left open):
This information is needed to avoid assumptions in downstream artifacts.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
For each business rule: what exact condition or value triggers it, what are the exceptions, and what should happen in each case?

Expected response format:
A decision plus owner/source, evidence, and whether it is confirmed or pending.

Example of a useful answer:
A useful answer names the decision, owner/source, evidence, and whether the answer is confirmed or pending.

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Confirm `She should name a delegate who approves in her place while she is away.` is in scope and answer the missing `Vague Business Rules` detail. Local citation: `She should name a delegate who approves in her place while she is away.`.
- Option B: Confirm `She should name a delegate who approves in her place while she is away.` is context-only, out of scope, or pending, and state the boundary. Local citation: `She should name a delegate who approves in her place while she is away.`.
These options do not close the gap; the BA/owner must confirm an answer.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BACKLOG-SLICING-READINESS - Backlog Slicing Readiness

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Backlog slicing signals are not explicit enough: first value slice, workflow paths, variants, rule deferral, or story boundaries are unclear.

Why it matters (risk if left open):
Backlog needs the first value slice, deferrable variants, and the boundary where splitting smaller would stop producing value.

What answering this unblocks:
The backlog's first value slice and slice boundaries.

Question:
What is the first observable value slice, which variants or rules can be deferred, and where would a smaller split stop producing value?

Expected response format:
The first value slice plus what can be deferred and where not to split.

Example of a useful answer:
First slice: authorized user sees one high-risk case with current data. Defer export, bulk actions, and advanced rules. Do not split into button/endpoint/table because none validates value alone.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-ACCEPTANCE - Acceptance Signal

- Lens: `quality`
- Severity: `critical`
- Status: `CLOSED`
- Related requirement: `CHG-002`

Brief description:
Acceptance criteria or success conditions are missing.

Why it matters (risk if left open):
Quality and implementation agents need observable conditions to know when the requirement is done.

What answering this unblocks:
PRD acceptance criteria, specs ACs, and Quality test cases.

Question:
What observable conditions prove the requirement is done?

Expected response format:
One or more EARS or Given/When/Then statements with observable conditions. EARS example: When <trigger>, the system shall <observable response>.

Example of a useful answer:
Given a queue has cases above the SLA threshold, when the dashboard loads, then the queue is marked as high risk and the analyst can identify it without opening case details.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-QUALITY - Quality Expectations

- Lens: `quality`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Quality or testability expectations are not explicit.

Why it matters (risk if left open):
Quality expectations guide risk analysis, test depth, and required evidence.

What answering this unblocks:
PRD NFRs and the Quality handoff/test strategy.

Question:
What quality, testability, risk, or compliance expectations apply?

Expected response format:
Quality expectations as bullets: risk areas, test depth, and required evidence.

Example of a useful answer:
QA should cover happy path, no data, stale data, external service failure, and permission denied scenarios.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-QUALITY-HANDOFF - Quality Handoff

- Lens: `quality`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Quality handoff is not explicit enough: critical flows, edge cases, test data, regression risks, or evidence expectations are unclear.

Why it matters (risk if left open):
QA needs critical flows, edge cases, data, and evidence expectations to deepen coverage.

What answering this unblocks:
Quality test cases and the coverage map.

Question:
Which critical flows, edge cases, test data, regression risks, and evidence expectations should Quality use for deeper coverage?

Expected response format:
Critical flows, edge cases, test data, and evidence expectations.

Example of a useful answer:
Critical tests: high risk, normal risk, stale source data, missing permissions, empty queue, and regression of existing filters.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-QUALITY-WEAK-WORD-SMELL - Vague Quality Criteria

- Lens: `quality`
- Severity: `low`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Quality, success, or importance is described with weak wording instead of testable criteria or measurable targets.

Evidence that triggers the question:
The input mentions "She should name a delegate who approves in her place while she is away." but does not describe the missing information for this gap.

Why it matters (risk if left open):
This information is needed to avoid assumptions in downstream artifacts.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
How will you check that the solution works well: which concrete results or values do you expect?

Expected response format:
A decision plus owner/source, evidence, and whether it is confirmed or pending.

Example of a useful answer:
A useful answer names the decision, owner/source, evidence, and whether the answer is confirmed or pending.

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Confirm `She should name a delegate who approves in her place while she is away.` is in scope and answer the missing `Vague Quality Criteria` detail. Local citation: `She should name a delegate who approves in her place while she is away.`.
- Option B: Confirm `She should name a delegate who approves in her place while she is away.` is context-only, out of scope, or pending, and state the boundary. Local citation: `She should name a delegate who approves in her place while she is away.`.
These options do not close the gap; the BA/owner must confirm an answer.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-TECH-DATA-SOURCE - Systems And Data Ownership

- Lens: `technical`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Data source, integration, or system ownership is not explicit in source or technology context.

Why it matters (risk if left open):
Technology needs enough system and ownership context to analyze architecture without inventing integrations.

What answering this unblocks:
Brief section 5 (technical) and the specs system boundaries and data ownership.

Question:
Which systems, endpoints, events, create/modify/reuse decisions, owners, source-of-truth data, and critical fields are involved?

Expected response format:
Systems/endpoints involved, source of truth, and owning team.

Example of a useful answer:
Reuse `GET /queues`; modify it to include `slaRisk`. Risk source of truth is the Case Management service owned by Operations Platform.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-TECH-NFR - Operational Constraints

- Lens: `technical`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Performance, security, observability, or operational constraints are not explicit.

Why it matters (risk if left open):
Operational constraints affect architecture, implementation choices, monitoring, and release readiness.

What answering this unblocks:
PRD NFRs and the specs operational-constraints section.

Question:
What security, performance, observability, availability, or operational constraints apply?

Expected response format:
Named NFRs with concrete thresholds (latency, retention, availability) and how they are observed.

Example of a useful answer:
Dashboard response should stay under 2 seconds p95. Log risk-calculation failures and expose metrics for missing/stale source data.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-FRONTEND-SURFACE - Frontend Surface

- Lens: `technical`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Frontend implementation surface is not explicit enough: affected screens, states, validations, copy, roles, or API binding needs are unclear.

Evidence that triggers the question:
The input mentions "app" but does not detail validations, roles, copy, or data binding for that surface.

Why it matters (risk if left open):
Frontend agents need affected surfaces, states, copy, and bindings before estimating or implementing responsibly.

What answering this unblocks:
The specs frontend surface and the Frontend context pack / backlog stories.

Question:
Which frontend surfaces, roles, states, validations, copy, analytics, and API binding needs are affected?

Expected response format:
Affected surface(s), states, validations, copy, and analytics events.

Example of a useful answer:
Affected surface is the Daily Operations dashboard. Add risk badge, preserve existing filters, bind to `slaRisk`, and track `risk_badge_clicked`.

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Apply the missing `Frontend Surface` detail to the mentioned surface `app`. Local citation: `app`.
- Option B: Declare `app` out of MVP scope and name the alternative or deferral. Local citation: `app`.
These options do not close the gap; the BA/owner must confirm an answer.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-TECH-DEEP-DIVE-INPUT - Technology Deep Dive

- Lens: `technical`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Technology has insufficient input to perform repository, architecture, endpoint/event, source-of-truth, or risk analysis.

Why it matters (risk if left open):
Technical agents need enough direction to inspect repositories, components, endpoints, and risks efficiently.

What answering this unblocks:
The Technology context pack and the solution architecture (SAD).

Question:
Which repositories/components, architecture questions, endpoint/event inventory, dependencies, and technical risks should Technology inspect?

Expected response format:
Repositories/components, endpoints, and source of truth to inspect.

Example of a useful answer:
Technology should inspect `ops-dashboard-web`, `queue-summary-api`, and Case Management integration docs before proposing architecture.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-GOVERNANCE-CONSTRAINTS - Governance Constraints

- Lens: `compliance`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Governance, security, privacy, compliance, or operational restrictions are not explicit.

Why it matters (risk if left open):
Security, privacy, compliance, and audit constraints can change design, implementation, and testing.

What answering this unblocks:
Brief section 6 (governance) and the PRD governance section.

Question:
Which security, privacy, compliance, audit, or operational restrictions must be respected?

Expected response format:
Named security/privacy/compliance/audit constraints that apply.

Example of a useful answer:
No PII should be added to the dashboard list. Audit logs must not include customer names or document numbers.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-PRD-GLOSSARY-GOVERNANCE - Domain Glossary

- Lens: `compliance`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Domain terms are used without a glossary: no definitions, canonical names or 'do not confuse with' notes.

Why it matters (risk if left open):
Without a glossary every lens names the same thing differently; PRD, specs and code drift apart in vocabulary.

What answering this unblocks:
The brief v2 glossary annex and PRD section 13.

Question:
Which domain terms does the project use, and for each: its definition, its canonical name in code, API or data, and what it must not be confused with?

Expected response format:
Term: definition (canonical `name`; not to be confused with X); one per line or separated by ';'

Example of a useful answer:
Risk queue: open cases sharing the same SLA (canonical `risk_queue`; not to be confused with a support ticket); Stale data: metrics older than 15 minutes


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-DELIVERY-READINESS - Delivery Readiness

- Lens: `delivery`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Dependencies, environments, ownership, timing, or rollout constraints are not explicit.

Why it matters (risk if left open):
Dependencies, owners, environments, and timing determine sequencing and release feasibility.

What answering this unblocks:
The PRD execution plan and backlog sequencing/rollout.

Question:
Which dependencies, environments, approvals, owners, dates, or rollout constraints remain pending?

Expected response format:
Dependencies with owners, environments, dates, and rollout approach.

Example of a useful answer:
Dependency: Case Management team must expose SLA threshold by June 15. Rollout behind feature flag for Operations supervisors first.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-PRD-ROLLOUT-ENVIRONMENTS - Rollout And Environments

- Lens: `delivery`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Rollout approach, target environments, or release constraints are not explicit enough for PRD execution planning.

Why it matters (risk if left open):
Rollout, environments, and release constraints prevent specs and backlog from inventing sequencing or exit conditions.

What answering this unblocks:
The PRD Execution Plan (rollout, environments, and release constraints).

Question:
Which environments, rollout strategy, release constraints, and rollback criterion must be confirmed in the PRD?

Expected response format:
Target environments, rollout strategy, release constraints, and rollback criterion.

Example of a useful answer:
Rollout: feature flag first in staging, then pilot with supervisors. Production requires approved window and rollback plan.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-DESIGN-FLOW - User Journey And Screens

- Lens: `design`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
User journey, screen flow, or interaction model is not explicit in source or design context.

Evidence that triggers the question:
The input mentions "app" but does not describe the journey, navigation, or interaction flow around it.

Why it matters (risk if left open):
Design needs affected journeys and screens to create meaningful flows or prototypes.

What answering this unblocks:
Brief section 4 (design), specs UX flows, and the Design context pack.

Question:
Which user journey, screens, flows, copy, or interaction changes are in scope?

Expected response format:
Entry point and step-by-step journey to the affected screen(s).

Example of a useful answer:
The indicator appears on the daily dashboard list. Users enter from Home > Operations > Daily queues and decide which queue to inspect first.

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Confirm `app` is in scope and answer the missing `User Journey And Screens` detail. Local citation: `app`.
- Option B: Confirm `app` is context-only, out of scope, or pending, and state the boundary. Local citation: `app`.
These options do not close the gap; the BA/owner must confirm an answer.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-DESIGN-STATES - UX States

- Lens: `design`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `CHG-002`

Brief description:
Required UI states for loading, empty, error, and recovery are not explicit.

Evidence that triggers the question:
The input mentions "app" but does not describe loading, empty, error, and recovery states.

Why it matters (risk if left open):
Missing UX states often become implementation ambiguity or untested edge cases.

What answering this unblocks:
Specs UX states and Quality edge-case coverage.

Question:
What loading, empty, error, recovery, and accessibility states must be handled?

Expected response format:
The loading, empty, error, and recovery states for the surface.

Example of a useful answer:
Show skeleton while loading, neutral state when there are no queues, warning state for stale data, and existing generic error for service failures.

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Apply the missing `UX States` detail to the mentioned surface `app`. Local citation: `app`.
- Option B: Declare `app` out of MVP scope and name the alternative or deferral. Local citation: `app`.
These options do not close the gap; the BA/owner must confirm an answer.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


## Additional Notes

Add any new requirement, constraint, decision, screenshot, diagram, or example that was not covered above.

## Framework Trace Table

This table is kept for Sentinel traceability and automated processing.

| Gap ID | Lens | Severity | Status | Parent | Description | Question For Client/Domain | Source Consulted | Detected Trigger | Origin | Resolution Note | Unit | Kind | Closure |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GAP-OBJECTIVE | business | high | CLOSED | `CHG-002` | Business objective or expected outcome is not explicit. | What business outcome should this requirement achieve? | Context folders and source input. | N/A | checklist | N/A | N/A | client | answered |
| GAP-USERS | business | high | CLOSED | `CHG-002` | Target users or personas are not explicit. | Which users, personas, or roles are in scope? | Context folders and source input. | N/A | checklist | N/A | N/A | client | answered |
| GAP-SCOPE | product | critical | CLOSED | `CHG-002` | Scope boundaries are not explicit. | What is explicitly in scope and out of scope? | Context folders and source input. | N/A | checklist | N/A | N/A | client | answered |
| GAP-PRODUCT-ASIS-TOBE | product | medium | CLOSED | `CHG-002` | Current state and target state are not both explicit enough to compare impact. | What is the current process, target process, and exact delta between them? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | answered |
| GAP-BUSINESS-RULES | business | medium | CLOSED | `CHG-002` | Business rules, exclusions, or decision rules are not explicit enough for downstream slicing. | Which rules, exceptions, validations, fallbacks, or exclusions govern the behavior? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | answered |
| GAP-BUSINESS-RULE-WEAK-WORD-SMELL | business | low | OPEN | `CHG-002` | Business rules are named with weak wording instead of explicit thresholds, exceptions, or decision logic. | For each business rule: what exact condition or value triggers it, what are the exceptions, and what should happen in each case? | Context folders and source input. | She should name a delegate who approves in her place while she is away. | checklist | N/A | N/A | domain | N/A |
| GAP-BACKLOG-SLICING-READINESS | product | medium | OPEN | `CHG-002` | Backlog slicing signals are not explicit enough: first value slice, workflow paths, variants, rule deferral, or story boundaries are unclear. | What is the first observable value slice, which variants or rules can be deferred, and where would a smaller split stop producing value? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-ACCEPTANCE | quality | critical | CLOSED | `CHG-002` | Acceptance criteria or success conditions are missing. | What observable conditions prove the requirement is done? | Context folders and source input. | N/A | checklist | N/A | N/A | client | answered |
| GAP-QUALITY | quality | medium | OPEN | `CHG-002` | Quality or testability expectations are not explicit. | What quality, testability, risk, or compliance expectations apply? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-QUALITY-HANDOFF | quality | medium | OPEN | `CHG-002` | Quality handoff is not explicit enough: critical flows, edge cases, test data, regression risks, or evidence expectations are unclear. | Which critical flows, edge cases, test data, regression risks, and evidence expectations should Quality use for deeper coverage? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-QUALITY-WEAK-WORD-SMELL | quality | low | OPEN | `CHG-002` | Quality, success, or importance is described with weak wording instead of testable criteria or measurable targets. | How will you check that the solution works well: which concrete results or values do you expect? | Context folders and source input. | She should name a delegate who approves in her place while she is away. | checklist | N/A | N/A | domain | N/A |
| GAP-TECH-DATA-SOURCE | technical | medium | OPEN | `CHG-002` | Data source, integration, or system ownership is not explicit in source or technology context. | Which systems, endpoints, events, create/modify/reuse decisions, owners, source-of-truth data, and critical fields are involved? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-TECH-NFR | technical | medium | OPEN | `CHG-002` | Performance, security, observability, or operational constraints are not explicit. | What security, performance, observability, availability, or operational constraints apply? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-FRONTEND-SURFACE | technical | medium | OPEN | `CHG-002` | Frontend implementation surface is not explicit enough: affected screens, states, validations, copy, roles, or API binding needs are unclear. | Which frontend surfaces, roles, states, validations, copy, analytics, and API binding needs are affected? | Context folders and source input. | app | checklist | N/A | N/A | domain | N/A |
| GAP-TECH-DEEP-DIVE-INPUT | technical | medium | OPEN | `CHG-002` | Technology has insufficient input to perform repository, architecture, endpoint/event, source-of-truth, or risk analysis. | Which repositories/components, architecture questions, endpoint/event inventory, dependencies, and technical risks should Technology inspect? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-GOVERNANCE-CONSTRAINTS | compliance | medium | OPEN | `CHG-002` | Governance, security, privacy, compliance, or operational restrictions are not explicit. | Which security, privacy, compliance, audit, or operational restrictions must be respected? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-PRD-GLOSSARY-GOVERNANCE | compliance | medium | OPEN | `CHG-002` | Domain terms are used without a glossary: no definitions, canonical names or 'do not confuse with' notes. | Which domain terms does the project use, and for each: its definition, its canonical name in code, API or data, and what it must not be confused with? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-DELIVERY-READINESS | delivery | medium | OPEN | `CHG-002` | Dependencies, environments, ownership, timing, or rollout constraints are not explicit. | Which dependencies, environments, approvals, owners, dates, or rollout constraints remain pending? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-PRD-ROLLOUT-ENVIRONMENTS | delivery | medium | OPEN | `CHG-002` | Rollout approach, target environments, or release constraints are not explicit enough for PRD execution planning. | Which environments, rollout strategy, release constraints, and rollback criterion must be confirmed in the PRD? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-DESIGN-FLOW | design | medium | OPEN | `CHG-002` | User journey, screen flow, or interaction model is not explicit in source or design context. | Which user journey, screens, flows, copy, or interaction changes are in scope? | Context folders and source input. | app | checklist | N/A | N/A | domain | N/A |
| GAP-DESIGN-STATES | design | medium | OPEN | `CHG-002` | Required UI states for loading, empty, error, and recovery are not explicit. | What loading, empty, error, recovery, and accessibility states must be handled? | Context folders and source input. | app | checklist | N/A | N/A | domain | N/A |

## Resolution Trace

| Gap ID | Resolution Source | Promoted Seed | Impacted Artifacts |
| --- | --- | --- | --- |
| TBD | TBD | TBD | TBD |
