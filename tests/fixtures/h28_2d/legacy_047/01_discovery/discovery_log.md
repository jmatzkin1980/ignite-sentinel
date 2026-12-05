# Discovery Log - ALTA_PROV

- Source: `RAW-001`
- Requirement: `REQ-001`

## Input Census

| Source ID | Status |
| --- | --- |
| `RAW-001` | FORENSIC_SCAN_COMPLETE |

## Business Lens / JTBD

| JTBD ID | Context | Need | Expected Result | Certainty |
| --- | --- | --- | --- | --- |
| JTBD-001 | When the target user faces the operational situation described in the source input | Purchasing needs a supplier registration form in the backoffice. The analyst enters the supplier's tax and bank details, and the system sends the registration for approval when the estimated purchase amount is above the threshold set by the Head of Purchasing. | Obtain the expected business outcome without unresolved ambiguity. | INFERRED_FROM_INPUT |

## Technology Context Lens

| Area | Discovery Signal | Required Follow-Up |
| --- | --- | --- |
| Data / Integration | No technical context folder evidence was found during discovery. | Confirm any missing integration, data ownership, security, performance, or observability gaps. |

## Design Context Lens

| Area | Discovery Signal | Required Follow-Up |
| --- | --- | --- |
| UX / UI | No design context folder evidence was found during discovery. | Confirm missing states, navigation, accessibility, or experience constraints. |

## Quality Lens

| Area | Discovery Signal | Required Follow-Up |
| --- | --- | --- |
| Testability | Quality expectations are not explicit enough. | Convert unresolved quality expectations into acceptance criteria or gaps. |

## Atomic Inventory

| ID | Type | Domain | Description |
| --- | --- | --- | --- |
| ATOM-001 | REQUIREMENT | product | Purchasing needs a supplier registration form in the backoffice. The analyst enters the supplier's tax and bank details, and the system sends the registration for approval when the estimated purchase amount is above the threshold set by the Head of Purchasing. |

## Refinement Hooks

- GAP-USERS: Which users, personas, or roles are in scope?
- GAP-BUSINESS-RULES: Which rules, exceptions, validations, fallbacks, or exclusions govern the behavior?
- GAP-PRD-PERSONA-DETAIL: For each type of user: what are their goals and pain points, how familiar are they with this kind of tool, and how often will they use it?
- GAP-CTP-EXCLUSION: For each exclusion: which decision made it, and where does it come back (or why never)?
- GAP-PRODUCT-ASIS-TOBE: What is the current process, target process, and exact delta between them?
- GAP-BACKLOG-SLICING-READINESS: What is the first observable value slice, which variants or rules can be deferred, and where would a smaller split stop producing value?
- GAP-CTP-MANUAL-STEP: For each manual step: what is the procedure and who owns it?
- GAP-ACCEPTANCE: What observable conditions prove the requirement is done?
- GAP-QUALITY: What quality, testability, risk, or compliance expectations apply?
- GAP-QUALITY-HANDOFF: Which critical flows, edge cases, test data, regression risks, and evidence expectations should Quality use for deeper coverage?
- GAP-PRD-NFR-KPI: Which quality targets and KPIs apply, with their target value, how each one is measured, and by when?
- GAP-TECH-DATA-SOURCE: Which systems, endpoints, events, create/modify/reuse decisions, owners, source-of-truth data, and critical fields are involved?
- GAP-TECH-NFR: What security, performance, observability, availability, or operational constraints apply?
- GAP-BACKLOG-ENABLERS: Which frontend/backend or architecture implementation enablers must be built in advance to support this functionality, what scope do they enable, and how are they different from a generic operational precondition?
- GAP-BACKEND-SURFACE: Which backend capabilities, integrations, rules, persistence/source-of-truth needs, contracts, and failure behaviors are affected?
- GAP-TECH-DEEP-DIVE-INPUT: Which repositories/components, architecture questions, endpoint/event inventory, dependencies, and technical risks should Technology inspect?
- GAP-GOVERNANCE-CONSTRAINTS: Which security, privacy, compliance, audit, or operational restrictions must be respected?
- GAP-PRD-GLOSSARY-GOVERNANCE: Which domain terms does the project use, and for each: its definition, its canonical name in code, API or data, and what it must not be confused with?
- GAP-PRD-GOVERNANCE: Which mandatory constraints, governance rules and audit requirements apply, and who owns each pending input?
- GAP-DELIVERY-READINESS: Which dependencies, environments, approvals, owners, dates, or rollout constraints remain pending?
- GAP-PRD-DEPENDENCIES-ROADMAP: What does the first version need, what can wait, what does it depend on, and who owns each dependency?
- GAP-PRD-ROLLOUT-ENVIRONMENTS: Which environments, rollout strategy, release constraints, and rollback criterion must be confirmed in the PRD?
- GAP-DESIGN-FLOW: Which user journey, screens, flows, copy, or interaction changes are in scope?
- GAP-DESIGN-STATES: What loading, empty, error, recovery, and accessibility states must be handled?
- GAP-DESIGN-PROTOTYPE-INPUT: What should Design prototype or validate, and which users, journey moments, states, and visual references should guide it?
