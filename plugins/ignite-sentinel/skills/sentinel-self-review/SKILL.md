---
name: sentinel-self-review
description: "Use when an Ignite Sentinel PRD or specs layer needs an adversarial pass before downstream handoff: author the cited skeptical findings and hard-to-reverse decisions that /self-review validates and registers under 2_work/self_review/ — the runtime never rewrites PRD/specs. Trigger on 'review the PRD', 'review the specs', a skeptical pass over generated artifacts, or registering hard-to-reverse decisions, or checking that the lenses of a change agree before its extraction. Not for discovery-stage scrutiny of raw input (use sentinel-scrutiny)."
---

# Sentinel Self-Review

Use this skill to run a skeptical, adversarial review over generated PRD/spec artifacts through the sanctioned `/self-review` channel. You author cited findings; the runtime validates, registers, and traces them. It never rewrites PRD or specs — remediation flows through the owning commands.

## When To Use

After `/specs` has produced `3_deliverables/prd/prd.md` or `specs.md` (the command fails before that), when the BA wants an adversarial pass before handoff: claims without local evidence, PRD/specs drifting from the brief, or decisions taken implicitly that would be expensive to reverse.

## Workflow

1. Read the grounding set the runtime validates against: `3_deliverables/brief/project-brief.md`, `3_deliverables/prd/prd.md`, `3_deliverables/specs/specs.md`, `3_deliverables/specs/units/SPEC-U-*.md`, and `.sentinel/cache/packs/`.
2. Hunt for: statements with no cited basis, divergence between brief and PRD/specs, and hard-to-reverse decisions hiding as assumptions.
3. Write a JSON file (schema below) and run `sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /self-review PROJECT_ID --source PATH`.
4. Report merged gap IDs, skipped duplicates, registered `DEC-*` ids, and the report paths (`2_work/self_review/self_review_report.md` and `decision_register.md`).

## Input Schema

```json
{
  "gaps": [
    {
      "id": "GAP-SELFREVIEW-KPI-BASELINE",
      "lens": "business",
      "severity": "high",
      "question": "Which measured baseline supports the 30% reduction claim in the PRD?",
      "evidence": "reduce processing time by 30%",
      "description": "The PRD states a quantified outcome with no cited baseline or source."
    }
  ],
  "decisions": [
    {
      "id": "DEC-SELFREVIEW-SYNC-CONTRACT",
      "lens": "technical",
      "title": "Nightly batch treated as the authoritative invoice sync",
      "decision": "Specs assume the nightly batch contract; real-time sync is out of scope.",
      "risk": "high",
      "reversibility": "hard-to-reverse",
      "evidence": "The CRM emits invoice updates nightly",
      "consequences": [
        "Real-time status expectations must be renegotiated if this holds.",
        "Downstream specs may need rework if the CRM later exposes a streaming API."
      ],
      "considered_options": [
        { "option": "Real-time sync", "evidence": "The CRM emits invoice updates nightly" }
      ],
      "supersedes": "DEC-SELFREVIEW-SYNC-DRAFT"
    }
  ]
}
```

- `gaps[]` (required, non-empty): the runtime refuses a payload without at least one gap (exit 3, nothing stored), even when you only want to register decisions. Identical rules to `/annotate` — `evidence` must be a verbatim quote from the grounding set or the finding is rejected. Merged entries carry `origin: self-review` and flow through the normal gap lifecycle (new findings turn health `DIRTY`).
- `decisions[]` (optional, alongside the gaps): `id` must start with `DEC-`; `decision` and `evidence` (verbatim quote) are required; `risk` is `low | med | high`; `reversibility` is `easy | moderate | hard-to-reverse | irreversible`; `title` and `lens` are optional. Registered as `DEC-*` nodes with status `pending_review` — visibility for the BA, never auto-approval.
- ADR-grade optional fields (all backwards-compatible — an old payload without them still validates, no migration):
  - `consequences[]` (or legacy singular `consequence`): the trade-offs the decision accepts. **A decision with no stated trade-off is an ADR anti-pattern** — if nothing gets harder, it was not really a decision. Consequences are forward-looking, so they are *not* citation-bound.
  - `considered_options[]`: the alternatives that were on the table, each `{ "option": <label>, "evidence": <verbatim quote> }`. **Every option must be cited** (same verbatim rule as `evidence`) so the choice cannot be relitigated in a later "time-travel" debate; an uncited option is rejected.
  - `supersedes`: a prior `DEC-*` id this decision replaces. Decisions are **immutable** — never edit a registered `DEC-*`; emit a new one that supersedes it (coherente con invalidar-no-borrar). The superseded decision keeps its original register entry and archived source intact; only the back-reference is recorded.

