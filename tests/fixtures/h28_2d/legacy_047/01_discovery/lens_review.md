# Multi-Lens Critical Review - ALTA_PROV

- Raw source: `RAW-001`
- Requirement: `REQ-001`

This artifact forces discovery to scrutinize the request from Product, Technology, Design, and Quality before downstream PRD/spec/backlog work.

| Lens | Reviewer Stance | Evidence Found | Critical Questions | Related Gaps |
| --- | --- | --- | --- | --- |
| business/product | Senior BA / Product Lead | Source only; no domain context folder evidence | What outcome, user, scope boundary, metric source, or priority remains ambiguous? | `GAP-BUSINESS-RULES`, `GAP-CTP-EXCLUSION`, `GAP-PRD-PERSONA-DETAIL`, `GAP-USERS` |
| product | Product Strategist | Source only; no domain context folder evidence | Is the as-is/to-be delta, rule set, dependency map, and rollout path clear enough to shape PRD and backlog? | `GAP-BACKLOG-SLICING-READINESS`, `GAP-BUSINESS-RULES`, `GAP-CTP-MANUAL-STEP`, `GAP-DELIVERY-READINESS`, `GAP-PRODUCT-ASIS-TOBE` |
| technical | Tech Lead | Source only; no domain context folder evidence | Which systems, endpoint/event surfaces, create/modify/reuse decisions, security, observability, or ownership constraints are required before Technology can deepen the design? | `GAP-BACKEND-SURFACE`, `GAP-BACKLOG-ENABLERS`, `GAP-TECH-DATA-SOURCE`, `GAP-TECH-DEEP-DIVE-INPUT`, `GAP-TECH-NFR` |
| design | UX/UI Designer | Source only; no domain context folder evidence | Which journey, screens, states, error/empty/loading behavior, or accessibility requirements are unresolved? | `GAP-DESIGN-FLOW`, `GAP-DESIGN-PROTOTYPE-INPUT`, `GAP-DESIGN-STATES` |
| quality | Quality Lead | Source only; no domain context folder evidence | What acceptance criteria, risks, negative paths, stale/missing data cases, or test evidence are missing? | `GAP-ACCEPTANCE`, `GAP-PRD-NFR-KPI`, `GAP-QUALITY`, `GAP-QUALITY-HANDOFF` |

## Mature Requirement Coverage Rubric

| Area | Mature Signal | Primary Lens | Gap When Missing |
| --- | --- | --- | --- |
| Identity and value | Initiative name, pain, target outcome, measurable success, and metric source are explicit. | Business/Product | GAP-OBJECTIVE or GAP-METRIC-SOURCE |
| Actors and responsibilities | Stakeholders, users, external teams, owners, and role-level objectives are identified. | Business/Product | GAP-USERS |
| Scope boundaries | In scope, out of scope, unchanged behavior, and non-goals are stated. | Product | GAP-SCOPE |
| As-is / to-be delta | Current process, target process, and functional delta are comparable. | Product | GAP-PRODUCT-ASIS-TOBE |
| Business rules and edge cases | Decision rules, exceptions, fallbacks, and boundary cases are explicit. | Business/Quality | GAP-BUSINESS-RULES |
| Data and integrations | Systems, APIs/events, create/modify/reuse decisions, ownership, source of truth, and critical fields are clear enough for Technology to produce detailed context packs. | Technology | GAP-TECH-DATA-SOURCE |
| Technology deep-dive readiness | Repositories or components to inspect, architecture questions, endpoint/event inventory, dependencies, and technical risks are explicit enough for a technical context pack. | Technology | GAP-TECH-DEEP-DIVE-INPUT |
| Frontend implementation readiness | Affected surfaces, roles, UI states, validations, copy, analytics/telemetry needs, and API binding expectations are visible. | Frontend/Design | GAP-FRONTEND-SURFACE |
| Backend implementation readiness | Capabilities, business rules, integrations, persistence/source-of-truth needs, exposed contracts, observability, and failure behavior are visible. | Backend/Technology | GAP-BACKEND-SURFACE |
| Non-functional constraints | Security, privacy, performance, observability, availability, and compliance constraints are visible. | Technology/Compliance | GAP-TECH-NFR or GAP-GOVERNANCE-CONSTRAINTS |
| UX journey and states | User flows, affected screens, copy/messaging, empty/loading/error states, and unchanged UX are clear. | Design | GAP-DESIGN-FLOW or GAP-DESIGN-STATES |
| Design prototype readiness | The brief states what Design should validate or prototype, including target users, journey moments, decisions, states, and visual evidence references. | Design | GAP-DESIGN-PROTOTYPE-INPUT |
| Acceptance and quality | Happy path, negative paths, stale/missing data, test data, and acceptance criteria are testable. | Quality | GAP-ACCEPTANCE or GAP-QUALITY |
| Quality handoff readiness | Critical flows, edge cases, regression areas, test data needs, and evidence expectations are explicit enough for QA to deepen coverage. | Quality | GAP-QUALITY-HANDOFF |
| Delivery readiness | Dependencies, environments, pending approvals, timing, rollout, and open uncertainties are tracked. | Delivery/Product | GAP-DELIVERY-READINESS |
| Backlog slicing readiness | First value slice, meaningful story boundary, deferred variants/rules, and valid cross-cutting enablers are explicit enough to avoid micro-stories or loose infrastructure work. | Product/Technology/Quality | GAP-BACKLOG-SLICING-READINESS or GAP-BACKLOG-ENABLERS |

## Crystallization Gate

- Product must confirm outcome, users, scope, and priority.
- Technology must confirm data sources, integrations, constraints, security, and observability when relevant.
- Design must confirm journey, screens, states, accessibility, and interaction expectations when relevant.
- Quality must confirm acceptance strategy, testability, risk scenarios, and metric fidelity.
- Any unanswered critical or high gap blocks maturity; medium gaps stay visible for PRD/spec/backlog assumptions.
