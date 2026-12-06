---
description: Process a client or domain response to discovery gaps.
argument-hint: PROJECT_ID --source PATH [--change CHG-NNN]
---

# Ignite Resolve Gaps

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID` and `--source PATH` from:

```text
/resolve-gaps PROJECT_ID --source PATH
/resolve-gaps PROJECT_ID --source PATH --change CHG-NNN
```

Run from the repository root:

```powershell
python -m sentinel /resolve-gaps PROJECT_ID --source PATH
python -m sentinel /resolve-gaps PROJECT_ID --source PATH --change CHG-NNN
```

The runtime applies the governed closure matrix per gap: a substantive answer over a confirmed gap marks it `CLOSED`; a substantive answer still pending confirmation becomes `ANSWERED`; a vague or partial answer becomes `PARTIALLY_CLOSED`; an unusable answer stays `OPEN`. A vague answer never closes a gap even if it is flagged confirmed. Prefer an EARS reformulation for functional gaps as they close, and report the knowledge metabolism the closure triggers (validated assumptions, recalculated certainty, staleness). Return closed, answered, partially closed, and still-open gap IDs plus the gap resolution report path.

With `--change CHG-NNN` (IMP-382) the answers apply to that change's gaps. When GAP-SCOPE closes with a valid `Borde:` block (one line per surface, `zone | type | name`, indented under `- Borde:`; zones `nuevo`, `adyacente`, `preservado`; types `pantalla`, `proceso`, `endpoint`, `dato`, `rol`, `integracion`, `regla`), Sentinel confirms the border and opens the lens round scoped by the surface types: with no `pantalla` in the border there are no design or frontend checks. One bad line rejects the whole file and nothing is written. A change gap can also close with `Motivo de cierre: by_baseline` (IMP-384): the answer is confirmed, `Evidencia o referencia` holds a backticked `00_raw/` path followed by a quote of 20 or more characters that appears literally in that file, and the file is not a change note. Otherwise the gap stays `ANSWERED` with a finding. `by_baseline` never closes a gap outside a change. In a change, an answer phrased as EARS ("el sistema debe" / "the system shall") needs a `- Delta:` line (`ADDED`, `MODIFIED`, `REMOVED` or `UNCHANGED`, declared by the BA) to close, except GAP-SCOPE; without a valid Delta it stays `ANSWERED` with a proposal. Closed EARS answers become REQ-EARS rows in `02_requirements/CHG-NNN/requirements.md`; re-answering a gap updates the Delta in place or moves reworded rows to a superseded table. Plain prose needs no Delta. Every confirmed EARS answer of a change also needs a `- Superficie:` line (IMP-396) naming one or more surfaces of the confirmed border, separated by `;` (also in the scope round, against the border that GAP-SCOPE closes with in the same file); without it, or with a name that is not in the border, the answer stays `ANSWERED` and the result lists it in `surface_findings` with a proposal and the border. A border surface name cannot contain `;`.

The resolution record is an event: in a project (without `--change`) the result prints `event_id` (`EVT-nnn`), not `change_id` (breaking for JSON readers since 0.44.0); with `--change` (since 0.50.0) it prints `event_id` (`EVT-nnn`) and `change_id` (the change, `CHG-nnn`). `CHG-nnn` is only a change (opened with `/ingest --change`). `resolution_id`, `refinement_id` and `last_change_id` were removed in 0.51.0: read `event_id` / `last_event_id`. A `### GAP-FEEDBACK-nnn` heading is answered with `/implementation-feedback PROJECT_ID --source FILE`, not here. If a new answer differs from the rules in force (fewer, the same count or more; a word-for-word repeat changes nothing), nothing is paired by position: Sentinel opens `GAP-COV-*` (replace or complement, `Option: A|B`) and the old rules stay in force until it is answered. The same holds for a re-answer inside one change (since 0.52.0, never judged by count). A re-answer while the question is open refreshes it (newest rows named, the earlier pending answer named as a draft that A retires and B keeps) and the result lists it under `coverage_questions`. In a change (change on change), the same question opens when the answer differs (the same count, more, fewer or prose) from the EARS rules an earlier change or the project has in force for that question; an identical answer asks nothing, and a `Delta: MODIFIED` row whose question has no earlier rules that reaches no single project rule is listed in `modified_unlinked`. In a change written in English, the border block accepts `Border:` with `new | adjacent | preserved` and `screen | process | endpoint | data | role | integration | rule`.
