# Big changes in releases

## When to use this page

Use it when a brief, or a change, is more than one delivery can carry, or when the client wants staged delivery. Sentinel can cut the work into releases (`r1`, `r2`, `r3`), derive the specs and stories of each release on its own, close a release when it is done and move scope between releases with a record. It works the same for a whole project and for one change; the change takes `--change CHG-001` on every command.

If one delivery is enough, skip this page: the normal path ([page 05](05-from-brief-to-backlog.md) for a project, [page 08](08-consolidate-and-deliver-a-change.md) for a change) already covers it.

## Ask it like this

| You say | Where it goes |
|---|---|
| "Should this project be split into releases?" (or "...this change...") | [1. Ask whether to split](#1-ask-whether-to-split) |
| "Propose a release series, quoting the brief for each cut." | [2. Propose the releases](#2-propose-the-releases) |
| "Confirm the release split. The BA is Ana Ruiz and the technical team is Platform Team." | [3. Confirm it](#3-confirm-it) |
| "Build the specs and the stories of release r1 only." | [4. Work one release at a time](#4-work-one-release-at-a-time) |
| "Show me the release guide." / "Show me the release summary." | [5. Follow the whole series](#5-follow-the-whole-series) |
| "Close r1. The closing check is in ../compras/r1-closing-check.md." | [6. Close a release](#6-close-a-release) |
| "Move item C-03 from r3 to r2: the client asked for it." | [7. Move scope between releases](#7-move-scope-between-releases) |
| "This change is too big. Split it into releases." | [8. Split a change](#8-split-a-change) |
| "A new requirement arrived after r1 was closed." | [9. A new unit lands on a closed release](#9-a-new-unit-lands-on-a-closed-release) |

## The picture

![A big change split into releases: assess, propose, confirm, derive and close r1, r2 and r3, with the two ways out when a new unit lands on a closed release](images/journey-change-releases.svg)

The picture draws a change. A project follows the same steps without `--change`, from the project brief instead of the change's final brief.

Each release gets its own folder under `3_deliverables/releases/`, next to the files of the whole. The folder is `R1`, `R2` ... in capitals; the id you type stays `r1`, `r2`.

```text
workspaces/_own/projects/ALTA_PROV/
  3_deliverables/
    brief/project-brief.md     the whole project's brief
    releases/
      index.md                 the series index
      release-guide.md         the release guide
      R1/project-brief.md      the brief of release 1 (never edit it by hand)
      R1/specs/  R1/backlog/  R1/tests/  R1/traceability/  R1/views/
      R2/project-brief.md
      R3/project-brief.md
  2_work/series/               split assessment, scope changes
  .sentinel/state/series/      proposal, confirmed partition, scope changes, unit routes (JSON)
  .sentinel/state/releases/r1/ the JSON of release 1
  .sentinel/cache/releases/r1/packs
```

A change keeps the same layout inside its folder: `4_changes/CHG-001/2_work/series`, `4_changes/CHG-001/3_deliverables/releases/` (`index.md`, `release-guide.md`, `R1/project-brief.md`, `R1/specs`, `R1/backlog`, `R1/tests`), `.sentinel/state/changes/CHG-001/series/` and `.sentinel/cache/changes/CHG-001/releases/r1/packs`. The briefs of the releases are rebuilt whenever the whole brief changes.

| Goes in | Comes out |
|---|---|
| The brief (the project brief, or the sealed final brief of the change) | `.sentinel/state/series/proposal.json` (the proposed cut), then `.sentinel/state/series/partition.json` (the confirmed cut, with who closed which release), `3_deliverables/releases/index.md`, `3_deliverables/releases/release-guide.md`, and one `3_deliverables/releases/R<n>/project-brief.md` per release |
| Your decision to move a unit | `2_work/series/scope_changes.md` and `.sentinel/state/series/scope_changes.json` (dated record of every move) |
| The closing check of a release | The release marked closed in `partition.json`, with the evidence file kept |
| `--release rN` on `/specs`, `/backlog`, `/quality`, `/story-status`, `/view`, `/validate`, `/trace`, `/status`, `/next`, `/health` | Their usual files, in `3_deliverables/releases/R<n>/` (`specs/`, `backlog/`, `tests/`, `traceability/`, `views/`), their JSON in `.sentinel/state/releases/r<n>/` |
| `--release rN` on `/implementation-feedback` | `2_work/releases/R<n>/implementation_feedback` (copy and `feedback_report.md`) and `2_work/releases/R<n>/implementation_feedback_gaps.md` |

The feedback of the development team goes to the release it was found in: `/implementation-feedback ALTA_PROV --release r1 --source FILE`. Its findings, its Definition-of-Done block and its questions belong to `r1` (the release's own Definition of Done and `/split --close r1` see them); the project's `/health` does not change. An unknown release is refused with the next step `Run /next ALTA_PROV --release r1.`

Without `--release` a command works on the whole project, and nothing changes for a project that was never split. The state of the project (`.sentinel/state/state.json`) is not touched by a release run.

## 1. Ask whether to split

**Before you start (a project).** The assessment reads a compiled brief of the current format. **Tell the assistant:** "Open ALTA_PROV from ../compras/request.md, process the answers in ../compras/answers.md and compile the brief for a UI project that starts from scratch." That is the request and one round of answers, then the brief with its profile and genesis (the files are `tests/fixtures/inc9b/series_request_en.md` and `series_answers_en.md`, saved as `../compras/request.md` and `../compras/answers.md`):

```text
/init ALTA_PROV
/ingest ALTA_PROV --source ../compras/request.md
/resolve-gaps ALTA_PROV --source ../compras/answers.md
/brief ALTA_PROV --profile UI --genesis greenfield
```

Without that brief, `/split --assess` is refused (exit 4: `/split --assess needs a compiled brief v2: ... does not exist. Run /brief ALTA_PROV --profile UI --genesis greenfield first.`, with the next step `/brief ALTA_PROV --profile UI --genesis greenfield`). After a plain `/brief` it is refused again (exit 3: `a v1 brief cannot be split ... recompile it with /brief PROJECT_ID --brief-version 2`). For a change, the brief it needs is the sealed final brief of the change ([page 08](08-consolidate-and-deliver-a-change.md#export-the-final-brief)).

**Tell the assistant:** "Should ALTA_PROV be split into releases?"

**You'll see:** a recommendation with its reasons, and nothing is split yet. The recommendation is `split`, `no_split` or `cannot_decide`.

```text
/split ALTA_PROV --assess
```

The example is a small supplier portal (`tests/fixtures/inc9b/series_request_en.md`): registration with attachments, approval by Compliance reviewers, and payment setup through the treasury system, "in a later release". The answer is real:

```json
{
  "recommendation": "cannot_decide",
  "why": [
    "split signals lit: S3",
    "no-split signals lit: N1",
    "the BA weighs them, or closes what lights the no-split signals, and assesses again"
  ],
  "lit": [
    "S3",
    "N1"
  ],
  "undetermined": [],
  "path": ".../workspaces/_own/projects/ALTA_PROV/2_work/series/split_assessment.md",
  "json": ".../workspaces/_own/projects/ALTA_PROV/.sentinel/state/series/split_assessment.json"
}
```

`S3` says the sources place parts of the scope at different moments. `N1` says the brief has a single acceptance line, so no part would have something of its own to show. Sentinel counts signals and quotes where it saw each one; there is no numeric threshold, and the team decides. `2_work/series/split_assessment.md` lists the seven signals that favour a split and the five that do not, each with its anchor in the brief; for a change it is `4_changes/CHG-001/2_work/series/split_assessment.md`. It runs again whenever the brief changes.

**The warning and the assessment can disagree.** Sentinel also warns when the border of a change looks too big for one change. It never blocks and never decides; the warnings are computed from the confirmed border and the requirements, and `/next`, `/status` and `/validate --change` show them.

| Warning | When |
|---|---|
| `several_processes` | The border has two or more processes, or a new or adjacent integration. |
| `new_actors` | The border adds a role in the `nuevo` zone. |
| `third_party_contract` | A `MODIFIED` or `REMOVED` requirement touches an adjacent endpoint or integration, a contract others rely on. |

A change whose scope answer adds the role "Approval reviewer" shows this on the next step:

```json
"warnings": [
  {
    "trigger": "new_actors",
    "surfaces": ["Approval reviewer"],
    "rows": [],
    "message": "The change border adds new roles: Approval reviewer. The BA decides: split the change into releases with /split ALTA_PROV --change CHG-001 --propose, or keep it as one change"
  }
]
```

Yet `/split --assess --change CHG-001` on the same change answers `no_split`: "no split signal lit" (it has five build items, which fit one session). The warning looks at who takes part; the assessment looks at signals in the brief. They answer different questions, so read both and decide. To keep the change as one, say "keep this change as one release, it ships together":

```text
/sources ALTA_PROV --change CHG-001 --keep-single --reason "the whole approval ships together in one release"
```

The decision is recorded with the warning that triggered it, and the warning turns into `decided: it stays one change (the whole approval ships together in one release)`. `--keep-single` is only accepted when the change has a warning to decide on; otherwise it answers `CHG-001 has no escalation warnings to decide on` (exit 3).

## 2. Propose the releases

**Tell the assistant:** "Propose a release series for ALTA_PROV, with the cut criteria, quoting the brief for each cut."

The assistant (skill `sentinel-release-split`) writes a proposal file and gives it to Sentinel. You do not write it, but you should know what it holds: the core of the product, the written criteria that decide the cuts, the contracts between releases, and for each release its goal, its closing check, what it contains and what it depends on. Each cut cites a place of the brief with a quote that must be word for word in it. For a project the places are the project brief (`1.1`, `1.3`, `6.1`, the build items `C-01`...); for a change they are the sealed final brief of the change, which is the `4_changes/CHG-001/3_deliverables/brief/sealed/CHG-001-project-brief.md` file (`6.1` lists the surfaces, `9.1` the `C-nn` build items). The two real proposals are `tests/fixtures/inc9b/series_proposal_en.json` and `series_change_proposal_en.json`.

```text
/split ALTA_PROV --propose --source ../compras/proposal.json
/split ALTA_PROV --propose --source ../compras/proposal.json --change CHG-001
```

**You'll see:** the proposal stored, and a preview of what confirming it would check.

```json
{
  "status": "proposal",
  "path": ".../workspaces/_own/projects/ALTA_PROV/.sentinel/state/series/proposal.json",
  "assessment": "cannot_decide",
  "releases": [
    {"id": "r1", "type": "functional", "wave": 0, "pattern": "P15", "suggested_scope": false},
    {"id": "r2", "type": "functional", "wave": 1, "pattern": "P2", "suggested_scope": false},
    {"id": "r3", "type": "functional", "wave": 2, "pattern": "P5", "suggested_scope": false}
  ],
  "criteria": ["C1", "C2"],
  "...": "...",
  "partition_preview": {"valid": true, "codes": [], "findings": []}
}
```

When a proposal fails the preview, `codes` stays and `findings` names each one with `code`, `where` and `reason` (one sentence in the language of the workspace). Real output for a proposal that leaves piece `C-03` out of every release:

```json
"partition_preview": {
  "valid": false,
  "codes": ["coverage_missing"],
  "findings": [{"code": "coverage_missing", "where": "build_items: C-03",
                "reason": "each piece of the brief goes to exactly one release (or to a sketch outside the horizon): this one is in none"}]
}
```

A code outside that table (a problem of the proposal as a whole) keeps the checker's own reason.

(Abridged.) A stored proposal is still only a proposal. When the assessment says `no_split` or `cannot_decide` the answer carries a warning (`"warning": "the assessment says no_split: the BA decides whether a series is worth it"`, or the same with `cannot_decide`) and the proposal is stored all the same. The project example above printed the `cannot_decide` one.

A proposal that does not hold is refused as a whole, with every finding, and nothing is stored. A cut quoted from a sentence the brief does not contain, for instance, gives exit 3:

```text
sentinel error: the proposal was refused (1 finding(s)): [criterion_without_source] criteria[1] C1: a criterion is written before cutting, with its why and an anchor verbatim in the brief
```

A finding of the preview (`"valid": false`) names its code. In the change example, a release that consumed a contract another release creates showed `contract_owner_mismatch` until the contract was given to the right release.

## 3. Confirm it

When the BA and the technical team agree, confirm with their names. They give the names, not the assistant.

**Tell the assistant:** "Confirm the release split. The BA is Ana Ruiz and the technical team is Platform Team."

```text
/split ALTA_PROV --confirm --ba "Ana Ruiz" --tech "Platform Team"
/split ALTA_PROV --confirm --ba "Ana Ruiz" --tech "Platform Team" --change CHG-001
```

**You'll see:** the confirmed cut, the waves, how much of the scope each check covered, and the files of the series.

```json
{
  "status": "confirmed",
  "path": ".../workspaces/_own/projects/ALTA_PROV/.sentinel/state/series/partition.json",
  "confirmed_by": {"ba": "Ana Ruiz", "technical_team": "Platform Team"},
  "client_confirmation_gap": "GAP-SPLIT-CLIENT",
  "releases": ["r1", "r2", "r3"],
  "waves": {"0": ["r1"], "1": ["r2"], "2": ["r3"]},
  "coverage": {
    "scope_6_1": {"covered": 3, "total": 3},
    "build_items": {"covered": 3, "total": 3},
    "screens": {"covered": 0, "total": 0}
  },
  "...": "..."
}
```

(Abridged.) It writes `.sentinel/state/series/partition.json`, `3_deliverables/releases/index.md`, `3_deliverables/releases/release-guide.md` and one `3_deliverables/releases/R<n>/project-brief.md` per release (for a change, the same under `4_changes/CHG-001/` and `.sentinel/state/changes/CHG-001/series/`).

**`GAP-SPLIT-CLIENT` is a question for the client, not a gate.** Confirming opens it: "Does the client confirm the release series?". The BA and the technical team confirmed; the client has not yet. In a change, Sentinel counts it among the operational questions (the ones that do not stop the build): `/status --change` lists it with the other operational items, and `/next --change` goes on to "Run /specs ... --release r1". In a project it stays open at medium severity and the specs and stories of r1 are built with it open, as in this example. It closes like any other question, with an answer file (`tests/fixtures/inc9b/series_client_confirms_en.md`) that you pass to `/resolve-gaps`:

```text
/resolve-gaps ALTA_PROV --source ../compras/client-confirms-series.md
```

The result lists `GAP-SPLIT-CLIENT` under `"closed"`. The answer is recorded, and it does not rebuild the brief or hold anything: the next `/split --move` is accepted as it was before the answer. A different answer, one that changes the brief, does ask for the cut again (see [If something goes wrong](#if-something-goes-wrong)).

## 4. Work one release at a time

**Tell the assistant:** "Build the specs, the stories and the quality check of release r1 only."

```text
/specs ALTA_PROV --release r1
/backlog ALTA_PROV --release r1
/quality ALTA_PROV --release r1
/status ALTA_PROV --release r1
/next ALTA_PROV --release r1
```

**You'll see:** the usual documents of each command, in `3_deliverables/releases/R1/specs`, `3_deliverables/releases/R1/backlog` and `3_deliverables/releases/R1/tests`. `/next --release r1` names the next step of that release, for example "Check the backlog" with `/quality ALTA_PROV --release r1` after the stories exist.

For a change the same two steps carry `--change CHG-001 --release r1`, and the stories of the release get an index, `4_changes/CHG-001/3_deliverables/releases/R1/backlog/stories.md`:

```text
/specs ALTA_PROV --change CHG-001 --release r1
/backlog ALTA_PROV --change CHG-001 --release r1
```

Real result of the first one (the change of the example): it derives only the units that belong to r1.

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "status": "derived",
  "release": "r1",
  "units": ["SPEC-U-001", "SPEC-U-003", "SPEC-U-004", "SPEC-U-005", "SPEC-U-006"],
  "path": "4_changes/CHG-001/3_deliverables/releases/R1/specs/specs.md",
  "functionalities": ["FUN-03", "FUN-04"],
  "containment": [],
  "next_step": "Review 4_changes/CHG-001/3_deliverables/releases/R1/specs/specs.md; then /backlog ALTA_PROV --change CHG-001 --release r1 derives the stories of r1."
}
```

`--change` and `--release` do go together on `/specs` and `/backlog`. Without a confirmed series they refuse with exit 4: `this needs a confirmed release series; run /split --confirm first` (for a project: `--release needs a confirmed release series; run /split --confirm first`). `/next`, `/status`, `/validate` and `/quality` take one or the other, never both: with both they refuse (exit 3) and name the form with `--change` alone, which already covers the releases of the change.

### Deliver when the health of the release is CLEAN

The health of a release is its own: `/health ALTA_PROV --release r1`, `/status ALTA_PROV --release r1` and `/validate ALTA_PROV --release r1` compute it on the copy of r1 and agree with each other. It leaves out what only belongs to the project (a node not yet indexed never shows up in a release), and a finding recorded in r1 (open implementation feedback, for example) makes r1 `DIRTY` and not the project. The rule to deliver: **a release is ready to deliver when `/health ALTA_PROV --release rN` is `CLEAN`** (and `/status --release rN` says the verdict is ready). A line that is only `pending` never blocks it.

```text
/health ALTA_PROV --release r1
```

Real result, after r1 went through `/specs`, `/backlog` and `/quality` (abridged): `"verdict": "CLEAN"`, `"findings": []`. After `/implementation-feedback ALTA_PROV --release r1 --source feedback.json` recorded a finding against `US-001`:

```json
{
  "verdict": "DIRTY",
  "findings": ["Open implementation feedback blocks DoD for US-001 (1)."]
}
```

`/status --release r1` lists the same finding among the blockers of the release verdict, and `/health ALTA_PROV` (the project) stays `CLEAN`. Resolve it with a new feedback file (same id, status resolved) and r1 is `CLEAN` again. The project's `health` is never copied into the copy of a release; the copy may hold a cached value computed for the release itself, which nothing reads. In the MCP server the same check is `sentinel_health(project_id, release)`.

## 5. Follow the whole series

**Tell the assistant:** "Show me the release guide." Or, for the sponsor: "Show me the release summary."

```text
/view ALTA_PROV --artifact release-guide
/view ALTA_PROV --artifact release-guide --change CHG-001
```

**You'll see:** the guide as a page you open in the browser, `3_deliverables/views/release-guide.html` (`CHG-001-release-guide.html` for a change), built from `3_deliverables/releases/release-guide.md` (for a change, `4_changes/CHG-001/3_deliverables/releases/release-guide.md`):

```json
{
  "path": ".../workspaces/_own/projects/ALTA_PROV/3_deliverables/views/release-guide.html",
  "artifact": "release-guide",
  "source_path": "workspaces/_own/projects/ALTA_PROV/3_deliverables/releases/release-guide.md",
  "sections": 7,
  "markers": 0,
  "citations": 0,
  "trace_nodes": 0,
  "cutoff": "2026-11-28T20:57:11+00:00",
  "source_sha256": "2dc4272fe5e2",
  "theme": "neutral"
}
```

The page is the **release summary** for a sponsor: for each release its goal, what it depends on and its status. The guide in Markdown is the same content, written in the language of the project (or of the change). This is the table of the example after r1 was closed:

```markdown
| Release | Type | Wave | Goal | Depends on | Status |
|---|---|---|---|---|---|
| r1 Online supplier registration | functional | 0 | a Purchasing analyst registers a supplier with attachments and sees it recorded | nothing | closed 2026-11-28 (evidence `r1-closing-check.md`) |
| r2 Compliance approval | functional | 1 | a Compliance reviewer approves a registration and the analyst sees the decision | r1 | open; not derived yet (`/specs --release r2`) |
| r3 Payment setup | functional | 2 | an approved supplier is set up for payment in the treasury system | r2 | NOT READY by inheritance: depends hard on r2, not closed |
```

Below the table the guide lists the edges and why (`r2 → r1 (hard, K1): it reviews the registrations r1 records`), the frozen contracts, the coverage matrix (each unit of the brief and which release owns it) and what is without source or declared absent. A release that depends hard on one that is not closed is "NOT READY by inheritance".

For a project, the guide is the Markdown file and the page above, and `/export --artifact release-guide` refuses (exit 3: the guide of the project series is read with `/view`). For a change, `/export ALTA_PROV --artifact release-guide --change CHG-001` writes `4_changes/CHG-001/3_deliverables/exports/release-guide.md` (exit 0). The guide is read only; it is rebuilt with the series. See [the other views](06-deliver-and-follow.md#release-summary).

## 6. Close a release

A release closes when all its stories are Done and its closing check ran. You give the evidence (a file with the result of the check) and the names of the BA and the technical team.

**Tell the assistant:** "Close r1. The closing check is in ../compras/r1-closing-check.md. Ana Ruiz and Platform Team confirm."

```text
/split ALTA_PROV --close r1 --evidence ../compras/r1-closing-check.md --ba "Ana Ruiz" --tech "Platform Team"
/split ALTA_PROV --close r1 --evidence ../compras/r1-closing-check.md --ba "Ana Ruiz" --tech "Platform Team" --change CHG-001
```

While a story is not Done, it refuses and names it (exit 4, nothing is written):

```text
sentinel error: r1 cannot close: stories not Done: US-001 (/story-status --release r1)
```

Without the two names it refuses too: `/split --close records who closes: --ba NAME and --tech NAME are both required` (exit 3); the evidence is required as well. Move each story with `/story-status ALTA_PROV --release r1 --story US-001 --set Done --evidence ../compras/r1-closing-check.md` (for a change: `/story-status ALTA_PROV --story US-001 --set Done --evidence ...`). A story cannot go straight from `Draft` to `Done`, in a project or in a change: it goes through `Ready`, `In Progress` and `In Review` first, one move at a time (`Illegal story transition: Draft -> Done.`, exit 3).

**You'll see:** the release closed, with the evidence kept, and which releases it unblocks.

```json
{
  "status": "closed",
  "release": "r1",
  "closed": {
    "date": "2026-11-28",
    "evidence": "../compras/r1-closing-check.md",
    "evidence_sha256": "04f821f7e377507445820a726e264a6e42529c315601cf7c5c38dd223341d64b",
    "closed_by": {"ba": "Ana Ruiz", "technical_team": "Platform Team"},
    "stories": ["US-001"]
  },
  "unblocked": ["r2"],
  "guide": ".../workspaces/_own/projects/ALTA_PROV/3_deliverables/releases/release-guide.md"
}
```

After that `/next ALTA_PROV --release r2` says "Prepare PRD and specs" for r2. In a change, what a closed release delivered becomes **preserved behavior** for the next ones: the specs of r2 list the units of r1 under "Preserved behavior", each marked "(delivered in r1)", and the close also lists those units. A closed release of a change is never derived again: `/specs ... --release r3` after r3 closed answers `r3 is already closed in the series of CHG-001: it is not derived again.`. A closed release of a project is read-only too: `/specs`, `/backlog`, `/story-status`, `/quality`, `/trace` and `/implementation-feedback` with `--release r1` are refused with exit 4, while `/status`, `/view`, `/health`, `/validate` and `/next` still work. `/next ALTA_PROV --release r1` says "Release r1 is closed" and names `/status ALTA_PROV --release r1`. New work goes to an open release ([step 7](#7-move-scope-between-releases)) or into a change ([what is refused](13-when-something-went-wrong.md#a-release-command-is-refused-or-a-closed-release-is-not-stopped-exit-3-or-4)).

## 7. Move scope between releases

Scope moves with a reason and both names, never by editing a release brief.

**Tell the assistant:** "Move item C-03 from r3 to r2: the client asked for payment setup together with approval. Ana Ruiz and Platform Team agree."

```text
/split ALTA_PROV --move --unit C-03 --from r3 --to r2 --reason "the client asked for payment setup together with approval" --ba "Ana Ruiz" --tech "Platform Team"
```

**You'll see:** the move recorded and dated, which releases were rebuilt, and which derivations are now stale.

```json
{
  "status": "moved",
  "change": {
    "date": "2026-11-28",
    "unit": "C-03",
    "from": "r3",
    "to": "r2",
    "reason": "the client asked for payment setup together with approval",
    "confirmed_by": {"ba": "Ana Ruiz", "technical_team": "Platform Team"}
  },
  "releases_changed": ["r1", "r2", "r3"],
  "stale_derivations": [],
  "...": "...",
  "next": "run /specs, /backlog and /quality with --release for each release in stale_derivations"
}
```

(Abridged.) The move is written in `2_work/series/scope_changes.md`. Derive again each release listed in `stale_derivations` (a closed release is never listed or rebuilt: here r1 was already closed and r2 and r3 were not derived yet, so the list is empty). The move is not held up by `GAP-SPLIT-CLIENT`, whether it is still open or already answered.

**A round trip is refused.** Moving the same unit back where it came from needs a written cut criterion. It opens a question, `GAP-SPLIT-CRITERION`, until you name the criterion:

```text
sentinel error: round trip: C-03 already went r3 → r2; a cut criterion is not written [A42]. GAP-SPLIT-CRITERION is open: name the written criterion that decides it with --criterion Cn (written in the proposal and used by r3)
```

```text
/split ALTA_PROV --move --unit C-03 --from r2 --to r3 --reason "payment setup waits for the treasury contract" --criterion C1 --ba "Ana Ruiz" --tech "Platform Team"
```

The criterion must be one of the proposal (`C1`, `C2`) used by the release the unit goes to.

## 8. Split a change

A change that is too big follows the same steps with `--change CHG-001`. Say "this change is too big, split it into releases" and the assistant runs the assessment, the proposal and the confirmation of [steps 1 to 3](#1-ask-whether-to-split), then derives each release on its own.

The change of the example (the approval of supplier registrations by amount, [pages 07 and 08](07-open-a-change.md)) has five surfaces and was cut in three: `r1` approval by amount (the registration, the suppliers table and the rule), `r2` the approval inbox, `r3` the approval history. Four things about a change are easy to miss:

1. **Where the quotes come from.** The proposal cites the sealed final brief of the change: places `6.1` and `9.1` and its `C-01`...`C-05` items (see [step 2](#2-propose-the-releases)). The change needs its final brief first (`/export --final`).
2. **`GAP-SPLIT-CLIENT`** opens in the change and counts among the operational questions (see [step 3](#3-confirm-it)). `/next --change` goes straight to `/specs ... --release r1`.
3. **`/validate --change` has a fifth check, `release_series`**, next to `unit_citations`, `preserved_pass_to_pass`, `rows_have_surfaces` and `stories_inside_border`. It fails when a unit of the change has no open release to go to (see [step 9](#9-a-new-unit-lands-on-a-closed-release)).
4. **The closing command needs everything.** `--close r1 --change CHG-001` alone is refused with exit 3 (`--ba NAME and --tech NAME are both required`, and the evidence); give `--evidence`, `--ba` and `--tech` as in [step 6](#6-close-a-release).

`--move` works with `--change` too (step 9 shows a real one). `/next --change CHG-001` always names the release it asks for.

After each closed release the example walked on: `/specs` and `/backlog --change CHG-001 --release r2`, close, then r3. When every release is closed, `/next` goes on with `/quality ALTA_PROV --change CHG-001`.

## 9. A new unit lands on a closed release

Something arrives after r1 was closed: a late answer adds a requirement (`Delta: ADDED`) on a surface that r1 owns (`tests/fixtures/inc9b/series_change_late_row_en.md`). After the late answer, `/brief --change`, the new `/export --final` and `/specs --change` (the whole change), Sentinel finds a unit nobody builds, because its release is closed:

```text
/next ALTA_PROV --change CHG-001
```

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "key": "series_closed_units",
  "title": "Move what landed on a closed release",
  "text": "These units of CHG-001 landed on a release that is already closed and nobody builds them: SPEC-U-008 (r1). Move them to the open release r2 with the command below (one at a time).",
  "command": "/split ALTA_PROV --change CHG-001 --move --unit SPEC-U-008 --from r1 --to r2 --reason TEXT --ba NAME --tech NAME",
  "skill": "sentinel-release-split §Release split of a change"
}
```

`/status --change` shows the same units under `series_closed_units`. What was delivered does not move: only the new unit goes. Move it with a reason and the two names:

```text
/split ALTA_PROV --change CHG-001 --move --unit SPEC-U-008 --from r1 --to r2 --reason "the late row belongs to the approval, which r1 already delivered" --ba "Ana Ruiz" --tech "Platform Team"
```

The move is recorded in `4_changes/CHG-001/2_work/series/scope_changes.md` and `.sentinel/state/changes/CHG-001/series/unit_routes.json`, and `releases_changed` says r2: derive it with `/specs` and `/backlog ... --release r2`; the new unit appears in its specs. A unit that was already routed is not routed again (`SPEC-U-008 was already routed to r2`).

**When no release is open.** If every release is closed and another unit lands (here `SPEC-U-009` on r3), there is no open release to take it, so there is nothing to move it to. `/next --change CHG-001` gives the same key and asks for a new release:

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "key": "series_closed_units",
  "title": "Propose a new release for what landed late",
  "text": "These units of CHG-001 landed on a release that is already closed and none is left open: SPEC-U-009 (r3). Propose a new release with the command below (/split --propose with the new proposal) and confirm it with --confirm.",
  "command": "/split ALTA_PROV --change CHG-001 --propose --source PROPOSAL.json",
  "skill": "sentinel-release-split §Release split of a change"
}
```

`/validate --change CHG-001` fails its `release_series` check and says the same:

```text
SPEC-U-009 lands on r3, which is closed: propose a new release with /split ALTA_PROV --change CHG-001 --propose Next step: Propose the series again with /split ALTA_PROV --change CHG-001 --propose --source PROPOSAL.json and confirm it with --confirm.
```

The verdict is `INVALID` until then. Ask the assistant to "propose a new release for what arrived late" and confirm it as in [steps 2 and 3](#2-propose-the-releases).

## If something goes wrong

Every refusal here names the next step. The ones you are most likely to meet:

- **A brief in the older format cannot be split.** Confirm the brief settings first: `/brief ALTA_PROV --profile UI --genesis greenfield` (or the profile and genesis of your project).
- **`/split --confirm` without a stored proposal** (`/split --confirm needs a stored proposal; run /split --propose first`, exit 4), or **after the brief changed** (`the brief changed since the series was confirmed; run /split --propose again`). Answering `GAP-SPLIT-CLIENT` does not change the brief, so it never causes this; an answer that does change the brief (a business rule, say) does, and then you propose and confirm again.
- **A proposal, a cut or a move lists every finding.** Fix them and run again; nothing is written.
- **`--release` without a confirmed series** (exit 4): run `/split --confirm` first.
- **`--release` together with `--change` on `/next`, `/status`, `/validate` or `/quality`** (exit 3): drop `--release`; only `/specs` and `/backlog` take both.
- **`--close` while a story is not Done** (exit 4) or without names or evidence (exit 3): see [step 6](#6-close-a-release).
- **A round trip** opens `GAP-SPLIT-CRITERION` until you pass `--criterion` ([step 7](#7-move-scope-between-releases)).
- **`--keep-single` says there are no warnings to decide on** (exit 3): the change has no escalation warning ([step 1](#1-ask-whether-to-split)).
- **The assessment says `no_split` and the warning says split.** They look at different things; the BA decides ([step 1](#1-ask-whether-to-split)).
- **You wonder whether each release is valid.** `/validate ALTA_PROV --release r1` checks one release; `/validate ALTA_PROV --change CHG-001` checks the change and its series.

What each kind of refusal means is in [When something went wrong](13-when-something-went-wrong.md).

## Next

- [A new source midway](10-new-source-midway.md): meeting notes, emails and new versions after the work started.
- [Deliver and follow](06-deliver-and-follow.md): what to send and what to look at in the browser.
- [What each step produces](14-what-each-step-produces.md): the files of the series.

---

**Next:** [A new source midway](10-new-source-midway.md) · [Guide index](00-user-guide.md)
