# Discovery Gaps - ALTA_PROV

Document version: `1.0`
Project: `ALTA_PROV`
Parent requirement: `REQ-001`
Audience: Client stakeholders, Product, Technology, Design, Quality, and Delivery.
Purpose: collect missing or ambiguous information so the requirement can mature into a project brief, PRD, specs, backlog, acceptance criteria, and tests.

## How To Respond

Please answer directly under each gap. A short answer is fine if it is precise. If a question belongs to another team, name the owner and add any known partial answer.

Suggested response format:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status: confirmed / pending / not applicable

## Client Response Sections

### GAP-USERS - Users And Actors

- Lens: `business`
- Severity: `high`
- Status: `CLOSED`
- Related requirement: `REQ-001`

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


### GAP-BUSINESS-RULES - Business Rules

- Lens: `business`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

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


### GAP-PRD-PERSONA-DETAIL - PRD Persona Detail

- Lens: `business`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Persona attributes are not complete enough for a PRD: goals, pain points, proficiency, and usage frequency are unclear.

Why it matters (risk if left open):
The PRD needs personas with goals, pain points, frequency, and proficiency to guide experience, adoption, and support decisions.

What answering this unblocks:
The PRD Personas section.

Question:
For each type of user: what are their goals and pain points, how familiar are they with this kind of tool, and how often will they use it?

Expected response format:
Per persona: goal, pains, usage frequency, and proficiency.

Example of a useful answer:
Primary persona: central operator. Goal: resolve cases without IT. Pain: risky manual process. Frequency: daily. Proficiency: advanced internal tool.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-CTP-EXCLUSION - Exclusion Counterpart

- Lens: `business`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Exclusion named without its counterpart: decision (who, when) · destination.

Evidence that triggers the question:
The input mentions "out of scope" but does not describe the missing information for this gap.

Why it matters (risk if left open):
An exclusion without its decision gets reopened in every review.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
For each exclusion: which decision made it, and where does it come back (or why never)?

Expected response format:
Exclusion · decision (who, when) · destination

Example of a useful answer:
Editing cases is out of scope by decision of the product owner (workshop 03/11); it returns in release 2.

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Confirm `out of scope` is in scope and answer the missing `Exclusion Counterpart` detail. Local citation: `out of scope`.
- Option B: Confirm `out of scope` is context-only, out of scope, or pending, and state the boundary. Local citation: `out of scope`.
These options do not close the gap; the BA/owner must confirm an answer.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-PRODUCT-ASIS-TOBE - Current And Target Process

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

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


### GAP-BACKLOG-SLICING-READINESS - Backlog Slicing Readiness

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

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


### GAP-CTP-MANUAL-STEP - Manual Step Counterpart

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Manual Step named without its counterpart: procedure · owner.

Evidence that triggers the question:
The input mentions "backoffice" but does not describe the missing information for this gap.

Why it matters (risk if left open):
A manual step without procedure and owner is where the process silently breaks.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
For each manual step: what is the procedure and who owns it?

Expected response format:
Step · procedure · owner

Example of a useful answer:
Back office reviews flagged refunds daily (procedure BO-7, owner: Payments Ops).

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Confirm `backoffice` is in scope and answer the missing `Manual Step Counterpart` detail. Local citation: `backoffice`.
- Option B: Confirm `backoffice` is context-only, out of scope, or pending, and state the boundary. Local citation: `backoffice`.
These options do not close the gap; the BA/owner must confirm an answer.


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
- Related requirement: `REQ-001`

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
- Related requirement: `REQ-001`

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
- Related requirement: `REQ-001`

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


### GAP-PRD-NFR-KPI - NFRs, KPIs, And Measurement

- Lens: `quality`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
NFRs, KPIs, targets, measurement method, or timeframe are not explicit enough for PRD governance.

Why it matters (risk if left open):
NFRs and KPIs with targets, measurement method, and timeframe make value and quality objectively verifiable.

What answering this unblocks:
The PRD NFRs and KPIs section.

Question:
Which quality targets and KPIs apply, with their target value, how each one is measured, and by when?

Expected response format:
NFR/KPI with target, measurement method, and timeframe.

