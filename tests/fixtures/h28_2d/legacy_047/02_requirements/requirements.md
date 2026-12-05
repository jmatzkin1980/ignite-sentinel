# Requirement Register - ALTA_PROV

## REQ-001 Primary Requirement

- Source: `RAW-001`
- Status: `draft`
- Domains: product, functional, quality

Purchasing needs a supplier registration form in the backoffice. The analyst enters the supplier's tax and bank details, and the system sends the registration for approval when the estimated purchase amount is above the threshold set by the Head of Purchasing.

## Normalized Requirements (EARS)

Testable statements normalized from confirmed functional answers (IMP-026). Specs and backlog cite these by `REQ-EARS-*`; prose answers stay as seeds/decisions/gaps.

| ID | Pattern | Statement | Source |
| --- | --- | --- | --- |
| REQ-EARS-001 | event | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing. | `GAP-ACCEPTANCE` / `EVT-001` |
| REQ-EARS-002 | event | When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Compliance reviewer. | `GAP-ACCEPTANCE` / `EVT-004` |
