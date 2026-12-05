---
id: SPEC-U-001
status: evidence-backed
replaced_by: SPEC-U-002
trace_ids:
  - REQ-001
  - PRD-001
  - SPEC-001
  - REQ-EARS-001
ears:
  - REQ-EARS-001
sources:
  - 02_requirements/requirements.md#normalized-requirements-ears
  - 02_requirements/project-brief.md
  - 03_specs/prd.md#4-functional-requirements
---

# SPEC-U-001 - REQ-EARS-001

## Evidence Basis

| Source | Anchor |
| --- | --- |
| `02_requirements/requirements.md#normalized-requirements-ears` | Pointer |
| `02_requirements/project-brief.md` | Pointer |
| `03_specs/prd.md#4-functional-requirements` | Pointer |

## Normalized Requirement

| EARS ID | Statement |
| --- | --- |
| `REQ-EARS-001` | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. |

## Execution Pointer

- Project: `ALTA_PROV`
- Pattern: `event`
- Source answer: GAP-ACCEPTANCE` / `EVT-001
- Replaced by SPEC-U-002: a later answer to the same question changed this rule; do not build from this unit.
- Use this unit as the bounded execution context for backlog slicing. Retrieve domain context only for the surfaces, risks, and validation evidence needed by this statement.
- Missing implementation detail remains a `GAP-*` or `[PENDING DOMAIN CONTEXT]`; do not infer contracts, screens, data ownership, or rollout from this unit alone.
