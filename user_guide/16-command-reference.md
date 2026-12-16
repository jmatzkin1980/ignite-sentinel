# Command reference

Tell the assistant: "Which command does that, and what will it read and write?" The assistant picks the command, runs it and tells you what it wrote. This page is the lookup behind that answer. It covers every Sentinel command: what it does, how to type it, every option, what it reads and writes, when it refuses and what to run next.

Use it to look something up. If you know what you want to say but not the command, start with the [intent map](#intent-map) at the end of this page. If you know the command, find it in the [command index](#command-index) and read its block. The first sections (conventions, exit codes, protocol and gate matrix) apply to every command, so read them once. For the sixteen commands a first project needs, see [Commands at a glance](03-first-project.md#commands-at-a-glance).

> [!TIP]
> If you only want to know what to do now, ask "what do I do next?" or run `/next PROJECT_ID`. It prints one step and the command to run.

## Conventions

### Four ways to run a command

The same command can be typed in four places. They all run the same code and write the same files.

| Where | Form | Example |
|---|---|---|
| Chat (Claude Code, Kilo Code) | `/command PROJECT_ID [options]` | `/ingest ALTA_PROV --source raw.md` |
| Chat (Codex, or any chat that swallows `/init`) | `sentinel /command PROJECT_ID [options]` | `sentinel /ingest ALTA_PROV --source raw.md` |
| Terminal | `python -m sentinel /command PROJECT_ID [options]` | `python -m sentinel /ingest ALTA_PROV --source raw.md` |
| MCP client | tool `sentinel_<command>` with `-` replaced by `_` | `sentinel_ingest(project_id="ALTA_PROV", source="raw.md")` |

The leading `/` is optional in the terminal (`python -m sentinel ingest ...` also works). If `python` is missing or points to the Windows Store alias, use the launcher: `.\installers\sentinel.ps1 /command ...` on Windows or `sh installers/sentinel.sh /command ...` elsewhere. `python -m sentinel --help` lists the commands; `python -m sentinel /command --help` lists one command's options.

How each chat tool maps a message to a command is explained in [How you type commands on each tool](02-install.md#how-you-type-commands-on-each-tool).

**MCP parameter names.** An MCP tool takes the same options as the command, with `_` instead of `-` (`artifact_type`, `max_chars`). A few differ:

- `--open` is `open_browser`.
- `/split` takes `mode` (`assess`, `propose`, `confirm`, `move`, `close`) instead of the mode flags, and `release` for the release to close. The CLI requires a mode; the tool defaults to `assess`.
- `/prototype` takes `mode` (`inventory`, `trace`, `manual`). The CLI requires a mode; the tool defaults to `inventory`.
- `/library` takes `promote_project` and `promote_source` instead of `--promote PROJECT F-NN`, and `version_id` and `version_path` instead of `--version L-NN PATH`.
- `--id` is `id` on `/gaps`, `/context-request`, `/stakeholders` and `/sources`.
- `/doctor` and `/dashboard` have no `root`: the MCP server always runs at the repository root.
- `/knowledge` has no MCP tool of its own: its read side is the `kb_*` knowledge tools, not a mirror of the command.
- `/setup` has no MCP tool: it is never offered to an agent as a tool, because it is the one command that may download.
- The MCP server also offers four tools with no command: `sentinel_gap_elicitation` and the three read-only `sentinel_kb_*` tools (see Knowledge base (read-only) below). In all it offers 46 tools: the 42 commands other than `/setup` and `/knowledge`, plus those four (`python -m sentinel.mcp --describe` lists them).

#### Knowledge base (read-only)

Three MCP-only tools read the typed knowledge pieces of a project. None writes or deletes anything; any client can use them.

- `sentinel_kb_search(project_id, query, kind, lens, status, certainty, entity, change, source, as_of, include_history, response_format, limit)`: ranked hits, each with a snippet citing `F-NN:line`, a `resource_link` and `why_retrieved`, plus the `evidence` flag. `kind`, `lens` and `status` accept comma-separated lists; `response_format` is `concise` (default) or `detailed`; `limit` defaults to 10 (at most 50).
- `sentinel_kb_get(project_id, piece_id, as_of, expand, response_format)`: one piece (`detailed` by default) and its neighbours up to `expand` hops (0 to 2).
- `sentinel_kb_history(project_id, piece_id)`: every version of a piece, oldest first.
- Resources: `sentinel://{project_id}/kb/core` (confirmed decisions, OPEN critical and high gaps and the first ten terms, each cited, at most 4000 characters) and `sentinel://{project_id}/piece/{piece_id}` (one piece with its neighbours, JSON; escape `#` as `%23`). Servers whose `mcp` version has no resources offer the tools only.
- The `evidence` flag is `none`, `weak` or `present`. Rule: search the KB before asking the BA; evidence `none` means register a gap or `[PENDING INPUT]`, never answer.
- A project with no pieces ledger answers `evidence: none` and no hits (run `/reindex` first).
- Errors come back as a result with `exit_code`: 3 for a missing `query`, an unknown `kind`, `lens`, `status` or `certainty`, a bad `response_format`, an unknown piece or an invalid project id: the same code as the CLI.

### `PROJECT_ID`

Every command except `/doctor`, `/dashboard` and `/setup` takes a project id as its first argument, and only the project id: the client never goes on the command line after `/init`. The workspace lives in `workspaces/<CLIENT>/projects/PROJECT_ID/`; a project created without `--client` lives under the default client `_own` (`workspaces/_own/projects/PROJECT_ID/`).

- Use 1 to 64 characters: letters, digits, `_` or `-`, starting with a letter or digit (for example `ALTA_PROV`).
- Windows device names (`CON`, `NUL`, `COM1`...) are refused.
- A project id is unique across all clients: Sentinel finds the workspace by scanning `workspaces/*/projects/`.
- Ids are case-sensitive, but an id that differs only in case from an existing workspace (of any client) is refused.
- The workspace must sit directly inside a client's `projects/` folder (not behind a link).

An invalid id stops the command with exit code 3 before anything touches the disk.

### `--release rN`

Eleven commands take `--release`: `/specs`, `/backlog`, `/quality`, `/story-status`, `/implementation-feedback`, `/view`, `/validate`, `/trace`, `/health`, `/status` and `/next`. With it, the command runs for one release of a confirmed release series instead of the whole project.

- The value is `r<N>` or `r<N>.<M>` (for example `r1`, `r2.1`).
- The command reads the release brief, `3_deliverables/releases/R<n>/project-brief.md`, and writes under `3_deliverables/releases/R<n>/specs`, `3_deliverables/releases/R<n>/backlog`, `3_deliverables/releases/R<n>/tests`, `3_deliverables/releases/R<n>/traceability` and `.sentinel/cache/releases/r<n>/packs`.
- Each release keeps its own phase, stories and gates in `.sentinel/cache/series/r<n>`. The project's own `state.json` is not touched.
- Without a confirmed series (`/split --confirm`) the command exits with code 4. With a release that is not in the series, or a value that is not a release id, it exits with code 3.
- `--release` goes with `--change` only on `/specs` and `/backlog`. `/next`, `/status`, `/validate` and `/quality` with both exit 3 and name the form with `--change` alone.
- A closed release of a project is read-only, like a closed change: `/specs`, `/backlog`, `/story-status`, `/quality`, `/trace` and `/implementation-feedback` with `--release rN` exit 4 and name `/status PROJECT_ID --release rN`. `/status`, `/view`, `/health`, `/validate` and `/next` still work (`/next` answers `Release rN is closed`, key `release_closed`). See [A release command is refused](13-when-something-went-wrong.md#a-release-command-is-refused-or-a-closed-release-is-not-stopped-exit-3-or-4). A closed release of a change is not derived again.

Release series are explained in [Big changes in releases](09-big-changes-in-releases.md).

### Paths on this page

Paths under **Reads** and **Writes** are relative to the project workspace (`workspaces/<CLIENT>/projects/PROJECT_ID/`) unless they say otherwise. Generated artifacts cite paths from the Sentinel root (`workspaces/_own/projects/ALTA_PROV/...`), so a workspace can be moved or cloned. Inside a workspace there are four doors: `1_sources/` (everything you give, one folder per kind), `2_work/` (what you review and answer), `3_deliverables/` (what you deliver) and `4_changes/CHG-NNN/` (one change, with its own three doors), plus `.sentinel/` (Sentinel's own state and cache). See [Where everything lives](14-what-each-step-produces.md) for what each file is.

## Exit codes

Every command ends with one of these codes. A failure prints `sentinel error: ...` on stderr and, when Sentinel knows it, a second line `next step: ...` with what to do.

| Code | Meaning | Typical cause | What to do |
|---|---|---|---|
| 0 | Success | The command finished. | Read the JSON result. `/status` and `/health` also exit 0 when the verdict is not good: read their `verdict`. |
| 1 | Unexpected error | A traceback follows the message. It is a genuine bug. | Report the traceback. |
| 2 | Wrong usage | A missing required option (`--source`), an unknown option or a value outside its choices, printed by the argument parser with the usage line, without `next step:`. | Fix the command line; `python -m sentinel /command --help` shows the options. |
| 3 | Invalid input | An invalid `PROJECT_ID`, a payload the runtime refused (each reason is listed), a `--source` or `--override` file that does not exist (on every command that takes one; `/prototype --inventory` is the exception, it takes a source id `F-NN`), missing or conflicting options (`--ba`/`--tech` missing, `/split --move` without unit/from/to), an invalid release id, an unknown profile or genesis, a `state.json` with a newer schema, a missing or damaged `state.json`, a workspace JSON file that does not parse (the message names the file), a `/sync --analysis` with a quote or target that does not check out, `/stakeholders` fields without `--add`, `/sources --precedence --between` with another option, a file name that already has 998 numbered copies (`NAME-2` to `NAME-999`), an unknown story id, a file from outside the workspace passed to `/sync` without `--kind`, or to `/sync` or `/sources --load` with a kind that is not one of the nine (the message lists the kinds), a file that is not UTF-8 text and not a `.docx`, `.xlsx` or `.pptx` (a PDF, an image; the next step is to convert it), a scan (`/sync` without `--source`) that refused a file it could not read or listed one it does not support (the rest of the files are registered), a `--kind` that is not one of the nine on content that is already loaded, `/migrate --client OTHER` on a project that already lives under another client, `/dashboard --root` on a folder that does not exist, `/change --close --by` with a placeholder name, the MCP knowledge-base tools with an invalid project id, a `/harvest` fact that cites a `doc:` path outside the workspace, a `/extract --proposals` file in which every proposal was rejected, and a `/setup` that cannot use its model files (a folder without them, a failed download, a sha256 mismatch). | Fix the input named in the message and run again. For a missing file, check the path: it is read relative to the folder you run Sentinel from. Nothing was stored. |
| 4 | Gate refusal | A missing prerequisite or the project's state stops the command: no workspace, `/assume` before `/ingest`, `/specs` before `/ingest`, `/compose` before `/specs`, `/backlog` while health is `DIRTY`, `/split` without the brief, proposal or series it needs, `/view` of an artifact not generated yet, `/export --final` with blocking pending marks, an `/export` of something never generated (a gap list before `/ingest`, a context request never requested), `/setup` without the `model2vec` package (the next step is the pip command), `/setup --status` when an installed model file does not match its manifest (the next step is `/setup --semantic-memory`), `/sync` (scan or `--source`) and `/harvest` before the first `/ingest` (the next step is the `/ingest` to run), `/retrieve --change` with an unknown change, and a write command with `--release rN` on a closed release. | Run the command the `next step:` line names (often `/init`, `/ingest`, `/maturity` or `/resolve-gaps`); when it ends with `(skill: ...)`, load that skill first. See the [gate matrix](#gate-matrix). |
| 5 | Unfavourable verdict | `/validate` is not `VALID`, or `/doctor` is not `PASS`. The full result is still printed. | Read the findings in the result and fix them, or record a cited override (`/validate --override`). |
| 6 | Workspace busy | Another command holds this workspace's lock, or a file changed on disk while the command ran. | Wait for the other command to finish and run again. |

**A missing or damaged `state.json`.** Sentinel does not rebuild it, because a new state would lose the phase, the settings and the story lifecycle. Every state update first copies the previous `state.json` to `.sentinel/state/state.json.bak`. To recover, copy `.sentinel/state/state.json.bak` over `.sentinel/state/state.json` (or restore `state.json` from git) and run the command again; you lose at most the last update. Without a backup, restore it from git or your own backup. A workspace with no artifacts yet can be recreated with `/init`. `/doctor` lists workspaces whose `state.json` is missing or damaged. See [Recovery](13-when-something-went-wrong.md).

**Not every command before `/ingest` is a refusal.** `/export` and `/gaps --top` before `/ingest` exit 4 and name `/ingest`. `/maturity` before `/ingest` exits 0 with readiness `BLOCKED` and no blocking gap listed, because "blocked" is its answer, not a refusal.

**Messages.** Error messages on stderr are UTF-8 even through a pipe on Windows, and follow the language of the workspace (Spanish for a Spanish project, English otherwise). Two real refusals:

```text
$ python -m sentinel /ingest ALTA_PROV --source nofile.md          (exit 3)
sentinel error: --source file not found: nofile.md
next step: Check the path; it is read relative to the folder you run Sentinel from (...).

$ python -m sentinel /status NOPE                                  (exit 4)
sentinel error: Workspace not found: NOPE. Run /init NOPE first.
next step: Run /init NOPE first. (skill: sentinel-discovery)
```

The real second line ends with the folder you ran the command from (shortened here). A `--override` file that does not exist is refused the same way (`--override file not found: nofile.json`, exit 3) on `/validate`, `/quality` and `/backlog-status`.

To print only the next step at any time, run `/next PROJECT_ID`.

Over MCP, a failed command comes back as an error result (`isError`) whose text is JSON with `code`, `kind`, `error`, `next_step` and the output.

## The command protocol

Every command that names a project goes through the same three steps. You do not call them; they explain why a command refuses, waits or writes files you did not name.

<!-- Diagram source: user_guide/images/command-protocol.mmd (re-render with tools/render_doc_diagrams.py) -->
![A command waits for the workspace lock, passes the preflight checks, runs and ends with the postflight; a missing --source file, a busy lock, a refused check or a refused run stops it with the exit code shown.](images/command-protocol.svg)

### 1. The workspace lock

Only one command runs at a time on a workspace, read-only commands included.

- A second command (another terminal, chat session or MCP client) waits up to 10 seconds, then exits with code 6 naming the command that holds the workspace and since when.
- `SENTINEL_LOCK_TIMEOUT` sets the wait in seconds.
- Commands on different workspaces never wait for each other.
- The lock belongs to the process: if it ends, even by a crash, the lock is released.

### 2. Preflight

Before running, Sentinel checks the workspace:

1. The workspace exists; otherwise exit 4 with `Run /init PROJECT_ID first`. Its `state.json` exists and parses; otherwise exit 3 naming the file and the fix (see [exit codes](#exit-codes)).
2. `/specs` and `/backlog` need discovery: in phase `initialized` (nothing ingested) they exit 4.
3. `/backlog`, `/quality` and `/refine-backlog` compute the state of the workspace at that moment and refuse (exit 4) when any finding that blocks is present, even if `state.json` reads `CLEAN` (for example right after `/resolve-gaps` recompiled the brief: the specs are older than the brief). The stored `health` is a cache that nobody reads. A line that only waits for a step (a node not yet indexed, a project just created) is `pending` and never refuses. A new workspace is `CLEAN` with a `pending` `/ingest`. The gate writes nothing. The message lists each finding with the command that fixes it, in the order to run them (one finding: on one line; several: numbered, ending "Run /backlog again."), and the `next step:` line chains the same commands. `/next` gives the same list. One exception: when the only finding is that knowledge changed after the backlog was generated (the brief and specs are already regenerated, so only `3_deliverables/backlog/BACKLOG.md` and `.sentinel/state/backlog/implementation_readiness.json` are stale), `/backlog` runs, because regenerating them is the fix. `/quality` and `/refine-backlog` still refuse until `/backlog` has run. `/quality --change` and `/refine-backlog --change` are outside this gate: they answer to the change's own backlog and refuse when it is missing or behind its units. If the brief or specs are stale too, the message lists the commands to run in order, for example `Run /brief, then /specs, then /backlog.`
4. `/backlog`, `/backlog-status`, `/quality`, `/refine-backlog`, `/implementation-feedback` and `/story-status` run the backlog privacy scan. It warns by default; with `privacy_scan.mode: block` in `sentinel.config.yaml` a finding stops the command (exit 4).
5. `/quality` needs user stories in the traceability graph (exit 4).

Each command then applies its own checks, listed under **Refuses when** in its block.

### 3. Postflight

After a successful command:

- **Every project command** appends a line to `.sentinel/state/command_log.jsonl`, records `last_command` in `state.json`, and rewrites `.sentinel/state/command_protocol_log.md` with the last 25 commands. For a read-only command this is all it writes into the workspace (plus the report or view it exists to produce): `/status`, `/next`, `/validate` and `/view` do not rewrite any other workspace file, with or without `--release`. `/dashboard` is exempt (see below) and writes nothing in any workspace.
- **Mutating commands** also:
  - refresh `3_deliverables/traceability/traceability_matrix.md` and `traceability_graph.md`;
  - re-run an existing split assessment and recompile a confirmed release series if the brief changed (except `/split` itself);
  - snapshot the checksums of the governed artifacts (`2_work/gaps.md`, `3_deliverables/brief/requirements.md`, `3_deliverables/brief/project-brief.md`, `3_deliverables/specs/*.md`, `3_deliverables/backlog/*.md`) that the command wrote, so `/health` can flag a hand edit. A file the command did not write keeps its old checksum, so a hand edit stays flagged; a hand edit the command changed is kept under `.sentinel/cache/hand_edits/` (see [`health`](#health));
  - store the computed health in `state.json` (a cache of the result the screens read; never read to decide).
- `/validate` with `--override` also refreshes the traceability views.

A command that fails runs no postflight and is not logged. `/validate` is the exception: an `INVALID` verdict (exit 5) is logged before the command exits. A mutating command that is refused after preflight (a `/specs` refused for maturity `BLOCKED` may already have opened `GAP-BRIEF-PROFILE` in `gaps.md`) still records the checksums of what it wrote, so the next command does not report its own write as a hand edit.

### Command types

| Type | Commands | What it means |
|---|---|---|
| Read-only | `/next`, `/health`, `/validate`, `/status`, `/view`, `/retrieve`, `/knowledge` | Changes no governed artifact and adds only the audit trail (log line, `last_command`, protocol log). Still takes the lock and is logged. Some write a report or a view (`/health`, `/view`, `/retrieve --write-pack`, `/validate --override`), listed under **Writes**. |
| Mutating | the other 30 project commands, including `/trace` and `/maturity` | Writes workspace artifacts. Gets the full postflight. |
| Exempt | `/doctor`, `/dashboard`, `/init`, `/setup` | Outside the protocol: `/doctor`, `/dashboard` and `/setup` have no project, and `/init` creates the workspace the protocol needs. `/init` takes the workspace lock when the workspace folder already exists; a first `/init` runs without it. |

> [!IMPORTANT]
> Governed artifacts change only through commands. A hand Write or Edit of `2_work/gaps.md`, `3_deliverables/brief/requirements.md`, `3_deliverables/brief/project-brief.md`, `3_deliverables/specs/*.md` or `3_deliverables/backlog/*.md` is denied by the editor hook, and `/health` flags a hand edit of any of these checksummed files made another way. Client answers go through `/resolve-gaps` or `/sync`; new evidence through `/ingest` or `/sources`.

## Gate matrix

Which command refuses under which condition. "Before `/ingest`" means `2_work/gaps.md` (or `requirements.md`) does not exist yet.

| Command | Refuses when | Message gist | Exit | What to do |
|---|---|---|---|---|
| Every project command | The workspace does not exist | `Workspace not found ... Run /init` | 4 | `/init PROJECT_ID` |
| Every command with a project | `PROJECT_ID` is invalid | `invalid PROJECT_ID 'x': use 1-64 letters, digits, '_' or '-' ... (for example ALTA_PROV)`. Known limit: English only, because no workspace exists yet to give a language | 3 | Fix the id |
| Every project command | Another command holds the workspace | `Workspace ... is busy` | 6 | Wait, run again |
| Every project command except `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next` | The workspace is at layout 2 (0.55.0): `this workspace uses layout 2; run /migrate PROJECT --apply` (one step) | `/status` and `/next` print only that notice | 3 | `/migrate PROJECT_ID --apply` |
| Every project command except `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next` | The workspace is still in the 0.5x layout (numbered `0x_` folders) | `this workspace uses the 0.5x layout; run /migrate PROJECT [--apply]`; `/status` and `/next` print only that notice and the `/migrate` step | 3 | `/migrate PROJECT_ID` (report), then `/migrate PROJECT_ID --apply` |
| Every project command | `state.json` is missing or does not parse | `state.json ... is missing` / `... is not valid JSON` | 3 | Copy `.sentinel/state/state.json.bak` over `.sentinel/state/state.json`, or restore it from git ([Recovery](13-when-something-went-wrong.md)) |
| Any command | A workspace JSON file does not parse | `<file> in workspace ... is not valid JSON` | 3 | Restore or regenerate the file named |
| `/specs`, `/backlog` | Phase `initialized` | `Cannot generate downstream artifacts before /ingest` | 4 | `/ingest` |
| `/specs`, `/backlog` | Requirement maturity is `BLOCKED` (an open blocking gap, including `GAP-BRIEF-PROFILE`) | `Cannot generate specs/backlog while requirement maturity is BLOCKED` | 4 | `/resolve-gaps`, `/brief --profile --genesis`, then `/maturity` |
| `/specs`, `/backlog` | `drift_gate.strict` is on and the foundation changed since the last generation | `foundation is stale (drift_gate.strict)` | 4 | Regenerate upstream, or turn strict off |
| `/specs` | `specs_gate.strict` is on and PRD coverage is below the threshold | `PRD section readiness is below specs_gate threshold` | 4 | Answer the gaps feeding the poor sections |
| `/backlog`, `/quality`, `/refine-backlog` | The workspace has a blocking finding right now (for `/backlog`, unless the only finding is a stale backlog after a knowledge change) | `Cannot run /... while project health is DIRTY: <first finding>` | 4 | The step the message names; `/health` lists every finding |
| `/backlog` | `backlog_gate.strict` is on and a story fails its Definition of Ready | `Pre-handoff DoR gate blocks backlog handoff` | 4 | Complete the DoR items named |
| `/backlog`, `/backlog-status`, `/quality`, `/refine-backlog`, `/implementation-feedback`, `/story-status` | `privacy_scan.mode: block` and a backlog file holds a credential, private endpoint or private identifier | `Backlog privacy scan blocked handoff: path:line` | 4 | Remove the datum at its source and regenerate |
| `/quality` | No user stories | `Cannot generate quality artifacts without ... user stories` | 4 | `/backlog` |
| `/story-status` | The story file does not exist | `Story does not exist ... Run /backlog` | 4 | `/backlog` |
| `/story-status` | `backlog_gate.strict` and DoR (to `Ready`) or DoD (to `Done`) is incomplete | `DoR gate blocks Ready` / `DoD gate blocks Done` | 4 | Complete the items named; `--evidence` for DoD |
| `/story-status` | The transition is not legal | `Illegal story transition` | 3 | See the transition table in [`story-status`](#story-status) |
| `/story-status` | The backlog exists but the id is not a story of it | `Story does not exist: US-009. Known stories: ...` | 3 | `/backlog-status` lists the stories |
| `/change --close` | A close gate is unmet (quality, gaps, sources, impact, seal) | `CHG-NNN cannot be closed: N unmet condition(s). ...` | 4 | Each command it lists, then close again |
| Mutating commands with `--change` | The change is closed | `CHG-NNN is closed (DATE): read-only` | 4 | Open a new change; `/status`, `/next`, `/view`, `/validate` still work |
| `/next`, `/status`, `/validate`, `/quality` | `--release` and `--change` together | `--release with --change exists for /specs and /backlog` | 3 | Drop `--release` |
| `/ingest` | The project already has its primary requirement and `--replace` is not given | `already has its primary requirement` | 4 | `/sync PROJECT_ID --source PATH` to add the file, or `--replace` on purpose |
| Any command with `--source` | The path is a folder, or a `.md`/`.txt`/`.json`/`.html` file is not UTF-8 | `--source must be a file` / `--source is not UTF-8 text` | 3 | Pass the file (to `/sync`, one file per run; `/sync` without `--source` scans `1_sources/`); save it as UTF-8. Nothing was written |
| `/sync --analysis` | No `--source`, a quote not found verbatim, a missing or wrong-state target, a note that declares itself not validated | every reason | 3 | Fix the analysis; nothing was written |
| `/stakeholders` | `--id`, `--name`, `--domain`, `--topic`, `--profile` or `--notes` without `--add` | `... go with --add` | 3 | Add `--add`, or drop the fields to list |
| `/sources` | `--precedence --between` with another option | `/sources --precedence --between takes no other option` | 3 | Run the precedence question on its own |
| `/gaps`, `/resolve-gaps`, `/annotate`, `/challenge`, `/scrutinize`, `/self-review`, `/brief` | Before `/ingest` | `Cannot ... before /ingest creates ...` | 4 | `/ingest` |
| `/annotate`, `/challenge`, `/scrutinize` | No raw input under `1_sources` to check quotes against | `No raw input found under 1_sources` | 4 | `/ingest` |
| `/self-review` (default mode) | No PRD or specs | `Cannot self-review before /specs` | 4 | `/specs` |
| `/assume` | Before `/ingest` | `Cannot register assumptions before /ingest` | 4 | `/ingest` |
| `/sync` (scan or `--source`), `/harvest` | Before `/ingest`: no `2_work/gaps.md` and no change | `No request is loaded yet: /sync and /harvest register nothing before /ingest` | 4 | `/ingest PROJECT_ID --source 1_sources/request/FILE` |
| `/sync` (scan) | A file Sentinel could not read, or a PDF or image it does not read, is in `1_sources/` (the other files are registered) | each file under `refused`, with its reason | 3 | Convert or fix the files named and scan again |
| `/retrieve --change` | The change does not exist | `... is not a change of PROJECT_ID` | 4 | Use one of the changes it lists |
| `/specs`, `/backlog`, `/story-status`, `/quality`, `/trace`, `/implementation-feedback` with `--release` | The release is closed | `rN is closed (DATE): it is read-only; /command does not change it` | 4 | `/status PROJECT_ID --release rN`; new work goes to an open release or a change |
| `/compose` | No `3_deliverables/prd/prd.md` | `Cannot compose PRD before /specs` | 4 | `/specs` |
| `/refine-backlog` | No `3_deliverables/backlog/EPIC-001.md` | `Cannot refine backlog before /backlog` | 4 | `/backlog` |
| `/implementation-feedback` | No epic in `3_deliverables/backlog` | `Cannot process implementation feedback before /backlog` | 4 | `/backlog` |
| `/export --final` | The brief, PRD or context request still has blocking pending marks (domain marks in a brief v2 do not block); with `--change`, also when the change verdict is `NOT_READY` or an element still holds the losing value of a closed decision (consolidation marks it; the limit is that a holder is found by the losing number only) | `/export --final refused: N pending marks remain` or `... the verdict of CHG-001 is NOT_READY (...)` | 4 | Close the gaps, class the open questions (`/gaps --change --id --impact`), or export without `--final` |
| `/export --format faq` | `2_work/gaps.md` exists but neither `decisions.md` nor `identity_seeds.md` does (`/ingest` writes both, so only after they were removed) | `Cannot export a FAQ before gaps are resolved` | 4 | Restore them from git. A FAQ with no confirmed answer yet is not refused: it is written and says it is empty |
| `/export --format interview`, `--format faq` | Before `/ingest` (no `2_work/gaps.md`) | `2_work/gaps.md is missing, so gaps cannot be exported` | 4 | `/ingest PROJECT_ID --source PATH` |
| `/export --artifact context-request` | The request was never made | `... is missing, so context-request cannot be exported` | 4 | `/context-request PROJECT_ID --domain DOMAIN` |
| `/maturity` | Before `/ingest` | (no refusal: readiness `BLOCKED`, no blocking gap listed) | 0 | `/ingest` |
| `/setup --semantic-memory` | `model2vec` is not installed | the pip command | 4 | Run the pip command it names |
| `/setup --status` | An installed model file does not match the manifest (`mismatch`) | `the installed semantic model does not match the manifest (FILE)` | 4 | `/setup --semantic-memory` |
| `/setup --semantic-memory` | A folder without the model files, a failed download or a sha256 or size mismatch | the file and the difference | 3 | Fix the folder or the network; nothing was activated |
| `/split` (prerequisites) | No compiled brief, a v1 brief on `--confirm`, no stored proposal, brief changed since the proposal, no confirmed series, release already closed, no stories or stories not Done on `--close` | the reason | 4 | Fix what is named; nothing was stored |
| `/split` (refused input) | `--assess` or `--propose` on a v1 brief, refused proposal, partition not green, missing `--ba`/`--tech` or other bad options | the finding codes and reasons | 3 | Fix what is named; nothing was stored |
| Release commands with `--release` | No confirmed series | `--release needs a confirmed release series` | 4 | `/split --confirm` |
| `/prototype --trace` | No compiled brief v2, or no inventory (a refused payload stays exit 3) | `/prototype --trace needs the compiled brief v2` / `there is no prototype inventory yet` | 4 | `/brief`, or `/prototype --inventory` |
| `/prototype --manual` | No inventory (a refused payload stays exit 3) | `there is no prototype inventory yet` | 4 | `/prototype --inventory` |
| `/prototype --trace`, `--manual` | Payload refused | `the trace/manual was refused (N findings)` | 3 | Fix the findings |
| `/self-review --sufficiency`, `--crosses`; `/scrutinize --mode anchors` | No compiled brief v2 | `... reads a brief v2; compile one with /brief first` | 4 | `/brief` |
| `/validate`, `/backlog-status`, `/quality` with `--override` | Nothing fails or warns, so there is nothing to override | `has no failing or warning gate state to override` | 3 | Run without `--override` |
| `/validate`, `/backlog-status`, `/quality` with `--override` | The file does not exist | `--override file not found: FILE` | 3 | Check the path |
| `/validate` | Verdict is not `VALID` | (result printed) | 5 | Fix the findings or `--override` |
| `/doctor` | Verdict is `FAIL` | (result printed) | 5 | Fix the failing checks |
| `/migrate --apply` (layout 2 -> 3) | A story or epic of an open change already exists in its change folder with different content | the files in conflict | 4 | Resolve the files named, then run `/migrate --apply` again; nothing was moved |
| `/migrate --apply` | A file already exists in the new layout with different content (a workspace half moved by hand) | the files in conflict | 2 | Resolve the files named, then run `/migrate --apply` again; nothing was moved |

## Command index

All 44 commands, grouped by lifecycle stage (the registry counts 7 read-only, 31 mutating and 6 exempt; 42 have an MCP tool). **Type** is from the command registry. **Release** means the command takes `--release rN`.

| Stage | Command | Type | Release | What it does |
|---|---|---|---|---|
| Setup | [`/doctor`](#doctor) | exempt | | Check that the repository is ready |
| Setup | [`/setup`](#setup) | exempt | | Turn on semantic memory (the one download Sentinel makes, only when you ask) |
| Setup | [`/init`](#init) | exempt | | Create a project workspace |
| Setup | [`/dashboard`](#dashboard) | exempt | | Portfolio view of every workspace |
| Setup | [`/migrate`](#migrate) | exempt | | Move a 0.5x workspace into the new folder layout, once |
| Setup | [`/library`](#library) | exempt | | The client's shared documents: add, promote a project source, register a new version |
| Discover | [`/ingest`](#ingest) | mutating | | Bring in raw input, create discovery artifacts |
| Discover | [`/change`](#change) | mutating | | Close a change: gates, seal, close record, its stories join the project backlog |
| Discover | [`/sync`](#sync) | mutating | | Bring in changes, meeting notes, feedback |
| Discover | [`/harvest`](#harvest) | mutating | | Bring in a tagged harvest of an existing codebase |
| Discover | [`/gaps`](#gaps) | mutating | | Regenerate gaps, plan a question round, dispose agent gaps |
| Discover | [`/annotate`](#annotate) | mutating | | Merge the agent's semantic reading as gaps |
| Discover | [`/challenge`](#challenge) | mutating | | Merge advanced elicitation findings as gaps |
| Discover | [`/scrutinize`](#scrutinize) | mutating | | Multi-lens scrutiny, implementability probe, anchor review |
| Discover | [`/assume`](#assume) | mutating | | Register governed assumptions |
| Discover | [`/resolve-gaps`](#resolve-gaps) | mutating | | Process answered gaps |
| Discover | [`/stakeholders`](#stakeholders) | mutating | | List or add owners for elicitation routing |
| Discover | [`/sources`](#sources) | mutating | | Manage the F-NN source registry |
| Discover | [`/extract`](#extract) | mutating | | Extract a change request (or the project request, when it carries element ids) element by element, with coverage |
| Discover | [`/cross`](#cross) | mutating | | Cross-read a change request (or the project request) with the new design and with itself |
| Discover | [`/context-request`](#context-request) | mutating | | Ask a domain for context; move a request along |
| Discover | [`/retrieve`](#retrieve) | read-only | | Focused retrieval from local memory |
| Discover | [`/knowledge`](#knowledge) | read-only | | List, show, trace and search the cited knowledge pieces |
| Discover | [`/reindex`](#reindex) | mutating | | Rebuild local memory |
| Define | [`/maturity`](#maturity) | mutating | | Evaluate readiness for specs |
| Define | [`/brief`](#brief) | mutating | | Confirm brief settings and compile the project brief |
| Define | [`/split`](#split) | mutating | | Assess, propose, confirm, move and close a release series |
| Define | [`/prototype`](#prototype) | mutating | | Inventory, trace and manual of an HTML prototype |
| Define | [`/self-review`](#self-review) | mutating | | Skeptical review, sufficiency check, semantic crosses |
| Specify | [`/specs`](#specs) | mutating | yes | Generate PRD, specs and spec units |
| Specify | [`/compose`](#compose) | mutating | | Merge cited agent narrative into the PRD |
| Specify | [`/export`](#export) | mutating | | Export a shareable artifact |
| Backlog | [`/backlog`](#backlog) | mutating | yes | Generate epics, stories, slice plan |
| Backlog | [`/backlog-status`](#backlog-status) | mutating | | Refresh the backlog board |
| Backlog | [`/story-status`](#story-status) | mutating | yes | Move a story through its lifecycle |
| Backlog | [`/refine-backlog`](#refine-backlog) | mutating | | Merge cited refinement proposals |
| Backlog | [`/implementation-feedback`](#implementation-feedback) | mutating | yes | Record findings from implementation |
| Backlog | [`/quality`](#quality) | mutating | yes | Generate test cases and the readiness audit |
| Verify | [`/trace`](#trace) | mutating | yes | Rewrite the traceability matrix and graph |
| Verify | [`/health`](#health) | read-only | yes | Deterministic health checks |
| Verify | [`/validate`](#validate) | read-only | yes | Structural and integrity validation |
| Verify | [`/status`](#status) | read-only | yes | Ready-to-build verdict and next step |
| Verify | [`/next`](#next) | read-only | yes | The next step alone |
| Verify | [`/view`](#view) | read-only | yes | Read-only HTML view of one artifact |

Each block below uses the same fields: What it does · Type · Use it when · Syntax · Options · Reads · Writes · Refuses when · You get · Next step · See also.

---

# Setup

## `doctor`

**Ask it like this.** Tell the assistant: "Is Sentinel working on this machine?"

**What it does.** Checks that the repository is ready to run Sentinel on every surface: Python version, runtime, the canonical skills and their mirrors, the Kilo Code and Codex adapters, command parity with the manifest, installers, write access, optional memory dependencies and the hook and config files.

**Modes.** In a framework clone (a folder with `sentinel/__init__.py` or `.codex/skills`) every check runs (`"mode": "framework"`). Anywhere else (a project folder with the plugin, the wheel or a `.pyz`) it runs in `"mode": "runtime"`: interpreter, command parity, no network import, workspace ids and portability, write access and the optional memory/MCP extras, plus a `doctor mode` check that says the clone checks were skipped. To check a clone from elsewhere, use `--root`.

**Type.** Exempt (no project).

**Use it when.** After installing or updating Sentinel, after changing skills or adapters, or when a surface behaves oddly.

**Syntax.**

```text
/doctor
python -m sentinel /doctor
python -m sentinel /doctor --root path/to/repo
```

Claude Code has its own `/doctor`. In a Claude Code clone, if `/doctor` runs Claude Code's own diagnostics instead of Sentinel's, send `/sentinel /doctor`. With the Claude Code plugin, type `sentinel /doctor`.

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `--root` | a folder | `.` | Repository root to check. CLI only; the MCP tool always checks the server's root. |

**Reads.** The repository files (skills, adapters, `AGENTS.md`, installers, config files). No workspace.

**Writes.** Nothing in `workspaces/`.

**Refuses when.** The verdict is `FAIL` (a check with status `FAIL`) → exit 5. `WARN` checks do not fail the command.

**You get.** `verdict` (`PASS` or `FAIL`) and `checks`, each with its status (`PASS`, `WARN`, `FAIL`) and detail.

`/doctor` warns (`WARN`, never `FAIL`) when `1_sources/` holds a file Sentinel does not read, such as a PDF or an image (`unsupported files in 1_sources`; each file is named, with the way out: convert it to `.md` and place it in its kind folder). It also warns when the installed LanceDB is not the version the memory constraints file pins, and its network check names `setup_download.py` as the one declared exception.

**Next step.** Fix every `FAIL`; then `/init PROJECT_ID`.

**See also.** [Install: choose your path](02-install.md) · [Admin guide](19-appendix-security-admin.md).

## `setup`

**Ask it like this.** Tell the assistant: "Turn on the better memory search. (The assistant runs this only after you ask: it is the one download Sentinel makes.)"

**What it does.** Turns on semantic memory. Downloads one pinned embedding model, checks every file's sha256 and size, and only then activates it: the model goes to your model cache (`$SENTINEL_HOME` or `~/.ignite-sentinel`), the verified path is saved in `semantic.json`, and every workspace is reindexed. It is the only Sentinel command that may use the network (https only, to `huggingface.co` and `.hf.co` subdomains). Sentinel never downloads, except /setup --semantic-memory, which runs only when you ask for it (you, or your agent at your request in chat) and which checks every file's sha256 before using it. `/init`, `/ingest`, `/next`, `/reindex` and `/doctor` never use the network.

**Type.** Exempt (no project). Never an MCP tool and never automatic: it runs only when asked, by you or by your agent at your request in chat.

**Use it when.** `/doctor` warns that the semantic embedder is not active and you want meaning-based retrieval. Needs the `memory-semantic` extra first; the command names the pip command if it is missing.

**Syntax.**

```text
/setup --semantic-memory
python -m sentinel /setup --semantic-memory
python -m sentinel /setup --semantic-memory --offline-from path/to/model-files
python -m sentinel /setup --status
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `--semantic-memory` | | | Install the pinned semantic model. Needed unless you pass `--status`; with neither, `/setup` exits 3 and names both. |
| `--offline-from` | a folder | | Copy the model files from this folder instead of downloading (air-gapped machines). Still verified by sha256. |
| `--status` | | | Re-verify the installed model without network. Works alone (the short form of `--semantic-memory --status`); cannot be combined with `--offline-from`. |
| `--root` | a folder | `.` | Repository whose workspaces are reindexed. It decides only the install command: the model lives in `SENTINEL_HOME` and `--root` never moves it. |

**Reads.** The pinned model list (`sentinel/templates/semantic_models.json` in a clone, `lib/sentinel/templates/semantic_models.json` in the plugin), the downloaded or supplied files.

**Writes.** The model cache folder and `semantic.json` under the Sentinel home; each workspace's memory index. Nothing else.

**Refuses when.** A file is missing or its sha256 or size differs, or the folder given to `--offline-from` does not exist or has no model files (checked first, before the package), or `/setup` is typed with neither `--semantic-memory` nor `--status`, or the download fails (exit 3; nothing is activated and a previous install stays intact). The `model2vec` package is not installed (exit 4; the next step is the pip command). If reindexing a workspace fails, the model stays active and the result lists a warning per workspace with the command to retry.

**You get.** After an install: `status`, `path`, `revision`, the workspaces `reindexed` and any `warnings`. With `--status` only three keys: `status` (`installed`, `missing` or `mismatch`), `path` and `files` (each file checked; empty when the model is missing). A real `--status` on a machine without the model: `{"status": "missing", "path": "<model cache>/models/potion-multilingual-128M/<revision>", "files": []}`. A workspace that another command is using is skipped with a warning naming `sentinel /reindex ID --full`. Exit code: `0` on success; with `--status`, `0` for `installed` and `missing` and `4` for `mismatch` (a gate: the next step is `/setup --semantic-memory`, which repairs the install). It also works from the `.pyz`.

In Kilo Code the assistant asks before it runs `/setup`.

**Known limit.** The `/setup` messages are English only: `/setup` has no project, so no workspace language to follow. The `next step:` line is always the command to run.

**Next step.** `/doctor` should now show the semantic embedder as active.

**See also.** [Admin guide](19-appendix-security-admin.md).

## `init`

**Ask it like this.** Tell the assistant: "Start a new project called ALTA_PROV."

**What it does.** Creates the workspace `workspaces/<CLIENT>/projects/PROJECT_ID/` with its four doors and the nine kind folders of `1_sources/`, `.sentinel/state/state.json`, `sentinel.config.yaml`, an empty traceability graph and the memory metadata. Without `--client` the project goes under the default client `_own`.

**Type.** Exempt (it creates the workspace the protocol needs). On an existing workspace it still takes the workspace lock; a first `/init` has no workspace to lock yet.

**Use it when.** Starting a new project.

**Syntax.**

```text
/init ALTA_PROV
python -m sentinel /init ALTA_PROV
python -m sentinel /init ALTA_PROV --brief-version 1
/init ALTA_PROV --client COMPRAS
```

In a Claude Code clone, if `/init` starts Claude Code's own built-in project setup (it writes a `CLAUDE.md`), send `/sentinel /init ALTA_PROV`.

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | see [`PROJECT_ID`](#project_id) | required | The workspace to create. |
| `--brief-version` | `1`, `2` | `2` | Which brief compiler the project uses. `1` keeps the v1 brief. |
| `--client` | a client id (same rules as `PROJECT_ID`; `_own`, `_template`, `projects` and `library` are reserved) | `_own` | The client folder the project goes in: `workspaces/COMPRAS/projects/ALTA_PROV/`. A new client folder gets `.sentinel/state/client.json` (what makes it a client), `CLIENT.md`, a `.gitignore` and `projects/`. The shared client library (`library/`) comes in a later release. |

**Reads.** Nothing.

**Writes.** `workspaces/_own/projects/PROJECT_ID/` (or the `--client` folder) with `.gitignore`, `sentinel.config.yaml`, `.sentinel/state/state.json` (phase `initialized`, health `CLEAN`; `/status` shows a `pending` line asking for `/ingest`), `.sentinel/cache/`, the nine kind folders `1_sources/request/`, `answers/`, `meetings/`, `conversations/`, `design/`, `technology/`, `regulations/`, `product/` and `quality/`, empty `2_work/`, `3_deliverables/` and `4_changes/`, the empty graph and the `.sentinel/cache/memory` metadata. Other folders appear when a command first writes them. Running `/init` again on an existing workspace keeps its `state.json` and config, so `--brief-version` does nothing there; switch with `/brief PROJECT_ID --brief-version N`.

**Refuses when.**

- `PROJECT_ID` is invalid → exit 3.
- The workspace exists but its `state.json` is missing while there is a backup (`.sentinel/state/state.json.bak`) or the workspace already holds artifacts → exit 3. `/init` does not recreate it; restore it as described under [exit codes](#exit-codes).
- The workspace's `state.json` does not parse → exit 3.
- `--client` is `_own`, `_template`, `projects` or `library` (reserved), breaks the `PROJECT_ID` rules, names a folder under `workspaces/` that is not a client (a 0.5x project, for example), or differs only in letter case from an existing client → exit 3.
- `PROJECT_ID` already exists under another client (project ids are unique across clients) → exit 3, next step `use another PROJECT_ID, or work on the existing project with /status PROJECT_ID`.
- `PROJECT_ID` differs only in letter case from an existing project (`alta_prov` next to `ALTA_PROV`) → exit 3, naming the existing id to use.

`/init` on a project that already exists, with the same `--client` or with no `--client`, is not a refusal: it exits 0 and changes nothing.

**You get.** `{"workspace": "<path>"}`, for example `{"workspace": ".../workspaces/_own/projects/ALTA_PROV"}`.

**Next step.** Drop the client's request into `1_sources/request/` and run `/ingest PROJECT_ID --source workspaces/_own/projects/PROJECT_ID/1_sources/request/<file>` (registered in place, no copy), or pass a file from outside the workspace: `/ingest PROJECT_ID --source <file>` copies it into `1_sources/request/` once. A brief v2 project also needs `/brief PROJECT_ID --profile ... --genesis ...` once, right after the first ingest; `/next` asks for it.

**See also.** [First project](03-first-project.md) · [`brief`](#brief).

## `dashboard`

**Ask it like this.** Tell the assistant: "Show me all my projects on one page."

**What it does.** Writes one self-contained HTML page that shows every workspace under `workspaces/`: phase, health, verdict, gaps, documents, backlog rollup, gates and suggested commands. It reads every workspace and changes none: the only file it writes is the page itself, at the repository root.

**Type.** Exempt (no single project).

**Use it when.** You want a portfolio overview, or to show the state of several projects offline.

**Syntax.**

```text
/dashboard
python -m sentinel /dashboard --open
python -m sentinel /dashboard --theme my-theme.json
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `--root` | a folder | `.` | Repository root to scan; the page is written there. CLI only. |
| `--open` | flag | off | Open the page in the browser after writing it. MCP: `open_browser`. |
| `--theme` | a built-in theme name or a path to a local theme JSON | `neutral` | Visual theme of the page. |

**Reads.** The `.sentinel/state/state.json` of every project of every client (`workspaces/*/projects/*/`; a folder without `.sentinel/state/client.json` is not a client, so `_template` is skipped) and the workspace Markdown it embeds. A workspace still in the 0.5x layout is left out until `/migrate` moves it.

**Writes.** Nothing inside a workspace. `dashboard.html` at `--root` (git-ignored in a clone; with the plugin or the wheel it lands in your project folder, where it is not): a rebuildable local snapshot that embeds workspace content, not a source of truth.

**Language.** Each workspace's card and panel use its `project_language` (`es*` is Spanish, anything else English). The page frame uses the language most workspaces use; a tie or no workspace gives English.

**Refuses when.** The theme is unknown or invalid → exit 3. A `--root` folder that does not exist → exit 3, and nothing is created.

**You get.** The path of the page, the page `language` and a summary per workspace.

**Next step.** `/status PROJECT_ID` on the project you want to work on.

**See also.** [Dashboard](06-deliver-and-follow.md) · [Themes](20-appendix-customization-team.md).

## `change`

**Ask it like this.** Tell the assistant: "CHG-001 is done: close it, I am María."

**What it does.** Closes a change (`/change PROJECT_ID --close CHG-NNN --by NAME`). It evaluates five gates and, if any is unmet, refuses listing every miss with the command that fixes it: `quality` (the change's quality audit is current: `/quality --change`), `gaps` (no blocking question of the change is open, unless it is deferred as `operativo` with a reason: `/resolve-gaps --change`), `sources` (every F-NN row of the change is closed: `/sources --id F-NN --close`), `impact` (no impact cell of those rows is pending: `/sources --id F-NN --cell DOCUMENT/SECTION --mark reviewed --reason "..."`) and `seal` (the sealed brief is current; if it is not, the close calls the final export itself and, if that export refuses, its refusal is this gate's miss). When every gate passes it seals the brief, writes the close record into `CHANGE.md` (date, who closed it, what of the project it supersedes with ids: units, stories, rules, decisions; the deferred questions with their reason), moves the change's epic and stories into the project `3_deliverables/backlog/` (tagged `change: CHG-NNN`, ids unchanged), regenerates `BACKLOG.md` and marks the change `closed`. The spec units and the slice plan stay in the change folder.

**Type.** Mutating. After the close every mutating command with `--change CHG-NNN` is refused (exit 4, `CHG-NNN is closed (DATE): read-only`); `/status`, `/next`, `/view` and `/validate` keep working with `--change CHG-NNN`. `/next --change CHG-NNN` proposes the close when the change is complete, and says `closed` afterwards.

**After the close.**

- The sources of a closed change are read-only too. Any change to one of its rows is refused with exit 4 (`F-NN is a source of CHG-NNN, which is closed (DATE): read-only`, next step `/status PROJECT_ID --change CHG-NNN`). That covers every `/sources --id F-NN` flag, `/sources --link` with `--role` or `--change` on its linked row (an open change listing it would make it mutable again), `--superseded-by` or `--replacement` naming one of its rows, `/library --promote` and `/sync --source` of a file in its folder. A frozen row is one whose file lives in `4_changes/CHG-NNN/`, or one that only closed changes list. A row the project also uses (it has a path in the project's own folders), or one an open change uses, stays mutable.
- `/sync` without `--source` does not look in a closed change's folder: a file new or edited there is not registered, and the result says so under `notes` (also on stderr as `sentinel note:`). `/library --version` does not offer the new version to a frozen linked row: it skips that row and gives a note (`CHG-NNN is closed: F-NN of PROJECT is not offered the new version L-NN`). The other projects get their candidate as usual.
- `/export PROJECT_ID --artifact brief --change CHG-NNN` hands out a byte-identical copy of the sealed brief. Nothing is re-rendered (see [`export`](#export)).
- If a step of the close fails, the close is undone: the moved files go back and the graph and `state.json` are restored. If even that cannot be done, the refusal (exit 6) names both failures and every file left out of place, with the path it belongs at. A failure after the close is made (memory, `BACKLOG.md`, `CHANGE.md`) does not undo it. It is listed under `warnings` in the result, with the command that rebuilds it, and each one is also printed on stderr as `sentinel note:`.

**Syntax.**

```text
/change ALTA_PROV --close CHG-001 --by "María"
python -m sentinel /change ALTA_PROV --close CHG-001 --by "María"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The project. |
| `--close` | `CHG-NNN` | required | The change to close. |
| `--by` | a name | required | Who closes it; goes into the close record. |

**Refuses when.**

- A gate is unmet → exit 4, naming every unmet gate and the command that fixes it (`CHG-NNN cannot be closed: N unmet condition(s). gate: what (run COMMAND) | ...`); the `next step:` is the first command; nothing is sealed or moved.
- The change is already closed → exit 4, `CHG-NNN is already closed (DATE): it is read-only`.
- The project backlog already holds a file with the name of one to move → exit 4 (`CHG-NNN is not closed: the project backlog already has ...; nothing moved`).
- `--close` is not a change id (`CHG-` and at least three digits; lowercase is accepted) → exit 3, `--close takes a change id (CHG-NNN), not '...'` (in the workspace language).
- `--by` is empty or a placeholder (`...`, `TBD`) → exit 3, `/change --close needs --by NAME: who closes the change`, before anything is written. `--close` or `--by` missing → exit 2.
- The change is not a change of the project → exit 4, `CHG-NNN is not an open change of PROJECT_ID`, with the known changes as the next step.

`/next --change` proposes `--by "..."`: write the real name, because the command as proposed is refused like `--reason`, `--ba`, `--tech` and `--evidence` with a placeholder.

## `migrate`

**Ask it like this.** Tell the assistant: "This workspace is from Sentinel 0.5x. Show me what moving it to the new folders would do." Then, after reading the report: "Move it."

**What it does.** Moves a workspace written by Sentinel 0.5x (numbered folders `00_raw/`, `01_discovery/` ... `08_context_packs/`, `memory.lancedb/`, `.series_work/`, flat under `workspaces/PROJECT_ID/`) into the new layout, once: `1_sources/<kind>/`, `2_work/`, `3_deliverables/`, `4_changes/CHG-NNN/`, `.sentinel/state/` and `.sentinel/cache/`, inside its client folder (`workspaces/<CLIENT or _own>/projects/PROJECT_ID/`). The map of every old folder to its new place is in [Coming from 0.5x](14-what-each-step-produces.md#coming-from-05x-old--new). Ids never change (`F-NN`, `GAP-*`, `DEC-*`, `US-NNN`, `EPIC-*`, `SPEC-U-*`, `TC-*`, `CHG-NNN`, `EVT-*`), and every old path still resolves: each moved source keeps its old path as an alias on its `F-NN` row, and the path strings inside the governed Markdown and JSON of `2_work/`, `3_deliverables/`, `4_changes/` and `.sentinel/state/` are rewritten. Without `--apply` it moves nothing and writes only the report.

**Type.** Exempt (it runs before the v2 state and its protocol log exist). On a workspace in the 0.5x layout every other command except `/doctor`, `/dashboard`, `/status` and `/next` refuses (exit 3, `this workspace uses the 0.5x layout; run /migrate PROJECT [--apply]`); there `/status` and `/next` show only that notice and the `/migrate` step.

**Use it when.** A command says the workspace uses the 0.5x layout, or the `legacy workspaces` check of `/doctor` names it.

**Syntax.**

```text
/migrate ALTA_PROV
/migrate ALTA_PROV --apply
/migrate ALTA_PROV --client COMPRAS --apply
python -m sentinel /migrate ALTA_PROV --dry-run
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The 0.5x workspace to move. |
| `--apply` | flag | off | Move the files (after a backup). Without it the command is a dry run. MCP: `apply`. |
| `--dry-run` | flag | on | Write only the report. The default, accepted to say it explicitly. CLI only: the MCP tool dry-runs unless `apply` is true. |
| `--client` | a client id (same rules as `PROJECT_ID`; `_own`, `_template`, `projects` and `library` are reserved) | `_own` | The client folder the project moves into: `workspaces/COMPRAS/projects/ALTA_PROV/`. A new client folder gets its `.sentinel/state/client.json`, `CLIENT.md`, a `.gitignore` and `projects/`, as with `/init --client`. |

**Reads.** Every file of the 0.5x workspace, its `state.json` and its source manifest.

**Writes.** Without `--apply`: only the report, `.sentinel/state/migration_report.json` and `2_work/migration_report.md`, inside the 0.5x folder: every file, where it goes and why, the files never registered, the path strings no rule maps, and the conflicts. With `--apply`, first a backup `.sentinel/cache/migration_backup.zip` (git-ignored; without the memory index, which is rebuilt), then every file in its new place, the rewritten path strings, `layout_version: 2` and `client_id` in `.sentinel/state/state.json`, the generated `README.md` (and `CHANGE.md`, `CLIENT.md`), the same two reports, and the memory rebuilt (`/reindex --full`). Two old files that land on the same name (`00_raw/06_baseline/sad.md` and `00_raw/02_technology_context/sad.md` both go to `1_sources/technology/`) do not overwrite each other: the second gets a `-2` suffix (`sad-2.md`) and keeps its old path as an alias. A file no rule covers goes to `2_work/unmapped/` and is listed in the report. Nothing is deleted except the empty old folders and Sentinel's own runtime files (a stale lock, the temporary file of an interrupted write), which stay in the backup. `sentinel.config.yaml` and the workspace `.gitignore` stay at the project root: `memory.context_folders` leaves the config (the kind folders replace it) and the `.gitignore` gets the v2 rules, keeping the lines you added. An interrupted run (a file another program holds open) stops with exit 6 and resumes from its journal (`.sentinel/state/migration_journal.json`) on the next `--apply`.

**Your repository's `.gitignore`.** `/migrate` never edits the `.gitignore` at the root of your repo. If you version the 0.5x workspace (a `!workspaces/ALTA_PROV/` line, or files of it tracked by git), its new path `workspaces/_own/projects/ALTA_PROV/` falls under the blanket `workspaces/*` rule and would silently stop being versioned. The dry-run report and the `--apply` notes (`notes`) then name the line to add by hand: `!workspaces/COMPRAS/` (or `!workspaces/_own/`). `/doctor` warns (`versioned workspaces still match the repo's ignore rules`) when workspace files tracked by git are now ignored or gone from disk; without git both checks are skipped.

**Refuses when.**

- With `--apply`, a destination of the new layout already holds other content (a workspace half moved by hand) → exit 2, listing the files in `conflicts`; nothing is moved. The dry run lists the same conflicts and exits 0.
- `--client` is `_own`, `_template`, `projects` or `library`, breaks the `PROJECT_ID` rules, or names a folder under `workspaces/` that is not a client → exit 3.
- There is neither a 0.5x nor a migrated workspace for `PROJECT_ID` → exit 3.

A second run on a workspace already migrated is a no-op (`already_v3`). A `--client` on that second run that names another client is refused (exit 3, `PROJECT_ID is already migrated and lives under client 'X', not 'Y'; nothing was moved`; the next step is the `/migrate` with its own client); the same client is a no-op.

An interrupted `--apply` (a file another program holds open, such as an antivirus, OneDrive or an editor) exits 6 with `/migrate was interrupted at step N (...); nothing was lost`; close that program and run `/migrate PROJECT_ID --apply` again: it resumes from the journal. After `--apply`, the files listed under `not_registered` are not sources yet and `/next` does not mention them: run `/sync PROJECT_ID` to register them.

**0.55.0 -> 0.56.0 (layout 3).** A workspace migrated by 0.55.0 (`layout_version: 2`) needs one more step, and `/migrate PROJECT_ID --apply` does it: the epic (`EPIC-CHG-NNN.md`) and the stories (`US-*.md` with `change: CHG-NNN`) of every change that is still open move from `3_deliverables/backlog/` into `4_changes/CHG-NNN/3_deliverables/backlog/`, ids unchanged. The stories of a closed change stay in the project backlog. Until then every command except `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next` refuses (exit 3, `this workspace uses layout 2; run /migrate PROJECT --apply: one step, moves the stories of open changes into their change folder`). Without `--apply` it writes only the report, with a section `layout v3` that lists each move. With `--apply` it refuses first (exit 4, nothing moved) when a destination already holds other content, backs up what it will move or rewrite (`.sentinel/cache/migration_v3_backup.zip`), journals each move (`.sentinel/cache/migration_v3_journal.json`; an interrupted run exits 6 and resumes on the next `--apply`), rewrites the paths that cite the moved files in `.sentinel/state/`, `2_work/` and `3_deliverables/` (a recorded hash tied to a rewritten file follows it), sets `layout_version: 3`, regenerates the indexes and the board (`/backlog-status`), and lists any citation no rule maps. A 0.5x workspace goes to layout 2 and then to layout 3 in the same `--apply`; a workspace already at layout 3 answers `already_v3` and exits 0.

**You get.** The dry run: `moves` (the count of files that would move), `not_registered` (files the next `/sync` registers), `unmapped_files`, `unmapped_strings`, `rewrites`, `conflicts` and the `report` paths. `--apply`: `moved`, `backup`, `not_registered`, `unmapped_files`, `unmapped_strings`, `rewritten`, `notes`, `reindex` and the `report` paths.

**Next step.** After the dry run, read `2_work/migration_report.md`, then run `/migrate PROJECT_ID --apply`. After it, `/status PROJECT_ID` and `/health PROJECT_ID`; the report says where each old folder went.

**See also.** [Where everything lives](14-what-each-step-produces.md) · [`doctor`](#doctor) · [`status`](#status).

---

# Discover

## `library`

**Ask it like this.** Tell the assistant: "Put the supplier catalogue in the COMPRAS library", or "Share the SAD of PROV_ALTA with every COMPRAS project."

**What it does.** Manages the client library, the documents shared by the projects of one client: `workspaces/<CLIENT>/library/1_sources/<kind>/`, the same nine kind folders as a project, with its own registry whose rows are `L-NN` (same rows as a project's `F-NN`, different prefix). Projects never write to it; it changes only through the three actions below. `--add` registers a shared document: a file from outside is copied once into its kind folder, a secret is redacted like in any source and the unredacted original stays in `library/.sentinel/cache/originals/` (git-ignored, it never leaves the machine); the same content is the same row. `--promote` moves a project source into the library: the project row keeps its `F-NN`, gains a `link` (`client_id`, `library_id`, `path`, `sha256`) and keeps its old path as an alias. `--version` registers a new version of a shared document: the old `L-NN` row is `superseded`, and each project with a current row linked to it gets a candidate new version of that row (`pending_version_of`), the existing flow; its BA confirms with `/sources PROJECT --id OLD --superseded-by NEW`. No project changes silently. Versions do not stack: when a project still has an older candidate pending, only the newest stays pending, the older one is marked `superseded` (its history says so) and the new candidate points at the confirmed row. Every action refreshes the library section of `CLIENT.md`.

**Type.** Exempt (client-level: no single project workspace to log into). It takes the CLIENT, not a PROJECT_ID (`_own` for projects with no client).

**Use it when.** Several projects of one client need the same document, pinned by hash.

**Syntax.**

```text
/library COMPRAS --add catalogo.md --kind product
/library COMPRAS --promote PROV_ALTA F-03
/library COMPRAS --version L-01 catalogo-v2.md
```

**Options.** Exactly one of `--add`, `--promote`, `--version` per call.

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `CLIENT` | a client id (`_own` allowed) | required | The client whose library changes. |
| `--add` | a file | | Register a shared document. Needs `--kind`. MCP: `add`. |
| `--kind` | `request`, `answers`, `meetings`, `conversations`, `design`, `technology`, `regulations`, `product`, `quality` | | With `--add`: the library folder of the document. |
| `--promote` | `PROJECT F-NN` | | Move that project source into the library and link its row. MCP: `promote_project` and `promote_source`. |
| `--version` | `L-NN PATH` | | A new version of that library document. MCP: `version_id` and `version_path`. |

**Reads.** The library manifest, the project's source manifest and the file to move or add; `--version` also reads the source manifest of each project of the client.

**Writes.** `library/1_sources/<kind>/`, `library/.sentinel/state/library_manifest.json`, the redacted copy and, for a secret, the original under `library/.sentinel/cache/originals/L-NN/`; for `--promote`, the project's source manifest and log (its file leaves `1_sources/`, its `.sentinel/cache/originals/` stays) and, for a `.docx`, its redacted text extraction at `library/.sentinel/state/extracted/L-NN.md`, which is what linked projects read, index and export (valid only while it matches the document's hash; without it the document is no evidence); for `--version`, a candidate row in each linked project; `CLIENT.md`.

**Refuses when.** Always exit 3 and nothing moved:

- `--promote`: the project belongs to another client; the row is not `current`; it is already linked; it belongs to a change only (`4_changes/*/1_sources`); the file on disk is not the registered one (hand-edited or missing); the library already holds a file of that name with other content.
- `--promote` of a binary (a `.docx`) whose extracted text holds a secret, even one the project's allowlist let through: the library serves every project of the client, so no project allowlist applies.
- `--version`: `L-NN` is unknown or already superseded; the new file has the content of a row already registered.
- `--promote` of a row of a closed change: refused with exit 4 (the change is read-only, see [`change`](#change)). `--version` refuses nothing for that: a linked row of a closed change is skipped and listed under `skipped` and `notes`, and the other rows get their candidate.
- `--add`: the kind is missing or unknown; the file is not a file; a library file is added under a kind other than the folder it sits in.
- The CLIENT is unknown (it has no `.sentinel/state/client.json`) or its library resolves outside the client folder. The next step names `/init PROJECT_ID --client CLIENT`, which creates the client. For `_own` (reserved, never passed as `--client`) the next step is `/init PROJECT_ID` with no `--client`, which creates `workspaces/_own/`.
- The file is not UTF-8 text and not a valid `.docx`, `.xlsx` or `.pptx` (a PDF or an image is refused) → exit 3, as in `/ingest`.

**You get.** `library_row`; for `--promote` also `project_row`; for `--version` the `candidates` per project and `confirm_with`, the commands that confirm each; `redaction` when a secret was redacted.

**Next step.** After `--add`, link it from a project; after `--promote`, `/reindex PROJECT`; after `--version`, each project's BA confirms its candidate with `/sources PROJECT --id OLD --superseded-by NEW`.

## `ingest`

**Ask it like this.** Tell the assistant: "Here is the client's request in this file. Start the project from it."

**What it does.** Registers the client's request as a source row (`F-NN`): a file already in `1_sources/request/` is registered where it is, and a file from outside the workspace is copied once into `1_sources/request/` (the default kind of `/ingest`). It then creates the discovery artifacts: requirement register, source synthesis, requirement units, gap report, decision log, digest, graph nodes and memory chunks.

**Type.** Mutating.

**Use it when.** You have the project's first client material (a request, notes, a document, an HTML prototype). It runs once per project: every later file (context, a prototype, meeting notes, a new version of a document) goes through `/sync PROJECT_ID --source PATH`, which adds it without resetting anything.

**Syntax.**

```text
/ingest ALTA_PROV --source ../compras/request.md
python -m sentinel /ingest ALTA_PROV --source ../compras/request.docx
/ingest ALTA_PROV --source ../compras/request-v2.md --replace
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a file path | required | The input. `.md`, `.txt`, `.html`, `.htm` are read as UTF-8 text; `.docx` is read with its text, images and comments; `.xlsx` and `.pptx` are read as text (cells, slides). A path that is not found from the folder you run Sentinel from is tried from the project, so `1_sources/request/FILE.md` works. |
| `--replace` | flag | off | Replace the project's primary requirement with this file on purpose. Gaps are rebuilt from the new file, so answered gaps open again; the result says how many and lists the saved answer files to re-apply with `/resolve-gaps`. |
| `--change` | flag | off | The source is a change or new feature on an existing system, not a new project. Details below. |

**`--change` in detail.**

- The request is stored in `4_changes/CHG-nnn/1_sources/request/` (not in the project's `1_sources/`) and the result carries `next_step` and `skill`.
- Opens `CHG-nnn` with only the scope round (`GAP-OBJECTIVE`, `GAP-USERS`, `GAP-SCOPE`, `GAP-PRODUCT-ASIS-TOBE`) in `4_changes/CHG-nnn/2_work/gaps.md`; the project's requirement and gaps are untouched.
- No change brief, specs or backlog yet.

**Reads.** The `--source` file.

**Writes.** For a file from outside the workspace, one redacted copy in `1_sources/request/` (a `.docx` becomes `1_sources/request/NAME.md` plus `1_sources/request/NAME_media/`); a file already in `1_sources/request/` stays as it is (redacted in place when it holds secrets, its original kept in `.sentinel/cache/originals/<F-NN>/`; a dropped `.docx` keeps its binary and its text extraction goes to `.sentinel/state/extracted/<F-NN>.md`), `.sentinel/state/source_manifest.json`, `2_work` (gaps, source synthesis, requirement units, `decisions.md`, `raw_input_digest.md`, `identity_seeds.md`, `discovery_log.md`, `lens_review.md`, `knowledge_state.md` and `.json`, `statement_ledger.json` and `contradictions.md`, and with `--replace` the requirement-unit delta view), `3_deliverables/brief/requirements.md`, the discovery focus pack under `.sentinel/cache/packs`, graph nodes and memory chunks. It sets phase `discovery_completed`, and health `DIRTY` when gaps are open (`CLEAN` when none are). A `.md`, `.txt`, `.html` or `.htm` copy keeps its extension; a UTF-8 file with an unknown extension is stored as Markdown with a `source_format.warning`.

**Refuses when.**

- The workspace does not exist → exit 4.
- The project already has its primary requirement and `--replace` is not given → exit 4, and nothing changes. The next step names `/sync PROJECT_ID --source PATH` to add the file, and `--replace` to replace the primary requirement.
- The file is not UTF-8 text and not a readable `.docx`, `.xlsx` or `.pptx` (a PDF, an image, a damaged Office file) → exit 3, before any source row opens: `<name>: not UTF-8 text and not a supported document (supported: .md, .txt, .html, .htm, .docx, .xlsx, .pptx). Convert it to Markdown first.` The next step is to convert the file to Markdown and run the command again. A `.txt` or `.md` saved as UTF-16 → exit 3, `--source is not UTF-8 text`, with the next step to save it as UTF-8. A UTF-8 text file with another extension is accepted and stored as Markdown, with a `source_format.warning`.
- `--change` together with `--replace` → exit 3: a change never replaces the primary requirement.
- `--change` with a file whose name is already the request of an open change → exit 4, naming that change and `/gaps PROJECT_ID --change CHG-NNN`.

The second-`/ingest` check comes first: a second `/ingest` of a PDF is refused as a second request (exit 4), not as a format. A file already inside `1_sources/` is registered where it is, with the kind of its folder: a request dropped in `1_sources/meetings/` becomes a `meetings` row with authority `minutes`, and a warning on stderr says so. Move it with `/sources PROJECT_ID --id F-NN --kind request`.
- The file does not exist → exit 3 (`--source file not found`) with no traceback; check the path, it is read relative to the folder you run Sentinel from.

**You get.** The paths created and the source row. With `--replace`, a `replaced` block: the previous primary file, the answered gaps open again (`gaps_reopened`, counted in `answered_gaps_reopened`), the decided rules kept or retired and the questions opened, carried, retired or released (`rules_carried`, `rules_retired`, `questions_opened`, `questions_carried`, `questions_retired`, `questions_released`), the `saved_answers` files under `1_sources/answers/` (only the answer files you sent to `/resolve-gaps` for the project: no resolution reports, no responses of a change) and how to re-apply them.

**Next step.** On the first ingest of a brief v2 project, confirm its settings now with `/brief PROJECT_ID --profile ... --genesis ...` (`/next` asks for it with suggested values). Then read `2_work/gaps.md`, deepen it with `/annotate`, `/challenge` or `/scrutinize` if useful, and share it with the client.

**See also.** [First project](03-first-project.md) · skill `sentinel-discovery`.

## `sync`

**Ask it like this.** Tell the assistant: "The client sent meeting notes with changes. Bring them into the project."

**What it does.** Brings a change into the project: a change request, meeting notes, stakeholder feedback, a new version of a document. It records a change (`CHG`), writes an impact report, applies any `### GAP-*` answer blocks with the same rules as `/resolve-gaps`, detects contradictions between sources, and flags downstream artifacts that may now be stale.

**Type.** Mutating.

**Use it when.** Something changed after the first ingest, or a meeting happened.

**Syntax.**

```text
/sync ALTA_PROV
/sync ALTA_PROV --source ../compras/2026-11-10-review.md --kind meetings --note "Steering review"
/sync ALTA_PROV --source ../compras/meeting.md --kind meetings --digest
/sync ALTA_PROV --digest
/sync ALTA_PROV --source ../compras/board-note.md --kind conversations --analysis change-analysis.json
/sync ALTA_PROV --change CHG-001 --source ../compras/v2/pedido.md --role pedido --supersedes F-02
/sync ALTA_PROV --change CHG-001
```

The first form is the usual one: drop the file into its kind folder (`workspaces/_own/projects/ALTA_PROV/1_sources/meetings/` for minutes) and run a bare `/sync ALTA_PROV`. The file you dropped **is** the source: Sentinel registers it where it is, with the kind of its folder, and makes no copy. `--source` with `--kind` is for a file that sits outside the workspace (here in `../compras/`, a folder of yours outside the Sentinel root): Sentinel copies it once into that kind folder and registers the copy.

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a file path | none | The file to bring in. A file inside `1_sources/` is registered in place; a file from outside the workspace needs `--kind`. Without `--source`, `/sync` scans `1_sources/` (and only it: `2_work/`, `3_deliverables/` and `.sentinel/` are never read as input) for new files, by content hash recorded in `.sentinel/state/source_manifest.json`. |
| `--kind` | `request`, `answers`, `meetings`, `conversations`, `design`, `technology`, `regulations`, `product`, `quality` | none | With `--source` from outside the workspace: the `1_sources/` folder the file is copied to. Required for such a file. On a file already in `1_sources/` the folder is the kind: a different `--kind` is not applied, and the result names `/sources PROJECT_ID --id F-NN --kind KIND`, which moves it. |
| `--note` | text | empty | Why the change exists; kept in the change record (with `--change`, in the header of `sync_report.md`). Not applied, and said on stderr, when the content is already loaded. |
| `--change` | `CHG-NNN` | none | Sync one open change instead of the project (see below). The project form is unchanged. |
| `--role` | `request`, `baseline`, `prior_plan`, `new_design` (Spanish `pedido`, `linea_de_base`, `plan_previo`, `diseno_nuevo` also accepted) | none | Required with `--change --source`: what the new document is. |
| `--supersedes` | `F-NN` | none | With `--change --source`: the BA confirms the file is a new version of that row. |
| `--digest` | flag | off | Also write a structured digest of an unstructured interaction (transcript, mail, chat): candidate answers, decision candidates, new gaps. It proposes, never applies. Works with or without `--source`. |
| `--analysis` | a JSON file | none | Needs `--source`. An agent's cited reading of the note: change candidates (`reopen_gap`, `invalidate_assumption`, `contradiction`), each with a verbatim quote from the note and one from the target. Each valid candidate opens one blocking `GAP-CHG-<hash>`. Shape: skill `sentinel-sync`, `references/change-analysis.md`. |

**Prose is stored, not interpreted.** `/sync` interprets `### GAP-*` answer blocks and short `Subject: value` statements. Any other line is stored and indexed but changes nothing: `prose_review` in the result (and the impact report) counts those lines and lists each decision line ("The board decided: ...", "El directorio decidió: ...") next to the closed gaps and live assumptions it shares words with. That list is a hint: it never claims a contradiction and never opens, closes or reopens anything. To act on it, pass `--analysis`.

**A new source in a change.** In chat: "the client sent a new version of the request for CHG-001". `/sync PROJECT_ID --change CHG-NNN --source PATH --role ROLE` loads the file with the role it plays (as `/sources --load` does) and decides whether it is a new version: the same path as a loaded row, or the same role and file name as a current one, makes it a candidate. `--supersedes F-NN` is the BA's confirmation (the old row becomes `superseded`); without it the row stays a candidate and the next step is `/sources PROJECT_ID --id F-OLD --superseded-by F-NEW` (or `--id F-NEW --current`). Once confirmed, Sentinel computes what the new source touched: the claims of the cross-reads whose quote is still literal are carried with their questions and answers, and the touched claims and the new or changed elements are marked to read again. The result lists `loaded` (with `version_of`, `confirmed`, `reused`), `sync` (with `report_path` and the commands) and `next_step`. Without `--source` it scans, for each role, the kind folder that role defaults to (`request/` for `pedido`, `technology/` for `linea_de_base`, `product/` for `plan_previo`, `design/` for `diseno_nuevo`), first in `4_changes/CHG-NNN/1_sources/` and then in the project's `1_sources/` (shared by every change), for files not yet registered, and skips the ones already registered to another change; confirm with the BA which change the files belong to. The same content as a loaded row is "nothing new" and runs nothing; a source that is a version of nothing runs the touched set at once.

**Reads.** The `--source` file or the scanned folders; the source registry; with `--analysis`, the analysis file, `gaps.md`, `assumptions.md` and the confirmed answers.

**Writes.** For a file from outside the workspace, one copy in `1_sources/<kind>/` (redacted when it holds secrets); a file already in `1_sources/` is not copied (when it holds secrets it is redacted in place, and its original goes to `.sentinel/cache/originals/<F-NN>/`, git-ignored). The report `<name>_impact_report.md` goes to `2_work/sync_reports/`, never next to the source. Also `2_work/sync_reports/metabolism_log.md`, `2_work/gaps.md` when the change raises new gaps (`origin: sync`), seeds and decisions for any `### GAP-*` answer it closes, refreshed `2_work/knowledge_state.*` and `development_readiness.json` when knowledge moves, `.sentinel/state/discovery/statement_ledger.json` and `contradictions.md`, the focus pack `.sentinel/cache/packs/sync_focus.json`, source rows, graph edges and memory chunks. With `--digest`, `<name>_interaction_digest.md` (section (f) lists the decision-line hints) and, when it finds candidate answers, a `<name>_gap_response_proposed.md` file with every entry `PROPOSED`, for the BA to review; both land in `2_work/sync_reports/` next to the impact report. With `--analysis`, the `GAP-CHG` rows in `gaps.md`, `.sentinel/state/discovery/change_candidates.json`, a copy of the analysis under `.sentinel/state/discovery/change_analyses` and a line in `agent_sweep_log.md`. Nothing else moves: the target gap stays closed and the assumption keeps its status until the BA accepts.

**Refuses when.**

- The workspace does not exist → exit 4.
- `--source` is a folder → exit 3 (`--source must be a file`). `/sync` reads one file per run; to pick up a folder of new files, drop them into their kind folders under `1_sources/` and run `/sync` without `--source`.
- `--source` from outside the workspace without `--kind`, or with a kind that is not one of the nine → exit 3, with the list of kinds (`a file from outside the workspace needs --kind KIND; kinds: ...`). `--kind` without `--source` → exit 3.
- `--analysis` without `--source` → exit 3.
- With `--change`: `--source` without `--role`, `--role` or `--supersedes` without `--change` or without `--source`, `--analysis` or `--digest` → exit 3; an id that is an event of a project `/sync` and not an open change is refused with the list of changes.
- A scan (no `--source`) with new files, or `--source`, before the first `/ingest` → exit 4 (a gate), `No request is loaded yet: /sync and /harvest register nothing before /ingest. Load the request first.` Nothing is registered. The next step reads `/ingest PROJECT_ID --source 1_sources/request/<file>`, and `/ingest` accepts that project-relative path.
- A scan that meets a file it cannot read does not stop: the rest of the files are registered, and the result lists each refused file under `refused` (`path`, `status`, `reason`, `next_step`). A file it cannot decode (a `.md` saved as UTF-16) has `status: unreadable`; fix it (save it as UTF-8) and scan again. The scan exits 3 when anything was refused.

**What a scan reads.** The scan reads `.md`, `.txt`, `.html`, `.htm`, `.docx`, `.xlsx` and `.pptx`. A PDF, an image or any other format in `1_sources/` is not loaded: it is listed under `refused` with `status: unsupported` and the next step (convert it to `.md` and place it in its kind folder), the scan exits 3, `/doctor` warns, and `/status` and `/next` say `Not loaded: ...`. Hidden files, Office lock files (`~$...`) and the `NAME_media/` folders of an extraction are not client input and are never listed. `--kind` is checked even for content that is already loaded (a kind that is not one of the nine → exit 3); content already loaded answers `already_loaded` whatever `--note` or `--digest` say, and a note on stderr names the `F-NN` and says they were not applied.
- `--analysis` with a quote not found verbatim in the note or the target, a target that does not exist or is in the wrong state (a gap that is not `CLOSED`/`PARTIALLY_CLOSED`, an assumption that is not `ASSUMED`/`VALIDATED`, an unregistered source), or a note that declares itself not validated → exit 3 listing every reason. The analysis is checked before the note is stored, so nothing is written.

**New gaps come from the change.** A gap that quotes a mention (`GAP-AUTH-MODEL` for "auth", `GAP-CTP-BATCH` for "batch process", a weak-word gap) opens only when the synced file itself says it; the workspace text (gaps, brief, specs) is read only to tell whether something is still missing everywhere.

**Source kind.** The folder declares the kind and the row stores it at registration: `request/`, `answers/` and `product/` give authority `client_document`, `meetings/` `minutes`, `conversations/` `interaction`, `design/` `prototype`, `technology/` `tech_lead`, `regulations/` `norm`, `quality/` `spec`. Nothing is guessed from the file name. A file at the root of `1_sources/` (or in an unknown sub-folder) registers as kind `unsorted`, authority `unclassified`: it is indexed but left out of cross-reads and precedence, and `/status`, `/next` and `source_authority.next_step` ask for `/sources PROJECT_ID --id F-NN --kind KIND`, which moves it into its folder. A finer authority within a kind (an API contract in `technology/`) is set with `/sources PROJECT_ID --id F-NN --authority KIND`.

**A registered file edited by hand.** A file in `1_sources/` whose content no longer matches its row is a candidate new version of that same row (`candidate_versions` in the bare `/sync` result; `/status` and `/health` show it), never a new source. `/next` asks you to confirm it (`/sources PROJECT_ID --id F-OLD --superseded-by F-NEW`), or revert the file. `/ingest --replace` over a hand-edited primary requirement supersedes the old row.

**You get.** With `--source`: `event_id` (an `EVT-nnn`: the id of this `/sync`; no change is opened, so it is not a `CHG-nnn`), the copy `path`, `source_authority` (the row's id and authority, plus `next_step` when it is `unclassified`), `coverage_questions` (only when the answers it carried opened a `GAP-COV-*` question: a gap with rules in force answered again), `closed_gaps_detected_again` (closed gaps the scan found again; they stay `CLOSED`, report only), answered context requests, the `context_pack` path, `prose_review`, `interaction_digest` (with `--digest`; its `gap_answer_candidates` lists open gaps only, and a line that matches a gap that is already closed is listed apart in `closed_gap_matches` with `gap_id`, `reason: "already closed"`, `quote` and `line`, never as an answer), and with `--analysis` the `change_analysis` block (`opened`, `skipped_existing`). Without `--source`: `{"mode": "autonomous", "detected", "processed", "duplicate_content", "candidate_versions" (only when a registered file was edited), "changes": [...]}`, where each item of `changes` is the result above for one file and `duplicate_content` lists new paths whose content was already registered. There is no top-level change id in that mode, and the default note is `autonomous sync`.

A file whose content is already loaded answers `already_loaded` with its `F-NN` and its `event_id` (`EVT-NNN`) and writes nothing: no new event, copy or review. A note whose prose changed nothing says so on stderr (the same hint `/next` shows until the next `/sync`).

**Next step.** Review the impact report. If a proposed gap response was written, confirm it and run `/resolve-gaps`. For each `GAP-CHG`, decide with `/gaps --id GAP-CHG-x --disposition accepted`, or `--disposition rejected --reason TEXT`. Then `/maturity`.

**See also.** [A new source midway](10-new-source-midway.md) · [`sources`](#sources) · skill `sentinel-sync`.

## `harvest`

**Ask it like this.** Tell the assistant: "Read the existing codebase and add what it does to the brief."

**What it does.** Brings in a tagged harvest of an existing system's code (brownfield). Each claim carries a tag: `[HECHO repo:file]`, `[INFERIDO]`, `[NO ENCONTRADO where]`, `[FUERA DEL CÓDIGO topic]`, `[DIVERGENCIA repo:file]` (English tags also work). The harvest feeds §5 of the brief v2.

**Type.** Mutating.

**Use it when.** The project extends, integrates with or replaces an existing system and you want the code's facts in the brief.

**Syntax.**

```text
/harvest ALTA_PROV --source harvest.md
/harvest ALTA_PROV --source harvest.md --change CHG-001
python -m sentinel /harvest ALTA_PROV --source harvest.md
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a Markdown file | required | The harvest, written locally with the `sentinel-brownfield-harvest` skill (blocks `## B0 Inventory` to `## B8`). B0 lists code with `- repo: name — path` and documents with `- doc: name — path`; B6 to B8 are screens, flows, and rules and roles. |
| `--change` | `CHG-NNN` | none | Opens the harvest's gaps (GAP-HRV-*) in that change instead of the project. A workspace that only has changes refuses the harvest without it. In a change, the harvest is also the cross-read of the request against the existing system (the baseline cross-read of `/cross` and `/next --change`), and its `NO ENCONTRADO` claims become candidate new surfaces. |

**Reads.** The harvest file.

**Writes.** A redacted copy as a source row of kind `built` under `2_work/harvest`, and `.sentinel/state/discovery/harvest.json`, which the brief v2 reads. An "out of code" claim opens a non-blocking domain gap; a README/code divergence opens a high gap.

You can deliver the harvest one block at a time: each run adds its blocks to `harvest.json`. The first file needs B0; later files may name the repos listed in an earlier B0. A block delivered again replaces that block only.

**Refuses when.** The harvest is invalid (a fact naming a repo not in any B0 delivered so far, a `doc:` whose path is not in the workspace (the refusal adds `loaded as <the files of the cited folder>` and the `/sources ... --load` step), an unknown "out of code" topic...) → exit 3 with every reason. An unknown or closed `--change` → exit 4. A workspace that only has changes, without `--change` → exit 4, naming `/harvest PROJECT_ID --source FILE --change CHG-NNN`.

**Before `/ingest`.** `/harvest` on a project with no `2_work/gaps.md` (no request loaded, no change) is refused (exit 4, a gate) and registers nothing: its gaps would have nowhere to go. The next step is `/ingest PROJECT_ID --source 1_sources/request/<file>`; run the `/harvest` after it.

**You get.** The source row, the tag coverage over all harvests, the blocks this file delivered and all blocks registered so far, and the gaps opened.

**Next step.** `/brief PROJECT_ID --genesis brownfield-...` to confirm the genesis, then `/maturity`.

**See also.** [Opening a change](07-open-a-change.md) · skill `sentinel-brownfield-harvest`.

## `gaps`

**Ask it like this.** Tell the assistant: "What is still missing? Which questions should I ask first?"

**What it does.** Four jobs, chosen by the options: regenerate `gaps.md`, the gap ledger (the client gets the interview export, not this file); plan the next round of at most N questions; record the BA's disposition on a gap an agent raised; or accept a knowledge-base answer for a gap (`--accept-kb`).

**Type.** Mutating.

**Use it when.** Before sharing gaps with a client or domain owner; before a meeting (`--top`); after reviewing agent-raised gaps (`--disposition`); to class an open question of a change as operational (`--impact`); after reviewing `gaps-interview-ba.md`, to accept the knowledge base's answer (`--accept-kb`). In chat: "The Purchasing area resolves GAP-SED-1A2B, it does not stop the build." or "The KB answer for GAP-NOMBRE-LEGAL holds, I accept it."

**Syntax.**

```text
/gaps ALTA_PROV
/gaps ALTA_PROV --top 5
/gaps ALTA_PROV --id GAP-DATA-RETENTION --disposition accepted
/gaps ALTA_PROV --id GAP-DATA-RETENTION --disposition rejected --reason "covered by the SLA clause"
/gaps ALTA_PROV --id GAP-CHG-3F9A1C --disposition accepted
/gaps ALTA_PROV --change CHG-001 --id GAP-SED-1A2B --impact operativo --reason "the Purchasing area defines it"
/gaps ALTA_PROV --accept-kb GAP-NOMBRE-LEGAL --piece term:razon_social --by "Ana Compras"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--id` | a `GAP-*` id | none | The gap to act on. Goes with `--disposition`, or with `--change` and `--impact` or `--accept-prior`. Alone it is refused (exit 3) and the message names `--disposition` as what is missing. |
| `--disposition` | `accepted`, `rejected`, `irrelevant` | none | The BA's verdict on a gap raised by an agentic channel, that is a gap whose origin is `agent`, `challenge`, `scrutiny`, `implementability-probe`, `self-review`, `sufficiency` (`GAP-SUF-*`), `anchor-review` (`GAP-ANC-*`) or `cross-review` (`GAP-XRV-*`). |
| `--reason` | text | empty | Why. Required for `rejected` and `irrelevant`. |
| `--top` | an integer | none | Plan a round of at most N open gaps. Every blocking gap comes first, even when they are more than N (the answer then carries `blocking_over_top` and `message`, and no medium gap is listed); then the medium ones, each group ordered scope, then security and privacy, then UX, then technical, then by severity. Not available for a change: a workspace that only has changes refuses it (exit 4) and points at `/next --change`. |
| `--change` | `CHG-nnn` | none | Regenerate the gap file of that change (`4_changes/CHG-nnn/2_work/gaps.md`) instead of the project's. |
| `--impact` | `construccion`, `operativo` (also `construction`, `operational`; the stored key is Spanish) | none | With `--change`, `--id` and `--reason`: classes an open question that does not block as a deferred item. `construccion` (the default for every such question) holds back the change verdict (`/status --change`, `verdict`); `operativo` only warns. A blocking or closed question is refused. |
| `--accept-prior` | flag | off | With `--change` and `--id`: closes a `PRE_DECIDED` question of the change, one an earlier decision of the same change already answers, with that decision. Details below. |
| `--accept-kb` | a `GAP-*` id | none | Close this open gap with one of its knowledge-base candidates. Goes with `--piece` and `--by`; add `--change` for a change's gap. Details below. MCP: `accept_kb`. |
| `--piece` | a piece id (for example `term:razon_social`) | none | The candidate piece `--accept-kb` accepts. MCP: `piece`. |
| `--by` | a person's name | none | Who accepts the answer. Required with `--accept-kb` (exit 3 without it); an agent name (`Claude`, `Codex`, `assistant`...) is refused. MCP: `by`. |

**`--accept-prior` in detail.**

- A `PRE_DECIDED` question does not block; `/status --change` and `/next --change` list it under `pre_decided`.
- Answering it differently in `/resolve-gaps` overrides the earlier decision.
- Works only on a direct link (the same quoted statement, or the same rule, criterion or story of the request); a memory suggestion or a request already made to Design (`PD-nn`) needs a normal answer and is refused.
- It closes with the earlier decision as it stands now and keeps its option; the result carries `match`, `basis`, `option` and `warnings`.
- Refused when there is no earlier decision, the earlier decision was reopened or withdrawn, or the question is closed.

**`--accept-kb` in detail.**

- A knowledge-base candidate never closes a gap by itself; this command is the only way a KB answer closes one. The candidates are the pieces listed for the gap in `gaps-interview-ba.md` (and in the `kb_candidates` of the `/annotate`, `/challenge`... result).
- At accept time Sentinel reads the live pieces ledger (`knowledge_pieces.json`) again. The piece must exist, be `current` and `confirmed`, keep at least one `F-NN` citation with its quote from a source still in force, and match the gap's candidate, that is one of the pieces recorded when the gap was looked up (once, when it opened; the knowledge base is not searched again). Any failed check refuses the command (exit 3); the message names the check and the next step (another candidate, or `/resolve-gaps`). Nothing is written.
- On success the gap closes with closure reason `kb_accept` and a note naming who accepted it, the piece and its citation `F-NN:line «quote»`. In the project, `decisions.md` gets the decision row (`[kb_accept]`, the piece, the citation, and `Decided by` = `--by`); a change keeps the decision in its gap row. The acceptance is also stored next to the lookup in `kb_candidates.json`.
- If `gaps-interview-ba.md` exists, it is rewritten without the gap, and removed when nothing is left to confirm.
- A closed gap, an unknown gap or a closed change (read-only, exit 4) is refused.
- A gap with its own closure path is refused (exit 3) with that path as the next step, and never gets a candidate: `GAP-BRIEF-PROFILE` (`/brief`), a change's `GAP-SCOPE` (the Border block in `/resolve-gaps`), a late change `GAP-CHG-*` (`--disposition`), a conflict `GAP-CHQ-*`, a coverage `GAP-COV-*` or any question that offers options `(A)`/`(B)` (the letter in `/resolve-gaps`), and a `PRE_DECIDED` question (`--accept-prior`).
- All or nothing: if a step fails after the first write, every file it touched is put back as it was, so running it again works.
- The derived files an opted-in brief v2 compile writes on the way are not restored; the next `/brief` regenerates them.

**On any other gap the disposition only records your call.** It goes to `.sentinel/state/discovery/agent_dispositions.json` and feeds the per-channel false-alarm metrics that `/maturity` reports. The gap row in `gaps.md` does not change: a critical or high gap marked `irrelevant` stays open and keeps `/maturity` `BLOCKED`. To take it out of the way, close it through `/resolve-gaps` (for example with `Decision status: not applicable` and the reason).

**On a `GAP-CHG` the disposition has an effect** (a late change opened by `/sync --analysis`):

- `accepted` applies the change: a `reopen_gap` candidate reopens the target gap and keeps its previous closure on record; an `invalidate_assumption` candidate marks the assumption `INVALIDATED` and reopens the gap it held. The `GAP-CHG` closes, and the knowledge metabolism marks the brief, PRD and backlog stale. A `contradiction` candidate closes with the next step to record which source governs (`/sources --precedence`).
- `rejected` or `irrelevant` closes the `GAP-CHG` as a false alarm and moves nothing else.

Both count in the per-channel disposition metrics (channel `agent`).

**Reads.** `2_work/gaps.md` and its side records.

**Writes.**

- Default: `2_work/gaps.md` with `Kind` and `Closure` columns, and `.sentinel/state/discovery/gap_elicitation.json`.
- `--top`: `2_work/gap_round.md`.
- `--disposition`: `.sentinel/state/discovery/agent_dispositions.json`. On a `GAP-CHG`, also `gaps.md`, `change_candidates.json`, and with `accepted` `assumptions.md` and the knowledge ledger.

**Refuses when.**

- Before `/ingest` → exit 4.
- `--disposition` without `--id`, or `--id` without `--disposition` → exit 3.
- A gap id that is not in `gaps.md`, or a gap whose origin is not an agentic channel (a `checklist` gap such as `GAP-TECH-NFR`, a `harvest` or `sync` gap) → exit 3.
- `rejected` or `irrelevant` without `--reason` → exit 3.
- A `GAP-CHG` that was already disposed → exit 3; a change applies once.
- `accepted` on a `GAP-CHG` whose target moved since (the gap was reopened, the assumption invalidated) → exit 4.

**You get.** The gap counts, `momtest_warnings` (questions phrased as hypotheticals instead of past events; non-blocking), the round, or the disposition recorded.

**Next step.** Send the client the interview script (`/export --artifact gaps --format interview`), not `gaps.md`. When the answered copy comes back, pass it to `/resolve-gaps` as it is.

**See also.** [Artifact reference](14-what-each-step-produces.md) · [From request to brief](04-from-request-to-brief.md).

## `annotate`

**Ask it like this.** Tell the assistant: "Read the request again for meaning and find what the checklist missed."

**What it does.** Merges the agent's semantic reading of the raw input as gaps with `origin: agent`. It catches what the deterministic checklist misses: things named but not defined.

**Type.** Mutating.

**Use it when.** After `/ingest`, when you want the agent to read for meaning.

**Syntax.**

```text
/annotate ALTA_PROV --source analysis.json
python -m sentinel /annotate ALTA_PROV --source analysis.json
/annotate ALTA_PROV --source analysis.json --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a JSON file | required | `gaps` (each with `id` `GAP-*`, `lens`, `severity`, `question`, verbatim `evidence`), optional `ambiguities` and `assumptions`. Written with the `sentinel-annotate` skill. |
| `--change` | `CHG-NNN` | none | Read that change instead of the project: its own text is quoted and its gaps open in `4_changes/CHG-NNN/2_work/gaps.md` (see below). A workspace that only has changes refuses the command without it. |

**Reads.** The JSON and the raw input under `1_sources` (every quote must be found there verbatim).

**Writes.** `2_work/gaps.md` (with an `Origin` column), `2_work/agent_annotation_log.md`, a copy under `.sentinel/cache/annotations`, a graph node, `gap_counts.agent_origin` in `state.json`, and a line in `2_work/agent_sweep_log.md`.

**Refuses when.**

- Before `/ingest`, or no raw input → exit 4.
- The payload is refused (bad id, undeclared lens, severity outside `critical`, `high`, `medium`, `low`, missing question, quote not verbatim, or a sweep-protocol violation) → exit 3, nothing stored.

**With `--change CHG-NNN`.** In chat: "read the change CHG-001 for meaning". The quotable text is the change's own: its request, the answers already given, its brief when it exists, and the current baseline, new-design and harvest readings (not the project's raw input). The gaps open in `4_changes/CHG-NNN/2_work/gaps.md`, the log is `4_changes/CHG-NNN/2_work/agent_annotation_log.md` and the project's `gaps.md`, ledger and counts do not move. A workspace that only has changes refuses the form without `--change` and names it.

**You get.** The accepted gaps and the counts.

**Next step.** `/gaps PROJECT_ID --id GAP-X --disposition ...` to record your call on each agent gap (it does not close the gap), answer or close the ones that matter with `/resolve-gaps`, then `/maturity`.

**See also.** [From request to brief](04-from-request-to-brief.md) · skill `sentinel-annotate`.

## `challenge`

**Ask it like this.** Tell the assistant: "Stress-test the request: what is nobody asking?"

**What it does.** Merges advanced elicitation findings as gaps with `origin: challenge`: pre-mortem, role-play by lens, assumption inversion and JTBD four forces. With a declared `respondent_profile` in the domain context, it calibrates the wording of each prompt.

**Type.** Mutating.

**Use it when.** You want to surface what is not being said, before maturity.

**Syntax.**

```text
/challenge ALTA_PROV --source findings.json
python -m sentinel /challenge ALTA_PROV --source findings.json
/challenge ALTA_PROV --source findings.json --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a JSON file | required | Shaped like `/annotate` (`gaps` with an optional `technique`), plus optional `premortem` and `assumptions_inverted`. Written with the `sentinel-challenge` skill. |
| `--change` | `CHG-NNN` | none | Challenge that change instead of the project; its questions open in `4_changes/CHG-NNN/2_work/gaps.md` (see below). A workspace that only has changes refuses the command without it. |

**Reads.** The JSON, the raw input, the technique catalog `sentinel/techniques/*.json`.

**Writes.** `2_work/gaps.md`, `2_work/challenge_report.md`, a copy under `.sentinel/cache/challenges`, a graph node and `gap_counts.challenge_origin`.

**With `--change CHG-NNN`.** In chat: "challenge the change CHG-001: what is nobody asking?". Same techniques, same quote check, over the change's own text (request, answers, brief, baseline and design readings). The questions open in `4_changes/CHG-NNN/2_work/gaps.md` (a question the change already decided is not asked again), the report is `4_changes/CHG-NNN/2_work/challenge_report.md` in the language of the change, and nothing of the project moves. A blocking question makes `/next --change` ask for the lenses again.

**Refuses when.** Before `/ingest`, or no raw input → exit 4. Payload refused → exit 3. A workspace that only has changes, without `--change` → exit 4, naming the flag.

**You get.** The findings by lens and technique.

**Next step.** Record your call on each new gap with `/gaps --id GAP-X --disposition ...` (it does not close the gap), answer or close the ones that matter with `/resolve-gaps`, then `/maturity`.

**See also.** skill `sentinel-challenge`.

## `scrutinize`

**Ask it like this.** Tell the assistant: "Check the request lens by lens against the domain context."

**What it does.** Deep, cited review in one of three modes:

- `scrutiny` (default): multi-lens findings that may cross the client's text with ingested domain context (`unstated-assumption`, `contradiction`, `mention-without-counterpart`, `domain-conflict`).
- `implementability-probe`: before building, a coding agent declares per requirement unit (`RU-NNN`) what it is missing.
- `anchors`: checks that each passage the brief v2 cites holds what the brief says it holds.

**Type.** Mutating.

**Use it when.** Before maturity on a complex project, before handing to developers (probe), or before sharing a brief v2 (anchors).

**Syntax.**

```text
/scrutinize ALTA_PROV --source scrutiny.json
/scrutinize ALTA_PROV --source scrutiny.json --lens technical
/scrutinize ALTA_PROV --mode implementability-probe --source probe.json
/scrutinize ALTA_PROV --mode anchors --source review.json
/scrutinize ALTA_PROV --source scrutiny.json --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a JSON file | required | The findings, written with the `sentinel-scrutiny` skill. |
| `--lens` | a declared lens | none | Accept only findings of this lens; others are refused. Ignored in `anchors` mode. |
| `--mode` | `scrutiny`, `implementability-probe`, `anchors` | `scrutiny` | Which review. |
| `--change` | `CHG-NNN` | none | Scrutinize that change instead of the project (only the `scrutiny` mode; see below). A workspace that only has changes refuses the command without it. |

**Reads.** The JSON, the raw input and the domain sources in `1_sources/`; for `anchors`, the brief v2 and the source registry.

**Writes.**

- `scrutiny`: `2_work/gaps.md`, `2_work/scrutiny_report.md`, a copy under `.sentinel/cache/scrutiny`, `knowledge_state.*`.
- `implementability-probe`: `2_work/implementability_probe_report.md` and a copy under `.sentinel/cache/implementability_probe`; gaps with `origin: implementability-probe`.
- `anchors`: `GAP-ANC-*` gaps and a line in `2_work/anchor_review_log.md`. The brief is never edited.

**With `--change CHG-NNN`.** In chat: "scrutinize the change CHG-001 by lens". Only the `scrutiny` mode, over the change's own text (request, answers, brief, baseline and design readings; the project's domain context is not part of it). Findings open in `4_changes/CHG-NNN/2_work/gaps.md` and the report is `4_changes/CHG-NNN/2_work/scrutiny_report.md`; the knowledge ledger, readiness and health of the project are not touched. `--mode implementability-probe` and `--mode anchors` are per project and refuse with `--change`.

**Refuses when.** Before `/ingest`, or no evidence under `1_sources` → exit 4. `anchors` without a brief v2 → exit 4. Payload refused → exit 3. `--change` with the probe or anchors mode → exit 3. A workspace that only has changes, without `--change` → exit 4, naming the flag.

**You get.** The accepted findings and gaps.

**Next step.** Record your call on each new gap with `/gaps --id GAP-X --disposition ...` (it does not close the gap), answer or close the ones that matter with `/resolve-gaps`, then `/maturity`.

**See also.** skill `sentinel-scrutiny`.

## `assume`

**Ask it like this.** Tell the assistant: "We will go ahead on this assumption. Record it with its owner and risk."

**What it does.** Registers assumptions the team chooses to proceed on, with an owner, a risk, an uncertainty and a cited justification. They stay visible as assumptions; they never become confirmed evidence.

**Type.** Mutating.

**Use it when.** A gap cannot be answered yet and the team accepts the risk explicitly.

**Syntax.**

```text
/assume ALTA_PROV --source assumptions.json
python -m sentinel /assume ALTA_PROV --source assumptions.json
/assume ALTA_PROV --change CHG-001 --source assumptions.json
/assume ALTA_PROV --change CHG-001 --id ASM-HISTORIAL --validate --reason "Design confirmed it in the review"
/assume ALTA_PROV --change CHG-001 --id ASM-HISTORIAL --invalidate --reason "Design does not accept it"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a JSON file | required, except with `--change --id` | `assumptions[]`: `id` (`ASM-*`), `lens`, `statement`, human `owner`, `risk` and `uncertainty` (`low`, `med`, `high`), verbatim `justification`, optional `closes_gap` and `risk_category` (`value`, `usability`, `viability`, `feasibility`). Written with the `sentinel-assume` skill. |
| `--change` | `CHG-NNN` | none | The assumption belongs to a change: `closes_gap` is required and must be an open question of that change, `justification` a verbatim quote of a source of the change, and `validate_with` (optional) says who validates it. The question closes as `assumed` and is counted apart. The register is `4_changes/CHG-nnn/2_work/assumptions.md`; the project's is not touched. |
| `--id` | `ASM-...` | none | With `--change` and `--validate` or `--invalidate`: the assumption of that change to resolve. |
| `--validate` / `--invalidate` | flag | off | Validating keeps the closure as an answer; invalidating opens the question again. One of them, with `--id`, `--change` and `--reason`. |
| `--reason` | text | none | The BA's reason, in their words. Required with `--validate` and `--invalidate`. |

**Reads.** The JSON and the workspace evidence.

**Writes.** `2_work/assumptions.md`, a copy under `.sentinel/cache/assumptions`, `knowledge_state.*` with `ASSUMED` units, a graph node.

**Refuses when.** Before `/ingest` → exit 4. Payload refused, or `--source` file not found → exit 3. `/assume` with neither `--source` nor `--change` → exit 3. A `closes_gap` that is already `CLOSED` is refused in the project too (exit 3: `ASM-...: closes_gap GAP-USERS is already CLOSED; an assumption cannot close it again.`). Its `next step` offers two ways out: leave the assumption without `closes_gap`, or reopen the gap through `/resolve-gaps PROJECT_ID --source ANSWERS` with a `### GAP-USERS` section that has `Closure reason: reopened_false_premise` (it works for any gap, checklist or agent-raised). In a change: a `closes_gap` that does not exist or is already closed rejects the whole file; `--validate` or `--invalidate` without `--reason`, or on an assumption that is not `ASSUMED` or not of that change → exit 3.

**You get.** The registered assumptions. `risk=high` with `uncertainty=high` is flagged "test before advancing" (non-blocking).

An assumption never unblocks a blocking gap, even with `closes_gap`: `/maturity` stays `BLOCKED` and `/next` says so. To move on without the client, confirm the answer yourself with `/resolve-gaps` (`Decision status: confirmed`, `Owner / source`: your name and role); the assumption is then marked `VALIDATED`.

**In a change.** An assumption is not a decision: it does not preload later questions and the decisions view lists it apart, as "to validate". `/status --change` counts the open ones (`assumptions`) and the verdict warns about them without blocking; `/brief --change` and `/export --artifact brief --change` list them. The same assumption can be recorded from an answer file with `Estado de decisión: supuesto` and `Valida:` (see `/resolve-gaps`).

**Next step.** `/maturity`. Answer the assumption later through `/resolve-gaps` or `/sync` to validate or invalidate it.

**See also.** skill `sentinel-assume`.

## `resolve-gaps`

**Ask it like this.** Tell the assistant: "The client answered the questions. Apply the answers."

**What it does.** Reads an answered gap file (`### GAP-ID` blocks with answer, owner or source, evidence or reference, decision status and an optional closure reason) and closes, partially closes or reopens gaps by fixed rules. An answered copy of the interview export already has this shape.

**Type.** Mutating.

**Use it when.** The client or a domain owner has answered gaps.

**Syntax.**

```text
/resolve-gaps ALTA_PROV --source ../compras/client-gap-response.md
python -m sentinel /resolve-gaps ALTA_PROV --source ../compras/client-gap-response.md
/resolve-gaps ALTA_PROV --source ../compras/change-answers.md --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a Markdown file | required | The answered gaps. Field labels in the project language are accepted. |
| `--change` | `CHG-nnn` | none | Apply the answers to that change's gaps (the findings come back in the language of the change). Details below. |

**`--change` in detail.**

- When `GAP-SCOPE` closes with a valid `Borde:` or `Border:` block (one line per surface: zone, type and name separated by bars; the zone and type words are accepted in Spanish or English), the border is confirmed and the lens round opens, scoped by the surface types; one bad line rejects the file and nothing is written.
- In a change, `Closure reason: by_baseline` (`Motivo de cierre`) closes a gap only when the answer is confirmed and `Evidence or reference` holds a backticked `1_sources` path followed by a quote of 20 or more characters that appears literally in that file; a change note never counts.
- Otherwise the gap stays `ANSWERED` with a finding.
- In a change, an answer phrased as EARS ("the system shall", "el sistema debe") also carries `- Delta: ADDED | MODIFIED | REMOVED | UNCHANGED` (`GAP-SCOPE` is exempt; plain prose needs none): without a valid Delta it does not close and stays `ANSWERED` with a proposal (`delta_findings`).
- Closed EARS answers become `REQ-EARS-nnn` rows in `4_changes/CHG-nnn/3_deliverables/brief/requirements.md`; answering a gap again updates the Delta of a row in place (`delta_updated`) and moves rows whose wording is gone to a `Superseded requirements` table (`superseded_rows`), whose ids are never reused.
- When the workspace already has stories in `3_deliverables/backlog`, a confirmed `MODIFIED` or `REMOVED` answer also carries `- Afecta: US-001, US-007` or `- Afecta: ninguna` (`Affects` / `none`): without it, or naming a story that does not exist, it does not close and stays `ANSWERED` with `affects_findings` and candidate stories.
- It is ignored on `ADDED` and `UNCHANGED`, and optional in a workspace with no stories.
- Every confirmed EARS answer of a change except `GAP-SCOPE` also carries `- Superficie: <border name>[; <name>]` (`Surface` in English files), naming the surfaces of the confirmed border it touches; a missing line or a name outside the border keeps the answer `ANSWERED` with `surface_findings` and candidate surfaces.
- The surfaces travel into the requirement rows, the units and the stories.
- A border line may add a fourth field, a short alias: `zone | type | name | alias` (up to 40 characters, no `;` or `|`, no accents, unique in the border).
- `Superficie` accepts the name or the alias and always stores the canonical name; an alias that repeats a name or another alias rejects the file.

A gap closes when the answer is substantive and the decision status is confirmed or not applicable. A substantive answer marked pending becomes `ANSWERED` (awaiting confirmation, still blocking when severe); a vague answer or one with no recognizable status becomes `PARTIALLY_CLOSED`. The answer may be one line or indented bullets under `- Answer:`. A confirmed answer without `Evidence or reference` still closes, and the stored report lists it under `## Findings` ("closed without a citation"); an answer under an id that is not in `gaps.md` is not applied and is reported in `unknown_gap_ids`. A confirmed answer that holds two or more EARS sentences ("When ..., the system shall ...") gives one `REQ-EARS-*` row per sentence; a sentence that is not EARS stays with the EARS sentence before it. A gap answered in two `### GAP-...` sections of one file gets both answers, merged, and a finding ("answered in 2 sections; the answers were merged into one."); when the sections give different decision statuses, the gap does not close and the finding says so. Closure reasons, example-data rules and EARS normalization are explained in [From request to brief](04-from-request-to-brief.md).

**Closure reasons and evidence.** `Closure reason:` (`Motivo de cierre:`) is optional; without it a confirmed answer closes as `answered`, and `not applicable` closes as `by_removal` (a non-goal). The other reasons: `by_absence`, `by_transfer`, `accepted_debt`, `risk_accepted`, `split`, `reframed`, `dissolved`, `narrowed`, `by_decision` (cite a `DEC-*` id in the evidence), `already_closed_elsewhere`, `resolved_by_inference` (cite an `ASM-*` id), `reopened_false_premise` (reopens a closed gap and keeps the earlier closure on record), and, only with `--change`, `by_baseline`.

| The answer | Outcome |
|---|---|
| Confirmed, but `Evidence or reference` names an example, sample data or the current practice | `ANSWERED` (*example-source*) |
| Confirmed, with TBD, TBC or "to be defined" in the text | `PARTIALLY_CLOSED` (*confirmed-tbd*) |
| `resolved_by_inference` | `PARTIALLY_CLOSED` until ratified; without an `ASM-*` id, also a finding |
| `by_baseline` without `--change` | `ANSWERED` (*by_baseline only applies within a change (--change)*) |
| `by_decision` without a `DEC-*` id in the evidence | `PARTIALLY_CLOSED` (*closure reason not valid*); the report lists *closure 'by_decision' must cite a DEC-\* id.* |
| A reason not in the list | `PARTIALLY_CLOSED` (*closure reason not valid*); the report lists *unknown closure reason ...; use one of ...* |
| Drafted by an agent (`Drafted by:`), no named person in `Owner / source` | `ANSWERED` until `Owner / source:` names who decides; the report lists a finding |
| `reopened_false_premise`, any decision status | `OPEN` again, listed under `open` |

Read `closure_findings` after each run: an answer with an invalid closure reason or an unsigned agent draft does not close its question, and the rest of the file still applies. Fix the answer and run again. To undo a closure that was valid but built on a false premise, reopen the gap with `reopened_false_premise`.

**Option and who drafted.** When the question offers lettered options `(A) ... (B) ...`, the answer names the one chosen in its own field: `- Opción: B` (`Option: B` in English files; the field wins over anything in the answer text). A confirmed answer that names two or more options in its text and has no `Opción` field does not close: it stays `ANSWERED` with a finding asking for the field. An `Opción` that is not one of the question's letters is refused with the same finding; on a question with no options the field is ignored, with a finding. `- Redactado por: <who wrote the text>` (`Drafted by`) records who drafted the answer when it is not who decides: the person in `Owner / source` decides, and an agent or inference token in that field is not a decision. When `Redactado por:` is present and the confirmed answer has no named person in `Owner / source`, it does not close: it stays `ANSWERED` and the report lists a finding, until `Owner / source:` names who decides; without `Redactado por:` nothing changes. A field that sits under the decision status (a `Borde:` block that landed there, say) is named in the finding instead of being lost. An `Opción` that names several letters (`A y B`) is refused like several markers in the text. A file that declares itself not validated names the line and the word that made it so, and its confirmed answers stay `ANSWERED`.

**Already decided.** With `--change`, a question that an earlier decision of the same change already answers is born `PRE_DECIDED` and does not block. Answering it here closes it; if the answer differs from the earlier decision, the result lists it under `prior_overridden`, except when the earlier decision has EARS rules in force and your answer is not exactly those statements (fewer, the same count, more, or prose): then a `GAP-COV-*` question (replace or complement) opens first and the result lists it under `coverage_questions`. The same question opens when the earlier decision is the project's or an earlier change's (change on change, any question). A `Delta: MODIFIED` row of a question with no earlier rules is matched by text against the project's rules in force: one match opens that question; none or several are listed under `modified_unlinked` (only when there is one). `pre_decided` lists the questions still waiting for a confirmation. `/gaps --accept-prior` confirms one with the earlier decision. A question is born `PRE_DECIDED` only when the earlier decision covers it (the same quoted statement, or the same rule, criterion or story of the request, and nothing else); a decision closed as not applicable, by absence or by removal does not count; a `critical` question stays open and blocking with the earlier answer only prefilled. A section left untouched when you send the file to `/resolve-gaps` stays `PRE_DECIDED` (it does not block) and the result tells you to confirm it with `Estado de decisión: confirmado` or `--accept-prior`. If the earlier decision is reopened, the result lists `prior_reopened` and those questions go back to `OPEN`; if it is answered differently, `prior_changed` lists the questions refreshed with the new answer and marked "the earlier decision changed". The lookup runs when a question is registered: one registered before its earlier decision closed is not re-evaluated, so close the divergences before registering the contradictions.

**Reads.** The response file and `2_work/gaps.md`.

An answer under `### GAP-FEEDBACK-nnn` is not applied here: the finding says `this is an implementation-feedback question: answer it with /implementation-feedback PROJECT_ID --source FILE.` In a Spanish workspace the unknown-id finding is Spanish too.

**Writes.** `2_work/gaps.md`; the answers file as a source in `1_sources/answers/` (with `--change`, `4_changes/CHG-nnn/1_sources/answers/`): a file already there is registered in place, a file from outside the workspace is copied there once (secrets redacted, as in `/ingest`), and a file you answered inside `2_work/` (the gaps list or the interview script) becomes a dated snapshot `1_sources/answers/<YYYY-MM-DD>-<name>.md`, which is the registered source (a file under `2_work/` is never itself a source). The `<name>_gap_resolution_report.md` goes to `2_work/answer_reports/`. Also `2_work/gap_resolution_log.md`, `knowledge_state.*`, `development_readiness.json`, seeds and decisions, EARS rows in `3_deliverables/brief/requirements.md`. In a v2 project it recompiles the brief.

When the answers change what the project knows (a knowledge unit moves) or change the recompiled brief, the PRD, specs and backlog that already exist are marked stale; the recompiled brief itself is fresh. `/backlog` then refuses with "Run /specs, then /backlog." A file whose answers move no gap (every id unknown, or every answer left its gap where it was) marks nothing stale.

**Refuses when.** Before `/ingest` → exit 4.

**You get.** The gap ids `closed`, `answered`, `partially_closed` and `open` (a gap reopened with the closure `reopened_false_premise` is listed under `open`), `gap_counts`, `knowledge_metabolism` (the validated assumptions are in it), `closure_findings`, `unknown_gap_ids`, `coverage_questions` (the `GAP-COV-*` question opened this run, when a new answer revises rules already in force (fewer, the same count or more, before or after the first backlog; a word-for-word repeat asks nothing): medium, not blocking, `/next` names it as `coverage_question`; also the questions "one rule or two?" opened when an answered rule looks like an extraction row (`EXT:BR-nn`), high and blocking, answered with `Option: A`, `B` or `C`, and `rules_already_decided` for a rule word for word an extraction row, not written twice), `coverage` (the answers to such a question applied this run: `option`, `replaced`, `kept`, and `retired` when you answered A to a question a later answer refreshed before you chose; B keeps those rules), `event_id` (the `EVT-nnn` log entry of the round; with `--change`, `change_id` is the change and `event_id` the `EVT-nnn` record of these answers) and, for v2, `brief_v2` with `rewritten_places`. Four keys describe the file itself: `options` (the option chosen for each gap that closed with one), `owners` (for each gap, `decided_by` and `drafted_by`), `unvalidated_trigger` (the line, text and word that made the file count as not validated, or empty) and `rerun_of` (the earlier resolution when the same answers file is run again, so the run is not read as a possible new version). With `--change`, `next_step` and `skill` name the next command and the skill that explains its format.

**Next step.** `/maturity`. With `--change`, follow `next_step`.

**See also.** skill `sentinel-gap-response`.

## `stakeholders`

**Ask it like this.** Tell the assistant: "This person owns the purchasing questions. Add them."

**What it does.** Lists or adds owners in the stakeholder registry. With owners registered, the interview export groups open gaps by owner.

**Type.** Mutating (listing re-renders the registry too).

**Use it when.** You know who answers for which domain and want questions routed to them.

**Syntax.**

```text
/stakeholders ALTA_PROV
/stakeholders ALTA_PROV --add --name "Dana Ops" --domain business --topic "SLA" --profile business
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--add` | flag | off | Add an owner. Without it, the command lists the registry. |
| `--id` | `STK-NNN` | assigned | The owner's id. Assigned automatically when left out. |
| `--name` | text | none | The owner's name. Required with `--add`. |
| `--domain` | a lens: `business`, `product`, `quality`, `technical`, `compliance`, `delivery`, `design` | none | The lens the owner answers for; gaps of that lens are routed to them. `technology`, `frontend` and `backend` are accepted and stored as `technical`. Case does not matter. Required with `--add`. |
| `--topic` | text | empty | A narrower topic. |
| `--profile` | `business`, `technical` | none | Respondent profile; another value is dropped. |
| `--notes` | text | empty | Free notes. |

**Reads.** The registry.

**Writes.** `2_work/stakeholders.md`.

**Refuses when.** `--add` without `--name` or `--domain`, a `--domain` that is not a lens (the message lists the valid ones), a duplicate `--id`, or an owner field (`--id`, `--name`, `--domain`, `--topic`, `--profile`, `--notes`) without `--add` → exit 3.

**You get.** The registry rows.

**Next step.** `/export PROJECT_ID --artifact gaps --format interview`.

**See also.** skill `sentinel-discovery`.

## `sources`

**Ask it like this.** Tell the assistant: "The new contract replaces the old one. Which source governs?"

**What it does.** Lists and governs the source registry: every input gets one `F-NN` row with its kind, who delivered it, its hash and what it may impact. Here you confirm which version governs, retire or expire a source, set its authority, give an unsorted or misfiled source its kind, close impact cells, settle precedence between two sources and write the closing report. Cross-reads (`2_work/crosses/`) and the harvest (`2_work/harvest/`) keep their rows but are listed apart, as "Sentinel readings", never next to client evidence; the analyses agents submit to `/annotate`, `/challenge`, `/scrutinize`, `/extract`, `/compose` and `/refine-backlog` never get a row. The same file in the project's folders and in a change folder is two rows, one per scope; a workspace that already had one row for both keeps it.

**Type.** Mutating.

**Use it when.** `/status` warns about open rows, unconfirmed versions or pending impact cells, or two sources contradict each other.

**Syntax.**

```text
/sources ALTA_PROV
/sources ALTA_PROV --id F-03 --from "Client PM"
/sources ALTA_PROV --id F-03 --superseded-by F-07
/sources ALTA_PROV --id F-03 --retire --reason "withdrawn by the client" --replacement F-07
/sources ALTA_PROV --id F-03 --expire 2026-12-31 --topic pricing
/sources ALTA_PROV --id F-07 --current
/sources ALTA_PROV --id F-07 --close --reason "cross finished"
/sources ALTA_PROV --id F-07 --authority minutes
/sources ALTA_PROV --id F-07 --cell brief/business --mark updated
/sources ALTA_PROV --id F-07 --cell specs/contracts --mark reviewed --reason "no change"
/sources ALTA_PROV --precedence scope --between F-03,F-07
/sources ALTA_PROV --report
/sources ALTA_PROV --load ../compras/sad-compras.md --role linea_de_base --change CHG-001
/sources ALTA_PROV --load ../compras/api-contract.md --kind technology
/sources ALTA_PROV --id F-05 --kind meetings
/sources ALTA_PROV --id F-04 --role diseno_nuevo
/sources ALTA_PROV --link L-01
/sources ALTA_PROV --link L-02 --change CHG-001 --role baseline
/sources ALTA_PROV --change CHG-001 --no-baseline --reason "the system is new, nothing is built yet"
/sources ALTA_PROV --change CHG-001 --keep-single --reason "the release ships together"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--id` | `F-NN` | none | The row to change. Required for every row change. |
| `--from` | text | none | Who delivered the source. |
| `--superseded-by` | `F-NN` | none | This row is corrected by another (cycles are refused). |
| `--retire` | flag | off | The source is dead. Needs `--reason`. Its memory rows are marked `retired` (see below). |
| `--replacement` | `F-NN` | none | With `--retire`: the row that replaces it (must exist). |
| `--expire` | `YYYY-MM-DD` | none | The source stops governing from this date. |
| `--topic` | text | none | With `--expire`: only for this topic. |
| `--current` | flag | off | Confirm a candidate version as the governing one, or bring a retired source back. |
| `--close` | flag | off | Close a row left open by a cross that never finished. |
| `--reason` | text | none | Why (retire, close, `--mark reviewed`). |
| `--authority` | an authority from `sentinel/templates/source_routing.json` (`client_document`, `minutes`, `prototype`, `example`...) | from the bucket | What kind of source it is when sources clash. |
| `--cell` | `DOCUMENT/SECTION` | none | An impact cell of the row. Goes with `--mark`. |
| `--mark` | `updated`, `reviewed`, `pending` | none | Close or reopen the cell. `reviewed` needs `--reason`. |
| `--precedence` | a scope: `business`, `scope`, `stack_to_be`, `behavior`, `api`, `compliance`, `legacy`, `design`, `rule` | none | Ask which row governs in this scope. Goes with `--between`. |
| `--between` | `F-NN,F-NN` | none | The rows to compare. |
| `--report` | flag | off | Write the closing report. Takes no other option. |
| `--load` | path | none | Register a document with the role it plays (`--role`), or with only its kind (`--kind`, no change role: the same as `/sync --source PATH --kind KIND`). Takes only `--role`, `--change`, `--kind` and, by role, `--derived-from` or `--reliability`. A file already inside `1_sources/` (of the project or a change) is registered in place, whatever its folder; a file from outside the workspace is copied once into the folder of `--kind`, or else of the role's default kind: `pedido` → `4_changes/CHG-nnn/1_sources/request/`, `diseno_nuevo` → `4_changes/CHG-nnn/1_sources/design/`, `linea_de_base` → `1_sources/technology/`, `plan_previo` → `1_sources/product/` (the last two are the project's, shared by its changes). The same content reuses its `F-NN` within its scope, read from where the file is registered: a file under `4_changes/CHG-nnn/` belongs to that change, any other to the project (since 0.58.0; a row an earlier version shared between the project and a change keeps serving both). The harvest and Sentinel's own outputs are refused. |
| `--role` | `request`, `baseline`, `prior_plan`, `new_design` (Spanish `pedido`, `linea_de_base`, `plan_previo`, `diseno_nuevo` also accepted; the stored key is the Spanish one) | none | What the document is: the request, the system as it stands (SAD, survey of what is built), the plan of an earlier release, or the design of what is new. Goes with `--load PATH` or `--id F-NN` (to correct a role). A role is not a folder: it is stored on the row, for one change. The harvest has no role. |
| `--link` | `L-NN` | none | Give the project its own `F-NN` row for a document of the client library (`/library`), pinned by hash. See "Linking a library document" below. Takes only `--change` and `--role`. |
| `--derived-from` | `F-NN` | none | With `--load` and `--role new_design` (and `--change`). Details below. |
| `--reliability` | `documental`, `codigo`, `mixta` | `codigo` | With `--load` and `--role baseline`: how complete the baseline is. `codigo` is complete (the default). `documental` (only documents, nobody read the code) and `mixta` are partial: a NOT FOUND reads "not found in a partial baseline: confirm" and is asked once, as a new-surface candidate. Loading the same file again with the flag marks it afterwards. |
| `--change` | `CHG-NNN` | none | With `--load`: the change the document belongs to (required for `pedido`). With `--no-baseline`: the change that waives its baseline. |
| `--keep-single` | flag | off | The BA decides to keep the request as one change despite the escalation warning. Needs `--change` and `--reason`; takes no other option. The warning stops repeating for the size it had; if the same trigger grows or a new one appears it warns again. It does not combine with `--no-baseline`. Its threshold follows the size of the request. |
| `--no-baseline` | flag | off | The change has no baseline to load (a system with nothing built). Needs `--change` and `--reason`; takes no other option. |
| `--kind` | `request`, `answers`, `meetings`, `conversations`, `design`, `technology`, `regulations`, `product`, `quality` | none | With `--load PATH`: the folder an outside file is copied to (default: the role's kind). With `--id F-NN`: moves the row's file into that kind folder (of the same change, when it sits in one), sets the row's kind and keeps the old path as an alias, so every citation of the old path still resolves. Use it for a file at the root of `1_sources/` (kind `unsorted`) or one dropped in the wrong folder. The authority follows the new kind unless you set it yourself with `--authority`. |

**Linking a library document.** `--link L-NN` opens the project's own `F-NN` row for a current document of its client's library: the row has the library row's kind, its path is the library file (the file stays in `workspaces/<CLIENT>/library/1_sources/<kind>/`, nothing is copied into the project), its hash is the library hash, and `link` holds `client_id`, `library_id`, `path` and `sha256`; its event is `via: link`. The project cites, crosses and indexes it like its own source (memory chunks carry `linked: true` and `client_id`); a citation of the library path names the linked row. Linking the same `L-NN` again returns the same row; a superseded `L-NN` is refused (exit 3) naming the current one. `--change CHG-NNN` records the row in that change's sources and `--role` gives it the role it plays there, as `--load` does. Evidence is fail-closed: a library file the project did not link is out of scope, like an unregistered file, and so is one linked by another project; a linked file whose bytes no longer match the pinned `sha256` (a hand edit) is a candidate new version, shown in `/status` and `/health`, and is not read as evidence until the BA restores it or registers it with `/library CLIENT --version L-NN PATH`. A bare `/sync` reads the project's own `1_sources/` and the files of its current linked rows, never an unlinked library file. `/export` copies the linked files (the redacted library file, never an unredacted original) to `<export folder>/linked/<kind>/` with a `linked/LINKED.md` index (F-NN, L-NN, sha256, library path).

**`--derived-from` in detail.**

- the file is a readable render or transcript of a prototype that has no visible text (Figma, images, a JavaScript app), and `F-NN` is the prototype it comes from: a current `diseno_nuevo` row of the same change, not the row itself.
- Citations verify word for word against the derived file, `crosses.md` and the brief of the change show `(derived from F-NN)`, and the origin is never replaced.
- The derived row is not a new version of the origin.

Pass one validity change at a time. The newest source never wins by default: an unsettled precedence answers `unresolved`.

**Confirming a version in a change.** In chat: "the new request replaces the old one". `--superseded-by` (or `--current` on a candidate) on a row of a change also runs the touched set of that change: the claims of the cross-reads whose quote stays literal are carried with their questions and answers, what to read again is marked and `4_changes/CHG-NNN/2_work/sync_report.md` is written. The result adds `sync` (`change_id`, `report_path`, `commands`). `/next --change` names a version nobody confirmed once, with the command; `/status --change` carries it once in the verdict warnings and in its next step, not again in its own `warnings`. It is a warning, not a blocker.

**Roles in a change.** Only a current source registered as `linea_de_base` can close a question `by_baseline`; a file in `1_sources/` that nobody registered with that role, the harvest, a `plan_previo`, a `diseno_nuevo` or a replaced source is rejected, and the message says which and how to register it. Loading a document with a different role than the one it already has is refused: correct the role with `--id F-NN --role ROLE` (the request citations of every change are checked again right away). Reloading a document whose row is retired, superseded or expired registers it but the message says it is not current and names its replacement. A change whose baseline file sits in `1_sources/` but was never registered with its role shows the `baseline` step: register that file in place with `--load <that path> --role linea_de_base --change CHG-NNN`, or waive it with `--no-baseline --reason`. If the request cites a document by name or sha and another version of it is loaded (or the sha, raw or line-ending-aware, does not match; the same name in another format or spacing with the same version marks counts as the same document), a blocking `GAP-VER-xxxxxx` opens in the change, one per citation. A cited document that was never loaded is only a warning in `/status --change`. `/status --change` lists the `sources` by role and `/next --change` has a `baseline` step between the scope and the lenses.

`--retire` marks the memory rows of the source's files `retired`, and `--superseded-by` marks them `superseded`: the file's path, its old paths (aliases) and any other path with the same content. Nothing is removed (since 0.53.0): `/retrieve` and context packs stop returning them by default, `--include-history` and `--as-of` still reach them, and `/reindex` keeps the mark. The files stay on disk, and so do their graph nodes and Sentinel's own reports about the source (the impact report, for example). `--current` or `--expire` makes the rows current again at once, with no `/reindex`.

**Reads.** `.sentinel/state/source_manifest.json`.

**Writes.** The registry rows in `.sentinel/state/source_manifest.json`, `2_work/sources/source_log.md`, and with `--report` `2_work/sources/closing_report.md` (it never deletes a file). With `--id F-NN --kind KIND` it moves the row's file into `1_sources/KIND/` (one of the few writes Sentinel makes inside `1_sources/`) and keeps the old path on the row as an alias. With `--retire`, `--superseded-by`, `--current` or `--expire`, also the status of the rows in `.sentinel/cache/memory`.

**Refuses when.**

- A row change without `--id` → exit 3.
- `--precedence` without `--between`, or the reverse, or `--precedence --between` with another option → exit 3.
- `--report` with another option → exit 3.
- `--cell` without `--mark`, or an invalid value (unknown row, cycle, missing reason) → exit 3.
- `--derived-from` without `--load`, with a role other than `diseno_nuevo`, or with an origin that is not a current `diseno_nuevo` row of the same change (or is the row itself); `--reliability` with a role other than `linea_de_base` or a value other than `documental`, `codigo` or `mixta` → exit 3, nothing is registered.
- `--load` with neither `--role` nor `--kind`, with another option besides `--role`, `--change`, `--kind`, `--derived-from` and `--reliability`, or with a role that is not one of the four; `--load --change` without `--role` → exit 3. A `--kind` that is not one of the nine kinds → exit 3, and the message lists them; `--role pedido` without `--change`; `--no-baseline` or `--keep-single` without `--change` or `--reason`, or with another option → exit 3.
- `--load` of a file that is the harvest (or has the same content as a harvest draft), a Sentinel output or not UTF-8 text, or whose content already has another declared role → exit 3, the message says why; nothing is registered.
- `--id F-NN --role ROLE` on a row the harvest registered → exit 3: the harvest is Sentinel's reading and has no role.

**You get.** The rows, the precedence answer or the report path. With `--retire`, `memory_removed` lists the memory ids marked `retired` (the file's own entry and the change record, `EVT-nnn`, when it came in with `/sync`); they stay in the index, and the key keeps its old name. It is empty when the source had nothing indexed. A retired source is not asked for again: `/health` does not report its files as not indexed, so `/reindex` is not needed after a retire, nor after `--current`. With `--load` or `--id F-NN --role`, `version_gaps` lists the `GAP-VER-*` it opened.

**Next step.** `/status PROJECT_ID` to see the `sources` gate clear.

**See also.** [Traceability and memory](17-traceability-and-memory.md) · skill `sentinel-sync`.

## `context-request`

**Ask it like this.** Tell the assistant: "Ask the technology team for their input."

**What it does.** Writes a request for deeper context to a domain team (technology, design, quality, frontend, backend), as a `CTX-NNN` item with a lifecycle: `active`, `answered`, `closed` or `obsolete`.

**Type.** Mutating.

**Use it when.** Gaps need a domain owner's answer, or to move an existing request along.

**Syntax.**

```text
/context-request ALTA_PROV --domain technology
/context-request ALTA_PROV --id CTX-001 --status closed --reason "domain owner confirmed the SLA"
/context-request ALTA_PROV --id CTX-001 --status active
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--domain` | `technology`, `design`, `quality`, `frontend`, `backend` | none | Write (or regenerate) the request for this domain. |
| `--id` | `CTX-NNN` | none | The request to move. Goes with `--status`, without `--domain`. |
| `--status` | `active`, `answered`, `closed`, `obsolete` | none | The new state. |
| `--reason` | text | empty | Why. Required for `closed` and `obsolete`, which are final. |

`/sync` marks an active request `answered` when the synced file's text cites its id (the `--note` is not read for it). An `active` request moves only to `answered` or `obsolete`, so mark it `answered` before closing it. An answered request can go back to `active`. `closed` and `obsolete` are final: running `--domain` again for that domain leaves the request as it is and reports it under `skipped` (to ask again, use another domain or a new source). Running `--domain` for an `answered` request rewrites it and moves it back to `active` (recorded as `context-request (regenerated)`); retire it with `--status obsolete --reason TEXT` if that was not meant.

**Reads.** Open gaps and the domain context.

**Writes.** With `--domain`: `2_work/context_requests/<domain>_context_request.md` only. With `--id --status`: `.sentinel/state/context_requests/ctx_lifecycle.json`.

**Refuses when.**

- No options, or `--id` without `--status`, or `--id` with `--domain` → exit 3.
- An unknown request, an illegal transition, or `closed`/`obsolete` without `--reason` → exit 3. An illegal transition lists the states the request can move to from where it is, as `next step:` commands.

**You get.** The request path, or the transition recorded.

**Next step.** Send the request; bring the answer in with `/sync --source`.

**See also.** [From request to brief](04-from-request-to-brief.md) · skill `sentinel-domain-request`.

## `knowledge`

**Ask it like this.** Tell the assistant: "Does the project already say who approves a supplier registration?"

**What it does.** Reads the pieces ledger, the typed and cited facts the governed artifacts state (decisions, glossary terms, harvest entries, prototype screens, extracted rules, answered gaps), and answers from it. `--search` also says whether there is evidence at all: `none` means the knowledge base holds nothing on the question, so the right move is a gap or `[PENDING INPUT]`, not an answer. It never builds the ledger: `/reindex` and the mutating commands refresh it.

**Type.** Read-only.

**Use it when.** Before asking the client something the project may already have answered, or to see what changed about a fact and when.

**Syntax.**

```text
/knowledge ALTA_PROV --list --kind decision
/knowledge ALTA_PROV --show decision:GAP-SCOPE --expand 1
/knowledge ALTA_PROV --show term:cuit --as-of 2026-12-13T12:00:00+00:00
/knowledge ALTA_PROV --history term:cuit
/knowledge ALTA_PROV --search "who approves a high-value registration"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--list` / `--show ID` / `--history ID` / `--search QUERY` | one of them | required | The mode. They exclude each other. |
| `--kind`, `--lens`, `--status` | text (repeatable) | none; status `current` and `contradicted` | Filter the pieces. |
| `--change` | `CHG-NNN` | none | Only the pieces of this change. |
| `--source` | `F-NN` | none | Only the pieces citing this source. |
| `--entity` | text | none | Only the pieces about this entity. |
| `--as-of` | UTC ISO-8601 time | none | The knowledge base as it stood then. |
| `--include-history` | flag | off | Add the superseded versions. |
| `--format` | `concise`, `detailed` | `concise` | `detailed` adds narrative, attributes, citations and links. |
| `--limit` | integer | `10` | Maximum pieces (`0` lists all). |
| `--expand` | `0` to `2` | `0` | `--show`: neighbour hops. |

**You get.** `--list`: `total` and `pieces` (`piece_id`, `kind`, `lens`, `status`, `certainty`, `title`, `snippet`). `--show`: `piece` and `neighbors`. `--history`: `versions`, oldest first. `--search`: `evidence` (`none`, `weak`, `present`), `coverage` and `hits` with `why_retrieved`. A project whose ledger was never built answers `pieces: []` and `next_step: /reindex PROJECT_ID`, exit 0.

**Errors.** An unknown piece id exits 3 (`unknown piece 'X' in project ALTA_PROV`, next step `/knowledge ALTA_PROV --list`). No mode, or two modes → exit 2.

**Next step.** `/reindex` when the ledger is missing; otherwise cite the piece's `F-NN:line` or register the gap.

## `retrieve`

**Ask it like this.** Tell the assistant: "Find everything we know about supplier tax ids."

**What it does.** Returns focused excerpts from the local memory index for a question, so an agent reads what matters instead of whole artifacts. With `--timeline`, returns what changed and when. Knowledge-base pieces (rows of type `kb_<kind>`) are returned only for `--workflow specs`, `backlog` or `implementation`, or when `--artifact-type kb_<kind>` or `--trace-id` asks for them; to query the pieces themselves, use [`knowledge`](#knowledge).

**Type.** Read-only. `--write-pack` also writes a context pack.

**Use it when.** Before a task that needs project context, or to see recent changes.

**Syntax.**

```text
/retrieve ALTA_PROV --query "scope and success criteria" --workflow maturity
/retrieve ALTA_PROV --query "SLA risk" --workflow sync --artifact-type change --domain product --limit 10
/retrieve ALTA_PROV --query "SLA risk" --workflow sync --write-pack
/retrieve ALTA_PROV --timeline --artifact-type change --limit 10
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--query` | text | none | What to look for. Required unless `--timeline`. |
| `--workflow` | free text (for example `maturity`, `sync`, `specs`) | none | The task the context is for; also names the pack. Required unless `--timeline`. |
| `--limit` | integer | `5` | Maximum results. |
| `--artifact-type` | text | none | Only this artifact type. The decisions of a change are indexed as `change_decision`, `change_border`, `change_cross`, `change_cross_report` and `change_coherence` (with `--trace-id CHG-nnn` or a gap id). |
| `--domain` | text | none | Only this domain. |
| `--trace-id` | an id | none | Only chunks linked to this id. |
| `--iteration-min` | integer | `1` | Only chunks from this iteration on. |
| `--status` | `active`, `contradicted`, `superseded`, `retired` | none | Only chunks with this status. Without it, only current chunks (`active`, `contradicted`) are returned. |
| `--as-of` | ISO date or date-time | none | The chunks that were valid at that moment, whatever their status today (`valid_from` on or before it, `invalid_at` empty or after it). A bare date means the end of that day, UTC. |
| `--include-history` | flag | off | Also return superseded and retired chunks, each with its `status`. |
| `--language` | text | none | Only this language. |
| `--sensitivity` | text | none | Only this sensitivity. |
| `--section` | text | none | Only this section. |
| `--max-chars` | integer | none | Trim each excerpt. |
| `--summary-only` | flag | off | Return summaries without the full excerpt. |
| `--write-pack` | flag | off | Also write the result as a reusable context pack. |
| `--order` | `relevance`, `recency` | `relevance` | Rank by relevance, or reorder the same shortlist newest first. |
| `--timeline` | flag | off | Return the change timeline instead (honours `--limit`, `--artifact-type`, `--trace-id`, `--include-history`; ignores `--write-pack`). |
| `--kind` | `request`, `answers`, `meetings`, `conversations`, `design`, `technology`, `regulations`, `product`, `quality`, `unsorted` | none | Only chunks from sources of this kind. Another word → exit 3, listing the kinds. |
| `--change` | `CHG-NNN` | none | Only material of this change (`4_changes/CHG-NNN/`). An id that is not a change is refused, like on every other `--change` command (exit 4, next step: the known changes). |
| `--client` | client id | none | Only chunks of this client (`_own` for projects with no client). |

By default an excerpt from a retired or superseded source (`/sources --retire`, `--superseded-by`) is not returned, in results, packs or the timeline: those rows stay in memory, marked, and `--include-history` or `--as-of` reach them. Every result carries `status`, `valid_from`, `invalid_at` and `superseded_by`.

**Reads.** `.sentinel/cache/memory`, the indexed artifacts and the source rows in `.sentinel/state/source_manifest.json`.

**Writes.** Nothing, except `.sentinel/cache/packs/<workflow>.json` with `--write-pack`.

**Refuses when.** `--query` or `--workflow` missing without `--timeline` → exit 3 (`/retrieve requires --query unless --timeline is used`, or the same with `--workflow`). An `--as-of` that is not an ISO date, or an unknown `--kind` → exit 3. No workspace → exit 4.

**You get.** The results with their source path, trace ids and scores; the backend in use; with `--write-pack`, the pack `path`.

**Next step.** Use the excerpts or the pack in the task at hand.

**See also.** [Traceability and memory](17-traceability-and-memory.md) · skill `sentinel-sync`.

## `reindex`

**Ask it like this.** Tell the assistant: "Refresh the memory search after the context changed."

**What it does.** Rebuilds local memory from the traceability graph, the workspace artifacts and the sources in `1_sources/` (each source indexed in the memory domain of its kind).

**Type.** Mutating.

**Use it when.** After domain owners updated their context files, or when `/health` reports artifacts not indexed.

**Syntax.**

```text
/reindex ALTA_PROV
/reindex ALTA_PROV --full
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--full` | flag | off | Re-chunk and re-embed everything. By default unchanged artifacts are skipped (same hash, embedder and chunking version); an artifact whose rows are missing from the LanceDB table is indexed again. |

Both modes index every file, the files of retired and superseded sources included, and keep their mark (`retired`, `superseded`), so a default `/retrieve` still leaves them out. A file whose content is already indexed (the `/sync` copy of a graph node, or the same content in another folder) is indexed once. When an upgrade changes the chunking version (today `heading-table:v3`), run `/reindex PROJECT_ID --full` once per project.

**Reads.** The graph, the artifacts, the sources in `1_sources/` and the source rows in `.sentinel/state/source_manifest.json`.

**Writes.** `.sentinel/cache/memory`.

**Refuses when.** Only the common gates.

**You get.** Counts of indexed and skipped artifacts; `duplicates` lists the context-folder ids left out because their content is already indexed; `retired_skipped` lists the memory ids marked `retired`, and `retired_removed` every id marked non-current (retired or superseded). Both keep their old names; the rows stay in the index.

**Next step.** `/retrieve` for focused context.

**See also.** [Traceability and memory](17-traceability-and-memory.md).

---

# Define

## `maturity`

**Ask it like this.** Tell the assistant: "Is the request ready to move on to specs?"

**What it does.** Evaluates whether the requirement is ready for specs. Readiness is `READY_FOR_SPECS` when no blocking gap is open and requirements exist, otherwise `BLOCKED`. When ready, it also compiles the project brief. It computes the maturity metrics and the development readiness matrix. Run before `/ingest`, it records the metrics but does not move the phase: the workspace still reads as "nothing ingested", so `/specs` and `/backlog` point to `/ingest`.

**Type.** Mutating.

**Use it when.** After each round of evidence (ingest, answers, sync), and before `/specs`.

**Syntax.**

```text
/maturity ALTA_PROV
python -m sentinel /maturity ALTA_PROV
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |

**Reads.** `2_work/gaps.md`, `3_deliverables/brief/requirements.md`, the blocking severities in `sentinel.config.yaml`.

**Writes.** `2_work/requirement_maturity_report.md`, `.sentinel/state/discovery/development_readiness.json`, and `3_deliverables/brief/project-brief.md` when ready. Sets phase `maturity_evaluated` and health `CLEAN` (ready) or `DIRTY` (blocked).

**Refuses when.** The common gates, and a workspace that only holds changes: it has no project brief to measure, so it writes no report and leaves phase, health and metrics as they were, and names `/status PROJECT --change CHG-001` and `/next PROJECT --change CHG-001`. A `BLOCKED` readiness is a result, not a refusal: the command exits 0, and `/specs` and `/backlog` are the ones that refuse.

**You get.** `readiness`, `blocking_gaps`, `metrics` (gap closure, requirement quality, brief and PRD section readiness, maturation telemetry, development readiness, `maturity_score`, trend) and the brief path.

**Next step.** `BLOCKED`: answer the blocking gaps (`/resolve-gaps`, `/assume`). If `GAP-BRIEF-PROFILE` is open, confirm the settings with `/brief PROJECT_ID --profile ... --genesis ...` (`/maturity` opens that gap itself on a brief v2 project with unconfirmed settings). `READY_FOR_SPECS`: `/specs`.

**See also.** [From brief to backlog](05-from-brief-to-backlog.md) · skill `sentinel-maturity`.

## `brief`

**Ask it like this.** Tell the assistant: "Confirm the brief settings and compile the project brief."

**What it does.** Records the brief settings the BA confirms and compiles the project brief. The brief v2 decides which of its places are required, conditional or not applicable from three settings: profile, genesis and validation direction.

**Type.** Mutating.

**Use it when.** Once after the first ingest of a v2 project, to confirm profile and genesis; then whenever you want the brief refreshed.

**Syntax.**

```text
/brief ALTA_PROV --profile UI,API --genesis greenfield
/brief ALTA_PROV --profile UI,REG --genesis brownfield-extension --validation-direction built
/brief ALTA_PROV
/brief ALTA_PROV --brief-version 1
/brief ALTA_PROV --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--profile` | comma list of `UI`, `API`, `BAT`, `INT`, `MIG`, `REG`, `MT` | previous confirmation | What the solution is. `MIG` requires `--genesis brownfield-replacement` (a `MIG` + `greenfield` pair is stored as a contradiction and keeps `GAP-BRIEF-PROFILE` open). |
| `--genesis` | `greenfield`, `brownfield-integration`, `brownfield-extension`, `brownfield-replacement` (comma list when mixed) | previous confirmation | Where it starts from. With two values, the most demanding one wins and the other is noted. |
| `--validation-direction` | `to-build`, `built` | `to-build` | Whether you validate something to build or something already built. Overrides `validation_direction:` in the config. |
| `--brief-version` | `1`, `2` | the project's | Switch the project's brief compiler. |
| `--change` | `CHG-NNN` | none | Compile the brief of that change (`4_changes/CHG-nnn/3_deliverables/brief/project-brief.md` and `change_brief_report.json`) instead of the project's. Details below. |

**`--change` in detail.**

- Nine sections, every line cited; open questions show as `⏳ PENDIENTE (GAP-X)` when blocking and `⏳ PENDIENTE DOMINIO (GAP-X)` when deferred.
- It takes no other flag (exit 3 with `--profile`, `--genesis`, `--validation-direction` or `--brief-version`), writes nothing of the project's, and produces no specs or backlog.
- An unknown or closed change → exit 4 naming the open ones.
- A workspace that only has changes refuses `/brief` without it (exit 4) and names the change to use.

A flag you leave out keeps the previous confirmation. Run it with `--profile` and `--genesis` once, right after the first `/ingest`; `/next` and `/status` ask for it until then, with values proposed from the raw input. Until profile and genesis are confirmed on a v2 project, `/maturity` (and so `/specs` and `/backlog`) opens the critical gap `GAP-BRIEF-PROFILE` and reports `BLOCKED` without compiling a brief. A `/brief` without flags opens the same gap, returns a `proposal` (never applied) and writes a provisional brief in the older v1 layout until you confirm. See [what happens if you skip it](03-first-project.md#if-you-skip-the-brief-settings).

Settings that stay unconfirmed after a run that set them (a missing genesis or profile, or a contradiction such as `MIG` with `greenfield`) are still saved and the command exits 0, with a warning on standard error that names what is missing and proposes values: `sentinel warning: the brief settings are not confirmed: genesis still missing; GAP-BRIEF-PROFILE stays open. Run /brief ALTA_PROV --profile UI --genesis greenfield.`

Three checks can stop the brief phase from closing when no blocking gap is open. The command still exits 0, with `"blocked": true`, and `/next` gives *Fix what stopped the brief*: a confirmed answer the compiled brief does not carry (`self_correction`, always on); brief section readiness below `brief_gate.threshold` (default 0.5) with `brief_gate.strict: true` (stage `BRIEF_BELOW_THRESHOLD`); a requirement unit that is not implementable with `implementability_gate.strict: true`. Without `strict`, the last two only warn.

**Reads.** `3_deliverables/brief/requirements.md`, `2_work/gaps.md`, the source registry.

**Writes.** `3_deliverables/brief/project-brief.md`, `.sentinel/state/brief/brief_compile_report.json` (v2), the settings in `state.json`.

**Refuses when.**

- Before `/ingest` → exit 4. Settings passed in that run are still saved.
- An unknown profile or genesis, or no profile while setting another flag → exit 3.

**You get.** The brief path, `brief_settings` (with `proposal` while unconfirmed), `brief_section_readiness`, warnings, `brief_gate`, `implementability_gate` and `self_correction`.

**Next step.** Send the client the interview script (`/export --artifact gaps --format interview`) and process answers with `/resolve-gaps`; then `/maturity` and `/specs`. On a large brief, `/split --assess`.

**See also.** [From request to brief](04-from-request-to-brief.md) · [Artifact reference](14-what-each-step-produces.md) · skill `sentinel-project-brief`.

## `split`

**Ask it like this.** Tell the assistant: "Is this too big for one release? Propose how to split it."

**What it does.** Manages a release series for a brief v2, in five modes:

| Mode | What it does |
|---|---|
| `--assess` | Reads the brief's split and no-split signals and recommends `split`, `no_split` or `cannot_decide`. Never splits anything. |
| `--propose` | Validates a series proposal written with the `sentinel-release-split` skill and stores it. |
| `--confirm` | Validates the partition of the stored proposal; if green, confirms it, freezes the shared contracts and compiles one brief per release. |
| `--move` | Moves one unit between releases, or out to a sketch, as a governed change of the partition. |
| `--close RELEASE` | Closes a release when every story is Done and its closing check is evidenced. |

**Type.** Mutating.

**Use it when.** The brief is too large for one delivery, or a change is (the escalation notice of `/next --change` offers it). Start with `--assess`; add `--change CHG-NNN` to split one change instead of the project.

**Syntax.**

```text
/split ALTA_PROV --assess
/split ALTA_PROV --propose --source proposal.json
/split ALTA_PROV --confirm --ba "Ana" --tech "Core team"
/split ALTA_PROV --move --unit C-04 --from sketch:tracking --to r1 --reason "client asked for it in r1" --finding F-03 --ba "Ana" --tech "Core team"
/split ALTA_PROV --close r1 --evidence closing-check-r1.md --ba "Ana" --tech "Core team"
/split ALTA_PROV --assess --change CHG-001
/split ALTA_PROV --propose --source proposal.json --change CHG-001
/split ALTA_PROV --confirm --ba "Ana" --tech "Core team" --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--assess` | flag | | Mode: assess. Exactly one mode is required. |
| `--propose` | flag | | Mode: validate and store a proposal. Needs `--source`. |
| `--confirm` | flag | | Mode: confirm the partition. Needs `--ba` and `--tech`. |
| `--move` | flag | | Mode: move a unit. Needs `--unit`, `--from`, `--to`, `--reason`, `--ba`, `--tech`. |
| `--close` | a release id (`rN`) | | Mode: close this release. Needs `--evidence`, `--ba`, `--tech`. MCP: `mode="close"`, `release="rN"`. |
| `--evidence` | a file path | none | `--close`: a local file with the result of the release's closing check (fingerprinted). |
| `--source` | a JSON file | none | `--propose`: the proposal. |
| `--ba` | text | none | The BA who confirms (`--confirm`, `--move`, `--close`). |
| `--tech` | text | none | The technical team that confirms (`--confirm`, `--move`, `--close`). |
| `--change` | `CHG-NNN` | none | `--assess`, `--propose`, `--confirm`: split the change instead of the project (its brief, no project brief needed). Details below. |
| `--unit` | `C-NN`, `P-N` or a quote of the brief | none | `--move`: the unit. |
| `--from` | `rN` or `sketch:<name>` | none | `--move`: where it leaves. |
| `--to` | `rN` or `sketch:<name>` | none | `--move`: where it goes. |
| `--reason` | text | none | `--move`: why. |
| `--finding` | `F-NN`, `GAP-...`, `DEC-...` | empty | `--move`: the finding that motivated it. |
| `--criterion` | `Cn` | empty | `--move`: a cut criterion written in the proposal; needed for a round trip (A to B to A). |

**`--change` in detail.**

- Files go under the change: `4_changes/CHG-nnn/2_work/split_assessment.*`, `4_changes/CHG-nnn/2_work/series` and `4_changes/CHG-nnn/3_deliverables/releases/R<n>`.
- `--close rN` with it closes a derived sub-release once all its stories are Done and its specs and stories are current (what it delivered becomes preserved behavior in the later releases); `--move` with it moves a unit inside the change's series (the same checks as the project's; a closed release is not touched, and the derivations it makes old come back as `stale_derivations`).
- MCP: `change`.

The modes are mutually exclusive; giving none or two is exit 2.

**Reads.** The compiled brief v2 and `sentinel/templates/release_split_model.json`; the stored proposal and partition.

**Writes.**

- `--assess`: `2_work/series/split_assessment.md` and `.json`.
- `--propose`: `.sentinel/state/series/proposal.json`.
- `--confirm`: `.sentinel/state/series/partition.json`, `index.md`, one `3_deliverables/releases/R<n>/project-brief.md` per release; opens `GAP-SPLIT-CLIENT` for the client's confirmation (an operational item: it does not hold the derivation of r1 nor stop the first `--move`).
- `--move`: the partition, the recompiled series, `2_work/series/scope_changes.md` and its JSON.
- `--close`: the close in `partition.json` and `3_deliverables/releases/release-guide.md`.
- With `--change CHG-NNN`, the files of `--assess`, `--propose` and `--confirm` under the change (`4_changes/CHG-nnn/2_work`, `4_changes/CHG-nnn/2_work/series` with its `release-guide.md` in the change's language, and `4_changes/CHG-nnn/3_deliverables/releases/R<n>/project-brief.md`); the client's confirmation opens `GAP-SPLIT-CLIENT` in the gaps of the change.

**Refuses when.** Nothing is stored in either case.

- A missing prerequisite or the project's state → exit 4: `--assess` or `--propose` without a compiled brief, `--confirm` on a v1 brief, `--confirm` without a stored proposal or with a brief that changed since the proposal, `--move` without a confirmed series, `--close` on a release already closed, with no stories or with stories not Done, and `--release` on any command without a confirmed series. With `--change`, `--move` from or to a closed release is refused too.
- A refused payload or bad options → exit 3: `--assess` or `--propose` on a v1 brief (recompile it with `/brief PROJECT_ID --brief-version 2`), a refused proposal (every finding with its code), a partition that is not green, `--propose` without `--source`, missing `--ba`/`--tech`, `--move` without unit/from/to or with a round trip and no written criterion (opens `GAP-SPLIT-CRITERION`), `--close` without `--evidence`, `--close` with `--change` while a story of the release is not Done, a proposal of a change that quotes something its brief does not say (for a variation the message names the quote), an invalid release id, a `--source` file that does not exist.

**You get.** `--assess`: the recommendation, its reasons, the lit and undetermined signals. `--propose`: the `partition_preview` (`valid`, `codes` and, for each failing code, a finding with `code`, `where` and a one-sentence `reason` in the workspace language). `--confirm`: the waves, coverage and sync findings. `--move`: `releases_changed` and `stale_derivations`. `--close`: the releases it unblocks.

**Next step.** After `--confirm`: `/specs PROJECT_ID --release r1`, then `/backlog`, `/quality` and `/status` with the same `--release`. `/view PROJECT_ID --artifact release-guide` shows the series.

**See also.** [Big changes in releases](09-big-changes-in-releases.md) · skill `sentinel-release-split`.

## `prototype`

**Ask it like this.** Tell the assistant: "We have an HTML prototype. List its screens and write a manual."

**What it does.** Works with an HTML prototype registered as a source (with `/ingest` when it was the first material, or `/sync --source`), in three modes, for the project or, with `--change`, for one change:

- `--inventory`: lists every visible element per screen and the user-facing strings in its scripts, each with a stable id (`S1-E01`, `JS-01`).
- `--trace`: validates and stores the trace of one screen (element, data, contract, rule), written with the `sentinel-prototype-trace` skill.
- `--manual`: validates and merges a user manual that cites inventory elements, written with the `sentinel-prototype-manual` skill.

**Type.** Mutating.

**Use it when.** A prototype exists and you want its elements checked against the brief.

**Syntax.**

```text
/prototype ALTA_PROV --inventory
/prototype ALTA_PROV --inventory --source F-04
/prototype ALTA_PROV --trace --source trace.json
/prototype ALTA_PROV --manual --source manual.json
/prototype ALTA_PROV --inventory --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--inventory` | flag | | Mode: inventory. Exactly one mode is required. |
| `--trace` | flag | | Mode: store one screen's trace. Needs `--source`. |
| `--manual` | flag | | Mode: merge the user manual. Needs `--source`. |
| `--source` | `F-NN` (`--inventory`) or a JSON file (`--trace`, `--manual`) | none | `--inventory`: only this prototype (with `--change`, a row of that change). `--trace`/`--manual`: the payload. |
| `--change` | `CHG-NNN` | none | Works the prototype of one change: only the `diseno_nuevo` rows of that change (a render loaded with `--derived-from` counts as one), and the files go under `4_changes/CHG-nnn/2_work/prototype`. The trace anchors cite the deliverable of the change and a trace's open gap is a gap of the change. Without it the project command is unchanged. |

**Reads.** The redacted prototype copies under `1_sources`; the inventory; for `--trace`, the brief v2.

**Writes.** `.sentinel/state/prototype/inventory.json` and `inventory.md`; `.sentinel/state/prototype/trace/F-NN-SN.json` and `trace.md`; `3_deliverables/prototype/manual.md`. With `--change`, the same files under `4_changes/CHG-nnn/2_work/prototype`.

**Refuses when.** No ingested HTML prototype for `--inventory`, `--manual` or `--trace` before an inventory, or `--trace` without a compiled brief → exit 4. `--trace`/`--manual` without `--source`, a `--source` file that does not exist, or a refused payload (every finding listed) → exit 3. With `--inventory`, `--source` is a source id (`F-NN`), not a path.

**You get.** Screens and elements; the screen verdict (`supported`, `has_gaps`, `not_executed`) and questions; the screens with and without a manual.

**Next step.** `/view PROJECT_ID --artifact prototype` (or `prototype-trace`, `prototype-manual`; with `--change CHG-nnn` for a change).

**See also.** [Project scenarios](11-scenarios-project.md) · skills `sentinel-prototype-trace`, `sentinel-prototype-manual`.

## `self-review`

**Ask it like this.** Tell the assistant: "Review the brief skeptically. Is it enough to start building?"

**What it does.** A cited, skeptical review in one of three modes. It registers findings and never rewrites what it reviews.

- Default: reviews the generated PRD and specs for implicit decisions, costly reversibility and hidden assumptions; records gaps and `DEC-*` decisions.
- `--sufficiency`: a clean-context reader checks that the brief v2 alone is enough to start building; obstacles open `GAP-SUF-*` gaps.
- `--crosses`: reports where the lenses of the brief v2 disagree; crosses open `GAP-XRV-*` gaps. With `--change CHG-nnn` it does the same over the lens view of a change, before its extraction.

**Type.** Mutating.

**Use it when.** After `/specs` (default), or on a brief v2 before specs (`--sufficiency`, `--crosses`).

**Syntax.**

```text
/self-review ALTA_PROV --source self-review.json
/self-review ALTA_PROV --sufficiency --source round1.json
/self-review ALTA_PROV --crosses --source crosses.json
/self-review ALTA_PROV --crosses --change CHG-001 --source crosses.json
/self-review ALTA_PROV --crosses --change CHG-001 --skip --reason "nothing to cross in this change"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a JSON file | required, except with `--crosses --change` | The findings, written with the `sentinel-self-review` skill. In the default mode it needs a non-empty `gaps` array; `decisions` are optional and go alongside the gaps, never alone. With neither `--source` nor `--change` the command exits 3. |
| `--sufficiency` | flag | off | Sufficiency mode (`{"round": N, "obstacles": [...]}`). |
| `--crosses` | flag | off | Semantic crosses mode. Wins if both flags are given. |
| `--change` | `CHG-nnn` | none | With `--crosses`: the crosses of that change. Details below. |
| `--skip` | flag | off | With `--crosses --change`: waive the coherence of the change. Needs `--reason`. |
| `--reason` | text | none | The why of `--skip`; without it there is no waiver (exit 3). |

**`--change` in detail.**

- The runtime writes the lens view (`4_changes/CHG-nnn/2_work/coherence/view.md`: the request, the border, the decided surfaces and the harvest, placed at the places of a brief v2) and the deterministic checks (`checks.json`); the agent reads the view and reports the crosses.
- It is ready once the cross-reads and new surfaces of the change are decided.
- Without `--source` or `--skip` it only refreshes the view and reports the checks.
- Recording is all or nothing: one rejected cross rejects the whole file and writes nothing.
- `{"crosses": []}` records a reading that found nothing.
- Accepted crosses open `GAP-XRV-*` questions; one an earlier decision of the change already answers is born `PRE_DECIDED`.

**Reads.** The JSON; the PRD and specs (default) or the brief v2 (other modes).

**Writes.** Default: `2_work/self_review` (copy, `self_review_report.md`, `decision_register.md`) and `2_work/gaps.md` when gaps are accepted. `--sufficiency`: gaps and `2_work/sufficiency_log.md`. `--crosses`: gaps and `2_work/cross_review_log.md`. `--crosses --change`: `4_changes/CHG-nnn/2_work/coherence` (`view.md`, `checks.json`, `coherence.json`, `coherence.md` and the submitted copy) and the change's `gaps.md`. A change that moves after the reading makes it stale, and `/next --change` asks for it again.

**Refuses when.** Default mode before `/specs` or before `/ingest` → exit 4. `--sufficiency` or `--crosses` without a compiled brief → exit 4; `--crosses --change` before the cross-reads and new surfaces of the change are decided → exit 4. A refused payload, a missing `--source`, or `--skip` with no `--reason` → exit 3.

**You get.** The accepted gaps and decisions, or the obstacles with their reasons.

**Next step.** Record your call on the new gaps (`/gaps --disposition`), answer or close them with `/resolve-gaps`, then `/maturity` and regenerate.

**See also.** skill `sentinel-self-review`.

---

# Specify

## `specs`

**Ask it like this.** Tell the assistant: "Generate the PRD and the specs."

**What it does.** Generates the PRD for human readers and the compact specs for agents, with bounded spec units (`SPEC-U-NNN`) where confirmed evidence supports them. Unsupported details stay `[PENDING INPUT]` with their gap.

**Type.** Mutating. Takes `--release`.

**Use it when.** `/maturity` reports `READY_FOR_SPECS`.

**Syntax.**

```text
/specs ALTA_PROV
/specs ALTA_PROV --release r1
/specs ALTA_PROV --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--release` | `r<N>` or `r<N>.<M>` | none | Generate for one release of a confirmed series. |
| `--change` | `CHG-NNN` | none | Specify that change instead of the project. Details below. |

**`--change` in detail.**

- one `SPEC-U` unit per `ADDED`, `MODIFIED` or `REMOVED` row of `4_changes/CHG-nnn/3_deliverables/brief/requirements.md`, with the line citation of its element (`path:Lnn-Lmm`) and the headings in the language of the change, and a `specs.md` organized by functionality: one `FUN-nn` section per surface with eight blocks of registered data (`sin dato registrado` when there is none) and a traceability table (unit, REQ-EARS, element, citation, surface, GAP); `UNCHANGED` rows are listed as preserved behavior.
- It also writes the PRD of the change (`4_changes/CHG-nnn/3_deliverables/prd/prd.md`) from the current consolidated final export; without one the result says `prd_skipped`.
- No maturity run, and nothing of the project's is touched.
- Unit ids are stable across re-runs.
- With a confirmed series of the change, `--release rN` goes with it: it derives the units that release owns (same `SPEC-U` ids) into `4_changes/CHG-nnn/3_deliverables/releases/R<n>/specs`, and what an earlier closed release delivered reads as preserved behavior ("entregado en rM"), never as units.

**Re-runs `/maturity` first.** `/specs` evaluates maturity again before it generates anything, so the `BLOCKED` refusal reflects the gaps as they are now, not the last `/maturity` you ran. That run rewrites `2_work/requirement_maturity_report.md` and `development_readiness.json`, may recompile `3_deliverables/brief/project-brief.md` (or open `GAP-BRIEF-PROFILE` on a brief v2 with unconfirmed settings), and sets phase and health as `/maturity` does.

**Reads.** The brief, `3_deliverables/brief/requirements.md`, confirmed answers, decisions, local memory.

**Writes.** `3_deliverables/prd/prd.md`, `3_deliverables/specs/specs.md`, `3_deliverables/specs/units/SPEC-U-NNN.md`, `.sentinel/state/specs/specs_generation.json`, plus what the `/maturity` run writes. With `--release`, under `3_deliverables/releases/R<n>/specs`. With `--change CHG-nnn` (the maturity run does not apply): `4_changes/CHG-nnn/3_deliverables/specs/specs.md` (by functionality), `4_changes/CHG-nnn/3_deliverables/specs/units/SPEC-U-NNN.md` and `.sentinel/state/changes/CHG-nnn/specs/change_specs_report.json` (with the `functionalities`) and, when a current final export exists, `4_changes/CHG-nnn/3_deliverables/prd/prd.md` (the specs are stale when that final is replaced); a unit whose row was superseded is removed on the next run. With `--change --release rN`: `4_changes/CHG-nnn/3_deliverables/releases/R<n>/specs/specs.md` and `4_changes/CHG-nnn/3_deliverables/releases/R<n>/specs/units`.

**Refuses when.** Phase `initialized` → exit 4. Maturity `BLOCKED` → exit 4. `drift_gate.strict` with a stale foundation → exit 4. `specs_gate.strict` below the threshold → exit 4. With `--change`: the change has no brief (`/brief --change` first), blocking gaps are still open, or it has no `ADDED`, `MODIFIED` or `REMOVED` rows → exit 4; `--change --release rN` without a confirmed series of the change → exit 4; a unit owned by two releases or by none (the message names it and the releases), a release the series does not have, or a closed one → exit 3. A plain `/specs` in a workspace that only has changes → exit 4, naming the change.

**You get.** The paths, `prd_section_readiness`, `foundation_warnings` and `specs_gate`. `foundation_warnings` is checked after the run, so it lists only what is still stale; the specs this run rewrote are not in it.

**Next step.** `/self-review` and `/compose` if needed, then `/backlog`.

**See also.** skill `sentinel-specs`.

## `compose`

**Ask it like this.** Tell the assistant: "Polish the PRD wording, with citations."

**What it does.** Merges cited, agent-written narrative blocks into the generated PRD. Every paragraph must quote local evidence verbatim; blocks that target a pending section or narrate pending markers are refused.

**Type.** Mutating.

**Use it when.** After `/specs`, to enrich populated PRD sections with evidence-backed prose.

**Syntax.**

```text
/compose ALTA_PROV --source composition.json
python -m sentinel /compose ALTA_PROV --source composition.json
```

In chat: "compose the PRD of this change"; behind it `/compose ALTA_PROV --source composition.json --change CHG-001`.

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a JSON file | required | `blocks[]`, each with a PRD section and cited paragraphs. Written with the `sentinel-compose` skill. |
| `--change` | `CHG-NNN` | none | Composes onto `4_changes/CHG-nnn/3_deliverables/prd/prd.md` (written by `/specs --change`; before that the command refuses and names it). Blocks and report go to `4_changes/CHG-nnn/2_work/compositions`, and `/specs --change` keeps them when it regenerates the PRD. `/compose` without it does not touch the PRD of a change. `--release` is not accepted. |

**Reads.** The JSON, `3_deliverables/prd/prd.md` and the evidence in `1_sources`, `2_work`, `3_deliverables/brief`, `1_sources`.

**Writes.** `3_deliverables/prd/prd.md` (an `Agent Composition` subsection), `2_work/compositions` (copy, `accepted_blocks.json`, `composition_report.md`). A later `/specs` reapplies still-valid blocks and writes `regeneration_report.md`.

**Refuses when.** No PRD yet (before `/specs`) → exit 4. The payload is not a JSON object with a `blocks` array, or no block is accepted → exit 3; the message lists why each block was refused and only `composition_report.md` is written: the PRD, the payload archive, state and the graph are untouched.

**You get.** The accepted and refused blocks.

**Next step.** `/backlog`, or `/export --artifact prd`.

**See also.** skill `sentinel-compose`.

## `cross`

**Ask it like this.** Tell the assistant: "Cross-read the request with the new design."

**What it does.** Records the cross-reads of a change request: the request against the new design and the request against itself. The BA (or the agent, with the BA) writes a claims file; every claim carries verbatim quotes, and each quote is checked word for word against the registered sources of its role. Divergences and contradictions open blocking questions in the change; what has no support in the design, and what is only in the design, flags its element in the extraction. A cross-read can be waived with a reason, or recorded as read with nothing found, and the same command decides the new surfaces that the baseline cross-read could not find.

**Type.** Mutating. With `--change` for a change; without it on the request of the project when that request writes element ids (RN-, CA-, HU-, PD-; a section titled Acceptance criteria, or a loose "Regla 3", does not count), the project has no specs yet and its brief is v2. A project already at specs, backlog or quality keeps its step unless an inventory or a cross-read exists.

**In chat for a project.** Say "the brief has contradictions with the prototype, cross them" or "cross the request with itself". The assistant reads both sides whole and writes the claims file; underneath it runs `/cross ALTA_PROV --kind diseno --claims cruce_diseno.md` and `/cross ALTA_PROV --kind contradicciones --claims cruce_contradicciones.md`. The same rules apply (verbatim quotes of the right role, a rejected file records nothing). The records go to `.sentinel/state/crosses` and the questions they open to the `2_work/gaps.md` of the project with their exact id (`GAP-DIS-`, `GAP-SRD-`, `GAP-SED-`, `GAP-CON-`): two contradictions about one topic stay two questions. The design is the prototype loaded with `/sources --load PATH --role diseno_nuevo`; the baseline is read after `/harvest PROJECT_ID --source PATH` (waived when none is loaded). A project has no border: `--accept-new` and `--decline-new` are refused without `--change`, and so is a request without ids (the refusal says to go on with `/next`). `/next` names the step `crosses`.

**Use it when.** `/next --change` asks for the cross-reads (`crosses`) or for the decision on the new surfaces (`cross_new_surfaces`), or when `/status --change` shows a cross-read as missing or stale.

**Syntax.**

```text
/cross ALTA_PROV --change CHG-001
/cross ALTA_PROV --change CHG-001 --kind diseno --claims cruce_diseno.md
/cross ALTA_PROV --change CHG-001 --kind diseno --claims cruce_delta.md --delta
/cross ALTA_PROV --change CHG-001 --kind contradicciones --skip --reason "the request has no contradictions to cross"
/cross ALTA_PROV --change CHG-001 --accept-new NEW-1A2B3C --type pantalla --name "Historial de aprobaciones"
/cross ALTA_PROV --change CHG-001 --decline-new NEW-4D5E6F --reason "the harvest lists it by mistake"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--change` | `CHG-NNN` | none | The change whose request is cross-read. Optional: without it the command works on the request of the project (see below). An unknown change is refused. |
| `--kind` | `design`, `contradictions`, `baseline` (Spanish `diseno`, `contradicciones`, `linea_de_base` also accepted) | none | Which cross-read. An English workspace is shown the English words; the stored key stays Spanish. Goes with `--claims` or `--skip`. `baseline` can only be waived: recording it is `/harvest --change`. |
| `--claims` | path | none | Record the cross-read written in this file. |
| `--delta` | flag | off | With `--claims`, record only what a new source of the change touched (see below). Needs a cross-read already recorded. |
| `--skip` | flag | off | Waive the cross-read of `--kind`. Needs `--reason`. Also accepted on a stale cross-read; refused on a current one that is done. |
| `--reason` | text | none | Why the cross-read is waived or the candidate declined. Only with `--skip` or `--decline-new`. |
| `--accept-new` | candidate id | none | Take a candidate surface of the harvest (a `NEW-…` id, from a `NO ENCONTRADO` of the change), or the `GAP-SED-…` question of a `SOLO EN DISEÑO` claim (which it also closes), into the border as a new surface. Needs `--type` and `--name`. |
| `--type` | surface type | none | The type of the new surface (`pantalla`, `regla`, `endpoint`, `dato`, ...). Only with `--accept-new`. |
| `--name` | text | none | The name of the new surface. Only with `--accept-new`. |
| `--decline-new` | candidate id | none | Rule out a candidate. Needs `--reason`. |

With no action it only reports where each cross-read stands. `--claims`, `--skip`, `--accept-new` and `--decline-new` are alternatives: more than one is an error (exit 3), and so is any other combination of the flags above.

**The claims file.** One `- [TAG] sentence` per claim, followed by indented lines with the quotes: `Pedido: F-NN "verbatim quote"` and `Diseño: F-NN "verbatim quote"` (`Request:` and `Design:` in an English change), where `F-NN` is the id of the source that holds the quote (see `/sources`). Example of a design cross-read:

```text
# Cruce pedido ↔ diseño nuevo — CHG-001

- [RESPALDADO] La bandeja de la jefa de Compras está en el prototipo.
  - Pedido: F-02 "quiero ver las altas pendientes en una bandeja para aprobarlas o rechazarlas"
  - Diseño: F-05 "Bandeja de aprobaciones"
- [RESPALDADO] El rechazo con motivo tiene su campo en el detalle del alta.
  - Pedido: F-02 "La jefa aprueba o rechaza con un motivo"
  - Diseño: F-05 "Motivo del rechazo"
- [SIN RESPALDO EN DISEÑO] El historial que consulta el auditor no tiene pantalla en el prototipo.
  - Pedido: F-02 "quiero consultar quién aprobó cada alta y cuándo"
- [SOLO EN DISEÑO] El prototipo permite delegar las aprobaciones y el pedido no lo menciona.
  - Diseño: F-05 "Delegar aprobaciones"
- [DIVERGENCIA] El pedido fija el umbral en 5.000.000 y el prototipo muestra 1.000.000.
  - Pedido: F-02 "mayor a 5.000.000 requiere aprobación de la jefa de Compras"
  - Diseño: F-05 "Umbral de aprobación: 1.000.000"
```

A request quote must be in a source with the role `pedido`, a design quote in one with the role `diseno_nuevo`. A claim whose quote is not found, or whose number of quotes does not fit its tag, rejects the whole file and nothing is recorded. Recording the file again replaces the previous cross-read of that kind. The `contradicciones` kind uses only `CONTRADICCIÓN`, with two `Pedido` quotes. A quote may be written between `"…"` (it can hold inner double quotes), `“…”` or `«…»`; a line that opens like a claim but does not follow `- [TAG] sentence` (a numbered one, a bad bracket) rejects the file with its line number. A cross-read in which nothing was found has a single claim `- [SIN HALLAZGOS] what was read` and no quotes. A cross-read goes stale when a cited source is replaced or a new request or prototype is registered after it was recorded; record it again, or waive it.

| Spanish | English | Quotes | Consequence | Severity |
|---|---|---|---|---|
| `RESPALDADO` | `BACKED` | one request, one or more design | none | none |
| `SIN RESPALDO EN DISEÑO` | `NOT IN DESIGN` | one request | question; flags the element in the extraction | non-blocking |
| `SOLO EN DISEÑO` | `ONLY IN DESIGN` | one or more design | question; flags the element in the extraction | non-blocking |
| `DIVERGENCIA` | `DIVERGENCE` | one request, one design | question | blocking |
| `CONTRADICCIÓN` | `CONTRADICTION` | two request | question | blocking |
| `SIN HALLAZGOS` | `NOTHING FOUND` | none, alone in the file | none; the cross-read is done | none |

**After a new version (`--delta`).** In chat: "cross only what the new request touched". When `/sync --change`, or confirming a version with `/sources`, left `pending_delta` in a cross-read, `/next --change` asks for the same command with `--delta`. The file holds the claims `sync_report.md` marked (and the ones of new elements or of a new design); the claims that stayed literal are not sent: they keep their questions and answers. The sent claims replace the touched ones, are added when new (a claim already there adds nothing) and everything is renumbered; the questions of a replaced claim that does not come back are retired. A `[SIN HALLAZGOS]` adds nothing unless no claim is left. `--delta` over a kind with no recorded cross-read → exit 3 (record it whole, without `--delta`). Without `--delta` the file replaces the whole cross-read, as before.

**The baseline cross-read is `/harvest --change`.** The request against the existing system is the harvest of the change; `/cross` does not record it (`--kind linea_de_base --claims` is refused and points to `/harvest`). It can be waived with `--skip --reason`.

**New surfaces.** The `NO ENCONTRADO` claims of the change's harvest are candidates for new surfaces (zone `nuevo`). `--accept-new` takes one into the border, with a type and a name the BA chooses; `--decline-new` rules it out with a reason (declining one that was accepted takes it out of the border again, and with it the questions only its type raised). `/next --change` asks for those decisions before the request is inventoried.

**You get.** `action` (`claims`, `skip`, `accept_new`, `decline_new` or `status`), `crosses` (the state of the three cross-reads), `new_surface_candidates`, `next_step` and a one-line `message`. Recording also lists the `counts` per tag, the questions opened (`gaps`, `gaps_opened`) and the ones a re-recording dropped. `pre_decided` lists the questions that were born `PRE_DECIDED` because an earlier decision of the change already answers them, and `design_requests` the divergences the request already registered as a request to Design (`PD-nn`), which the question names.

**Reads.** The request and the design (roles `pedido` and `diseno_nuevo`), the harvest of the change and its border.

**Writes.** Under `.sentinel/state/changes/CHG-nnn/crosses`: one JSON per cross-read, the submitted copies and the report `crosses.md`; the questions of the change; the border when a new surface is accepted.

**Refuses when.** The change is unknown; `--kind` is not one of the three; a quote is not in a source of its role or the claim does not fit its tag; there is no source with the role `diseno_nuevo` for a design cross-read; a waiver has no reason or targets a cross-read already done; the border is still open (GAP-SCOPE) when a surface is accepted; the candidate is unknown or the type or name is invalid.

**Next.** Follow `next_step`: answer the blocking questions the cross-read opened (`/resolve-gaps --change`), then `/extract --change`.

**See also.** [`harvest`](#harvest) · [`sources`](#sources) · [`extract`](#extract) · [`next`](#next).

## `extract`

**Ask it like this.** Tell the assistant: "Go through everything the request says, element by element."

**What it does.** Extracts the request of a change element by element and measures how much of it is covered, line by line. It has three phases: inventory (every rule, criterion, story, decision and section of the request, each with its id and its range of lines; a long section or an element that starts with its id is split into parts `ID.pN`, and one very long line is cut into pieces of it; each part is proposed with its own `Líneas` and a quote from that part), cited proposals (the agent reads each element in full and proposes what it becomes, declaring the lines it read) and confirmation by the BA. What is confirmed becomes EARS rows with Delta and Superficie per statement, fills sections of the change brief, and counts toward the coverage shown by `/status --change`, `/next --change` and the brief.

**Type.** Mutating. With `--change` for a change; without it on the request of the project when that request writes element ids (RN-, CA-, HU-, PD-; a section titled Acceptance criteria, or a loose "Regla 3", does not count), the project has no specs yet and its brief is v2. A project already at specs, backlog or quality keeps its step unless an inventory or a cross-read exists.

**On the project.** In chat: "the brief has numbered rules and criteria: go through each one and propose what it becomes". Underneath, `/extract ALTA_PROV`, `/extract ALTA_PROV --proposals proposals.md`, `/extract ALTA_PROV --confirm all` and the other options work as for a change, with these differences: the files are in `2_work/extraction`; every statement is ADDED (a `Delta` is optional and only `ADDED` is accepted, there is no `Superficie` check and no `Afecta`); the confirmed rows enter the EARS table of `3_deliverables/brief/requirements.md` with `EXT:<element>` in the source cell and the global numbering (a retired row goes to `2_work/extraction/retired_ears.md`, so no id is reused); the brief v2 transcribes the confirmed sections and rows, and a brief compiled before the extraction is asked to be compiled again. The project offers it whenever its request has an element with an id, or an inventory or a cross-read exists, with or without a compiled brief; a request without ids sees nothing new, and `--consolidate`, `--confirm-replacement`, `--keep-text`, `--accept-new` and `--decline-new` stay with `--change`. `/next` names the steps `extract_inventory`, `extract_proposals`, `extract_confirm`, `extract_orphans` and `extract_verify`.

**Use it when.** `/next --change` says to inventory the request, to propose the treatment of each element, to confirm the extraction, to complete the partial readings or to cover what is preserved.

**In chat.** Ask: "Go through everything the request of CHG-001 says and propose what each element becomes." The assistant reads the reading plan batch by batch, reads every element whole, and brings you the proposals. Later ask "re-read a sample of what we confirmed against the request" to verify it. The commands below are what runs underneath.

**Syntax.**

```text
/extract ALTA_PROV --change CHG-001
/extract ALTA_PROV --change CHG-001 --proposals proposals.md
/extract ALTA_PROV --change CHG-001 --confirm reglas-de-negocio
/extract ALTA_PROV --change CHG-001 --confirm all
/extract ALTA_PROV --change CHG-001 --confirm-item RN-04
/extract ALTA_PROV --change CHG-001 --reject-item HU-01 --reason "the story belongs to another change"
/extract ALTA_PROV --change CHG-001 --verify --sample 10
/extract ALTA_PROV --change CHG-001 --verify-result verification.md
/extract ALTA_PROV --change CHG-001 --confirm all --delegated --note "the BA delegated the confirmation of the extraction"
/extract ALTA_PROV --change CHG-001 --consolidate consolidation.md
/extract ALTA_PROV --change CHG-001 --confirm-replacement RN-02
/extract ALTA_PROV --change CHG-001 --keep-text RN-04 --gap GAP-DIS-3F9A1C07 --reason "the decision only affects the prototype"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--change` | `CHG-NNN` | none | The change whose request is extracted; without it, the request of the project. An unknown change is refused. |
| `--proposals` | path | none | Record the cited proposals of a file kept outside `3_deliverables/brief`. |
| `--confirm` | a section or `all` | none | Confirm every proposal of a section (or all of them), except what is flagged. |
| `--confirm-item` | element id | none | Confirm one proposal, flagged or not. |
| `--reject-item` | element id | none | Take one element back to pending. Needs `--reason`; its rows are superseded. |
| `--reason` | text | none | Why the element is rejected (`--reject-item`), or why a flagged one is confirmed (`--confirm-item`). |
| `--delegated` | flag | off | With `--confirm` or `--confirm-item`: the BA asked the agent to confirm for them. Needs `--note`. What is flagged is still held, and the delegated elements are listed to review until the BA ratifies them with `--confirm-item` alone. |
| `--note` | text | none | With `--delegated`: the BA's words. |
| `--verify` | flag | off | Draw a reproducible sample of the confirmed elements into `extraction/verify/NNN-muestra.md` to re-read against the request. |
| `--sample` | number | 10 | How many elements the sample takes. Only with `--verify`. |
| `--verify-result` | path | none | Record the answers of the open verification (`- ID: igual` or `- ID: difiere — nota` under Resultados); each `difiere` takes its element back to proposed. |
| `--consolidate` | path | none | Record the text of the elements a closed decision changed (blocks `### ID`, `Decisión`, `Líneas`, `Texto`, optional `Tipo: extension` and `Ubicación`). Every sentence must come from the element or from the answer of the decision. |
| `--confirm-replacement` | element id | none | Confirm one recorded replacement. With `--delegated --note` it is listed to review until confirmed again without `--delegated`. |
| `--keep-text` | element id | none | Keep the request text for an element a closed decision touches. Needs `--gap` (the decision) and `--reason` (the BA's words). |
| `--gap` | `GAP-…` | none | Only with `--keep-text`: the closed decision. |

With no option it inventories the request and writes the worksheet `4_changes/CHG-nnn/2_work/extraction/proposals_template.md`. `--proposals`, `--confirm`, `--confirm-item`, `--reject-item`, `--verify`, `--verify-result`, `--consolidate`, `--confirm-replacement` and `--keep-text` are alternatives: more than one is an error (exit 3). The inventory also writes the reading plan `extraction/reading_plan.md` (the request in batches of up to 60000 characters, with the lines of each source).

**The proposals file.** One block per element, headed by its id. Copy the worksheet, complete it and record it:

```text
### RN-02
- Tratamiento: requisito
- Líneas: 41-43
- Lectura: completa
- Cita: "requiere aprobación de la jefa de Compras"
- Enunciado: Cuando el analista envía un alta con monto anual estimado mayor al umbral, el sistema debe dejarla Pendiente de aprobación.
  - Delta: ADDED
  - Superficie: Aprobación por monto
- Enunciado: Mientras un alta está Pendiente de aprobación, el sistema debe impedir órdenes de compra a ese proveedor.
  - Delta: ADDED
  - Superficie: Tabla de proveedores
```

Every element gets a `Tratamiento`, a `Líneas` and a `Cita` copied word for word from the request; nothing is accepted without the quote. `Líneas: A-B[, C-D]` declares the lines of the source that were read, and it is required on every proposal, discards included: a proposal without it, with a range outside the element, or whose quote lies outside the declared lines is refused, naming the element and the range expected. `Lectura: parcial` says the element was not read whole (the agent never summarizes it instead); `completa` is the default. Each statement carries its own `Delta` and `Superficie` (a surface of the border of the change). The labels follow the language of the change:

| Spanish | English | Used for |
|---|---|---|
| `Tratamiento` (`requisito`, `seccion`, `descarte`) | `Treatment` (`requirement`, `section`, `discard`) | What the element becomes. |
| `Líneas` | `Lines` | The lines read, `A-B` or `A-B, C-D`. Required, also on a discard. |
| `Lectura` | `Reading` | `completa` or `parcial`. A partial reading is held back from every confirmation until it is completed. |
| `Cita` | `Quote` | The verbatim text of the request. |
| `Enunciado` | `Statement` | An EARS statement of a requirement; one per behavior. |
| `Delta` | `Delta` | ADDED, MODIFIED, REMOVED or UNCHANGED. |
| `Superficie` | `Surface` | The surface of the border the statement touches. |
| `Afecta` | `Affects` | Other surfaces it affects. |
| `Seccion` and `Resumen` | `Section` and `Summary` | For `seccion`: the brief section (`objetivo`, `usuarios`, `proceso`, `alcance`, `preservado`, `reglas`, `aceptacion`) and, optionally, a summary. The section goes into the brief with the literal text of the lines read, not with the summary; the summary does not count as coverage. `Texto`/`Text` still reads as `Resumen`/`Summary`. |
| `Motivo` | `Reason` | For `descarte`: why nothing is written. |
| `Tipo` | `Type` | `aplica` (the request asks for it) or `extension` (it goes beyond the request). An extension is flagged and confirmed one by one. |
| `Decisión` | `Decision` | The closed decisions of the change (`GAP-...`) the proposal rests on. Unknown or clashing ones are refused; a clash opens a `GAP-CHQ-*` question for the BA. |
| `Marca` | `Flag` | `divergencia`, `contradiccion` or `sin_respaldo`, with a note. |

**What is flagged is not confirmed in bulk.** A proposal carries a flag when it contradicts the baseline, diverges from it, has no support, touches an open gap, leaves lines of its element uncovered, is a partial reading or came back from a verification with `difiere`. `--confirm` and `--confirm all` hold those back and say how many; each one is confirmed on its own with `--confirm-item ID`, after the BA has read it in `4_changes/CHG-nnn/2_work/extraction/review.md`, or taken out with `--reject-item ID --reason TEXT`. A partial reading or one with uncovered lines is not confirmed even one by one: the refusal names the lines still to read (for example `69-78`). Complete the reading, record the proposal again with the full `Líneas` and `Lectura: completa`, and confirm. `--confirm all` with nothing proposed yet confirms nothing, exits 0 and says so in a note.

**The reading plan.** The inventory writes `4_changes/CHG-nnn/2_work/extraction/reading_plan.md` and `reading_plan.json`: the elements in batches of up to 60000 characters, each with its lines. The agent reads one batch at a time and `/status --change` shows `reading_plan.text` (for example `lote 1 de 1`).

**Verification.** `--verify` draws a reproducible sample of confirmed elements to `extraction/verify/NNN-muestra.md` (5 % of the confirmed, at least 10; `--sample N` sets the size; elements confirmed without a line check come first). Re-read each against the request and answer under `## Resultados`, one line per element: `- ID: igual` or `- ID: difiere — nota`. `--verify-result PATH` records all the answers or none; each `difiere` takes its element back to proposed (`reopened`) with a `verify` flag, and it is confirmed again only with a proposal that differs from the one that was reopened (`--confirm-item` on the same proposal is refused, and re-submitting the same block keeps the mark), and the mark goes away with that confirmation. A change with more than 100 elements and no verification that covers its confirmations (its sample saw at least 80 % of what is confirmed now) gets a `verification_missing` warning, and `/next --change` says `extract_verify` before `brief`; it does not block the verdict. Items confirmed before the line check existed (no `Líneas`) are listed as `legacy_confirmed` and keep the verdict from `READY`.

**You get.** `action` (`inventory`, `proposals`, `confirm` or `reject`), `coverage` (`total`, `covered`, `pending`, `proposed`, `flagged`, `by_kind`, `text`), `next_step` and a one-line `message`. The inventory also gives `split` (the sections divided into parts) and `reading_plan`. The proposals phase also lists `recorded`, `rejected` (with the reason of each) and `flagged`; the confirmation phase lists `confirmed`, `held`, `invalid` and the EARS rows added, updated or superseded. On the project (no `--change`) it also lists `coverage_questions` when a confirmed row looks like a rule already answered as a gap: one `GAP-COV-*` question per pair, high and blocking, asking "one rule or two?" (A keep the gap answer's wording, B keep the extraction row's, C keep both), and `rules_already_decided` for a row word for word the same as a gap-answer rule, which is not written twice. `--verify` lists the sampled ids and `--verify-result` the `reopened` ones.

**Consolidating.** A closed decision linked to an element (by the element or by a line it quotes) that does not choose an option keeping the request text leaves the element **pending to consolidate**. Resolve it one of two ways: write the text with the decision applied (`--consolidate`, then `--confirm-replacement ID` one by one) or keep the request text (`--keep-text ID --gap GAP --reason TEXT`). A number, amount, date, percentage or id that is neither in the element nor in the answer, or a lost or added `no`/`sin`/`nunca`, is refused unless the block says `Tipo: extension`. `--keep-text` is for a decision that changes the content and whose request text the BA keeps anyway; it is refused when the option already keeps the text or takes the element out of the change (propose a discard). The internal table `4_changes/CHG-nnn/2_work/consolidation_control.md|json` lists every element as included, modified, excluded or pending; `/status --change` shows `consolidation` and `/next --change` says `consolidate` or `consolidate_confirm`. `/export --final` is refused while an element is pending.

**Reads.** The loaded request (role `pedido`), the border and gaps of the change.

**Writes.** Under `4_changes/CHG-nnn/2_work/extraction`: the inventory, the worksheet, the reading plan, `proposals.json`, `consolidation.json`, `review.md`, the verification samples and the submitted files, and `4_changes/CHG-nnn/2_work/consolidation_control.md|json`; the EARS rows of the change and the sections of its brief.

**Refuses when.** The change is unknown; the border is not closed yet (answer GAP-SCOPE first); proposals are recorded before the inventory exists or after the request changed (run `/extract` again); a proposal has no verbatim quote, no `Líneas` (or lines outside its element) or names a surface outside the border.

**Next.** Follow `next_step`; with partial readings left it says "Completar las lecturas parciales" (`extract_partial`). At the end `/next --change` reaches `brief`, `export_final`, `specs` and `done`, which needs the whole request confirmed and every preserved surface covered by an UNCHANGED row.

**See also.** [`next`](#next) · [`status`](#status) · [`brief`](#brief).

## `export`

**Ask it like this.** Tell the assistant: "Give me the brief for the client as a file."

**What it does.** Writes a shareable copy of an artifact under `3_deliverables/exports`. An export of the brief, PRD or a context request with pending marks is stamped as a draft; `--final` refuses until none remain.

**Type.** Mutating.

**Use it when.** Sending gaps, the brief, the PRD or a context request to someone outside Sentinel.

**Syntax.**

```text
/export ALTA_PROV --artifact gaps --format interview
/export ALTA_PROV --artifact gaps --format faq
/export ALTA_PROV --artifact brief
/export ALTA_PROV --artifact context-request --domain technology
/export ALTA_PROV --artifact prd --format mdx
/export ALTA_PROV --artifact prd --final
/export ALTA_PROV --artifact brief --change CHG-001
/export ALTA_PROV --artifact brief --change CHG-001 --final
/export ALTA_PROV --artifact borde --change CHG-001
/export ALTA_PROV --artifact decisiones --change CHG-001
/export ALTA_PROV --artifact gaps --format faq --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--artifact` | `gaps`, `brief`, `context-request`, `prd`, `borde`, `decisiones`, `release-guide` | required | What to export. `borde`, `decisiones` and `release-guide` exist only for a change: without `--change` they exit 3 (the project's own release guide is `/view --artifact release-guide`). |
| `--format` (alias `--fmt`) | `md`, `mdx`, `interview`, `faq` | `md` | `mdx` only for `prd`; `interview` and `faq` only for `gaps`. |
| `--domain` | a context-request domain | none | Required with `--artifact context-request`. |
| `--final` | flag | off | Refuse while pending marks remain. |
| `--change` | `CHG-NNN` | none | Export the brief or the gaps (`md`, `interview`) of one change to its own `4_changes/CHG-nnn/3_deliverables/exports/<name>`; the project's exports are untouched. Details below. |

**`--change` in detail.**

- The change brief is a draft while pending marks remain, and `--final` refuses while blocking ones do, and also while the extraction of the request is pending (run `/extract`).
- The brief of a change is written in the format of the project brief v2 (the ten headings, with the confirmed sections as literal text) and opens with a seal: status (`draft` or `final`), date, verdict, coverage, deferred items by class and assumptions.
- `--final` refuses while the change verdict is `NOT_READY` (the open questions that do not block count as `construccion` until classed with `/gaps --change --id --impact`; the message lists them and the command) and while the text to export still has a pending mark; the draft export stays available.
- With `--final` the body is the consolidated text: decisions applied with the GAP reference, the requirements as the literal text of the request (no EARS rows), what was discarded only in 6.2 "No entra", and the annex `A.decisions` ("Registro de decisiones"); it is refused while an element is pending to consolidate (see [`extract`](#extract)).
- The working export without `--final` is unchanged.
- It records the export (`export_final` in `/next --change`), and the step is current only while the brief and the seal (verdict, coverage, deferred items and their classes) do not change afterwards.
- The brief shows a "Cruces" line with the cross-reads recorded or waived.
- A workspace that only has changes refuses an export without it.
- `borde` is the border explained surface by surface (what it is, where it comes from, open doubts), to confirm it with someone who did not write it.
- `decisiones` is the closed decisions by domain with the chosen option and who decided (a delegated one says `confirmado por delegación del BA`), plus the assumptions in a separate section "to validate".
- Both take no `--format`.
- `gaps` with `--format faq` or `interview` also works for a change.
- **A closed change.** `/export PROJECT_ID --artifact brief --change CHG-NNN` (md, with or without `--final`) re-renders nothing. It copies the sealed brief the close recorded, byte for byte, to the project's `3_deliverables/exports/CHG-NNN-project-brief.md`, outside the closed change's folders. The result says `"sealed_copy": true`, with the sealed file as `source`. It is refused with exit 4, and nothing is written, when the sealed file is missing or its bytes are not the ones the close recorded (an edit by hand). Any other artifact or format of a closed change is refused with exit 4, and the message names that copy command. A change whose close recorded no hash of the file gets a copy that says `"verified": false` and a `sentinel note:` on stderr says it could not be checked.

| Format | Writes | Notes |
|---|---|---|
| `md` | `3_deliverables/exports/<file>.md` | A copy; with pending marks, a draft banner under the title. |
| `mdx` | `3_deliverables/exports/prd-mdx` (`index.mdx`, `blocks.json`, `README.md`) | For an offline renderer you already control. |
| `interview` | `3_deliverables/exports/gaps-interview.md` | Open gaps as plain questions, blocking first, grouped by topic or by owner. This is the file to send the client. It shows no lens or severity. Each question sits under its gap id (`### GAP-...`) with empty answer fields, so the client's answered copy goes straight to `/resolve-gaps`. When the source names something specific (a screen, a figure, a sentence), one extra question quotes it. Leaves out `GAP-BRIEF-PROFILE`, which only the BA answers, and the questions the knowledge base already answers: those go to `3_deliverables/exports/gaps-interview-ba.md`, a BA-only page with the confirmed piece and its quote, written by the same export when there is any (never send it to the client; the BA accepts an answer with `/gaps PROJECT_ID --accept-kb GAP-ID --piece PIECE_ID --by NAME`, or answers the question with `/resolve-gaps`). Never gated. |
| `faq` | `3_deliverables/exports/gaps-faq.md` | Confirmed closures as questions and answers. Never gated by `--final`. |

**Reads.** The artifact.

**Writes.** See the table; `last_export` in `state.json`. When the project has current linked sources (`/sources --link`), every export (project or change) also copies each linked library file, the redacted one, never an unredacted original, to `<export folder>/linked/<kind>/<name>` and writes `<export folder>/linked/LINKED.md` (F-NN, L-NN, sha256, library path); a linked `.docx` travels as its redacted text extraction, `<export folder>/linked/<kind>/<stem>.<L-NN>.md`, never as the binary; a linked file edited by hand after it was pinned, a `.docx` with no matching extraction and a file that is not UTF-8 text are listed there as not bundled. The result JSON lists them under `linked`. A project with no linked source gets no `linked/` folder.

**Refuses when.**

- `--final` with blocking pending marks → exit 4. Domain marks in a brief v2 do not block (see below).
- `faq` when `gaps.md` exists but neither `2_work/decisions.md` nor `identity_seeds.md` does → exit 4. `/ingest` writes both, so after it `faq` does not refuse: with no confirmed answer yet, the file says the FAQ is empty.
- The source artifact was never generated (`interview` or `faq` before `/ingest`, since `gaps.md` is not there yet; a context request nobody made) → exit 4, and the next step names the command that produces it.
- A format that does not fit the artifact, `context-request` without `--domain`, or a secret found in the output → exit 3.

**You get.** The path, `deliverable` (`working`, `draft` or `final`), `pending_marks` (the blocking count) and, when there are any, `deferred_marks`.

**How marks are counted.** `/export` and `/validate` count the same way. For a brief v2, the count comes from `.sentinel/state/brief/brief_compile_report.json` when it exists, so it is the brief's own "Ready to build" number. Client marks (`⏳ PENDING`) block. Domain marks (`⏳ PENDING DOMAIN`) can wait: they are reported as `deferred_marks` and do not block `--final`. In the brief of a change (`--change`), a `⏳ PENDING EXTRACTION` mark (the request covers a topic and the brief does not hold it yet) is also deferred, but it does block `--final`, and the draft banner and `extraction_pending` name its sections. Without the report, Sentinel reads the brief's body and skips the §0.1 legend and the tables that list the marks. In any other artifact, every `[PENDING …]`, `[POR COMPLETAR]` and `⏳ PENDING` blocks.

**Next step.** Share the file. Bring answers back with `/resolve-gaps` or `/sync`.

**See also.** [Deliver and follow](06-deliver-and-follow.md).

---

# Backlog

## `backlog`

**Ask it like this.** Tell the assistant: "Prepare the backlog: epics and stories."

**What it does.** Generates the epics, one vertical user story per confirmed spec unit with acceptance criteria and trace ids, the backlog board, the slice plan and the handoff packs for downstream agents. With no functional spec unit, it writes one `[PENDING INPUT]` stub that points to the blocking gaps. If no specs exist yet, it generates them first.

**Type.** Mutating. Takes `--release`.

**Use it when.** After `/specs`.

**Syntax.**

```text
/backlog ALTA_PROV
/backlog ALTA_PROV --story-format job
/backlog ALTA_PROV --with-task-seeds
/backlog ALTA_PROV --release r1
/backlog ALTA_PROV --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--with-task-seeds` | flag | off | Add a task-seed contract to each story, only when a downstream consumer asks for it. Sentinel does not estimate or assign them. |
| `--story-format` | `user`, `job` | `story_format` in the config, else `user` | `user`: "As a ..., I want ..., so that ...". `job`: "When ..., I want ..., so I can ...". Changes only the wording. The last clause is left out when no benefit is confirmed. |
| `--release` | `r<N>` or `r<N>.<M>` | none | Generate for one release of a confirmed series. |
| `--change` | `CHG-NNN` | none | Derive the stories of that change instead of the project's. Details below. |

**`--change` in detail.**

- vertical slices by functionality and Delta of `4_changes/CHG-nnn/3_deliverables/specs` (`ADDED`, `MODIFIED` or `REMOVED`; a group of more than `story_size.max_units`, 5, units is split with SPIDR; a `REMOVED` slice over only not-implemented stories makes none), plus an enabler per new surface the stories use, under the epic `EPIC-CHG-nnn`, each story listing its `source_units` and with the `UNCHANGED` rows of the change as pass-to-pass criteria.
- Existing stories that a `MODIFIED` or `REMOVED` row says it affects (`Afecta`) become `Stale` or get a change request.
- No maturity run; the project's epic and phase are not touched and its stories are not rewritten (only their status becomes `Stale`, or they gain the `modificada_por` frontmatter key).
- `--story-format` and the config `story_format` apply; `--with-task-seeds` is refused.
- With a confirmed series of the change, `--release rN` goes with it: the stories of that release (canonical `3_deliverables/backlog/US-nnn.md`; `4_changes/CHG-nnn/3_deliverables/releases/R<n>/backlog` holds `stories.md`, their ids linked to those files, never copies, and `SLICE-PLAN.md`) come from the units `/specs --change --release rN` wrote, and `EPIC-CHG-nnn` lists the stories of every derived release.
- Once the change's series is confirmed, `--change` without `--release` is refused (exit 4) and names the release to derive; the stories of a plain backlog the change already had are reused, never duplicated.

**Re-runs `/maturity` first**, like `/specs`: the `BLOCKED` refusal is computed fresh, and the maturity report, the readiness matrix and the brief may be rewritten.

**Reads.** `3_deliverables/specs/units`, the spec, the slicing model, domain context.

**Writes.** `3_deliverables/backlog/EPIC-001.md` (and `EPIC-002-cross-cutting-enablers.md` when needed), `3_deliverables/backlog/US-NNN.md`, `3_deliverables/backlog/BACKLOG.md`, `3_deliverables/backlog/SLICE-PLAN.md`, `3_deliverables/backlog/acceptance_criteria_deltas.md` when frozen criteria changed or a story was replaced by a new answer to the same question (the old story goes `Stale` with `replaced_by`; one in progress or `Done` is only flagged, `replacement_review`), `.sentinel/state/backlog/backlog_generation.json`, `implementation_readiness.json`, `slice_plan.json`. With `--release`, under `3_deliverables/releases/R<n>/backlog` and `.sentinel/cache/releases/r<n>/packs`. With `--change CHG-nnn` (the maturity run does not apply): `3_deliverables/backlog/EPIC-CHG-nnn.md`, `4_changes/CHG-nnn/3_deliverables/backlog/SLICE-PLAN.md`, one `3_deliverables/backlog/US-NNN.md` per slice (frontmatter `change`, `source_unit`, `source_units`, `delta`; a `change_request` story also has `modifica`), the readiness items of those stories merged into `implementation_readiness.json`, `.sentinel/state/changes/CHG-nnn/backlog/backlog_generation.json`, `.sentinel/state/changes/CHG-nnn/backlog/backlog_report.json` and `.sentinel/state/changes/CHG-nnn/backlog/slice_plan.json`. An existing story that a change request modifies gets `modificada_por` and nothing else.

**Refuses when.** Phase `initialized`, health `DIRTY` (except when only the backlog is stale after a knowledge change; see [preflight](#2-preflight)), maturity `BLOCKED`, privacy scan in `block` mode, `drift_gate.strict` with a stale foundation, or `backlog_gate.strict` with a story failing DoR → exit 4. With `--change`: the change has no specs (`/specs --change` first), blocking gaps are still open, or the specs are not current with the requirements (they changed since `/specs --change`, or they come from a version before 0.32 and have no functionalities) → exit 4; `--change --release rN` without a confirmed series, or before `/specs --change --release rN` → exit 4. A plain `/backlog` in a workspace that only has changes → exit 4, naming the change.

Refinements accepted earlier with `/refine-backlog` are rendered again; one whose story is gone is listed in `2_work/refinements/rerender_report.md` and warned on stderr. A story statement is built in the workspace language from its parts: the actor that `GAP-USERS` confirms, the capability and trigger of the unit and the benefit that `GAP-OBJECTIVE` confirms ("Como los analistas de Compras, quiero ..., para que ..."); with no confirmed actor it says "a user" ("usuario").

**You get.** The paths, the story count, foundation warnings and the pre-handoff gate. With `--change`: the epic, the stories, `change_requests`, `stale` and `warnings` (an In Progress or In Review story the change affects is left as it is). The foundation warnings are checked after the run: they name specs that are older than the brief or requirements, never the backlog this run rewrote.

**Next step.** Review `3_deliverables/backlog/BACKLOG.md`; `/quality`; move stories with `/story-status`. On a brief v2, `/validate` warns about build items of §9.1 that no story covers.

**See also.** [From brief to backlog](05-from-brief-to-backlog.md) · skill `sentinel-backlog`.

## `backlog-status`

**Ask it like this.** Tell the assistant: "Show me the backlog board."

**What it does.** Refreshes the backlog board and rollup from the stories, their lifecycle and gates. It never changes a story.

**Type.** Mutating.

**Use it when.** After lifecycle changes, or to record a cited decision to proceed despite a backlog warning.

**Syntax.**

```text
/backlog-status ALTA_PROV
/backlog-status ALTA_PROV --override override.json
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--override` | a JSON file | none | Cited `DEC-*` decisions to proceed despite the board's warnings. Recorded under `.sentinel/state/gate_overrides`; the gate result itself does not change. |

**Reads.** `3_deliverables/backlog/US-NNN.md`, `state.json` lifecycle and gates, `implementation_readiness.json`.

**Writes.** `3_deliverables/backlog/BACKLOG.md`, `backlog_rollup` in `state.json`; with `--override`, `.sentinel/state/gate_overrides`.

**Refuses when.** Privacy scan in `block` mode → exit 4. `--override` with nothing to override, or uncited decisions → exit 3. It is not stopped by a `DIRTY` health, and it does not refuse before `/backlog`: with no stories it writes nothing (exit 0), says so in a note and names `/backlog` as the next step.

**You get.** The summary, the rollup by epic, the gate and each story.

**Next step.** `/story-status` for the stories to move.

**See also.** skill `sentinel-backlog`.

## `story-status`

**Ask it like this.** Tell the assistant: "Move US-001 to Ready, owner Ana."

**What it does.** Moves a story through its lifecycle and sets its owner. It is the only way to change a story's status. Setting `Ready` freezes the current acceptance criteria; a later `/backlog` records any change against that snapshot.

**Type.** Mutating. Takes `--release`.

**Use it when.** A story is ready, starts, goes to review, is done, blocked or stale.

**Syntax.**

```text
/story-status ALTA_PROV --story US-001 --set Ready --owner "Delivery Lead"
/story-status ALTA_PROV --story US-001 --set Done --evidence acceptance-evidence.md
/story-status ALTA_PROV --release r1 --story US-001 --set "In Progress"
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--story` | `US-NNN` | required | The story. |
| `--set` | `Draft`, `Ready`, `In Progress`, `In Review`, `Done`, `Blocked`, `Stale` (case-insensitive; `in-progress` also works) | required | The new status. |
| `--owner` | text | unchanged | The owner. |
| `--evidence` | a file path | none | Acceptance evidence, copied under `3_deliverables/backlog/acceptance_evidence` and traced. Needed for DoD. |
| `--release` | `r<N>` or `r<N>.<M>` | none | A story of one release of a confirmed series. |

Legal transitions:

| From | To |
|---|---|
| `Draft` | `Ready`, `Blocked`, `Stale` |
| `Ready` | `Draft`, `In Progress`, `Blocked`, `Stale` |
| `In Progress` | `In Review`, `Blocked`, `Stale` |
| `In Review` | `In Progress`, `Done`, `Blocked`, `Stale` |
| `Done` | `Stale` |
| `Blocked` | `Draft`, `Ready`, `In Progress`, `Stale` |
| `Stale` | `Draft`, `Ready`, `Blocked` |

By default the Definition of Ready and Definition of Done only warn. With `backlog_gate.strict: true` in the config, an incomplete DoR blocks `Ready` and an incomplete DoD blocks `Done`.

Moving one story changes no other story: only a real change marks stories `Stale` (a `/sync` that touches their spec unit, or implementation feedback with `mark_stale`). The event record (`EVT-NNN`, in the result as `event_id`) and the evidence record (`EV-NNN`) the command creates are indexed in memory at once, so `/health` stays `CLEAN` without a `/reindex`.

**Stories of an open change.** A story of a change that is still open lives in `4_changes/CHG-NNN/3_deliverables/backlog/`, not in the project backlog. `/story-status` finds it by its id there, without `--change`, and changes it like any other story. Story ids are unique across the project, so the id is enough. After `/change --close` the story is in the project backlog and the change is read-only.

**Reads.** The story file, `state.json`, the gate config.

**Writes.** `state.json` (lifecycle, gates, criteria freezes), the story's frontmatter and checklists, `3_deliverables/backlog/status_log.md`, `3_deliverables/backlog/BACKLOG.md`, the local memory.

**Refuses when.** No backlog yet (`Story does not exist: US-001. Run /backlog before /story-status.`) → exit 4. The backlog exists but the id is not one of its stories (neither in the project backlog nor in an open change; the message lists the known ones) → exit 3. Strict DoR or DoD incomplete → exit 4, next step `/quality`. Privacy scan in `block` mode → exit 4. Illegal transition (including `Done` to `Done`: after `Done` only `Stale`), unknown status, a malformed story id or a placeholder `--evidence` (`"..."`) → exit 3.

The `--evidence` file is copied and traced only after the DoR/DoD gate accepts the move: a `Done` refused by a strict gate stores nothing. Fix the missing items and run the same move again.

**You get.** The new status and owner, the gate result with any warnings, the criteria freeze.

**Next step.** Continue the lifecycle; after a release's stories are all `Done`, `/split --close rN`.

**See also.** skill `sentinel-backlog`.

## `refine-backlog`

**Ask it like this.** Tell the assistant: "US-001 is too big. Propose how to reslice it."

**What it does.** Merges cited refinement proposals into the backlog as overlays with `Origin: agent`: reslice, split a story, merge stories, a missing story, or an enabler candidate. It never rewrites the stories.

**Type.** Mutating.

**Use it when.** After `/backlog`, when the agent or the team proposes a better slicing.

**Syntax.**

```text
/refine-backlog ALTA_PROV --source refinement.json
python -m sentinel /refine-backlog ALTA_PROV --source refinement.json
```

In chat: "refine this change's stories"; behind it `/refine-backlog ALTA_PROV --source refinement.json --change CHG-001`.

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--source` | a JSON file | required | `proposals[]` with `kind` (`reslice`, `split-story`, `merge-stories`, `missing-story`, `enabler-candidate`), targets, recommendation, rationale and verbatim citations. Written with the `sentinel-backlog-refine` skill. |
| `--change` | `CHG-NNN` | none | Refines the stories of that change with no `EPIC-001` needed. Details below. |

**`--change` in detail.**

- targets are stories of the change, units are those the change (and its releases) owns, citations are lines of the change's own text.
- Opens in `4_changes/CHG-nnn/2_work/refinements` and leaves the quality audit of the change stale.
- Refuses when the change's backlog is missing or behind its units ("The backlog of CHG-nnn is missing or behind", next `/backlog --change`).
- `/refine-backlog` without it ignores the stories of a change; in a workspace that only has changes it refuses (no `EPIC-001`, health not clean).
- `--release` is not accepted.

**Reads.** The JSON, the epic and stories, the evidence.

**Writes.** `3_deliverables/backlog/EPIC-001.md` and the targeted stories (an `Agent Backlog Refinements` section), `2_work/refinements` (copy, `accepted_refinements.json`, `refinement_report.md`). Proposals accumulate across runs. A proposal already on record with the same content is not added again (its id comes back in `unchanged`), so sending the same file twice changes nothing. A new proposal without `id` gets `BREF-NNN` from its position in the file, or the next free number when that id is taken; a proposal with an explicit `id` already on record replaces it.

**Refuses when.** Health `DIRTY` or privacy scan in `block` mode → exit 4. No `3_deliverables/backlog/EPIC-001.md` (`/backlog` has not written an epic yet) → exit 4. A payload that is not a JSON object with `proposals`, or no proposal accepted → exit 3; the message lists why each proposal was refused and only `refinement_report.md` is written: the backlog, the payload archive, state and the graph are untouched. When some are accepted, the refused ones are listed in the same report.

**You get.** `event_id` (the `EVT-nnn` of the refinement, with or without `--change`; `refinement_id` was removed in 0.51.0; with `--change`, `change_id` is the change), the accepted proposals (`accepted`; the ones already on record are listed again in `unchanged`) and the refused ones.

**Next step.** Decide whether to act on them upstream and regenerate with `/backlog`. For a change, ask for `/quality --change CHG-nnn` again.

**See also.** skill `sentinel-backlog-refine`.

## `implementation-feedback`

**Ask it like this.** Tell the assistant: "Development found a missing dependency. Record it."

**What it does.** Records findings from implementation back into backlog governance: a new dependency, a gap, a challenge to an acceptance criterion, or a surface not covered. It may mark affected stories `Stale` and can block `Done` through the DoD.

**Type.** Mutating.

**Use it when.** Developers or a coding agent report what the backlog missed.

**Syntax.**

```text
/implementation-feedback ALTA_PROV --source feedback.json
python -m sentinel /implementation-feedback ALTA_PROV --source feedback.json
/implementation-feedback ALTA_PROV --release r1 --source feedback.json
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--release` | `rN` | none | Record the feedback in that release of a confirmed series (its backlog and state, and its files under `2_work/releases/R<n>/`); the project health does not change. An unknown release exits 3 with the next step `Run /next PROJECT_ID --release r1.` |
| `--source` | a JSON file | required | `findings[]` with `type` (`new-dependency`, `gap`, `ac-challenge`, `surface-not-covered`), `story`, `summary`, `evidence`, `blocks_dod` (default true), `mark_stale` (needs `source_units`), and optional `id` (default `IFB-NNN` by position), `status` (`open` or `resolved`, default `open`), `acceptance_criteria`, `source_units`, `gap_id` (a `gap` finding without one gets `GAP-FEEDBACK-NNN` by position). Details below. |

**`--source` in detail.**

- Written with the `sentinel-implementation-feedback` skill.

**Reads.** The JSON and the stories.

**Writes.** `2_work/implementation_feedback` (copy, `feedback_report.md`; the report lists every file's findings, one section per file), `2_work/implementation_feedback_gaps.md` for `GAP-FEEDBACK-*` (with `--release rN`: the same files under `2_work/releases/R<n>/`), `implementation_feedback` in `state.json`, the DoD item of affected stories. Runs accumulate: a finding without `id` gets the next free `IFB-NNN` and a gap without `gap_id` the next free `GAP-FEEDBACK-NNN`, so an earlier finding is never overwritten; sending a finding again with its `id` updates it (`status: resolved` closes it) and keeps its `GAP-FEEDBACK-NNN`, and its row in `implementation_feedback_gaps.md` is marked `RESOLVED`, not deleted. While any finding that blocks DoD is `open`, it sets health `DIRTY`, so `/backlog`, `/quality` and `/refine-backlog` refuse until it is resolved, and `/health` reports "Open implementation feedback blocks DoD". Once none is open, health is recomputed from the current findings, as `/health` does.

**Feedback gaps live apart.** A `GAP-FEEDBACK-*` gap is listed in `2_work/implementation_feedback_gaps.md` and in the graph, never in `gaps.md`. `/resolve-gaps` does not apply an answer to it (the id comes back in `unknown_gap_ids`, with a finding that names `/implementation-feedback`), and the gap counts of `/status` do not include it. To close one, send a new feedback file with the same finding `id` and `"status": "resolved"` (the finding keeps the gap it opened; `gap_id` is not needed): the finding stops blocking DoD, and when no finding is left open the health is recomputed (`CLEAN` if nothing else is wrong).

**Refuses when.** Privacy scan in `block` mode → exit 4. No epic in `3_deliverables/backlog` (`/backlog` has not written one yet) → exit 4. A refused payload, or no finding accepted → exit 3; the message lists why each finding was refused and only `feedback_report.md` is written: gaps, stories, state and the graph are untouched.

**You get.** `event_id` (an `EVT-nnn`, the id of this run; it is not a change), the ids accepted, the refused ones with the reason, the staleness it caused and the paths of the copy and the report.

**Change stories.** A story of a change needs no flag: its `source_units` are checked against the units of that change (and of its releases), a finding that names another unit, a project unit included, is refused with `source unit does not exist for CHG-nnn` (so it never marks a project story `Stale`), and the report adds a `Change` column only when an accepted finding is on a change story.

**Next step.** Review with the product owner; act on each finding upstream, mark it `resolved` with a new feedback file, and regenerate.

**See also.** skill `sentinel-implementation-feedback`.

## `quality`

**Ask it like this.** Tell the assistant: "Score the stories and write the test cases."

**What it does.** Generates test cases from the user stories and a backlog readiness audit: each story is checked against the slicing model (INVEST, SPIDR, Lawrence) plus a structural INVEST audit. Results feed non-blocking DoR warnings.

**Type.** Mutating. Takes `--release`.

**Use it when.** After `/backlog`.

**Syntax.**

```text
/quality ALTA_PROV
/quality ALTA_PROV --release r1
/quality ALTA_PROV --change CHG-001
/quality ALTA_PROV --override override.json
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--override` | a JSON file | none | Cited `DEC-*` decisions to proceed despite the audit's warnings. Recorded under `.sentinel/state/gate_overrides`. |
| `--release` | `r<N>` or `r<N>.<M>` | none | One release of a confirmed series. |
| `--change` | `CHG-NNN` | none | Audit only the stories of that change. Does not combine with `--release`. |

**Reads.** The stories and the traceability graph. Without `--change` it audits only the stories that no change wrote; with it, only that change's stories (every derived release, when the change has a confirmed series).

**Writes.** `3_deliverables/tests/TC-NNN.md`, `2_work/quality/backlog_readiness_audit.md`, `story_quality` and `story_gates` in `state.json`. With `--release`, under `3_deliverables/releases/R<n>/tests`. With `--change`, `4_changes/CHG-nnn/3_deliverables/tests` (in the change's language) and the verdict in the change's record, never the project's phase or health.

**Refuses when.** Health `DIRTY`, no user stories, or privacy scan in `block` mode → exit 4 (`--change` answers to its own gates, not to the project's health). A workspace that only holds changes refuses `/quality` without `--change` and names `/quality PROJECT --change CHG-001`. `--change` refuses when the change's backlog is missing or old. `--override` with nothing to override → exit 3.

**You get.** The test cases, per-story score, status and verdict.

**Next step.** `/validate`, then `/status`. For a change, `/next PROJECT --change CHG-NNN` asks for the quality check between the backlog and the validation, and asks again if a story of the change is edited afterwards.

**See also.** skill `sentinel-quality`.

---

# Verify

## `trace`

**Ask it like this.** Tell the assistant: "Refresh the traceability matrix."

**What it does.** Rewrites the traceability matrix and graph views from the graph. With `--reviewed EVT-NNN` (the id `/health` names; it comes from a project `/sync`) it records instead that you reviewed a semantic change: a `/sync` whose note reads like a change of meaning ("now", "instead", "must not", "replaces", "out of scope"...) flags the trace links of that change, and `/health` reports "Semantic change may invalidate downstream trace links for CHG-NNN" until you review it or regenerate what it feeds.

**Type.** Mutating. Takes `--release`.

**Use it when.** You want the matrix current before a review (every mutating command already refreshes it). With `--reviewed`: you have read the targets `/health` lists and nothing downstream has to change. When something has to change, regenerate it instead (`/brief`, then `/specs`, then `/backlog`): regenerating after the change clears the finding too.

**Syntax.**

```text
/trace ALTA_PROV
/trace ALTA_PROV --release r1
/trace ALTA_PROV --reviewed EVT-006 --reason "Checked with the Product Owner: no story covers document upload."
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--reviewed` | `EVT-NNN` | none | The id `/health` names in its semantic-change finding. Marks its flagged trace links reviewed and clears the finding. |
| `--reason` | text | "BA reviewed the flagged trace links; nothing downstream changes." | Why nothing changes. Only with `--reviewed`. |
| `--release` | `r<N>` or `r<N>.<M>` | none | One release of a confirmed series. |

**Reads.** `.sentinel/state/traceability_graph.json`; with `--reviewed`, `state.json`.

**Writes.** `3_deliverables/traceability/traceability_matrix.md` and `3_deliverables/traceability/traceability_graph.md`. With `--reviewed`: `review_status: reviewed` on each flagged edge of the graph, the review (date and reason) in `state.json#suspicious_trace_links`, and the `/health` report.

**Refuses when.** Only the common gates. With `--reviewed`: no semantic change waits for review (`No semantic change is waiting for review`), or the id is not the one `/health` names (exit 3, with the right id in the next step); `--reason` without `--reviewed` (exit 3); `--reviewed` with `--release` (exit 3). `/trace` takes no `--change` (exit 2).

**You get.** The graph, and the `matrix` and `mermaid` paths. With `--reviewed`: `event_id` (the id `/health` names: `EVT-nnn` after a project `/sync`, `CHG-nnn` in a change), `reviewed_links`, `at`, `reason` and the `health` verdict after the review. When several `/sync` notes flagged links, the review takes the oldest pending one and `/health` then names the next (`suspicious_trace_links` keeps the oldest, `suspicious_trace_links_queue` the later ones).

**Next step.** `/health` or `/validate`. After `--reviewed`, continue with `/next`.

**See also.** [Traceability and memory](17-traceability-and-memory.md).

## `health`

**Ask it like this.** Tell the assistant: "Is the project healthy? What changed since the backlog was made?"

**What it does.** Runs deterministic health checks and sets the project's health to `CLEAN` or `DIRTY`. `DIRTY` means a finding that blocks (orphan stories and criteria, open blocking gaps, metrics without a source, broken graph paths, missing discovery artifacts, and the rest of the 19 listed in [What a health line means](13-when-something-went-wrong.md#what-a-health-line-means-blocks-warns-or-is-pending)). What only waits for a step (an artifact not indexed in memory, a project with nothing loaded yet) is listed under `pending`, does not make it `DIRTY`, and the key is present only then. Warnings include hand edits of governed artifacts, derived artifacts that drifted from their sources (a blocker under `drift_gate.strict`), domain context updated after the backlog, privacy findings, and the needs-context signal.

A metric in a raw source (`1_sources`) stops counting once every `GAP-METRIC-SOURCE` gap is `CLOSED`, because the raw file itself never changes. A change request with a figure asks its own `GAP-METRIC-SOURCE` in the change's `gaps.md`; once it is closed with `/resolve-gaps PROJECT_ID --change CHG-NNN`, that request stops counting. Known limit: once the project's `GAP-METRIC-SOURCE` is closed, a figure that arrives later in client evidence (a `/sync` of new minutes) is not checked again; `/sync` lists the gap under `closed_gaps_detected_again`, so ask for that figure's source yourself.

A `DIRTY` verdict holds until its cause is fixed. Every command that writes stores the freshly computed verdict, so the value in `state.json` is never older than the last command; `/status`, `/next`, `/validate` and the guards compute it again on their own and read the same result.

A hand-edit warning survives the next commands. Before a mutating command runs, Sentinel copies each hand-edited governed file to `.sentinel/cache/hand_edits/<timestamp>-<command>/`. If the command leaves the file alone, the copy is dropped and the warning stays. If the command changes the file, it prints a `sentinel warning:` line naming the copy, and `/health` keeps warning until you delete the copy.

**Type.** Read-only (it writes its own report).

**Use it when.** Before a handoff, after a manual change, or when `/backlog` refuses with `DIRTY`.

**Syntax.**

```text
/health ALTA_PROV
python -m sentinel /health ALTA_PROV
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--release` | `rN` | none | The health of one release of a confirmed series, computed on its copy. It agrees with `/status --release rN` and `/validate --release rN`; project-only checks (the memory index) do not apply. A release is ready to deliver when it is `CLEAN`. MCP: `sentinel_health(project_id, release)`. |

**Reads.** The graph, the workspace Markdown, memory, the checksum snapshot.

**Writes.** `2_work/health/health_report.md` and `health_report.json`; `health` in `state.json`.

**Refuses when.** Only the common gates. A `DIRTY` verdict exits 0.

**You get.** `verdict` (`CLEAN` or `DIRTY`), `findings`, `warnings`, `pending` (only when something waits), the memory backend and `needs_context_gate`. In a Spanish workspace the texts of `findings`, `warnings` and `pending` are in Spanish; the keys do not change.

**Next step.** Fix each finding through its owning command; `/next` and the `/backlog` refusal give the list in order:

| Finding | Fix |
|---|---|
| `NOTE-003 is not indexed in memory.` (a `pending` line, it does not block) | `/reindex ALTA_PROV` |
| `Blocking gaps remain open.` | `/gaps --id GAP-CHG-... --disposition accepted\|rejected` for a late change, else `/resolve-gaps` |
| `Open implementation feedback blocks DoD for US-003 (2).` | `/implementation-feedback` with the same ids and `status: resolved` |
| `Backlog contains Stale stories after source changes: US-001.` | `/story-status ALTA_PROV --story US-001 --set Draft` after reviewing the story |
| `Knowledge changed after downstream artifacts were generated ...` | The commands it names, in order (`/brief`, `/specs`, `/backlog`) |
| `Semantic change may invalidate downstream trace links for EVT-006; ...` | Regenerate (`/brief`, `/specs`, `/backlog`), or `/trace ALTA_PROV --reviewed EVT-006` when nothing downstream changes |
| `US-002 points to a path that does not exist: 3_deliverables/backlog/US-002.md.` (a deleted story file) | Run `/backlog ALTA_PROV`: it regenerates the story file, with its status, past this `DIRTY` when missing story files are the only finding ([details](13-when-something-went-wrong.md#a-file-was-deleted-or-is-corrupted)) |

A hand-edit warning means: revert the edit, or carry the change through the owning command or `/sync`. For a kept copy, do that with the text in the copy, then delete the copy.

**See also.** skill `sentinel-health`.

## `validate`

**Ask it like this.** Tell the assistant: "Check that the project is consistent and complete."

**What it does.** Validates workspace structure and graph integrity: required files, id prefixes and duplicates, missing paths and edges, expected sections, structured citations, and on a brief v2 its marks, forbidden values, anchors and cross-consistency. It also reports non-blocking quality signals (requirement quality, semantic quality, cross-artifact consistency, ISO 29148 coverage) that never change the verdict.

**`VALID` is not "healthy".** `VALID` says the artifacts are well formed. A blocker that `/health` lists (open blocking questions, a `Stale` story, a semantic change waiting for review) does not change the verdict, but `/validate` does not hide it: the field `health_blockers` lists each one with its next step, and each one is also the first entry of `warnings`. Real result of a project right after `/ingest` (abridged):

```json
{
  "verdict": "VALID",
  "health_blockers": [
    { "finding": "Blocking gaps remain open.", "next_step": "/resolve-gaps ALTA_PROV --source ANSWERS" }
  ],
  "warnings": ["/health lists a blocker: Blocking gaps remain open. Next step: /resolve-gaps ALTA_PROV --source ANSWERS.", "..."]
}
```

With a story set to `Stale` the blocker is `Backlog contains Stale stories after source changes: US-001.` and its next step `/story-status ALTA_PROV --story US-001 --set Draft`. `health_blockers` is `[]` when `/health` is `CLEAN`. `/validate --change` does not carry the field. A node not yet indexed is not a blocker: it is one extra warning, `pending: NOTE-003 is not indexed in memory. Next step: /reindex ALTA_PROV.` (Spanish workspace: `pendiente: ...`). `health_blockers[].finding`, the warnings and the next steps are in the language of the workspace.

**Type.** Read-only. Takes `--release` or `--change`.

**Use it when.** Before a handoff or a release review.

**Syntax.**

```text
/validate ALTA_PROV
/validate ALTA_PROV --release r1
/validate ALTA_PROV --override override.json
/validate ALTA_PROV --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--override` | a JSON file | none | Cited `DEC-*` decisions to proceed despite an `INVALID` verdict or warnings. Recorded under `.sentinel/state/gate_overrides`; the verdict stays as it is. |
| `--release` | `r<N>` or `r<N>.<M>` | none | One release of a confirmed series. |
| `--change` | `CHG-NNN` | none | Validate that change only, with four checks. Details below. |

**`--change` in detail.**

- `unit_citations` (each unit cites the change brief and points at a current requirement row of the change), `preserved_pass_to_pass` (each `UNCHANGED` row is a pass-to-pass criterion in the stories), `rows_have_surfaces` (every row names surfaces of the border) and `stories_inside_border` (each story stays inside the border).
- A check whose artifact does not exist yet shows `SKIP`.
- A change with a confirmed series has a fifth check, `release_series`: the series is current, its release briefs pass integrity, and no unit of the change is owned by two releases or by none.
- A check `decided_values` appears only when a value that a decision overruled still stands in the requirement rows, the specs, the PRD, the stories or the test cases. It fails (`INVALID`) and names the element, the losing value and the files; the files that cannot be regenerated by themselves (a closed release, a story already Done or under way) come as a `warnings` entry to review. The detection is by number, also in words for round quantities (`five million`, `cinco millones`); a paraphrase with no number is not detected.
- The result has `verdict` (`VALID` or `INVALID`), `findings`, `checks` and the escalation `warnings`.
- It does not combine with `--release` (exit 3).

Real result of `/validate` on a change whose `BR-02` statement kept the request's value (abridged: the other four checks are `PASS`, and the `detail` of the check repeats the finding):

```text
$ python -m sentinel /validate ALTA_PROV --change CHG-001
[exit 5]
```

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "verdict": "INVALID",
  "findings": [
    "4_changes/CHG-001/3_deliverables/brief/requirements.md, 4_changes/CHG-001/3_deliverables/prd/prd.md, 4_changes/CHG-001/3_deliverables/specs/specs.md, 4_changes/CHG-001/3_deliverables/specs/units/SPEC-U-003.md, 4_changes/CHG-001/3_deliverables/tests/TC-003.md, 3_deliverables/backlog/US-003.md still says 5,000,000, which decision GAP-DIS-23156935 gave up (the value in force is 1,000,000): it comes from BR-02, Decision 1. Next step: /extract ALTA_PROV --change CHG-001 --proposals <proposals> — propose BR-02, Decision 1 again with the value in force (each element); then, in this order: /extract ALTA_PROV --change CHG-001 --confirm all → /brief ALTA_PROV --change CHG-001 → /export ALTA_PROV --artifact brief --change CHG-001 --final → /specs ALTA_PROV --change CHG-001 → /backlog ALTA_PROV --change CHG-001 → /quality ALTA_PROV --change CHG-001 (/next --change guides you)."
  ],
  "checks": [
    {
      "id": "decided_values",
      "status": "FAIL",
      "detail": "(the same text as the finding)"
    }
  ],
  "warnings": []
}
```

`/next --change CHG-001` on the same workspace does not hide it. It sends you to the command that names the fix:

```text
$ python -m sentinel /next ALTA_PROV --change CHG-001
```

```json
{
  "project_id": "ALTA_PROV",
  "change_id": "CHG-001",
  "key": "validate",
  "title": "Validate the change",
  "text": "/extract ALTA_PROV --change CHG-001 --proposals <proposals> — propose BR-02, Decision 1 again with the value in force (each element); then, in this order: /extract ALTA_PROV --change CHG-001 --confirm all → /brief ALTA_PROV --change CHG-001 → /export ALTA_PROV --artifact brief --change CHG-001 --final → /specs ALTA_PROV --change CHG-001 → /backlog ALTA_PROV --change CHG-001 → /quality ALTA_PROV --change CHG-001 (/next --change guides you).",
  "command": "/extract ALTA_PROV --change CHG-001 --proposals PATH",
  "skill": "sentinel-discovery §Extraction of a change",
  "warnings": []
}
```

On a project with a series, a plain `/validate` also reports the series' sync findings and each release's integrity.

**Reads.** The whole workspace.

**Writes.** Nothing besides the audit trail every project command adds, except `.sentinel/state/gate_overrides` and a traceability refresh with `--override`.

**Refuses when.** Verdict not `VALID` → exit 5 (the result is still printed). A workspace that only has `/init` is `VALID` with exit 0 and one warning, `nothing_generated_yet: the workspace was just created and holds nothing to validate yet. Next step: /ingest PROJECT_ID --source PATH.`; it is not an error, it says nothing is there yet. `--override` with nothing to override → exit 3. With `--change`: `INVALID` → exit 5; an unknown change → exit 4; a plain `/validate` in a workspace that only has changes → exit 4, naming the change to use.

**You get.** `verdict` (`VALID` or `INVALID`), `findings`, `warnings` and the quality blocks. A brief that carries no `Evidence:` marker says so (`project-brief.md carries no evidence markers (`Evidence:`); its claims cite the source with `[[...]]`.`) rather than calling a closed brief scaffolding; with pending markers it keeps the scaffolding sentence. The warning that `/health` lists a blocker, and its steps, are written in the language of the workspace. In `semantic_quality`, `pending_markers` is the number of blocking marks and `deferred_markers` the number of domain marks. They are counted as `/export --final` counts them (see [`export`](#export)).

On a brief v2 with a backlog, `cross_artifact_consistency` also warns about each build item `C-NN` of §9.1 that no story covers (check `build_items_to_stories`). A story covers an item when its statement shares at least two key words with it (one, when the item has only one). Only confirmed answers written in EARS become stories, so give a confirmed EARS answer for that item, then run `/specs` and `/backlog` again. The warning never changes the verdict.

**Next step.** Fix the findings, or record a cited override; then `/status`.

**See also.** skill `sentinel-health`.

## `status`

**Ask it like this.** Tell the assistant: "Where does the project stand?"

**What it does.** Says whether the workspace is ready to build and what to do next.

**Type.** Read-only. Takes `--release` or `--change`.

**Use it when.** Any time you want to know where the project stands.

**Syntax.**

```text
/status ALTA_PROV
/status ALTA_PROV --full
/status ALTA_PROV --release r1
/status ALTA_PROV --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--full` | flag | off | Add the detailed dump: maturity metrics, development readiness, assumptions, knowledge ledger, story gates, backlog rollup, and `last_event_id`, the id of the last project `/resolve-gaps` or `/sync` event (`last_change_id` was removed in 0.51.0; it is `null` until the first project `/resolve-gaps` or `/sync` event). Changes, `/story-status`, `/refine-backlog` and `/implementation-feedback` do not move it. |
| `--release` | `r<N>` or `r<N>.<M>` | none | The verdict for one release. A release that depends on an unclosed release is `NOT_READY`, with the dependency named. |
| `--change` | `CHG-NNN` | none | Show only that change: its round, whether the border is confirmed (`border_confirmed`), gap counts, `next_action`, the sources by role, the `crosses` block (for each of the three cross-reads. Details below. |

**`--change` in detail.**

- `done`, `waived`, `stale`, `missing` or `no_aplica`, with the counts per tag) escalation `warnings` and what Sentinel needs to call the change ready: `verdict` (the same `READY`, `READY_WITH_WARNINGS` or `NOT_READY` as the project, with `blockers`, `warnings`, the `deferred` open questions by class and the gates of gaps, extraction, cross-reads, deferred items and verification), `reading_plan` (`text`, for example `lote 1 de 1`), `verification` (the last run, with `differs`), `health` (computed at that moment, never read from `state.json`) and, when it is `DIRTY`, `health_detail` (why; the lines of the change itself, for example a `Stale` story of the change, come in `warnings`), and `final_export` (the last final export of the change, with `final_export_current` telling whether the brief has changed since).
- It does not combine with `--release` (exit 3).

**Reads.** `state.json` and the workspace artifacts.

**Writes.** Nothing in the workspace besides the audit trail every project command adds (`.sentinel/state/command_log.jsonl`, `.sentinel/state/command_protocol_log.md`, `last_command` in `state.json`).

**Refuses when.** Only the common gates. A `NOT_READY` verdict exits 0. `--change` with `--release` → exit 3; an unknown change → exit 4.

**You get.**

- `verdict`: `READY` (nothing blocks and every check ran), `READY_WITH_WARNINGS` (nothing blocks, but there are warnings or checks that could not run) or `NOT_READY` (a blocking gap is open, discovery has not run, a strict gate blocks, or the brief v2 says "Ready to build: no"), with `blockers`, `warnings`, `partial_coverage` and `gate_matrix`. In a workspace that only has changes, the blockers list each pending change with its step (for example `CHG-001: scope. Cerrar el borde del cambio.`; never "Discovery has not run"), and a change that is done adds no warning: `done` already means every element of the request is extracted (its coverage, "N of N", is in the change's step) and every preserved surface has its UNCHANGED row.
- `health` (`CLEAN` or `DIRTY`, computed at that moment) and, only when something waits for a step, `pending` (a list of lines such as `NOTE-003 is not indexed in memory.` or `Nothing has been ingested yet. Run /ingest ALTA_PROV --source PATH.`; it never makes health `DIRTY`). `next_step` is always the text; the object is `next_action`.
- A file in `1_sources/` that Sentinel does not read (a PDF, an image) adds a warning to the `verdict`, `Not loaded: FILE ...`, with the way out (convert it to `.md`); it never blocks.
- The `verdict` counts what health blocks: `blockers` and `gate_matrix` get one blocker per fix of a blocking finding and a row `{"gate": "health", "blocks": true}` only then; a strict drift is one blocker in the `drift` row. A verdict `READY` never sits next to health `DIRTY`.
- `ready_to_build`: the brief v2's own "Ready to build" line and whether it says yes (`null` for a v1 brief). The verdict never says ready while the brief says no.
- `gap_counts`, `maturity_score`, the `sources` summary.
- `next_step` and `next_action` (`key`, `title`, `text`, `command`).
- `changes`, when the workspace has changes: one entry per change with its own `next_step` and its escalation `warnings`. A workspace that only holds changes is never told to regenerate a project backlog it would refuse. In a workspace that only has changes, `next_action` is the first pending change's step; when every change is closed it is *Open a new change* (key `ingest`, command `/ingest PROJECT_ID --source PATH --change`), never a step on a closed change.

**Next step.** Run the command in `next_action`. On a brief v2 project whose settings are not confirmed, it is *Confirm the brief settings*, with a suggested `/brief PROJECT_ID --profile ... --genesis ...` whose values come from the raw input (check them first).

**See also.** [`next`](#next) · [Dashboard](06-deliver-and-follow.md).

## `next`

**Ask it like this.** Tell the assistant: "What do I do next?"

**What it does.** Prints only the next step: the same decision as `next_action` in `/status`, so the two never disagree.

**Type.** Read-only. Takes `--release` or `--change`.

**Use it when.** You do not know what to do now.

**Syntax.**

```text
/next ALTA_PROV
/next ALTA_PROV --release r1
/next ALTA_PROV --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--release` | `r<N>` or `r<N>.<M>` | none | The next step for one release. |
| `--change` | `CHG-NNN` | none | The next step of that change only. The sequence is `scope`, `baseline`, `lenses`, `crosses`, `cross_new_surfaces`, `coherence`, `extract_inventory`, `extract_proposals`, `extract_confirm`, `extract_orphans`, `preserved`, `extract_verify`, `brief`, `requirements`, `consolidate_confirm`, `consolidate`, `export_final`, `specs`, `backlog`, `quality`, `validate`, `close`, `closed` (with a series, `done` for each release to close); the full table is on [page 15](15-flow-step-matrix.md#change-path). Details below. |

**`--change` in detail.**

- `crosses` asks for the three cross-reads of the request (against the baseline with `/harvest --change`, against the design and against itself with `/cross`, each recorded or waived with a reason; the design one does not apply with no prototype) and stays until none is missing or stale; `cross_new_surfaces` asks for a decision (`/cross --accept-new` or `--decline-new`) on each candidate new surface.
- Both come before the request is inventoried.
- The extraction steps come from the coverage of the request: `extract_inventory` until `/extract` has inventoried it (or again when it changed), `extract_proposals` while elements have no proposal, `extract_confirm` while proposals wait for the BA, `preserved` while a preserved surface has no UNCHANGED row; `done` has an empty `command` and needs full coverage; it never reaches the PRD.
- With a confirmed series the `specs`, `backlog` and `done` steps name the release: `/specs P --change CHG --release rN`, `/backlog P --change CHG --release rN`, then `/split P --change CHG --close rN`, one open release after another; a closed release is never asked for again and the `done` of the change comes when all are closed.
- A unit added later whose release is already closed is named under `series_closed_units`, with the `/split --move` that sends it to the open release. With every release closed, `/next --change` (same key) and `/validate` ask for a new release (`/split --propose`).
- `close` comes when the pieces of the change are up to date: it proposes `/change PROJECT --close CHG-NNN --by "..."`. Replace `"..."` with the real name: the command with the placeholder is refused (exit 3). After the close the step is `closed`, with an empty `command`, and the change is read-only.
- It does not combine with `--release` (exit 3).

**Reads.** The same as `/status`.

**Writes.** Nothing in the workspace besides the audit trail every project command adds (`.sentinel/state/command_log.jsonl`, `.sentinel/state/command_protocol_log.md`, `last_command` in `state.json`).

**Refuses when.** Only the common gates. `--change` with `--release` → exit 3; an unknown change → exit 4.

**You get.** `key`, `title`, `text` and the `command` to run. No step carries the placeholder `PROJECT_ID` or an alternative with a pipe (`a|b`): each names the real command. A note that `/sync` stored without changing anything is named here until the next `/sync`, and a semantic-change review stays until `/trace --reviewed EVT-nnn` (or a confirmed answer that names that change, applied and regenerated). The steps, in the order they are checked:

| Key | When | Command |
|---|---|---|
| `ingest` | Nothing ingested yet | `/ingest` |
| `brief_settings` | Brief v2 settings not confirmed | `/brief --profile ... --genesis ...` |
| `resolve_blocking` | A blocking gap is open (the text says so when an assumption is registered for it, and how to confirm it yourself). When a `GAP-CHG` is among them, the step is *Confirm a late change* and names it | `/resolve-gaps`, or `/gaps --id GAP-CHG-x --disposition accepted\|rejected` (`rejected` also needs `--reason`) |
| `hand_edit` | A registered file in `1_sources/` was edited, or a library version arrived: the new row is a candidate version of the old one and waits for confirmation | `/sources PROJECT_ID --id F-OLD --superseded-by F-NEW` (or revert the file) |
| `release_closed` | `/next --release rN` on a closed release of a project | `/status PROJECT_ID --release rN` |
| `fix_brief` | `/brief` stopped the phase close | `/brief` |
| `brief_missing` | Past `/brief` but the brief file is gone | `/brief` |
| `health` | A finding blocks (health is `DIRTY`), or a change still waits for its downstream artifacts to be regenerated (`/backlog`, `/quality` and `/refine-backlog` would refuse). The text opens with *Health is DIRTY, so /backlog, /quality and /refine-backlog refuse until this is done.* or, when every finding is one that `/backlog` clears itself (a stale story, or a deleted story file that `/backlog` writes again), with *Health is DIRTY, but only with what /backlog clears itself: /backlog runs now; /quality and /refine-backlog wait until it finishes.* It lists each finding with its fix, in order, the same list as the `/backlog` refusal, in the language of the workspace; the title names the first one (for example *Regenerate what the change made stale*, *Review the Stale stories*, *Review the semantic change*) | The first fix, for example `/specs`, `/story-status ... --set Draft`, `/trace ... --reviewed EVT-NNN` or `/reindex`. `/health` only when nothing explains `DIRTY` any more |
| `specs` / `fix_specs` | The brief is compiled and nothing blocks (it no longer repeats `/resolve-gaps`) / specs below the threshold | `/specs` |
| `backlog` / `quality` / `handoff` | No stories yet / stories not checked / quality done | `/backlog` / `/quality` / `/validate`, then `/export` and `/story-status` |
| `resolve_gaps` | Only non-blocking gaps left | `/resolve-gaps`, or move on with `/brief` then `/specs` |
| `brief` | No gap left open and no brief yet (or, on a request with ids, the brief was compiled before the extraction) | `/brief` |
| `crosses` | The request writes element ids (RN-, CA-, HU-, PD-), the project has no specs yet, its brief is v2 and a cross-read is missing; with a baseline loaded and no harvest it asks `/harvest` first | `/cross --kind KIND --claims PATH` |
| `extract_inventory` / `extract_proposals` / `extract_confirm` | The request has ids; the inventory, the proposals or the confirmation of the extraction is pending (a flagged proposal is confirmed one by one) | `/extract` / `/extract --proposals PATH` / `/extract --confirm all` |
| `extract_orphans` / `extract_verify` | A confirmed row cites an element no longer in the request / a sample of the confirmations waits to be re-read | `/extract --reject-item ID --reason TEXT` / `/extract --verify` |

With `--change`, the keys are the steps of that sequence instead (the `brief` step also comes back when the compiled change brief no longer matches the change's blocking gaps: recompile it); the result also has `change_id` and `warnings`. Without it, a workspace with changes adds a `changes` list, one entry per change with its own next step, and a workspace that only has changes shows the first pending one. The escalation warnings (`several_processes`, `new_actors`, `third_party_contract`) are computed from the border and the rows; the BA decides whether to split the change into releases (`/split P --change CHG-001 --propose`) or keep it as one change, and nothing blocks.

Every next step also carries `needs_input`: the flags of `command` that still hold a placeholder value (`"..."`, `<C-NN>`, the bare words `PATH`, `FILE`, `ARCHIVO`, `ID`, `GAP`, `TEXT` and `TEXTO`, or a choice such as `accepted|rejected`); fill those flags with the real value or the BA's own words before you run the command, because Sentinel refuses a placeholder value in `--reason`, `--ba`, `--tech`, `--evidence` and the `--by` of `/change --close` (only those exact tokens: any other text, one word or many, is accepted).

With `--release rN`, the `text` and the `command` both carry `--release rN` for the commands that take it. A closed release of a project answers `Release rN is closed` (key `release_closed`, command `/status PROJECT_ID --release rN`): it is read-only, so there is nothing to derive (see [`--release rN`](#--release-rn)). `[]` means that no flag carries a placeholder value; it does not mean the command is ready to run as written.

Every next step also carries `skill`: the skill that holds the format and the rules of that command (for `/cross` and `/extract` it names the section, `sentinel-discovery §...`). `/status` shows it in `next_action`; the empty string means the step is not a command to run. When a command is refused, the `next step:` line ends with `(skill: ...)` whenever the text is a command, for example `next step: /resolve-gaps ALTA_PROV --source FILE --change CHG-001 (skill: sentinel-gap-response)`. Load that skill before you retry.

**Next step.** Run that command. On a brief v2 project with unconfirmed settings it is *Confirm the brief settings*, with a suggested `/brief PROJECT_ID --profile ... --genesis ...` whose values come from the raw input (check them first).

**See also.** [`status`](#status).

## `view`

**Ask it like this.** Tell the assistant: "Show me the backlog as a page."

**What it does.** Writes a self-contained, read-only HTML view of one artifact, with navigation, search, pending and gap markers, citation chips and a feedback panel. It never changes the artifact.

**Type.** Read-only (it writes the view). Takes `--release`.

**Use it when.** Reviewing an artifact with a client or team, offline.

**Syntax.**

```text
/view ALTA_PROV --artifact gaps
/view ALTA_PROV --artifact prd --open
/view ALTA_PROV --artifact readiness --theme my-theme.json
/view ALTA_PROV --release r1 --artifact backlog
/view ALTA_PROV --artifact brief --change CHG-001
/view ALTA_PROV --artifact decisiones --change CHG-001
```

**Options.**

| Flag | Values | Default | Meaning |
|---|---|---|---|
| `PROJECT_ID` | id | required | The workspace. |
| `--artifact` | `gaps`, `brief`, `prd`, `specs`, `backlog`, `readiness`, `diagrams`, `release-guide`, `prototype`, `prototype-trace`, `prototype-manual`, `borde`, `decisiones` | required | Which artifact. `readiness` is the build-readiness view; `diagrams` the to-be diagrams of the brief v2; `borde` and `decisiones` are the review views of a change (only with `--change`). |
| `--open` | flag | off | Open the view in the browser. MCP: `open_browser`. |
| `--theme` | a built-in theme name or a path to a local theme JSON | the workspace config theme, else `neutral` | Visual theme. |
| `--release` | `r<N>` or `r<N>.<M>` | none | The artifact of one release. |
| `--change` | `CHG-NNN` | none | The brief, the gaps, the border (`borde`), the decisions (`decisiones`), the diagrams (`diagrams`. Details below. |

**`--change` in detail.**

- the to-be of the change with its as-is, written to `CHG-nnn-diagrams.html`; a component's status comes only from the `Name (new\|extends\|unchanged\|retired)` notation of the deliverable's section 5.1, else `sin dato registrado`) or the prototype (`prototype`, `prototype-manual`, `prototype-trace`) or the series guide (`release-guide`, after `/split --change --confirm`: `CHG-nnn-release-guide.html`) of one change, written to `4_changes/CHG-nnn/3_deliverables/views/CHG-nnn-<artifact>.html`.
- Another artifact is refused.
- A workspace that only has changes refuses a view without it and names the `--change` form (`readiness` is the exception: it works without).

**Reads.** The artifact's Markdown, `state.json`, gaps, assumptions, readiness and the graph.

**Writes.** `3_deliverables/views<artifact>.html` (git-ignored). Comments in the feedback panel stay in the browser; their export uses the `/resolve-gaps` answer shape for gap markers and `/sync --source` for the rest.

**Refuses when.** An unknown theme → exit 3. The artifact has not been generated yet → exit 4 with the next step that makes it (`/prototype PROJECT_ID --inventory`, `--trace --source TRACE.json` or `--manual --source MANUAL.json` for the three prototype views, `/next PROJECT_ID` for the others). `diagrams` without a brief → exit 4 with the next step "Run /brief PROJECT_ID first."; `diagrams` on a workspace that compiles brief v1 → exit 3.

**You get.** The view path.

**Next step.** Bring review feedback back with `/resolve-gaps` or `/sync`.

**See also.** [Artifact views](06-deliver-and-follow.md) · [Themes](20-appendix-customization-team.md) · skill `sentinel-views`.

---

## Migration note for MCP and agent consumers (0.50.0, 0.51.0)

From 0.50.0 only `/ingest --change` numbers `CHG-nnn`. Everything else Sentinel records is an event, numbered `EVT-nnn`, also inside a change: the answers of a change, a refinement of a change, a story marked `Stale` and a delta of acceptance criteria used to take change numbers and no longer do. The keys that carried such an id under a name about a change get a new name. In 0.50.0 the old key came back too, with the same value; 0.51.0 removed it, so only the new key comes out.

| Output | Key to read | Old key (removed in 0.51.0) |
|---|---|---|
| `/resolve-gaps --change`, `sentinel_resolve_gaps` with `change` | `event_id` (`EVT-nnn`; `change_id` is still the change) | `resolution_id` |
| `/refine-backlog`, with or without `--change`, and `sentinel_refine_backlog` | `event_id` | `refinement_id` |
| `/status --full`, `sentinel_status` with `full=true` | `last_event_id` | `last_change_id` |

- Read the new keys. From 0.51.0 the old keys are gone: the key is missing. A script that indexes it directly (`data["last_change_id"]`) fails with `KeyError`; one that reads it with a default (`data.get("last_change_id")`, `jq .last_change_id`) gets `None`/`null`. Either way, read `event_id` / `last_event_id`.
- Do not tell a change from an event by the prefix of an id: before 0.50.0 `resolution_id` and `refinement_id` held `CHG-nnn` ids that were events. The change is `change_id`, or the list of `/status`.
- `last_event_id` is the last project `/resolve-gaps` or `/sync` event, not every event: changes, `/story-status`, `/refine-backlog` and `/implementation-feedback` do not move it. It is `null` until the first project `/resolve-gaps` or `/sync` event.
- The keys renamed in 0.43.0 and 0.44.0 (`event_id` of `/sync`, the project `/resolve-gaps`, `/story-status`, `/implementation-feedback` and `/trace --reviewed`) stay as they are: no old name comes back for them.
- A workspace written before 0.50.0 keeps the `CHG-nnn` ids its events took then. It stays `VALID`, nothing is renumbered, a pending link marked with an old id is still reviewed with `/trace --reviewed CHG-nnn`, and the next change takes the number after the highest `CHG-nnn` already used: no number is reused.

## Where to go next

- [Start here](00-user-guide.md): pick a starting point and a destination.
- [What each step produces](14-what-each-step-produces.md): what every generated file is and who reads it.
- [How you type commands on each tool](02-install.md#how-you-type-commands-on-each-tool): how each chat tool turns a message into a command.
- [Skills catalog](18-appendix-integrations.md): the skills that write the JSON inputs for `--source`.
- [Traceability and memory](17-traceability-and-memory.md): the graph, retrieval and context packs.

## Intent map

Use this when you know what you want but not the command. Commands are in chat form; add the project id and, in Codex or with the plugin, the `sentinel ` prefix. A few option values are Spanish words (`pedido`, `linea_de_base`, `diseno_nuevo`, `contradicciones`, `borde`, `decisiones`, `construccion`); type them as written, and see the [glossary](01-what-is-ignite-sentinel.md#glossary) for what they mean. Agents: this table is the canonical intent-to-command map. About 90 intents, grouped by stage.

### Start and discover

| You say | Run | Notes |
|---|---|---|
| "Is Sentinel working on this machine?" | `/doctor` | Full check in a clone, runtime check elsewhere (plugin, wheel, `.pyz`). `WARN` on LanceDB is healthy. With the Claude Code plugin, type `sentinel /doctor`: a bare `/doctor` is Claude Code's own diagnostic. In a Claude Code clone, if `/doctor` runs Claude Code's diagnostic, send `/sentinel /doctor`. |
| "I have these documents, where do I start?" | `sentinel-intake-triage` skill (entry check), then the first step it names | The skill classifies what you hold (request, baseline, earlier plan, design, domains, people's answers) and proposes a starting point from the [flow matrix](15-flow-step-matrix.md); nothing runs until you confirm. |
| "I got a pile of requests, how many projects is this?" | `sentinel-intake-triage` skill, then `/init` | Groups requests by theme before any project exists. |
| "I have a new client requirement in this file" | `/init` → `/ingest --source FILE` → `/brief --profile ... --genesis ...` → `/next` | `gaps.md` is ready after `/ingest`. Confirm the brief settings right after the first `/ingest`; `/next` asks for it and suggests values. In a Claude Code clone, if `/init` starts Claude Code's own setup, send `/sentinel /init`. |
| "Start ALTA_PROV for the client COMPRAS" | `/init --client COMPRAS` | The project goes in `workspaces/COMPRAS/projects/ALTA_PROV/`; every later command takes only the project id. Without `--client` it goes under `_own`. |
| "I have a 0.5x workspace" / "Sentinel says this workspace uses the 0.5x layout" | `/migrate` → read `2_work/migration_report.md` → `/migrate --apply` | Dry run first: it writes only the report. `--apply` backs up first, moves every file once, keeps every id and every old source path as an alias, and the memory is rebuilt (`/reindex --full`). Until then only `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next` run. See [`migrate`](#migrate). |
| "Keep the older v1 brief on this new project" | `/init --brief-version 1` | New projects get the brief v2. Switch an existing project with `/brief --brief-version N`; `/init` on an existing workspace does not change it. |
| "The client sent a new version of the main requirement" | `/ingest --source FILE --replace` | Replaces the primary requirement on purpose: gaps are rebuilt, answered ones open again, and the result lists the saved answer files to re-apply with `/resolve-gaps`. Without `--replace` a second `/ingest` is refused; to add a file instead, use `/sync --source FILE`. |
| "Set up the brief for a new screen-based system" | `/brief` → `/brief --profile UI --genesis greenfield` | Required once on a new project, right after the first `/ingest`. If skipped, see [what happens](03-first-project.md#if-you-skip-the-brief-settings). |
| "I want better memory search" / "turn on semantic memory" | `/setup --semantic-memory` | Your agent runs it at your request, never on its own; it is the one download Sentinel makes, one pinned model with every file's sha256 checked. Offline: `--offline-from FOLDER`; check: `--status`. Needs the `memory-semantic` extra first (it names the pip command). See [`/setup`](#setup). |
| "What is still missing?" | `/status` or `/gaps` | `/status` gives the verdict and counts; `/status --full` adds the detailed dump (maturity metrics, readiness, assumptions, story gates). |
| "Which questions should I ask first?" | `/gaps --top 5` | Writes `gap_round.md`, a planning aid for you. |
| "Give me an interview script for the client" | `/export --artifact gaps --format interview` | Plain questions for the client, grouped by owner (by topic until stakeholders are registered). It holds every gap that is not closed, not only the round of `/gaps --top`; trim it if you want to ask fewer. Send this, not `gaps.md`. |
| "This person owns billing questions" | `/stakeholders --add --name NAME --domain DOMAIN` | List with plain `/stakeholders`. |
| "Read the existing codebase" | `sentinel-brownfield-harvest` skill → `/harvest --source harvest.md` | Tags `[HECHO repo:file]` / `[FACT ...]`, `[INFERIDO]` / `[INFERRED]`, and others. |
| "We have an HTML prototype" | `/sync --source FILE` (or `/ingest` if it is the first material) → `/prototype --inventory` → `/prototype --trace --source trace.json` | Traces are written with `sentinel-prototype-trace`. |
| "My prototype is built with JavaScript" / "the prototype is in Figma" (a change) | Ask the BA for a readable render or transcript, then `/sources --load RENDER --role diseno_nuevo --change CHG-nnn --derived-from F-NN` → `/cross --change CHG-nnn --kind diseno --claims FILE` → `/prototype --inventory --change CHG-nnn` | The render is a derived source of the prototype `F-NN`: quotes verify against it and `crosses.md` shows its origin. The manual and the technical backing of that prototype are `/prototype --manual\|--trace --change CHG-nnn`. |
| "The baseline is only documentation" / "nobody read the code" (a change) | `/sources --load DOC --role linea_de_base --change CHG-nnn --reliability documental` → `/harvest --source HARVEST.md --change CHG-nnn` | What the documents do not mention reads "not found in a partial baseline: confirm" and is asked once, as a new-surface candidate: `/cross --change CHG-nnn --accept-new` or `--decline-new`. |
| "Write a user manual from the prototype" | `/prototype --manual --source manual.json` | Written with `sentinel-prototype-manual`. |

### Deepen discovery

| You say | Run | Notes |
|---|---|---|
| "Find the gaps the checklist missed" | `/annotate --source analysis.json` | `origin: agent`; each gap quotes the source. |
| "Run a pre-mortem / stress-test it" | `/challenge --source findings.json` | `origin: challenge`. |
| "Check it lens by lens against domain context" | `/scrutinize --source scrutiny.json` | `--lens LENS` accepts the findings of one lens only. `--mode implementability-probe` or `--mode anchors` for the other passes. |
| "We will proceed on this assumption" | `/assume --source assumptions.json` | Owner, risk, uncertainty, cited basis. |
| "That agent gap is irrelevant" | `/gaps --id GAP-X --disposition irrelevant --reason TEXT` | Also `accepted`, and `rejected` (which needs `--reason` too). Only for gaps an agent pass raised; it records your call for the false-alarm metrics and does not close the gap. To take a blocking gap out of the way, close it with `/resolve-gaps` (for example `Decision status: not applicable`). |
| "Is the brief enough to start building?" | `/self-review --sufficiency --source sufficiency.json` | Needs only the brief. |
| "Do the brief's sections contradict each other?" | `/self-review --crosses --source crosses.json` | |

### Answers, context and change

| You say | Run | Notes |
|---|---|---|
| "I received client answers" | `/resolve-gaps --source FILE` → `/maturity` → `/status` | Closes only confirmed answers; the v2 brief recompiles. |
| "Ask Technology for their input" | `/context-request --domain technology` | Also `design`, `quality`, `frontend`, `backend`. |
| "Technology answered CTX-001" | `/sync --source FILE` (the file's text names `CTX-001`) → `/context-request --id CTX-001 --status closed --reason TEXT` | `/sync` marks the request `answered` only when the id is in the file; the `--note` is not read for it. Otherwise run `/context-request --id CTX-001 --status answered` first: an `active` request cannot be closed. |
| "Here are meeting notes / an email with changes" | `/sync --source FILE --note TEXT` → `/health` | Traced change, not silent scope creep. |
| "Metabolize this raw mail thread" | `/sync --digest --source FILE` | Proposes cited impacts without applying them. |
| "This note reverses what we confirmed" | `/sync --source NOTE --analysis FILE` → `/gaps --id GAP-CHG-x --disposition accepted\|rejected` | The agent writes the cited analysis (skill `sentinel-sync`); prose alone never reopens anything. `rejected` needs `--reason TEXT`. |
| "Pick up the files I dropped into the project" | `/sync` | Autonomous scan of `1_sources/` only: each file is registered where it is, with the kind of its folder. A file at the root of `1_sources/` registers as `unsorted` and `/next` asks for its kind. |
| "This file on my disk is the API contract" / "load this minutes file" | `/sync --source FILE --kind technology` (or `meetings`, `conversations`, ...) | A file from outside the workspace needs `--kind`: Sentinel copies it once into `1_sources/<kind>/`. Without `--kind` it is refused with the list of kinds. Dropping the file into the kind folder and running `/sync` does the same with no copy. |
| "That file is meeting minutes, not unsorted" / "I put it in the wrong folder" | `/sources --id F-NN --kind meetings` | Moves the file into the kind folder, updates the row and keeps the old path as an alias. |
| "I have a mature brief for a new project" (numbered rules, criteria, stories or decisions written with an id; before specs; brief v2) | `/cross --kind diseno\|contradicciones --claims FILE` → `/extract` → `--proposals FILE` → `--confirm SECTION\|all` → `/brief` | The same cross-reads and element-by-element extraction as a change, on the request of the project (no `--change`). Nothing is rewritten: each element is quoted and you confirm. Flagged items are confirmed one by one with `--confirm-item ID`; the brief transcribes what you confirmed. A request without ids does not see any of this; `/next` names each step. |
| "This is a change or new feature on something that already exists" | `/ingest --source NOTE --change` → `/resolve-gaps --source ANSWERS --change CHG-nnn` → `/gaps --change CHG-nnn` | Opens a change (`CHG-nnn`) with a short scope round and never touches the project's artifacts. Answer `GAP-SCOPE` with a `Borde:` block (one line per surface: `zona \| tipo \| nombre`) to open the review round. `/brief --change CHG-nnn` compiles the change's brief (then `/view` or `/export` with the same `--change`); specs and backlog come later. Walkthrough: [Scenario 11](12-scenarios-change.md#scenario-11-a-change-on-something-that-already-exists). |
| "This document is the request / the system as it is today / the prototype of the new design" | `/sources --load FILE --role pedido\|linea_de_base\|plan_previo\|diseno_nuevo --change CHG-nnn` | `--id F-NN --role ROLE` corrects a role. `--change CHG-nnn --no-baseline --reason TEXT` when nothing is built yet. Only a `linea_de_base` source can close a question by the baseline. |
| "Cross the request with the prototype" / "with itself" / "with the existing system" | `/cross --change CHG-nnn --kind diseno\|contradicciones --claims FILE`; the existing system is `/harvest --change CHG-nnn` | Every claim quotes the request and the design word for word. Divergences and contradictions open blocking questions. Nothing found: one `[SIN HALLAZGOS]` claim. Not applicable: `--skip --reason TEXT`. `/next --change` asks for all three. |
| "The harvest lists something that does not exist yet" | `/cross --change CHG-nnn --accept-new NEW-ID --type TYPE --name NAME` or `--decline-new NEW-ID --reason TEXT` | Decides each candidate new surface. A design-only question (`GAP-SED-…`) is accepted the same way. |
| "A new version of the request arrived for the change" | `/sync --change CHG-nnn --source FILE --role pedido --supersedes F-NN` → `/cross --change CHG-nnn --kind diseno --claims FILE --delta` | Say which row it replaces: that is your confirmation. Without `--supersedes` the file stays a candidate and `/next --change` names `/sources --id F-OLD --superseded-by F-NEW`. Sentinel carries the claims whose quote is still literal, with their questions and answers, writes `4_changes/CHG-nnn/2_work/sync_report.md` and asks only for what it touched. Without `--source`, `/sync --change CHG-nnn` scans the shared role folders for files not yet registered (it skips those of another change): confirm with the BA which change they belong to. |
| "Challenge the change" / "scrutinize the change" / "find what the change misses" | `/challenge --change CHG-nnn --source FILE`; `/scrutinize --change CHG-nnn --source FILE`; `/annotate --change CHG-nnn --source FILE` | The quotable text is the change's own (request, answers, brief, baseline and design readings). Questions open in `4_changes/CHG-nnn/2_work/gaps.md`; the reports are `challenge_report.md`, `scrutiny_report.md` and `agent_annotation_log.md` in `4_changes/CHG-nnn/2_work`. The probe and anchors modes do not go with `--change`. |
| "Do the lenses of this change agree?" | `/self-review --crosses --change CHG-nnn` → `--source FILE` or `--skip --reason TEXT` | After the cross-reads and the new surfaces, before the extraction. Sentinel writes the lens view and the deterministic checks; the agent reports conflicts and missing counterparts with verbatim quotes. `{"crosses": []}` records a reading that found nothing. |
| "Didn't I already answer this?" | `/gaps --change CHG-nnn --id GAP-X --accept-prior` | A question an earlier decision of the change already answers is born `PRE_DECIDED` and does not block. This confirms it with that decision as it stands now; answering it in `/resolve-gaps` changes it. A memory suggestion or a request already made to Design is not confirmed this way: answer it. |
| "Go through everything the request says" | `/extract --change CHG-nnn` → `--proposals FILE` → `--confirm SECTION\|all` | Inventory, cited proposals, confirmation. What is flagged is confirmed one by one with `--confirm-item ID`. Coverage shows in `/status --change` and `/next --change`. |
| "Record this as an assumption to validate with Design" | `/assume --change CHG-nnn --source FILE` → later `--id ASM-ID --validate\|--invalidate --reason TEXT` | The question closes as `assumed`, counted apart; the verdict warns without blocking. Say who validates and give your words as the reason. Not a decision: the decisions view lists it as "to validate". |
| "Apply the decisions to the brief text" | `/extract --change CHG-nnn --consolidate FILE` → `--confirm-replacement ID` | The assistant writes the new text of each element a closed decision changed, with words of the request and of your answer only; you confirm each replacement. An extension (`Tipo: extension`) is confirmed on its own. |
| "Keep the request text for this element" | `/extract --change CHG-nnn --keep-text ID --gap GAP --reason TEXT` | The element keeps what the request says although a decision touches it; the reason is yours. Refused if the option already keeps the text or takes the element out of the change. |
| "Give me the final consolidated brief" | `/export --artifact brief --change CHG-nnn --final` | Decisions applied with their GAP reference, requirements as the request's literal text, discards only in 6.2, annex `A.decisions`. Refused while an element is pending to consolidate (`/next --change` says `consolidate`). |
| "Generate the change PRD" | `/specs --change CHG-nnn` | Also writes `4_changes/CHG-nnn/3_deliverables/prd/prd.md` from the current final brief; pending (`prd_skipped`) when the final is missing. |
| "Give me the change specs an AI can build from" | `/specs --change CHG-nnn` | `4_changes/CHG-nnn/3_deliverables/specs/specs.md` by functionality: eight blocks per functionality with only registered data and its line citation (`sin dato registrado` when there is none), the traceability table and the preserved behavior. |
| "Slice the change into stories" | `/backlog --change CHG-nnn` | Stories by functionality and Delta (a group over 5 units is split by SPIDR), an enabler per new surface, `source_units` in each story and the plan `4_changes/CHG-nnn/3_deliverables/backlog/SLICE-PLAN.md`. Needs the specs first. |
| "Confirm the extraction on my behalf" | `/extract --change CHG-nnn --confirm all --delegated --note TEXT` | Only when you said so, with your words in `--note`. What is flagged is still confirmed one by one; the delegated ones are listed to review. In an answer file: `Confirmado por: delegación del BA`. |
| "We keep it as one change" | `/sources --change CHG-nnn --keep-single --reason TEXT` | Your decision on the escalation warning; it stops repeating. |
| "The new contract replaces the old one" | `/sources` → `/sources --id F-NN --superseded-by F-MM` | Ask the BA which governs; never assume the newest. |
| "Which source wins for payment rules?" | `/sources --precedence SCOPE --between F-NN,F-MM` | `SCOPE` is one of `business`, `scope`, `stack_to_be`, `behavior`, `api`, `compliance`, `legacy`, `design`, `rule`; another value is refused (exit 3). |
| "This source was withdrawn" | `/sources --id F-NN --retire --reason TEXT --replacement F-MM` | `--replacement` is optional. Its memory rows are marked `retired` and leave the default search; `/sources --id F-NN --current` brings it back. |
| "This source stops governing at the end of the year" | `/sources --id F-NN --expire YYYY-MM-DD` | Add `--topic TOPIC` to expire it for one topic only. |
| "We carried this source into the brief" | `/sources --id F-NN --cell brief/business --mark updated` | `--mark reviewed --reason TEXT` when nothing had to change, `pending` to reopen the cell. `--authority`, `--from` and `--close` set the other row fields. |
| "Write the closing report of the sources" | `/sources --report` | `2_work/sources/closing_report.md`. |
| "Is it ready to move forward?" | `/maturity` → `/status` | `READY_FOR_SPECS` or `BLOCKED`. |
| "What do I do next?" | `/next` | One step, one command. On a new project it first asks for the requirement (`/ingest`), then for the one-time brief settings. |
| "Why did the command refuse?" | `/next`, then [A gate refused](13-when-something-went-wrong.md#a-command-refused) | Read the exit code. |

### Releases, specs and backlog

| You say | Run | Notes |
|---|---|---|
| "Is this too big for one release?" | `/split --assess` | Brief v2 only; nothing is split. |
| "This change is too big for one release" | `/split --assess --change CHG-nnn`, then `/split --propose --source proposal.json --change CHG-nnn` and `/split --confirm --ba NAME --tech TEAM --change CHG-nnn` | The escalation notice offers it. Then "build the specs of r1" and "slice r1 into stories" run `/specs` and `/backlog --change CHG-nnn --release r1`; "close r1" runs `/split --close r1 --change CHG-nnn --evidence PATH --ba NAME --tech TEAM`, and `--move` adjusts the cut. See it with `/view --artifact release-guide --change CHG-nnn`. |
| "Propose how to split it" | `sentinel-release-split` skill → `/split --propose --source proposal.json` | Stored as a proposal. |
| "Confirm the release series" | `/split --confirm --ba NAME --tech TEAM` | Names come from the people, not the agent. |
| "Move this unit to the next release" | `/split --move --unit C-NN --from r1 --to r2 --reason TEXT --ba NAME --tech TEAM` | |
| "Release 1 is done" | `/split --close r1 --evidence FILE --ba NAME --tech TEAM` | Every story of r1 must be Done. |
| "Generate the PRD and specs" | `/specs` → `/validate` | Add `--release rN` inside a series. |
| "Polish the PRD wording with citations" | `/compose --source composition.json` | After `/specs`. |
| "Review the PRD skeptically" | `/self-review --source review.json` | |
| "Prepare the backlog" | `/backlog` → `/backlog-status` → `/quality` → `/trace` → `/health` → `/validate` | `--story-format job` for job stories; `--with-task-seeds` only on request. |
| "Show me the backlog board" | `/backlog-status` | `3_deliverables/backlog/BACKLOG.md`. `--override FILE` records cited decisions to proceed despite the board's warnings. |
| "Move US-001 to Ready / Done" | `/story-status --story US-001 --set Ready --owner NAME` | Done takes `--evidence FILE`. |
| "Reslice these stories" | `/refine-backlog --source refinement.json` | Proposals for BA review. Refused while health is `DIRTY`, for example while implementation feedback is still open. |
| "Refine this change's stories" | `/refine-backlog --source refinement.json --change CHG-nnn` | The proposals cite the change's own text and name stories and units of that change; they open in `4_changes/CHG-nnn/2_work/refinements`. The change's quality audit goes stale: ask for `/quality --change CHG-nnn` again. |
| "Compose the PRD of this change" | `/compose --source composition.json --change CHG-nnn` | After `/specs --change CHG-nnn`; the blocks are kept in `4_changes/CHG-nnn/2_work/compositions` and `/specs --change` writes them back when it regenerates the PRD. |
| "Implementation found a missing dependency" | `/implementation-feedback --source feedback.json` | May open `GAP-FEEDBACK-*`, kept in `2_work/implementation_feedback_gaps.md`, not in `gaps.md`. While a finding that blocks DoD is open, health is `DIRTY` and `/backlog`, `/quality` and `/refine-backlog` refuse. Close it with a new feedback file that gives the same finding `id` with `"status": "resolved"`, then run `/health`. |
| "Score the stories and write test cases" | `/quality` | Needs stories. Refused while health is `DIRTY`. `--override FILE` records cited decisions to proceed despite the audit's warnings. |
| "Check the quality of this change's stories" | `/quality --change CHG-nnn` | Audits only the change's stories into `4_changes/CHG-nnn/3_deliverables/tests`; the verdict stays in the change. A workspace that only holds changes refuses `/quality` without it and names the `--change` form. `/maturity` has no `--change`: in such a workspace it refuses and names `/next --change` and `/status --change`. |

### Review, share and maintain

| You say | Run | Notes |
|---|---|---|
| "Show me what is missing per item and from whom" | `/view --artifact readiness` | Read-only HTML. |
| "Show me the diagrams of the change" | `/view --artifact diagrams --change CHG-nnn` | The to-be diagrams with the as-is; a component's status only when the deliverable says it. Also `prototype`, `prototype-manual`, `prototype-trace` with `--change`. |
| "Show me the brief / PRD / backlog as a page" | `/view --artifact brief` | 13 artifacts: `gaps`, `brief`, `prd`, `specs`, `backlog`, `readiness`, `release-guide`, `prototype`, `prototype-trace`, `prototype-manual`, `diagrams`, `borde`, `decisiones`. `--open` opens it in the browser, `--theme NAME` restyles it, `--release rN` shows one release. |
| "Show me the portfolio dashboard" | `/dashboard` | `--theme NAME` to restyle, `--open` to open it in the browser, `--root PATH` to scan another folder (terminal only). |
| "Export the brief for the client" | `/export --artifact brief --format md` | Stamped draft while marks remain; `--final` refuses then. |
| "Export the PRD for our MDX renderer" | `/export --artifact prd --format mdx` | |
| "Export the request for Technology" | `/export --artifact context-request --domain technology` | `--domain` is required for a context request. |
| "Give me an FAQ of what was decided" | `/export --artifact gaps --format faq` | |
| "Give me something to review the border with the client" | `/export --artifact borde --change CHG-nnn` (also `--artifact decisiones`, `/view --artifact borde\|decisiones --change CHG-nnn`, `--format faq --change CHG-nnn`) | The border explained surface by surface, and the decisions by domain with who decided and the assumptions apart. Always with `--change`. |
| "Is it ready to hand off?" | `/trace` → `/health` → `/validate` → `/status` | Hand off on `CLEAN`, `VALID`, `READY`. |
| "We accept this validation finding on purpose" | `/validate --override decisions.json` | Records cited decisions; the verdict stays. `/backlog-status` and `/quality` take `--override` the same way. |
| "What changed since the backlog was generated?" | `/health` | Names the changed domains. |
| "Give the agent only the context it needs" | `/retrieve --query TEXT --workflow implementation --write-pack` | `--timeline` for what changed and when; `--order recency` for newest first; filters such as `--artifact-type`, `--domain`, `--trace-id` and `--limit N` narrow the result; `--include-history` and `--as-of DATE` look past the current rows (all options in the [command reference](#retrieve)). |
| "Refresh memory after context changed" | `/reindex` | `--full` for a total rebuild. |
| "Give developers sample data" | `sentinel-handoff-datasets` skill | Synthetic, git-ignored, never evidence. |

---

**Next:** [Traceability and memory](17-traceability-and-memory.md) · [Guide index](00-user-guide.md)
