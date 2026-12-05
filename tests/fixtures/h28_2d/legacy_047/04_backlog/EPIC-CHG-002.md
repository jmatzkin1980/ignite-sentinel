---
id: EPIC-CHG-002
project: ALTA_PROV
change: CHG-002
status: draft
trace:
  - CHG-002
  - SPEC-U-004
  - SPEC-U-003
context_pack: 08_context_packs/CHG-002/backlog_generation.json
---

# EPIC-CHG-002 - Request: delegate the approval when the head of Purchasing is away (FICTIONAL SAMPLE)

Deliver the change CHG-002 on the existing system in vertical slices by functionality (Ignite slicing model), with the preserved behavior as pass-to-pass criteria.

## Stories

| Story | Delta | Functionality | Units | Title |
| --- | --- | --- | --- | --- |
| `US-003` | ADDED | `FUN-01` | `SPEC-U-004` | Approval delegation: the Head of Purchasing names a delegate, the system shall let the delegate… |
| `US-004` | MODIFIED | `FUN-02` | `SPEC-U-003` | Approvals queue: an analyst submits a supplier registration above the approval threshold, the… |

## Preserved behavior

- `REQ-EARS-003`: When a registration is not above the approval threshold, the system shall enable the supplier at once.

Slice plan: `04_backlog/CHG-002/SLICE-PLAN.md`

## Agent Backlog Refinements

_Origin: agent. Validated by `/refine-backlog` against local source-of-truth citations. These are governed proposals for BA review; they do not replace the slicing model or rewrite scope automatically._

| ID | Kind | Target | Source Units | Recommendation | Citations |
| --- | --- | --- | --- | --- | --- |
| `BREF-001` | missing-story | N/A | SPEC-U-004 | Add a story for the delegate approving while the Purchasing head is away. | `the system shall let the delegate approve registrations in her place` |

Scope: `epic`.
