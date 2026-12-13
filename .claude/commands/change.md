---
description: Close a change: gates, seal, close record in CHANGE.md, its stories join the project backlog; read-only after.
argument-hint: PROJECT_ID --close CHG-NNN --by NAME
---

# Ignite Change

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID`, `--close CHG-NNN` and `--by NAME` from:

```text
/change PROJECT_ID --close CHG-NNN --by NAME
```

Run from the repository root:

```powershell
python -m sentinel /change PROJECT_ID --close CHG-NNN --by "NAME"
```

Closing a change checks five gates and refuses (exit 4) listing every unmet one with the command that fixes it: the change quality audit is current (`/quality --change`), no blocking question of the change is open unless it is deferred as `operativo` with a reason (`/resolve-gaps --change`), every F-NN row of the change is closed (`/sources --id F-NN --close`), no impact cell of those rows is pending (`/sources --id F-NN --cell DOC/SECTION --mark reviewed --reason "..."`), and the sealed brief is current (the close calls the final export itself; its refusal is the `seal` miss). When the gates pass it seals the brief, writes the close record into `CHANGE.md` (date, who, what of the project it supersedes, deferred questions), moves the epic and the stories into the project backlog tagged `change: CHG-NNN`, regenerates `BACKLOG.md` and marks the change `closed`. After that every mutating command with `--change CHG-NNN` is refused (read-only); `/status`, `/next`, `/view` and `/trace` keep working. Closing a closed change is refused. Never edit the moved stories by hand.

Offer it when `/next PROJECT_ID --change CHG-NNN` proposes the `close` step. Summarize the close record (`supersedes`, `moved`, `deferred`) and suggest `/backlog-status PROJECT_ID`.
