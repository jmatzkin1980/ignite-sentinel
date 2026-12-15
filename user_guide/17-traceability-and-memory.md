# Traceability and memory

## When to use this page

Use it when you want to answer one of these questions: where did this story come from, what does the project say about a topic, what happened lately, why does search look empty after I moved the project, or how do I turn on search by meaning. It also tells a reviewer or an IT person what is stored where and what is downloaded.

The example is **ALTA_PROV**, the made-up supplier registration project, in the state that [Deliver and follow](06-deliver-and-follow.md) left it in (brief, PRD, specs and one story). Terms such as trace, context pack or governed artifact are in the [glossary](01-what-is-ignite-sentinel.md). The files themselves are in [What each step produces](14-what-each-step-produces.md).

## The three layers

<!-- Diagram source: user_guide/images/traceability-layers.mmd (re-render with tools/render_doc_diagrams.py) -->
![The workspace files are the truth; the traceability graph and the memory search index are built from them, and the context packs for agents come from the memory.](images/traceability-layers.svg)

| Layer | Where | Role | If it disagrees with the truth |
|---|---|---|---|
| **Truth** | `workspaces/<PROJECT_ID>/` | The versionable artifacts. Authority for requirements, gaps, decisions, specs, backlog, tests and changes. | It wins. |
| **Traceability** | `3_deliverables/traceability` | Who derives from what: raw input to gap to requirement to spec unit to story to test. | Rebuilt by the next mutating command. |
| **Memory** | `.sentinel/cache/memory` | A local search index over the truth, so an agent loads only the context it needs. | Rebuild with `/reindex`. |

> [!IMPORTANT]
> Memory is never authority. If memory and a source file disagree, the source file wins.

## Ask it like this

