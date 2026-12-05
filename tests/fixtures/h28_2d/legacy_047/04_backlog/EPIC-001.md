---
id: EPIC-001
project: ALTA_PROV
status: draft
priority: Must Have
trace:
  - REQ-001
  - REQ-EARS-001
  - REQ-EARS-002
  - PRD-001
  - SPEC-001
context_pack: 08_context_packs/backlog_generation.json
slicing_model: vertical-value-slices
---

# EPIC-001 - Deliver Validated Requirement Value

## Outcome

Deliver the first ordered set of vertical slices derived from evidence-backed Spec Units, proving the mature requirement can create user and business value while preserving traceability for downstream AI planning, implementation, and testing agents.

## Source And Retrieval

| Field | Value |
| --- | --- |
| Project | `ALTA_PROV` |
| Primary sources | `02_requirements/project-brief.md`, `03_specs/prd.md`, `03_specs/specs.md` |
| Context pack | `08_context_packs/backlog_generation.json` |
| Implementation readiness | `08_context_packs/implementation_readiness.json` (PARTIAL) |
| Generation rule | Use focused local retrieval before slicing. Workspace files remain source of truth; memory is a retrieval aid. |
| Privacy | Do not copy credentials, private URLs, raw payloads, account IDs, or confidential client-specific facts into backlog artifacts. |

## Confirmed EARS Requirements

These normalized statements come from `02_requirements/requirements.md`. Stories and acceptance criteria should preserve applicable `REQ-EARS-*` IDs when planning or testing the backlog.

| ID | EARS Pattern | Testable Statement | Source |
| --- | --- | --- | --- |
| `REQ-EARS-001` | event | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | GAP-ACCEPTANCE` / `EVT-001 |
| `REQ-EARS-002` | event | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | GAP-ACCEPTANCE` / `EVT-004 |

## Domain Context Coverage

Backlog generation consumes living domain context when Technology, Design, Quality, Delivery or other roles add files to the workspace and those files are ingested or synced. The backlog cites retrieved evidence when available and leaves `[PENDING DOMAIN CONTEXT]` when a domain contract is still missing.

| Domain | Evidence Used | Status | Impact |
| --- | --- | --- | --- |
| Product | `epic_value`, `functional_slicing` | Confirmed | Defines value, scope, slicing, FR/JTBD links and acceptance intent. |
| Technology | `technical_dependencies`, `execution_commands`, `critical_surfaces`, `engineering_practices` | Confirmed | Defines architecture, commands, affected surfaces, constraints and implementation risks. |
| Design | [PENDING DOMAIN CONTEXT] | Pending | Defines journeys, screens, states, components, tokens and interaction rules. |
| Quality | `quality_risks`, `regression_contract` | Confirmed | Defines testability, regression, evidence, test data and quality gates. |
| Delivery | `open_uncertainty` | Confirmed | Defines blockers, sequencing, dependencies, roadmap and planning uncertainty. |

## Epic Scope

### In Scope

- End-to-end functional slices derived from confirmed `SPEC-U-*` units.
- Acceptance criteria in declarative Given/When/Then form.
- Agent execution contracts derived from retrieved domain context, or explicit pending markers when context is missing.
- Dependencies, assumptions, readiness and done checks visible to humans and AI agents.
- Explicit `[PENDING INPUT]` markers when context was not retrieved or not confirmed.

### Out Of Scope

- Layer-only implementation tasks unless they are framed as spikes or scaffolding needed to unlock a value slice.
- Unconfirmed enhancements, inferred business rules, or low-level implementation contracts that belong in domain context packs.
- Rewriting upstream discovery, PRD, or specs without a `/sync` or gap-resolution event.

## Slicing Strategy

| Heuristic | How Sentinel Applies It |
| --- | --- |
| Product Backlog transparency | Items stay ordered, explicit and inspectable against the product goal. |
| INVEST | Stories must be independent enough to plan, valuable, small enough for a sprint-sized increment, and testable. |
| Vertical slicing | Prefer slices that cross user experience, behavior, data, and validation. Avoid frontend-only/backend-only stories as the default. |
| SPIDR | Use Spikes for uncertainty, Paths for alternate flows, Interfaces for surfaces, Data for source variations, Rules for business constraints. |
| Lawrence patterns | Reduce variation to the smallest useful version first, then add workflow steps, edge cases, performance or external dependency work. |
| Small but valuable | Do not split below the value boundary. A small story must still be independently meaningful, testable, and useful. |
| Cross-cutting enablers | Only create enabler backlog when implementation work must be built in advance to support confirmed functionality across stories, epics, FRs, or implementation surfaces. Generic environment or accessibility setup is a precondition, not an enabler story. |
| Agent readiness | Give downstream agents bounded context, domain evidence, autonomy limits, validation contract, non-goals, dependencies, blast radius and stop conditions. |

