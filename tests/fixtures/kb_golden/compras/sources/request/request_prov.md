# Request: supplier onboarding portal for Compras (Purchasing)

Requested by: Head of Purchasing (synthetic company "Demo Industrial").
Date: 2026-11-02.

## Context

Today Purchasing registers new suppliers by e-mail and a shared spreadsheet. A registration takes five working days on average and Treasury often rejects suppliers because the bank account does not belong to the supplier's tax id.

## Objective

Reduce the supplier registration time from five working days to one working day by the end of Q1 2027, measured on the monthly Purchasing report.

## Users

- Purchasing analyst: enters the registration.
- Head of Purchasing: approves registrations above the approval threshold.
- Treasury officer: validates the bank account before the first payment.

## Business rules

- BR-01: The supplier tax id (CUIT, 11 digits) is mandatory and must pass the check-digit validation.
- BR-02: A tax id that is already registered must be rejected and the existing supplier must be shown to the analyst.
- BR-03: When the estimated annual purchase amount is above the approval threshold, the registration goes to the approvals queue of the Head of Purchasing.
- BR-04: The bank account (CBU, 22 digits) must belong to the supplier tax id; Treasury validates it before the first payment.
- BR-05: A rejected registration must keep the rejection reason and can be resubmitted once.
- BR-06: Supplier records must be kept for ten years after the supplier is deactivated.

## Screens

1. Registration form: tax id, legal name, address, contact e-mail, bank account, estimated annual amount.
2. Approvals queue for the Head of Purchasing: approve or reject with a reason.
3. Supplier status page for the analyst.

## In scope / out of scope

In scope: registration form, tax id validation, approvals queue, bank account validation request to Treasury.
Out of scope: editing or deleting suppliers, supplier self-service portal.
