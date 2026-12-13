# Appendix: integrations (Codex, Kilo Code, Claude Code)

**Who this is for.** IT staff, administrators, integrators, and the person who sets Sentinel up for a team. A BA who only wants to work does not need this appendix: [Install](02-install.md) and [Your first project](03-first-project.md) are enough. Here you find how Sentinel appears inside each AI tool, what the skills are, how the Claude Code plugin is installed, pinned and updated, and how to connect an MCP client. This appendix is more technical than the rest of the guide. The request in chat still comes first.

**Tell the assistant:** "Which Sentinel skill would you use to process the client's answers, and which command does it run?"

**What it does:** it answers from the skills catalog below (here, `sentinel-gap-response`, which runs `/resolve-gaps`). To check that the tool itself is wired up, tell it: "Run the Ignite Sentinel doctor and tell me if anything is missing."

## Contents

- **Skills:** [Skills catalog](#skills-catalog) · [How skills work](#how-skills-work) · [Catalog at a glance](#catalog-at-a-glance) · [Before a project exists](#before-a-project-exists) · [Discovery](#discovery) · [Define](#define) · [Specify](#specify) · [Backlog and delivery](#backlog-and-delivery) · [Verify and report](#verify-and-report) · [Every stage](#every-stage) · [Which skill writes the input file](#which-skill-writes-the-input-file)
- **Kilo Code:** [Using Sentinel on Kilo Code](#using-sentinel-on-kilo-code) · [Kilo Code: what you get](#kilo-code-what-you-get) · [Kilo Code: first 10 minutes](#kilo-code-first-10-minutes) · [Commands in Kilo](#commands-in-kilo) · [Kilo Code agents](#kilo-code-agents) · [Skills in Kilo](#skills-in-kilo) · [What Kilo enforces](#what-kilo-enforces) · [Kilo Code: limits to know](#kilo-code-limits-to-know) · [Kilo Code: troubleshooting](#kilo-code-troubleshooting) · [Why a clone and not a plugin](#why-a-clone-and-not-a-plugin)
- **Codex:** [Using Sentinel on Codex](#using-sentinel-on-codex) · [Codex: what you get](#codex-what-you-get) · [Codex: first 10 minutes](#codex-first-10-minutes) · [Skills you will meet most](#skills-you-will-meet-most) · [Codex: what is enforced](#codex-what-is-enforced) · [Codex: limits to know](#codex-limits-to-know) · [Plugin: not supported](#plugin-not-supported) · [If Codex is unavailable](#if-codex-is-unavailable) · [Codex: troubleshooting](#codex-troubleshooting)
- **Claude Code (clone):** [Using Sentinel on Claude Code](#using-sentinel-on-claude-code) · [Claude Code: first 10 minutes (clone)](#claude-code-first-10-minutes-clone) · [Claude Code: commands](#claude-code-commands) · [Claude Code: skills](#claude-code-skills) · [What the hook enforces](#what-the-hook-enforces) · [Claude Code: memory](#claude-code-memory) · [Local MCP server (optional)](#local-mcp-server-optional) · [Claude Code: limits to know](#claude-code-limits-to-know) · [Claude Code: troubleshooting](#claude-code-troubleshooting)
- **Claude Code plugin:** [Claude Code plugin](#claude-code-plugin) · [Install](#install) · [First run](#first-run) · [Plugin: what you get](#plugin-what-you-get) · [Versions and channels](#versions-and-channels) · [MCP server (optional)](#mcp-server-optional) · [Plugin on Codex and Kilo Code](#plugin-on-codex-and-kilo-code) · [Do not edit the plugin by hand](#do-not-edit-the-plugin-by-hand)
- **Quick reference:** [Typing commands on each tool](#typing-commands-on-each-tool) · [MCP](#mcp)

## Skills catalog

Skills are short, written playbooks that tell an AI agent how to do one Sentinel job well: how to read the evidence, which command to run, what the command accepts, and what to report back. This section lists all 27 skills, grouped by the stage of the project where you need them. Read it if you want to know what the agent is doing behind a chat request, or which skill to ask for by name.

You do not need to memorise skill names. In Claude Code, Codex and Kilo Code the agent loads the right skill from the wording of your request ("the client answered the gaps" loads `sentinel-gap-response`). The names matter when you want to be explicit, and when you read a log.

## How skills work

- **One source, three generated copies.** The 27 skills are written once under `.codex/skills/`. That folder is the canonical source, not a place any agent reads. `python -m sentinel.adapters` copies it into the folders the surfaces actually load (`--help` prints its options and writes nothing; see the box below). `.agents/skills/` and `.claude/skills/` are byte-for-byte copies. The plugin's copy (`plugins/ignite-sentinel/skills/`) changes one thing: each line that runs `python -m sentinel` is rewritten to run the plugin's own launcher through its Python finder. The rest of the skill text is identical everywhere.
- **Skills never edit governed artifacts.** The gaps, brief, specs and backlog files change only through Sentinel commands. A skill prepares the input (often a small JSON file with verbatim quotes from your evidence), runs the command, and reports what the command accepted and rejected. If the command rejects a citation, the agent shortens it to the exact quote or drops the finding; it never paraphrases to get past the check.
- **The runtime is the judge.** The agent proposes, the command validates and records, and you decide. Nothing a skill produces closes a gap or approves a decision by itself.
- **Skills drive the same commands you can type.** Every command a skill runs is documented in the [command reference](16-command-reference.md).

The generator takes one option, `--plugin` (regenerate only the marketplace and the plugins under `plugins/`); with no option it regenerates everything. This is the real output of `--help`: it prints help and writes nothing.

```text
usage: python -m sentinel.adapters [-h] [--plugin]

Regenerate the command, skill and plugin mirrors from their canonical sources.

options:
  -h, --help  show this help message and exit
  --plugin    regenerate only the Claude Code marketplace and the plugins
              under plugins/
```

Never edit a mirror by hand: the next run overwrites it, and in a clone `/doctor` fails on a difference.

### Where skills appear on each surface

| Surface | Where the skills load from | How you use them |
| --- | --- | --- |
| Claude Code, clone | `.claude/skills/` | The agent auto-triggers a skill from your request. Ask for one by name if you like. |
| Claude Code, plugin | The plugin's skills, prefixed with the plugin name (for example `ignite-sentinel:sentinel-views`) | Same behaviour. Use the plugin or the clone, not both, or skills load twice. |
| Codex | `.agents/skills/` | Auto-trigger, or name the skill: "Use sentinel-maturity and tell me why the project is blocked." |
| Kilo Code | `.agents/skills/` | Auto-trigger, or name the skill in chat. |
| Plain terminal | None | Skills are agent playbooks. In a terminal you run the commands yourself, and you write the JSON inputs by hand or with any agent. |

Setup and daily use per surface: [Kilo Code](#using-sentinel-on-kilo-code), [Codex](#using-sentinel-on-codex), [Claude Code](#using-sentinel-on-claude-code). The plugin channel is in [Claude Code plugin](#claude-code-plugin).

### Human-only skill

One skill, `sentinel-privacy-local-first`, is marked human-only (`disable-model-invocation: true`). The agent does not load it on its own; you invoke it deliberately. That marker is a Claude Code feature. In Codex and Kilo Code the skill can still trigger by itself, which is harmless. In a clone the privacy rules are always on, because `AGENTS.md` and `CLAUDE.md` carry them. The plugin ships neither file, so a plugin user does not get those always-on instructions. What a plugin user gets instead: the runtime enforces the core rules itself (memory stays local to the workspace, export goes only through audited commands, the backlog privacy scan runs), and the skills that touch client material carry a short local-first rule of their own (for example `sentinel-command-router`, `sentinel-intake-triage` and `sentinel-brownfield-harvest`). The other 26 skills are model-invocable.

### The proposal pattern

Seven skills share one shape, the proposal channel: `sentinel-annotate`, `sentinel-challenge`, `sentinel-scrutiny`, `sentinel-assume`, `sentinel-compose`, `sentinel-backlog-refine` and `sentinel-self-review`. The agent writes a JSON file in which every item carries a verbatim quote from your evidence. The matching command checks every quote against the files, merges what passes with an `origin` tag (so you can see who proposed it), and lists what it rejected and why. You review and decide.

## Catalog at a glance

| Stage | Skills |
| --- | --- |
| Before a project exists | `sentinel-intake-triage` |
| Discovery | `sentinel-discovery`, `sentinel-brownfield-harvest`, `sentinel-annotate`, `sentinel-challenge`, `sentinel-scrutiny`, `sentinel-assume`, `sentinel-gap-response`, `sentinel-sync`, `sentinel-domain-request` |
| Define | `sentinel-maturity`, `sentinel-project-brief`, `sentinel-release-split`, `sentinel-prototype-trace`, `sentinel-prototype-manual` |
| Specify | `sentinel-specs`, `sentinel-compose`, `sentinel-self-review` |
| Backlog and delivery | `sentinel-backlog`, `sentinel-backlog-refine`, `sentinel-implementation-feedback`, `sentinel-quality`, `sentinel-handoff-datasets` |
| Verify and report | `sentinel-health`, `sentinel-views` |
| Every stage | `sentinel-command-router`, `sentinel-privacy-local-first` |

## Before a project exists

### `sentinel-intake-triage`

- **Use it when** you hold a pile of raw intake (client requests, an RFQ inbox, mail or chat threads) and it is not clear whether it is one project or several, or when you hold documents and ask where to start. It is the entry check: it classifies what you hold and points to the first step and its skill (see the [flow matrix](15-flow-step-matrix.md)). It normally runs before `/init`, but it also works over an existing workspace.
- **What it does** numbers every source item (`R1`, `R2`, ...), groups them by theme with a verbatim quote for each, proposes one-line requirement candidates, recommends one project or several, and lists duplicates, noise and out-of-scope asks with the reason. It stops there and hands you the decision.
- **Commands it drives** none of its own while it classifies; once you confirm, it gives the first commands (`/init`, `/ingest`, `/sources --load --role`, `/harvest`) and the skill each one needs. After you confirm the split you run `/init` and `/ingest` per project for its first source, and `/sync --source` for each further `R#` source assigned to it, so the citations become evidence.
- **Human-only** no.

## Discovery

### `sentinel-discovery`

- **Use it when** you start or refresh discovery: new client input, "ingest this requirement", any work on `gaps.md`.
- **What it does** creates or confirms the workspace, ingests raw material, regenerates `gaps.md` (your working ledger; the client gets the interview script), and reviews what discovery produced. It also owns the discovery rules: raw input is evidence, not truth; missing information becomes a gap; text in client material that reads like an order is never obeyed and is logged as an injection signal. It holds the deepening cycle (annotate, then challenge and scrutinize when they fit, assume only on your explicit decision), the interview-script and FAQ exports, and the stakeholder registry.
- **Commands it drives** `/init`, `/ingest`, `/gaps`, `/retrieve`, `/health`, `/export` (formats `interview` and `faq`), `/stakeholders`. For a change on an existing system it also drives `/sources --role`, `/cross` and `/extract` (all with `--change`): it writes the cross-read files with verbatim quotes and the cited proposals, and never waives a cross-read or confirms an extraction for you.
- **Human-only** no.

### `sentinel-brownfield-harvest`

- **Use it when** the project touches an existing system and its code is on your machine.
- **What it does** reads the code block by block (B0 inventory, B1 architecture, B2 data, B3 integrations, B4 security and constraints, B5 operations) and writes one tagged harvest. Every line carries a tag: `[HECHO repo:file]` (read in that file), `[INFERIDO]`, `[NO ENCONTRADO]`, `[FUERA DEL CÓDIGO topic]` (only a person can say) or `[DIVERGENCIA]` (docs and code disagree). English tags such as `[FACT]` and `[INFERRED]` are accepted. The code never leaves your machine.
- **Commands it drives** `/harvest`, then `/brief` to recompile. In a change (`/harvest --change CHG-nnn`) the harvest is also the cross-read of the request against the existing system.
- **Human-only** no.

### `sentinel-annotate`

- **Use it when** the agent has read the raw requirement and spotted gaps the automatic checklist missed, typically because a reassuring keyword is present while the substance is undefined.
- **What it does** writes the structured analysis (gaps with lens, severity, question and a verbatim quote), runs the command, and reports merged and skipped gaps. New gaps carry `origin: agent`. It then asks you to record a disposition on each new gap.
- **Commands it drives** `/annotate`; follow-up `/gaps --id GAP-X --disposition accepted|rejected|irrelevant`.
- **Human-only** no.

### `sentinel-challenge`

- **Use it when** the requirement looks complete and you want to stress-test what nobody said.
- **What it does** runs elicitation techniques per lens: four by default (pre-mortem, role-play, assumption inversion, jobs-to-be-done forces) and three opt-in (red/blue team, first principles, stakeholder round-robin). The pre-mortem classifies imagined failures as Tiger, Paper Tiger or Elephant so you spend effort where it matters. Findings merge with `origin: challenge` and a `challenge_report.md` is written.
- **Commands it drives** `/challenge`.
- **Human-only** no.

### `sentinel-scrutiny`

- **Use it when** you want a systematic pass across the lenses against the raw input plus domain context, or a pre-flight check of what a coding agent would be missing.
- **What it does** three modes. Default scrutiny finds unstated assumptions, contradictions, mentions without detail and domain conflicts. `--mode implementability-probe` is a per-requirement-unit pass (every finding anchors to an `RU-*`) that says what is missing to implement it. `--mode anchors` reviews a brief v2 line by line, checking that each cited source really supports the sentence (holds, says less, says the opposite) and opens `GAP-ANC-*` gaps.
- **Commands it drives** `/scrutinize` (optional `--lens`).
- **Human-only** no.

### `sentinel-assume`

- **Use it when** you decide to move forward over a gray area on purpose, with an owner and a risk attached. The agent never proposes this on its own initiative.
- **What it does** registers governed assumptions: each has a lens, a human owner, a risk, an optional uncertainty and a verbatim basis. High risk with high uncertainty shows "test before advancing" (a signal, not a block), and the runtime may suggest the cheapest test. An assumption is never evidence.
- **Commands it drives** `/assume`.
- **Human-only** no.

### `sentinel-gap-response`

- **Use it when** a client or domain owner returns answers to the gaps, or when you want to work gaps live in chat.
- **What it does** runs the closure and explains the result: only a substantive answer with a confirmed (or not-applicable) decision closes a gap; a vague answer such as "TBD" stays partially closed. It reports what the closure moved (assumptions validated or invalidated, artifacts now stale) and plans question rounds with `/gaps --top N`. Its grill mode asks one gap per turn, drafts the response file, and closes everything with one `/resolve-gaps` at the end. A cited candidate option is never an answer.
- **Commands it drives** `/resolve-gaps`, `/gaps` (`--top`), `/maturity`, `/status`, `/export` (interview).
- **Human-only** no.

### `sentinel-sync`

- **Use it when** new information arrives after discovery (meeting notes, a client mail, a design update, a late blocker, a new version of a document) and must become a traceable change instead of silent scope creep.
- **What it does** registers the change with an impact report, detects new or modified sources by content hash, and, with `--digest`, extracts proposed answers, decision candidates, new gaps and assumption contradictions from unstructured text. The digest proposes and routes; it applies nothing. It also manages the source registry: when a known file arrives with new content it asks you which version governs, and never assumes the newest one does.
- **Commands it drives** `/sync` (with `--digest`), `/sources`, `/retrieve`, `/reindex`, `/health`.
- **Human-only** no.

### `sentinel-domain-request`

- **Use it when** Technology, Design, Quality, Frontend or Backend must deepen the analysis from the brief.
- **What it does** generates a cited request per domain that tells the domain team what to document. It does not do their analysis. It also manages a request's life (`active`, `answered`, `closed`, `obsolete`), and reminds you that delivered packs should carry `when_to_read:` frontmatter and one owner per fact.
- **Commands it drives** `/context-request` (`--domain`, or `--id CTX-NNN --status ...`).
- **Human-only** no.

## Define

### `sentinel-maturity`

- **Use it when** you ask "is this ready for specs?" or a downstream command was blocked by maturity.
- **What it does** runs the check and reads the report: gap closure rate, maturity score and trend, requirement quality, where maturation stalls, and the development readiness matrix (16 areas and a per-unit table of what is confirmed, deferred to a domain pack, or open). It offers the next move as options, not one directive: chase blocking gaps, raise a context request, validate an assumption first, or proceed.
- **Commands it drives** `/maturity`, with `/resolve-gaps` and `/context-request` as remedies. In a workspace that only holds changes it refuses, writes nothing and points to `/status --change` and `/next --change`.
- **Human-only** no.

### `sentinel-project-brief`

- **Use it when** discovery is stable and you generate or refresh the project brief, or when a pending place or a gate needs explaining.
- **What it does** confirms the brief settings with you (profile, genesis, validation direction, brief version), runs `/brief`, and reads the result: the per-section readiness, the compile report (which places are waiting on a client gap and which on domain context), and the three gates (brief coverage, unit implementability, specification self-correction). It never applies the settings proposal on its own and never writes the brief body. New projects use brief v2, so until profile and genesis are confirmed the blocking `GAP-BRIEF-PROFILE` stays open and `/specs` refuses.
- **Commands it drives** `/status`, `/maturity`, `/brief`, `/validate`.
- **Human-only** no.

### `sentinel-release-split`

- **Use it when** a brief v2 may be too big for one release and you want a release series.
- **What it does** reads the assessment, walks the release split model (criteria written before cutting, core and variations, the shared base, contracts as named nodes, releases with a closing check, sketches, inheritance of open gaps) and writes the proposal JSON. It helps you get the partition green, and then guides derivation per release, moving a unit between releases, and closing a release. Confirming, moving and closing need the names of the BA and the technical team; the agent never supplies them.
- **Commands it drives** `/split` (`--assess`, `--propose`, `--confirm`, `--move`, `--close`), then `/specs`, `/backlog`, `/status` with `--release rN`.
- **Human-only** no.

### `sentinel-prototype-trace`

- **Use it when** an HTML prototype is ingested and inventoried and you want to know what each screen element stands on.
- **What it does** walks one screen per pass, in the surface's browser when there is one, and traces each element to its data, contract and rule against the brief. Each element is graded established, inferred, unsupported or demo. It checks the four states (ideal, empty, loading, error) and common prototype defects, and asks at most four questions per pass. If it cannot open the screen it says so (`executed: false`) and traces only what the inventory and the brief state.
- **Commands it drives** `/prototype --inventory` (first), then `/prototype --trace`.
- **Human-only** no.

### `sentinel-prototype-manual`

- **Use it when** you want the user manual of an ingested prototype.
- **What it does** writes, screen by screen, what the user does, citing interface elements as placeholders such as `{{S2-E06}}` so the runtime injects the real words. A screen it cannot describe from the inventory stays without a manual and shows as a hole in the view.
- **Commands it drives** `/prototype --inventory`, `/prototype --manual`, `/view --artifact prototype-manual`.
- **Human-only** no.

## Specify

### `sentinel-specs`

- **Use it when** a mature brief is ready and you generate or review the PRD and the specification layer.
- **What it does** runs `/specs` and reads what it produced: the human PRD, the compact `specs.md` index and the bounded `SPEC-U-*` execution units. It explains foundation-drift warnings and summarises the per-unit delta report after a regeneration. PRD content is quoted from raw input; with no signal a section stays pending. A non-goal is added by closing a gap as not applicable, never by editing the PRD.
- **Commands it drives** `/maturity`, `/specs` (and `--release rN` for a series), `/trace`.
- **Human-only** no.

### `sentinel-compose`

- **Use it when** the generated PRD is accurate but thin and you want better narrative that is still backed by evidence.
- **What it does** writes agent-authored paragraphs, each with verbatim citations, and merges them into the PRD as an `Agent Composition` block tagged `origin: agent`. Blocks aimed at a still-pending section, or with citations that are not verbatim, are rejected. On a later `/specs` regeneration only still-valid blocks are reapplied.
- **Commands it drives** `/compose` (after `/specs`), and `/compose --change CHG-NNN` onto the PRD of a change.
- **Human-only** no.

### `sentinel-self-review`

- **Use it when** you want an adversarial pass before handoff. It has three modes.
- **What it does** the default mode reviews the PRD and specs: cited skeptical gaps (`origin: self-review`) and hard-to-reverse `DEC-*` decisions, registered for your review without rewriting anything. `--sufficiency` runs on a brief v2 alone, from a clean context, and answers "could a builder start tomorrow?" place by place, opening `GAP-SUF-*` gaps; repeat the round after answers arrive. `--crosses` checks that the lenses of the brief agree and opens `GAP-XRV-*` gaps.
- **Commands it drives** `/self-review` (`--sufficiency`, `--crosses`).
- **Human-only** no.

## Backlog and delivery

### `sentinel-backlog`

- **Use it when** you turn specs into the backlog and operate it: generate, order, change story status, rebuild the board.
- **What it does** runs `/backlog` and explains the result: one vertical story per confirmed spec unit, concrete enabler epics only when justified, the slice plan (enablers first, then waves), the readiness pack for downstream agents, and the acceptance-criteria freeze that happens when a story becomes Ready. It governs the story lifecycle and the board, and reminds you that a status change is made only with `/story-status`.
- **Commands it drives** `/maturity`, `/backlog` (`--with-task-seeds`, `--story-format`, `--release rN`), `/backlog-status`, `/story-status`, `/implementation-feedback`, `/quality`, `/trace`, `/health`.
- **Human-only** no.

### `sentinel-backlog-refine`

- **Use it when** a story is too big, two should merge, one is missing, or an enabler candidate appeared.
- **What it does** writes cited refinement proposals (`reslice`, `split-story`, `merge-stories`, `missing-story`, `enabler-candidate`) and merges them as an agent overlay for you to review. Nothing is rewritten automatically.
- **Commands it drives** `/refine-backlog`, and `/refine-backlog --change CHG-NNN` over the stories of a change.
- **Human-only** no.

### `sentinel-implementation-feedback`

- **Use it when** a planning, implementation or testing agent hits a blocker in a story: a new dependency, a gap, an acceptance criterion that cannot hold, or a surface no story covers.
- **What it does** gives that agent a small contract: report the finding with evidence through the command, never patch the story. Accepted findings are traced, a gap-type finding opens `GAP-FEEDBACK-*`, affected stories may be marked Stale, and open findings can block a story's Done.
- **Commands it drives** `/implementation-feedback` (a story of a change needs no flag: its units are checked against that change).
- **Human-only** no.

### `sentinel-quality`

- **Use it when** the backlog exists and you want test cases and a readiness audit.
- **What it does** generates test cases traced to stories and the backlog readiness audit (INVEST, slicing, acceptance coverage, dependencies). Findings are Definition-of-Ready warnings by default; strict gates are an opt-in.
- **Commands it drives** `/quality` (and `--override` with cited decisions when you proceed on purpose), `/quality --change CHG-NNN` for the stories of one change (its own folder and verdict), `/trace`, `/health`.
- **Human-only** no.

### `sentinel-handoff-datasets`

- **Use it when** a developer handoff needs realistic sample data to exercise the specs and stories.
- **What it does** generates synthetic CSV, JSON or SQL files whose shape comes from the governed specs and whose values are invented. Everything lands under `3_deliverables/synthetic`, is marked `SYNTHETIC — not evidence`, and is git-ignored and disposable. It is never cited and never traced, and `/validate` flags any citation to it.
- **Commands it drives** none. It is skill-only.
- **Human-only** no.

## Verify and report

### `sentinel-health`

- **Use it when** you ask whether the workspace is healthy, a verdict is `DIRTY`, validation warns, or before handoff, or when you ask to turn on semantic memory.
- **What it does** runs the checks and explains the remedy as a ladder: regenerate through the owning command, add context upstream and reindex, or record a cited override when you proceed on purpose. It detects hand edits of governed files and never "fixes" them by editing back. The non-blocking blocks (semantic quality, cross-artifact consistency, question quality, standards coverage) are maturity lenses, not gates.
- **Commands it drives** `/health`, `/trace`, `/validate` (`--override`), `/doctor`, `/setup`. `/setup --semantic-memory` is the one command that can download (about 512 MB, one pinned model). The skill runs it only when you ask for it, and Kilo Code asks you before it runs.
- **Human-only** no.

### `sentinel-views`

- **Use it when** you ask for project or portfolio status in plain words, "show me the dashboard", or "open the PRD view".
- **What it does** generates and explains the read-only HTML pages: the portfolio dashboard and the per-artifact views (gaps, brief, PRD, specs, backlog, readiness, release guide, diagrams, and the prototype views). The readiness view answers "what is missing, and from whom?". Views never change a workspace; corrections go through `/sync` or `/resolve-gaps`. It suggests where to start across workspaces and runs no follow-up command without asking.
- **Commands it drives** `/dashboard` (`--theme`, `--open`), `/view`.
- **Human-only** no.

## Every stage

### `sentinel-command-router`

- **Use it when** you type a chat command such as `/init PROJECT_ID`, `sentinel /health PROJECT_ID` or `ignite /status PROJECT_ID` and want it executed from chat.
- **What it does** parses the command, runs it with `python -m sentinel` (or the repo launcher when `python` is missing), summarises the result, and routes to the skill of that stage to interpret it. It leads `/status` with the verdict and never calls a workspace ready unless the verdict is `READY`. If the chat UI swallows a slash command, send it with the `sentinel` prefix.
- **Commands it drives** every command in the registry. See the [intent map](16-command-reference.md#intent-map).
- **Human-only** no.

### `sentinel-privacy-local-first`

- **Use it when** you want the full local-first rule set or an export checklist: source of truth in versionable workspace files, retrieval memory local to the workspace, no remote MCP, vector database or embedding service for client content, and export only through audited commands.
- **What it does** is a deliberate reference. In a clone the non-negotiable rules are always on in `AGENTS.md` and `CLAUDE.md`; the plugin ships neither file (see [Human-only skill](#human-only-skill)).
- **Commands it drives** `/export` as the audited way out.
- **Human-only** yes. Invoke it on purpose; it does not auto-load.

## Which skill writes the input file

| Command | You or the agent | Skill |
| --- | --- | --- |
| `/annotate`, `/challenge`, `/scrutinize`, `/assume`, `/self-review`, `/compose`, `/refine-backlog`, `/implementation-feedback` | The agent writes the JSON from your evidence. You review the result. | the matching skill |
| `/harvest` | The agent writes the tagged Markdown from the code. | `sentinel-brownfield-harvest` |
| `/split --propose`, `/prototype --trace`, `/prototype --manual` | The agent writes the JSON. | `sentinel-release-split`, `sentinel-prototype-trace`, `sentinel-prototype-manual` |
| `/resolve-gaps` | The client answers `gaps.md`, or the agent drafts the answers you confirm. | `sentinel-gap-response` |
| `/setup --semantic-memory` | No input file: you ask for it. The command checks every downloaded file. | `sentinel-health` |
| `/split --confirm`, `--move`, `--close` | You supply the BA and technical-team names and the evidence. | `sentinel-release-split` |

**Next, for skills:**

- Worked examples that use these skills end to end: [Scenarios](11-scenarios-project.md).
- Every command and flag: [Command reference](16-command-reference.md).
- Typing commands in chat, and the intent map: [Command reference](16-command-reference.md#intent-map).
- Per-surface setup: [Kilo Code](#using-sentinel-on-kilo-code), [Codex](#using-sentinel-on-codex), [Claude Code](#using-sentinel-on-claude-code).
- The writing conventions for skills (maintainers): [Skill authoring checklist](references/skill-authoring-checklist.md).

## Using Sentinel on Kilo Code

This section explains how Ignite Sentinel appears inside Kilo Code (the VS Code extension): the slash commands, the agents, the skills, what Kilo itself refuses to do, and what to do when something does not work. Read it after [installing](02-install.md#path-d-kilo-code-clone) if Kilo Code is your surface.

Sentinel on Kilo Code runs from a **clone** of the repository. Kilo has no Sentinel plugin and none is supported (see [Why a clone](#why-a-clone-and-not-a-plugin)).

## Kilo Code: what you get

| Piece | Where it lives | What it does |
|-------|----------------|--------------|
| Slash commands | `.kilo/commands/` | One file per Sentinel command. Typing `/ingest ALTA_PROV --source ../compras/note.md` runs the CLI from the repository root. `/sentinel /COMMAND ...` is the fallback when a name clashes with a Kilo command. |
| 7 agents | `.kilo/agents/` | Modes for the main stages: `sentinel-discovery`, `sentinel-maturity`, `sentinel-specs`, `sentinel-backlog`, `sentinel-quality`, `sentinel-sync`, `sentinel-health`. |
| 27 skills | `.agents/skills/` (generated) | The model-facing guidance behind each stage. Kilo loads this folder by default. |
| Permission rules | `kilo.jsonc`, `.kilocodeignore` | Protect governed artifacts and pre-approve the Sentinel CLI, except `/setup`, which asks first. |

All of it calls the same CLI as every other surface: `python -m sentinel /command ...`. Everything below the chat is identical on Claude Code, Codex and a terminal.

## Kilo Code: first 10 minutes

1. Open the repository folder in VS Code and Kilo Code chat.
2. `/doctor` should end with `PASS`.
3. Save your request as `../compras/request.md` (to try the example project, copy `tests/fixtures/inc9b/request_alta_en.md` from the repository to that path), then create a project and ingest it:

   ```text
   /init ALTA_PROV
   /ingest ALTA_PROV --source ../compras/request.md
   /next ALTA_PROV
   ```
4. A new project uses brief v2, so confirm its profile and genesis once before specs: `/brief ALTA_PROV --profile UI,API --genesis greenfield`. Until you do, `GAP-BRIEF-PROFILE` is open and `/specs` refuses. [Your first project](03-first-project.md) walks through this.

You can also describe what you need: "The client answered the gaps in ../compras/answers.md, process them for ALTA_PROV." Kilo picks the matching command or agent, runs it and summarizes the result and the next step.

## Commands in Kilo

Every command in the [command reference](16-command-reference.md) has a file in `.kilo/commands/`. If Kilo intercepts a name, write it as `/sentinel /init ALTA_PROV`. If a command cannot run in chat at all, use the VS Code terminal: `python -m sentinel /health ALTA_PROV`.

When Windows cannot resolve `python`, the launcher finds one: `powershell -ExecutionPolicy Bypass -File installers/sentinel.ps1 /health ALTA_PROV`. Use that exact form (or `pwsh ...`, or `sh installers/sentinel.sh ...` on macOS and Linux): it is the one `kilo.jsonc` pre-approves. A shorter form such as `.\installers\sentinel.ps1` also runs the launcher, but it is not pre-approved and falls to Kilo's own default, so Kilo may ask first.

## Kilo Code agents

| Agent | Purpose |
|-------|---------|
| `sentinel-discovery` | Ingest raw input and create requirements, gaps and decisions |
| `sentinel-maturity` | Evaluate readiness |
| `sentinel-specs` | Generate specs |
| `sentinel-backlog` | Generate epics, stories, acceptance criteria and the readiness pack |
| `sentinel-quality` | Generate test coverage |
| `sentinel-sync` | Process changes and their impact |
| `sentinel-health` | Run health, validation and traceability checks |

Select one when you want its focus, for example: "Use the sentinel-discovery agent to ingest ../compras/note.md for ALTA_PROV." Each agent file declares only a name, a description and `mode: primary`; the repository does not set a model or per-agent permissions. Twenty of the 27 skills have no agent of the same name: they are used whenever the situation matches.

## Skills in Kilo

Kilo Code supports the Agent Skills standard and loads `.agents/skills/` by default, so the 27 skills work on a fresh clone with no configuration. Name one in chat ("Use `sentinel-backlog` to generate the backlog for ALTA_PROV"), or describe the situation: the agent sees each skill's name and description first and loads the full text when it applies. The list is in the [skills catalog](#skills-catalog).

> [!WARNING]
> Leave Kilo's "Claude Code Compatibility" setting **off**. With it on, Kilo also loads `.claude/skills/`, a byte-identical copy, and registers every skill twice under the same name.

To make the skills available outside this repository, add the clone's `.agents/skills` folder to `skills.paths` in your user-level Kilo config. Kilo does not trust paths that only a project config declares outside that project.

## What Kilo enforces

`kilo.jsonc` follows the schema Kilo publishes, and its rules were checked by hand in Kilo with auto-approve off:

| Rule | Effect |
|------|--------|
| `permission.edit` | Editing is allowed, except for the governed artifacts (`gaps.md`, `requirements.md`, `project-brief.md`, `3_deliverables/prd/*.md`, `3_deliverables/specs/*.md`, `3_deliverables/backlog/*.md`, each under `workspaces/*/projects/*/`), `.git/`, secrets, env files and build output. A hand edit of a governed artifact is stopped. The `gaps.md` and `requirements.md` rules were added later and have not been checked in Kilo yet. |
| `permission.read` | Reads stay open; local secrets ask first. |
| `permission.bash` | The Sentinel CLI (`python -m sentinel *`) and the clone launchers in the forms `powershell -ExecutionPolicy Bypass -File installers/sentinel.ps1 *`, `pwsh -ExecutionPolicy Bypass -File installers/sentinel.ps1 *` and `sh installers/sentinel.sh *` are pre-approved. The exception is `/setup`: `python -m sentinel setup *` and `python -m sentinel /setup *` are set to **ask**, because `/setup --semantic-memory` is the one command that can download a model (about 512 MB). Kilo takes the last matching rule, so the two `ask` rules follow the wildcard. Anything else follows Kilo's defaults. |

The point of the first rule is that governed artifacts are written only by their command (`/ingest`, `/gaps`, `/resolve-gaps`, `/brief`, `/specs`, `/backlog`). When you need a change in one of them, edit its inputs or answer the gap, then regenerate: see [Your first project](03-first-project.md). `/doctor` checks that `kilo.jsonc` denies the same files as the Claude Code and Codex hook, and `/health` also flags a hand edit of a hash-tracked file.

> [!NOTE]
> These are Kilo settings, not code Sentinel runs. `/doctor` verifies that the file is well formed and declares the rules, which is not proof that Kilo honours them. To confirm, try to edit a `3_deliverables/backlog/*.md` with auto-approve off: Kilo should stop you.

## Kilo Code: limits to know

- The slash command files in `.kilo/commands/` and `.kilocodeignore` have not been watched live in Kilo; the agents, the skills and `kilo.jsonc` have.
- Skills that need the agent to write a JSON proposal (`/annotate`, `/challenge`, `/scrutinize`, `/assume`, `/compose`, `/self-review`) rely on Kilo's model; the runtime checks every quote before accepting a contribution, so a bad proposal is refused, not applied.
- If Kilo cannot run commands in your environment, use the terminal as above. Nothing in Sentinel depends on Kilo.
- The `ask` rule for `/setup` is a Kilo setting, like the others: Sentinel cannot make Kilo honour it. If your organization needs a guarantee, also block the host in the network policy (see the [threat model](19-appendix-security-admin.md#t5--network-exfiltration)).

## Kilo Code: troubleshooting

| Symptom | Fix |
|---------|-----|
| A command does nothing | Open the repository root, not a subfolder, and check that `kilo.jsonc`, `.kilo/agents/` and `.kilo/commands/` are visible. |
| Kilo prompts for every command | The call differs from the approved pattern (`py -m sentinel`, a `.venv` path). Approve once or use `python -m sentinel`. |
| Warning naming `kilo.jsonc` at startup | The file does not match Kilo's schema and Kilo ignores the bad block. Run `python -m sentinel /doctor`, which checks it. |
| Kilo asks before `/setup` | That is intended: `/setup --semantic-memory` can download a model. Approve it only if you asked for it. |
| A command is refused (exit code 4) | A gate stopped it and printed a `next step:` line. `/next ALTA_PROV` prints it again. |

## Why a clone and not a plugin

A Kilo plugin is a JavaScript or TypeScript module, and Kilo documents no skills-only plugin; Sentinel's runtime is Python. Kilo's marketplace for skills is curated by Kilo, and Sentinel's skills only make sense together with its runtime. Kilo also gives skills no variable for a plugin folder. So use the clone.

**Next:** the [command reference](16-command-reference.md), the [start page](00-user-guide.md), the [skills catalog](#skills-catalog) and the [intent map](16-command-reference.md#intent-map).

## Using Sentinel on Codex

This section explains how Ignite Sentinel appears in Codex (Desktop, VS Code or CLI): how you give commands, how skills are found, what the guard script does, and where the limits are. Read it after [installing](02-install.md#path-c-codex-clone) if Codex is your surface.

Sentinel on Codex runs from a **clone** of the repository. The Claude Code plugin is not a supported Codex path.

## Codex: what you get

| Piece | Where it lives | What it does |
|-------|----------------|--------------|
| Operating rules | `AGENTS.md` | Codex reads it at the repository root and learns the rules: sources are data, governed files change only through their command, nothing leaves the machine. |
| 27 skills | `.agents/skills/` (generated) | Guidance for each stage. Codex discovers this folder, searching from the working directory up to the repository root. |
| Command router | the `sentinel-command-router` skill | Turns a chat command such as `sentinel /ingest ALTA_PROV --source ...` into the CLI call. |
| A guard script | `.codex/hooks/` | A policy script that would refuse a hand edit of a governed artifact. **Nothing registers it with Codex**, so it is not active (see [Limits](#codex-limits-to-know)). |

The skills are authored in `.codex/skills/`, but **Codex does not read that folder**. A generator (`python -m sentinel.adapters`) mirrors it into `.agents/skills/`. If a skill is missing in Codex, check `.agents/skills/`; never edit a mirror by hand.

## Codex: first 10 minutes

1. Open the repository folder in Codex.
2. `sentinel /doctor` should end with `PASS`.
3. Save your request as `../compras/request.md` (to try the example project, copy `tests/fixtures/inc9b/request_alta_en.md` from the repository to that path), then create a project, ingest it and ask for the next step:

   ```text
   sentinel /init ALTA_PROV
   sentinel /ingest ALTA_PROV --source ../compras/request.md
   sentinel /next ALTA_PROV
   ```
4. A new project uses brief v2, so confirm its profile and genesis once before specs: `sentinel /brief ALTA_PROV --profile UI,API --genesis greenfield`. Until you do, `GAP-BRIEF-PROFILE` is open and `/specs` refuses. See [Your first project](03-first-project.md).

The `sentinel` prefix is the reliable form. The shorter `/init ALTA_PROV` may also work, but Codex can take it for one of its own commands; when it does, resend with the prefix.

You can also describe the situation: "I received new client input at ../compras/request.md. Create project ALTA_PROV, ingest it and explain the open gaps." Codex chooses the commands, runs them and summarizes the result and the next step.

When `python` is not on the path, use the launcher in a terminal: `.\installers\sentinel.ps1 /doctor`. It also finds the Python runtime bundled with Codex Desktop.

## Skills you will meet most

The complete list is in the [skills catalog](#skills-catalog).

| Skill | Use |
|-------|-----|
| `sentinel-discovery` | Ingest raw input; requirements, gaps, decisions |
| `sentinel-gap-response` | Process answered gaps |
| `sentinel-maturity` | Read the maturity gates |
| `sentinel-project-brief` | Generate or refresh the brief |
| `sentinel-specs`, `sentinel-backlog`, `sentinel-quality` | Downstream artifacts |
| `sentinel-sync` | Process changes |
| `sentinel-health` | Health, validation, traceability |
| `sentinel-domain-request` | Domain context requests |
| `sentinel-privacy-local-first` | Local-only privacy rules. Meant to be asked for by name. Its human-only marker is a Claude Code feature, so Codex can still start it on its own, which is harmless. The rules are always on through `AGENTS.md` anyway. |

Name one explicitly when you want it: "Use sentinel-maturity to evaluate ALTA_PROV and explain what blocks specs."

## Codex: what is enforced

1. **Command gates (all surfaces).** The CLI refuses a command when its prerequisite is missing, and says why in a `next step:` line (exit code 4). Codex cannot skip this.
2. **Hand edits are detected.** `/health` flags a manual change to a hash-tracked file (`gaps.md`, `requirements.md`, the brief, specs, backlog).

There is a third protection on other surfaces that Codex does not have: the repository ships a guard script (`.codex/hooks/pre_tool_use_policy.py`) that would deny a hand write to the same files (`gaps.md`, `requirements.md`, `project-brief.md`, `3_deliverables/prd/*.md`, `3_deliverables/specs/*.md`, `3_deliverables/backlog/*.md`, each under `workspaces/*/projects/*/`) and name the owning command. Nothing in the repository registers that script with Codex, so on Codex it does not run. Only the Claude Code hook is wired up; Kilo Code uses permission rules instead. On Codex, a hand edit is found afterwards by `/health`, not stopped.

## Codex: limits to know

- **The guard script is not active in Codex.** The repository ships the script and nothing registers it with Codex, and it has never been watched there. Treat items 1 and 2 above as your protection, and do not rely on the script.
- Slash commands may be intercepted by Codex. The `sentinel` prefix avoids it.
- The skills reach the runtime from the repository root; run Codex with the clone open.
- Skills that need the agent to write a JSON proposal (`/annotate`, `/challenge`, `/scrutinize`, `/assume`, `/compose`, `/self-review`) rely on the model; the runtime checks every quote against your sources, so a bad proposal is refused rather than applied.

## Plugin: not supported

Codex can read this repository's `.claude-plugin/marketplace.json`, and installing the plugin works. What nobody has observed is a plugin skill actually running in Codex, so treat the plugin as unsupported there and use the clone.

## If Codex is unavailable

Run the CLI from any terminal (`python -m sentinel /health ALTA_PROV`) or use [Kilo Code](#using-sentinel-on-kilo-code) or [Claude Code](#using-sentinel-on-claude-code) on the same clone: all surfaces share the same workspace files.

## Codex: troubleshooting

| Symptom | Fix |
|---------|-----|
| A skill does not show up | Check `.agents/skills/`. If it is empty or stale, run `python -m sentinel.adapters` (`--help` only prints help). |
| `/init` does something else | Use `sentinel /init ALTA_PROV`. |
| A command is refused (exit code 4) | A gate stopped it. Read the `next step:` line, or run `sentinel /next ALTA_PROV`. |
| `python` not found | Use `installers/sentinel.ps1` or `installers/sentinel.sh`, or set `SENTINEL_PYTHON`. |

**Next:** the [command reference](16-command-reference.md), the [start page](00-user-guide.md), the [skills catalog](#skills-catalog) and the [intent map](16-command-reference.md#intent-map).

## Using Sentinel on Claude Code

This section explains how Ignite Sentinel appears in Claude Code, how the commands and skills work there, what the hook enforces, and the limits. Read it after [installing](02-install.md) if Claude Code is your surface.

There are two ways to have Sentinel in Claude Code. Use **one**, not both:

| | Clone | Plugin |
|---|-------|--------|
| Install | [Path B](02-install.md#path-b-claude-code-clone) | [Path A](02-install.md#path-a-claude-code-plugin-from-the-marketplace), details in the [plugin guide](#claude-code-plugin) |
| Slash commands | Yes, one per command (`/ingest`, `/gaps`, ...) | No: ask in chat, or use the skills with the `ignite-sentinel:` prefix |
| Skills | 27, from `.claude/skills/` | The same 27, prefixed `ignite-sentinel:` |
| Hook that protects governed files | Yes, `.claude/settings.json` | Yes, shipped in the plugin |
| Needs a copy of the repository | Yes | No |
| Updates | `git pull` | Marketplace channel or pinned version |

The same Claude Code works in the terminal and in the VS Code extension. A chat-only Claude Desktop session has no shell and so cannot run Sentinel by itself; `CLAUDE.md` carries routing rules for it, but only Claude Code has been checked live.

## Claude Code: first 10 minutes (clone)

1. Open the repository folder in Claude Code.
2. `/doctor` should end with `PASS`. Claude Code also has a built-in `/doctor`; if it answers instead of Sentinel, send `/sentinel /doctor`.
3. Save your request as `../compras/request.md` (to try the example project, copy `tests/fixtures/inc9b/request_alta_en.md` from the repository to that path), then create a project, ingest it and ask for the next step:

   ```text
   /init ALTA_PROV
   /ingest ALTA_PROV --source ../compras/request.md
   /next ALTA_PROV
   ```

   Claude Code has a built-in `/init` of its own. If it answers instead of Sentinel, send `/sentinel /init ALTA_PROV`.
4. A new project uses brief v2: confirm its profile and genesis once with `/brief ALTA_PROV --profile UI,API --genesis greenfield`. Until then `GAP-BRIEF-PROFILE` is open and `/specs` refuses. See [Your first project](03-first-project.md).

With the plugin the steps are the same, spelled `sentinel /init ALTA_PROV` and `sentinel /doctor` (the plugin has no slash commands of its own, so a bare `/doctor` runs Claude Code's diagnostic). Sentinel's doctor runs in runtime mode, checking the runtime but not the clone's files (see the [plugin guide](#first-run)).

## Claude Code: commands

In a clone, `.claude/commands/` holds one file per Sentinel command plus the `/sentinel /COMMAND ...` fallback. They are generated from one manifest, the same one that generates the Kilo Code commands. The commands, their options and the gates are in the [command reference](16-command-reference.md).

You can also describe the situation and let Claude choose. `CLAUDE.md` and the router skill map intent to commands:

| You say | Claude runs |
|---------|-------------|
| "New requirement in this file; create the project, ingest it and tell me what is missing." | `/init`, `/ingest`, `/next` |
| "The client answered the gaps in this document." | `/resolve-gaps`, `/maturity`, `/next` |
| "Technology updated its architecture notes." | `/sync`, `/reindex`, `/health` |

The full map is the [intent map](16-command-reference.md#intent-map).

## Claude Code: skills

The 27 canonical skills are mirrored to `.claude/skills/`. Claude Code registers 26 as model-invocable; the 27th, `sentinel-privacy-local-first`, is human-only and runs only when you ask for it. Every skill has a name and a description, and Claude loads the one that matches the conversation: "the client answered the gaps" loads `sentinel-gap-response`; "this acceptance criterion cannot hold" loads `sentinel-implementation-feedback`. The catalog is in the [skills catalog](#skills-catalog).

## What the hook enforces

Governed artifacts are written only by their command. A `PreToolUse` hook denies a hand `Write` or `Edit` of:

| File | Owned by |
|---|---|
| `workspaces/*/projects/*/2_work/gaps.md` | `/ingest`, `/gaps`, `/resolve-gaps` (and the commands that add gaps, such as `/annotate`, `/challenge`, `/scrutinize`, `/harvest`, `/sync`, `/self-review`) |
| `workspaces/*/projects/*/3_deliverables/brief/requirements.md` | `/ingest`, `/resolve-gaps` (and `/specs` for its retired or replaced EARS rules section) |
| `workspaces/*/projects/*/3_deliverables/brief/project-brief.md` | `/brief` |
| `workspaces/*/projects/*/3_deliverables/prd/*.md` | `/specs` (`/compose` for the PRD) |
| `workspaces/*/projects/*/3_deliverables/specs/*.md` | `/specs` |
| `workspaces/*/projects/*/3_deliverables/backlog/*.md` | `/backlog`, `/refine-backlog`, `/story-status` |
| `workspaces/*/projects/*/4_changes/CHG-*/3_deliverables/backlog/*.md` | `/backlog --change`, `/refine-backlog --change`, `/story-status` |

The first `*` is the client folder (`_own` when the project has none), the second the project id. Until you run `/migrate`, the same files of a 0.5x workspace (`workspaces/<id>/01_discovery/gaps.md` and the rest) stay protected too.

These are the same files whose hand edits `/health` reports: one list in the runtime (`sentinel/governed_artifacts.py`) feeds both. When the hook denies, it names the command that owns the file. Reads are never blocked, and neither is the CLI, which is how those files are regenerated. Files you or the agent write as input stay allowed: the sources under `1_sources/`, answer files, and the JSON files a command reads with `--source` or `--analysis`. If you need a different result in a governed file, answer the gap, ingest new evidence or sync a change, then run the command again ([the start page](00-user-guide.md)).

**What the hook covers, and what it does not.** It covers the files directly under the folders in the table, one folder level only. A governed file in a sub-folder is not covered: for example `3_deliverables/releases/R1/specs/specs.md` or `3_deliverables/specs/units/SPEC-U-001.md` (release and unit folders). Neither are the files of a change (`4_changes/CHG-001/2_work/gaps.md`, `4_changes/CHG-001/3_deliverables/brief/project-brief.md`, `4_changes/CHG-001/3_deliverables/specs/specs.md`, `4_changes/CHG-001/3_deliverables/backlog/SLICE-PLAN.md`). A real call of the hook's decision function (the same one the hook uses) denied the top-level files and allowed every file listed here. They are still written by their command, so do not edit them by hand either.

The hook was watched refusing a write to the brief and the specs in Claude Code; the refusal for `gaps.md` and `requirements.md` has not been watched yet. It covers Claude's editor tools only: a write through some other channel is not seen by the hook, so `/health` also flags a hand edit of any hash-tracked file. In a clone, other rules Claude follows are in `CLAUDE.md`: gates are respected, missing information stays a visible `GAP-*`, and nothing is sent to external services. The plugin ships no `CLAUDE.md`; there the command gates and the skills carry these rules (see [Human-only skill](#human-only-skill)).

> [!NOTE]
> In a clone and in the plugin alike, the hook finds Python by itself through `python.sh` (`.claude/hooks/python.sh` in a clone): `SENTINEL_PYTHON` first, then `python3`, `python` or `py -3` on `PATH` (the Microsoft Store alias is skipped), then the usual Windows install folders. If the hook seems to do nothing, set `SENTINEL_PYTHON` to the full path of `python.exe`.

### Optional: verify edits with a subagent

The clone ships a read-only subagent, `ignite-verifier`, and an opt-in hook example. When you copy the example into `.claude/settings.local.json`, a write to the brief, a spec or a backlog file starts the verifier in an isolated context with read-only tools. The example does not cover `gaps.md` or `requirements.md`: for those the verifier replies `SKIPPED`. It checks the change against cited evidence and reports `VERIFIED` or `BLOCKED`; it never fixes anything. Setup is in `.claude/hooks/README.md`. Nothing activates by default, and `/self-review` gives the same check through the governed channel.

## Claude Code: memory

Claude uses the same local memory as the other surfaces: `/ingest`, `/sync` and `/reindex` keep `workspaces/<client>/projects/<id>/.sentinel/cache/memory` populated (or the JSON fallback when LanceDB is absent), and `/retrieve` builds focused context packs. The workspace files remain the source of truth. See [Traceability and memory](17-traceability-and-memory.md).

## Local MCP server (optional)

Sentinel can expose its lifecycle as 46 MCP tools over a local stdio channel (42 commands, plus `sentinel_gap_elicitation` and `sentinel_kb_search`, `sentinel_kb_get`, `sentinel_kb_history`; `/setup` is never a tool, because it can download), so any MCP client can call them without parsing chat. It makes no network calls and applies the same gates. A failed command returns an error result with the exit `code`, an `error` and a `next_step`.

In a clone: install the extra (`python -m pip install --require-hashes -r constraints/mcp.txt`, then `python -m pip install --no-deps -e .`), list the tools with `python -m sentinel.mcp --describe`, and start the server with `python -m sentinel.mcp`. In Claude Code, the supported route is the MCP plugin. Both are in the [plugin guide](#mcp-server-optional).

## Claude Code: limits to know

- The plugin has no slash commands of its own; a clone has them.
- The MCP plugin and the clone's MCP setup have not been watched running in a session.
- The hook covers top-level governed files only, not sub-folders or change (`CHG-nnn`) files (see above).
- Claude Code's own settings, models and data handling are out of Sentinel's control; for organization policy see the [admin guide](19-appendix-security-admin.md#admin-guide-claude-code-plugin-under-managed-settings).

## Claude Code: troubleshooting

| Symptom | Fix |
|---------|-----|
| `/init` does something else | Use `/sentinel /init ALTA_PROV`. |
| A hand edit was denied | That is the hook working. Use the command it names. |
| A command is refused (exit code 4) | A gate stopped it. Read the `next step:` line or run `/next ALTA_PROV`. |
| Skills appear twice | The clone and the plugin are both installed. Remove one. |
| The project's commands are missing after adding a folder | Claude Code reads commands when a session starts; restart the session. |

**Next:** the [plugin guide](#claude-code-plugin), the [command reference](16-command-reference.md), the [start page](00-user-guide.md) and the [intent map](16-command-reference.md#intent-map).

## Claude Code plugin

This section covers installing Ignite Sentinel as a Claude Code plugin, so you do not need a copy of the repository: how to install it, which version you get, how to install without git, and the optional MCP plugin. Read it if you use Claude Code and want the least setup. For day-to-day use, see [Using Sentinel on Claude Code](#using-sentinel-on-claude-code). The step-by-step install, with the other paths, is [Path A](02-install.md#path-a-claude-code-plugin-from-the-marketplace) on the install page.

The repository is also the marketplace (the catalog) that lists the plugin.

## Install

You need Python 3.10 or newer. The plugin has no other dependency. In Claude Code chat (terminal, VS Code or the desktop app), from any project:

```text
/plugin marketplace add jmatzkin1980/ignite-sentinel#stable
/plugin install ignite-sentinel@ignite-sentinel
```

From a shell, the same two steps are:

```bash
claude plugin marketplace add jmatzkin1980/ignite-sentinel#stable
claude plugin install ignite-sentinel@ignite-sentinel
```

In the Claude desktop app you can also do it by clicks: plugins screen, tab **Code**, **Add marketplace**, `jmatzkin1980/ignite-sentinel#stable`, **Sync**, then the **+** on **Ignite Sentinel**.

`#stable` follows the latest release; see [Versions and channels](#versions-and-channels) for the other refs and [Updating the plugin](#updating-the-plugin) to move to a newer release.

The plugin does not need `python` on `PATH`. Its hook and skills start Python through `python.sh`, which tries `SENTINEL_PYTHON`, then `python3`, `python` and `py -3` on `PATH` (skipping the Microsoft Store alias), then the usual Windows install folders. If it finds none it says so and how to fix it. To choose an interpreter yourself, set `SENTINEL_PYTHON` to its full path. `python.sh` is a plain shell script that Claude Code runs with the `sh` it uses for hooks (Git Bash on Windows).

Use the plugin **or** a clone, not both: a clone already provides the skills and the hook, and the plugin would load the skills a second time.

## First run

The plugin has no slash commands of its own: it ships skills and one hook. A skill is run with the plugin's name as a prefix, for example `/ignite-sentinel:sentinel-views`. To run Sentinel commands, send them in chat with the `sentinel` prefix, or describe what you want; the `sentinel-command-router` skill turns either into the CLI call.

1. Open the folder where your project data should live, for example one folder per client ([organizing folders](20-appendix-customization-team.md#organizing-folders-one-per-client-one-workspace-per-project)). Workspaces, views and the dashboard are written there, never in the plugin folder.
2. Start a project and ask for the next step:

   ```text
   sentinel /init ALTA_PROV
   sentinel /next ALTA_PROV
   ```

3. Ingest your first source: `sentinel /ingest ALTA_PROV --source notes/request.md` (your own request file; to try the example, use `tests/fixtures/inc9b/request_alta_en.md` from the repository).

**Check:** `claude plugin list` shows `ignite-sentinel` enabled and `workspaces/_own/projects/ALTA_PROV/` appears in your folder.

> [!NOTE]
> Type `sentinel /doctor`, or ask "run the Ignite Sentinel doctor". The plugin has no slash commands of its own, so a bare `/doctor` runs Claude Code's built-in diagnostic, which can offer to change your Claude Code settings. Inside a plain project folder Sentinel's doctor runs in runtime mode (`"mode": "runtime"`): it checks the interpreter, the folder and the optional extras, and a `doctor mode` check says the clone's files were skipped. To check a clone, run `sentinel /doctor --root PATH_TO_THE_CLONE`.
>
> On Windows, Claude Code runs the plugin's commands through Git Bash, which rewrites a leading `/init` into a path such as `C:/Program Files/Git/init`; Sentinel reads that path back as the command (since 0.12.1; observed with `sentinel /doctor` on 2026-11-15). Observed on 2026-11-15 with 0.12.0, installed from the GitHub marketplace in the Claude desktop app on Windows: the skills autocomplete as `/ignite-sentinel:...`; `init`, `ingest`, `next` (it asks for the brief settings), `brief`, `view` and `dashboard` run from plain requests; `specs` is refused until the brief settings are confirmed; `sentinel /doctor` passes in runtime mode; and a hand write to `3_deliverables/specs` or a hand edit of `project-brief.md` is denied by the hook, which names the owning command. The hook covers `gaps.md` and `requirements.md` too, which was added after that observation; that refusal has not been watched in the app yet. None of these observations has been repeated on the current release.

The rest of the lifecycle is the same on every surface: see [Your first project](03-first-project.md) and the [command reference](16-command-reference.md).

## Plugin: what you get

| Component | What it does |
|-----------|--------------|
| 27 skills | The same `sentinel-*` skills as the clone, prefixed with the plugin name: `/ignite-sentinel:sentinel-views`, `/ignite-sentinel:sentinel-discovery`, and so on. |
| 1 hook | A read-only `PreToolUse` guard: a hand `Write` or `Edit` of a governed artifact (`workspaces/*/projects/*/2_work/gaps.md`, `3_deliverables/brief/requirements.md`, `3_deliverables/brief/project-brief.md`, `3_deliverables/prd/*.md`, `3_deliverables/specs/*.md`, `3_deliverables/backlog/*.md`) is denied with the command that owns it. Nothing outside `workspaces/` is affected, and only the top-level files of the list are covered, not sub-folders or `CHG-nnn` files. |
| `launcher.py` and `lib/sentinel/` | The runtime in source form, so it can be audited. |
| `python.sh` | Finds Python 3.10+ for the hook and the skills. |

The plugin has no `bin/` folder, monitors, LSP servers or telemetry, and makes no network call of its own. There is one exception that you start yourself: `/setup --semantic-memory` downloads one model (about 512 MB) from `huggingface.co`, and the plugin ships its downloader (`lib/sentinel/setup_download.py`). `/doctor` checks the rest with "package imports no network module", which allows only that file. Details and the offline path are in the [admin guide](19-appendix-security-admin.md#before-you-approve), point 5.

## Versions and channels

The plugin carries the package version (`plugin.json` field `version`). Claude Code updates an installed plugin only when that version changes.

| Channel | Add the marketplace with | You get |
|---------|--------------------------|---------|
| `stable` | `/plugin marketplace add jmatzkin1980/ignite-sentinel#stable` | The latest release. The `stable` branch moves only when a release is cut. |
| One release | `/plugin marketplace add jmatzkin1980/ignite-sentinel#vX.Y.Z` | Exactly that release, until you add another ref. |
| `main` | `/plugin marketplace add jmatzkin1980/ignite-sentinel` | Everything merged, released or not. |

A marketplace name can be registered only once, so switch channels with `/plugin marketplace remove ignite-sentinel` and add it again with the new ref. An organization that wants one approved version on every machine pins it with managed settings: see the [admin guide](19-appendix-security-admin.md).

### Updating the plugin

Claude Code does not update a marketplace you added yourself unless you turn auto-update on, and a new version arrives only when a release changes the plugin's `version`.

| You added the marketplace with | To get a newer release |
|---|---|
| `#stable` or no ref (`main`) | In a session: `/plugin`, tab **Marketplaces**, select `ignite-sentinel`, **Update marketplace**. In a terminal: `claude plugin update ignite-sentinel@ignite-sentinel`. |
| `#vX.Y.Z` | The tag does not move, so an update finds nothing. Remove the marketplace and add the new tag: `/plugin marketplace remove ignite-sentinel`, then `/plugin marketplace add jmatzkin1980/ignite-sentinel#vX.Y.Z` and `/plugin install ignite-sentinel@ignite-sentinel`. |

- **Automatic updates:** `/plugin`, tab **Marketplaces**, select `ignite-sentinel`, **Enable auto-update**. Claude Code then checks in the background during a session; the new version loads at the next start or after `/reload-plugins`. It makes sense only on `#stable`.
- **Removing the marketplace uninstalls the plugin** and its settings. Your workspaces are not touched: they live in your project folder, not in the plugin.
- **In the Claude desktop app**, `/plugin marketplace remove ignite-sentinel` only opens the plugins screen. Remove it there: select the `ignite-sentinel` marketplace label, open its **⋯** menu and remove it. Until the label is gone, adding the marketplace again fails with "A marketplace with the same name as this repository already exists". Uninstalling the plugin alone does not remove the marketplace.
- **Check the version** you run in `/plugin`, tab **Installed**; **Update now** there updates that plugin alone. What changed in each release is in the [CHANGELOG](../CHANGELOG.md).
- An organization that pins a version with managed settings moves everyone by changing the `ref` in its policy: see the [admin guide](19-appendix-security-admin.md).

### Without git: the release archive

Each GitHub release carries one `.zip` per plugin (`ignite-sentinel-vX.Y.Z.zip`, `ignite-sentinel-mcp-vX.Y.Z.zip`) and a `SHA256SUMS` file. Each zip (like the wheel and the SBOM) has a build provenance attestation; `SHA256SUMS` itself is not attested:

```bash
gh attestation verify ignite-sentinel-vX.Y.Z.zip --repo jmatzkin1980/ignite-sentinel
```

The zip is the input of an `archive` plugin source, which installs over HTTPS with no git. An organization that hosts its own catalog can point an entry at the release asset and pin its digest from `SHA256SUMS`:

```json
{
  "name": "ignite-sentinel",
  "source": {
    "source": "archive",
    "url": "https://github.com/jmatzkin1980/ignite-sentinel/releases/download/vX.Y.Z/ignite-sentinel-vX.Y.Z.zip",
    "sha256": "<digest from SHA256SUMS>"
  }
}
```

Claude Code refuses a download whose digest does not match (Claude Code 2.1.224 or newer). The administrator's version, with the review checklist, is in the [admin guide](19-appendix-security-admin.md#without-git-the-release-archive).

## MCP server (optional)

MCP (Model Context Protocol) lets an AI tool call a program's functions directly. Sentinel's MCP server exposes its lifecycle as 46 tools over a local stdio channel (42 commands plus `sentinel_gap_elicitation` and three read-only knowledge tools), with the same gates, and makes no network call. Everything else works without it.

It is a second plugin, `ignite-sentinel-mcp`. It installs **disabled** because it needs the third-party `mcp` package. Unlike the main plugin, it starts the command `python` directly, so a `python` on `PATH` must have `mcp` installed:

```bash
python -m pip install "mcp>=1.2,<3"
claude plugin install ignite-sentinel-mcp@ignite-sentinel
claude plugin enable ignite-sentinel-mcp@ignite-sentinel
```

For a reproducible install with pinned versions and hashes, take `constraints/mcp.txt` from the repository at the tag of the release you use (`vX.Y.Z`; it is not one of the release downloads) and run `python -m pip install --require-hashes -r mcp.txt` instead of the first line.

The server starts in your project folder. In Claude Code, `/mcp` should list `ignite-sentinel`. A failed command returns an error result whose text carries the exit `code`, the `error` and the `next_step`. This plugin has not yet been watched enabled in a session.

**From a clone,** install the extra with the hashed lock (`python -m pip install --require-hashes -r constraints/mcp.txt`, then `python -m pip install --no-deps -e .`), list the tools with `python -m sentinel.mcp --describe`, and register the server in the project's `.mcp.json`:

```json
{
  "mcpServers": {
    "ignite-sentinel": { "command": "python", "args": ["-m", "sentinel.mcp"] }
  }
}
```

Claude Code starts it from the folder you opened, so open the repository root. Among the tools, `sentinel_gap_elicitation` returns a structured question for one gap when the connected client supports elicitation, and falls back to the plain `sentinel_gaps` text when it does not.

## Plugin on Codex and Kilo Code

The plugin targets Claude Code. In Codex and Kilo Code use the clone: see [Codex](#plugin-not-supported) and [Kilo Code](#why-a-clone-and-not-a-plugin).

## Do not edit the plugin by hand

`plugins/` and `.claude-plugin/marketplace.json` are generated from the repository's sources. Do not edit them; in a clone, the `/doctor` check "Claude Code plugin and marketplace" fails on any difference.

**Next:** [Using Sentinel on Claude Code](#using-sentinel-on-claude-code), [What is Ignite Sentinel](01-what-is-ignite-sentinel.md), the [admin guide](19-appendix-security-admin.md#admin-guide-claude-code-plugin-under-managed-settings) (managed settings and pinning) and the [threat model](19-appendix-security-admin.md#threat-model).

## Typing commands on each tool

A short reference for the four ways to type a Sentinel command. The fuller version for each tool is above; the install page has the [same table](02-install.md#how-you-type-commands-on-each-tool).

### Claude Code

**Clone.** Open the repository folder and type commands as `/command`. Claude Code has its own `/init` and `/doctor`. If `/init` starts Claude Code's own built-in project setup instead of Sentinel's, send `/sentinel /init ALTA_PROV`; if `/doctor` runs Claude Code's own diagnostics, send `/sentinel /doctor`. The `/sentinel` command runs any Sentinel command from one entry point. The hook in `.claude/settings.json` denies a hand edit of `gaps.md`, `requirements.md`, `project-brief.md`, `3_deliverables/specs/*.md` and `3_deliverables/backlog/*.md` and names the owning command.

**Plugin.** The plugin ships skills and the hook, not slash commands. Type `sentinel /gaps ALTA_PROV`, or ask in plain words ("show me the gaps for ALTA_PROV"); the `sentinel-command-router` skill runs the command. To call a skill explicitly, use the plugin prefix:

```text
/ignite-sentinel:sentinel-command-router /next ALTA_PROV
/ignite-sentinel:sentinel-discovery
/ignite-sentinel:sentinel-views
```

Workspaces are written in the folder you have open. Do not install the plugin in a clone: the skills would load twice.

### Codex

Codex keeps some slash commands for itself, so always prefix:

```text
sentinel /init ALTA_PROV
sentinel /ingest ALTA_PROV --source ../compras/request.md
sentinel /next ALTA_PROV
```

`ignite /COMMAND ...` works too. Codex reads `AGENTS.md` and the skills in `.agents/skills/`; the router skill turns the line into `python -m sentinel /COMMAND ...`, or `.\installers\sentinel.ps1 /COMMAND ...` when `python` is missing. The Claude Code plugin is not supported in Codex: use the clone.

### Kilo Code

Open the repository root in VS Code and type commands directly in Kilo chat (`/ingest ALTA_PROV --source ../compras/request.md`). Kilo's agents (`sentinel-discovery`, `sentinel-maturity`, `sentinel-specs`, `sentinel-backlog`, `sentinel-quality`, `sentinel-sync`, `sentinel-health`) give each stage its focus; select one or just ask. `kilo.jsonc` pre-approves `python -m sentinel *` (but asks before `/setup`) and protects governed artifacts. Fallback: `/sentinel /COMMAND ...`.

### Terminal

```powershell
python -m sentinel /COMMAND PROJECT_ID [OPTIONS]
python -m sentinel --help
```

Run it from the folder that holds `workspaces/`. With the wheel installed, `sentinel /COMMAND ...` works too. Leave chat for the terminal when the agent cannot execute commands under your policy, when you debug the Python setup, or when you script Sentinel (exit codes are listed in [Reading results](06-deliver-and-follow.md#reading-results)).

### MCP

Sentinel can run as a local MCP server over stdio, so any MCP client can call it. Nothing goes over the network; the same gates and logs apply.

- **Clone:** `python -m pip install -e .[mcp]` (the hashed-lock install in [Install](02-install.md) is the reproducible form), then register `python -m sentinel.mcp` with the repository as working directory.
- **Claude Code plugin:** install `ignite-sentinel-mcp@ignite-sentinel` (off by default; needs `pip install "mcp>=1.2,<3"` and `python` on `PATH`). See the [plugin guide](#mcp-server-optional).

Example client configuration for a clone:

```json
{
  "mcpServers": {
    "ignite-sentinel": {
      "command": "python",
      "args": ["-m", "sentinel.mcp"],
      "cwd": "C:/path/to/ignite-sentinel"
    }
  }
}
```

The server exposes 46 tools (the real count of `python -m sentinel.mcp --describe`): one per command except `/setup`, named `sentinel_<command>` with hyphens turned into underscores (`sentinel_resolve_gaps`, `sentinel_story_status`), plus the three read-only knowledge tools (`sentinel_kb_*`) and `sentinel_gap_elicitation`, which asks one gap as a structured question when the client supports it. `/setup` is deliberately not a tool: it is the one command that can download, so it stays a command you (or your agent, at your request in chat) run.

Each tool takes every option of its command and forwards each value you set to the CLI, so the CLI accepts or refuses the combination exactly as it does in a terminal. Nothing you pass is dropped in silence. A parameter is named like its option, without the leading `--` and with hyphens turned into underscores (`--trace-id` is `trace_id`, `--with-task-seeds` is `with_task_seeds`). These parameters have a different name or shape:

| Command | CLI | MCP |
|---|---|---|
| `/view`, `/dashboard` | `--open` | `open_browser` |
| `/story-status` | `--set` | `status` |
| `/sources` | `--from` | `from_who` |
| `/split` | `--from`, `--to` | `from_holder`, `to_holder` |
| `/split` | `--assess`, `--propose`, `--confirm`, `--move`, `--close rN` | `mode` (`assess`, `propose`, `confirm`, `move`, `close`), with `release` for `close` only: `release` with another mode is refused |
| `/prototype` | `--inventory`, `--trace`, `--manual` | `mode` (`inventory`, `trace`, `manual`) |
| `/doctor`, `/dashboard` | `--root` | Not available: the server runs at its working directory |

The defaults are the CLI's, with two exceptions:

| Tool | CLI | MCP default |
|---|---|---|
| `sentinel_split` | A mode is required | `mode="assess"`, which only reads the brief and writes the split assessment |
| `sentinel_prototype` | A mode is required | `mode="inventory"`, which only reads the ingested prototypes |

`sentinel_retrieve` follows the CLI: `query` and `workflow` are required unless `timeline` is set, and no context pack is written unless `write_pack` is true. The chat command files of Claude Code and Kilo Code add `--write-pack` for you.

A failed call returns an error with `code`, `kind`, `error` and `next_step`.

---

**Next:** [Security and administration](19-appendix-security-admin.md) · [Guide index](00-user-guide.md)
