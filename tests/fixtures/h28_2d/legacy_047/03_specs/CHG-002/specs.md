# Change specification CHG-002

## FUN-01 — Approval delegation (rule, new)

### Objective

> «When the Head of Purchasing names a delegate, the system shall let the delegate approve registrations in her place.» (GAP-ACCEPTANCE)

### As-is (what exists today)

_no data recorded_

### To-be (target behavior)

- SPEC-U-004 REQ-EARS-005 [ADDED] When the Head of Purchasing names a delegate, the system shall let the delegate approve registrations in her place.

### Interfaces touched

- rule — Approval delegation — to build (07_changes/00_client_responses/change_modify_scope_en.md#GAP-SCOPE)

### No regression

_no data recorded_

### Decisions affecting it

| GAP | Section | What was decided | Option | Decided by |
|---|---|---|---|---|
| GAP-ACCEPTANCE | 1.5 | When the Head of Purchasing names a delegate, the system shall let the delegate approve registrations in her place. | no option | Head of Purchasing |

### Assumptions and open items

_no data recorded_

### Order and dependencies

Goes first: it is a new surface.

## FUN-02 — Approvals queue (screen, adjacent)

### Objective

> «When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing or of her delegate.» (GAP-BUSINESS-RULES)

### As-is (what exists today)

_no data recorded_

### To-be (target behavior)

- SPEC-U-003 REQ-EARS-004 [MODIFIED] When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing or of her delegate.

### Interfaces touched

- screen — Approvals queue — existing (07_changes/00_client_responses/change_modify_scope_en.md#GAP-SCOPE)

### No regression

_no data recorded_

### Decisions affecting it

| GAP | Section | What was decided | Option | Decided by |
|---|---|---|---|---|
| GAP-BUSINESS-RULES | 2.2 | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals… | no option | Head of Purchasing |

### Assumptions and open items

_no data recorded_

### Order and dependencies

_no data recorded_

## Traceability

| Unit | REQ-EARS | Element | Citation | Surface | GAP |
| --- | --- | --- | --- | --- | --- |
| SPEC-U-004 | REQ-EARS-005 | GAP-ACCEPTANCE | `GAP-ACCEPTANCE` / `CHG-002` | Approval delegation | — |
| SPEC-U-003 | REQ-EARS-004 | GAP-BUSINESS-RULES | `GAP-BUSINESS-RULES` / `CHG-002` | Approvals queue | — |

## Preserved behavior

| REQ-EARS | Statement |
| --- | --- |
| `REQ-EARS-003` | When a registration is not above the approval threshold, the system shall enable the supplier at once. |

The stories of the change come from these units with /backlog --change.
