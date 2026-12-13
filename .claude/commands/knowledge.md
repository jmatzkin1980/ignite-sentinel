---
description: Search, list and show the cited knowledge pieces of an Ignite project (read-only).
argument-hint: PROJECT_ID --list | --show ID | --history ID | --search QUERY [OPTIONS]
---

# Ignite Knowledge

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID` and one mode from:

```text
/knowledge PROJECT_ID --list [--kind KIND] [--lens LENS] [--status STATUS] [--change CHG-NNN] [--source F-NN] [--entity TEXT] [--include-history] [--format concise|detailed] [--limit N]
/knowledge PROJECT_ID --show PIECE_ID [--as-of TIMESTAMP] [--expand N]
/knowledge PROJECT_ID --history PIECE_ID
/knowledge PROJECT_ID --search "QUERY" [filters]
```

Run:

```powershell
python -m sentinel /knowledge PROJECT_ID --search "QUERY"
python -m sentinel /knowledge PROJECT_ID --show PIECE_ID
```

`/knowledge` is read-only: it reads the knowledge-base pieces ledger (what the governed artifacts state, one cited piece each) and never builds it. `--list` shows the current and contradicted pieces (`--include-history` adds the superseded ones); `--show` gives one piece with its citations and, with `--expand N`, its neighbours (`--as-of` shows it as it stood then); `--history` lists every version, oldest first; `--search` returns `evidence` (`none`, `weak` or `present`), `coverage` and the hits. When `evidence` is `none`, register a gap or `[PENDING INPUT]`: never answer from memory. An unknown piece id exits 3. A project without a ledger answers `pieces: []` with next step `/reindex PROJECT_ID`.