## Story Map

| Story | Type | Title | Label | Slicing Pattern | Dependencies | Trace |
| --- | --- | --- | --- | --- | --- | --- |
| `US-001` | value_story | SPEC-U-001 - an analyst submits a supplier registration above the approval threshold, the system shall send… | Spec Unit | Rules / Regression Slice | None | REQ-001, PRD-001, SPEC-001, SPEC-U-001, REQ-EARS-001 |
| `US-002` | value_story | SPEC-U-002 - an analyst submits a supplier registration above the approval threshold, the system shall send… | Spec Unit | Rules / Regression Slice | None | REQ-001, PRD-001, SPEC-001, SPEC-U-002, REQ-EARS-002 |

## Cross-Cutting Enabler Boundary

Use a separate enabler epic only when the work is specifically required to support project functionality across multiple stories, epics, FRs, or implementation surfaces. Valid enablers name the capability boundary they support, the risk or dependency they reduce, the reason they must be built earlier, and the objective evidence that proves completion.

Reject loose items such as "make an internal tool accessible", generic environment setup, broad infrastructure hardening, or unspecified backend/frontend preparation unless they are tied to this project's confirmed functionality and have implementation evidence.

## Retrieved Context Summary

| Backlog Need | Lenses | Trace | Context Pack |
| --- | --- | --- | --- |
| epic_value | business, product | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| functional_slicing | product, quality | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| technical_dependencies | technical | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| ux_states | design, quality | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| quality_risks | quality, compliance | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| open_uncertainty | product, delivery | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| enabler_boundary | technical, design, delivery | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| execution_commands | technical, quality | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| critical_surfaces | technical, quality | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| engineering_practices | technical, delivery | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| design_match | design | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |
| regression_contract | quality | PRD-001, REQ-001, REQ-002, SPEC-001 | `08_context_packs/backlog_generation.json` |

## Stories

### US-001 - SPEC-U-001 - an analyst submits a supplier registration above the approval threshold, the system shall send… [Label: Spec Unit]

**Description:** Delivers the behavior confirmed in `SPEC-U-001` as a traceable vertical slice.

**Lifecycle:** Stale / [UNASSIGNED]

**Narrative:**
As the Purchasing analysts,
I want to send the supplier registration to the approvals queue of the Head of Purchasing when an analyst submits a supplier registration above the approval threshold

**Slicing Pattern:** Rules / Regression Slice

**Slicing Rationale:** SPEC-U-001: The Spec Unit is shaped by a business rule, threshold, eligibility, exception, or regression-sensitive condition, so the slice uses the SPIDR Rules path.

**Type:** value_story

**Dependencies:** None

**Enables:** N/A

**Context Used:**
| Need | Artifact | Signal |
| --- | --- | --- |
| spec_unit | `SPEC-U-001` (spec_unit) | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. |

**Domain Context Coverage:**

| Domain | Evidence Used | Status | Impact |
| --- | --- | --- | --- |
| Product | `epic_value`, `functional_slicing` | Confirmed | Defines value, scope, slicing, FR/JTBD links and acceptance intent. |
| Technology | `technical_dependencies`, `execution_commands`, `critical_surfaces`, `engineering_practices` | Confirmed | Defines architecture, commands, affected surfaces, constraints and implementation risks. |
| Design | [PENDING DOMAIN CONTEXT] | Pending | Defines journeys, screens, states, components, tokens and interaction rules. |
| Quality | `quality_risks`, `regression_contract` | Confirmed | Defines testability, regression, evidence, test data and quality gates. |
| Delivery | `open_uncertainty` | Confirmed | Defines blockers, sequencing, dependencies, roadmap and planning uncertainty. |

**Agent Execution Contract:**

