# Slice plan of CHG-002

This plan comes from the stories of CHG-002 in `04_backlog/US-NNN.md`, from its epic `EPIC-CHG-002` and from `08_context_packs/implementation_readiness.json`. It is a deterministic handoff contract for planning agents: the enablers of new surfaces go first. Ignite does not create or execute downstream tasks here.

## Summary

| Stories | Enablers | Value Stories | Waves |
| --- | --- | --- | --- |
| 2 | 0 | 2 | 1 |

## Phase 0 - Enablers

| Story | Type | Source | Prerequisites | DoR | Readiness | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| N/A | N/A | N/A | N/A | N/A | N/A | N/A |

## Implementation Waves

### Wave 1

| Story | Type | Source | Prerequisites | DoR | Readiness | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| `US-003` | value_story | `SPEC-U-004` | None | [PENDING DOR] | 0.600 | N/A |
| `US-004` | value_story | `SPEC-U-003` | None | [PENDING DOR] | 0.600 | N/A |

## Checkpoints

| Checkpoint | After | Stories | Objective |
| --- | --- | --- | --- |
| `CHK-WAVE-01` | wave-01 | `US-003`, `US-004` | Review DoR, validation evidence, blockers, and traceability before the next wave starts. |

## Pre-Handoff Gate

- Mode: `soft`
- Verdict: `WARN`

| Story | Severity | Missing DoR |
| --- | --- | --- |
| `US-003` | warning | Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.60.; Assign a human owner with /story-status --owner before treating the story as Ready. |
| `US-004` | warning | Implementation readiness must be Ready With Domain Evidence and score >= 1.00; current score is 0.60.; Assign a human owner with /story-status --owner before treating the story as Ready. |

## Per-Story Handoff Packs

Machine-readable handoff packs live in `08_context_packs/CHG-002/slice_plan.json#handoff_packs`. Each pack carries position, DoR/DoD state, dependencies, execution contract, retrieval plan, anchors, validation contract and trace IDs.
