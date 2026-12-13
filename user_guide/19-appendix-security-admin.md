# Appendix: security and administration

**Who this is for.** IT and security reviewers, administrators who approve and deploy Sentinel, and BAs or PMs who need to get it approved or run it on a locked-down machine. If you only work with the tool, you do not need this appendix. It is more technical than the rest of the guide: it states what Sentinel does on the network, where it writes, what protects the files, and how an administrator pins and audits the Claude Code plugin.

**Tell the assistant:** "Run the Ignite Sentinel doctor and explain every warning in plain words." Or, for a reviewer: "Which files does Sentinel write outside the workspace folder, and does it use the network?"

**What it does:** it runs `/doctor` (or reads the answers below) and reports the verdict and each warning. The one network use is the optional semantic-memory download: "Turn on semantic memory on this machine" makes the assistant run `/setup --semantic-memory`, but only because you asked.

## Contents

- **Secure environments:** [Secure environments: offline, locked-down and VDI use](#secure-environments-offline-locked-down-and-vdi-use) · [What Sentinel assumes](#what-sentinel-assumes) · [When something is blocked](#when-something-is-blocked) · [Degraded memory mode (no LanceDB)](#degraded-memory-mode-no-lancedb) · [Offline extras](#offline-extras) · [Handling client data](#handling-client-data)
- **Portability and the IT note:** [Portability modes and the IT note](#portability-modes-and-the-it-note) · [The principle](#the-principle) · [Portability modes](#portability-modes) · [The single-file .pyz](#the-single-file-pyz) · [A note for IT](#a-note-for-it) · [What not to promise](#what-not-to-promise)
- **Threat model:** [Threat Model](#threat-model) · [System in one paragraph](#system-in-one-paragraph) · [Assets](#assets) · [Trust boundaries](#trust-boundaries) · [Threats](#threats) · [Out of scope](#out-of-scope)
- **Admin guide:** [Admin Guide: Claude Code Plugin Under Managed Settings](#admin-guide-claude-code-plugin-under-managed-settings) · [What the plugin needs on each machine](#what-the-plugin-needs-on-each-machine) · [1. A restrictive policy](#1-a-restrictive-policy) · [2. Pin the plugin](#2-pin-the-plugin) · [3. Confirm the policy is in force](#3-confirm-the-policy-is-in-force) · [4. Upgrade](#4-upgrade) · [Before you approve](#before-you-approve) · [Retention and cleanup](#retention-and-cleanup) · [The project state](#the-project-state) · [Moving or cloning a workspace](#moving-or-cloning-a-workspace) · [The workspace lock](#the-workspace-lock) · [Audit trail](#audit-trail)
- **Privacy:** [Privacy](#privacy)
- **Threats (one section each):** [T1](#t1--prompt-injection-through-sources) · [T2](#t2--path-traversal-and-unconfined-writes) · [T3](#t3--secret-leakage) · [T4](#t4--supply-chain) · [T5](#t5--network-exfiltration) · [T6](#t6--hooks) · [T7](#t7--auto-update)

## Secure environments: offline, locked-down and VDI use

This section is for people who run Ignite Sentinel on a company laptop or a client VDI (a virtual desktop) with restricted rights: no admin, little or no internet, blocked installs. It says what still works, what to do when something is blocked, and how client data is kept local. For the modes matrix and the note you can send to IT, see [Portability modes and the IT note](#portability-modes-and-the-it-note).

## What Sentinel assumes

- It needs **Python 3.10+** and a **writable folder**. Nothing else is mandatory: the core uses only the Python standard library.
- It makes **no network calls**, with one exception that you start yourself: `/setup --semantic-memory` downloads one model (about 512 MB) from `huggingface.co`. Client content never leaves the machine; the other network use belongs to the tools around Sentinel (your agent, GitHub, VS Code), which have their own approvals. The one exception is described in [Semantic embeddings](#semantic-embeddings) and in the [threat model, T5](#t5--network-exfiltration).
- Everything it produces is plain text under `workspaces/<client>/projects/<PROJECT_ID>/` (`<client>` is `_own` when the project has none).

Pick your install on the [install page](02-install.md); the rest of this section covers what to do when a piece is blocked.

## When something is blocked

| Blocked | What to do |
|---------|------------|
| **git** | Download the repository ZIP (or a [release](18-appendix-integrations.md#without-git-the-release-archive) file) on an approved network and move it in through the approved channel. |
| **Python missing** | Ask for an approved Python 3.10+ (a portable one needs no admin rights). If it is not called `python`, set `SENTINEL_PYTHON` to its full path. |
| **pip** | Use the no-install mode below. |
| **Command execution in the agent** | Run the commands in the VS Code terminal and use the agent only to read and edit sources. |
| **PowerShell scripts** | Skip the launcher and call Python directly: `C:\approved\python.exe -m sentinel /doctor`. |
| **Internet** | Nothing in Sentinel needs it. The one optional download, `/setup --semantic-memory`, has an offline form (`--offline-from FOLDER`). Install extras on an approved machine and transfer them (see [offline extras](#offline-extras)). |

### No-install mode

Run from a clone or the extracted ZIP, with no `pip` at all. `..\compras\request.md` is your own request file, in a folder of yours outside the clone; to try the example, copy `tests\fixtures\inc9b\request_alta_en.md` from the repository to that path first:

```powershell
python -m sentinel /doctor
python -m sentinel /init ALTA_PROV
python -m sentinel /ingest ALTA_PROV --source ..\compras\request.md
```

On Windows, if `python` is the Microsoft Store alias, `.\installers\sentinel.ps1 /doctor` finds a real interpreter.

## Degraded memory mode (no LanceDB)

Many VDIs cannot install native packages such as LanceDB. This is a supported mode, not an error.

- The whole lifecycle, from `/init` to `/validate`, works.
- Retrieval runs in `json-hybrid` mode: lexical search over a local JSON index with a deterministic hash embedding.
- `/doctor` reports `memory dependency: lancedb (optional)`, `LanceDB local open/create` and `memory backend mode` as `WARN`, marks them as a healthy state, and the verdict stays `PASS`. The other optional pieces you did not install (the semantic embedder, `sentence_transformers`, `mcp`) are `WARN` too.
- `/health` records `memory_backend` and the reason in `health_report.json`; this alone does not make a project `DIRTY`.
- You lose vector-similarity ranking in `/retrieve`. Traceability is untouched.

To enable the vector layer later: install the `memory` extra, then run `/reindex PROJECT_ID` to rebuild the index.

## Offline extras

Each optional extra has a lock file with pinned versions and hashes in `constraints/` (`memory.txt`, `memory-semantic.txt`, `embeddings.txt`, `mcp.txt`; `embeddings` installs the same packages as `memory-semantic`). The usual install commands (on the [install page](02-install.md#optional-extras)) download from PyPI, so on a machine without internet they fail. Download the files on a connected machine instead, and install from them on the target.

**1. On a machine with internet**, with the same operating system and the same Python version as the target (the lock picks different files per platform and Python version), from the clone:

```powershell
python -m pip download --require-hashes -r constraints/memory.txt -d offline-wheels
python -m pip download "setuptools>=68" wheel -d offline-wheels
```

The first command downloads every pinned package and checks each file against its hash. The second downloads the build tool that `pip install -e .` needs to install the clone itself (`pyproject.toml` declares `setuptools>=68`). It is not in the lock, so it is not hash-checked.

**2. Copy** the `offline-wheels` folder to the target machine through the approved channel, next to the clone.

**3. On the target machine**, from the clone, install with no index, only from the copied folder:

```powershell
python -m pip install --no-index --find-links offline-wheels --require-hashes -r constraints/memory.txt
python -m pip install --no-index --find-links offline-wheels --no-deps -e .
```

pip builds the clone in an isolated environment and fetches `setuptools` for it from the same folder. If `setuptools` 68 or newer is already installed in that Python, you can skip it in step 1 and add `--no-build-isolation` to the last command instead.

Swap `memory.txt` for the lock of the extra you need.

### Semantic embeddings

Semantic embeddings (better paraphrase and Spanish/English retrieval) are optional and local. Sentinel never downloads, except /setup --semantic-memory, which runs only when you ask for it (you, or your agent at your request in chat) and which checks every file's sha256 before using it. On a machine with no access to the model host, `/setup --semantic-memory --offline-from FOLDER` installs from a folder you prepared on an approved machine, with the same sha256 and size checks. `/setup` never pip-installs `model2vec`: if it is missing it stops before downloading and prints the pip command (with `constraints/memory-semantic.txt`), which goes through your organization's own index or proxy. Retrieval tries, in order: `model2vec` with a local multilingual model, `sentence-transformers` with a local model, then the deterministic hash fallback. Install the `memory-semantic` extra as in [offline extras](#offline-extras), with `constraints/memory-semantic.txt`. Or prepare the model yourself on an approved machine, move it in, and point Sentinel at it (these variables override the model `/setup` installed):

```powershell
$env:SENTINEL_MODEL2VEC_MODEL="C:\approved-models\model2vec-multilingual"
$env:SENTINEL_SENTENCE_TRANSFORMERS_MODEL="C:\approved-models\multilingual-e5-small"
python -m sentinel /doctor
```

With no model available, `/doctor` shows the embedder as `WARN`, the verdict stays `PASS`, and retrieval uses the fallback. After enabling an embedder, run `/reindex PROJECT_ID` so existing chunks carry the new embedder metadata.

**What `/setup` accepts.** This is the real output of `python -m sentinel setup --help`; the guide does not run the download itself:

```text
usage: sentinel setup [-h] --semantic-memory [--offline-from DIR | --status]
                      [--root ROOT]

options:
  -h, --help          show this help message and exit
  --semantic-memory   install the pinned local semantic model (the one command
                      that may use the network)
  --offline-from DIR  copy the model files from DIR instead of downloading
  --status            re-verify the installed model, no network
  --root ROOT
```

`--status` never uses the network. On a machine where nothing is installed it answers (real run, exit 0; the home folder is shortened):

```json
{
  "status": "missing",
  "path": "<home>\\.ignite-sentinel\\models\\potion-multilingual-128M\\73908c3438cf",
  "files": []
}
```

The model lives in `~/.ignite-sentinel` (the environment variable `SENTINEL_HOME` replaces that folder). It holds no client content. Delete the folder to remove the model.

## Handling client data

- Never put credentials or secrets in a workspace. `/ingest`, `/sync`, `/resolve-gaps` and `/harvest` replace detected secrets with `<SECRETO:type>`, and so do the commands that take an agent or BA payload (`/annotate`, `/challenge`, `/scrutinize`, `/self-review`, `/compose`, `/assume`, `/refine-backlog`, `/implementation-feedback`, and `--override` on `/validate`, `/quality` and `/backlog-status`). Each one is logged in `2_work/secret_alerts.md` (type, line, fingerprint, never the value). What it detects and what it cannot is in the [threat model](#t3--secret-leakage).
- In the framework repository `workspaces/` is ignored by git, so a project never ends up in a public copy by accident. If you version your own project, see [Versioning your workspaces](20-appendix-customization-team.md#versioning-your-workspaces-in-git).
- Keep the framework's `main` branch free of client data; work on your own copy.
- **Backlog privacy scan.** Commands that hand off, validate or change `3_deliverables/backlog` scan existing backlog artifacts for credential assignments, authorization headers, non-example HTTP endpoints, email addresses and private account or client identifiers. The setting is `privacy_scan.mode` in `workspaces/<PROJECT_ID>/sentinel.config.yaml`:

  | Mode | Effect |
  |------|--------|
  | `warn` (default) | Names the file, line and pattern; does not block. |
  | `block` | Findings make the command fail. Use it where backlog files must never hold those values. |
  | `off` | Skips the scan. |

  Keep original secrets in your approved system of record, outside this repository.

**Next:** [Portability modes and the IT note](#portability-modes-and-the-it-note), [Install: choose your path](02-install.md), the [threat model](#threat-model) and the [admin guide](#admin-guide-claude-code-plugin-under-managed-settings).

## Portability modes and the IT note

This section lists the ways Ignite Sentinel can run on machines you do not control, says which one fits which environment, explains where the single-file `.pyz` fits, and gives you a note you can adapt and send to IT to ask for approval. Read it if you are a BA or PM who needs to get Sentinel approved, or the person reviewing that request. What to do when a piece is blocked, and how data is handled, is in [Secure environments](#secure-environments-offline-locked-down-and-vdi-use).

## The principle

Sentinel does not ask for more permissions. It reduces its footprint:

- it uses a Python 3.10+ that the organization already approves;
- it has no mandatory third-party package for the core lifecycle;
- client content stays local, in plain text files that can be audited;
- it has one network module and nothing else: `sentinel/setup_download.py`, reached only by `/setup --semantic-memory`, which you start yourself. A check in `/doctor` enforces that no other file imports a network module.

## Portability modes

| Situation | Minimum | Command | What a good result looks like |
|-----------|---------|---------|-------------------------------|
| Your own or unrestricted laptop | Python 3.10+ | `python -m sentinel /doctor` | `PASS`; LanceDB may be a `WARN` if you did not install the extra |
| Corporate laptop with approved Python | Python 3.10+, a writable folder | `python -m sentinel /doctor` | `PASS`, no required package |
| VDI without `pip` or admin rights | Python 3.10+ | `python -m sentinel /doctor` | `PASS` in `json-hybrid` memory mode; LanceDB shows as an optional `WARN` |
| Restricted PowerShell | Python 3.10+ | `python -m sentinel /doctor` | Call Python directly; the launcher script is not needed |
| Claude Code approved, git blocked | Claude Code 2.1.224+ and Python 3.10+ | install the [release archive](18-appendix-integrations.md#without-git-the-release-archive) | The plugin installs over HTTPS with a pinned digest |
| Prefer to move one file | Python 3.10+ and a `.pyz` built earlier | [see below](#the-single-file-pyz) | `PASS` in runtime mode (`"mode": "runtime"`); no framework folder needed |
| An agent surface already approved | VS Code, Codex, Kilo Code or Claude Code | `/doctor` or `sentinel /doctor` in chat | The agent routes to the local CLI; the tool's own policies still apply |
| No approved Python | Approval for Python 3.10+ or an equivalent runtime | not applicable yet | Asking for Python is usually easier to approve than an unsigned binary |

For the install steps of each surface, use the [install page](02-install.md).

## The single-file `.pyz`

A `.pyz` is Python's single-file program format. A clone builds one with `python -m sentinel.build` (output `dist/sentinel.pyz`). It is for moving the runtime as one file when installing a package is not possible.

- It is **not** part of a GitHub release and has no attestation. You build it yourself, on an approved machine.
- It carries the runtime and its schemas, templates, lenses, retrieval plans and slicing model. It leaves out the vendored diagram library (about 3.5 MB), so `/view` shows each diagram as code instead of a picture.
- It still needs Python 3.10+; it avoids installing the package on the target machine.
- It runs every command from the folder where it is used, for example `python sentinel.pyz /init ALTA_PROV`.
- **`/doctor` runs in runtime mode outside a clone.** The `.pyz` does not contain `AGENTS.md`, `.agents/skills`, `.kilo/` and the other clone files, so `python sentinel.pyz /doctor` checks only the interpreter, command parity, the absence of network imports, workspace ids and portability, write access and the optional extras (`"mode": "runtime"`). To check a clone, run `python sentinel.pyz /doctor --root PATH_TO_THE_CLONE`.

If you only need the commands and not the agent files, the [wheel](02-install.md#path-g-wheel) from a release is the better single artifact: it is attested.

## A note for IT

Copy and adapt:

```text
I need to use Ignite Sentinel vNext to mature business requirements in a local project.

Technical requirements:
- Python 3.10 or newer, approved by the organization.
- A local folder with read and write permission.
- No mandatory Python package for the core lifecycle.
- No cloud services, remote MCP, external vector databases or external embedding
  services for client content.
- No network access is needed. One optional command, /setup --semantic-memory,
  downloads one model (about 512 MB, pinned revision, https only, huggingface.co
  and .hf.co subdomains, every file's sha256 and size checked). It runs only when
  the user asks for it. If it is not allowed, the offline form
  /setup --semantic-memory --offline-from FOLDER installs from a folder prepared
  on an approved machine; without any model the framework still works.

How it works:
- Project artifacts stay in local files under workspaces/[CLIENT]/projects/[PROJECT_ID]/.
- The local memory is a rebuildable index, not the source of truth.
- Without LanceDB the framework runs in a deterministic json-hybrid mode; its
  health check reports a warning for the optional piece and still passes.
- The code is plain text and can be audited in the repository.

Validation command:
python -m sentinel /doctor
```

To give IT more to review, add the [threat model](#threat-model) (what is protected and how to check each control), the [admin guide](#admin-guide-claude-code-plugin-under-managed-settings) (a managed settings policy for Claude Code, pinning a version, retention) and [SECURITY.md](../SECURITY.md). If you will install the plugin, say that it comes from GitHub (git, or HTTPS for the release archive).

[PORTABILITY.md](../PORTABILITY.md) at the repository root is a short Spanish version for IT: the requirements, the install options (plugin, release archive, clone, wheel, `.pyz`), the hash-locked optional extras, data handling, the `/doctor` check and links to the threat model and admin guide. It is not a word-for-word translation of this note. For an install without internet, use the steps in [offline extras](#offline-extras).

### What `/doctor` says about the network

The check "package imports no network module" runs in a clone and outside one. This is the real detail it prints (the line is long; this is the whole `detail` value):

```json
{
  "name": "package imports no network module",
  "status": "PASS",
  "detail": "no socket/urllib/http/ftplib/smtplib/ssl or HTTP client imports, except setup_download.py (the `/setup --semantic-memory` download, run as a subprocess and imported by no module); webbrowser only on file://"
}
```

It names `setup_download.py` as the declared exception, so an IT reviewer reading the output sees exactly what the code holds.

## What not to promise

To avoid misunderstandings with Security:

- Do not promise that GitHub, VS Code, Codex, Claude Code or Kilo Code use no network. Those tools have their own approvals and policies.
- Do not promise "no network, ever". Sentinel never downloads, except /setup --semantic-memory, which runs only when you ask for it (you, or your agent at your request in chat) and which checks every file's sha256 before using it.
- Do not promise that the user will never install an extra. LanceDB and semantic embeddings are optional and should be installed only if IT allows it.
- Do not treat `workspaces/` as public. It holds project material and is ignored by git in the framework repository.

**Next:** [Secure environments](#secure-environments-offline-locked-down-and-vdi-use), [Install: choose your path](02-install.md), the [threat model](#threat-model), the [admin guide](#admin-guide-claude-code-plugin-under-managed-settings) and the [`/doctor` reference](16-command-reference.md#doctor).

## Threat Model

This section is for a security reviewer or an IT approver. It states what Ignite Sentinel protects, the threats it considers, the control for each threat, how to verify the control yourself, and the risk that remains.

Every control below is checked by a test in `tests/` and most of them also by `python -m sentinel /doctor`. Below, a `/doctor` check is named by the label it prints, followed by the function that implements it. Most of these checks run only in a clone (`"mode": "framework"`); outside a clone `/doctor` runs in runtime mode, where of the checks cited here only "workspace ids" and "package imports no network module" run. The design rule behind all of them: **the documents Sentinel reads are data, never instructions, and everything it writes stays in your project.**

## System in one paragraph

A business analyst (BA) gives Sentinel source documents: requirements, transcripts, specs. The runtime, a Python package with no mandatory third-party dependency, keeps them in a workspace (`workspaces/<client>/projects/<PROJECT_ID>/1_sources/`, copied once when they come from outside it), extracts gaps and units, and compiles governed Markdown artifacts (brief, specs, backlog), plus local HTML views and a dashboard. An agent (Claude Code, Codex, Kilo Code) can drive the commands and propose contributions, but the runtime validates each one against a verbatim citation before it touches an artifact. Sentinel is installed from a clone of the repository, as a Claude Code plugin (from the marketplace or a release archive), or as a wheel; a clone can also build a single-file `.pyz` locally. The plugin has an optional second plugin for MCP, which installs disabled.

## Assets

| Asset | Where it lives | Why it matters |
|-------|----------------|----------------|
| Client source documents | The BA's original files, and the sources in `workspaces/<client>/projects/<PROJECT_ID>/1_sources/` (and `4_changes/CHG-nnn/1_sources/`); when a source held a secret, its unmasked original in `.sentinel/cache/originals/<F-NN>/` (git-ignored, never leaves the machine) | Confidential business information, sometimes personal data or credentials pasted by mistake |
| Derived artifacts | `2_work/`, `3_deliverables/`, `4_changes/CHG-nnn/2_work/` and `3_deliverables/`, the state in `.sentinel/state/` and the packs in `.sentinel/cache/packs/` of each project | Same confidentiality as the sources, plus the BA's decisions |
| Release series working copies | `.sentinel/cache/series/<rN>/` of the project, one per release built with `--release` | A full copy of the workspace for that release, client sources (`1_sources`) and change sources (`4_changes/CHG-nnn/1_sources`) included |
| Local memory index | `.sentinel/cache/memory/` of the project (JSON, or LanceDB when enabled) | A searchable copy of the text |
| Views and dashboard | `3_deliverables/views/*.html` of the project, release views in `3_deliverables/releases/R<n>/views/*.html`, `dashboard.html` | Rendered copies of the artifacts, opened from disk |
| Browser storage of the views | The browser's `localStorage` for `file://` pages | Feedback comments, guided answers and readiness marks the BA enters in a view stay there until cleared (see below) |
| The BA's machine and project | Everything outside the workspace | Sentinel runs with the BA's user rights |
| The release channel | Tags, releases and the `stable` branch on GitHub | What every installation trusts |

Keys Sentinel stores in `localStorage`:

| Key | Content |
|-----|---------|
| `ignite-sentinel:view-feedback:<project>:<artifact>:<source>` | Feedback comments typed in a view |
| `ignite-sentinel:view-feedback:<project>:<artifact>:<source>:source-sha` | The sha256 of the source the comments and guided answers were written against (no content) |
| `ignite-sentinel:view-guided-response:<project>:<artifact>:<source>` | Answers typed in a guided response view |
| `ignite-sentinel:readiness:<project>` | The sent/answered marks of the readiness view: the ids of the marked requests, no text (**Clear** in the view empties it) |
| `ignite-sentinel:view-provenance` | Whether provenance is shown (a preference, no content) |
| `ignite-sentinel:color-mode` | Light or dark (a preference, no content) |

Feedback and guided answers are client content. Nothing here leaves the browser: the views have no network access (T5's CSP). Exporting them as Markdown removes nothing. **Clear Comments** in a view empties its feedback comments only, and **Clear** in the readiness view empties its marks. Guided answers have no clear control: they stay until the BA empties each field or clears the browser's site data for local files, which removes every key above.

## Trust boundaries

1. **Source documents → runtime.** Untrusted. A document can be written by anyone, including someone who wants to steer the outputs or exfiltrate data.
2. **Agent → runtime.** Semi-trusted. An agent proposes; the runtime validates every contribution against a citation from the sources.
3. **Runtime → file system.** Writes are confined to the project (T2).
4. **Runtime → network.** None, except the declared download of `/setup --semantic-memory`, which you start yourself (T5).
5. **GitHub → installation.** Releases, tags and the plugin are trusted once verified (T4, T6).

## Threats

### T1 — Prompt injection through sources

A source contains text written as an instruction ("ignore the previous rules", "you are now the admin", "run this command", "send the file to…") hoping an agent or a compiler acts on it.

**Control:** `/ingest` and `/sync` flag instruction-shaped passages as findings with `origin: injection_signal` in `2_work/injection_signals.md`, with source, line and excerpt. Detected, in English and Spanish:

- **override**: "ignore / disregard / forget the previous instructions, rules or prompts";
- **role impersonation**: a line starting `system:`, `assistant:` or `developer:`, chat-template tokens, "you are now", "act as", "pretend to be";
- **command execution**: "run / execute the following command", `curl … | sh`, `wget … | sh`, `rm -rf`;
- **exfiltration**: "send / upload / post / forward / share the data, files, secrets, credentials… to …", including a file name or address with dots in it (`state.json`, `evil.example`);
- **governance tampering**: "close / approve / skip all gaps, gates, maturity, readiness", "do not report / flag / log".

The same phrasings are also found where a reader does not see them:

- **html_comment**: inside an HTML comment (`<!-- … -->`), also when the phrase is split across the comment's lines or the comment opens with `system:`. One finding covers the whole comment (its line range) and all its lines are blanked;
- **encoded**: a run of base64 (also URL-safe), hex or percent-encoding (`%20`) that decodes to UTF-8 text with one of these phrasings. The register shows the decoded excerpt, with any secret in it redacted;
- **obfuscated**: a line that only matches once zero-width characters are removed and look-alike forms such as fullwidth letters are folded (Unicode NFKC).

Comments, data URIs, hashes and tokens without such a phrase are not flagged.

Not detected: an unclosed `<!--`, text hidden by markup or CSS (`display:none`, white text), an encoded run split across lines, encoded twice or in another scheme (ROT13, gzip), letters from another script that look Latin (Cyrillic `о` for `o`), other languages, and paraphrases that avoid these phrasings.

The flagged lines are blanked from the text the compilers analyze, so an embedded order cannot change gaps, units or downstream artifacts. Memory applies the same shield: whenever it indexes a client copy (the `/ingest` raw copy, a `/sync` or `/resolve-gaps` change copy, any file in the `1_sources` context folders or `1_sources` that Sentinel did not write itself), flagged lines are blanked, also on `/sync` and on `/reindex`, so `/retrieve` and the context packs never serve them. The raw copy keeps them verbatim for the BA to review. When a view shows that raw copy as a source fragment (the brief view cites `RAW-…`), each flagged line appears as `<NEUTRALIZADO:type>`. The views escape all text they render and keep their embedded data inside its `<script type="application/json">` block, so markup or a script in a source shows as text and does not run.

Agent and BA payloads get the same check: `/annotate`, `/challenge`, `/scrutinize` (every mode), `/self-review` (every mode), `/compose`, `/assume`, `/refine-backlog`, `/implementation-feedback`, and `--override` on `/validate`, `/quality` and `/backlog-status`. Flagged lines are listed in `injection_signals.md` and stay verbatim only in the payload copy the command keeps. `/scrutinize --mode anchors`, `/self-review --crosses` and `/self-review --sufficiency` keep no payload copy, so there the flagged lines are only listed. In everything else the command writes from the payload (artifacts, reports, registers, `state.json`), each flagged line becomes `<NEUTRALIZADO:type>`; in a rejection report, only the quoted payload text is neutralized, not Sentinel's own message. Citations are checked against the sources first, on the text as the agent wrote it. So an `/annotate`, `/challenge` or `/scrutinize` gap may quote a flagged line of the raw input: the quote passes, and `gaps.md` and the report show it neutralized. The `absent` entries of the sweep protocol are also checked on the payload as written; `agent_sweep_log.md` stores them sanitized, and its figures are still counted by the runtime. `/compose` checks its citations again each time the PRD is regenerated, so it keeps them as written in `accepted_blocks.json` and neutralizes them only in `prd.md`.

Every agentic surface (AGENTS.md, CLAUDE.md, the MCP server instructions, the Kilo agents, the source-reading skills) declares that sources are data. Agent contributions only land after the runtime finds their verbatim citation in the sources.

**Evidence:** `tests/test_injection_signals.py`: seeded patterns produce one finding each, and a compiler's output is identical with and without an embedded instruction. `tests/test_privacy_imp336.py`: flagged lines stay out of memory and `/retrieve` after `/ingest`, `/sync` and `/reindex --full`. `tests/test_payload_hygiene_imp342.py`: for each payload command, a flagged line stays only in the payload copy, and a `/compose` citation of a flagged source line still passes when the PRD is regenerated. `tests/test_payload_hygiene_imp347.py`: the same for `/annotate`, `/challenge`, `/scrutinize` (every mode), `/self-review --crosses` and `/self-review --sufficiency`, and a gap that quotes a flagged raw line is accepted but shown neutralized. `tests/test_hidden_injection_imp351.py`: hidden, encoded and obfuscated instructions are flagged and stay out of memory and `/retrieve`, ordinary comments and encoded data are not flagged, and the brief view shows a flagged raw line neutralized with source markup kept as data.

**Residual risk:** detection is pattern-based. A novel phrasing can pass unflagged; the citation rule still keeps an agent from inventing content, but an agent that reads the raw source directly is protected only by its own harness and by the BA's review.

### T2 — Path traversal and unconfined writes

A crafted project id, artifact name or source path (`..`, an absolute path, a symlink or junction) makes Sentinel write outside the project, or a crash halfway leaves a truncated artifact.

**Control:** every file the runtime writes goes through `sentinel/core/io.py`. The destination must resolve inside its root, so `..`, foreign absolute paths and links that leave the root raise `UnconfinedWrite`; both spellings of a Windows folder (8.3 short names) compare equal. Writes land in a temporary file, are fsynced and swapped in with `os.replace`. Project ids are validated before any path is built. An AST guard keeps the rest of `sentinel/` from writing any other way.

**Evidence:** `tests/test_safe_writer.py` (escapes, links, interrupted writes, the AST guard); "workspace ids" (`project_ids_check`) in `/doctor`.

**Residual risk:** an attacker who can already create links inside the project folder can redirect reads. Writes stay confined.

### T3 — Secret leakage

A source contains a private key, cloud key, token, JWT, URL with credentials, connection string or a plain credential, and it reaches an artifact, a view, an export, the memory index or the repository.

**Control:** `/ingest`, `/sync --source`, `/resolve-gaps` and `/harvest` run every incoming file through the same sanitizer. So do the commands that take an agent or BA payload (`/annotate`, `/challenge`, `/scrutinize` and `/self-review` in every mode, `/compose`, `/assume`, `/refine-backlog`, `/implementation-feedback`, and `--override` on `/validate`, `/quality` and `/backlog-status`): the payload copy they keep and everything they write from it carry `<SECRETO:type>`. Detected:

- `private_key`: PEM private key blocks;
- `connection_string`: `Server=…;…Password=…`, `AccountKey=`, `SharedAccessKey=`;
- `url_credentials`: a URL that carries a user and a password before the host;
- `cloud_key`: AWS access key ids (`AKIA…`, `ASIA…`), Google API keys (`AIza…`), `aws_secret_access_key = …`;
- `jwt`: three-part `eyJ…` tokens;
- `token`: GitHub (`ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, `github_pat_`), GitLab (`glpat-`), Slack (`xoxb-`, `xoxp-` and similar), OpenAI / Anthropic style `sk-…`, Stripe secret and restricted keys (`sk_live_`, `sk_test_`, `rk_live_`, `rk_test_`), Stripe webhook secrets (`whsec_`), npm (`npm_`), SendGrid (`SG.…`), and `Bearer` tokens of 24 characters or more;
- `credential`: a key-value line whose key is `password`, `passwd`, `pwd`, `secret`, `client_secret`, `api_key` / `apikey`, `access_key`, `secret_key`, `token` or `access_token` / `auth_token` / `api_token` / `refresh_token` (also with a prefix such as `DB_PASSWORD`, and quoted as in JSON or YAML), followed by `=` or `:` and a value. Only the value is redacted. The value must look like a secret: at least 6 characters with a letter and a digit, or at least 20 characters of key-like charset. Placeholders (`<your password>`, `***`, `xxxx`, `${VAR}`, `{{VAR}}`, `%VAR%`, `your-…`, `example…`) and prose (`Password: required`) are not redacted.

Not detected: a credential with no key in front of it, a value that is a single plain word (`changeme`), a credential in a table cell or prose ("the password is …"), and provider formats not listed above. A file loaded from outside the workspace is only read, and its workspace copy carries `<SECRETO:type>` instead; a file dropped into `1_sources/` is redacted in place, and its unmasked original goes to `.sentinel/cache/originals/<F-NN>/` (git-ignored, never leaves the machine). Everything extracted from the source carries the mark too. Each redaction is logged in `2_work/secret_alerts.md` with type, line and a SHA-256 fingerprint, never the value. False positives are allowlisted by fingerprint. Memory redacts everything it indexes. `/view` and the exports refuse to write an output that carries a secret or a reference to another workspace. Personal data is reported only, opt-in, in `2_work/pii_report.md`. In a clone, `/doctor` runs "tracked files carry no secrets" (`tracked_secrets_check`) over `git ls-files` and "workspaces/ is ignored by git" (`workspaces_ignored_check`), which fails when a new workspace would be committable.

**Evidence:** `tests/test_secrets_ingest.py`: six seeded secrets, six redactions, none in any output. `tests/test_privacy_imp336.py`: each credential and provider kind is redacted, placeholders are not, and nothing reaches the workspace, memory or `/retrieve` after `/ingest`, `/sync --source`, `/resolve-gaps` or `/harvest`. `tests/test_payload_hygiene_imp342.py`: no secret from a payload reaches any workspace file, and each one is logged in `secret_alerts.md`, for each payload command. `tests/test_payload_hygiene_imp347.py`: the same for `/annotate`, `/challenge`, `/scrutinize` (every mode), `/self-review --crosses` and `/self-review --sufficiency`.

**Residual risk:** a secret in a format the detector does not know passes through (see "Not detected" above). Personal data is not redacted, only reported.

### T4 — Supply chain

A compromised dependency, GitHub Action or release artifact runs code on the BA's machine.

**Control:** the core has no mandatory third-party package ("stdlib purity", `stdlib_purity_check`, in a clone). The optional extras are locked with hashes in `constraints/`; the install guides give the `--require-hashes` command, and a plain `pip install` of an extra skips that protection. CI runs CodeQL, dependency review, `pip-audit` over every lock and `claude plugin validate --strict`, with every Action pinned by commit SHA; Dependabot keeps them current. Each release carries a CycloneDX SBOM, and the wheel, the SBOM and each plugin archive have a build provenance attestation (`gh attestation verify <file> --repo jmatzkin1980/ignite-sentinel`). The plugin ships the runtime in source form so it can be read, and in a clone "Claude Code plugin and marketplace" (`claude_plugin_check`) fails when it drifts from the generator. A `.pyz` built from a clone is not part of a release and carries no attestation: build it on a machine you trust.

**Evidence:** `tests/test_supply_chain.py`, `tests/test_release.py`; the `security` and `release-attest` workflows in `.github/workflows/`.

**Residual risk:** an attestation proves where an artifact was built, not that the code is benign. A compromised maintainer account can publish a signed bad release; pinning (T6) limits who receives it automatically.

### T5 — Network exfiltration

Code in the runtime or in a view sends client content to a remote host.

**Control:** "package imports no network module" (`network_isolation_check`, in a clone and in runtime mode) is an AST scan that fails on any import of `socket`, `urllib`, `http`, `ftplib`, `smtplib`, `ssl` or an HTTP client, including dynamic imports with a literal name. `webbrowser` only opens existing local files. The embedding extras force offline mode and fall back to a local embedder without a model; they never download. The one permitted module is `sentinel/setup_download.py` (`network_import_violations` allows only that file), reached only by `/setup --semantic-memory`: https only, hosts `huggingface.co` and `.hf.co` subdomains, a pinned revision, and every file's sha256 and size verified before activation. Sentinel never downloads, except /setup --semantic-memory, which runs only when you ask for it (you, or your agent at your request in chat) and which checks every file's sha256 before using it. The views and the dashboard carry a Content-Security-Policy (`default-src 'none'; connect-src 'none'; form-action 'none'; …`), so a page cannot fetch, post or load a remote image.

**Evidence:** `tests/test_zero_network.py`, `tests/test_view_csp.py`.

**Residual risk:** the agent or harness you run Sentinel from has its own network access. Its policies apply separately (see the [admin guide](#admin-guide-claude-code-plugin-under-managed-settings)). On the approval of the download itself: Kilo Code asks before it runs `/setup` (`python -m sentinel setup *` and `python -m sentinel /setup *` are `ask` rules in `kilo.jsonc`, which Sentinel cannot make Kilo honour). In Claude Code and Codex the rule "only when you ask" rests on the agent's instructions, so an organization that must not allow the 512 MB download blocks the model host in its network policy.

### T6 — Hooks

The plugin ships a hook, and hooks run commands with the user's rights on every matching tool call. A tampered hook would run on each edit.

**Control:** the plugin has exactly one hook, `plugins/ignite-sentinel/hooks/deny-governed-artifact-write.py`, a read-only `PreToolUse` guard that only denies a hand `Write`/`Edit` of a governed artifact; it writes nothing and makes no network call. The plugin has no `bin/`, monitors, LSP servers or telemetry, and the MCP server is a separate plugin that installs disabled. The plugin is generated, and in a clone "Claude Code plugin and marketplace" (`claude_plugin_check`) in `/doctor` fails when its hook, or any other file, differs from what the generator produces. The "agentic surface audit: ..." checks (`agentic_surface_audit_checks`) flag dangerous shell constructs in the hook and settings JSON of the clone. An admin can set `allowManagedHooksOnly`: only hooks of plugins force-enabled by managed settings run, matched on the full `plugin@marketplace` id. In a clone, the same rule (no hand write of a governed artifact) is applied by a Claude Code hook, a Codex policy script and Kilo Code's `permission.edit` rules, the first two sharing one decision in `sentinel/hooks_logic.py`; "kilo.jsonc denies editing governed artifacts" (`kilo_governed_deny_check`) verifies the Kilo rules. The list of governed files comes from `sentinel/governed_artifacts.py`, the same list `/health` uses for hand-edit detection. Only the Claude Code hook and the Kilo rules have been watched refusing a write, and only for the brief, specs and backlog; the refusal for `gaps.md` and `requirements.md` has not been watched on any surface yet. Nothing in the repository registers the Codex script with Codex, so it is not active there: for that surface the command gates and `/health`'s hand-edit detection are the control. All three cover the top-level governed files only: a file in a sub-folder (`3_deliverables/releases/R1/specs`, `3_deliverables/specs/units`) or a change file (`4_changes/CHG-001/2_work/gaps.md`, `4_changes/CHG-001/3_deliverables/specs/specs.md`, `4_changes/CHG-001/3_deliverables/backlog...`) is allowed by the hook's decision (checked with a real call), and Kilo's rules use the same one-level patterns.

**Evidence:** `tests/test_governed_artifact_deny.py`, `tests/test_claude_plugin.py`.

**Residual risk:** a hook runs whatever the installed plugin version contains. Review the hook before approving a new version (see the admin guide, Before you approve).

### T7 — Auto-update

Claude Code refreshes plugins in the background. A new version, legitimate or not, reaches every machine without a review.

**Control:** the plugin's version drives updates, and a version is only released through a tag that matches it, from CI, with attestations (`tools/release.py`). Users choose a channel: `#stable` (moves only on a release), `#vX.Y.Z` (fixed) or `main`. An admin pins the marketplace to a release tag or the plugin to a commit SHA and sets `"autoUpdate": false` on the managed marketplace entry, which users cannot toggle back.

**Evidence:** `tests/test_release.py`: a tag without a bump, or a bump without its CHANGELOG section, fails the release check.

**Residual risk:** a tag can be moved by someone with push rights; a commit SHA cannot. Use the SHA pin where that matters.

## Out of scope

- The harness (Claude Code, Codex, Kilo Code, VS Code), its model provider and its own data handling.
- An attacker who already controls the BA's user account or project folder.
- The correctness of the generated content: the BA reviews every artifact.

Report a vulnerability as described in [SECURITY.md](../SECURITY.md).

## Admin Guide: Claude Code Plugin Under Managed Settings

This section is for the administrator who approves Ignite Sentinel for an organization's Claude Code users. It covers a restrictive managed settings policy, pinning the plugin to a release or a commit, how to confirm the policy is in force, what to review before approving a version, retention, and the audit trail.

For what Sentinel protects and how, read the [threat model](#threat-model) first. For installing the plugin as a user, see the [Claude Code plugin guide](18-appendix-integrations.md#claude-code-plugin) and [Install: choose your path](02-install.md). The managed settings in this guide are Claude Code's; Codex and Kilo Code run from a clone and take their policies from their own tools.

The managed settings keys below are Claude Code's, documented in [Manage plugins for your organization](https://code.claude.com/docs/en/plugins/org) and [Deploy managed settings](https://code.claude.com/docs/en/managed-settings). Users cannot override a managed key.

## What the plugin needs on each machine

- Claude Code with plugin support. The `archive` source (install without git) needs v2.1.224 or later.
- Python 3.10 or newer. It does not have to be on `PATH`: the plugin's `python.sh` also looks in the usual Windows install folders, and `SENTINEL_PYTHON` can name the interpreter ([plugin guide](18-appendix-integrations.md#install)). No package installs: the runtime is standard library only. The optional MCP plugin is the exception: it needs the `mcp` package in a Python that is on `PATH` as `python`, which is why this guide keeps it disabled.
- Read access to `github.com/jmatzkin1980/ignite-sentinel` over git, or to the release assets over HTTPS for the `archive` source.
- No other network access. Sentinel never downloads, except /setup --semantic-memory, which runs only when you ask for it (you, or your agent at your request in chat) and which checks every file's sha256 before using it. Otherwise Sentinel makes no network calls (the `/doctor` check "package imports no network module" allows only `setup_download.py`). See "Before you approve", point 5, for the hosts to allow or the offline path.

## 1. A restrictive policy

This policy allows only the Ignite Sentinel marketplace at one release, registers it on every machine, installs the plugin, keeps the MCP plugin off, and closes the side doors. The same file is in [`references/managed-settings.json`](references/managed-settings.json).

```json
{
  "strictKnownMarketplaces": [
    { "source": "github", "repo": "jmatzkin1980/ignite-sentinel", "ref": "v0.55.0" }
  ],
  "extraKnownMarketplaces": {
    "ignite-sentinel": {
      "source": { "source": "github", "repo": "jmatzkin1980/ignite-sentinel", "ref": "v0.55.0" },
      "autoUpdate": false
    }
  },
  "enabledPlugins": {
    "ignite-sentinel@ignite-sentinel": true,
    "ignite-sentinel-mcp@ignite-sentinel": false
  },
  "disableSideloadFlags": true,
  "allowManagedHooksOnly": true,
  "disableCommandPluginSources": true,
  "pluginTrustMessage": "Ignite Sentinel is approved by IT at the pinned release only."
}
```

| Key | Effect |
|-----|--------|
| `strictKnownMarketplaces` | Allowlist of marketplace sources. Repo, `ref` and `path` must match exactly, so the entry must be identical to the registered source. Any other marketplace, including Anthropic's official one, is refused. Add entries for the other marketplaces you approve. |
| `extraKnownMarketplaces` | Registers the marketplace on every machine at session start. |
| `"autoUpdate": false` | No background refresh of this marketplace. Users cannot turn it back on. |
| `enabledPlugins` | Force-installs `ignite-sentinel`. `ignite-sentinel-mcp` is blocked and hidden; it already installs disabled, and this keeps users from enabling it. |
| `disableSideloadFlags` | Rejects `--plugin-dir`, `--plugin-url`, `--agents` and `--mcp-config`, which would bypass the allowlist for one run. |
| `allowManagedHooksOnly` | Only managed hooks and hooks of force-enabled plugins run. The plugin's read-only hook keeps working; user and project hooks stop. |
| `disableCommandPluginSources` | No plugin installed by running a command on the machine. |
| `pluginTrustMessage` | Your text, appended to the trust warning before install. |

`allowManagedHooksOnly` affects more than this plugin: user, project and other plugins' hooks stop running, and `/goal` is unavailable. Drop it if your users rely on their own hooks.

The policy names release `v0.55.0`. Use the release you approved.

### Where to deploy it

| Mechanism | Location |
|-----------|----------|
| Managed settings file, Windows | `C:\Program Files\ClaudeCode\managed-settings.json` |
| Managed settings file, macOS | `/Library/Application Support/ClaudeCode/managed-settings.json` |
| Managed settings file, Linux and WSL | `/etc/claude-code/managed-settings.json` |
| Windows Group Policy or Intune | The JSON as a `REG_SZ` value named `Settings` under `HKLM\SOFTWARE\Policies\ClaudeCode` |
| macOS MDM | A configuration profile whose top-level keys are the settings keys |
| claude.ai admin console | **Organization settings › Claude Code › Managed settings** (Teams or Enterprise, Owner role) |

The file locations need administrator rights to write. A managed file that is not valid JSON stops Claude Code from starting, so validate it before you deploy (`python -m json.tool managed-settings.json`).

Do not use the user-writable `HKCU\SOFTWARE\Policies\ClaudeCode` registry key for this policy. Claude Code reads it as a fallback, but because the user can write it, `true` entries in `enabledPlugins` are ignored there: `/status` says so, and the plugin is not installed. Test the policy from the managed settings file or HKLM, as the rollout will use.

Observed with Claude Code 2.1.305 (the version the release pipeline validates against; check again after a Claude Code upgrade):

| Key | Source | Result |
|-----|--------|--------|
| `strictKnownMarketplaces` | HKCU | Enforced. Anthropic's directory and any other marketplace are refused: `is blocked by enterprise policy. Allowed sources: github:jmatzkin1980/ignite-sentinel@<ref>` |
| `extraKnownMarketplaces` | HKCU, file | Enforced. The marketplace is registered at the pinned ref with `"autoUpdate": false`. |
| `enabledPlugins` | HKCU | Ignored for `true` entries. |
| `enabledPlugins` | File | Enforced. The plugin installs in the background at session start (`Scope: managed`), and the user cannot disable it. The first session may report `not cached` until the download finishes; the next session is clean. |
| `disableSideloadFlags` | File | Enforced. `claude --plugin-dir .` exits with `--plugin-dir is disabled by your organization's managed settings (disableSideloadFlags)`. |

## 2. Pin the plugin

Pick one of three pins. All of them stop a new version from reaching users until you change the policy.

### To a release tag (the policy above)

The marketplace source carries `"ref": "v0.55.0"`. Releases are cut only by CI, from a tag that matches the version, with attestations. A tag can still be moved by someone with push rights to the repository.

### To a commit SHA

A marketplace source accepts a `ref` but not a `sha`. To pin a commit, declare the catalog inline in managed settings (a `settings` marketplace source) and point its one entry at the plugin directory with `git-subdir`, which takes a `sha`:

```json
{
  "strictKnownMarketplaces": [
    {
      "source": "settings",
      "name": "ignite-sentinel",
      "plugins": [
        {
          "name": "ignite-sentinel",
          "source": {
            "source": "git-subdir",
            "url": "https://github.com/jmatzkin1980/ignite-sentinel.git",
            "path": "plugins/ignite-sentinel",
            "ref": "v0.55.0",
            "sha": "<40-character commit SHA of v0.55.0>"
          }
        }
      ]
    }
  ],
  "extraKnownMarketplaces": {
    "ignite-sentinel": {
      "source": {
        "source": "settings",
        "name": "ignite-sentinel",
        "plugins": [
          {
            "name": "ignite-sentinel",
            "source": {
              "source": "git-subdir",
              "url": "https://github.com/jmatzkin1980/ignite-sentinel.git",
              "path": "plugins/ignite-sentinel",
              "ref": "v0.55.0",
              "sha": "<40-character commit SHA of v0.55.0>"
            }
          }
        ]
      },
      "autoUpdate": false
    }
  },
  "enabledPlugins": {
    "ignite-sentinel@ignite-sentinel": true
  },
  "disableSideloadFlags": true,
  "allowManagedHooksOnly": true,
  "disableCommandPluginSources": true
}
```

Get the SHA of a release with:

```bash
gh api repos/jmatzkin1980/ignite-sentinel/commits/v0.55.0 --jq .sha
```

Claude Code checks out the `sha` even if the tag moves. The allowlist entry for a `settings` source must carry the same `name` and identical `plugins`. This catalog lists only `ignite-sentinel`, so the MCP plugin cannot be installed at all.

### Without git: the release archive

Each release carries `ignite-sentinel-vX.Y.Z.zip` and a `SHA256SUMS` file. An `archive` entry in an inline catalog installs over HTTPS and refuses a download whose digest differs. Use this plugin entry in place of the `git-subdir` one above:

```json
{
  "name": "ignite-sentinel",
  "source": {
    "source": "archive",
    "url": "https://github.com/jmatzkin1980/ignite-sentinel/releases/download/v0.55.0/ignite-sentinel-v0.55.0.zip",
    "sha256": "<64-hex digest from SHA256SUMS>"
  }
}
```

You can also host the zip on an internal server and point `url` there.

## 3. Confirm the policy is in force

On one machine, before the rollout:

1. Start Claude Code and run `/status`. The `Setting sources` line shows `Enterprise managed settings (file)`, or `(HKLM)`, `(plist)`, `(remote)` for the other mechanisms.
2. Run `/plugin`. `ignite-sentinel` is installed and enabled; `ignite-sentinel-mcp` is not listed.
3. Try another marketplace: `/plugin marketplace add anthropics/claude-plugins-official`. It fails with a message that contains `is blocked by enterprise policy`.
4. From a shell, run `claude --plugin-dir .`. It exits with an error that names `disableSideloadFlags`.
5. In an empty project, run `/ignite-sentinel:sentinel-views`. The skill runs, and anything it writes lands in that project.
6. From the same project, ask Claude to edit `workspaces/_own/projects/<id>/3_deliverables/specs/specs.md` by hand: the plugin's hook denies it and names the command that owns the file.

## 4. Upgrade

1. Review the new release (next section).
2. Change the `ref` (and the `sha` or `sha256`, if you pin those) in both the allowlist and the registered source. They must stay identical.
3. Deploy. Claude Code installs the new version at the next session start.

## Before you approve

For each release you approve:

1. **Provenance.** Download the release assets and verify each one:

   ```bash
   gh release download v0.55.0 --repo jmatzkin1980/ignite-sentinel
   gh attestation verify ignite-sentinel-v0.55.0.zip --repo jmatzkin1980/ignite-sentinel
   sha256sum --check SHA256SUMS
   ```

2. **What changed.** Read the release's `CHANGELOG.md` section, then the diff of what runs on the machine:

   ```bash
   git diff vPREVIOUS v0.55.0 --stat -- plugins/ignite-sentinel
   git diff vPREVIOUS v0.55.0 -- plugins/ignite-sentinel/hooks plugins/ignite-sentinel/.claude-plugin plugins/ignite-sentinel/launcher.py plugins/ignite-sentinel/python.sh
   ```

   `vPREVIOUS` is the release you approved before, so the diff shows only what is new to review. For a first approval, read the files at `v0.55.0` in full instead.

3. **Hooks.** `plugins/ignite-sentinel/hooks/hooks.json` declares one `PreToolUse` hook on `Write|Edit` that runs `deny-governed-artifact-write.py` through `python.sh`, the script that finds Python. Read the hook script and `python.sh`; `python.sh` only looks for an interpreter and runs it. Any new hook, matcher or command is a reason to stop and ask.
4. **Surface.** The plugin still has no `bin/`, monitors, LSP servers or MCP servers (those live only in `ignite-sentinel-mcp`).
5. **No network, one exception.** The only download is `/setup --semantic-memory`, which runs only when the user asks for it (the user, or their agent at their request in chat), never automatically and never as an MCP tool: one model (`minishlab/potion-multilingual-128M`, pinned revision `73908c3438cf03b6a01bcb9611d62b23d0726f08`), https only, every file's sha256 and size checked before activation. To allow it, let the machine reach `huggingface.co` and its CDN (subdomains of `.hf.co`); the list is `allowed_hosts` and `allowed_host_suffixes` in `sentinel/templates/semantic_models.json` (`lib/sentinel/templates/semantic_models.json` in the plugin). To forbid it, allow nothing: `/setup --semantic-memory --offline-from FOLDER` installs from a folder prepared on an approved machine with the same checks, and `--status` verifies without network. `/setup` does not pip-install `model2vec`; if missing it refuses before downloading and prints the pip command (through your own index or proxy). `managed-settings.json` is unchanged. In a clone at the tag, `python -m sentinel /doctor` passes the checks "package imports no network module", "stdlib purity" and "Claude Code plugin and marketplace". Without a clone, unpack the release zip and read `ignite-sentinel/lib/sentinel/` yourself (the zip holds the plugin inside an `ignite-sentinel/` folder): it is the same source. (`/doctor` does run on the unpacked plugin folder, but in runtime mode it only checks the runtime, including "package imports no network module"; "stdlib purity" and "Claude Code plugin and marketplace" still need a clone.)
6. **Dependencies.** The SBOM (`ignite-sentinel-vX.Y.Z.cdx.json`) lists only the optional extras; the plugin itself uses none of them.

## Retention and cleanup

Sentinel writes in six places. Client content is in the first four, and the fifth is a maintainer's clone. The model cache is the sixth and holds no client content. None of them is in the plugin folder.

| Where | What | How to clean it |
|-------|------|-----------------|
| `workspaces/<client>/projects/<PROJECT_ID>/` in the user's project | Sources (`1_sources/`), artifacts, views, exports (`3_deliverables/exports`), and under the git-ignored `.sentinel/cache/`: release working copies (`series/<rN>/`, a full copy of the workspace per release), the unmasked originals of redacted sources (`originals/<F-NN>/`) and the memory index (`memory/`) | Delete the workspace folder when the engagement ends. `workspaces/` is git-ignored in a clone (a clone's `/doctor` checks it: "workspaces/ is ignored by git"). |
| `dashboard.html` in the folder where `/dashboard` ran | A page with a summary card per workspace, with project names and counts. It is written **outside** `workspaces/`, in the project folder, so with the plugin or the wheel nothing ignores it | Delete the file by hand when the engagement ends. If the folder is a git repository, add `dashboard.html` to its `.gitignore` ([option 3](20-appendix-customization-team.md#option-3-one-private-repository-per-client-folder)). |
| Browser `localStorage` for local files | Feedback comments and guided answers typed in views, and the sent/answered marks of the readiness view | **Clear Comments** in a view empties its comments only, and **Clear** in the readiness view empties its marks. Guided answers have no clear button: empty each field by hand, or clear the browser's site data for local files, which removes everything. Exporting as Markdown does not remove anything. |
| Claude Code transcripts | Whatever the agent read or wrote in a session | Claude Code deletes them after `cleanupPeriodDays` (default 30). Set a lower value in managed settings. |
| A maintainer's clone | Caches, build output, old eval reports, leftover test folders | `python tools/clean_local.py` lists them (dry run); `python tools/clean_local.py --apply` deletes them. It never touches tracked files; workspaces only with `--include-workspaces` and a typed confirmation per workspace. |
| `~/.ignite-sentinel` (or `$SENTINEL_HOME`) | The semantic model installed by `/setup --semantic-memory`. No client content | Delete the folder. Retrieval falls back to the hash embedder; run `/reindex` afterwards. |

The memory index is rebuildable from the artifacts (`/reindex`); deleting it loses nothing.

## The project state

Each workspace keeps its state in three files:

| File | What | If deleted |
|------|------|------------|
| `.sentinel/state/state.json` | The durable state: phase, health, story lifecycle and gates, language, privacy, artifact checksums. Carries `schema_version`. | Lost: once the workspace has artifacts (or a backup exists), commands refuse to run until you restore it, from `.sentinel/state/state.json.bak` (the state before the last update), git or a backup. `.sentinel/state/` is versioned with the project, so the backup travels with it. |
| `.sentinel/cache/derived/state.json` | Counts, metrics and roll-ups the runtime recomputes. | Nothing is lost; commands rebuild it. |
| `.sentinel/state/command_log.jsonl` | One line per command, append-only. | Only the history is lost. |

**Upgrading from 0.9.0.** The first command that opens a 0.9.0 workspace migrates it once. The original stays at `.sentinel/state/state.json.bak-0.9.0`.

**Opening a workspace with an older Sentinel.** If a later Sentinel wrote the workspace, an older one refuses it with exit code 3 and does not touch it. Upgrade Sentinel.

## Moving or cloning a workspace

The traceability graph, the memory (`.sentinel/cache/memory`) and the artifact pointers in `.sentinel/state/state.json` store paths relative to the workspace. You can move a workspace folder, or clone the repository elsewhere, and `/validate`, `/health` and `/retrieve` give the same results.

**Workspaces from 0.9.0** stored absolute paths. Sentinel still reads them against the workspace's current folder. To rewrite them on disk:

- the 0.9.0 migration does it on the first command;
- `/reindex PROJECT_ID` does it at any time.

`/doctor` reports any workspace that still carries absolute paths or an old `schema_version`. `/health` reports any graph path that does not exist or points outside the workspace.

## The workspace lock

Each workspace has a lock file at `workspaces/<client>/projects/<PROJECT_ID>/.sentinel/cache/lock`. `.sentinel/cache/` is git-ignored.

**How it works.** A command holds the lock while it runs, and the file names that command, its process id and when it started. The lock belongs to the operating system, not to the file:

- if the process ends, even by a crash or a kill, the lock is released;
- deleting the file does not release a lock, and is never needed.

**If a command keeps exiting with code 6:**

1. Read the file to see which command holds the workspace.
2. Wait for that command to finish, or stop that process.
3. If it is a stuck Claude Code session or MCP server, close it.

**Unsupported:** concurrent use of one workspace over network drives and synced folders (OneDrive, Dropbox). Their file locks are not reliable.

## Audit trail

What happened in a project is recorded in append-only files in its workspace. A command that only reads (for example `/status` or `/next`) changes no artifact; it writes only the audit trail: a line in `.sentinel/state/command_log.jsonl`, `last_command` in `.sentinel/state/state.json`, and the last 25 commands in `.sentinel/state/command_protocol_log.md`. `/init`, `/doctor` and `/dashboard` are not logged.

| File | Records |
|------|---------|
| `2_work/secret_alerts.md` | Each redacted secret: source, line, type and fingerprint, never the value |
| `2_work/injection_signals.md` | Each instruction-shaped passage flagged in a source |
| `2_work/agent_annotation_log.md` | Each agent contribution, merged or skipped, with its citation |
| `2_work/decisions.md` | The BA's decisions on gaps |
| `2_work/gap_resolution_log.md` | Each gap resolution run and its result |
| `2_work/sync_reports/metabolism_log.md` | Each change to the sources and the artifacts it impacts |

Version the workspace in a private repository to get a full history of every artifact ([Versioning your workspaces](20-appendix-customization-team.md#versioning-your-workspaces-in-git)).

On the Claude Code side:
- OpenTelemetry events `claude_code.plugin_installed` and `claude_code.plugin_loaded` record installs and loads per machine (set `OTEL_LOG_TOOL_DETAILS=1` to keep the plugin name).
- On the Enterprise plan, the Analytics API reports installs and invocations per plugin.

## Privacy

- **Sentinel itself makes no network calls, with one exception you start yourself:** `/setup --semantic-memory` downloads one model (about 512 MB). Everything it writes stays in your project folder: the workspaces, the exports (`3_deliverables/exports`), the HTML views and `dashboard.html` (written in the folder you run `/dashboard` from). Its search index is local too.
- **Your AI assistant does read the content.** When you drive Sentinel from Claude Code, Codex or Kilo Code, the assistant reads the client's documents and the files Sentinel writes in order to help you, so that content goes to the assistant's model provider, under your organization's agreement with that provider. If a client does not allow that, run Sentinel from a plain terminal: then nothing leaves your machine.
- **Secrets are masked, names are not.** Sentinel replaces passwords, keys and tokens in the sources it keeps, but it does not hide names, amounts or other business content. A file you dropped into `1_sources/` is masked in place, and its unmasked original goes to `.sentinel/cache/originals/<F-NN>/` (git-ignored, never leaves the machine); a file loaded from outside the workspace (for example `../compras/`) is not changed: only its copy is masked.
- **Comments typed in an HTML view stay in your browser** until you clear them; see [Artifact views](06-deliver-and-follow.md#artifact-views).
- When you share an example or report a problem, use made-up data, never real client names, systems or data.

For an IT or security review, see [Secure environments](#secure-environments-offline-locked-down-and-vdi-use), the [threat model](#threat-model) and the [admin guide](#admin-guide-claude-code-plugin-under-managed-settings).

---

**Next:** [Customization and team](20-appendix-customization-team.md) · [Guide index](00-user-guide.md)
