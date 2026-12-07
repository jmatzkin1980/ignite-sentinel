### BR-01
- Treatment: requirement
- Lines: 22-22
- Quote: "The supplier tax id (11 digits) is mandatory and must pass the check-digit validation."
- Statement: If the supplier tax id is missing or fails the check-digit validation, then the system shall refuse the registration.

### BR-02
- Treatment: requirement
- Lines: 23-23
- Quote: "A tax id that is already registered must be rejected and the existing supplier must be shown to the analyst."
- Statement: When an analyst enters a tax id that is already registered, the system shall reject the registration and show the existing supplier.

### BR-03
- Treatment: requirement
- Lines: 24-24
- Quote: "When the estimated annual purchase amount is above the approval threshold, the registration goes to the approvals queue of the Head of Purchasing."
- Statement: When the estimated annual purchase amount is above the approval threshold, the system shall send the registration to the approvals queue of the Head of Purchasing.

### BR-04
- Treatment: requirement
- Lines: 25-25
- Quote: "The bank account (22 digits) must belong to the supplier tax id; Treasury validates it before the first payment."
- Statement: If the bank account holder tax id differs from the supplier tax id, then the system shall block the first payment until Treasury validates the account.
