# A new source midway

## When to use this page

Use it when something arrives after the work started and it is not an answered interview script: meeting notes, an email, a chat thread, a late blocker, a new version of a document. Sentinel loads it as a traced change, shows what it may touch and keeps the documents honest. This page covers the project (`/sync`) and the change (`/sync --change`).

The examples use the supplier registration project, `ALTA_PROV`, with its specs and stories already built. The real runs and the files they read are in `tests/fixtures/inc9b/` (`sync_*_en.*`).

**The short version.** Save the new document in the folder of its kind under the project's `1_sources/` (minutes in `meetings/`, a mail or chat thread in `conversations/`, a prototype in `design/`, an API contract or SAD in `technology/`, and so on) and ask the assistant to pick up new files: `/sync ALTA_PROV`, with no `--source`. That file *is* the source: Sentinel registers it where it is, with the kind of its folder, and makes no copy. A file that stays outside the project (here, in `../compras/`) goes in with `--source FILE --kind KIND`; Sentinel copies it once into that kind folder and registers the copy. If you edit a source that is already registered, it is not a new source: `/status` and `/health` show it as a candidate new version of the same row (see [A new version of a document](#a-new-version-of-a-document-for-a-change)).

## Ask it like this

| You say | Where it goes |
|---|---|
| "Add the notes of the steering meeting to ALTA_PROV: ../compras/meeting-notes.md." | [Something changed after a meeting or an email](#something-changed-after-a-meeting-or-an-email) |
| "This board note may reverse a decision we already confirmed: ../compras/board-note.md. Analyse it with quotes and register it." | [A late change to something already confirmed](#a-late-change-to-something-already-confirmed) |
| "The client sent a new version of the request for CHG-001." | [A new version of a document for a change](#a-new-version-of-a-document-for-a-change) |
| "Purchasing sent version 2 of the supplier catalogue that every COMPRAS project links." | [A new version of a shared library document](#a-new-version-of-a-shared-library-document) |
| "Add the steering minutes. They disagree with the client's reply." | [Two sources contradict each other](#two-sources-contradict-each-other) |
| "Retire the client's reply F-08: the steering minutes, F-09, replaced it." | [A source was wrong or is outdated](#a-source-was-wrong-or-is-outdated) |
| "The sponsor sent a note that changes the scope. Update the backlog." | [The scope changes after the backlog exists](#the-scope-changes-after-the-backlog-exists) |

**Your numbers will differ.** The source numbers (`F-nn`) and event numbers (`EVT-nnn`, one per `/sync`; change numbers `CHG-nnn` only appear with `--change`) on this page come from one long run, and the sections below are not in the order that run followed. In your project take the numbers from `/sources` (sources) and `/health` (events), and replace them in each command.

## Something changed after a meeting or an email

**Tell the assistant:** "Add the notes of the steering meeting to ALTA_PROV: ../compras/meeting-notes.md."

```text
/sync ALTA_PROV --source ../compras/meeting-notes.md --kind meetings --note "steering meeting"
```

| Goes in | Comes out |
|---|---|
| One file and a short note on why it matters | An event record (`EVT-002`) and a copy of the file in `workspaces/_own/projects/ALTA_PROV/1_sources/meetings/meeting-notes.md` (no copy if you had saved it there yourself and run a bare `/sync ALTA_PROV`) |
| | An impact report: what the change may affect, the questions it closed, the new questions it opened, and any contradiction with other sources |
| | A source number (`F-03`), its kind `meetings` (from `--kind`, or from the folder) and the authority of that kind (`minutes`) |

**You'll see:** the result as JSON. These are the parts that matter (abridged):

```json
{
  "event_id": "EVT-002",
  "source_id": "F-03",
  "source_authority": {"source_id": "F-03", "authority": "minutes"},
  "affected": ["GAP-001", "DEC-001", "REQ-002", "PRD-001", "SPEC-U-001", "EPIC-001", "US-001", "AC-001", "TC-001", "..."],
  "gaps": [],
  "source_conflicts": {"source_id": "F-03", "facts": 0, "proposals": 0, "contradictions": [], "cited_not_delivered": []},
  "...": "..."
}
```

and, on standard error, a warning that matters:

```text
sentinel warning: Prose is stored and indexed, not interpreted: 4 line(s) changed nothing. Rewrite them as gap answers (### GAP-...) or pass a cited analysis with /sync --source NOTE --analysis FILE.
```

**What it means:** Sentinel stores the note, indexes it and lists what it may touch, but it only interprets answers written as `### GAP-...` sections and short `Subject: value` statements. Everything else is prose and changes nothing; the assistant must not say a note "went in" because the command succeeded. The warning comes back on every `/next` until the next `/sync`. A plain note like this one does not make the project dirty: `/health` stays clean with a warning that the context changed.

**The same file twice.** Loading content that is already loaded writes nothing:

```json
{
  "project_id": "ALTA_PROV",
  "already_loaded": {"source_id": "F-03", "event_id": "EVT-002"},
  "source_id": "F-03",
  "source": "../compras/meeting-notes.md",
  "message": "meeting-notes.md is already loaded as F-03 (EVT-002); nothing was written."
}
```

No new change, no new copy, no new review. If the same document sits under a second path it joins the same source number. A registered file whose content changed (you edited it by hand, or saved a new version over it) is never a new source: it is a candidate new version of the same row, shown by `/status` and `/health`, and you confirm it. See [A new version of a document for a change](#a-new-version-of-a-document-for-a-change).

**What to do with a note that says something decisive.** Rewrite what it decides as answers to the open questions and give them to `/resolve-gaps` ([page 04](04-from-request-to-brief.md)), or add a cited analysis, below.

### A late change to something already confirmed

A note that reverses a scope decision, or replaces an assumption, does not reopen anything by itself. Ask the assistant to read the note and prove the change with quotes.

**Tell the assistant:** "This board note may reverse a decision we already confirmed: ../compras/board-note.md. Analyse it with quotes and register it."

The assistant (skill `sentinel-sync`) reads the note and the confirmed question, copies one quote from each side word for word and writes a small analysis file (`tests/fixtures/inc9b/sync_analysis_board_en.json`). Sentinel checks the quotes and opens one blocking question per change it proves:

```text
/sync ALTA_PROV --source ../compras/board-note.md --kind conversations --analysis ../compras/change-analysis.json
```

```json
"change_analysis": {
  "analysis": ".../.sentinel/state/discovery/change_analyses/EVT-003-change-analysis.json",
  "opened": ["GAP-CHG-CEC9DD"],
  "gap_counts": {"open": 29, "answered": 0, "partially_closed": 0, "closed": 2, "blocking_open": 1, "total": 31},
  "next": "Ask the BA to confirm each one: /gaps ALTA_PROV --id GAP-CHG-x --disposition accepted|rejected"
}
```

**You'll see:** a blocking question that quotes both sides, and `/next` asks you to *Confirm a late change*. An analysis whose quotes are not found in the note or in the confirmed item is refused as a whole (exit 3, every reason listed) and nothing is written, not even the note.

**You decide.** Accepting applies the change: the confirmed question reopens (its old answer stays on record) or the assumption is invalidated, and the brief and PRD are marked out of date. Rejecting closes the question as a false alarm and needs a reason.

```text
/gaps ALTA_PROV --id GAP-CHG-CEC9DD --disposition accepted
/gaps ALTA_PROV --id GAP-CHG-CEC9DD --disposition rejected --reason "restates the old rule"
```

After an acceptance, answer the reopened question with `/resolve-gaps` (here `tests/fixtures/inc9b/sync_answer_acceptance_en.md`) and regenerate what became stale, as in [The scope changes after the backlog exists](#the-scope-changes-after-the-backlog-exists).

### Several files, or a folder

`/sync` takes one file at a time. A folder is refused with a next step:

```text
sentinel error: --source must be a file, not a folder: ../compras
next step: Pass one file at a time (a file from outside the workspace with --kind KIND), or drop the files in 1_sources/<kind>/ and run /sync without --source: it registers the new or modified ones.
```

To pick up several files at once, save them in their kind folders under `1_sources/` and ask the assistant to scan them (`/sync ALTA_PROV`, no `--source`): every new or changed file there is picked up.

What the scan does not do:

- **It reads `.md`, `.txt`, `.html`, `.htm`, `.docx`, `.xlsx` and `.pptx`.** A PDF or an image in a kind folder is listed in the result as `unsupported` (not loaded), with the next step: convert it and drop it in its folder. `/doctor` warns about it and `/status` and `/next` say `Not loaded: ...`. The scan exits 3 when it refused anything.
- **An unreadable file does not stop the scan.** A file the scan cannot decode (a `.md` saved as UTF-16, for example) is listed with its reason and the rest are registered; the scan ends with exit 3. Fix or convert the listed file and scan again. The details are on [page 13](13-when-something-went-wrong.md#a-scan-stopped-on-one-file).
- **It does not register an edited file.** A registered file you changed is a candidate new version (`candidate_versions`); `/next` asks you to confirm or revert it.
- **It does not run before the request.** Before the first `/ingest`, a scan that finds files is refused (exit 4) and names the `/ingest` to run; an empty scan reports nothing to do.

### When the kind of the source is not clear

The folder declares the kind and the source row stores it: a file in `1_sources/meetings/` is minutes, one in `1_sources/design/` is design material, and so on; nothing guesses from the file name or the type of file. A file from outside the project needs `--kind KIND`; without it `/sync` refuses (exit 3) and lists the kinds (`request`, `answers`, `meetings`, `conversations`, `design`, `technology`, `regulations`, `product`, `quality`). Each kind gives a default authority (`meetings` gives `minutes`, `design` gives `prototype`, `technology` gives `tech_lead`, and so on). For a file already inside `1_sources/`, the folder wins: a different `--kind` is not applied, and a warning names the command that moves it:

```text
sentinel warning: --kind technology was not applied: notes.md already sits in 1_sources/ with its folder's kind (meetings). To change it: /sources ALTA_PROV --id F-04 --kind technology
```

A file saved at the root of `1_sources/`, or in a folder that is not a kind, is *unsorted*: it is registered and indexed, but no cross-read and no precedence rule uses it, and `/status` and `/next` ask you to say what it is. `/sources ALTA_PROV --id F-NN --kind KIND` moves the file into that kind folder and keeps the old path as an alias:

```text
F-05 sits at the root of 1_sources/ (kind `unsorted`): it is indexed, but out of cross-reads and precedence. Say what it is: /sources ALTA_PROV --id F-05 --kind KIND (the file moves into that folder).
```

A finer authority inside a kind (an API contract in `technology/`, a board decision record in `meetings/`) is set with `--authority`, or afterwards with the step below; a source with no authority shows this:

```text
F-04 has no source kind (authority `unclassified`), so no precedence rule can settle a contradiction it takes part in. Set it: /sources ALTA_PROV --id F-04 --authority KIND (minutes, decision_record, client_document, interaction, tech_lead, spec, ...).
```

Tell the assistant the kind ("F-04 is a board decision record") and it sets it.

If something goes wrong with a note, see [When something went wrong](13-when-something-went-wrong.md). Do not fix the brief, specs or backlog by hand: see [You edited a file by hand](13-when-something-went-wrong.md#someone-edited-a-generated-file-by-hand).

## A new version of a document for a change

When the client sends a new version of the request, a prototype or the baseline of a change, do not use the project `/sync`. Say it in chat.

**Tell the assistant:** "The client sent a new version of the request for CHG-001: ../compras/v2/change-request.md."

```text
/sync ALTA_PROV --change CHG-001 --source ../compras/v2/change-request.md --role pedido --supersedes F-01
```

`--role` says what the document is (`pedido` for the request, `linea_de_base`, `plan_previo`, `diseno_nuevo`). A file is a candidate new version when it has the same path as a loaded one, or the same role and file name as a current one. Sentinel never decides which version governs: `--supersedes F-01` is your confirmation. Without it the old source stays and the next step is `/sources ALTA_PROV --id F-01 --superseded-by F-12` (or `--id F-12 --current` if both stay).

**You'll see:** what the new version changes, and only that. Real result (abridged):

```json
{
  "change_id": "CHG-001",
  "loaded": [{"source_id": "F-12", "role": "pedido", "version_of": "F-01", "confirmed": true}],
  "sync": [{
    "extraction": {"new": ["SEC-to-be-process"], "changed": ["BR-02", "Decision 1"], "removed": ["SEC-process"]},
    "crosses": {
      "diseno": {"carried": [1, 2, 3], "touched": [5], "delta": true},
      "contradicciones": {"carried": [1], "touched": [], "delta": true}
    },
    "commands": [
      "/cross ALTA_PROV --change CHG-001 --kind diseno --claims FILE --delta",
      "/cross ALTA_PROV --change CHG-001 --kind contradicciones --claims FILE --delta"
    ],
    "report_path": ".../4_changes/CHG-001/2_work/sync_report.md"
  }],
  "next_step": {"key": "crosses", "title": "Record the cross-reads of the request", "...": "..."}
}
```

The claims of the cross-reads whose quotes are still word for word in the new version are carried over with their question and answer. The ones whose quote moved, and the elements that are new, changed or removed, are listed in `4_changes/CHG-001/2_work/sync_report.md` with the exact commands to read again. The next real step is the delta cross-read (`crosses`), not the extraction; the whole walk is on [page 07](07-open-a-change.md#a-new-source-arrives-halfway). `--analysis` and `--digest` do not go with `--change`. The same content as a source already loaded is "nothing new". Documents that belong only to the change live in `4_changes/CHG-001/1_sources/<kind>/` (a request in `request/` gets the role `pedido`, a design in `design/` gets `diseno_nuevo`); a project document the change uses, such as the baseline in `1_sources/technology/`, is not copied: `/sources ALTA_PROV --load PATH --role linea_de_base --change CHG-001` records the role where the file is. Without `--source` Sentinel scans the source folders and loads the files not yet registered: confirm with the BA which change they belong to.

## A new version of a shared library document

A document that several projects of one client use (a supplier catalogue, a SAD) lives once in the client library, `workspaces/COMPRAS/library/`, and each project links it ([the client library](14-what-each-step-produces.md#the-client-library)). A new version goes into the library, not into a project.

**Tell the assistant:** "Purchasing sent version 2 of the supplier catalogue that every COMPRAS project links: ../compras/catalogo-v2.md."

```text
/library COMPRAS --version L-01 ../compras/catalogo-v2.md
```

**What happens.** The old `L-01` row is `superseded` by the new one. Every project with a current row linked to it gets a candidate new version of that row: nothing in a project changes yet. The result lists the candidates per project and, under `confirm_with`, the command each BA runs:

```text
/sources ALTA_PROV --id F-04 --superseded-by F-11
```

Until that BA confirms, the project keeps citing the old version. If a third version arrives first, only the newest candidate stays pending; the older one is marked `superseded`, so a project never has two versions waiting. A project whose linked row belongs to a closed change is skipped with a note: a closed change's sources are read-only ([page 08](08-consolidate-and-deliver-a-change.md)).

A `.docx` in the library is read through its redacted text extraction, kept with the library; the unredacted original stays on your machine and never reaches memory, the knowledge base or an export.

## Two sources contradict each other

**When this happens.** One document says one thing and a later one says another: "The approval threshold is 5,000,000." against "The approval threshold is 1,000,000."

**Tell the assistant:** "Add the client's reply and then the steering minutes to ALTA_PROV."

```text
/sync ALTA_PROV --source ../compras/threshold-reply.md --kind answers --note "client reply"
/sync ALTA_PROV --source ../compras/steering-minutes.md --kind meetings --note "steering meeting minutes"
```

**You'll see:** after the second file, a blocking question that quotes both lines with their sources and asks which value governs (`Which value governs for '<subject>'? Both sources stay anchored until someone decides.`). The result lists it as `"contradictions": ["GAP-CTR-2DBC01"]`, and `2_work/contradictions.md` keeps every contradiction:

```markdown
### `GAP-CTR-2DBC01` - the approval threshold (rule)

- `F-08` line 3: "The approval threshold is 5,000,000."
- `F-09` line 3: "The approval threshold is 1,000,000."
- Interim value: none. No precedence rule settles it; a person decides.
```

Sentinel compares short statements (a subject and a value, with a number or at most three words) by subject across every source. A subject only one source mentions is not a contradiction. Both sources stay anchored until someone decides; nothing picks the newest. Sources are numbered (`F-01`, `F-02`, ...) and `/sources` lists them.

**Ask which source governs on this kind of topic.**

**Tell the assistant:** "Which source wins for business topics between the client's reply and the steering minutes?"

```text
/sources ALTA_PROV
/sources ALTA_PROV --precedence business --between F-08,F-09
/sources ALTA_PROV --id F-09 --authority minutes
```

```json
{
  "candidates": [{"id": "F-08", "authority": "client_document"}, {"id": "F-09", "authority": "minutes"}],
  "scope": "business",
  "winner": "F-09",
  "rules": ["P01"],
  "excluded": [],
  "opens_gap": false,
  "status": "resolved"
}
```

Asking changes nothing. The rules are fixed and depend on the kind of source ("Minutes govern business."; "A spec governs over an example; an example never closes a rule."). The same two files on the topic `rule` give `"winner": null, "status": "unresolved"`: no rule settles it and a person decides. Precedence is asked for one of nine topics (`business`, `scope`, `stack_to_be`, `behavior`, `api`, `compliance`, `legacy`, `design`, `rule`), it needs `--between` and takes no other option. The kinds a source can have are `minutes`, `decision_record`, `tech_lead`, `built`, `prototype`, `prototype_signoff`, `api_contract`, `norm`, `external_review`, `legacy_artifact`, `reconstruction`, `spec`, `example`, `own_artifact`, `client_document`, `interaction` and `unclassified`; the rules are in `sentinel/templates/source_routing.json`. Your answer to the question is still what settles it.

**Settle it.** The contradiction is a question like any other. Save the decision as `../compras/threshold-decision.md` (`tests/fixtures/inc9b/sync_decision_threshold_en.md`):

```markdown
### GAP-CTR-2DBC01
- Answer: The approval threshold is 1,000,000; the steering meeting of 2026-11-26 replaced the 5,000,000 of the client reply.
- Owner / source: Head of Purchasing
- Evidence or reference: steering minutes 2026-11-26
- Decision status: confirmed
```

**Tell the assistant:** "Process the decision in ../compras/threshold-decision.md."

```text
/resolve-gaps ALTA_PROV --source ../compras/threshold-decision.md
```

The result lists `GAP-CTR-2DBC01` under `"closed"`, and the value that governs and who decided are on record. While a contradiction is open, a resolved precedence gives an interim value marked `⏳` in the brief; an unresolved one gives none. A source that declares itself a draft only adds proposals, never facts. A source that cites a document never delivered opens a `GAP-CND-...` question.

If the old document is now obsolete as a whole, say so: `/sources ALTA_PROV --id F-08 --superseded-by F-09`, or retire it ([next section](#a-source-was-wrong-or-is-outdated)).

**When the new version leaves out a decided gap.** Before or after the first backlog (since 0.52.0; until then nothing happened before it), if the old version was loaded with `/sync` and its answers gave rules (`REQ-EARS-*`) to a gap that the new version no longer answers, `--superseded-by` does not drop those rules and does not keep them in silence: it asks. Real result, after workshop answers v1 (`F-02`) and v2 (`F-03`, which no longer answers `GAP-BUSINESS-RULES`) were synced:

```text
/sources ALTA_PROV --id F-02 --superseded-by F-03 --reason "version 2 of the workshop answers"
  "coverage_questions": ["GAP-COV-7A7DF63D"]

GAP-COV-7A7DF63D   OPEN   medium
F-03 is the new version of the source and no longer answers GAP-BUSINESS-RULES: the rules in force are 1 (REQ-EARS-001).
It leaves out: REQ-EARS-001 «When an analyst enters a tax id that is already registered, the system shall reject the
registration and show the existing supplier.». Until you answer, nothing earlier is marked replaced.
question: Does the new document replace or complement what was decided? Options: (A) it replaces: the rules it no longer
mentions are retired (REQ-EARS-001); (B) it complements: they stay in force.
```

`/next` names it (`coverage_question`) once `/specs` and `/backlog` ran after the new version's `/sync`, and it does not block (`/health` stays `CLEAN`). A gap the new version answers again was already compared by its own `/sync`, so it is never asked twice. If the new version retires a rule on purpose, a line with `Delta: REMOVED` and the rule's id or a quote of it (at least 20 characters, for example `- Delta: REMOVED "reject the registration and show the existing supplier"`) retires it without asking, and the result lists it under `rules_retired`. At the next `/specs` the rule leaves "Confirmed EARS Requirements" in `specs.md` and `prd.md` and is named under "Retired or replaced EARS rules" there and in `requirements.md` (its EARS row stays). A source loaded with `/sources --load` (no `/sync`) holds no rules, so superseding it asks nothing. The sources of a change keep running the change's own check, as before.

Because the project had a backlog, the answer made it stale. `/backlog` refuses and says what to do:

```text
sentinel error: Cannot run /backlog while project health is DIRTY: knowledge changed after prd.md, specs.md, BACKLOG.md, implementation_readiness.json were generated. Run /specs, then /backlog.
next step: Run /specs, then /backlog. (skill: sentinel-specs)
```

Run what it names; `/health` is clean again afterwards. The longer version is in [The scope changes after the backlog exists](#the-scope-changes-after-the-backlog-exists).

**If something goes wrong.** The answer is "unresolved" even though one document is clearly the minutes: its kind is unset or wrong; check the list from `/sources` and correct it. The contradiction question says the same when one of its sources has no kind. Any other topic than the nine is refused with the list, and the two sources must be named.

## A source was wrong or is outdated

**When this happens.** A loaded document turns out to be wrong, loaded by mistake, or replaced by a newer agreement, and it must stop counting.

**Tell the assistant:** "List the sources of ALTA_PROV." Then: "Retire the client's reply F-08: the steering minutes replaced it."

```text
/sources ALTA_PROV
/sources ALTA_PROV --id F-08 --retire --reason "the steering minutes replaced the client reply" --replacement F-09
```

**You'll see:** the list gives every loaded file with its number, kind and status (`current`, `superseded`, `retired` or `expired`). The retire shows the source as retired with your reason (`"validity": "retired"`, `"replacement": "F-09"`), a `memory_removed` list (the memory ids it marked `retired`; they stay in the index, out of the default search; empty if the source had nothing indexed) and a summary: `"by_validity": {"current": 10, "superseded": 0, "retired": 1, "expired": 0}`. `--replacement` is optional. You need a reason (`--retire needs --reason: say why the source is dead.`), and only one change of validity at a time (`Pass only one of --superseded-by, --retire, --expire or --current.`).

**What it means:** The file stays on disk for audit, and its text stays in the search memory marked `retired`, but it no longer comes back in searches or context bundles (`/retrieve`, context packs) unless you ask for history (`/retrieve --include-history` or `--as-of`). Every document gets a pending review item ("Content that relied on F-08") to check; mark each as you look at it:

```text
/sources ALTA_PROV --id F-08 --cell brief/business --mark reviewed --reason "nothing relied on it"
```

Questions the file opened stay open: answer them ("not applicable" if they no longer apply). Facts already confirmed from it are not undone; if something confirmed was wrong, reopen it as described in [When something went wrong](13-when-something-went-wrong.md#a-wrong-answer-was-applied).

If the reply came in with `/sync`, the change record it made (an event, `EVT-001` in the run) is marked `retired` with it. Retiring is enough: `/health` does not ask for the index of a retired source's files, and `/reindex` and `/health` use the same idea of "retired". Real run, right after the retire and the semantic review (`/trace ALTA_PROV --reviewed EVT-001 --reason "..."`):

- `/health ALTA_PROV` gave `"verdict": "CLEAN"` with `"findings": []`.
- `/backlog ALTA_PROV` ran (exit 0).
- `/reindex ALTA_PROV` ran and listed `"retired_skipped": ["EVT-001", "CTX-07-CHANGES-01-MEETINGS-MINUTES-MD"]`.

The retire itself printed `"memory_removed": ["CTX-07-CHANGES-01-MEETINGS-MINUTES-MD", "EVT-001"]`: the ids it marked `retired`. Since 0.53.0 they stay in the index, out of the default search (the key keeps its old name). `/reindex` has nothing to do for them, and nothing sends you to it. If you bring the source back (`--current`, below), its rows are current again at once.

**Check that it worked.** Search for a phrase of the retired file:

```text
/retrieve ALTA_PROV --workflow sync --query "approval threshold 5,000,000"
```

After the retire the file name `threshold-reply` appears in none of the results (0 hits in the run log), and it comes back after the restore below (8 hits). `/retrieve` needs `--workflow`; without it, `sentinel error: /retrieve requires --workflow unless --timeline is used` (exit 3).

**Bring it back** if you retired the wrong one: "Bring F-08 back, I retired it by mistake."

```text
/sources ALTA_PROV --id F-08 --current
/reindex ALTA_PROV
```

The source is current again and its memory rows are current at once; the same search finds it. The `/reindex` is no longer needed since 0.53.0, but it does no harm. For a wrong first request, replace it instead: see [When something went wrong](13-when-something-went-wrong.md#a-wrong-file-was-ingested).

## The scope changes after the backlog exists

**When this happens.** The backlog is written, and a decision changes what the project knows: an assumption proven wrong, a new data source, a changed rule. Tell the assistant about the change, then let it walk you through the steps; it always knows which one is next.

### 1. A decision that reverses a confirmed item

**Tell the assistant:** "The board sent a note that changes who approves: ../compras/board-note.md. Analyse it with quotes and register it."

The analysis and the question are as in [A late change to something already confirmed](#a-late-change-to-something-already-confirmed). Until you decide, the project cannot build on top of it. *Health* is Sentinel's structural check: clean means nothing is out of date or broken. Dirty means the documents no longer match what the project knows. Try to update the backlog:

**Tell the assistant:** "Update the backlog for ALTA_PROV."

```text
/backlog ALTA_PROV
```

```text
sentinel error: Cannot run /backlog while project health is DIRTY. Do these in order:
1. Blocking gaps remain open. Decide the late change: run /gaps ALTA_PROV --id GAP-CHG-CEC9DD --disposition accepted|rejected.
2. Semantic change EVT-003 may invalidate downstream trace links (targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, REQ-001). Review the targets, then run /brief, then /specs, then /backlog. If nothing downstream has to change, record the review instead with /trace ALTA_PROV --reviewed EVT-003.
next step: Run /gaps ALTA_PROV --id GAP-CHG-CEC9DD --disposition accepted|rejected, then /brief, then /specs, then /backlog. (skill: sentinel-discovery)
```

This is expected, not a failure: Sentinel will not build a backlog on documents older than the change. It lists the steps in order, and `/next` names the same first one.

### 2. Accept, answer and regenerate

Accept the change, give the new answer (`/resolve-gaps`) and regenerate in the order the assistant gives. After the answer, `/next` says *Regenerate what the change made stale*:

```text
/gaps ALTA_PROV --id GAP-CHG-CEC9DD --disposition accepted
/resolve-gaps ALTA_PROV --source ../compras/acceptance-answer.md
/specs ALTA_PROV
/backlog ALTA_PROV
```

The reopened question closes with the new answer and the documents are rebuilt. Because the question already had a rule in force, the answer also opens a `GAP-COV-...` question ("replace or complement?"): nothing earlier is replaced until you answer `Option: A` (see [scenario 9 of the project scenarios](11-scenarios-project.md#scenario-9-the-client-changes-scope-after-the-backlog-is-ready)). The order is what `/next` or the refusal names, `/brief` first when it says so. `/quality` and `/refine-backlog` refuse in the same way until the backlog is regenerated ("Run /backlog, then /quality."). `/backlog`, `/quality` and `/refine-backlog` check the staleness markers of the documents even when the state file says clean, so nothing runs on specs older than the brief. One thing is not checked that way: a `Stale` story (see [step 4](#4-stale-stories)).

### 3. A change of meaning that nothing downstream shows

When a note uses words that signal a change of meaning ("now", "instead", "must not", "replaces", "out of scope", and similar), Sentinel also asks you to check the links between the documents the change may touch. Regenerating alone may not clear it. In the run, after the answer, the specs and the backlog were rebuilt and health was still dirty:

```text
Semantic change may invalidate downstream trace links for EVT-003; BA review required before implementation handoff. Targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, REQ-001. The documents were regenerated, but nothing of the change reached them. Apply it as an answer (### GAP-...) and regenerate, or record the review with /trace ALTA_PROV --reviewed EVT-003.
```

You read the change against those documents. If they have to change, apply it as an answer and regenerate. If nothing has to change, record why:

**Tell the assistant:** "I checked with the Product Owner: the story names the approvals queue without naming who works it. Record that review."

```text
/trace ALTA_PROV --reviewed EVT-003 --reason "Checked with the Product Owner: the story names the approvals queue without naming who works it."
```

```json
{
  "event_id": "EVT-003",
  "reviewed_links": 14,
  "at": "2026-11-28T21:21:18+00:00",
  "reason": "Checked with the Product Owner: the story names the approvals queue without naming who works it.",
  "health": "CLEAN"
}
```

**A note in prose does not clear it.** Only two things clear a change-of-meaning review: `/trace --reviewed` (with your reason) or an answer that is applied. A later note without those words changes nothing: in the run, a Purchasing note ("From now on the approval threshold is reviewed every quarter instead of once a year...") made health dirty with `EVT-005`, a follow-up note with no such words was synced, and the same finding stayed:

```text
Semantic change may invalidate downstream trace links for EVT-005; BA review required before implementation handoff. Targets: GAP-001, DEC-001, REQ-002, PRD-001, DISC-003, SPEC-001, SPEC-U-001, SPEC-U-002. Review the targets, then run /brief, then /specs, then /backlog; or, if nothing downstream has to change, record the review with /trace ALTA_PROV --reviewed EVT-005.
```

Use the id that `/health` names. Another id is refused, and so is a review when none is waiting:

```text
sentinel error: EVT-003 is not the change waiting for review; /health names EVT-005.
next step: Run /trace ALTA_PROV --reviewed EVT-005. (skill: sentinel-health)
```

`/health` and the `/backlog` refusal use the same text, and `/next` titles it *Review the semantic change*. The review is stored in `.sentinel/state/state.json#suspicious_trace_links.reviewed` and on each flagged link of the traceability graph (`review_status: reviewed`).

### 4. Stale stories

When a change touches a part of the specs, the stories built from it are marked stale, and the assistant refuses to update the backlog until you review them. Regenerating does not clear a stale story: a person decides what happens to it (back to draft, to ready or to blocked; never straight to done). Moving another story forward never makes a story stale.

**Tell the assistant:** "Story US-001 is stale after the change. I reviewed it; put it back to draft."

**A stale story stops `/backlog` at once.** Marking a story `Stale` stops `/backlog` at once, without running `/health` first: in the run, `/story-status ALTA_PROV --story US-001 --set Stale` was accepted, `/status` already said `DIRTY`, and `/backlog` was refused (exit 4) with the finding `Backlog contains Stale stories after source changes: US-001.` `/next` changes to "Review the Stale stories".

The refusal (real, with US-001 marked stale):

```text
sentinel error: Cannot run /backlog while project health is DIRTY: Backlog contains Stale stories after source changes: US-001. Review each story against the change, then move it back: run /story-status ALTA_PROV --story US-001 --set Draft. Then run /backlog again.
next step: Run /story-status ALTA_PROV --story US-001 --set Draft, then /backlog. (skill: sentinel-backlog)
```

```text
/story-status ALTA_PROV --story US-001 --set Draft
```

Known limit: a story that is `Ready` does not turn `Stale` because a `/sync` of plain prose touched its unit. Sentinel marks a story only when a value it carries was overruled; a note in prose is stored and, if it says something changed, flagged for review. If you judge the story affected, move it yourself with `/story-status ... --set Stale`.

After it, `/health` is clean. (In that run the story was set to stale by hand, `--set Stale`, to show the refusal; in a real project Sentinel marks it when a change touches its spec units.)

**How you know it worked.** The assistant tells you the project is clean and the quality check runs; "what next?" returns to the normal backlog steps.

**If something goes wrong.**

- The refusal lists several problems: each comes with its fix, in the order to do them, and ends with "Run /backlog again." Do them in that order. The steps map to commands (a record not indexed in memory is not among them: it is only `pending`, and `/reindex` clears it whenever you like): the `GAP-CHG` decision or `/resolve-gaps` for a blocking question, `/implementation-feedback` for open feedback from the development team (for a release, with `--release rN`), `/story-status ... --set Draft` for each stale story, then the chain (`/brief`, `/specs`, `/backlog`) for a change of knowledge or of meaning.
- The assistant refuses because of an open blocking question or open feedback: deal with that first.
- `/trace --reviewed` names another change than the one you gave: use the one it names. "No semantic change is waiting for review" means there is nothing to record.

## Choosing between answering questions and adding a change

Use the answers channel when the file has answered question sections (`### GAP-...`): the goal is to close known questions. Use `/resolve-gaps`.

Use a change (adding a source with `/sync`) when the information is new or not tied to a question: a meeting note, an email, a new document version, a prototype. The goal is to register it and see its impact. Prose is stored, not interpreted; to change something already confirmed, add a cited analysis (above). Add `--analysis` for it.

Often you use both: the answers first, then a change for what goes beyond them.

Every command, flag and refusal is in the [command reference](16-command-reference.md), and the scenarios are on [page 11](11-scenarios-project.md) and [page 12](12-scenarios-change.md).

## Next

- [Big changes in releases](09-big-changes-in-releases.md): when the new scope is too big for one delivery.
- [When something went wrong](13-when-something-went-wrong.md): a wrong file, a wrong answer, a refusal.
- [Open a change](07-open-a-change.md): when the new information is a change to something that already exists.

---

**Next:** [Scenarios: a project](11-scenarios-project.md) · [Guide index](00-user-guide.md)
