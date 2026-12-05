# Specs - ALTA_PROV

## Spec Contract

- Purpose: provide an agent-friendly execution contract for backlog generation.
- Human PRD: `03_specs/prd.md`
- Mature source: `02_requirements/project-brief.md`
- Trace anchors: `REQ-001`, `PRD-001`, `SPEC-001`
- Context pack: `08_context_packs/specs_generation.json`
- Rule: agents must retrieve focused context before expanding backlog slices. Do not reread the whole workspace unless the retrieval pack is insufficient.
- Unit rule: execution detail lives in `03_specs/units/SPEC-U-NNN.md`; this file is the index and handoff contract.

## Requirement Snapshot

The mature requirement remains authoritative in `02_requirements/project-brief.md`. This spec keeps only the execution signals agents need before progressive disclosure.

<!-- sentinel-artifact: v2 -->
# Project Brief — ALTA_PROV

## 0. Header

### 0.1 How to read this document

- Every statement is one of these. A fact carries a structured citation (document, section, id and what it supports) of the source that says it.
- `⏳` PENDING (gap): the client owes this data; it blocks.
- `⏳` PENDING DOMAIN (gap): domain context owes it; it can be deferred.
- `N/A — reason. If condition, it opens.`: it does not apply to this project, and says what would open it.
- `(inferred)`: an inference, marked in the same sentence.

### 0.2 Status, validity and sources

#### Status, validity and sources

- Profile: UI
- Genesis: greenfield
- Validation direction: to-build

Sources:

- `F-01` `input/request_alta_en.md` (current)
- `F-02` `input/answers_alta_en.md` (current)
- `F-03` `input/sync_note_board_en.md` (current)
- `F-04` `input/sync_answer_acceptance_en.md` (current)

Certainty by section:

| Section | Facts | ⏳ client | ⏳ domain | N/A |
|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 |
| 1 | 2 | 2 | 1 | 0 |
| 2 | 1 | 2 | 4 | 0 |
| 3 | 1 | 2 | 3 | 1 |
| 4 | 0 | 8 | 2 | 0 |
| 5 | 0 | 0 | 44 | 6 |
| 6 | 2 | 0 | 0 | 0 |
| 7 | 0 | 0 | 1 | 0 |
| 8 | 0 | 0 | 0 | 0 |
| 9 | 1 | 0 | 1 | 0 |
| A | 0 | 1 | 0 | 0 |

⚠ Low reliability: 71 of 78 applicable places are still pending.

#### Ready to build

Ready to build: no. 15 pending marks block (§7).

## 1. Overview

### 1.1 Identity and Value

