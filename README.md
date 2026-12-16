# Ignite Sentinel

![Scattered client inputs flow through an AI core, guided by open questions and checks, into a clean backlog and deliverables](user_guide/images/readme-hero.jpg)

Ignite Sentinel helps you turn a client's raw request (a note, an email, meeting minutes, a prototype) into a project brief, a PRD, a backlog of user stories and test cases. It does not write requirements up for you: it finds what is missing, turns it into questions for the right person, and only builds on answers someone has confirmed. Everything it writes says where it came from.

## Who it is for

**Business analysts and product managers** working on real client projects, and the developers who receive their work. You use it from the AI assistant you already have (Claude Code, Codex or Kilo Code) or from a plain terminal. You do not need to program: you ask in plain words and the assistant runs the commands.

## What it solves

A client rarely brings a complete requirement, and the gaps show up late, when someone is already building. Sentinel treats what the client brings as **evidence**, lists every missing or unclear point as a question with an owner, and refuses to move on while a blocking question is open. What you get:

- a list of open questions you can send to the client, as an interview script;
- a project brief that cites the answer behind every statement, and shows what is still missing and from whom;
- a readiness verdict you can defend;
- a PRD, user stories with acceptance criteria and test cases, each traced back to its source;
- HTML pages to review the documents with the client and the team.

It also handles what happens next: a meeting note or a new document version is recorded as a change and shows what it affects, a change on something already built gets its own path, and a project too big for one delivery can be split into releases.

What it does not do: it does not export the backlog, the stories or the test cases to Jira, Azure DevOps or a spreadsheet (you read them as files or as an HTML page), and it does not estimate stories.

**Your client's data.** Sentinel runs on your machine and makes no network calls, with one exception you start yourself: `/setup --semantic-memory`, an optional step that downloads one search model. Every file it writes stays in your project folder. Your AI assistant, though, reads the client's documents and Sentinel's files in order to help you, so that content goes to the assistant's model provider, under your organization's agreement with it. When that is not allowed, run Sentinel from a plain terminal, and nothing leaves your machine. Details in [Privacy](user_guide/19-appendix-security-admin.md#privacy).

