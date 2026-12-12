---
name: sentinel-privacy-local-first
description: "Use when you want the full Ignite Sentinel local-first privacy rule set or an export checklist (a deliberate, human-invoked reference): source of truth in versionable workspace files, no remote MCP / external vector databases / external embedding services for client content, and export only through audited commands. Not needed for routine work: the runtime enforces the core rules itself (local memory, audited export, backlog privacy scan)."
disable-model-invocation: true
---

# Sentinel Privacy Local First

Invoke this skill deliberately whenever project data, client documents, code, memory, or exports are involved.

## Invocation

This skill is **human-only** (`disable-model-invocation: true`): the model does not auto-load it. That is intentional: enforcement never depends on a skill firing. The runtime keeps retrieval memory local, `/export` refuses output that carries a secret, and the backlog commands run a privacy scan. A cloned repository also carries the non-negotiable rules in its `AGENTS.md` and `CLAUDE.md`; the Claude Code plugin does not ship those files, so the rules below are the full statement on every surface. This deeper reference is invoked deliberately (by a human, or on explicit request) when the full rule set or an export checklist is needed.

## Rules

- Source of truth stays in versionable files under `workspaces/<CLIENT>/projects/PROJECT_ID/`.
- Retrieval memory is local under `workspaces/<CLIENT>/projects/PROJECT_ID/.sentinel/cache/memory/`.
- Do not use remote MCP, remote vector databases, external embedding APIs, or unapproved external services for client/project content.
- LanceDB is local retrieval only; source files win if memory disagrees.
- Use deterministic local hash embeddings as fallback.
- Export only through audited commands such as:

```powershell
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /export PROJECT_ID --artifact gaps --format interview
sh "${CLAUDE_PLUGIN_ROOT}/python.sh" "${CLAUDE_PLUGIN_ROOT}/launcher.py" /export PROJECT_ID --artifact brief --format md
```

- Send the client the interview script (the first command), not `2_work/gaps.md`, which is the BA's working ledger.

- Do not store sensitive client input outside `workspaces/<CLIENT>/projects/PROJECT_ID/` (its `1_sources/` holds the client material).
