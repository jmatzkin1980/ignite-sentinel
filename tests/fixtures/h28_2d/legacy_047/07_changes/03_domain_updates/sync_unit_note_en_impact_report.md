# Change Impact Report - ALTA_PROV

- Change: `EVT-006`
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
- `SPEC-U-002`
- `REQ-001`
- `EPIC-001`
- `US-001`
- `US-002`
- `REQ-EARS-001`
- `EVT-005`
- `REQ-EARS-002`
- `AC-001`
- `TC-001`
- `QA-001`
- `AC-002`

## Blast Radius Summary

| Node Type | Count |
| --- | ---: |
| gap_report | 1 |
| decision_log | 1 |
| project_brief | 1 |
| prd | 1 |
| knowledge_ledger | 1 |
| spec | 1 |
| spec_unit | 2 |
| requirement | 1 |
| epic | 1 |
| user_story | 2 |
| ears_requirement | 2 |
| backlog_refinement | 1 |
| acceptance_criteria | 2 |
| test_case | 1 |
| backlog_readiness_audit | 1 |

## New Gaps Detected In Change Input

- No new deterministic gaps detected.

## Prose Review (IMP-337)

- Lines interpreted as gap answers: 0
- Lines anchored as statements: 0
- Lines stored but not interpreted: 1
- Decision lines: 0

Prose is stored and indexed, not interpreted: 1 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.

Decision lines related to something confirmed (hint only; this does not claim a contradiction and nothing was applied):

- None.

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

- `US-002`

## Suspicious Trace Links

- `EVT-006` -> `GAP-001` (gap_report): semantic-change-cue via instead, now
- `EVT-006` -> `DEC-001` (decision_log): semantic-change-cue via instead, now
- `EVT-006` -> `REQ-002` (project_brief): semantic-change-cue via instead, now
- `EVT-006` -> `PRD-001` (prd): semantic-change-cue via instead, now
- `EVT-006` -> `DISC-003` (knowledge_ledger): semantic-change-cue via instead, now
- `EVT-006` -> `SPEC-001` (spec): semantic-change-cue via instead, now
- `EVT-006` -> `SPEC-U-001` (spec_unit): semantic-change-cue via instead, now
- `EVT-006` -> `SPEC-U-002` (spec_unit): semantic-change-cue via instead, now
- `EVT-006` -> `REQ-001` (requirement): semantic-change-cue via instead, now
- `EVT-006` -> `EPIC-001` (epic): semantic-change-cue via instead, now
- `EVT-006` -> `US-001` (user_story): semantic-change-cue via instead, now
- `EVT-006` -> `US-002` (user_story): semantic-change-cue via instead, now
- `EVT-006` -> `REQ-EARS-001` (ears_requirement): semantic-change-cue via instead, now
- `EVT-006` -> `EVT-005` (backlog_refinement): semantic-change-cue via instead, now
- `EVT-006` -> `REQ-EARS-002` (ears_requirement): semantic-change-cue via instead, now
- `EVT-006` -> `AC-001` (acceptance_criteria): semantic-change-cue via instead, now
- `EVT-006` -> `TC-001` (test_case): semantic-change-cue via instead, now
- `EVT-006` -> `QA-001` (backlog_readiness_audit): semantic-change-cue via instead, now
- `EVT-006` -> `AC-002` (acceptance_criteria): semantic-change-cue via instead, now

## Required BA Action

Review impacted requirements, specs, backlog, acceptance criteria, context packs, and decisions. Regenerate backlog only when the change materially affects story scope, sequencing, acceptance, or execution contracts.
