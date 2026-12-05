<!-- sentinel-artifact: v2 -->

# Change brief CHG-002 — Request: delegate the approval when the head of Purchasing is away (FICTIONAL SAMPLE)

Project: ALTA_PROV

## 1. Context and baseline

- Change note: Request: delegate the approval when the head of Purchasing is away (FICTIONAL SAMPLE) (`00_raw/09_request/change_modify_request_en.md`)

## 2. Problem and outcome

- Let a delegate of the Purchasing head approve registrations while she is away, so that they do not wait. (GAP-OBJECTIVE)
- The Purchasing head, who names her delegate; the delegate, who approves in her place; and the Purchasing analysts, who see who handles each registration. (GAP-USERS)

## 3. Border

**New**
- regla — Approval delegation (07_changes/00_client_responses/change_modify_scope_en.md#GAP-SCOPE)
**Adjacent**
- pantalla — Approvals queue (07_changes/00_client_responses/change_modify_scope_en.md#GAP-SCOPE)
**Scope (client answer)**
- The approvals queue and the delegation of the approval. (GAP-SCOPE)

## 4. Process as-is → to-be

- When a registration is not above the approval threshold, the system shall enable the supplier at once. (GAP-PRODUCT-ASIS-TOBE)

## 5. By lens

### Business
- ⏳ PENDING DOMAIN (GAP-BUSINESS-RULE-WEAK-WORD-SMELL)

### Product
- ⏳ PENDING DOMAIN (GAP-BACKLOG-SLICING-READINESS)

### Design
- ⏳ PENDING DOMAIN (GAP-DESIGN-FLOW)
- ⏳ PENDING DOMAIN (GAP-DESIGN-STATES)

### Technical
- ⏳ PENDING DOMAIN (GAP-TECH-DATA-SOURCE)
- ⏳ PENDING DOMAIN (GAP-TECH-NFR)
- ⏳ PENDING DOMAIN (GAP-TECH-DEEP-DIVE-INPUT)

### Quality
- ⏳ PENDING DOMAIN (GAP-QUALITY)
- ⏳ PENDING DOMAIN (GAP-QUALITY-WEAK-WORD-SMELL)

### Compliance
- ⏳ PENDING DOMAIN (GAP-GOVERNANCE-CONSTRAINTS)
- ⏳ PENDING DOMAIN (GAP-PRD-GLOSSARY-GOVERNANCE)

### Delivery
- ⏳ PENDING DOMAIN (GAP-DELIVERY-READINESS)
- ⏳ PENDING DOMAIN (GAP-PRD-ROLLOUT-ENVIRONMENTS)

## 6. Preserved behavior

- regla — Approval threshold (07_changes/00_client_responses/change_modify_scope_en.md#GAP-SCOPE)

## 7. Rules and acceptance

- When an analyst submits a supplier registration above the approval threshold, the system shall send it to the approvals queue of the Head of Purchasing or of her delegate. (GAP-BUSINESS-RULES)
- When the Head of Purchasing names a delegate, the system shall let the delegate approve registrations in her place. (GAP-ACCEPTANCE)
- ⏳ PENDING DOMAIN (GAP-QUALITY-HANDOFF)

## 8. Blast radius and impact

- pantalla — Approvals queue (07_changes/00_client_responses/change_modify_scope_en.md#GAP-SCOPE)
- ⏳ PENDING DOMAIN (GAP-FRONTEND-SURFACE)

## 9. Open items

| Gap | Lens | Severity | Blocks |
|---|---|---|---|
| GAP-BUSINESS-RULE-WEAK-WORD-SMELL | business | low | no |
| GAP-BACKLOG-SLICING-READINESS | product | medium | no |
| GAP-QUALITY | quality | medium | no |
| GAP-QUALITY-HANDOFF | quality | medium | no |
| GAP-QUALITY-WEAK-WORD-SMELL | quality | low | no |
| GAP-TECH-DATA-SOURCE | technical | medium | no |
| GAP-TECH-NFR | technical | medium | no |
| GAP-FRONTEND-SURFACE | technical | medium | no |
| GAP-TECH-DEEP-DIVE-INPUT | technical | medium | no |
| GAP-GOVERNANCE-CONSTRAINTS | compliance | medium | no |
| GAP-PRD-GLOSSARY-GOVERNANCE | compliance | medium | no |
| GAP-DELIVERY-READINESS | delivery | medium | no |
| GAP-PRD-ROLLOUT-ENVIRONMENTS | delivery | medium | no |
| GAP-DESIGN-FLOW | design | medium | no |
| GAP-DESIGN-STATES | design | medium | no |
