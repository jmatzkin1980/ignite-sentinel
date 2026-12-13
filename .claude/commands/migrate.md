---
description: Move a 0.5x workspace into the v2 folder layout, once (dry run by default).
argument-hint: PROJECT_ID [--client CLIENT] [--apply | --dry-run]
---

# Ignite Migrate

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID`, optional `--client CLIENT` and `--apply` from:

```text
/migrate PROJECT_ID
/migrate PROJECT_ID --apply
/migrate PROJECT_ID --client CLIENT --apply
```

Run from the repository root:

```powershell
python -m sentinel /migrate PROJECT_ID
python -m sentinel /migrate PROJECT_ID --apply
```

A workspace in the 0.5x layout (numbered `0x_` folders, `workspaces/PROJECT_ID/`) runs only `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next`. Without `--apply` (or with `--dry-run`) the command writes only the report, `2_work/migration_report.md` and `.sentinel/state/migration_report.json`: every file, where it goes and why, the files not registered, the paths no rule maps. `--apply` refuses before moving anything when a destination of the new layout already holds other content (exit 2, the files in `conflicts`), then writes `.sentinel/cache/migration_backup.zip`, moves the workspace to `workspaces/<CLIENT or _own>/projects/PROJECT_ID/`, keeps every id and every old source path as an alias of its F-NN row, rewrites the paths, sets `layout_version: 2` and rebuilds the memory. An interrupted run (a file held open) resumes from its journal on the next `--apply`; a second run on a migrated workspace is a no-op.

Show the user the report first; run `--apply` only when they confirm. Afterwards summarize `moved`, `not_registered` (the next `/sync` registers them) and `unmapped_files`, then suggest `/status PROJECT_ID` and `/health PROJECT_ID`.
