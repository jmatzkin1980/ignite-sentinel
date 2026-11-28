# Big changes in releases

<!-- inc9b-split -->

## Workspace shape

### A project split into releases

When one brief is too big for one delivery, `/split` divides it into releases inside the same workspace. Nothing moves to another folder: each release gets a sub-folder next to the project-wide files.

```text
workspaces/portal/
  02_requirements/
    project-brief.md       the whole project's brief
    series/                proposal, confirmed partition, index, release guide, scope changes
    r1/project-brief.md    release 1's brief
    r2/project-brief.md    release 2's brief
  03_specs/r1/  03_specs/r2/            /specs portal --release r1
  04_backlog/r1/  04_backlog/r2/        /backlog portal --release r1
  05_quality/r1/  06_traceability/r1/  08_context_packs/r1/
```

1. `/split portal --assess` says whether a split is worth it; `--propose` stores a proposal; `--confirm` (with the names of the BA and the technical lead) compiles one brief per release.
2. Downstream commands take `--release rN`: `/specs`, `/backlog`, `/quality`, `/story-status`, `/view`, `/validate`, `/trace`, `/status` and `/next`. Their output goes to that release's sub-folder.
3. Without `--release`, a command works on the whole project.
4. `/split portal --close r1` closes a release once all its stories are Done, and unblocks the releases that wait for it.

