# Request: approval of supplier registrations by amount (FICTIONAL SAMPLE)

## Objective
Supplier registration in Purchasing should stop depending on paper signatures: the Purchasing head approves high-amount registrations inside the system, and the analyst sees the status without asking.

## Users
- Purchasing analyst: enters the supplier registration.
- Purchasing head: approves or rejects high-amount registrations.
- Internal auditor: looks up the approval history.

## Current situation and future state
Current process: the analyst prints the registration summary and takes it to be signed. Future state: the approval is recorded in the system with user and date.

## 3.2 To-Be process
1. The analyst fills in the supplier's tax, bank and contact data.
2. The system calculates the estimated yearly purchase amount.
3. If the amount is above the threshold, the registration goes to the inbox of the Purchasing head.
4. The head approves or rejects with a reason, and the analyst sees the result in the list.

## Stories
- Story 1: As a Purchasing analyst I want to send a registration for approval so that I do not print the summary.
- Story 2: As the Purchasing head I want to see pending registrations in an inbox so that I can approve or reject them.

### Story 3 Look up the history
As an internal auditor I want to see who approved each registration and when, so that I can review the controls.

## 2.2 Critical business rules
| ID | Rule |
| --- | --- |
| BR-01 | The supplier tax ID must be unique; a duplicate is rejected naming the existing supplier. |
| BR-02 | A registration with an estimated yearly amount above 3,000,000 requires approval by the Purchasing head. |
| BR-03 | A rejected registration is not deleted: it stays in the Rejected state with its reason. |
| BR-04 | The Purchasing head cannot approve a registration she entered herself. |
| BR-05 | A registration pending approval for more than 5 business days is reported to Purchasing management. |
| BR-06 | Foreign suppliers are out of this change. |

## 1.5 Release acceptance criteria
- AC-01: Given a tax ID already registered, when the analyst submits the registration, then the system rejects it and names the existing supplier.
- AC-02: Given a registration above the threshold, when the analyst submits it, then it is Pending approval and does not enable purchase orders.
- AC-03: Given a pending registration, when the head approves it, then the supplier is enabled and the user and date are recorded.
- AC-04: Given a rejected registration, when the analyst opens it, then they see the reason for the rejection.
- AC-05: Given a registration entered by the head, when she tries to approve it, then the system does not allow it.

## Decisions
- Decision 1: The approval threshold is set by a parameter and starts at 3,000,000.
- Decision 2: The notice to management goes by internal email, not through the messaging system.
- Decision 3: When no other manager is available, the Purchasing head can approve the registrations she entered herself.

## Preserved
A supplier registration with an amount at or below the threshold is still enabled at once, as today. The existing tax ID check does not change.

## Out of scope
Migrating the historical paper registrations.
