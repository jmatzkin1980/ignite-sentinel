# As-is technical survey: Purchasing systems (synthetic)

Prepared by the Tech Lead, 2026-11-13.

## Current system

The ERP purchasing module stores suppliers in the database schema PURCH. There is no approval workflow; approvals are e-mails.

## Tables

### Table PURCH.SUPPLIER
- SUPPLIER_ID (NUMBER, PK)
- TAX_ID (VARCHAR2(11), unique)
- LEGAL_NAME (VARCHAR2(120))
- STATUS (VARCHAR2(20): ACTIVE, INACTIVE)
- CREATED_AT (DATE)
- DEACTIVATED_AT (DATE, nullable)

### Table PURCH.SUPPLIER_BANK_ACCOUNT
- SUPPLIER_ID (NUMBER, FK to SUPPLIER)
- CBU (VARCHAR2(22))
- VALIDATED_BY_TREASURY (CHAR(1): Y/N)
- VALIDATED_AT (DATE)

### Table PURCH.APPROVAL_REQUEST (does not exist yet; proposed)
- REQUEST_ID, SUPPLIER_ID, AMOUNT_USD, STATUS, DECIDED_BY, REASON, DECIDED_AT

## Integrations

- Internal tax registry service (REST, read-only), used today by Accounting.
- Treasury payment system reads PURCH.SUPPLIER_BANK_ACCOUNT nightly.
