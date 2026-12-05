---
id: SPEC-U-003
status: evidence-backed
change: CHG-002
delta: MODIFIED
surfaces:
  - Approvals queue
trace_ids:
  - CHG-002
  - REQ-EARS-004
ears:
  - REQ-EARS-004
sources:
  - 02_requirements/CHG-002/requirements.md#normalized-requirements-ears
  - 02_requirements/CHG-002/project-brief.md
---

# SPEC-U-003 - REQ-EARS-004

## Evidence Basis

| Source | Anchor |
| --- | --- |
| `02_requirements/CHG-002/requirements.md#normalized-requirements-ears` | Pointer |
| `02_requirements/CHG-002/project-brief.md` | Pointer |

## Normalized Requirement

| EARS ID | Statement |
| --- | --- |
| `REQ-EARS-004` | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing or of her delegate. |

## Execution Pointer

- Project: `ALTA_PROV`
- Pattern: `event`
- Source answer: `GAP-BUSINESS-RULES` / `CHG-002`
- Use this unit as the bounded execution context for backlog slicing. Retrieve domain context only for the surfaces, risks, and validation evidence needed by this statement.
- Missing implementation detail remains a `GAP-*` or `[PENDING DOMAIN CONTEXT]`; do not infer contracts, screens, data ownership, or rollout from this unit alone.
