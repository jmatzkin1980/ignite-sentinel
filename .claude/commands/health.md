---
description: Audit Ignite workspace health, gaps, traceability, and readiness.
argument-hint: PROJECT_ID [--release rN]
---

# Ignite Health

Arguments received from the user invocation: `$ARGUMENTS`

Parse `PROJECT_ID` from:

```text
/health PROJECT_ID
/health PROJECT_ID --release rN
```

Run:

```powershell
python -m sentinel /health PROJECT_ID
python -m sentinel /health PROJECT_ID --release rN
```

Report the verdict and highest-priority findings. `/health` covers blocking gaps, unbacked metrics, orphan trace nodes, missing memory indexing, and knowledge staleness. A checksum mismatch against the governed `artifact_hashes` snapshot means an artifact was changed outside the CLI: recommend regenerating it through its owning command, never re-saving it by hand. On a soft `needs_context` gate, recommend a focus pack (`/retrieve --write-pack`) before deep analysis.

`--release rN` (IMP-448) audits one release of a confirmed series on its own mirror: the same result `/status --release rN` and `/validate --release rN` show, without the project's index checks. A release is delivered when its `/health --release rN` is CLEAN; what is only pending (a transient line) never blocks.
