# Proposals for CHG-001: how each element of the request is treated

### SEC-objective
- Treatment: section
- Lines: 4-4
- Quote: "Supplier registration in Purchasing should stop depending on paper signatures"
- Section: objective

### SEC-users
- Treatment: section
- Lines: 7-9
- Quote: "Purchasing head: approves or rejects high-amount registrations"
- Section: users

### SEC-current-situation-and-future-state
- Treatment: section
- Lines: 12-12
- Quote: "Future state: the approval is recorded in the system with user and date."
- Section: process

### SEC-process
- Treatment: section
- Lines: 15-18
- Quote: "If the amount is above the threshold, the registration goes to the inbox of the Purchasing head."
- Section: process

### Story 1
- Treatment: requirement
- Lines: 21-21
- Quote: "I want to send a registration for approval so that I do not print the summary."
- Statement: When an analyst submits a supplier registration above the approval threshold, the system shall send it to the Purchasing head for approval.
  - Delta: ADDED
  - Surface: Approval by amount

### Story 2
- Treatment: requirement
- Lines: 22-22
- Quote: "I want to see pending registrations in an inbox so that I can approve or reject them."
- Statement: When the Purchasing head opens the approval inbox, the system shall list the registrations pending approval.
  - Delta: ADDED
  - Surface: Approval inbox

### Story 3
- Treatment: requirement
- Lines: 24-25
- Quote: "I want to see who approved each registration and when, so that I can review the controls."
- Statement: When an internal auditor opens an approved registration, the system shall show who approved it and when.
  - Delta: ADDED
  - Surface: Approval history

### BR-01
- Treatment: requirement
- Lines: 30-30
- Quote: "The supplier tax ID must be unique; a duplicate is rejected naming the existing supplier."
- Statement: The system shall reject a duplicate supplier tax ID, naming the existing supplier.
  - Delta: UNCHANGED
  - Surface: Tax ID check

### BR-02
- Treatment: requirement
- Lines: 31-31
- Quote: "A registration with an estimated yearly amount above 5,000,000 requires approval by the Purchasing head."
- Statement: When the estimated yearly amount of a registration is above 1,000,000, the system shall require approval by the Purchasing head.
  - Delta: ADDED
  - Surface: Approval by amount

### BR-03
- Treatment: requirement
- Lines: 32-32
- Quote: "A rejected registration is not deleted: it stays in the Rejected state with its reason."
- Statement: When the Purchasing head rejects a registration, the system shall keep it in the Rejected state with its reason.
  - Delta: ADDED
  - Surface: Suppliers table

### BR-04
- Treatment: requirement
- Lines: 33-33
- Quote: "The Purchasing head cannot approve a registration she entered herself."
- Statement: The system shall not allow the Purchasing head to approve a registration she entered herself.
  - Delta: ADDED
  - Surface: Approval by amount

### BR-05
- Treatment: requirement
- Lines: 34-34
- Quote: "A registration pending approval for more than 5 business days is reported to Purchasing management."
- Statement: When a registration has been pending approval for more than 5 business days, the system shall report it to Purchasing management.
  - Delta: ADDED
  - Surface: Approval by amount

### BR-06
- Treatment: discard
- Lines: 35-35
- Quote: "Foreign suppliers are out of this change."
- Reason: Foreign suppliers are out of this change.

### AC-01
- Treatment: section
- Lines: 38-38
- Quote: "Given a tax ID already registered, when the analyst submits the registration"
- Section: acceptance

### AC-02
- Treatment: section
- Lines: 39-39
- Quote: "Given a registration above the threshold, when the analyst submits it"
- Section: acceptance

### AC-03
- Treatment: section
- Lines: 40-40
- Quote: "Given a pending registration, when the head approves it"
- Section: acceptance

### AC-04
- Treatment: section
- Lines: 41-41
- Quote: "Given a rejected registration, when the analyst opens it"
- Section: acceptance

### AC-05
- Treatment: section
- Lines: 42-42
- Quote: "Given a registration entered by the head, when she tries to approve it"
- Section: acceptance

### Decision 1
- Treatment: section
- Lines: 45-45
- Quote: "The approval threshold is set by a parameter and starts at 5,000,000."
- Section: rules

### Decision 2
- Treatment: section
- Lines: 46-46
- Quote: "The notice to management goes by internal email, not through the messaging system."
- Section: rules

### Decision 3
- Treatment: section
- Lines: 47-47
- Quote: "When no other manager is available, the Purchasing head can approve the registrations she entered herself."
- Section: rules

### SEC-preserved
- Treatment: requirement
- Lines: 50-50
- Quote: "A supplier registration with an amount at or below the threshold is still enabled at once, as today."
- Statement: When a supplier registration has an amount at or below the approval threshold, the system shall enable the supplier at once, as today.
  - Delta: UNCHANGED
  - Surface: Low-amount registration

### SEC-out-of-scope
- Treatment: discard
- Lines: 53-53
- Quote: "Migrating the historical paper registrations."
- Reason: Migrating the historical paper registrations is out of this change.