Example of a useful answer:
NFR: audit records available for 2 years. KPI: 0 incorrect operations, measured through daily post-release incidents during month one.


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
- Related requirement: `REQ-001`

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
- Related requirement: `REQ-001`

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


### GAP-BACKLOG-ENABLERS - Valid Cross-Cutting Enablers

- Lens: `technical`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Cross-cutting enablers are not explicit enough: implementation work that must be built in advance across frontend/backend or architecture surfaces must be tied to confirmed project functionality and boundary.

Why it matters (risk if left open):
Cross-cutting enablers are valid only when they are advance/cross implementation work that supports confirmed functionality inside the project boundary.

What answering this unblocks:
The backlog's cross-cutting enablers.

Question:
Which frontend/backend or architecture implementation enablers must be built in advance to support this functionality, what scope do they enable, and how are they different from a generic operational precondition?

Expected response format:
Each enabler with the capability boundary it supports and objective completion evidence.

Example of a useful answer:
Valid enabler: shared backend support for risk queries and role permissions for the flow, with objective validation. Not an enabler: 'make an internal tool accessible'; that is an operational precondition.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BACKEND-SURFACE - Backend Surface

- Lens: `technical`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Backend implementation surface is not explicit enough: capabilities, integrations, rules, persistence, contracts, or failure behavior are unclear.

Why it matters (risk if left open):
Backend agents need capability, integration, persistence, and failure-behavior context before designing services.

What answering this unblocks:
The specs backend surface and the Backend context pack / backlog stories.

Question:
Which backend capabilities, integrations, rules, persistence/source-of-truth needs, contracts, and failure behaviors are affected?

Expected response format:
Capabilities, contracts, persistence/source of truth, and failure behavior.

Example of a useful answer:
Backend enriches queue summaries with SLA risk, handles unavailable Case Management data as `riskUnknown`, and does not persist risk locally.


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
- Related requirement: `REQ-001`

Brief description:
Technology has insufficient input to perform repository, architecture, endpoint/event, source-of-truth, or risk analysis.

Evidence that triggers the question:
The input mentions "system" but provides no architecture, repository, or source-of-truth input to deepen it.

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

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Confirm `system` is in scope and answer the missing `Technology Deep Dive` detail. Local citation: `system`.
- Option B: Confirm `system` is context-only, out of scope, or pending, and state the boundary. Local citation: `system`.
These options do not close the gap; the BA/owner must confirm an answer.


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
- Related requirement: `REQ-001`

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
- Related requirement: `REQ-001`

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


### GAP-PRD-GOVERNANCE - PRD Governance

- Lens: `compliance`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Mandatory constraints, pending inputs or governance and audit notes are not explicit enough for a complete PRD.

Why it matters (risk if left open):
Without mandatory constraints and audit notes the PRD cannot be audited or governed.

What answering this unblocks:
PRD section 11 and brief v2 §5.11.

Question:
Which mandatory constraints, governance rules and audit requirements apply, and who owns each pending input?

Expected response format:
Constraint · source or owner · how it is verified

Example of a useful answer:
Access logs kept 5 years (Security, verified by the audit table); no PII in exports (Legal).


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
- Related requirement: `REQ-001`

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


### GAP-PRD-DEPENDENCIES-ROADMAP - Dependencies And Roadmap

- Lens: `delivery`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Dependencies, owners, MVP scope, nice-to-haves, or roadmap are not explicit enough for PRD execution planning.

Why it matters (risk if left open):
Dependencies, owners, MVP, and roadmap support planning and prevent stories from being blocked by assumptions.

What answering this unblocks:
The PRD Execution Plan (dependencies, MVP, roadmap).

Question:
What does the first version need, what can wait, what does it depend on, and who owns each dependency?

Expected response format:
MVP, dependencies with owner, and roadmap phases.

Example of a useful answer:
MVP: query, main rule, and audit. Dependencies: service X owner Team A, copy owner Design, credentials owner Security. Phase 2: reporting.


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
- Related requirement: `REQ-001`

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
- Related requirement: `REQ-001`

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
- Related requirement: `REQ-001`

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


