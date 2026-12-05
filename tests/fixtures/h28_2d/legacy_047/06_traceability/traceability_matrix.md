# Traceability Matrix - ALTA_PROV

This matrix supports the Sentinel vNext golden thread. Source files remain authoritative; LanceDB memory is retrieval only.

## Edge Matrix

| Source | Source Type | Target | Target Type | Relation | Target Domain | Target Status |
| --- | --- | --- | --- | --- | --- | --- |
| `RAW-001` | raw_input | `REQ-001` | requirement | extracts | product | active |
| `RAW-001` | raw_input | `RU-001` | requirement_unit | decomposes_into | product | active |
| `RU-001` | requirement_unit | `REQ-001` | requirement | analyzes | product | active |
| `RAW-001` | raw_input | `RU-002` | requirement_unit | decomposes_into | product | active |
| `RU-002` | requirement_unit | `REQ-001` | requirement | analyzes | product | active |
| `RAW-001` | raw_input | `RU-003` | requirement_unit | decomposes_into | product | active |
| `RU-003` | requirement_unit | `REQ-001` | requirement | analyzes | product | active |
| `RAW-001` | raw_input | `RU-004` | requirement_unit | decomposes_into | product | active |
| `RU-004` | requirement_unit | `REQ-001` | requirement | analyzes | product | active |
| `REQ-001` | requirement | `GAP-001` | gap_report | has_gap | product | open |
| `REQ-001` | requirement | `DEC-001` | decision_log | requires_decision | product | pending |
| `RAW-001` | raw_input | `SEED-001` | identity_seed_bank | produces_seed | product | active |
| `SEED-001` | identity_seed_bank | `REQ-001` | requirement | grounds | product | active |
| `RAW-001` | raw_input | `DISC-001` | discovery_log | analyzed_by | product | active |
| `DISC-001` | discovery_log | `GAP-001` | gap_report | identifies | product | open |
| `RAW-001` | raw_input | `DISC-002` | lens_review | scrutinized_by | product | active |
| `DISC-002` | lens_review | `GAP-001` | gap_report | raises | product | open |
| `SEED-001` | identity_seed_bank | `DISC-003` | knowledge_ledger | consolidated_by | product | active |
| `GAP-001` | gap_report | `DISC-003` | knowledge_ledger | consolidated_by | product | active |
| `DEC-001` | decision_log | `DISC-003` | knowledge_ledger | consolidated_by | product | active |
| `DISC-002` | lens_review | `DISC-003` | knowledge_ledger | informs | product | active |
| `DISC-003` | knowledge_ledger | `REQ-001` | requirement | grounds | product | active |
| `RAW-001` | raw_input | `DISC-004` | source_synthesis | summarized_by | product | active |
| `DISC-004` | source_synthesis | `REQ-001` | requirement | grounds | product | active |
| `REQ-001` | requirement | `REQ-002` | project_brief | crystallizes | product | active |
| `SEED-001` | identity_seed_bank | `REQ-002` | project_brief | grounds | product | active |
| `DISC-002` | lens_review | `REQ-002` | project_brief | informs | product | active |
| `EVT-001` | change | `DEC-002` | gap_resolution_report | produces | product | active |
| `EVT-001` | change | `GAP-001` | gap_report | resolves | product | open |
| `EVT-001` | change | `SEED-002` | identity_seed | confirms | quality | confirmed |
| `EVT-001` | change | `DEC-003` | decision | confirms | quality | confirmed |
| `EVT-001` | change | `REQ-003` | ears_requirement | normalizes | quality | confirmed |
| `DISC-002` | lens_review | `DISC-003` | knowledge_ledger | consolidated_by | product | active |
| `REQ-001` | requirement | `PRD-001` | prd | elaborates | product | active |
| `REQ-002` | project_brief | `PRD-001` | prd | elaborates | product | active |
| `PRD-001` | prd | `SPEC-001` | spec | agentizes | product | active |
| `PRD-001` | prd | `SPEC-U-001` | spec_unit | decomposes | product | evidence-backed |
| `SPEC-001` | spec | `SPEC-U-001` | spec_unit | indexes | product | evidence-backed |
| `SPEC-U-001` | spec_unit | `REQ-EARS-001` | ears_requirement | traces_to | product | confirmed |
| `SPEC-001` | spec | `EPIC-001` | epic | decomposes_to | product | active |
| `EPIC-001` | epic | `US-001` | user_story | contains | functional | active |
| `SPEC-001` | spec | `US-001` | user_story | decomposes_to | functional | active |
| `SPEC-U-001` | spec_unit | `US-001` | user_story | decomposes_to | functional | active |
| `US-001` | user_story | `AC-001` | acceptance_criteria | validated_by | quality | active |
| `US-001` | user_story | `TC-001` | test_case | covered_by | quality | active |
| `US-001` | user_story | `QA-001` | backlog_readiness_audit | audited_by | quality | active |
| `EVT-002` | story_status_change | `US-001` | user_story | updates_story_status | functional | active |
| `EVT-003` | change | `GAP-001` | gap_report | may_impact (SUSPICIOUS: semantic-change-cue) | product | open |
| `EVT-003` | change | `DEC-001` | decision_log | may_impact (SUSPICIOUS: semantic-change-cue) | product | pending |
| `EVT-003` | change | `REQ-002` | project_brief | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-003` | change | `PRD-001` | prd | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-003` | change | `DISC-003` | knowledge_ledger | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-003` | change | `SPEC-001` | spec | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-003` | change | `SPEC-U-001` | spec_unit | may_impact (SUSPICIOUS: semantic-change-cue) | product | evidence-backed |
| `EVT-003` | change | `REQ-001` | requirement | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-003` | change | `EPIC-001` | epic | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-003` | change | `US-001` | user_story | may_impact (SUSPICIOUS: semantic-change-cue) | functional | active |
| `EVT-003` | change | `REQ-EARS-001` | ears_requirement | may_impact (SUSPICIOUS: semantic-change-cue) | product | confirmed |
| `EVT-003` | change | `AC-001` | acceptance_criteria | may_impact (SUSPICIOUS: semantic-change-cue) | quality | active |
| `EVT-003` | change | `TC-001` | test_case | may_impact (SUSPICIOUS: semantic-change-cue) | quality | active |
| `EVT-003` | change | `QA-001` | backlog_readiness_audit | may_impact (SUSPICIOUS: semantic-change-cue) | quality | active |
| `EVT-003` | change | `DEC-004` | impact_report | produces | product | pending |
| `EVT-004` | change | `DEC-005` | gap_resolution_report | produces | product | active |
| `EVT-004` | change | `GAP-001` | gap_report | resolves | product | open |
| `EVT-004` | change | `SEED-002` | identity_seed | confirms | quality | confirmed |
| `EVT-004` | change | `DEC-003` | decision | confirms | quality | confirmed |
| `EVT-004` | change | `REQ-003` | ears_requirement | normalizes | quality | confirmed |
| `EVT-004` | change | `DEC-006` | regeneration_diff | triggers_regeneration | product | active |
| `EVT-004` | change | `DEC-007` | regeneration_diff | triggers_regeneration | product | active |
| `EVT-004` | change | `DEC-008` | regeneration_diff | triggers_regeneration | product | active |
| `PRD-001` | prd | `SPEC-U-002` | spec_unit | decomposes | product | evidence-backed |
| `SPEC-001` | spec | `SPEC-U-002` | spec_unit | indexes | product | evidence-backed |
| `SPEC-U-002` | spec_unit | `REQ-EARS-002` | ears_requirement | traces_to | product | confirmed |
| `CHG-001` | acceptance_criteria_delta | `US-001` | user_story | records_acceptance_delta_for | functional | active |
| `EVT-004` | change | `DEC-009` | regeneration_diff | triggers_regeneration | product | active |
| `EPIC-001` | epic | `US-002` | user_story | contains | functional | active |
| `SPEC-001` | spec | `US-002` | user_story | decomposes_to | functional | active |
| `SPEC-U-002` | spec_unit | `US-002` | user_story | decomposes_to | functional | active |
| `US-002` | user_story | `AC-002` | acceptance_criteria | validated_by | quality | active |
| `EPIC-001` | epic | `EVT-005` | backlog_refinement | refined_by | product | active |
| `EVT-005` | backlog_refinement | `US-001` | user_story | proposes_refinement_for | functional | active |
| `SPEC-U-001` | spec_unit | `EVT-005` | backlog_refinement | grounds_refinement | product | active |
| `CHG-003` | change | `DEC-010` | gap_resolution_report | produces | product | active |
| `CHG-004` | change | `DEC-011` | gap_resolution_report | produces | product | active |
| `CHG-004` | change | `REQ-004` | ears_requirement | normalizes | quality | confirmed |
| `CHG-005` | change | `DEC-012` | gap_resolution_report | produces | product | active |
| `CHG-005` | change | `REQ-004` | ears_requirement | normalizes | quality | confirmed |
| `SPEC-U-003` | spec_unit | `REQ-EARS-004` | ears_requirement | traces_to | product | confirmed |
| `SPEC-U-004` | spec_unit | `REQ-EARS-005` | ears_requirement | traces_to | product | confirmed |
| `CHG-002` | change | `EPIC-CHG-002` | epic | decomposes_to | product | active |
| `EPIC-CHG-002` | epic | `US-003` | user_story | contains | functional | active |
| `SPEC-U-004` | spec_unit | `US-003` | user_story | decomposes_to | functional | active |
| `US-003` | user_story | `AC-003` | acceptance_criteria | validated_by | quality | active |
| `EPIC-CHG-002` | epic | `US-004` | user_story | contains | functional | active |
| `SPEC-U-003` | spec_unit | `US-004` | user_story | decomposes_to | functional | active |
| `US-004` | user_story | `AC-004` | acceptance_criteria | validated_by | quality | active |
| `EPIC-CHG-002` | epic | `CHG-006` | backlog_refinement | refined_by | product | active |
| `SPEC-U-004` | spec_unit | `CHG-006` | backlog_refinement | grounds_refinement | product | active |
| `EVT-006` | change | `GAP-001` | gap_report | may_impact (SUSPICIOUS: semantic-change-cue) | product | open |
| `EVT-006` | change | `DEC-001` | decision_log | may_impact (SUSPICIOUS: semantic-change-cue) | product | pending |
| `EVT-006` | change | `REQ-002` | project_brief | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-006` | change | `PRD-001` | prd | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-006` | change | `DISC-003` | knowledge_ledger | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-006` | change | `SPEC-001` | spec | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-006` | change | `SPEC-U-001` | spec_unit | may_impact (SUSPICIOUS: semantic-change-cue) | product | evidence-backed |
| `EVT-006` | change | `SPEC-U-002` | spec_unit | may_impact (SUSPICIOUS: semantic-change-cue) | product | evidence-backed |
| `EVT-006` | change | `REQ-001` | requirement | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-006` | change | `EPIC-001` | epic | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-006` | change | `US-001` | user_story | may_impact (SUSPICIOUS: semantic-change-cue) | functional | active |
| `EVT-006` | change | `US-002` | user_story | may_impact (SUSPICIOUS: semantic-change-cue) | functional | active |
| `EVT-006` | change | `REQ-EARS-001` | ears_requirement | may_impact (SUSPICIOUS: semantic-change-cue) | product | confirmed |
| `EVT-006` | change | `EVT-005` | backlog_refinement | may_impact (SUSPICIOUS: semantic-change-cue) | product | active |
| `EVT-006` | change | `REQ-EARS-002` | ears_requirement | may_impact (SUSPICIOUS: semantic-change-cue) | product | confirmed |
| `EVT-006` | change | `AC-001` | acceptance_criteria | may_impact (SUSPICIOUS: semantic-change-cue) | quality | active |
| `EVT-006` | change | `TC-001` | test_case | may_impact (SUSPICIOUS: semantic-change-cue) | quality | active |
| `EVT-006` | change | `QA-001` | backlog_readiness_audit | may_impact (SUSPICIOUS: semantic-change-cue) | quality | active |
| `EVT-006` | change | `AC-002` | acceptance_criteria | may_impact (SUSPICIOUS: semantic-change-cue) | quality | active |
| `EVT-006` | change | `CHG-007` | story_staleness | triggers_story_staleness | delivery | applied |
| `CHG-007` | story_staleness | `US-002` | user_story | marks_story_stale | functional | active |
| `EVT-006` | change | `DEC-013` | impact_report | produces | product | pending |

