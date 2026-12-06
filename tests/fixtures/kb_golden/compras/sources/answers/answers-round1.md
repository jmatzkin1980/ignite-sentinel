# Answers round 1 (Head of Purchasing, 2026-11-21)

### GAP-OBJECTIVE
- Answer: Reduce the supplier registration time from five working days to one working day by the end of Q1 2027, measured on the monthly Purchasing report.
- Owner / source: Head of Purchasing
- Evidence or reference: request_prov.md, section Objective
- Decision status: confirmed

### GAP-USERS
- Answer: Purchasing analysts enter registrations; the Head of Purchasing approves registrations above the approval threshold; Treasury officers validate the bank account before the first payment.
- Owner / source: Head of Purchasing
- Evidence or reference: request_prov.md, section Users
- Decision status: confirmed

### GAP-ACCEPTANCE
- Answer: When an analyst submits a supplier registration whose estimated annual amount is above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing.
- Owner / source: Head of Purchasing
- Evidence or reference: workshop minutes 2026-11-10
- Decision status: confirmed

### GAP-CTR-2DBC01
- Answer: The approval threshold is 80,000 USD; the client reply of 2026-11-20 replaced the 50,000 of the workshop minutes after Finance review.
- Owner / source: Head of Purchasing (L. Ortega)
- Evidence or reference: client reply 2026-11-20
- Decision status: confirmed

### GAP-DESIGN-FLOW
- Answer: Happy path: the analyst fills the registration form, validates the tax id, submits; below the threshold the registration goes to Treasury bank validation; above it goes to the approvals queue. Unhappy path: duplicate tax id shows the existing supplier; invalid check digit blocks submission; bank account mismatch blocks submission; a rejection shows the reason on the status page and allows one resubmission.
- Owner / source: Purchasing analyst (R. Diaz)
- Evidence or reference: prototype-supplier-onboarding.html
- Decision status: confirmed

### GAP-QUALITY
- Answer: To be confirmed by the QA lead next week.
- Owner / source: QA lead
- Evidence or reference:
- Decision status: pending