## Sweep protocol (IMP-271)

Follow the sweep protocol (the package's `templates/agent_sweep_protocol.md`; the rules that matter are below). The runtime rejects the whole payload when:

- an `absent` entry is not `AUSENTE: <what> en <where>`, or what it calls absent is in the source;
- `untouched` is not a list of sentences;
- `blocks` is not true or false;
- the payload carries figures (`counts`, `totals`, `summary`, `figures`, `stats`, `metrics`): the runtime counts and writes them in `2_work/agent_sweep_log.md`.

After the merge, ask the BA to record a disposition on each new gap: `/gaps PROJECT_ID --id GAP-X --disposition accepted|rejected|irrelevant --reason TEXT` (`--reason` is required for `rejected` and `irrelevant`).

## Rules

- Evidence or silence: every finding and decision quotes real local text. No quote, no entry.
- The runtime does not rewrite PRD/specs. When a finding is confirmed, remediate upstream and regenerate through the owning command (`/resolve-gaps`, `/specs`).
- The BA stays in control: decisions land `pending_review`; nothing is approved by the agent.
- Local-first: the review runs entirely against local artifacts; no network or external services.
- Immutability: never rewrite a registered `DEC-*` to change its meaning. When a decision changes, author a new one with `supersedes` pointing at the old id; the old entry stays intact.

## Y-Statement (optional short format)

When a full decision record is heavier than the moment warrants, capture the `decision` text as a one-line Y-statement — it forces the trade-off to the surface, which is the ADR discipline in miniature:

> In the context of **\<use case / scenario\>**, facing **\<concern\>**, we decided for **\<option\>** and against **\<alternatives\>**, to achieve **\<quality\>**, accepting **\<downside\>**.

The `and against <alternatives>` clause maps to `considered_options[]` and the `accepting <downside>` clause maps to `consequences[]`; fill those structured fields when you want them cited and traceable, or keep the Y-statement inline when a lightweight note is enough.

## Sufficiency Mode (IMP-259): "what is missing to start tomorrow?"

Run it on a brief v2, before or without a PRD. Use it as an independent pass, not as the author of the brief.

1. **Clean context.** Read only `3_deliverables/brief/project-brief.md` and the sources it cites (`2_work/sources/source_log.md`, `1_sources/`). Do not use the conversation, earlier reviews or your memory of the project.
2. **For every applicable place and every §9 item (`C-NN`)**, ask: could a builder start tomorrow with only this? Classify each:
   - **covered:** enough to start;
   - **missing:** say what text would resolve it (`would_resolve`), and only if that text is not already in the brief;
   - **ambiguous:** quote the vague words verbatim from that place;
   - **contradictory:** quote both places verbatim (`conflicts_with: {place, quote}`).
3. **Each non-covered obstacle carries one question** that the client or the domain can answer, ending with "?".
4. **Write the payload and run the command:**

```powershell
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /self-review PROJECT_ID --sufficiency --source round1.json
```

5. **Report the result:** gaps opened (`GAP-SUF-*`), obstacles that extended an open gap, rejected obstacles with their reason, and the verdict. Repeat the round after answers arrive, until a round reports only covered places.

The runtime rejects a place that does not exist, a quote that is not verbatim, and a `would_resolve` the brief already says. Never edit the brief yourself.

## Crosses Mode (IMP-260b): do the lenses agree?

1. **Read the brief v2** and the rule catalog, the package's `templates/semantic_crosses.json` (under `sentinel/` in a cloned repository, under `lib/sentinel/` in the Claude Code plugin).
2. **For each rule**, look for:
   - a **conflict**: two places that cannot both be true. Quote both verbatim, `a` on the rule's `from` side and `b` on its `to` side.
   - a **missing counterpart**: what `a` states needs something the brief never gives. Quote `a` and name `missing_in`.
3. **Write one `finding`** (what does not fit) and one `question` per cross.

```powershell
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /self-review PROJECT_ID --crosses --source crosses.json
```

4. **Report** the `GAP-XRV-*` gaps opened and the rejected crosses with their reason. Never edit the brief.

## Change coherence (IMP-410): do the lenses of a change agree?

The step runs in `/next --change` after the cross-reads and the new surfaces are decided and before the extraction. The runtime writes `4_changes/CHG-NNN/2_work/coherence/view.md`: the request, the border, the decided surfaces and the harvest, placed at the places of a brief v2, plus `checks.json` with the deterministic IMP-260 checks. Before the cross-reads and new surfaces are decided the command refuses and names the next step.

1. **Read `view.md`**, not the loose request: the places in it are what a quote is checked against (the quotes are checked against the view and must also sit in the request to be linked to it). Read `checks.json` and the rule catalog `templates/semantic_crosses.json` too.
2. **Look for absences as well as contradictions**, rule by rule: a screen with no endpoint, a rule with no step, a role with no screen. A `WARN` of the deterministic checks is a lead, not a question: it opens none by itself, so if one matters, write it as a semantic cross with its quotes.
3. **Report crosses** exactly as in Crosses Mode (the format is under `## Formato`). Transcribe what the BA confirms; never draft a cross for them. A view the BA read and found nothing in is `{"crosses": []}`.
4. **Record or waive**:

```powershell
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /self-review PROJECT_ID --crosses --change CHG-NNN --source crosses.json
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /self-review PROJECT_ID --crosses --change CHG-NNN --skip --reason "WHY"
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /self-review PROJECT_ID --crosses --change CHG-NNN
```

The last one only refreshes the view and reports the checks. A rejected cross rejects the whole file and writes nothing: fix the quote or the rule and run again. Accepted crosses open `GAP-XRV-*` questions; one that an earlier decision of the change already answers is born `PRE_DECIDED` for the BA to confirm (`/gaps --change --id --accept-prior`). `--skip` needs `--reason`: without a reason there is no waiver. A change that moves after the reading makes it stale.

## Formato

The example below is parsed in the test suite against the rule catalog and the places of the lens view, so what you copy is what the runtime accepts. It carries one `missing` (a screen of the border without an endpoint) and one `conflict` (a rule of 2.2 against a story of 3.2); each quote is verbatim from the view.

```sentinel-example kind=coherence-crosses
{
  "crosses": [
    {
      "rule": "cross_d_design_technical",
      "kind": "missing",
      "a": {"place": "4.1", "quote": "pantalla — Bandeja de aprobaciones"},
      "missing_in": "5.7",
      "finding": "La bandeja nueva no tiene un endpoint que liste las altas pendientes.",
      "question": "¿Qué endpoint alimenta la bandeja de aprobaciones?"
    },
    {
      "rule": "cross_b_business_product",
      "kind": "conflict",
      "a": {"place": "2.2", "quote": "La jefa de Compras no puede aprobar un alta que cargó ella misma."},
      "b": {"place": "3.2", "quote": "Como jefa de Compras quiero ver las altas pendientes en una bandeja para aprobarlas o rechazarlas."},
      "finding": "La historia deja a la jefa aprobar cualquier alta pendiente y la regla le prohíbe aprobar las que cargó ella.",
      "question": "¿La bandeja de la jefa oculta las altas que cargó ella misma?"
    }
  ]
}
```

## Agentic Spirit (applies to every proposal you author)

- **Citation rejection loop:** when the runtime rejects a citation, never paraphrase the quote to make it pass. Re-read the source and shorten to the exact verbatim substring (typos included; never translate or normalize), or drop the finding. Evidence or silence applies to your proposals too.
- **Severity rubric** (when your payload carries `severity`): does it block understanding the scope? `critical`/`high`. Does it invalidate downstream decisions (brief, specs, backlog)? `high`. Is it a refinement the BA can safely defer? `medium`/`low`. Critical/high open gaps block maturity — assign severity for the lifecycle, not for emphasis.
- **Project language:** write client-facing text (`question` fields, narrative paragraphs) in the workspace's `project_language` (`sentinel.config.yaml`); citations always stay verbatim in their original language.
- **Focus first:** in large workspaces, run `/retrieve PROJECT_ID --query "TOPIC" --workflow WORKFLOW --write-pack` and work from the focus pack instead of reading all of `1_sources/` into context.
