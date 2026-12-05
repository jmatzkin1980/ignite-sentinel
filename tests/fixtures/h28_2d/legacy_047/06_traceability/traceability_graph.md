# Traceability Graph

```mermaid
flowchart TD
    RAW_001["RAW-001<br/>raw_input"]
    REQ_001["REQ-001<br/>requirement"]
    style REQ_001 fill:#f1f5f9,stroke:#475569
    RU_001["RU-001<br/>requirement_unit"]
    style RU_001 fill:#f1f5f9,stroke:#475569
    RU_002["RU-002<br/>requirement_unit"]
    style RU_002 fill:#f1f5f9,stroke:#475569
    RU_003["RU-003<br/>requirement_unit"]
    style RU_003 fill:#f1f5f9,stroke:#475569
    RU_004["RU-004<br/>requirement_unit"]
    style RU_004 fill:#f1f5f9,stroke:#475569
    GAP_001["GAP-001<br/>gap_report"]
    style GAP_001 fill:#ffdfba,stroke:#c2410c,stroke-width:2px
    DEC_001["DEC-001<br/>decision_log"]
    SEED_001["SEED-001<br/>identity_seed_bank"]
    style SEED_001 fill:#dcfce7,stroke:#15803d
    DISC_001["DISC-001<br/>discovery_log"]
    style DISC_001 fill:#dcfce7,stroke:#15803d
    DISC_002["DISC-002<br/>lens_review"]
    style DISC_002 fill:#dcfce7,stroke:#15803d
    DISC_003["DISC-003<br/>knowledge_ledger"]
    style DISC_003 fill:#dcfce7,stroke:#15803d
    DISC_004["DISC-004<br/>source_synthesis"]
    REQ_002["REQ-002<br/>project_brief"]
    EVT_001["EVT-001<br/>change"]
    style EVT_001 fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px
    DEC_002["DEC-002<br/>gap_resolution_report"]
    SEED_002["SEED-002<br/>identity_seed"]
    DEC_003["DEC-003<br/>decision"]
    REQ_003["REQ-003<br/>ears_requirement"]
    PRD_001["PRD-001<br/>prd"]
    style PRD_001 fill:#f1f5f9,stroke:#475569
    SPEC_001["SPEC-001<br/>spec"]
    style SPEC_001 fill:#f1f5f9,stroke:#475569
    SPEC_U_001["SPEC-U-001<br/>spec_unit"]
    REQ_EARS_001["REQ-EARS-001<br/>ears_requirement"]
    EPIC_001["EPIC-001<br/>epic"]
    style EPIC_001 fill:#f1f5f9,stroke:#475569
    US_001["US-001<br/>user_story"]
    style US_001 fill:#f1f5f9,stroke:#475569
    AC_001["AC-001<br/>acceptance_criteria"]
    style AC_001 fill:#f1f5f9,stroke:#475569
    TC_001["TC-001<br/>test_case"]
    style TC_001 fill:#f1f5f9,stroke:#475569
    QA_001["QA-001<br/>backlog_readiness_audit"]
    style QA_001 fill:#fef9c3,stroke:#a16207
    EVT_002["EVT-002<br/>story_status_change"]
    EVT_003["EVT-003<br/>change"]
    style EVT_003 fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px
    DEC_004["DEC-004<br/>impact_report"]
    EVT_004["EVT-004<br/>change"]
    style EVT_004 fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px
    DEC_005["DEC-005<br/>gap_resolution_report"]
    DEC_006["DEC-006<br/>regeneration_diff"]
    DEC_007["DEC-007<br/>regeneration_diff"]
    DEC_008["DEC-008<br/>regeneration_diff"]
    SPEC_U_002["SPEC-U-002<br/>spec_unit"]
    REQ_EARS_002["REQ-EARS-002<br/>ears_requirement"]
    CHG_001["CHG-001<br/>acceptance_criteria_delta"]
    DEC_009["DEC-009<br/>regeneration_diff"]
    US_002["US-002<br/>user_story"]
    style US_002 fill:#f1f5f9,stroke:#475569
    AC_002["AC-002<br/>acceptance_criteria"]
    style AC_002 fill:#f1f5f9,stroke:#475569
    EVT_005["EVT-005<br/>backlog_refinement"]
    CHG_002["CHG-002<br/>change"]
    style CHG_002 fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px
    CHG_003["CHG-003<br/>change"]
    style CHG_003 fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px
    DEC_010["DEC-010<br/>gap_resolution_report"]
    CHG_004["CHG-004<br/>change"]
    style CHG_004 fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px
    DEC_011["DEC-011<br/>gap_resolution_report"]
    REQ_004["REQ-004<br/>ears_requirement"]
    CHG_005["CHG-005<br/>change"]
    style CHG_005 fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px
    DEC_012["DEC-012<br/>gap_resolution_report"]
    SPEC_U_003["SPEC-U-003<br/>spec_unit"]
    REQ_EARS_004["REQ-EARS-004<br/>ears_requirement"]
    SPEC_U_004["SPEC-U-004<br/>spec_unit"]
    REQ_EARS_005["REQ-EARS-005<br/>ears_requirement"]
    EPIC_CHG_002["EPIC-CHG-002<br/>epic"]
    style EPIC_CHG_002 fill:#f1f5f9,stroke:#475569
    US_003["US-003<br/>user_story"]
    style US_003 fill:#f1f5f9,stroke:#475569
    AC_003["AC-003<br/>acceptance_criteria"]
    style AC_003 fill:#f1f5f9,stroke:#475569
    US_004["US-004<br/>user_story"]
    style US_004 fill:#f1f5f9,stroke:#475569
    AC_004["AC-004<br/>acceptance_criteria"]
    style AC_004 fill:#f1f5f9,stroke:#475569
    CHG_006["CHG-006<br/>backlog_refinement"]
    EVT_006["EVT-006<br/>change"]
    style EVT_006 fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px
    CHG_007["CHG-007<br/>story_staleness"]
    DEC_013["DEC-013<br/>impact_report"]
    RAW_001 -->|extracts| REQ_001
    RAW_001 -->|decomposes_into| RU_001
    RU_001 -->|analyzes| REQ_001
    RAW_001 -->|decomposes_into| RU_002
    RU_002 -->|analyzes| REQ_001
    RAW_001 -->|decomposes_into| RU_003
    RU_003 -->|analyzes| REQ_001
    RAW_001 -->|decomposes_into| RU_004
    RU_004 -->|analyzes| REQ_001
    REQ_001 -->|has_gap| GAP_001
    REQ_001 -->|requires_decision| DEC_001
    RAW_001 -->|produces_seed| SEED_001
    SEED_001 -->|grounds| REQ_001
    RAW_001 -->|analyzed_by| DISC_001
    DISC_001 -->|identifies| GAP_001
    RAW_001 -->|scrutinized_by| DISC_002
    DISC_002 -->|raises| GAP_001
    SEED_001 -->|consolidated_by| DISC_003
    GAP_001 -->|consolidated_by| DISC_003
    DEC_001 -->|consolidated_by| DISC_003
    DISC_002 -->|informs| DISC_003
    DISC_003 -->|grounds| REQ_001
    RAW_001 -->|summarized_by| DISC_004
    DISC_004 -->|grounds| REQ_001
    REQ_001 -->|crystallizes| REQ_002
    SEED_001 -->|grounds| REQ_002
    DISC_002 -->|informs| REQ_002
    EVT_001 -->|produces| DEC_002
    EVT_001 -->|resolves| GAP_001
    EVT_001 -->|confirms| SEED_002
    EVT_001 -->|confirms| DEC_003
    EVT_001 -->|normalizes| REQ_003
    DISC_002 -->|consolidated_by| DISC_003
    REQ_001 -->|elaborates| PRD_001
    REQ_002 -->|elaborates| PRD_001
    PRD_001 -->|agentizes| SPEC_001
    PRD_001 -->|decomposes| SPEC_U_001
    SPEC_001 -->|indexes| SPEC_U_001
    SPEC_U_001 -->|traces_to| REQ_EARS_001
    SPEC_001 -->|decomposes_to| EPIC_001
    EPIC_001 -->|contains| US_001
    SPEC_001 -->|decomposes_to| US_001
    SPEC_U_001 -->|decomposes_to| US_001
    US_001 -->|validated_by| AC_001
    US_001 -->|covered_by| TC_001
    US_001 -->|audited_by| QA_001
    EVT_002 -->|updates_story_status| US_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| GAP_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| DEC_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| REQ_002
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| PRD_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| DISC_003
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| SPEC_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| SPEC_U_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| REQ_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| EPIC_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| US_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| REQ_EARS_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| AC_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| TC_001
    EVT_003 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| QA_001
    EVT_003 -->|produces| DEC_004
    EVT_004 -->|produces| DEC_005
    EVT_004 -->|resolves| GAP_001
    EVT_004 -->|confirms| SEED_002
    EVT_004 -->|confirms| DEC_003
    EVT_004 -->|normalizes| REQ_003
    EVT_004 -->|triggers_regeneration| DEC_006
    EVT_004 -->|triggers_regeneration| DEC_007
    EVT_004 -->|triggers_regeneration| DEC_008
    PRD_001 -->|decomposes| SPEC_U_002
    SPEC_001 -->|indexes| SPEC_U_002
    SPEC_U_002 -->|traces_to| REQ_EARS_002
    CHG_001 -->|records_acceptance_delta_for| US_001
    EVT_004 -->|triggers_regeneration| DEC_009
    EPIC_001 -->|contains| US_002
    SPEC_001 -->|decomposes_to| US_002
    SPEC_U_002 -->|decomposes_to| US_002
    US_002 -->|validated_by| AC_002
    EPIC_001 -->|refined_by| EVT_005
    EVT_005 -->|proposes_refinement_for| US_001
    SPEC_U_001 -->|grounds_refinement| EVT_005
    CHG_003 -->|produces| DEC_010
    CHG_004 -->|produces| DEC_011
    CHG_004 -->|normalizes| REQ_004
    CHG_005 -->|produces| DEC_012
    CHG_005 -->|normalizes| REQ_004
    SPEC_U_003 -->|traces_to| REQ_EARS_004
    SPEC_U_004 -->|traces_to| REQ_EARS_005
    CHG_002 -->|decomposes_to| EPIC_CHG_002
    EPIC_CHG_002 -->|contains| US_003
    SPEC_U_004 -->|decomposes_to| US_003
    US_003 -->|validated_by| AC_003
    EPIC_CHG_002 -->|contains| US_004
    SPEC_U_003 -->|decomposes_to| US_004
    US_004 -->|validated_by| AC_004
    EPIC_CHG_002 -->|refined_by| CHG_006
    SPEC_U_004 -->|grounds_refinement| CHG_006
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| GAP_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| DEC_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| REQ_002
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| PRD_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| DISC_003
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| SPEC_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| SPEC_U_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| SPEC_U_002
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| REQ_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| EPIC_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| US_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| US_002
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| REQ_EARS_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| EVT_005
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| REQ_EARS_002
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| AC_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| TC_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| QA_001
    EVT_006 -->|"may_impact (SUSPICIOUS: semantic-change-cue)"| AC_002
    EVT_006 -->|triggers_story_staleness| CHG_007
    CHG_007 -->|marks_story_stale| US_002
    EVT_006 -->|produces| DEC_013
```