| Field | Value |
| --- | --- |
| Readiness | Ready With Domain Evidence |
| Agent profile | Product-to-implementation planning agent |
| Decision priority | Business value > correctness > safety/privacy > test evidence > implementation elegance |
| Commands | Pending: [PENDING DOMAIN CONTEXT] - [PENDING TECHNOLOGY CONTEXT] Provide build, lint, test, typecheck, migration or boot commands. |
| Critical surfaces | Confirmed: `critical_surfaces`, `technical_dependencies` in `08_context_packs/backlog_generation.json` |
| Design match | Not Applicable: N/A - No direct design execution contract is required for this story unless design context later marks it as impacted. |
| Engineering practices | Pending: [PENDING DOMAIN CONTEXT] - [PENDING TECHNOLOGY CONTEXT] Provide engineering handbook, ADRs, style rules, logging/error patterns or repo conventions. |
| Fail-to-Pass | AC-001-01, AC-001-02, AC-001-03 |
| Pass-to-Pass | AC-001-04 |
| Evidence | AC-001-05 |
| Parallelization | Can be planned as an early slice if domain context is sufficient and no shared-surface conflict is detected. |

**Autonomy Limits**

- Always: Preserve trace IDs in implementation notes, tests or evidence., Write or update tests/evidence for the acceptance criteria before marking the story done., Use retrieved domain context and workspace source files as authority.
- Ask First: Changing database schemas, auth/permission behavior, external contracts, deployment settings or shared platform configuration., Adding new dependencies or expanding scope beyond the story boundary., Editing files or surfaces not cited by Technology/Design context when the blast radius is unclear.
- Never: Invent missing Technology, Design or Quality context., Commit credentials, private URLs, raw payloads, account IDs or sensitive client facts., Modify unrelated flows to make the story pass.

**Blast Radius**

- Keep changes inside the confirmed capability boundary for this story.
- Do not alter upstream discovery, PRD or specs without a traced /sync or gap-resolution event.
- Treat unlisted shared systems, auth flows, data contracts, design system foundations and deployment settings as out of scope unless domain context explicitly includes them.


**Retrieval Plan For Execution Agents:**

| Agent | Domain | Query | Expected Evidence | Required Before |
| --- | --- | --- | --- | --- |
| Planner | any | `US-001 SPEC-U-001 - an analyst submits a supplier registration above the approval threshold, the system shall send… dependencies sequencing parallelization blast radius` | Dependencies, blockers, enables edges, sequencing and scope boundaries. | planning |
| QA | quality | `US-001 SPEC-U-001 - an analyst submits a supplier registration above the approval threshold, the system shall send… fail-to-pass pass-to-pass regression evidence test data acceptance` | Acceptance criteria classifications, regression expectations, evidence and test data. | test design |



**In Scope:**
- The smallest user-observable behavior that satisfies `SPEC-U-001`.
- Required validation, recoverable failure behavior and trace evidence for this slice.
- Domain context cited above, or `[PENDING INPUT]` if the evidence is missing.

**Out Of Scope:**
- Unconfirmed variations, optimizations or implementation details not required for this slice.
- Sensitive raw data, credentials, private URLs or client-specific operational facts.

**Acceptance Criteria:**

> **AC-001-01 - Spec Unit Happy Path [fail-to-pass]:**
> Given `SPEC-U-001` is confirmed and its sources are available,
> When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing.,
> Then the system produces the observable result the unit states and keeps the trace to its evidence.

> **AC-001-02 - Spec Unit Validation Path [fail-to-pass]:**
> Given a precondition, data item or rule that `SPEC-U-001` requires is not met,
> When the user or the system tries to complete the slice,
> Then the risky step is blocked or left recoverable, and no false success is recorded.

> **AC-001-03 - Failure And Recovery Path [fail-to-pass]:**
> Given a dependency, data item, permission or external state the unit cites is not available,
> When the system tries to complete the slice,
> Then the failure is visible, partial information is not shown as final, and auditability is preserved.

> **AC-001-04 - Regression Path [pass-to-pass]:**
> Given existing behavior, contracts or related tests are in place before this story is built,
> When the increment is validated together with the regression defined by Quality or the repository,
> Then existing capabilities keep passing with no side effects outside the declared blast radius.

> **AC-001-05 - Quality Evidence Path [evidence]:**
> Given Quality reviews the story for acceptance or automation,
> When it reads the criteria, scope, dependencies and traces,
> Then it finds SPEC-U-001, REQ-EARS-001, REQ-001, PRD-001, SPEC-001 and the criteria in a verifiable form.

**Definition Of Ready:**
- [ ] Product, design, technology and quality context is cited or explicitly pending.
- [x] Dependencies are known and do not hide a layer-only prerequisite.
- [x] Acceptance criteria are testable without reading the full workspace.
- [x] Open gaps or assumptions are visible before planning.

**DoR Gate Missing Items:**
- Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.60.
- Assign a human owner with /story-status --owner before treating the story as Ready.

