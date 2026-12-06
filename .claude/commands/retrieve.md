---
description: Retrieve a focused context pack for an Ignite workflow.
argument-hint: PROJECT_ID [OPTIONS]
---

# Ignite Retrieve

Arguments received from the user invocation: `$ARGUMENTS`

Parse project ID, query, workflow, and optional filters from:

```text
/retrieve PROJECT_ID --query "TEXT" --workflow WORKFLOW
```

Run:

```powershell
python -m sentinel /retrieve PROJECT_ID --query "TEXT" --workflow WORKFLOW --write-pack
```

If the user provided `--limit`, `--artifact-type`, `--domain`, `--trace-id`, `--status`, `--as-of`, or `--include-history`, preserve those options.

By default only current rows are returned (status `active` or `contradicted`); superseded and retired sources stay in memory, marked, and are left out. To see them with their status, add `--include-history`; to see what was valid at a moment, add `--as-of DATE` (ISO date or date-time; a bare date is the end of that day, UTC); `--status STATUS` keeps only one status. Every hit carries `status`.

To prioritize recent context over pure relevance, add `--order recency`. To answer "what changed and when" without a query, use the read-only episodic timeline (changes, impact/metabolism trail, and interactions, newest first):

```powershell
python -m sentinel /retrieve PROJECT_ID --timeline
```

`--timeline` accepts optional `--limit`, `--artifact-type`, `--trace-id`, and `--include-history` filters and needs no `--query`/`--workflow`.

Retrieval uses local LanceDB memory when available. Source files remain the authority; if results look stale, run `/reindex PROJECT_ID`.