[What changed](CHANGELOG.md) · New words are explained in the [glossary](user_guide/01-what-is-ignite-sentinel.md#glossary).

## Install

You need **Python 3.10 or newer** (check with `python --version`) and nothing else.

1. **Claude Code, least setup:** add the plugin with `/plugin marketplace add jmatzkin1980/ignite-sentinel#stable`, then `/plugin install ignite-sentinel@ignite-sentinel`.
2. **Claude Code with every command as `/command`, Codex, Kilo Code (VS Code):** `git clone https://github.com/jmatzkin1980/ignite-sentinel.git` and open the folder in your tool.
3. **Check it works:** ask the assistant "Is Sentinel working on this machine?", or run `/doctor` (with the plugin or in Codex, `sentinel /doctor`; in a plain terminal, `python -m sentinel /doctor`). You see the verdict `PASS`.

No git, a locked-down machine, no internet, or a terminal only? Every path, step by step, is in **[Install: choose your path](user_guide/02-install.md)**, and [Secure environments](user_guide/19-appendix-security-admin.md#secure-environments-offline-locked-down-and-vdi-use) covers offline machines.

> [!NOTE]
> In a Claude Code clone, `/init` and `/doctor` can start Claude Code's own built-in commands instead of Sentinel's. If that happens, send `/sentinel /init ALTA_PROV` or `/sentinel /doctor`. With the plugin, always type `sentinel /doctor`.

## Where to start: two doors

<!-- Diagram source: user_guide/images/readme-overview.mmd (re-render with tools/render_doc_diagrams.py) -->
![Two doors, a new requirement and a project already started, lead to the brief settings, the gaps, the answers and the maturity check, which loops back to the gaps until the requirement is ready; then come the PRD and specs, the backlog and the test cases. A change on something already built has its own path with questions, cross-reads, a final brief and its own specs, backlog and test cases. New material goes through the sync command into the gaps.](user_guide/images/readme-overview.svg)

| Your situation | Tell the assistant | Then read |
|---|---|---|
| **A new requirement.** You have a request and nothing else. | "Create a Sentinel project ALTA_PROV from request_alta_en.md and tell me what is missing." | [Your first project](user_guide/03-first-project.md) |
| **A project already started.** The team already has a request, minutes or a backlog, and Sentinel has never seen it. | "The project is already under way. I have the original request, the committee minutes and the backlog the team built. Where do I start?" | [Where do I start?](user_guide/01-what-is-ignite-sentinel.md#where-do-i-start) |
| **A change on something already built.** | "This is a change on something that already exists, not a new project. Open it for ALTA_PROV: change-draft.md." | [Open a change](user_guide/07-open-a-change.md) |

The commands behind the first sentence are `/init ALTA_PROV`, `/ingest ALTA_PROV --source request_alta_en.md` (Sentinel copies the file once into the project's `1_sources/request/` folder) and `/next ALTA_PROV`. Add the prefix for your tool (see [How to type the commands](user_guide/01-what-is-ignite-sentinel.md#ask-it-like-this)). At every point `/next` tells you the one thing to do, and a command that cannot run yet says why and what to run first.

## Good to know

- **One folder per client, one workspace per project.** The folder you open is the root; each `/init` adds a project under `workspaces/<CLIENT>/projects/`, `_own` unless you pass `/init ALTA_PROV --client COMPRAS`, and `/dashboard` shows every project of that root, grouped by client. See [organizing folders](user_guide/03-first-project.md#organizing-folders-one-per-client-one-workspace-per-project).
- **Your files go in `1_sources/`.** Each project keeps what you bring in `1_sources/<kind>/`: `request`, `answers`, `meetings`, `conversations`, `design`, `technology`, `regulations`, `product` or `quality`. Drop a file in its folder and `/sync` registers it where it is; a file from elsewhere goes in with `/sync ALTA_PROV --source FILE --kind meetings`. Sentinel reads `.md`, `.txt`, `.html`, `.htm`, `.docx`, `.xlsx` and `.pptx`; a PDF or an image is refused (a scan lists it as not loaded), so convert it to Markdown or `.docx` first. A workspace made by a version before 0.55, or a 0.55.0 one with open changes, moves to the current layout once with `/migrate ALTA_PROV --apply` (without `--apply` it only reports).
- **Documents a client's projects share live once, in its library.** Say "put the supplier catalogue in the COMPRAS library" and each project links it instead of copying it. A new version reaches every linked project as a candidate its BA confirms; nothing changes silently. See [the client library](user_guide/14-what-each-step-produces.md#the-client-library).
- **A closed change is frozen.** Once "CHG-001 is done: close it" passes its checks, the change, its sources and its sealed brief are read-only; exporting its brief again hands out the sealed copy. See [closing a change in page 08](user_guide/08-consolidate-and-deliver-a-change.md#5-quality-of-the-change-stories).
- **Do not edit Sentinel's documents by hand.** The brief, the gaps list, the specs and the backlog change only through their command; fix the answer or the evidence instead. See [what you may edit](user_guide/01-what-is-ignite-sentinel.md#what-you-may-edit).
- **Updates.** With the plugin, a new release arrives through **Update marketplace** in `/plugin`; see [updating the plugin](user_guide/18-appendix-integrations.md#updating-the-plugin).
- **The assistant closes with a choice.** When something waits on you, it ends with one question and a few options, the recommended one first. Pick one or answer in your own words; picking never closes a gap for you.
- **Stuck at a step?** The guide index lists the situations of each stage, from the first document to the backlog, with what to ask and where the detail is: see [Find your situation, stage by stage](user_guide/00-user-guide.md#find-your-situation-stage-by-stage). A wrong file, a wrong answer or a refusal you do not understand is in [When something went wrong](user_guide/13-when-something-went-wrong.md) and [a gate refused](user_guide/13-when-something-went-wrong.md#a-command-refused).

## The user guide

Start at the [guide index](user_guide/00-user-guide.md), which picks a page by where you start and where you want to arrive, and lists the situations of each stage with what to ask.

| Page | For |
|---|---|
| [01 What is Ignite Sentinel](user_guide/01-what-is-ignite-sentinel.md) | The idea, the two doors, concepts, glossary, driving Sentinel from chat |
| [02 Install](user_guide/02-install.md) | Choose your path |
| [03 Your first project](user_guide/03-first-project.md) | A first run end to end, with what you see at each step |
| [04 From request to brief](user_guide/04-from-request-to-brief.md) | Questions, answers and the project brief |
| [05 From brief to backlog](user_guide/05-from-brief-to-backlog.md) | PRD, specs, backlog and test cases |
| [06 Deliver and follow](user_guide/06-deliver-and-follow.md) | Hand off, track stories, dashboard and HTML views to review |
| [07 Open a change](user_guide/07-open-a-change.md) · [08 Consolidate and deliver a change](user_guide/08-consolidate-and-deliver-a-change.md) | A change on something that already exists |
| [09 Big changes in releases](user_guide/09-big-changes-in-releases.md) | Splitting a project or a change into releases |
| [10 A new source midway](user_guide/10-new-source-midway.md) | Meeting notes, emails, new versions of a document |
| [11 Scenarios: a project](user_guide/11-scenarios-project.md) · [12 Scenarios: a change](user_guide/12-scenarios-change.md) | Worked examples |
| [13 When something went wrong](user_guide/13-when-something-went-wrong.md) | Wrong file or answer, hand edits, lost or damaged files, refusals |
| [14 Artifact reference](user_guide/14-what-each-step-produces.md) | Every file Sentinel writes and who may change it |
| [15 Flow and step matrix](user_guide/15-flow-step-matrix.md) | Which skill, command and artifacts each step uses, per starting point |
| [16 Command reference](user_guide/16-command-reference.md) | Every command: options, outputs, refusals, exit codes |
| [17 Traceability and memory](user_guide/17-traceability-and-memory.md) | Links between items, search, context packs |
| [18 Integrations](user_guide/18-appendix-integrations.md) | Kilo Code, Codex, Claude Code, the plugin, the skills catalog |
| [19 Security and administration](user_guide/19-appendix-security-admin.md) | Secure environments, portability, threat model, admin guide |
| [20 Customization and team](user_guide/20-appendix-customization-team.md) | Themes, versioning workspaces in git |

## Every command

You rarely type these: ask in your own words and the assistant runs them. The [command reference](user_guide/16-command-reference.md) has each one in full.

- **Set up and move:** `/doctor`, `/setup` (the optional local search model), `/init`, `/migrate` (a workspace from before 0.55, or a 0.55.0 one with open changes), `/library` (documents shared by a client's projects), `/dashboard`.
- **From request to brief:** `/ingest`, `/sync`, `/sources`, `/gaps`, `/resolve-gaps`, `/annotate`, `/challenge`, `/scrutinize`, `/assume`, `/stakeholders`, `/harvest`, `/cross`, `/extract`, `/maturity`, `/brief`, `/context-request`, `/split`, `/prototype`, `/change` (close a finished change).
- **From brief to backlog:** `/specs`, `/compose`, `/self-review`, `/backlog`, `/refine-backlog`, `/backlog-status`, `/story-status`, `/implementation-feedback`, `/quality`.
- **Check, find and show:** `/status`, `/next`, `/health`, `/validate`, `/trace`, `/reindex`, `/retrieve`, `/knowledge`, `/view`, `/export`.
- **Knowledge base:** `/knowledge` searches, lists and traces the typed, cited pieces the project already states (decisions, terms, rules, screens, harvest entries). Search it before asking the client: evidence `none` means open a gap, never answer. See [Traceability and memory](user_guide/17-traceability-and-memory.md#the-knowledge-base-typed-pieces).

## For IT and security

- [Secure environments](user_guide/19-appendix-security-admin.md#secure-environments-offline-locked-down-and-vdi-use): offline machines, virtual desktops, approved installs, optional extras.
- [Portability](user_guide/19-appendix-security-admin.md#portability-modes-and-the-it-note): modes without install, the single-file `.pyz`, and [a note for IT](user_guide/19-appendix-security-admin.md#a-note-for-it). An older note in Spanish: [PORTABILITY.md](PORTABILITY.md).
- [Threat model](user_guide/19-appendix-security-admin.md#threat-model): assets, threats, controls and how to verify each.
- [Admin guide](user_guide/19-appendix-security-admin.md#admin-guide-claude-code-plugin-under-managed-settings): managed settings, version pinning, retention, audit trail. All of it is on [one appendix page](user_guide/19-appendix-security-admin.md).
- [Security policy](SECURITY.md): how to report a vulnerability, supported versions.

Contributing to the framework itself? See [MAINTAINERS.md](MAINTAINERS.md); the local check is `.\verify.ps1` (`./verify.sh`), which runs the fast test tier sized to your free memory, `/doctor` and the evals, while the full tier runs in CI. Release history: [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE) © 2026 jmatzkin1980