**Definition Of Done:**
- [ ] Code and artifact review completed.
- [ ] Happy, validation and failure/recovery paths verified.
- [ ] Trace IDs remain visible in implementation notes, tests or evidence.
- [ ] No unrelated scope was added during implementation.

**DoD Gate Missing Items:**
- Attach traced downstream acceptance evidence before treating the story as Done.
- DoR must pass before DoD can pass.

**Traceability:** REQ-001, PRD-001, SPEC-001, SPEC-U-001, REQ-EARS-001


### US-002 - SPEC-U-002 - an analyst submits a supplier registration above the approval threshold, the system shall send… [Label: Spec Unit]

**Description:** Delivers the behavior confirmed in `SPEC-U-002` as a traceable vertical slice.

**Lifecycle:** Draft / [UNASSIGNED]

**Narrative:**
As the Purchasing analysts,
I want to send the supplier registration to the approvals queue of the Compliance reviewer when an analyst submits a supplier registration above the approval threshold

**Slicing Pattern:** Rules / Regression Slice

**Slicing Rationale:** SPEC-U-002: The Spec Unit is shaped by a business rule, threshold, eligibility, exception, or regression-sensitive condition, so the slice uses the SPIDR Rules path.

**Type:** value_story

**Dependencies:** None

**Enables:** N/A

**Context Used:**
| Need | Artifact | Signal |
| --- | --- | --- |
| spec_unit | `SPEC-U-002` (spec_unit) | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. |

**Domain Context Coverage:**

| Domain | Evidence Used | Status | Impact |
| --- | --- | --- | --- |
| Product | `epic_value`, `functional_slicing` | Confirmed | Defines value, scope, slicing, FR/JTBD links and acceptance intent. |
| Technology | `technical_dependencies`, `execution_commands`, `critical_surfaces`, `engineering_practices` | Confirmed | Defines architecture, commands, affected surfaces, constraints and implementation risks. |
| Design | [PENDING DOMAIN CONTEXT] | Pending | Defines journeys, screens, states, components, tokens and interaction rules. |
| Quality | `quality_risks`, `regression_contract` | Confirmed | Defines testability, regression, evidence, test data and quality gates. |
| Delivery | `open_uncertainty` | Confirmed | Defines blockers, sequencing, dependencies, roadmap and planning uncertainty. |

**Agent Execution Contract:**

| Field | Value |
| --- | --- |
| Readiness | Ready With Domain Evidence |
| Agent profile | Product-to-implementation planning agent |
| Decision priority | Business value > correctness > safety/privacy > test evidence > implementation elegance |
| Commands | Pending: [PENDING DOMAIN CONTEXT] - [PENDING TECHNOLOGY CONTEXT] Provide build, lint, test, typecheck, migration or boot commands. |
| Critical surfaces | Confirmed: `critical_surfaces`, `technical_dependencies` in `08_context_packs/backlog_generation.json` |
| Design match | Not Applicable: N/A - No direct design execution contract is required for this story unless design context later marks it as impacted. |
| Engineering practices | Pending: [PENDING DOMAIN CONTEXT] - [PENDING TECHNOLOGY CONTEXT] Provide engineering handbook, ADRs, style rules, logging/error patterns or repo conventions. |
| Fail-to-Pass | AC-002-01, AC-002-02, AC-002-03 |
| Pass-to-Pass | AC-002-04 |
| Evidence | AC-002-05 |
| Parallelization | Can be planned as an early slice if domain context is sufficient and no shared-surface conflict is detected. |

**Autonomy Limits**

- Always: Preserve trace IDs in implementation notes, tests or evidence., Write or update tests/evidence for the acceptance criteria before marking the story done., Use retrieved domain context and workspace source files as authority.
- Ask First: Changing database schemas, auth/permission behavior, external contracts, deployment settings or shared platform configuration., Adding new dependencies or expanding scope beyond the story boundary., Editing files or surfaces not cited by Technology/Design context when the blast radius is unclear.
- Never: Invent missing Technology, Design or Quality context., Commit credentials, private URLs, raw payloads, account IDs or sensitive client facts., Modify unrelated flows to make the story pass.

**Blast Radius**

- Keep changes inside the confirmed capability boundary for this story.
- Do not alter upstream discovery, PRD or specs without a traced /sync or gap-resolution event.
- Treat unlisted shared systems, auth flows, data contracts, design system foundations and deployment settings as out of scope unless domain context explicitly includes them.


