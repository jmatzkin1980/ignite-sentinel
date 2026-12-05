# Workshop answers v1 (business rules), 2026-11-22

### GAP-BUSINESS-RULES
- Answer: If the tax id fails the check-digit validation, then the system shall block the registration and show "The tax id check digit is not valid.". When an analyst enters a tax id that is already registered, the system shall reject the registration and show the existing supplier's legal name and status. If the bank account holder tax id differs from the supplier tax id, then the system shall block the registration and show "The bank account does not belong to the supplier tax id.".
- Owner / source: Head of Purchasing (L. Ortega) and Treasury Lead (P. Sosa)
- Evidence or reference: workshop 2026-11-22
- Decision status: confirmed

### GAP-DESIGN-STATES
- Answer: When a registration waits more than 3 working days in the approvals queue, the system shall send an e-mail reminder to the Head of Purchasing.
- Owner / source: Head of Purchasing (L. Ortega)
- Evidence or reference: Slack thread 2026-11-12
- Decision status: confirmed
