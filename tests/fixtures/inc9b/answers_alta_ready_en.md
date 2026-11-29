### GAP-BUSINESS-RULES
- Answer: A registration above 5,000 euros of expected yearly purchases needs the approval of the Head of Purchasing. Registrations below the threshold are approved by the analyst. A supplier without a tax number is rejected.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-DESIGN-FLOW
- Answer: The analyst opens the registration form, fills in the supplier data, attaches the tax certificate and submits. The form shows a confirmation with the registration number. The Head of Purchasing opens the approvals queue, reviews each registration and approves or rejects it.
- Owner / source: Product Owner
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-DESIGN-PROTOTYPE-INPUT
- Answer: Design validates the registration form and the approvals queue with two analysts and the Head of Purchasing before the build starts.
- Owner / source: Product Owner
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-QUALITY-HANDOFF
- Answer: The critical flows are submit below the threshold, submit above the threshold and reject a registration without a tax number. The test data is ten synthetic suppliers. The evidence is the test case results kept with each story.
- Owner / source: Product Owner
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-PRD-GLOSSARY-GOVERNANCE
- Answer: Registration means a request to add a supplier. Approval queue means the list of registrations waiting for the Head of Purchasing. Threshold means the expected yearly purchase amount above which approval is needed.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-BRIEF-S1
- Answer: 1.2: Purchasing analysts register suppliers in a spreadsheet and the Head of Purchasing approves by e-mail, so nobody can tell who approved what. 1.3: A registration takes less than ten minutes and every approval leaves a record. The first release covers the form and the approvals queue only. 1.4: Today a registration starts as a spreadsheet row. It ends as an approved supplier record in the approvals queue.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-BRIEF-S2
- Answer: 2.3: An analyst registers a new supplier and, when the amount is above the threshold, the Head of Purchasing approves it. 2.4: Purchasing needs a record of each approval for the yearly audit. 2.5: Registrations follow the calendar of Purchasing: working days, with the yearly audit in March.
- Owner / source: Head of Purchasing
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-BRIEF-S3
- Answer: 3.1: Registrations are done in a spreadsheet and approved by e-mail. 3.3: Analyst → Form: submit registration. Form → Approvals queue: send registration above the threshold. Approvals queue → Head of Purchasing: ask for a decision. 3.4: Submitted → Pending approval: amount above the threshold. Submitted → Approved: amount below the threshold. Pending approval → Approved: approved by the Head of Purchasing. Pending approval → Rejected: rejected by the Head of Purchasing. 3.5: Submitted moves to Pending approval when the amount is above the threshold, and to Approved when it is not. Pending approval moves to Approved or Rejected by the Head of Purchasing.
- Owner / source: Product Owner
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed

### GAP-BRIEF-S4
- Answer: 4.2: The form has one page, with the tax certificate attached at the end. 4.4: The form can be used with a keyboard only and with a screen reader. 4.5: A one-page guide for the analysts, delivered with the first release.
- Owner / source: Tech Lead
- Evidence or reference: Synthetic Purchasing workshop
- Decision status: confirmed
