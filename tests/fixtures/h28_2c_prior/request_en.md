# Request: approval of supplier registrations by amount (FICTIONAL SAMPLE)

## Objective
Supplier registrations in Purchasing stop depending on paper signatures: the head of Purchasing approves high-amount registrations in the system and the analyst sees the status without asking.

## Users
- Purchasing analyst: enters the supplier registration.
- Head of Purchasing: approves or rejects high-amount registrations.
- Internal auditor: reviews the approval history.

## Current situation and future state
Today the analyst prints the registration summary and takes it to be signed. In the future the approval is recorded in the system with user and date.

## Process
1. The analyst completes the tax, bank and contact data of the supplier.
2. The system computes the estimated yearly purchase amount.
3. If the amount is above the threshold, the registration goes to the queue of the head of Purchasing.
4. The head approves or rejects it with a reason and the analyst sees the result in the list.

## Business rules
| ID | Rule |
| --- | --- |
| BR-01 | The supplier tax id must be unique; a duplicate tax id is rejected naming the existing supplier. |
| BR-02 | A registration with an estimated yearly amount above 5,000,000 requires the approval of the head of Purchasing. |
| BR-04 | The head of Purchasing cannot approve a registration she entered herself. |

## Decisions
- PD-01: The approval threshold is a parameter and starts at 5,000,000.
- PD-03: When no other head is available, the head of Purchasing can approve the registrations she entered herself.

## Preserved
A registration at or below the threshold is still enabled at once. The tax id validation does not change.
