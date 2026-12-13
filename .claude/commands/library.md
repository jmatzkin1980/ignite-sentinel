---
description: Manage the client's shared document library: add, promote a project source, or register a new version.
argument-hint: CLIENT (--add PATH --kind KIND | --promote PROJECT F-NN | --version L-NN PATH)
---

# Ignite Library

Arguments received from the user invocation: `$ARGUMENTS`

Parse `CLIENT` and exactly one action from:

```text
/library CLIENT --add PATH --kind KIND
/library CLIENT --promote PROJECT F-NN
/library CLIENT --version L-NN PATH
```

Run from the repository root:

```powershell
python -m sentinel /library CLIENT --add PATH --kind KIND
python -m sentinel /library CLIENT --promote PROJECT F-NN
python -m sentinel /library CLIENT --version L-NN PATH
```

`/library` is client-level: it takes the CLIENT (`_own` for projects with no client), not a PROJECT_ID. The client library is `workspaces/<CLIENT>/library/1_sources/<kind>/`, with its own rows `L-NN`; projects never write to it, it changes only through these three actions. `--add` registers a shared document (copied once into its kind folder; a secret is redacted and the unredacted original stays in `library/.sentinel/cache/originals/`; the same content is the same row). `--promote` moves a project source into the library: the project row keeps its F-NN, gains a `link` to the L-NN row and keeps its old path as an alias; it is refused (exit 3, nothing moved) when the project belongs to another client, the row is not current or is already linked, it belongs to a change only, the file was hand-edited, or the library holds other content under that name. `--version` registers a new version: the old L-NN row is superseded and each project linked to it gets a candidate new version of its row, which that project's BA confirms with `/sources PROJECT --id OLD --superseded-by NEW`; no project changes silently. Every action refreshes `CLIENT.md`. Summarize the row, the candidates per project and the confirm commands, then suggest `/reindex PROJECT` after a promote.
