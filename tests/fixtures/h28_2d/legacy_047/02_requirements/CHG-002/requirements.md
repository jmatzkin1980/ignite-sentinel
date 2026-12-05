# Change requirements CHG-002

## Normalized Requirements (EARS)

| ID | Pattern | Delta | Statement | Source | Afecta | Superficie |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-EARS-003 | event | UNCHANGED | When a registration is not above the approval threshold, the system shall enable the supplier at once. | `GAP-PRODUCT-ASIS-TOBE` / `CHG-002` | - | Approval threshold |
| REQ-EARS-004 | event | MODIFIED | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing or of her delegate. | `GAP-BUSINESS-RULES` / `CHG-002` | US-001 | Approvals queue |
| REQ-EARS-005 | event | ADDED | When the Head of Purchasing names a delegate, the system shall let the delegate approve registrations in her place. | `GAP-ACCEPTANCE` / `CHG-002` | - | Approval delegation |