| You say | Section |
|---|---|
| "What do the sources say about the approval threshold? Show me the best passages." | [Find what was said about a topic](#find-what-was-said-about-a-topic) |
| "Prepare a context bundle about the approval threshold for the developers." | [Give an agent a focused bundle](#give-an-agent-a-focused-bundle) |
| "What happened on ALTA_PROV recently? Last ten events." | [See what happened recently](#see-what-happened-recently) |
| "Where did US-001 come from? Rebuild the traceability and show me the matrix." | [Traceability: where did this come from](#traceability-where-did-this-come-from) |
| "Does the project already say who approves a high-value registration?" | [The knowledge base: typed pieces](#the-knowledge-base-typed-pieces) |
| "I moved the project folder. Rebuild the search memory, then check health." | [You moved or cloned a project](#you-moved-or-cloned-a-project) |
| "Is semantic memory installed? Turn it on." | [Search by meaning (semantic memory)](#search-by-meaning-semantic-memory) |
| "The machine cannot install LanceDB. Does Sentinel still work?" | [When memory runs in degraded mode](#when-memory-runs-in-degraded-mode) |

## Find what was said about a topic

You need to know what the sources and the decisions say about a topic ("approval threshold", "tax number") without reading every file.

**Tell the assistant:** "What do the sources say about the approval threshold? Show me the best passage."

**What it does:** it searches the local memory and returns the best-matching passages, each with the file, the section and the line numbers, so you can open the place it came from. It only reads: no file of the project changes (the usual log lines are added, as for any read-only command).

```text
/retrieve ALTA_PROV --query "approval threshold" --workflow discovery --limit 1 --summary-only
```

`--workflow` says what the context is for (`discovery`, `sync`, `specs`, `implementation`, or free text). A real result (abridged: most fields and the long text are cut with `...`, and the paths printed in full on your machine start at `workspaces/` here):

```json
[
  {
    "score": 1.1786,
    "project_id": "ALTA_PROV",
    "artifact_id": "PRD-001",
    "artifact_type": "prd",
    "domain": "product",
    "section_path": "ALTA_PROV - Core Requirements > 4. Functional Requirements",
    "line_start": 50,
    "line_end": 55,
    "summary": "| ID | Requirement | Priority | Source |\n| --- | --- | --- | --- |\n| FR-01 | Purchasing needs a supplier registration form in the backoffice. | ...",
    "why_retrieved": "lexical match; LanceDB RRF match via hash_embedding (vector_rank=4, fts_rank=2); recency boost (iteration 1)",
    "read_plan": {
      "source_path": "workspaces/_own/projects/ALTA_PROV/3_deliverables/prd/prd.md",
      "section_path": "ALTA_PROV - Core Requirements > 4. Functional Requirements",
      "line_start": 50,
      "line_end": 55
    },
    "...": "..."
  }
]
```

Each result has `why_retrieved` and a **`read_plan`**: `source_path`, `section_path`, `line_start` and `line_end`. When the summary is not enough, open that exact section. `source_path` is written as `workspaces/_own/projects/<id>/...`, relative to the repository root.

| Goes in | Comes out |
|---|---|
| `workspaces/_own/projects/ALTA_PROV/.sentinel/cache/memory` (the index), your query | The best passages on screen, with `read_plan` anchors. Nothing is written. |

**How you know it worked.** The passages quote the text you were looking for, with the file they come from.

### Options of `/retrieve`

| Option | Effect |
|---|---|
| `--query`, `--workflow` | What to look for and for which workflow. |
| `--limit N` | Number of results (default 5). |
| `--domain`, `--trace-id`, `--artifact-type` | Filter by domain, trace id or artifact type. |
| `--iteration-min N` | Only chunks from iteration N on (default 1). |
| `--status STATUS` | Only rows with that status: `active`, `contradicted`, `superseded` or `retired`. Without it, only current rows are returned (see below). |
| `--as-of DATE` | The rows that were valid at that moment, whatever their status today. An ISO date or date-time; a bare date means the end of that day, UTC. |
| `--include-history` | Also return superseded and retired rows, each with its status. |
| `--language`, `--sensitivity`, `--section` | Progressive-disclosure filters. |
| `--max-chars N`, `--summary-only` | Keep the answer short. |
| `--order relevance` (default) or `recency` | Rank by relevance, or reorder newest-first. |
| `--timeline` | A newest-first list of what changed and when (changes, impact reports, gap resolutions, interactions). Needs no `--query`. |
| `--write-pack` | Also save the result as `.sentinel/cache/packs/<workflow>.json`. |

### Current rows, history and a point in time

Every memory row has a status:

| Status | Meaning | Returned by default |
|---|---|---|
| `active` | Current content. | Yes |
| `contradicted` | Current, but contradicted by other content. Reserved: nothing sets it yet. | Yes |
| `superseded` | The source was replaced by a newer version (`/sources ... --superseded-by F-NN`). The row names the newer source in `superseded_by`. | No |
| `retired` | The source was retired (`/sources ... --retire`). | No |

By default `/retrieve`, context packs and the timeline return **current** rows only (`active` and `contradicted`), so an old version of an answer never comes back as if it were in force. Two options look further:

- `--include-history` returns every row, current or not. Each hit carries its `status`, and `why_retrieved` ends with `; superseded by F-NN` or `; retired`.
- `--as-of DATE` returns what was valid at that moment: rows that had become current by then (`valid_from`) and had not yet been replaced or retired (`invalid_at` empty or later). Use it to answer "what did we know on 1 November?".

`--status` narrows to one status (for example `--status superseded` lists only the replaced passages); it wins over the other two.

```text
/retrieve ALTA_PROV --query "approval reminder" --workflow discovery --include-history
/retrieve ALTA_PROV --query "approval reminder" --workflow discovery --as-of 2026-11-01
```

Every hit carries `status`, `valid_from`, `invalid_at` and `superseded_by`. `valid_from` is the event time of the content: when it entered the workspace (the `registered_at` of its row in the source registry, else the time it was first indexed). `invalid_at` is the time the source registry recorded the retire or supersede (`/sources --retire` or `--superseded-by`), so a rebuild from an empty memory keeps it; a source retired before 0.53.0 has no such record and its rows carry the time they were marked. It stays empty while the row is current. Timeline events also carry `status` and their event time `event_at`.

## Give an agent a focused bundle

You want a developer, or a coding agent, to read a small bundle instead of the whole project.

**Tell the assistant:** "Prepare a context bundle about the approval threshold for the developers."

**What it does:** it runs the same search and also saves the result.

```text
/retrieve ALTA_PROV --query "approval threshold" --workflow implementation --write-pack
```

The bundle is saved as `.sentinel/cache/packs/implementation.json` (the file name is the workflow). Without `--write-pack` the matches are only shown on screen. A **context pack** is a snapshot of what was retrieved for a workflow, so a downstream agent or a reviewer can audit the context used: it records the query, filters, backend, source hashes, retrieved rows and the active embedder.

| Goes in | Comes out |
|---|---|
| your query and `--workflow implementation`, the memory index | `workspaces/_own/projects/ALTA_PROV/.sentinel/cache/packs/implementation.json` |

The packs Sentinel writes by itself:

| Pack | Written by | Content |
|---|---|---|
| `.sentinel/cache/packs/<workflow>.json` | `/retrieve --write-pack` | Whatever you asked for. |
| `discovery_focus.json`, `sync_focus.json` | `/ingest`, `/sync` | Pointer-only packs: summaries plus `read_plan` anchors. |
| `specs_generation.json` | `/specs` | Section-level retrieval behind the PRD, with `coverage_map` and `coverage_score`. |
| `backlog_generation.json` | `/backlog` | Retrieval behind epics and stories, plus a mini-context per story. |
| `implementation_readiness.json` | `/backlog` | Per-story handoff: readiness, required domains, execution contract, validation contract. |
| `slice_plan.json` | `/backlog` | Implementation order: enabler phase, waves, checkpoints, per-story handoff. |

**The documents do not quote the hits.** The governed Markdown (PRD, specs, backlog) never pastes retrieval results. For example, the PRD of ALTA_PROV has a section "Context Retrieved From Memory" that is only a table naming each need and the pack that holds the hits (`.sentinel/state/specs/specs_generation.json`). The hits themselves stay in `.sentinel/cache/packs/*.json`. Open the pack when you want to audit what informed a document.

Use packs when a workspace is too large to load fully, when a skill needs only part of it, when you want to keep what informed a workflow, or when you review change impact. Multi-section packs share one character budget and de-duplicate chunks across sections; the pack reports `disclosure_budget` and `candidate_source` (`lancedb-ann` or `json-fullscan`).

`/context-request` is a different thing: it writes Markdown requests for the technology, design, quality, frontend and backend teams to `2_work/context_requests` (for example `technology_context_request.md`). With `--domain` it writes only that Markdown file. The status file `.sentinel/state/context_requests/ctx_lifecycle.json` appears when you move a request through its states with `--id ... --status ...`. See [What each step produces](14-what-each-step-produces.md).

## See what happened recently

**Tell the assistant:** "What happened on ALTA_PROV recently? Last three events."

**What it does:** it lists the newest changes, impact reports, gap resolutions and interactions first. It is a quick way to catch up.

```text
/retrieve ALTA_PROV --timeline --limit 3
```

A real result (abridged: the second and third events and long fields are cut, and the path is shortened):

```json
{
  "project_id": "ALTA_PROV",
  "backend": "lancedb-hybrid",
  "count": 3,
  "events": [
    {
      "artifact_id": "CTX-07-CHANGES-SOURCE-LOG-MD",
      "artifact_type": "change_context",
      "title": "source_log",
      "indexed_at": "2026-11-28T21:25:04+00:00",
      "index_seq": 46,
      "iteration": 1,
      "domain": "product",
      "section_path": "Source log - ALTA_PROV",
      "source_path": "workspaces/_own/projects/ALTA_PROV/2_work/sources/source_log.md",
      "summary": "# Source log - ALTA_PROV ..."
    },
    "..."
  ]
}
```

## Rebuild the search memory

**Tell the assistant:** "Rebuild the search memory for ALTA_PROV."

```text
/reindex ALTA_PROV
/reindex ALTA_PROV --full
```

`/reindex` is mutating, but it only refreshes the index; it never changes a governed file. By default it is incremental: an artifact with the same hash, chunking version and embedding version is skipped, unless the LanceDB table has lost its rows, in which case it is embedded again. Switching embedders (for example after turning on semantic memory) changes the embedding version, so the next `/reindex` embeds everything again. `--full` rebuilds every chunk. A real `--full` run ends with:

```json
{
  "...": "...",
  "count": 37,
  "embedded_count": 37,
  "skipped_count": 0,
  "duplicates": [],
  "retired_skipped": [],
  "retired_removed": [],
  "full": true
}
```

(Abridged: the list of 37 `indexed` ids at the start is cut. A plain `/reindex` on an unchanged project lists most ids under `skipped` and only re-embeds a few.)

- `duplicates`: source-folder files left out because the same content is already indexed (for example a file `/sync` registered in its kind folder under `1_sources/`, which is indexed once through its graph node).
- `retired_skipped`: the ids of retired sources. Their rows are indexed and marked `retired`: not skipped, but not served by default.
- `retired_removed`: every id marked non-current (retired or superseded). The rows stay in the index; the key keeps its old name for scripts.

Run it after a clone, after adding files to the source folders under `1_sources/`, and when `/health` reports a freshness warning.

| Goes in | Comes out |
|---|---|
| the workspace files | `workspaces/_own/projects/ALTA_PROV/.sentinel/cache/memory` rebuilt (`lance/`, `memory.json`, `artifact_manifest.json`) |

`/health` warns when context changed after the backlog was generated, names stories marked `Stale` because a spec unit changed, reports knowledge staleness after `/sync` or `/resolve-gaps`, and names stories whose Definition of Done is blocked by open implementation feedback. Re-index and retrieve before handing work to implementation; regenerate artifacts only for a material change to scope, acceptance criteria, dependencies or execution contracts.

### What is in the index

`/ingest`, `/sync`, `/resolve-gaps`, `/self-review` and `/reindex` refresh the whole index. Most other commands that write an artifact (`/maturity`, `/specs`, `/backlog`, `/quality`, `/annotate`, `/challenge`, `/scrutinize`, `/assume`, `/compose`, `/context-request`, `/refine-backlog`, `/implementation-feedback` among them) index that artifact as they write it. The index holds:

- every artifact that has a path in the graph (except `source_synthesis.md`, which only repeats already-indexed citations);
- the source folders: every kind folder of `1_sources/` (`request/`, `answers/`, `meetings/`, `conversations/`, `design/`, `technology/`, `regulations/`, `product/`, `quality/`), the `1_sources/` root (unsorted files) and the `1_sources/` of each change under `4_changes/CHG-NNN/`;
- the trace edges.

These source folders are inputs owned by the people who give them. Sentinel retrieves and cites them; it does not replace them with generated technical or design specs.

Memory tags each chunk with a domain taken from the kind of its source, never from the file name:

| Kind folder under `1_sources/` | Memory domain |
|---|---|
| `request/`, `answers/`, `meetings/`, `conversations/` | `product` |
| `design/` | `design` |
| `technology/` | `technical` |
| `regulations/` | `compliance` |
| `product/` | `business` |
| `quality/` | `quality` |
| the root (unsorted) | `product` |

The table is the `kinds` block of `sentinel/templates/source_routing.json`. A file you drop in a kind folder and a file Sentinel copied there from outside with `--kind` are the same thing to memory: what counts is the folder the source sits in. More on bringing in a source in [A new source midway](10-new-source-midway.md).

### Linked library documents

A document of the client library that a project linked with `/sources PROJECT --link L-NN` is indexed like the project's own sources: its memory chunks carry `linked: true` and `client_id`, and a citation of its library path names the project's `F-NN` row. The row pins the library file's `sha256`; if the file is edited by hand afterwards it is a candidate new version, shown in `/status` and `/health` and not read as evidence until you restore it or register it with `/library CLIENT --version L-NN PATH`. A library file the project did not link is never evidence for it, and neither is one linked only by another project. A bare `/sync` reads the project's `1_sources/` and the files of its current linked rows. A `.docx`, `.xlsx` or `.pptx` (in the project's `1_sources/` or linked from the library) is read, cited and indexed through its stored, redacted text extraction (`.sentinel/state/extracted/<F-NN>.md`, or the library's `<L-NN>.md`), only while it matches the document's hash; its memory chunks keep the document's own path, so retiring or superseding its row marks them too. The unredacted original kept in `.sentinel/cache/originals/` is never read, indexed or exported. `/export` bundles the linked files under `<export folder>/linked/` with `LINKED.md`, so what you hand over keeps its provenance (F-NN, L-NN, hash, library path). See [`sources`](16-command-reference.md#sources) and [`library`](16-command-reference.md#library).

### Retired and superseded sources stay in memory, marked

When you retire a source with `/sources PROJECT_ID --id F-NN --retire`, or replace it with `--superseded-by F-NN`, its memory rows are **marked**, not removed: the rows of the path it came in under and of Sentinel's copy in its kind folder under `1_sources/` get the status `retired` or `superseded`. A file belongs to the source row its latest record in `.sentinel/state/source_manifest.json` points at, so a file whose content later changed belongs to the newer row and stays current.

- The mark is applied at once, with no `/reindex` needed.
- `/reindex`, with or without `--full`, and `/ingest` index those files like any other and keep the mark (and its `invalid_at`).
- `/retrieve`, context packs and the timeline leave them out by default. `--include-history` and `--as-of` reach them, each hit with its status.
- Nothing is deleted: the files, their graph nodes, their memory rows and Sentinel's own reports about the source (the impact report, for example) stay.

A source brought back with `/sources PROJECT_ID --id F-NN --current` (or `--expire`) is current again at once, with no `/reindex`.

Editing a file in place (same path, new content) is different: its chunks are replaced, and the previous content is not kept as history. `--as-of` and `--include-history` cover only sources retired or superseded in the registry. Versioned history of in-place edits is planned for a later release (R2).

## You moved or cloned a project

**Tell the assistant:** "I copied the ALTA_PROV folder into a new repository. Rebuild the search memory for it, then check health."

Because nothing absolute is stored, you can move a workspace folder, clone it from git, or copy it to another machine. Two rules keep a workspace portable:

1. **Citations are repo-relative.** Every path a generated artifact cites (backlog anchors, the traceability matrix, reports, exports, context packs, `read_plan` anchors) is written as `workspaces/<PROJECT_ID>/...`, relative to the repository root. The same text works wherever the workspace lives, and you can open it as is from the repo root.
2. **Storage is workspace-relative.** The graph (`traceability_graph.json`), the memory files and the artifact pointers in `state.json` store paths relative to the workspace folder, never absolute ones. (The JSON a command prints on screen may show full paths on your machine; the files hold relative ones, for example `"path": "1_sources/request/request_alta_en.md"`.)

The steps:

1. Put the folder at `workspaces/<PROJECT_ID>/` in the new repository.
2. Run `/reindex PROJECT_ID`. This rewrites any absolute path left by an older workspace or by the old location, and rebuilds the index. `.sentinel/cache/memory` is git-ignored, so after a clone the index must be rebuilt anyway.
3. Run `/health PROJECT_ID`. It names any node that still points outside the workspace.
4. Run `/doctor`. It reports how many absolute paths remain in the graph or memory of each workspace and tells you to run `/reindex`.

```text
/reindex ALTA_PROV
/health ALTA_PROV
/doctor
```

On a copied ALTA_PROV workspace (no absolute paths left in it) `/health` answers `"verdict": "CLEAN"` and the `/doctor` check `workspace state schema and portable paths` is `PASS` with the detail "every workspace is on the current schema with portable paths". A path that lies outside the workspace is kept as it is and reported, not guessed. Release mirrors under `.sentinel/cache/series` are rebuilt by the release commands; they do not need moving.

If `/health` lists under `pending` that a node "is not indexed in memory", the cause is the same: the index is not versioned. Run `/reindex PROJECT_ID`. It is pending, not a blocker: health stays `CLEAN` and `/backlog` still runs.

## Traceability: where did this come from

Every item Sentinel writes has an id and a link to what it came from: a source (`F-01`), a gap (`GAP-...`), a requirement (`REQ-...`), the PRD (`PRD-...`), a spec unit (`SPEC-U-...`), an epic (`EPIC-...`), a story (`US-...`), an acceptance criterion (`AC-...`), a test case (`TC-...`), a change (`CHG-...`). Together these links answer "where did this story come from?" and "what does this change affect?".

**Tell the assistant:** "Rebuild the traceability of ALTA_PROV and show me the matrix."

```text
/trace ALTA_PROV
```

`/trace` is a mutating command: it rewrites the matrix and the graph view. The graph is also refreshed automatically after any other mutating command, so you rarely need to run `/trace` by hand. With `--release rN` it writes under `3_deliverables/releases/R<n>/traceability/`, and the release graph is merged into the project graph. With `--reviewed EVT-NNN` (and optionally `--reason`) it records that you reviewed the links a semantic change flagged; see [A new source midway](10-new-source-midway.md). A note in plain prose does not clear that review.

| Goes in | Comes out |
|---|---|
| the workspace files | `.sentinel/state/traceability_graph.json` (the graph), `3_deliverables/traceability/traceability_matrix.md` (a table of source-to-target links), `3_deliverables/traceability/traceability_graph.md` (the graph as a Mermaid diagram), `.sentinel/state/command_protocol_log.md` (the last 25 commands in plain text; the full log is `.sentinel/state/command_log.jsonl`) |

A real line of the matrix:

```text
| `RAW-001` | raw_input | `REQ-001` | requirement | extracts | product | active |
```

Sentinel records evidence, staleness and feedback. It does not run your tests and it does not rewrite backlog scope on its own. There is no export of the graph to another tool: the files above are what exists.

### What enters the graph

| Event | Node | Link |
|---|---|---|
| `/ingest` | raw input, seeds, gaps, decisions, the knowledge ledger | linked from the raw input |
| `/annotate`, `/challenge`, `/scrutinize` | an agent record per pass | the raw input to the gap report |
| `/story-status` | `story_status_change` | `updates_story_status`; with `--evidence PATH` also `story_acceptance_evidence`, `acceptance_evidence_for` |
| `/sync` | change event, impact report, `story_staleness` when a spec unit changed | `may_impact` |
| `/implementation-feedback` | `implementation_feedback` | `feedback_from_implementation`; may open a feedback gap |
| `/specs`, `/backlog` regeneration | `regeneration_diff` | `triggers_regeneration` |

### Knowledge ledger and metabolism

`2_work/knowledge_state.md` consolidates what is known by lens (`CONFIRMED`, `ASSUMED`, `OPEN`, `INFERRED`). `/resolve-gaps` and `/sync` rebuild it after confirmations or explicit invalidations. Impact reports name the affected `KLU-*` units and the stale downstream artifacts. Sentinel never invents a replacement fact: a validated assumption becomes confirmed because a gap answer closed it, and an invalidated assumption goes back to open until a BA supplies new evidence.

When a change note carries scope cues such as "no longer", "replace", "out of scope" or "instead", `/sync` marks the affected links as suspicious and lists them in the impact report and in `/health`. A BA decides whether to regenerate. If a semantic embedder is active, `/sync` also lists assumptions that look related to the change by meaning, as **Associative Impact Candidates (BA review)**. These are suggestions only; nothing is closed or invalidated automatically.

## The knowledge base: typed pieces

The knowledge base (KB) is the list of **pieces**: small, typed and cited facts that the governed artifacts already state. A piece is never invented: it exists only because a decision, a glossary term, a harvest entry, a prototype screen, an extracted rule or an answered gap says it, and it carries the citation of the source it comes from (`F-NN:line` for a verbatim quote; a decision taken from an answers file shows `F-NN ≈ text`, which is not a verbatim quote and has no line). A piece with no citation that names a source is never `confirmed`: it is kept as `inferred`, so it is never offered as an answer to a gap.

**Tell the assistant:** "Does ALTA_PROV already say who approves a high-value registration?"

```text
/knowledge ALTA_PROV --search "who approves a high-value registration"
/knowledge ALTA_PROV --list --kind decision
/knowledge ALTA_PROV --show decision:GAP-SCOPE --expand 1
/knowledge ALTA_PROV --history term:cuit
/knowledge ALTA_PROV --show term:cuit --as-of 2026-12-13T12:00:00+00:00
```

### Kinds, by lens

| Lens | Kinds (examples) |
|---|---|
| `interactions` | `decision`, `feedback`, `commitment`, `question_raised` |
| `design` | `screen`, `journey`, `journey_step`, `behaviour`, `message`, `component` |
| `technical` | `service`, `endpoint`, `contract`, `data_entity`, `field`, `format`, `system_fact` |
| `business` | `business_rule`, `regulation`, `policy`, `term`, `actor`, `requirement`, `acceptance_criterion`, `fact`, `assumption` |

Filter with `--kind` and `--lens`. A piece id is stable and readable (`term:cuit`, `decision:GAP-SCOPE`).

### Statuses and the four timestamps

A piece is `current` (in force) or `superseded` (its statement changed, or nothing states it any more). Nothing is deleted: a superseded piece stays queryable with `--include-history`, `--history` or `--status superseded`. A search returns `current` and `contradicted` pieces by default.

Each piece carries four times:

| Time | Meaning |
|---|---|
| `valid_from` / `valid_to` | When the fact holds in the world, when the source says so. |
| `recorded_at` | When Sentinel first recorded it. It does not move while the statement stays the same. |
| `retracted_at` | When the piece stopped being stated. Empty while it is current. |

`--as-of TIME` answers "what did the project know at that moment?" from `recorded_at` and `retracted_at`.

### Where it lives and what feeds it

The ledger is `.sentinel/state/discovery/knowledge_pieces.json`, one per project. It is rebuilt from the governed artifacts: closed decisions (a deterministic backfill, so a workspace whose ledger was never built gets its pieces on the first `/reindex`), the prototype inventory, `/harvest`, the glossary, the `KLU-*` units of the knowledge ledger and a confirmed `/extract`. `/reindex` and the mutating commands refresh it; `/knowledge` never builds it. A project without a ledger answers `pieces: []` and `/reindex PROJECT_ID` as the next step.

The ledger is the authority; the memory rows derived from it are an aid. A piece id never changes across `/reindex --full`, and LanceDB and the JSON fallback return the same hits.

### Search before asking

> [!IMPORTANT]
> Search the KB (`/knowledge --search`, or `sentinel_kb_search` over MCP) before asking the BA or the client. The answer carries an `evidence` flag: `present` (cite the piece's `F-NN:line`), `weak` (a lead, not an answer) or `none`. With `none`, register a gap or `[PENDING INPUT]`; never answer.

- **Candidates on new gaps.** When a gap opens, Sentinel looks its question up once and records the lookup in `.sentinel/state/discovery/kb_candidates.json` (one per project and one per change). Only a `current`, confirmed piece with `evidence: present` becomes a candidate. The gap stays `OPEN`: a candidate never closes or pre-decides it.
- **The BA confirmation page.** Those questions are left out of the client interview script. `/export PROJECT_ID --artifact gaps --format interview` writes them to a separate BA-only page, `gaps-interview-ba.md`, next to `gaps-interview.md`, under "Confirm with the BA — already in the knowledge base", with the piece and its citation. Do not send that page to the client. The BA confirms or corrects: `/gaps PROJECT_ID --accept-kb GAP-ID --piece PIECE_ID --by NAME` accepts the piece (Sentinel checks the live ledger again: the piece is still `current`, confirmed, cited with an `F-NN` quote and one of the gap's candidates) and closes the gap with a decision row naming who and the citation; otherwise `/resolve-gaps` closes it with the client's answer. When nothing is left to confirm, the page is removed.
- **Soft warning.** `/health` warns, without blocking, about a gap that was opened without a KB lookup.
- **Retrieval plans.** The `/specs` and `/backlog` plans include a `kb` section, so generation reads the confirmed pieces too.

### Plain `/retrieve` hides the pieces (except in downstream workflows)

The pieces are also rendered into memory as documents of type `kb_<kind>` (`kb_term`, `kb_decision`...). A plain `/retrieve` does not return them, so they do not crowd out source passages. They appear for the downstream workflows `--workflow specs`, `--workflow backlog` and `--workflow implementation`, or when you give `--artifact-type kb_<kind>` or a `--trace-id`. Every other workflow (`discovery`, `sync`, `maturity`...) and the retrieval that `/specs` and `/backlog` run internally leave them out. To query the pieces as pieces, use `/knowledge`.

The MCP tools `sentinel_kb_search`, `sentinel_kb_get`, `sentinel_kb_history` and the resources `sentinel://<project>/kb/core` and `sentinel://<project>/piece/<id>` are described in the [command reference](16-command-reference.md#knowledge-base-read-only); the `/knowledge` options are under [`knowledge`](16-command-reference.md#knowledge).

## Search by meaning (semantic memory)

By default Sentinel finds text by its words. **Semantic memory** adds search by meaning, so "who approves a supplier" also finds a passage that says "the Head of Purchasing signs off", and a question in Spanish finds an English passage. It is optional. Without it everything works; only the ranking of `/retrieve` is less smart.

**Tell the assistant:** "Is semantic memory installed on this machine?"

**What it does:** it runs the check below. Nothing is downloaded and the network is not used.

```text
/setup --status
```

(`/setup --semantic-memory --status` is the same command.) A real answer on a machine where it is not installed (the path is on your own disk):

```json
{
  "status": "missing",
  "path": "<your home>\\models\\potion-multilingual-128M\\73908c3438cf",
  "files": []
}
```

**Tell the assistant:** "Turn on semantic memory."

**What it does:** it runs `/setup --semantic-memory`. This is the one thing in Sentinel that uses the network: it downloads one model (about 512 MB, the pinned `minishlab/potion-multilingual-128M`), only over https from `huggingface.co` and its subdomains, and it checks every file's sha256 and size before using any of it. Sentinel never downloads, except /setup --semantic-memory, which runs only when you ask for it (you, or your agent at your request in chat) and which checks every file's sha256 before using it. It is never automatic, no other command starts it, and retrieval never calls an outside service.

```text
/setup --semantic-memory
/setup --semantic-memory --offline-from FOLDER
/setup --semantic-memory --status
```

- In Kilo Code the assistant asks your permission first, because Kilo does not pre-approve `/setup`. Every other Sentinel command runs without a prompt.
- On a machine that cannot reach the model host, prepare the model files on an approved machine and use `--offline-from FOLDER`: same sha256 and size checks, no network.
- `/setup` never installs Python packages for you. If the `model2vec` package is missing it stops before downloading and prints the `pip` command, which you run through your organization's own index.
- After it installs, run `/reindex PROJECT_ID`: a new embedder changes the embedding version, so the index is rebuilt with it.

What a refusal looks like. `/setup` with neither `--semantic-memory` nor `--status` exits with code 3 and names both ways forward:

```text
sentinel error: /setup needs --semantic-memory (install) or --status (re-verify the installed model).
next step: /setup --semantic-memory --status (skill: sentinel-health)
```

`--root` decides only which repository's workspaces are reindexed (the install command); the model itself always lives in `SENTINEL_HOME`, so `--root` never moves it. This is by design: one model serves every workspace on the machine, so there is nothing to move.

With `--offline-from FOLDER` the folder is checked first (a missing folder or a missing model file exits 3 and names it), before the `model2vec` package. Known limit: the `/setup` messages are English only, because `/setup` has no project and so no workspace language.

With the extra package missing it exits with code 4 (a requirement is missing) and names the command to run (the path to Python is left out here):

```text
sentinel error: model2vec is not installed; run ... -m pip install model2vec sentence-transformers, then retry. Install with the same Python that runs Sentinel.
next step: ... -m pip install model2vec sentence-transformers
```

Exit code 3 means bad input: a folder without the model files, a failed download or a checksum that does not match. The hosts it may reach and the offline steps are in the [security appendix](19-appendix-security-admin.md), and the install side is in [Install](02-install.md). `/doctor` shows whether the semantic embedder is active (`memory embedder: semantic local (optional)`: `WARN` while the fallback is used, never an error).

## When memory runs in degraded mode

Many locked-down machines cannot install native packages such as LanceDB. This is a supported mode, not an error.

**Tell the assistant:** "The machine cannot install LanceDB. Does Sentinel still work? Check it."

- The whole lifecycle, from `/init` to `/validate`, works.
- Retrieval runs in `json-hybrid` mode: lexical search over a local JSON index with a deterministic hash embedding.
- `/doctor` reports `memory dependency: lancedb (optional)`, `LanceDB local open/create` and `memory backend mode` as `WARN`, marks them as a healthy state, and the verdict stays `PASS`. The other optional pieces you did not install (the semantic embedder, `sentence_transformers`, `mcp`) are `WARN` too.
- When LanceDB is installed and not disabled, `/doctor` also runs `workspace filesystem supports LanceDB`: it warns if the `workspaces/` folder sits on a FAT, FAT32 or exFAT volume (LanceDB commits use hard links, which those filesystems lack). Use the JSON backend (`SENTINEL_MEMORY_BACKEND=json`) or move the workspace to an NTFS or ext4 volume. If the filesystem cannot be detected, nothing is reported.
- `/health` records `memory_backend` and the reason in `health_report.json`; this alone does not make a project `DIRTY`.
- You lose vector-similarity ranking in `/retrieve`. Traceability is untouched.

To see it without removing anything, the environment variable `SENTINEL_MEMORY_BACKEND=json` forces the JSON index even when LanceDB is installed. A real `/doctor` run in that mode (abridged: only the memory checks are shown, and the verdict is the first field of the answer):

```json
{
  "verdict": "PASS",
  "...": "...",
  "checks": [
    {"name": "memory dependency: lancedb (optional)", "status": "PASS", "detail": "available (0.33.0)"},
    {"name": "LanceDB local open/create", "status": "PASS", "detail": "local table probe succeeded"},
    {"name": "LanceDB pinned version", "status": "WARN", "detail": "lancedb 0.33.0 is installed but memory.txt pins 0.40.0: retrieval may rank hits differently. Install the pinned version: python -m pip install -c constraints/memory.txt lancedb==0.40.0"},
    {"name": "memory backend mode", "status": "WARN", "detail": "json-hybrid; degradation cause: disabled by SENTINEL_MEMORY_BACKEND=json"}
  ]
}
```

(The checks are printed one object per block in the real answer; here they are folded to one line each. In this run LanceDB was installed, so its own checks were `PASS`; on a machine without it they are `WARN` as listed above.) The check `LanceDB pinned version` is a warning when the installed LanceDB differs from the one pinned in `constraints/memory.txt`: the search then still works, but hits may rank differently. The real `/health` in that mode:

```json
{
  "verdict": "CLEAN",
  "...": "...",
  "memory_backend": "json-hybrid",
  "memory_backend_degradation_reason": "disabled by SENTINEL_MEMORY_BACKEND=json"
}
```

And a pack written in that mode says `"backend": "json-hybrid"` and `"candidate_source": "json-fullscan"`.

To enable the vector layer later: install the `memory` extra, then run `/reindex PROJECT_ID` to rebuild the index. On a machine without internet, the offline wheel steps are in the [offline extras section of the security appendix](19-appendix-security-admin.md#offline-extras).

## Declarative retrieval plans

`/specs` and `/backlog` read section plans from `sentinel/retrieval_plans/specs_generation.json` and `backlog_generation.json`. Each section declares a query, filters, limit, budgets, preferred source sections and lenses. `filters.kind` narrows a section to one source kind (`technology`, `design`...; an unknown kind is refused); knowledge-base piece kinds go under the section's `kb.kinds` instead. To tune retrieval for a section, edit the plan JSON in your clone and re-run the command; no Python change is needed. Story execution contracts carry the cited anchors as `execution_contract.<signal>.anchor`.

## Privacy

Sentinel is local-first.

- `privacy_mode: local-only` is the default; the index lives under the workspace.
- Semantic embeddings, when enabled, run only from local packages and local model files. Retrieval never calls an external embedding API. Sentinel never downloads, except /setup --semantic-memory, which runs only when you ask for it (you, or your agent at your request in chat) and which checks every file's sha256 before using it. Ask in chat to turn on semantic memory and your agent runs it at your request; see [`/setup`](16-command-reference.md#setup).
- Hash embeddings are deterministic and local, and remain the fallback for restricted environments.
- Do not use remote MCP servers, external vector databases or external embedding APIs for client data unless that is approved outside this framework.

See [secure environments](19-appendix-security-admin.md).

## If a command takes too long

If `/ingest`, `/brief`, `/sync` or `/reindex` has run for minutes with no output on a machine with little free memory, stop it and repeat it with `SENTINEL_MEMORY_BACKEND=json` (PowerShell: `$env:SENTINEL_MEMORY_BACKEND = "json"`). Nothing is lost in what the commands write; you give up the vector candidates of `/retrieve` (semantic retrieval), which falls back to the lexical full scan of the JSON index described [above](#when-memory-runs-in-degraded-mode), and it is slower on a big workspace. Once memory is available again, remove the variable and run `/reindex PROJECT_ID`. A stopped command can leave a `.sentinel/cache/lock` file; the lock itself is released by the operating system, so nothing has to be cleared (if exit 6 persists, end the old process: [the full steps](13-when-something-went-wrong.md#a-command-takes-too-long)). A hang was not reproduced in testing, so this is a precaution.

Sentinel sets `LANCEDB_LOG=error` for its own process (a value you set yourself wins), so the `WARN lance::dataset::write::insert ... it will be created` line LanceDB writes when it first creates its table does not appear. If you see it with your own setting, it is information, not a failure.

## If something goes wrong

Start with [When something went wrong](13-when-something-went-wrong.md). The ones from this page:

| What you see | What it means and what to do |
|---|---|
| `sentinel error: /retrieve requires --workflow unless --timeline is used` (exit 3) | A search needs to know what the context is for. Add `--workflow discovery` (or another), or use `--timeline`. |
| `sentinel error: /retrieve requires --query unless --timeline is used` (exit 3) | Say what to look for with `--query "..."`, or ask for `--timeline`. |
| `/retrieve ... --change CHG-009` returns `[]` | Nothing is refused: no change has that id, so nothing matches. Check the id with `/status ALTA_PROV`. |
| `/knowledge --search` answers `"evidence": "none"` | The project does not state it. Register a gap or leave `[PENDING INPUT]`; never answer from memory. If the ledger is empty (`pieces: []`), run `/reindex PROJECT_ID` first. |
| `sentinel error: unknown piece 'X' in project ALTA_PROV` (exit 3) | The piece id is wrong. List the pieces with `/knowledge ALTA_PROV --list` (filter with `--kind`). |
| Search looks empty or out of date after a clone, or many changes | Rebuild with `/reindex PROJECT_ID`. |
| `/retrieve` never returns a passage you expect | The source may be retired or superseded (`/sources ... --retire` or `--superseded-by`). Add `--include-history` to see it with its status, or bring the source back with `--current`. |
| `/setup` refused (exit 2, 3 or 4) | See [Search by meaning](#search-by-meaning-semantic-memory). Nothing was installed. |
| `/doctor` warns that LanceDB is not the pinned version | Search still works. Install the pinned version it names if you want the same ranking as the team. |

## Next

- [What each step produces](14-what-each-step-produces.md): every folder and file.
- [Command reference](16-command-reference.md): `/retrieve`, `/reindex`, `/trace`, `/health`, `/setup`.
- [Security and administration](19-appendix-security-admin.md): the one download, offline installs, the retention table.

---

## Developer notes: memory internals

None of this is needed to use Sentinel.

### Backend

Memory lives in `.sentinel/cache/memory`. The primary store is a local LanceDB table `ba_memory` under `.sentinel/cache/memory/lance`. When LanceDB is available, Sentinel keeps a full-text index on `text` and combines FTS ranks with vector ranks using reciprocal rank fusion; the same search also generates the candidate set that is then scored and re-ranked. `memory.json` is the JSON fallback and audit copy, and `artifact_manifest.json` is the local artifact manifest. The JSON store holds the verbatim content, and a full scan is the fallback whenever LanceDB is absent, returns nothing or yields stale ids, so `json-hybrid` behaves identically.

LanceDB is a Python dependency installed with `.[memory]`; no database server is needed. It must be installed in the same Python environment that runs `python -m sentinel`. `/doctor` checks the import and a local open/create probe and reports the active backend and any degradation cause. `/health` includes the same fields without marking a project dirty merely because LanceDB is missing.

### Chunks

Chunks are heading-aware and bounded: no chunk is longer than its size limit (900 characters by default). A long paragraph, a big table or a pretty-printed JSON file is split on line boundaries (a table between rows; a single very long line at whitespace, else by characters). Each chunk carries `section_path` and the `line_start` and `line_end` that bound its text, including the prose overlap carried from the previous chunk. A JSON file is chunked as text and says so in its metadata (`chunking_note`). Before indexing, a deterministic local prefix (document title, artifact type, section path, domain, iteration, requirement units) is prepended to the text that is embedded and full-text indexed; the returned `content` and the `read_plan` anchors stay verbatim. The chunking version is `heading-table:v3`. After upgrading to 0.53.0, run `/reindex PROJECT_ID --full` once per project so every file is re-chunked.

Each file is indexed once. A source-folder file that is already a graph node (a file `/sync` registered under `1_sources/`, for example) is left to the node pass, and a copy of the same content in another folder is skipped and reported under `duplicates`. A copy of a retired source, or of a file that no longer exists, is still indexed.

Rows carry these fields:

```text
project_id, id, chunk_id, type, title, content, domain, iteration, status,
file_path, trace_ids, source_hash, chunking_version, section_path,
line_start, line_end, language, confidence, sensitivity, metadata,
indexed_at, event_at, index_seq, valid_from, invalid_at, superseded_by,
scope, embedder, embedding_version, vector
```

`status` is `active`, `contradicted`, `superseded` or `retired` ([above](#current-rows-history-and-a-point-in-time)). `scope` is `{"client_id": null}` for now (one memory per project); the LanceDB table carries it as the nullable `client_id` column. `event_at` and `index_seq` are kept in the JSON rows only; LanceDB carries `valid_from`.

The LanceDB table has a full-text index on `text` (ASCII folding, no stemming, no stop-word removal, no positions) and scalar indexes on `status`, `artifact_type`, `domain`, `language` (bitmap) and `trace_ids` (label list). Writes are upserts keyed by `chunk_id`. An explicit `/reindex` compacts the table; other bulk passes do so once the rows outside the indexes reach 10% of the table (between 50 and 500 rows). Each compaction drops the full-text index, compacts and rebuilds it, on every lancedb version including the pinned 0.40.0 (a plain compaction is not yet proven safe there); a failure or a Rust panic in those steps is recorded as the backend degradation reason and never stops the command, and a missing full-text index is rebuilt the next time the table is opened. One Python filter decides which rows pass the retrieve filters, for the JSON scan and the LanceDB candidates alike; the LanceDB `where` clause only narrows candidates and is never stricter. A table with an older schema is rebuilt from `memory.json` the next time it is opened.

### Ranking

After lexical, semantic and vector signals are merged, a bounded second stage re-scores the shortlist by recency (later iteration, then later event time `event_at`, then index order) and domain coverage. The timeline orders by the same key, so a re-index does not reorder it. Each result exposes `base_score`, `recency_score`, `coverage_score` and the final `score`. An optional neural reranker stays off.

### Embedders

Sentinel auto-detects local embedders in this order: `model2vec` with a local multilingual static model, `sentence-transformers` with a local multilingual model, then the deterministic `hash_embedding` fallback. Every chunk records `embedder` and `embedding_version`.

To enable semantic retrieval offline:

1. Install the extra in the environment that runs Sentinel: `python -m pip install -e .[memory-semantic]`.
2. Ask in chat to turn on semantic memory, or run `/setup --semantic-memory`: it installs the one pinned model (`minishlab/potion-multilingual-128M`) after checking every file's sha256 and size. On an air-gapped machine use `/setup --semantic-memory --offline-from FOLDER` (same checks), and `--status` re-verifies the install without network. If you prefer, make a multilingual model available locally yourself, by pre-seeding the cache or pointing at a folder (these environment variables still override the installed model):

   ```powershell
   $env:SENTINEL_MODEL2VEC_MODEL = "C:\models\potion-multilingual-128M"
   $env:SENTINEL_SENTENCE_TRANSFORMERS_MODEL = "C:\models\paraphrase-multilingual-MiniLM-L12-v2"
   ```

   Models load with `local_files_only` and remote (`http(s)://`) references are refused. If no local model is available, the hash fallback is used silently.
3. Run `/doctor`. The check `memory embedder: semantic local (optional)` is `PASS` with the active level when a model loaded and `WARN` when the hash fallback is active; the detail names each candidate and why it is inactive. The fallback is never an error.

### Eval harness

`tests/test_evals_retrieval.py` scores each fixture with section-level golden queries over a shared distractor corpus and writes a JSON report under `tests/evals/reports/` (newest five kept; see `SENTINEL_EVAL_KEEP_REPORTS`). It compares recall@5, MRR, cross-lingual recall and distractor discrimination by backend and by embedder. With the hash fallback, same-language recall is deliberately below 1.0 and cross-lingual recall is near zero: that gap is the target a local semantic embedder should lift.

---

**Next:** [Integrations](18-appendix-integrations.md) · [Guide index](00-user-guide.md)