### GAP-DESIGN-PROTOTYPE-INPUT - Prototype Focus

- Lens: `design`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
The requirement does not make clear what Design must prototype or validate in user flows.

Evidence that triggers the question:
The input mentions "app" but does not state what Design must prototype or validate.

Why it matters (risk if left open):
A prototype is useful only if Design knows what decision, flow, or interaction it must validate.

What answering this unblocks:
The Design context pack and the prototype scope.

Question:
What should Design prototype or validate, and which users, journey moments, states, and visual references should guide it?

Expected response format:
The decision/flow/interaction the prototype must validate.

Example of a useful answer:
Prototype the dashboard list with normal, high-risk, stale-data, and empty states to validate scanability with analysts.

Cited candidate options (not selected):
- Option A (recommended: inferred, never applied by itself): Confirm `app` is in scope and answer the missing `Prototype Focus` detail. Local citation: `app`.
- Option B: Confirm `app` is context-only, out of scope, or pending, and state the boundary. Local citation: `app`.
These options do not close the gap; the BA/owner must confirm an answer.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BRIEF-S1 - Information Needed

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Brief v2 places with no open gap of their own (1.2, 1.3, 1.4).

Why it matters (risk if left open):
This information is needed to avoid assumptions in downstream artifacts.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
Answer one line per item, starting with its number (`1.2: …`): 1.2 The Core Pain; 1.3 Success Metrics / Scope; 1.4 Starting Point and End Point

Expected response format:
A decision plus owner/source, evidence, and whether it is confirmed or pending.

Example of a useful answer:
A useful answer names the decision, owner/source, evidence, and whether the answer is confirmed or pending.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BRIEF-S2 - Information Needed

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Brief v2 places with no open gap of their own (2.3, 2.4, 2.5).

Why it matters (risk if left open):
This information is needed to avoid assumptions in downstream artifacts.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
Answer one line per item, starting with its number (`1.2: …`): 2.3 Main Use Case; 2.4 Business Need; 2.5 Business Date and Calendar

Expected response format:
A decision plus owner/source, evidence, and whether it is confirmed or pending.

Example of a useful answer:
A useful answer names the decision, owner/source, evidence, and whether the answer is confirmed or pending.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BRIEF-S3 - Information Needed

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Brief v2 places with no open gap of their own (3.1, 3.3, 3.4, 3.5).

Why it matters (risk if left open):
This information is needed to avoid assumptions in downstream artifacts.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
Answer one line per item, starting with its number (`1.2: …`): 3.1 As-Is Situation; 3.3 Sequence Diagram / To-Be Flow; 3.4 State Machine and Lifecycle; 3.5 Transition Logic

Expected response format:
A decision plus owner/source, evidence, and whether it is confirmed or pending.

Example of a useful answer:
A useful answer names the decision, owner/source, evidence, and whether the answer is confirmed or pending.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BRIEF-S4 - Information Needed

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Brief v2 places with no open gap of their own (4.2, 4.4, 4.5).

Why it matters (risk if left open):
This information is needed to avoid assumptions in downstream artifacts.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
Answer one line per item, starting with its number (`1.2: …`): 4.2 UX Considerations; 4.4 Accessibility; 4.5 Help and Training

Expected response format:
A decision plus owner/source, evidence, and whether it is confirmed or pending.

Example of a useful answer:
A useful answer names the decision, owner/source, evidence, and whether the answer is confirmed or pending.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-BRIEF-S5 - Information Needed

- Lens: `product`
- Severity: `medium`
- Status: `OPEN`
- Related requirement: `REQ-001`

Brief description:
Brief v2 places with no open gap of their own (5.0, 5.4, 5.6, 5.7, 5.8, 5.9, 5.10, 5.13, 5.14, 5.15, 5.18, 5.19, 5.20, 5.21, 5.22, 5.23, 5.25).