## Artifact Registry

| Node ID | Type | Domain | Status | Path |
| --- | --- | --- | --- | --- |
| `RAW-001` | raw_input | product | active | `workspaces/ALTA_PROV/00_raw/request_alta_en.md` |
| `REQ-001` | requirement | product | active | `workspaces/ALTA_PROV/02_requirements/requirements.md` |
| `RU-001` | requirement_unit | product | active | `workspaces/ALTA_PROV/01_discovery/requirement_units.md` |
| `RU-002` | requirement_unit | product | active | `workspaces/ALTA_PROV/01_discovery/requirement_units.md` |
| `RU-003` | requirement_unit | product | active | `workspaces/ALTA_PROV/01_discovery/requirement_units.md` |
| `RU-004` | requirement_unit | product | active | `workspaces/ALTA_PROV/01_discovery/requirement_units.md` |
| `GAP-001` | gap_report | product | open | `workspaces/ALTA_PROV/01_discovery/gaps.md` |
| `DEC-001` | decision_log | product | pending | `workspaces/ALTA_PROV/01_discovery/decisions.md` |
| `SEED-001` | identity_seed_bank | product | active | `workspaces/ALTA_PROV/01_discovery/identity_seeds.md` |
| `DISC-001` | discovery_log | product | active | `workspaces/ALTA_PROV/01_discovery/discovery_log.md` |
| `DISC-002` | lens_review | product | active | `workspaces/ALTA_PROV/01_discovery/lens_review.md` |
| `DISC-003` | knowledge_ledger | product | active | `workspaces/ALTA_PROV/01_discovery/knowledge_state.md` |
| `DISC-004` | source_synthesis | product | active | `workspaces/ALTA_PROV/01_discovery/source_synthesis.md` |
| `REQ-002` | project_brief | product | active | `workspaces/ALTA_PROV/02_requirements/project-brief.md` |
| `EVT-001` | change | product | pending | `workspaces/ALTA_PROV/07_changes/00_client_responses/answers_alta_en.md` |
| `DEC-002` | gap_resolution_report | product | active | `workspaces/ALTA_PROV/07_changes/00_client_responses/answers_alta_en_gap_resolution_report.md` |
| `SEED-002` | identity_seed | quality | confirmed | `workspaces/ALTA_PROV/01_discovery/identity_seeds.md` |
| `DEC-003` | decision | quality | confirmed | `workspaces/ALTA_PROV/01_discovery/decisions.md` |
| `REQ-003` | ears_requirement | quality | confirmed | `workspaces/ALTA_PROV/02_requirements/requirements.md` |
| `PRD-001` | prd | product | active | `workspaces/ALTA_PROV/03_specs/prd.md` |
| `SPEC-001` | spec | product | active | `workspaces/ALTA_PROV/03_specs/specs.md` |
| `SPEC-U-001` | spec_unit | product | evidence-backed | `workspaces/ALTA_PROV/03_specs/units/SPEC-U-001.md` |
| `REQ-EARS-001` | ears_requirement | product | confirmed | `workspaces/ALTA_PROV/02_requirements/requirements.md` |
| `EPIC-001` | epic | product | active | `workspaces/ALTA_PROV/04_backlog/EPIC-001.md` |
| `US-001` | user_story | functional | active | `workspaces/ALTA_PROV/04_backlog/US-001.md` |
| `AC-001` | acceptance_criteria | quality | active | `workspaces/ALTA_PROV/04_backlog/US-001.md` |
| `TC-001` | test_case | quality | active | `workspaces/ALTA_PROV/05_quality/TC-001.md` |
| `QA-001` | backlog_readiness_audit | quality | active | `workspaces/ALTA_PROV/05_quality/backlog_readiness_audit.md` |
| `EVT-002` | story_status_change | delivery | applied | `workspaces/ALTA_PROV/04_backlog/status_log.md` |
| `EVT-003` | change | product | pending | `workspaces/ALTA_PROV/07_changes/03_domain_updates/sync_note_board_en.md` |
| `DEC-004` | impact_report | product | pending | `workspaces/ALTA_PROV/07_changes/03_domain_updates/sync_note_board_en_impact_report.md` |
| `EVT-004` | change | product | pending | `workspaces/ALTA_PROV/07_changes/00_client_responses/sync_answer_acceptance_en.md` |
| `DEC-005` | gap_resolution_report | product | active | `workspaces/ALTA_PROV/07_changes/00_client_responses/sync_answer_acceptance_en_gap_resolution_report.md` |
| `DEC-006` | regeneration_diff | product | active | `workspaces/ALTA_PROV/07_changes/04_regeneration/regen-001-spec-units-delta.md` |
| `DEC-007` | regeneration_diff | product | active | `workspaces/ALTA_PROV/07_changes/04_regeneration/regen-002-prd-md.md` |
| `DEC-008` | regeneration_diff | product | active | `workspaces/ALTA_PROV/07_changes/04_regeneration/regen-003-specs-md.md` |
| `SPEC-U-002` | spec_unit | product | evidence-backed | `workspaces/ALTA_PROV/03_specs/units/SPEC-U-002.md` |
| `REQ-EARS-002` | ears_requirement | product | confirmed | `workspaces/ALTA_PROV/02_requirements/requirements.md` |
| `CHG-001` | acceptance_criteria_delta | quality | review-needed | `workspaces/ALTA_PROV/04_backlog/acceptance_criteria_deltas.md` |
| `DEC-009` | regeneration_diff | product | active | `workspaces/ALTA_PROV/07_changes/04_regeneration/regen-004-EPIC-001-md.md` |
| `US-002` | user_story | functional | active | `workspaces/ALTA_PROV/04_backlog/US-002.md` |
| `AC-002` | acceptance_criteria | quality | active | `workspaces/ALTA_PROV/04_backlog/US-002.md` |
| `EVT-005` | backlog_refinement | product | active | `workspaces/ALTA_PROV/04_backlog/refinements/refinement_report.md` |
| `CHG-002` | change | product | open | `workspaces/ALTA_PROV/00_raw/09_request/change_modify_request_en.md` |
| `CHG-003` | change | product | pending | `workspaces/ALTA_PROV/07_changes/00_client_responses/change_modify_scope_en.md` |
| `DEC-010` | gap_resolution_report | product | active | `workspaces/ALTA_PROV/07_changes/00_client_responses/change_modify_scope_en_gap_resolution_report.md` |
| `CHG-004` | change | product | pending | `workspaces/ALTA_PROV/07_changes/00_client_responses/change_modify_answers_en.md` |
| `DEC-011` | gap_resolution_report | product | active | `workspaces/ALTA_PROV/07_changes/00_client_responses/change_modify_answers_en_gap_resolution_report.md` |
| `REQ-004` | ears_requirement | quality | confirmed | `workspaces/ALTA_PROV/02_requirements/CHG-002/requirements.md` |
| `CHG-005` | change | product | pending | `workspaces/ALTA_PROV/07_changes/00_client_responses/change_modify_rules_affects_en.md` |
| `DEC-012` | gap_resolution_report | product | active | `workspaces/ALTA_PROV/07_changes/00_client_responses/change_modify_rules_affects_en_gap_resolution_report.md` |
| `SPEC-U-003` | spec_unit | product | evidence-backed | `workspaces/ALTA_PROV/03_specs/CHG-002/units/SPEC-U-003.md` |
| `REQ-EARS-004` | ears_requirement | product | confirmed | `workspaces/ALTA_PROV/02_requirements/CHG-002/requirements.md` |
| `SPEC-U-004` | spec_unit | product | evidence-backed | `workspaces/ALTA_PROV/03_specs/CHG-002/units/SPEC-U-004.md` |
| `REQ-EARS-005` | ears_requirement | product | confirmed | `workspaces/ALTA_PROV/02_requirements/CHG-002/requirements.md` |
| `EPIC-CHG-002` | epic | product | active | `workspaces/ALTA_PROV/04_backlog/EPIC-CHG-002.md` |
| `US-003` | user_story | functional | active | `workspaces/ALTA_PROV/04_backlog/US-003.md` |
| `AC-003` | acceptance_criteria | quality | active | `workspaces/ALTA_PROV/04_backlog/US-003.md` |
| `US-004` | user_story | functional | active | `workspaces/ALTA_PROV/04_backlog/US-004.md` |
| `AC-004` | acceptance_criteria | quality | active | `workspaces/ALTA_PROV/04_backlog/US-004.md` |
| `CHG-006` | backlog_refinement | product | active | `workspaces/ALTA_PROV/04_backlog/CHG-002/refinements/refinement_report.md` |
| `EVT-006` | change | product | pending | `workspaces/ALTA_PROV/07_changes/03_domain_updates/sync_unit_note_en.md` |
| `CHG-007` | story_staleness | delivery | applied | `workspaces/ALTA_PROV/04_backlog/status_log.md` |
| `DEC-013` | impact_report | product | pending | `workspaces/ALTA_PROV/07_changes/03_domain_updates/sync_unit_note_en_impact_report.md` |

## Coverage Review

- Requirements should connect to discovery, specs, backlog, acceptance criteria, tests, changes, and audits as applicable.
- User stories without requirement/spec ancestry should be treated as health risks.
- Changes should point to impacted downstream nodes.
