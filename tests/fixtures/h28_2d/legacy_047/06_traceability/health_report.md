# Health Report - ALTA_PROV

- Verdict: `DIRTY`

## Findings

- Backlog contains Stale stories after source changes: US-002.
- Semantic change may invalidate downstream trace links for EVT-006; BA review required before implementation handoff. Targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, SPEC-U-002. Review the targets, then run /brief, then /specs, then /backlog; or, if nothing downstream has to change, record the review with /trace ALTA_PROV --reviewed EVT-006.

## Warnings

- Domain context changed after backlog generation; run /reindex and retrieve focused context before implementation handoff. Regenerate backlog only if the change materially affects story scope, sequencing, acceptance, or execution contracts. Changed domains: Delivery, Product.