Why it matters (risk if left open):
This information is needed to avoid assumptions in downstream artifacts.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
Answer one line per item, starting with its number (`1.2: …`): 5.0 Opening; 5.4 Data Model / ERD; 5.6 Integration Map; 5.7 API Contracts; 5.8 Field Mapping (DB → API → UI); 5.9 Batch Processing / Change Notification; 5.10 Caching and High Availability Strategy; 5.13 Legacy Inventory and Inherited Rules (technical As-Is); 5.14 Events / Messaging; 5.15 Error Handling and Status Codes; 5.18 Usage Limits; 5.19 Browsers and Devices; 5.20 Routing and Route Protection; 5.21 Technical Internationalization; 5.22 Client Security; 5.23 Analytics Events; 5.25 Abuse and Anti-automation

Expected response format:
A decision plus owner/source, evidence, and whether it is confirmed or pending.

Example of a useful answer:
A useful answer names the decision, owner/source, evidence, and whether the answer is confirmed or pending.


Client / domain response:

- Answer:
- Owner / source:
- Evidence or reference:
- Decision status:
- Closure reason:


### GAP-CHG-CEC9DD - Information Needed

- Lens: `quality`
- Severity: `high`
- Status: `CLOSED`
- Related requirement: `REQ-001`

Brief description:
Late change on GAP-ACCEPTANCE (reopen_gap): EVT-003 line 3: "now go to the Compliance reviewer instead of the Head of Purchasing"; GAP-ACCEPTANCE: "send it to the approvals queue of the Head of Purchasing"

Evidence that triggers the question:
The input mentions "EVT-003, F-03" but does not describe the missing information for this gap.

Why it matters (risk if left open):
This information is needed to avoid assumptions in downstream artifacts.

What answering this unblocks:
A downstream brief/PRD/spec section that currently has no confirmed evidence to consume.

Question:
Does the board decision of 27 November replace the confirmed approval route?

Expected response format:
A decision plus owner/source, evidence, and whether it is confirmed or pending.

