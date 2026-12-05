---
id: SPEC-U-004
status: evidence-backed
change: CHG-002
delta: ADDED
surfaces:
  - Approval delegation
trace_ids:
  - CHG-002
  - REQ-EARS-005
ears:
  - REQ-EARS-005
sources:
  - 02_requirements/CHG-002/requirements.md#normalized-requirements-ears
  - 02_requirements/CHG-002/project-brief.md
---

# SPEC-U-004 - REQ-EARS-005

## Evidence Basis

| Source | Anchor |
| --- | --- |
| `02_requirements/CHG-002/requirements.md#normalized-requirements-ears` | Pointer |
| `02_requirements/CHG-002/project-brief.md` | Pointer |

## Normalized Requirement

| EARS ID | Statement |
| --- | --- |
| `REQ-EARS-005` | When the Head of Purchasing names a delegate, the system shall let the delegate approve registrations in her place. |

## Execution Pointer

- Project: `ALTA_PROV`
- Pattern: `event`
- Source answer: `GAP-ACCEPTANCE` / `CHG-002`
- Use this unit as the bounded execution context for backlog slicing. Retrieve domain context only for the surfaces, risks, and validation evidence needed by this statement.
- Missing implementation detail remains a `GAP-*` or `[PENDING DOMAIN CONTEXT]`; do not infer contracts, screens, data ownership, or rollout from this unit alone.