The full flow is in [Workflows](09-big-changes-in-releases.md#the-scope-is-too-big-for-one-release).

## The scope is too big for one release

**When this happens.** The brief describes more than one release can carry, or the client wants staged delivery.

**What to do.**

1. Ask whether to split.

   **Tell the assistant:** "Should ACME_PORTAL be split into releases?"

   **You'll see:** A recommendation (split, do not split, or cannot decide) with its reasons. Nothing is split yet.

   **What it means:** It informs your decision; the team decides.

   ```text
   /split ACME_PORTAL --assess
   ```

2. Have the assistant write a proposal.

   **Tell the assistant:** "Propose a release series for ACME_PORTAL, with cut criteria, quoting the brief for each anchor."

   **You'll see:** The proposal stored, with what confirming it would still refuse.

   **What it means:** A stored proposal is still only a proposal.

   ```text
   /split ACME_PORTAL --propose --source proposal.json
   ```

   The `sentinel-release-split` skill writes the file.

3. When the BA and the technical team agree, confirm with their names. They give the names, not the assistant.

   **Tell the assistant:** "Confirm the release split. The BA is Ana Ruiz and the technical team is Platform Team."

   **You'll see:** A series overview and one brief per release, plus an open question for the client's own confirmation.

   **What it means:** Release briefs are never edited by hand; they are rebuilt whenever the whole brief changes.

   ```text
   /split ACME_PORTAL --confirm --ba "BA NAME" --tech "TEAM NAME"
   ```

   Writes `02_requirements/series/index.md` and `02_requirements/r1/project-brief.md`, ...; opens `GAP-SPLIT-CLIENT`.

4. Work each release on its own.

   **Tell the assistant:** "Build the specs, backlog and quality check for release r1 only."

   **You'll see:** The documents for r1.

   **What it means:** Each release has its own documents and status. Follow the whole series in its release guide ("show me the release guide").

   ```text
   /specs ACME_PORTAL --release r1
   /backlog ACME_PORTAL --release r1
   /quality ACME_PORTAL --release r1
   /status ACME_PORTAL --release r1
   /view ACME_PORTAL --artifact release-guide
   ```

5. Move scope between releases with a reason and both names, never by editing.

   **Tell the assistant:** "Move item C-03 from r1 to r2: it depends on the new ledger. Ana Ruiz and Platform Team agree."

   **You'll see:** The move recorded and dated, and which releases must be rebuilt.

   **What it means:** Every move is on record.

   ```text
   /split ACME_PORTAL --move --unit C-03 --from r1 --to r2 --reason "depends on the new ledger" --ba "BA NAME" --tech "TEAM NAME"
   ```

   Moves are dated in `02_requirements/series/scope_changes.md`.

6. Close a release when every story is Done and its closing check ran.

   **Tell the assistant:** "Close r1. The closing check is in input/r1-closing-check.md. Ana Ruiz and Platform Team confirm."

   **You'll see:** The release closed and the next one unblocked.

   **What it means:** The closing check result is kept as evidence.

   ```text
   /split ACME_PORTAL --close r1 --evidence input/r1-closing-check.md --ba "BA NAME" --tech "TEAM NAME"
   ```

**How you know it worked.** The proposal result shows what confirming would still refuse. Moves are dated. A check of each release says whether it is valid.

**If something goes wrong.**

- A brief in the older format cannot be split; confirm the brief settings first.
- A refused proposal, partition or move lists every finding; fix them and run again.
- A missing step refuses with a next step: confirming without a stored proposal or after the brief changed, moving or working on a release without a confirmed series, closing while a story is not Done.
- Moving a unit back where it came from is refused and opens a question until you name the written cut criterion.
- A change that is too big (the escalation notice says so) is split with the same three steps and `--change CHG-001`: say "this change is too big, split it into releases". The files go under the change, `/view --artifact release-guide --change CHG-001` shows the guide, and, once it is confirmed, each release is derived on its own: say "build the specs of r1" and "slice r1 into stories" (`/specs` and `/backlog --change CHG-001 --release r1`), then "close r1" when its stories are Done (`/split --change CHG-001 --close r1`); what r1 delivered is preserved behavior for r2, and a unit that belongs elsewhere moves with `--move`. `/next --change CHG-001` names the release it asks for.

- Older-format brief: confirm with `/brief --profile ... --genesis ...`.
- `--confirm` without a stored proposal or after the brief changed; `--move` or `--release` without a confirmed series; `--close` while a story is not `Done`.
- r1 → r2 → r1 is refused and opens `GAP-SPLIT-CRITERION` until you pass `--criterion`.
- `/validate --release r1` checks each release.
</details>

## Scenario 11: A change on something that already exists

### Escalation warnings: when the change looks too big

Some borders say the change is bigger than a change. Sentinel warns, but never blocks and never decides: you do. The warnings are computed from the confirmed border and the requirements, and shown by `/next`, `/status` and `/validate --change`. They are:

| Warning | When |
|---|---|
| `several_processes` | The border has two or more processes, or a new or adjacent integration. |
| `new_actors` | The border adds a role in the `nuevo` zone. |
| `third_party_contract` | A `MODIFIED` or `REMOVED` requirement touches an adjacent endpoint or integration, a contract others rely on. |

In the sample, say the head of Purchasing also wants a new role who approves the drafts, so the scope answer has `- nuevo | rol | Draft approver` instead of the drafts list (the other border surfaces stay).

**Tell the assistant:** "What is next for CHG-001?"

**You'll see:** The usual next step (the blocking questions), and with it one warning that names the new role.

```text
/next COMPRAS_PORTAL --change CHG-001
```

```text
change_id: CHG-001
key: lenses
title: Close the change's blocking questions
text: CHG-001 has 3 blocking gap(s) open: answer them in 01_discovery/CHG-001/gaps.md and run /resolve-gaps.
command: /resolve-gaps COMPRAS_PORTAL --source PATH --change CHG-001
warnings: new_actors: The change border adds new roles: Draft approver. The BA decides: split the change into releases with /split COMPRAS_PORTAL --change CHG-001 --propose, or keep it as one change
```

The warning does not stop any command. Splitting the change into releases (one for the base flow, another for the approval; ask "split this change into releases" and the agent runs `/split COMPRAS_PORTAL --assess --change CHG-001`, then `--propose` and `--confirm`) or keeping it as one change (`--keep-single`) is your call; the warning stays visible while the border says it. Once the series is confirmed, say "build the specs of r1" and "slice r1 into stories" (`/specs` and `/backlog COMPRAS_PORTAL --change CHG-001 --release r1`); when its stories are Done, "close r1" (`/split --close r1 --change CHG-001`) turns what r1 delivered into preserved behavior of r2, whose specs are then built the same way. `/next` names the release it waits for.