Example of a useful answer:
A useful answer names the decision, owner/source, evidence, and whether the answer is confirmed or pending.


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
| GAP-USERS | business | high | CLOSED | `REQ-001` | Target users or personas are not explicit. | Which users, personas, or roles are in scope? | Context folders and source input. | N/A | checklist | N/A | N/A | client | answered |
| GAP-BUSINESS-RULES | business | medium | OPEN | `REQ-001` | Business rules, exclusions, or decision rules are not explicit enough for downstream slicing. | Which rules, exceptions, validations, fallbacks, or exclusions govern the behavior? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-PRD-PERSONA-DETAIL | business | medium | OPEN | `REQ-001` | Persona attributes are not complete enough for a PRD: goals, pain points, proficiency, and usage frequency are unclear. | For each type of user: what are their goals and pain points, how familiar are they with this kind of tool, and how often will they use it? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-CTP-EXCLUSION | business | medium | OPEN | `REQ-001` | Exclusion named without its counterpart: decision (who, when) · destination. | For each exclusion: which decision made it, and where does it come back (or why never)? | Context folders and source input. | out of scope | checklist | N/A | N/A | domain | N/A |
| GAP-PRODUCT-ASIS-TOBE | product | medium | OPEN | `REQ-001` | Current state and target state are not both explicit enough to compare impact. | What is the current process, target process, and exact delta between them? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-BACKLOG-SLICING-READINESS | product | medium | OPEN | `REQ-001` | Backlog slicing signals are not explicit enough: first value slice, workflow paths, variants, rule deferral, or story boundaries are unclear. | What is the first observable value slice, which variants or rules can be deferred, and where would a smaller split stop producing value? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-CTP-MANUAL-STEP | product | medium | OPEN | `REQ-001` | Manual Step named without its counterpart: procedure · owner. | For each manual step: what is the procedure and who owns it? | Context folders and source input. | backoffice | checklist | N/A | RU-001 | domain | N/A |
| GAP-ACCEPTANCE | quality | critical | CLOSED | `REQ-001` | Acceptance criteria or success conditions are missing. | What observable conditions prove the requirement is done? | Context folders and source input. | N/A | checklist | reopened (false premise); previous closure kept: answered (accepted late change GAP-CHG-CEC9DD) | N/A | client | answered |
| GAP-QUALITY | quality | medium | OPEN | `REQ-001` | Quality or testability expectations are not explicit. | What quality, testability, risk, or compliance expectations apply? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-QUALITY-HANDOFF | quality | medium | OPEN | `REQ-001` | Quality handoff is not explicit enough: critical flows, edge cases, test data, regression risks, or evidence expectations are unclear. | Which critical flows, edge cases, test data, regression risks, and evidence expectations should Quality use for deeper coverage? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-PRD-NFR-KPI | quality | medium | OPEN | `REQ-001` | NFRs, KPIs, targets, measurement method, or timeframe are not explicit enough for PRD governance. | Which quality targets and KPIs apply, with their target value, how each one is measured, and by when? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-TECH-DATA-SOURCE | technical | medium | OPEN | `REQ-001` | Data source, integration, or system ownership is not explicit in source or technology context. | Which systems, endpoints, events, create/modify/reuse decisions, owners, source-of-truth data, and critical fields are involved? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-TECH-NFR | technical | medium | OPEN | `REQ-001` | Performance, security, observability, or operational constraints are not explicit. | What security, performance, observability, availability, or operational constraints apply? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-BACKLOG-ENABLERS | technical | medium | OPEN | `REQ-001` | Cross-cutting enablers are not explicit enough: implementation work that must be built in advance across frontend/backend or architecture surfaces must be tied to confirmed project functionality and boundary. | Which frontend/backend or architecture implementation enablers must be built in advance to support this functionality, what scope do they enable, and how are they different from a generic operational precondition? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-BACKEND-SURFACE | technical | medium | OPEN | `REQ-001` | Backend implementation surface is not explicit enough: capabilities, integrations, rules, persistence, contracts, or failure behavior are unclear. | Which backend capabilities, integrations, rules, persistence/source-of-truth needs, contracts, and failure behaviors are affected? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-TECH-DEEP-DIVE-INPUT | technical | medium | OPEN | `REQ-001` | Technology has insufficient input to perform repository, architecture, endpoint/event, source-of-truth, or risk analysis. | Which repositories/components, architecture questions, endpoint/event inventory, dependencies, and technical risks should Technology inspect? | Context folders and source input. | system | checklist | N/A | N/A | domain | N/A |
| GAP-GOVERNANCE-CONSTRAINTS | compliance | medium | OPEN | `REQ-001` | Governance, security, privacy, compliance, or operational restrictions are not explicit. | Which security, privacy, compliance, audit, or operational restrictions must be respected? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-PRD-GLOSSARY-GOVERNANCE | compliance | medium | OPEN | `REQ-001` | Domain terms are used without a glossary: no definitions, canonical names or 'do not confuse with' notes. | Which domain terms does the project use, and for each: its definition, its canonical name in code, API or data, and what it must not be confused with? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-PRD-GOVERNANCE | compliance | medium | OPEN | `REQ-001` | Mandatory constraints, pending inputs or governance and audit notes are not explicit enough for a complete PRD. | Which mandatory constraints, governance rules and audit requirements apply, and who owns each pending input? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-DELIVERY-READINESS | delivery | medium | OPEN | `REQ-001` | Dependencies, environments, ownership, timing, or rollout constraints are not explicit. | Which dependencies, environments, approvals, owners, dates, or rollout constraints remain pending? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-PRD-DEPENDENCIES-ROADMAP | delivery | medium | OPEN | `REQ-001` | Dependencies, owners, MVP scope, nice-to-haves, or roadmap are not explicit enough for PRD execution planning. | What does the first version need, what can wait, what does it depend on, and who owns each dependency? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-PRD-ROLLOUT-ENVIRONMENTS | delivery | medium | OPEN | `REQ-001` | Rollout approach, target environments, or release constraints are not explicit enough for PRD execution planning. | Which environments, rollout strategy, release constraints, and rollback criterion must be confirmed in the PRD? | Context folders and source input. | N/A | checklist | N/A | N/A | domain | N/A |
| GAP-DESIGN-FLOW | design | medium | OPEN | `REQ-001` | User journey, screen flow, or interaction model is not explicit in source or design context. | Which user journey, screens, flows, copy, or interaction changes are in scope? | Context folders and source input. | app | checklist | N/A | RU-001 | domain | N/A |
| GAP-DESIGN-STATES | design | medium | OPEN | `REQ-001` | Required UI states for loading, empty, error, and recovery are not explicit. | What loading, empty, error, recovery, and accessibility states must be handled? | Context folders and source input. | app | checklist | N/A | RU-001 | domain | N/A |
| GAP-DESIGN-PROTOTYPE-INPUT | design | medium | OPEN | `REQ-001` | The requirement does not make clear what Design must prototype or validate in user flows. | What should Design prototype or validate, and which users, journey moments, states, and visual references should guide it? | Context folders and source input. | app | checklist | N/A | RU-001 | domain | N/A |
| GAP-BRIEF-S1 | product | medium | OPEN | `REQ-001` | Brief v2 places with no open gap of their own (1.2, 1.3, 1.4). | Answer one line per item, starting with its number (`1.2: …`): 1.2 The Core Pain; 1.3 Success Metrics / Scope; 1.4 Starting Point and End Point | Context folders and source input. | N/A | checklist | N/A | N/A | template | N/A |
| GAP-BRIEF-S2 | product | medium | OPEN | `REQ-001` | Brief v2 places with no open gap of their own (2.3, 2.4, 2.5). | Answer one line per item, starting with its number (`1.2: …`): 2.3 Main Use Case; 2.4 Business Need; 2.5 Business Date and Calendar | Context folders and source input. | N/A | checklist | N/A | N/A | template | N/A |
| GAP-BRIEF-S3 | product | medium | OPEN | `REQ-001` | Brief v2 places with no open gap of their own (3.1, 3.3, 3.4, 3.5). | Answer one line per item, starting with its number (`1.2: …`): 3.1 As-Is Situation; 3.3 Sequence Diagram / To-Be Flow; 3.4 State Machine and Lifecycle; 3.5 Transition Logic | Context folders and source input. | N/A | checklist | N/A | N/A | template | N/A |
| GAP-BRIEF-S4 | product | medium | OPEN | `REQ-001` | Brief v2 places with no open gap of their own (4.2, 4.4, 4.5). | Answer one line per item, starting with its number (`1.2: …`): 4.2 UX Considerations; 4.4 Accessibility; 4.5 Help and Training | Context folders and source input. | N/A | checklist | N/A | N/A | template | N/A |
| GAP-BRIEF-S5 | product | medium | OPEN | `REQ-001` | Brief v2 places with no open gap of their own (5.0, 5.4, 5.6, 5.7, 5.8, 5.9, 5.10, 5.13, 5.14, 5.15, 5.18, 5.19, 5.20, 5.21, 5.22, 5.23, 5.25). | Answer one line per item, starting with its number (`1.2: …`): 5.0 Opening; 5.4 Data Model / ERD; 5.6 Integration Map; 5.7 API Contracts; 5.8 Field Mapping (DB → API → UI); 5.9 Batch Processing / Change Notification; 5.10 Caching and High Availability Strategy; 5.13 Legacy Inventory and Inherited Rules (technical As-Is); 5.14 Events / Messaging; 5.15 Error Handling and Status Codes; 5.18 Usage Limits; 5.19 Browsers and Devices; 5.20 Routing and Route Protection; 5.21 Technical Internationalization; 5.22 Client Security; 5.23 Analytics Events; 5.25 Abuse and Anti-automation | Context folders and source input. | N/A | checklist | N/A | N/A | template | N/A |
| GAP-CHG-CEC9DD | quality | high | CLOSED | `REQ-001` | Late change on GAP-ACCEPTANCE (reopen_gap): EVT-003 line 3: "now go to the Compliance reviewer instead of the Head of Purchasing"; GAP-ACCEPTANCE: "send it to the approvals queue of the Head of Purchasing" | Does the board decision of 27 November replace the confirmed approval route? | Context folders and source input. | EVT-003, F-03 | agent | accepted by the BA: reopen_gap GAP-ACCEPTANCE applied from EVT-003 | N/A | synthesis | answered |

## Resolution Trace

| Gap ID | Resolution Source | Promoted Seed | Impacted Artifacts |
| --- | --- | --- | --- |
| TBD | TBD | TBD | TBD |
