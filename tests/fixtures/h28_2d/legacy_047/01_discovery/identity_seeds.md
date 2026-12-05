# Identity Seeds - ALTA_PROV

Seeds are atomic truths or pending truths extracted from evidence. Source files remain authoritative; memory is retrieval only.

| Seed ID | Lens | Origin Type | Origin Ref | Atomic Statement | Status | Node Type |
| --- | --- | --- | --- | --- | --- | --- |
| SEED-001 | product | INPUT | `RAW-001` | In scope: registration form, approvals queue and tax id validation. Out of scope: removing or editing suppliers. | KNOWN | SCOPE_RULE |
| SEED-002 | business | INPUT | `RAW-001` | Target users or personas are not explicit. | PENDING | GAP_PLACEHOLDER |
| SEED-003 | business | INPUT | `RAW-001` | Business rules, exclusions, or decision rules are not explicit enough for downstream slicing. | PENDING | GAP_PLACEHOLDER |
| SEED-004 | product | INPUT | `RAW-001` | Persona attributes are not complete enough for a PRD: goals, pain points, proficiency, and usage frequency are unclear. | PENDING | GAP_PLACEHOLDER |
| SEED-005 | product | INPUT | `RAW-001` | Exclusion named without its counterpart: decision (who, when) · destination. | PENDING | GAP_PLACEHOLDER |
| SEED-006 | product | INPUT | `RAW-001` | Current state and target state are not both explicit enough to compare impact. | PENDING | GAP_PLACEHOLDER |
| SEED-007 | product | INPUT | `RAW-001` | Backlog slicing signals are not explicit enough: first value slice, workflow paths, variants, rule deferral, or story boundaries are unclear. | PENDING | GAP_PLACEHOLDER |
| SEED-008 | product | INPUT | `RAW-001` | Manual Step named without its counterpart: procedure · owner. | PENDING | GAP_PLACEHOLDER |
| SEED-009 | quality | INPUT | `RAW-001` | Acceptance criteria or success conditions are missing. | PENDING | GAP_PLACEHOLDER |
| SEED-010 | quality | INPUT | `RAW-001` | Quality or testability expectations are not explicit. | PENDING | GAP_PLACEHOLDER |
| SEED-011 | quality | INPUT | `RAW-001` | Quality handoff is not explicit enough: critical flows, edge cases, test data, regression risks, or evidence expectations are unclear. | PENDING | GAP_PLACEHOLDER |
| SEED-012 | product | INPUT | `RAW-001` | NFRs, KPIs, targets, measurement method, or timeframe are not explicit enough for PRD governance. | PENDING | GAP_PLACEHOLDER |
| SEED-013 | technical | INPUT | `RAW-001` | Data source, integration, or system ownership is not explicit in source or technology context. | PENDING | GAP_PLACEHOLDER |
| SEED-014 | technical | INPUT | `RAW-001` | Performance, security, observability, or operational constraints are not explicit. | PENDING | GAP_PLACEHOLDER |
| SEED-015 | product | INPUT | `RAW-001` | Cross-cutting enablers are not explicit enough: implementation work that must be built in advance across frontend/backend or architecture surfaces must be tied to confirmed project functionality and boundary. | PENDING | GAP_PLACEHOLDER |
| SEED-016 | product | INPUT | `RAW-001` | Backend implementation surface is not explicit enough: capabilities, integrations, rules, persistence, contracts, or failure behavior are unclear. | PENDING | GAP_PLACEHOLDER |
| SEED-017 | technical | INPUT | `RAW-001` | Technology has insufficient input to perform repository, architecture, endpoint/event, source-of-truth, or risk analysis. | PENDING | GAP_PLACEHOLDER |
| SEED-018 | compliance | INPUT | `RAW-001` | Governance, security, privacy, compliance, or operational restrictions are not explicit. | PENDING | GAP_PLACEHOLDER |
| SEED-019 | compliance | INPUT | `RAW-001` | Domain terms are used without a glossary: no definitions, canonical names or 'do not confuse with' notes. | PENDING | GAP_PLACEHOLDER |
| SEED-020 | compliance | INPUT | `RAW-001` | Mandatory constraints, pending inputs or governance and audit notes are not explicit enough for a complete PRD. | PENDING | GAP_PLACEHOLDER |
| SEED-021 | delivery | INPUT | `RAW-001` | Dependencies, environments, ownership, timing, or rollout constraints are not explicit. | PENDING | GAP_PLACEHOLDER |
| SEED-022 | product | INPUT | `RAW-001` | Dependencies, owners, MVP scope, nice-to-haves, or roadmap are not explicit enough for PRD execution planning. | PENDING | GAP_PLACEHOLDER |
| SEED-023 | product | INPUT | `RAW-001` | Rollout approach, target environments, or release constraints are not explicit enough for PRD execution planning. | PENDING | GAP_PLACEHOLDER |
| SEED-024 | design | INPUT | `RAW-001` | User journey, screen flow, or interaction model is not explicit in source or design context. | PENDING | GAP_PLACEHOLDER |
| SEED-025 | design | INPUT | `RAW-001` | Required UI states for loading, empty, error, and recovery are not explicit. | PENDING | GAP_PLACEHOLDER |
| SEED-026 | design | INPUT | `RAW-001` | The requirement does not make clear what Design must prototype or validate in user flows. | PENDING | GAP_PLACEHOLDER |

## Gap Resolution Seeds

| Seed ID | Gap ID | Status | Statement | Source | Brief Section | PRD Section |
| --- | --- | --- | --- | --- | --- | --- |
| AUTO-SEED-EVT-001-001 | `GAP-USERS` | CONFIRMED | The Purchasing analysts enter the registrations and the Head of Purchasing approves those above the threshold. | `EVT-001` | 2 | 3 |
| AUTO-SEED-EVT-001-002 | `GAP-ACCEPTANCE` | CONFIRMED | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | `EVT-001` | - | 4 |

## Gap Resolution Seeds

| Seed ID | Gap ID | Status | Statement | Source | Brief Section | PRD Section |
| --- | --- | --- | --- | --- | --- | --- |
| AUTO-SEED-EVT-004-001 | `GAP-ACCEPTANCE` | CONFIRMED | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | `EVT-004` | - | 4 |
