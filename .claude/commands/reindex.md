---
description: Rebuild Ignite local memory after artifact updates.
argument-hint: PROJECT_ID [OPTIONS]
---

# Ignite Reindex

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID` and optional `--full` from:

```text
/reindex PROJECT_ID
/reindex PROJECT_ID --full
```

Run:

```powershell
python -m sentinel /reindex PROJECT_ID
python -m sentinel /reindex PROJECT_ID --full
```

This refreshes local memory from versionable workspace artifacts, traceability nodes, and the `1_sources/` folders. By default it skips unchanged artifacts by `source_hash`, embedder, and chunking version; `--full` forces re-chunking and re-embedding.

Summarize indexed, skipped, and embedded counts.
