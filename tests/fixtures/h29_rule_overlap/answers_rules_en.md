### GAP-BUSINESS-RULES
- Answer: If the tax id fails the check-digit validation, then the system shall block the registration and show "The tax id check digit is not valid.". When an analyst enters a tax id that is already registered, the system shall reject the registration and show the existing supplier's legal name and status. When the estimated annual purchase amount of a registration is above the approval threshold, the system shall send the registration to the approvals queue of the Head of Purchasing. If the bank account holder tax id differs from the supplier tax id, then the system shall block the registration and show "The bank account does not belong to the supplier tax id.".
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed
