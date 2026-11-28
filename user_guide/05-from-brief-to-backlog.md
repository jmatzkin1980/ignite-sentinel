# From brief to backlog

<!-- inc9b-split -->

## Stories need reshaping or moving

**When this happens.** The backlog exists, and stories need an owner, a new status, a split or a merge.

**What to do.**

1. Refresh the board.

   **Tell the assistant:** "Refresh the backlog board for ACME_PORTAL."

   **You'll see:** The board by epic and status.

   **What it means:** It changes no status.

   ```text
   /backlog-status ACME_PORTAL
   ```

   Writes `04_backlog/BACKLOG.md`.

2. Move a story through delivery.

   **Tell the assistant:** "Mark US-001 as ready and assign it to the Delivery Lead." Later: "US-001 is in progress." "US-001 is done; the evidence is input/us-001-evidence.md."

   **You'll see:** The new status and owner, with warnings if the Definition of Ready or Done is not fully met.

   **What it means:** Moves go one step at a time. Allowed moves:

   | From | To |
   |---|---|
   | Draft | Ready, Blocked, Stale |
   | Ready | Draft, In Progress, Blocked, Stale |
   | In Progress | In Review, Blocked, Stale |
   | In Review | In Progress, Done, Blocked, Stale |
   | Done | Stale |
   | Blocked | Draft, Ready, In Progress, Stale |
   | Stale | Draft, Ready, Blocked |

   Marking a story Ready freezes its acceptance criteria: a later backlog run records any change in a separate list instead of replacing them silently.

   ```text
   /story-status ACME_PORTAL --story US-001 --set Ready --owner "Delivery Lead"
   /story-status ACME_PORTAL --story US-001 --set "In Progress"
   /story-status ACME_PORTAL --story US-001 --set "In Review"
   /story-status ACME_PORTAL --story US-001 --set Done --evidence input/us-001-evidence.md
   ```

   Changes are recorded in `04_backlog/acceptance_criteria_deltas.md`.

3. Reshape with the assistant (split, merge, missing stories, technical enablers).

   **Tell the assistant:** "US-002 is too big; propose a split, citing the spec unit."

   **You'll see:** The accepted proposals, added as an "Agent Backlog Refinements" section to the epic and to the target stories.

   **What it means:** They are proposals for your review; the story text above is not rewritten.

   ```text
   /refine-backlog ACME_PORTAL --source refinement.json
   ```

   Skill `sentinel-backlog-refine`; a report is written under `04_backlog/refinements/`.

   For a change to something built, say it the same way: **Tell the assistant:** "Refine this change's stories" (and, once the PRD of the change exists, "Compose the PRD of this change"). The proposals open in `04_backlog/CHG-nnn/refinements/` and the PRD blocks in `03_specs/CHG-nnn/compositions/`; the project's files do not change, and the quality audit of the change goes stale until you ask for it again.

   ```text
   /refine-backlog ACME_PORTAL --source refinement.json --change CHG-001
   /compose ACME_PORTAL --source composition.json --change CHG-001
   ```

4. Check again ("check the quality and the traceability").

   ```text
   /quality ACME_PORTAL
   /trace ACME_PORTAL
   ```

**How you know it worked.** The board shows the status and owner of each story. The full status lists what each story still misses to be Ready or Done. Moving one story leaves the others as they were, and health stays clean.

**If something goes wrong.**

- The assistant says the move is not allowed (for example from Stale straight to Done).
- A failed Definition of Ready or Done warns by default and refuses in strict mode. Add what it lists (an owner, evidence) and retry.
- Refining refuses while health is dirty, and before the backlog exists.
- The backlog commands scan for credentials, private addresses and e-mail addresses. In blocking mode, a finding refuses the command until you remove it at its source.

- "Illegal story transition: Stale -> Done."
- `/refine-backlog` refuses while health is `DIRTY`, and before `/backlog`.
- The scan covers `04_backlog/`; in `block` mode a finding refuses.
</details>

## Checking quality before handing off

**When this happens.** You are about to hand the brief, PRD or backlog to someone, and you want to catch problems first.

**What to do.** Each check fits a stage. Ask for them in this order:

| Order | Ask for | What it checks | Available from |
|---|---|---|---|
| 1 | A pre-mortem and a lens-by-lens scrutiny | The discovery: what is not said, risks, lenses that disagree with the domain context. | After the request is loaded |
| 2 | A sufficiency check, a cross-section check and an anchor check on the brief | Is the brief enough to start building, do its sections agree, does each quoted passage say what the brief claims. | After the brief |
| 3 | A skeptical self-review | The PRD and specs, read skeptically by the agent. | After the specs |
| 4 | A quality check | Each story against INVEST and its acceptance criteria; writes test cases. | After the backlog |
| 5 | A trace and a validation | The whole chain: every story traces to its source, the structure is sound. | Any time; most useful at the end |

Checks 1 to 3 follow the pattern of [You want the agent to find what you missed](04-from-request-to-brief.md#you-want-the-agent-to-find-what-you-missed): the assistant writes cited findings, and the command merges what is cited. To polish PRD prose with citations after the specs, ask for a composition pass.

Checks 4 and 5 need nothing from the agent.

**Tell the assistant:** "Check the quality of the backlog, trace every story to its source, validate the project and give me the overall status."

**You'll see:** The quality verdict (pass when every story passes, attention when at least one fails, partial otherwise), the validation verdict (valid or not, with warnings worth reading), and the overall verdict: ready, ready with warnings, or not ready with its blockers.

**What it means:** Ready with warnings is a normal place to hand off from, if you understand each warning.

```text
/quality ACME_PORTAL
/trace ACME_PORTAL
/validate ACME_PORTAL
/status ACME_PORTAL
```

Checks 1 to 3: `/challenge`, `/scrutinize`, `/self-review --sufficiency`, `/self-review --crosses`, `/scrutinize --mode anchors`, `/self-review`, `/compose` (skills `sentinel-challenge`, `sentinel-scrutiny`, `sentinel-self-review`, `sentinel-compose`). `/quality` answers `PASS`, `ATTENTION` (its audit in `05_quality/` names the stories to fix) or `PARTIAL`; `/validate` answers `VALID`, with warnings such as "assumption ASM-001 is not used anywhere in the body"; `/status` answers `READY`, `READY_WITH_WARNINGS` or `NOT_READY`.

**How you know it worked.** The validation is valid and the overall verdict is ready (or ready with warnings you understand).

**If something goes wrong.**

- The assistant says the PRD review needs the specs first. The sufficiency and cross-section checks only need the brief.
- The composition pass needs the specs too.
- The quality check refuses while health is dirty, and when there are no stories.
- The status says not ready, "The project brief says: Ready to build: no. 8 pending marks block (§7)": questions are still open in the brief. Answer them, or hand off a draft knowingly.

- "Cannot self-review before /specs creates PRD/spec artifacts."
- "Cannot compose PRD before /specs creates 03_specs/prd.md."
- "Cannot generate quality artifacts without backlog user stories."
</details>
