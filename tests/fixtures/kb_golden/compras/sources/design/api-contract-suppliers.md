# API contract: Supplier service v1 (design document)

Owner: Tech Lead (M. Vidal). Version 1.0, 2026-11-14.

## POST /api/v1/suppliers

Used by screen S1 (Registration form) when the analyst presses "Submit registration".

Request fields:
- taxId (string, 11 digits, required)
- legalName (string, max 120, required)
- address (string, max 200)
- contactEmail (string, e-mail, required)
- bankAccountCbu (string, 22 digits, required)
- estimatedAnnualAmount (decimal, USD, required)

Response fields (201):
- supplierId (string, e.g. SUP-000123)
- status (one of PENDING_APPROVAL, PENDING_BANK_VALIDATION, ACTIVE, REJECTED)
- approvalRequired (boolean)

Errors:
- 409 TAX_ID_ALREADY_REGISTERED with existingSupplierId, existingLegalName, existingStatus
- 422 INVALID_TAX_ID_CHECK_DIGIT
- 422 BANK_ACCOUNT_TAX_ID_MISMATCH

## GET /api/v1/tax-registry/{taxId}

Used by screen S1 when the analyst presses "Validate tax id". Calls the internal tax registry service.

Response fields: taxId, legalName, taxCondition (one of RI, MONOTRIBUTO, EXENTO), active (boolean).

## POST /api/v1/approvals/{supplierId}/decision

Used by screen S2 (Approvals queue).

Request fields: decision (APPROVE or REJECT), reason (string, required when REJECT), decidedBy (user id).
Response fields: supplierId, status, decidedAt.
