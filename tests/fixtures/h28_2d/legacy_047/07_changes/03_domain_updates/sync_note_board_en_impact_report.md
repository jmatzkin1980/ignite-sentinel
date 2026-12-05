# Change Impact Report - ALTA_PROV

- Change: `EVT-003`
- Status: `pending_review`

## Operator Note

No operator note provided.

## Potentially Affected Nodes

- `GAP-001`
- `DEC-001`
- `REQ-002`
- `PRD-001`
- `DISC-003`
- `SPEC-001`
- `SPEC-U-001`
- `REQ-001`
- `EPIC-001`
- `US-001`
- `REQ-EARS-001`
- `AC-001`
- `TC-001`
- `QA-001`

## Blast Radius Summary

| Node Type | Count |
| --- | ---: |
| gap_report | 1 |
| decision_log | 1 |
| project_brief | 1 |
| prd | 1 |
| knowledge_ledger | 1 |
| spec | 1 |
| spec_unit | 1 |
| requirement | 1 |
| epic | 1 |
| user_story | 1 |
| ears_requirement | 1 |
| acceptance_criteria | 1 |
| test_case | 1 |
| backlog_readiness_audit | 1 |

## New Gaps Detected In Change Input

- No new deterministic gaps detected.

## Prose Review (IMP-337)

- Lines interpreted as gap answers: 0
- Lines anchored as statements: 0
- Lines stored but not interpreted: 1
- Decision lines: 1

Prose is stored and indexed, not interpreted: 1 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.

Decision lines related to something confirmed (hint only; this does not claim a contradiction and nothing was applied):

- L3 "The board decided that registrations above the threshold now go to the Compliance reviewer instead of the Head of Purchasing. The approvals queue is for the Compliance reviewer only." -> related: `GAP-ACCEPTANCE`, `GAP-USERS`

## Closed Gaps Detected Again

_Report only (IMP-337): closed gaps whose trigger fired again in this change.
Nothing is reopened here; a change reopens a gap only through a cited analysis
(`/sync --analysis`) that the BA accepts (`/gaps --disposition accepted`)._

- Closed gaps detected again (not reopened): 0
- None.

## Governed Gaps Added To gaps.md

- None.

## Structured Gap Responses Applied By Sync

- None.

## Knowledge Ledger Metabolism

- Knowledge state: `workspaces/ALTA_PROV/01_discovery/knowledge_state.md`
- Development readiness: `workspaces/ALTA_PROV/01_discovery/development_readiness.json`

Impacted knowledge units:

- None.

Validated assumptions:

- None.

Invalidated assumptions:

- None.

## Associative Impact Candidates (BA review)

_Suggested by meaning-based retrieval (IMP-125), not by deterministic invalidation. These are candidates for BA review — nothing is auto-invalidated; the graph remains the authority of propagation._

- None.

## Downstream Staleness

Knowledge-stale artifacts:

- None.

Stale stories:

- None.

## Suspicious Trace Links

- `EVT-003` -> `GAP-001` (gap_report): semantic-change-cue via instead, now
- `EVT-003` -> `DEC-001` (decision_log): semantic-change-cue via instead, now
- `EVT-003` -> `REQ-002` (project_brief): semantic-change-cue via instead, now
- `EVT-003` -> `PRD-001` (prd): semantic-change-cue via instead, now
- `EVT-003` -> `DISC-003` (knowledge_ledger): semantic-change-cue via instead, now
- `EVT-003` -> `SPEC-001` (spec): semantic-change-cue via instead, now
- `EVT-003` -> `SPEC-U-001` (spec_unit): semantic-change-cue via instead, now
- `EVT-003` -> `REQ-001` (requirement): semantic-change-cue via instead, now
- `EVT-003` -> `EPIC-001` (epic): semantic-change-cue via instead, now
- `EVT-003` -> `US-001` (user_story): semantic-change-cue via instead, now
- `EVT-003` -> `REQ-EARS-001` (ears_requirement): semantic-change-cue via instead, now
- `EVT-003` -> `AC-001` (acceptance_criteria): semantic-change-cue via instead, now
- `EVT-003` -> `TC-001` (test_case): semantic-change-cue via instead, now
- `EVT-003` -> `QA-001` (backlog_readiness_audit): semantic-change-cue via instead, now

## Required BA Action

Review impacted requirements, specs, backlog, acceptance criteria, context packs, and decisions. Regenerate backlog only when the change materially affects story scope, sequencing, acceptance, or execution contracts.
