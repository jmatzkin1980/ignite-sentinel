# Knowledge State - ALTA_PROV

Canonical discovery knowledge ledger by lens. It consolidates seeds, gaps, and
decisions from governed workspace artifacts; it does not invent missing content.
Every confirmed or inferred statement keeps evidence, and unresolved knowledge is
explicitly marked `[PENDING INPUT]`.

## Summary

- Total units: 64
- By status: CONFIRMED: 10, OPEN: 54
- By lens: business: 6, compliance: 6, delivery: 4, design: 6, product: 26, quality: 8, technical: 8

## Knowledge Units

| Unit ID | Lens | Status | Statement | Evidence | Links |
| --- | --- | --- | --- | --- | --- |
| KLU-001 | product | CONFIRMED | In scope: registration form, approvals queue and tax id validation. Out of scope: removing or editing suppliers. | `RAW-001`: In scope: registration form, approvals queue and tax id validation. Out of scope: removing or editing suppliers. | seed=`SEED-001`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-002 | business | OPEN | Target users or personas are not explicit. | [PENDING INPUT] | seed=`SEED-002`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-003 | business | OPEN | Business rules, exclusions, or decision rules are not explicit enough for downstream slicing. | [PENDING INPUT] | seed=`SEED-003`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-004 | product | OPEN | Persona attributes are not complete enough for a PRD: goals, pain points, proficiency, and usage frequency are unclear. | [PENDING INPUT] | seed=`SEED-004`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-005 | product | OPEN | Exclusion named without its counterpart: decision (who, when) · destination. | [PENDING INPUT] | seed=`SEED-005`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-006 | product | OPEN | Current state and target state are not both explicit enough to compare impact. | [PENDING INPUT] | seed=`SEED-006`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-007 | product | OPEN | Backlog slicing signals are not explicit enough: first value slice, workflow paths, variants, rule deferral, or story boundaries are unclear. | [PENDING INPUT] | seed=`SEED-007`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-008 | product | OPEN | Manual Step named without its counterpart: procedure · owner. | [PENDING INPUT] | seed=`SEED-008`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-009 | quality | OPEN | Acceptance criteria or success conditions are missing. | [PENDING INPUT] | seed=`SEED-009`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-010 | quality | OPEN | Quality or testability expectations are not explicit. | [PENDING INPUT] | seed=`SEED-010`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-011 | quality | OPEN | Quality handoff is not explicit enough: critical flows, edge cases, test data, regression risks, or evidence expectations are unclear. | [PENDING INPUT] | seed=`SEED-011`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-012 | product | OPEN | NFRs, KPIs, targets, measurement method, or timeframe are not explicit enough for PRD governance. | [PENDING INPUT] | seed=`SEED-012`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-013 | technical | OPEN | Data source, integration, or system ownership is not explicit in source or technology context. | [PENDING INPUT] | seed=`SEED-013`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-014 | technical | OPEN | Performance, security, observability, or operational constraints are not explicit. | [PENDING INPUT] | seed=`SEED-014`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-015 | product | OPEN | Cross-cutting enablers are not explicit enough: implementation work that must be built in advance across frontend/backend or architecture surfaces must be tied to confirmed project functionality and boundary. | [PENDING INPUT] | seed=`SEED-015`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-016 | product | OPEN | Backend implementation surface is not explicit enough: capabilities, integrations, rules, persistence, contracts, or failure behavior are unclear. | [PENDING INPUT] | seed=`SEED-016`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-017 | technical | OPEN | Technology has insufficient input to perform repository, architecture, endpoint/event, source-of-truth, or risk analysis. | [PENDING INPUT] | seed=`SEED-017`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-018 | compliance | OPEN | Governance, security, privacy, compliance, or operational restrictions are not explicit. | [PENDING INPUT] | seed=`SEED-018`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-019 | compliance | OPEN | Domain terms are used without a glossary: no definitions, canonical names or 'do not confuse with' notes. | [PENDING INPUT] | seed=`SEED-019`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-020 | compliance | OPEN | Mandatory constraints, pending inputs or governance and audit notes are not explicit enough for a complete PRD. | [PENDING INPUT] | seed=`SEED-020`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-021 | delivery | OPEN | Dependencies, environments, ownership, timing, or rollout constraints are not explicit. | [PENDING INPUT] | seed=`SEED-021`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-022 | product | OPEN | Dependencies, owners, MVP scope, nice-to-haves, or roadmap are not explicit enough for PRD execution planning. | [PENDING INPUT] | seed=`SEED-022`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-023 | product | OPEN | Rollout approach, target environments, or release constraints are not explicit enough for PRD execution planning. | [PENDING INPUT] | seed=`SEED-023`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-024 | design | OPEN | User journey, screen flow, or interaction model is not explicit in source or design context. | [PENDING INPUT] | seed=`SEED-024`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-025 | design | OPEN | Required UI states for loading, empty, error, and recovery are not explicit. | [PENDING INPUT] | seed=`SEED-025`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-026 | design | OPEN | The requirement does not make clear what Design must prototype or validate in user flows. | [PENDING INPUT] | seed=`SEED-026`, artifact=`SEED-001`, source=`RAW-001` |
| KLU-027 | product | CONFIRMED | The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold. | `EVT-001`: The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold. | seed=`AUTO-SEED-EVT-001-001`, gap=`GAP-USERS`, artifact=`SEED-001`, source=`EVT-001` |
| KLU-028 | product | CONFIRMED | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | `EVT-001`: When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | seed=`AUTO-SEED-EVT-001-002`, gap=`GAP-ACCEPTANCE`, artifact=`SEED-001`, source=`EVT-001` |
| KLU-029 | product | CONFIRMED | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | `EVT-004`: When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | seed=`AUTO-SEED-EVT-004-001`, gap=`GAP-ACCEPTANCE`, artifact=`SEED-001`, source=`EVT-004` |
| KLU-030 | business | CONFIRMED | Target users or personas are not explicit. | [PENDING INPUT] | gap=`GAP-USERS`, artifact=`GAP-001` |
| KLU-031 | business | OPEN | Business rules, exclusions, or decision rules are not explicit enough for downstream slicing. | [PENDING INPUT] | gap=`GAP-BUSINESS-RULES`, artifact=`GAP-001` |
| KLU-032 | business | OPEN | Persona attributes are not complete enough for a PRD: goals, pain points, proficiency, and usage frequency are unclear. | [PENDING INPUT] | gap=`GAP-PRD-PERSONA-DETAIL`, artifact=`GAP-001` |
| KLU-033 | business | OPEN | Exclusion named without its counterpart: decision (who, when) · destination. | `GAP-001`: out of scope | gap=`GAP-CTP-EXCLUSION`, artifact=`GAP-001` |
| KLU-034 | product | OPEN | Current state and target state are not both explicit enough to compare impact. | [PENDING INPUT] | gap=`GAP-PRODUCT-ASIS-TOBE`, artifact=`GAP-001` |
| KLU-035 | product | OPEN | Backlog slicing signals are not explicit enough: first value slice, workflow paths, variants, rule deferral, or story boundaries are unclear. | [PENDING INPUT] | gap=`GAP-BACKLOG-SLICING-READINESS`, artifact=`GAP-001` |
| KLU-036 | product | OPEN | Manual Step named without its counterpart: procedure · owner. | `GAP-001`: backoffice | gap=`GAP-CTP-MANUAL-STEP`, artifact=`GAP-001` |
| KLU-037 | quality | CONFIRMED | Acceptance criteria or success conditions are missing. | `GAP-001`: reopened (false premise); previous closure kept: answered (accepted late change GAP-CHG-CEC9DD) | gap=`GAP-ACCEPTANCE`, artifact=`GAP-001` |
| KLU-038 | quality | OPEN | Quality or testability expectations are not explicit. | [PENDING INPUT] | gap=`GAP-QUALITY`, artifact=`GAP-001` |
| KLU-039 | quality | OPEN | Quality handoff is not explicit enough: critical flows, edge cases, test data, regression risks, or evidence expectations are unclear. | [PENDING INPUT] | gap=`GAP-QUALITY-HANDOFF`, artifact=`GAP-001` |
| KLU-040 | quality | OPEN | NFRs, KPIs, targets, measurement method, or timeframe are not explicit enough for PRD governance. | [PENDING INPUT] | gap=`GAP-PRD-NFR-KPI`, artifact=`GAP-001` |
| KLU-041 | technical | OPEN | Data source, integration, or system ownership is not explicit in source or technology context. | [PENDING INPUT] | gap=`GAP-TECH-DATA-SOURCE`, artifact=`GAP-001` |
| KLU-042 | technical | OPEN | Performance, security, observability, or operational constraints are not explicit. | [PENDING INPUT] | gap=`GAP-TECH-NFR`, artifact=`GAP-001` |
| KLU-043 | technical | OPEN | Cross-cutting enablers are not explicit enough: implementation work that must be built in advance across frontend/backend or architecture surfaces must be tied to confirmed project functionality and boundary. | [PENDING INPUT] | gap=`GAP-BACKLOG-ENABLERS`, artifact=`GAP-001` |
| KLU-044 | technical | OPEN | Backend implementation surface is not explicit enough: capabilities, integrations, rules, persistence, contracts, or failure behavior are unclear. | [PENDING INPUT] | gap=`GAP-BACKEND-SURFACE`, artifact=`GAP-001` |
| KLU-045 | technical | OPEN | Technology has insufficient input to perform repository, architecture, endpoint/event, source-of-truth, or risk analysis. | `GAP-001`: system | gap=`GAP-TECH-DEEP-DIVE-INPUT`, artifact=`GAP-001` |
| KLU-046 | compliance | OPEN | Governance, security, privacy, compliance, or operational restrictions are not explicit. | [PENDING INPUT] | gap=`GAP-GOVERNANCE-CONSTRAINTS`, artifact=`GAP-001` |
| KLU-047 | compliance | OPEN | Domain terms are used without a glossary: no definitions, canonical names or 'do not confuse with' notes. | [PENDING INPUT] | gap=`GAP-PRD-GLOSSARY-GOVERNANCE`, artifact=`GAP-001` |
| KLU-048 | compliance | OPEN | Mandatory constraints, pending inputs or governance and audit notes are not explicit enough for a complete PRD. | [PENDING INPUT] | gap=`GAP-PRD-GOVERNANCE`, artifact=`GAP-001` |
| KLU-049 | delivery | OPEN | Dependencies, environments, ownership, timing, or rollout constraints are not explicit. | [PENDING INPUT] | gap=`GAP-DELIVERY-READINESS`, artifact=`GAP-001` |
| KLU-050 | delivery | OPEN | Dependencies, owners, MVP scope, nice-to-haves, or roadmap are not explicit enough for PRD execution planning. | [PENDING INPUT] | gap=`GAP-PRD-DEPENDENCIES-ROADMAP`, artifact=`GAP-001` |
| KLU-051 | delivery | OPEN | Rollout approach, target environments, or release constraints are not explicit enough for PRD execution planning. | [PENDING INPUT] | gap=`GAP-PRD-ROLLOUT-ENVIRONMENTS`, artifact=`GAP-001` |
| KLU-052 | design | OPEN | User journey, screen flow, or interaction model is not explicit in source or design context. | `GAP-001`: app | gap=`GAP-DESIGN-FLOW`, artifact=`GAP-001` |
| KLU-053 | design | OPEN | Required UI states for loading, empty, error, and recovery are not explicit. | `GAP-001`: app | gap=`GAP-DESIGN-STATES`, artifact=`GAP-001` |
| KLU-054 | design | OPEN | The requirement does not make clear what Design must prototype or validate in user flows. | `GAP-001`: app | gap=`GAP-DESIGN-PROTOTYPE-INPUT`, artifact=`GAP-001` |
| KLU-055 | product | OPEN | Brief v2 places with no open gap of their own (1.2, 1.3, 1.4). | [PENDING INPUT] | gap=`GAP-BRIEF-S1`, artifact=`GAP-001` |
| KLU-056 | product | OPEN | Brief v2 places with no open gap of their own (2.3, 2.4, 2.5). | [PENDING INPUT] | gap=`GAP-BRIEF-S2`, artifact=`GAP-001` |
| KLU-057 | product | OPEN | Brief v2 places with no open gap of their own (3.1, 3.3, 3.4, 3.5). | [PENDING INPUT] | gap=`GAP-BRIEF-S3`, artifact=`GAP-001` |
| KLU-058 | product | OPEN | Brief v2 places with no open gap of their own (4.2, 4.4, 4.5). | [PENDING INPUT] | gap=`GAP-BRIEF-S4`, artifact=`GAP-001` |
| KLU-059 | product | OPEN | Brief v2 places with no open gap of their own (5.0, 5.4, 5.6, 5.7, 5.8, 5.9, 5.10, 5.13, 5.14, 5.15, 5.18, 5.19, 5.20, 5.21, 5.22, 5.23, 5.25). | [PENDING INPUT] | gap=`GAP-BRIEF-S5`, artifact=`GAP-001` |
| KLU-060 | quality | CONFIRMED | Late change on GAP-ACCEPTANCE (reopen_gap): EVT-003 line 3: "now go to the Compliance reviewer instead of the Head of Purchasing"; GAP-ACCEPTANCE: "send it to the approvals queue of the Head of Purchasing" | `GAP-001`: EVT-003, F-03 | gap=`GAP-CHG-CEC9DD`, artifact=`GAP-001` |
| KLU-061 | product | OPEN | Confirm scope, success criteria, and implementation constraints with stakeholders. | [PENDING INPUT] | decision=`DEC-001`, artifact=`DEC-001`, parent=`REQ-001` |
| KLU-062 | product | CONFIRMED | The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold. | `DEC-001`: The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold. | decision=`AUTO-DEC-EVT-001-001`, artifact=`DEC-001`, parent=`GAP-USERS` |
| KLU-063 | product | CONFIRMED | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | `DEC-001`: When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | decision=`AUTO-DEC-EVT-001-002`, artifact=`DEC-001`, parent=`GAP-ACCEPTANCE` |
| KLU-064 | product | CONFIRMED | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | `DEC-001`: When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | decision=`AUTO-DEC-EVT-004-001`, artifact=`DEC-001`, parent=`GAP-ACCEPTANCE` |