- Objective: reduce the supplier registration time from five days to one in the first quarter. [[sources § Source log - ALTA_PROV # F-01 — supports: Identity and Value]]

### 1.2 The Core Pain

⏳ PENDING (GAP-BRIEF-S1)

### 1.3 Success Metrics / Scope

⏳ PENDING (GAP-BRIEF-S1)

### 1.4 Starting Point and End Point

⏳ PENDING DOMAIN (GAP-BRIEF-S1)

### 1.5 Release Acceptance Criteria

- When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. (`GAP-ACCEPTANCE`) [[sources § Source log - ALTA_PROV # F-02 — supports: Release Acceptance Criteria (GAP-ACCEPTANCE)]]

[TRUNCATED IN GENERATED ARTIFACT - retrieve focused source context if needed]

## Backlog-Relevant Contract

| Contract Item | Rule |
| --- | --- |
| Source hierarchy | Workspace files win over memory. PRD/specs summarize, they do not replace source evidence. |
| Traceability | Every epic/story/AC must cite `REQ-001`, `PRD-001`, `SPEC-001`, and at least one FR/JTBD/rule where applicable. When confirmed EARS rows exist, cite the relevant `REQ-EARS-*` IDs too. |
| Missing evidence | Keep `[PENDING INPUT]` or create/follow a `GAP-*`; do not invent. |
| Story size | `Small` means the smallest independently meaningful, testable, useful slice. Do not split into micro-stories that no longer produce value or reduce a named risk. |
| Cross-cutting enablers | Enablers may live in a separate epic only when they are implementation work built in advance to support confirmed functionality across stories, epics, FRs, or implementation surfaces. They must reduce concrete risk/dependency and have objective acceptance evidence. |
| Preconditions | Generic access, environment availability, broad infrastructure readiness, or vague setup are preconditions/external tasks unless tied to confirmed project functionality and implementation evidence. |
| Privacy | Do not include sensitive client data, credentials, URLs, account IDs, or raw payloads in backlog artifacts. |

## Spec Units

| Unit ID | Execution Slice | EARS Trace | File |
| --- | --- | --- | --- |
| `SPEC-U-001` | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | `REQ-EARS-001` | `03_specs/units/SPEC-U-001.md` |
| `SPEC-U-002` | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | `REQ-EARS-002` | `03_specs/units/SPEC-U-002.md` |

## Confirmed EARS Requirements

These rows are parsed from `02_requirements/requirements.md` and remain source-of-truth there. Specs and backlog cite their `REQ-EARS-*` IDs so testable statements survive downstream handoff.

| ID | EARS Pattern | Testable Statement | Source |
| --- | --- | --- | --- |
| `REQ-EARS-001` | event | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | GAP-ACCEPTANCE` / `EVT-001 |
| `REQ-EARS-002` | event | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | GAP-ACCEPTANCE` / `EVT-004 |

## Progressive Disclosure Context Map

| PRD / Specs Need | Lenses | Trace | Context Pack |
| --- | --- | --- | --- |
| strategic_foundation | business, product | REQ-001, REQ-002 | `08_context_packs/specs_generation.json` |
| personas | business, product, design | REQ-001, REQ-002 | `08_context_packs/specs_generation.json` |
| functional_requirements | product, quality | REQ-001, REQ-002 | `08_context_packs/specs_generation.json` |
| nfr_kpi | technical, quality, compliance, business | REQ-001, REQ-002 | `08_context_packs/specs_generation.json` |
| jtbd_traceability | business, product | REQ-001, REQ-002 | `08_context_packs/specs_generation.json` |
| execution_plan | delivery, technical | REQ-001, REQ-002 | `08_context_packs/specs_generation.json` |
| governance | compliance, delivery | REQ-001, REQ-002 | `08_context_packs/specs_generation.json` |
| backlog_handoff | product, quality, delivery | REQ-001, REQ-002 | `08_context_packs/specs_generation.json` |

## Retrieval Plan For Backlog Agents

| Need | Suggested `/retrieve` Query | Filters | Use In Backlog |
| --- | --- | --- | --- |
| Epic value and MVP | `business outcome scope mvp kpi users` | `--workflow backlog --domain business --summary-only` | Epic outcome and priority |
| FR and AC slicing | `functional requirements acceptance criteria given when then business rules` | `--workflow backlog --domain product` | Story boundaries and ACs |
| Technical dependencies | `architecture integrations dependencies data ownership contracts failure behavior` | `--workflow backlog --domain technical` | Backend/technical stories and blockers |
| UX stories | `journey screens states validations copy accessibility unchanged behavior` | `--workflow backlog --domain design` | Frontend stories and UX acceptance |
| Quality coverage | `acceptance testability edge cases regression test data evidence` | `--workflow backlog --domain quality` | ACs, TC seeds, readiness audit |
| Open gaps | `pending input prd gaps dependencies roadmap nfr kpi` | `--workflow backlog --artifact-type gap_report` | Blockers, spikes, follow-up stories |
| Enabler boundary | `SAD architecture as-is to-be frontend backend prototype auth data integration audit observability enabler precondition` | `--workflow backlog --summary-only` | Decide whether a cross-cutting enabler epic is valid |

## Backlog Seeds

Backlog seeds are derived from evidence-backed spec units. If no unit exists, backlog agents must work from pending inputs and focused retrieval rather than fixed placeholder stories.

| Source Unit | Candidate Item | Type | Trace |
| --- | --- | --- | --- |
| `SPEC-U-001` | Slice the behavior described by this unit into the smallest meaningful value story. | User Story Candidate | `REQ-EARS-001` |
| `SPEC-U-002` | Slice the behavior described by this unit into the smallest meaningful value story. | User Story Candidate | `REQ-EARS-002` |

## Decision And Assumption Trail

| Source | Type | Statement | Risk If Wrong |
| --- | --- | --- | --- |
| Sentinel invariant | Rule | Any detail not present in seeds, source input, spec units, or domain context remains pending confirmation. | Downstream backlog may require rework after `/sync`. |
| PRD readiness | Rule | PRD-generated FR/JTBD/NFR structure must be checked against evidence before slicing. | Stories may need refinement if PRD readiness gaps remain. |

## Traceability

- Parent requirement: `REQ-001`
- EARS requirements: `REQ-EARS-001`, `REQ-EARS-002`
- Parent PRD: `PRD-001`
- Spec units: `SPEC-U-001`, `SPEC-U-002`
- Mature brief: `02_requirements/project-brief.md` when present
- Context pack: `08_context_packs/specs_generation.json`
- Downstream artifacts: epics, user stories, acceptance criteria, tests, and traceability matrix.
