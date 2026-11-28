# Supplier registration with approval by amount (team brief, written before Sentinel)

Synthetic Purchasing material for the scenario "a project that already started".

## Objective
Registration and approval of suppliers happen inside the system, with no paper signatures, and the analyst sees the status of each registration without asking.

## Users
- Purchasing analyst: loads the supplier registration.
- Head of Purchasing: approves, rejects or sends back the high-amount registrations.
- Internal auditor: reads the history of each registration.

## Business rules
- RN-01. The tax id is checked against the register when the analyst leaves the field.
- RN-02. A registration with an estimated annual amount above 5,000,000 goes to the approval queue of the Head of Purchasing.
- RN-03. A registration below the threshold is enabled directly; the Head of Purchasing does not take part.
- RN-04. A rejection needs a reason of at least 20 characters.

## Acceptance criteria
- CA-01. When the analyst leaves the tax id field, the system shall check it against the register.
- CA-02. When the estimated annual amount is above the threshold, the system shall send the registration to the approval queue.
- CA-03. When the Head of Purchasing rejects a registration, the system shall require a reason of at least 20 characters.

## Decisions
- Decision 1. The first release covers the analyst and the Head of Purchasing; the auditor's history comes later.
