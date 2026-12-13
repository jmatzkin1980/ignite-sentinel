---
description: Metabolize client responses, meetings, Slack/email content, or domain updates dropped in 1_sources/<kind>/ or passed with --kind.
argument-hint: PROJECT_ID [OPTIONS]
---

# Ignite Sync

Arguments received from the user invocation: `$ARGUMENTS`

Parse the project ID, optional source path, and optional note from:

```text
/sync PROJECT_ID
/sync PROJECT_ID --source PATH --note "NOTE"
/sync PROJECT_ID --source PATH --kind KIND --note "NOTE"
/sync PROJECT_ID --change CHG-NNN [--source PATH --role ROLE [--supersedes F-NN]] [--note "NOTE"]
```

Run:

```powershell
python -m sentinel /sync PROJECT_ID
python -m sentinel /sync PROJECT_ID --source PATH --note "NOTE"
python -m sentinel /sync PROJECT_ID --source PATH --kind KIND --note "NOTE"
python -m sentinel /sync PROJECT_ID --change CHG-NNN --source PATH --role pedido|linea_de_base|plan_previo|diseno_nuevo [--supersedes F-NN]
```

Without `--source`, Sentinel scans the kind folders of `1_sources/` (`request`, `answers`, `meetings`, `conversations`, `design`, `technology`, `regulations`, `product`, `quality`, and the loose files at its root, kind `unsorted`, that wait for a kind), detects new or modified files by hash, processes each novelty as an `EVT` event, and indexes the result into local LanceDB memory. With `--source`, Sentinel processes only the specified file: one dropped in `1_sources/<kind>/` is registered in place, and one from outside the workspace needs `--kind KIND` (it is copied once into that folder; without it the file is refused with the list of kinds). A file whose content is already loaded is not synced again: the result says `already_loaded` with its `source_id` (`F-NN`) and `event_id` (`EVT-NNN`) and nothing is written, the same content the scan reports as `duplicate_content`. A note in plain prose is stored and indexed, not interpreted: a `sentinel warning:` on stderr says how many lines changed nothing, and `/next` repeats it until the next `/sync`; rewrite those lines as gap answers (`### GAP-...`) or pass a cited analysis with `--analysis FILE`.

With `--change CHG-NNN`, Sentinel syncs one open change instead: it loads the new source by role (or scans the change's `1_sources/` folders for files not yet registered to another change), confirms whether it is a new version (`--supersedes F-NN` confirms it; without it the version stays a candidate until `/sources --id F-NN --superseded-by F-MM`), carries the claims that stay literal and marks what to re-read in `4_changes/CHG-NNN/2_work/sync_report.md`. The project `/sync` is unchanged. Every event is `EVT-nnn`, also inside a change; `CHG-nnn` is only a change (opened with `/ingest --change`). `resolution_id`, `refinement_id` and `last_change_id` were removed in 0.51.0: read `event_id` / `last_event_id`.

A change can invalidate prior assumptions: the ledger moves the affected `ASM-*` (invalidated_assumption, superseded) and raises `origin: sync` gaps, and impacted downstream artifacts are marked stale. The impact report also surfaces associative candidates worth reviewing. The command protocol records the sync anchor in `.sentinel/state/command_protocol_log.md` and refreshes trace views after the mutation.

Summarize the change ID, impacted artifacts, and newly detected gaps, then regenerate any affected downstream artifact through its owning command (never by hand). Pull a focused context pack first:

```powershell
python -m sentinel /retrieve PROJECT_ID --query "change topic" --workflow sync --write-pack
```