**Retrieval Plan For Execution Agents:**

| Agent | Domain | Query | Expected Evidence | Required Before |
| --- | --- | --- | --- | --- |
| Planner | any | `US-002 SPEC-U-002 - an analyst submits a supplier registration above the approval threshold, the system shall send… dependencies sequencing parallelization blast radius` | Dependencies, blockers, enables edges, sequencing and scope boundaries. | planning |
| QA | quality | `US-002 SPEC-U-002 - an analyst submits a supplier registration above the approval threshold, the system shall send… fail-to-pass pass-to-pass regression evidence test data acceptance` | Acceptance criteria classifications, regression expectations, evidence and test data. | test design |



**In Scope:**
- The smallest user-observable behavior that satisfies `SPEC-U-002`.
- Required validation, recoverable failure behavior and trace evidence for this slice.
- Domain context cited above, or `[PENDING INPUT]` if the evidence is missing.

**Out Of Scope:**
- Unconfirmed variations, optimizations or implementation details not required for this slice.
- Sensitive raw data, credentials, private URLs or client-specific operational facts.

**Acceptance Criteria:**

> **AC-002-01 - Spec Unit Happy Path [fail-to-pass]:**
> Given `SPEC-U-002` is confirmed and its sources are available,
> When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer.,
> Then the system produces the observable result the unit states and keeps the trace to its evidence.

> **AC-002-02 - Spec Unit Validation Path [fail-to-pass]:**
> Given a precondition, data item or rule that `SPEC-U-002` requires is not met,
> When the user or the system tries to complete the slice,
> Then the risky step is blocked or left recoverable, and no false success is recorded.

> **AC-002-03 - Failure And Recovery Path [fail-to-pass]:**
> Given a dependency, data item, permission or external state the unit cites is not available,
> When the system tries to complete the slice,
> Then the failure is visible, partial information is not shown as final, and auditability is preserved.

> **AC-002-04 - Regression Path [pass-to-pass]:**
> Given existing behavior, contracts or related tests are in place before this story is built,
> When the increment is validated together with the regression defined by Quality or the repository,
> Then existing capabilities keep passing with no side effects outside the declared blast radius.

> **AC-002-05 - Quality Evidence Path [evidence]:**
> Given Quality reviews the story for acceptance or automation,
> When it reads the criteria, scope, dependencies and traces,
> Then it finds SPEC-U-002, REQ-EARS-002, REQ-001, PRD-001, SPEC-001 and the criteria in a verifiable form.

**Definition Of Ready:**
- [ ] Product, design, technology and quality context is cited or explicitly pending.
- [x] Dependencies are known and do not hide a layer-only prerequisite.
- [x] Acceptance criteria are testable without reading the full workspace.
- [x] Open gaps or assumptions are visible before planning.

**DoR Gate Missing Items:**
- Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.60.
- Assign a human owner with /story-status --owner before treating the story as Ready.

**Definition Of Done:**
- [ ] Code and artifact review completed.
- [ ] Happy, validation and failure/recovery paths verified.
- [ ] Trace IDs remain visible in implementation notes, tests or evidence.
- [ ] No unrelated scope was added during implementation.

**DoD Gate Missing Items:**
- Attach traced downstream acceptance evidence before treating the story as Done.
- DoR must pass before DoD can pass.

**Traceability:** REQ-001, PRD-001, SPEC-001, SPEC-U-002, REQ-EARS-002


## Epic Readiness Checklist

- [ ] Each story is traceable to `REQ-001`, `PRD-001`, `SPEC-001`, and at least one confirmed `SPEC-U-*` or explicit `[PENDING INPUT]` gap.
- [ ] Each story has declarative acceptance criteria with happy, validation, failure/recovery and quality evidence paths.
- [ ] Dependencies and pending context are explicit.
- [ ] No story is only a technical layer unless marked as a spike/scaffolding exception.
- [ ] The epic can be handed to planning, implementation and test agents without loading the entire workspace.

## Agent Backlog Refinements

_Origin: agent. Validated by `/refine-backlog` against local source-of-truth citations. These are governed proposals for BA review; they do not replace the slicing model or rewrite scope automatically._

| ID | Kind | Target | Source Units | Recommendation | Citations |
| --- | --- | --- | --- | --- | --- |
| `BREF-001` | reslice | US-001 | SPEC-U-001 | Keep the registration story focused on the approvals queue; leave the rejection email for its own story. | `When an analyst submits a supplier registration above the approval threshold` |

Scope: `epic`.
