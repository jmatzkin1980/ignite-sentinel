# Install: choose your path

## When to use this page

Read this page if Sentinel is not installed yet. It helps you pick a path, gives the steps, and ends with a check that Sentinel runs. If it is already installed, go to [Your first project](03-first-project.md).

## Ask it like this

Installing is the one step you do yourself: an assistant cannot install the tool it runs inside. After that, you can leave the checking to the assistant.

**Tell the assistant:** "Check that Sentinel is set up on this machine and tell me if anything is missing."

**What it does:** it runs `/doctor`, reads the result, and tells you in plain words whether you can go on. To see the same thing by hand, run this in the folder where your projects will live:

```text
python -m sentinel --help
python -m sentinel /doctor
```

`--help` prints the list of commands; the real output is only the first lines of this (abridged, the command list is repeated in one long line):

```text
usage: sentinel [-h]
                {doctor,setup,dashboard,view,init,ingest,retrieve,sync,resolve-gaps,...,status,reindex} ...

Ignite Sentinel vNext Core BA CLI. Commands accept slash aliases, e.g.
`/maturity PROJECT_ID`.

options:
  -h, --help            show this help message and exit
```

`/doctor` prints a JSON result. This is a real run in a plain folder with no plugin or clone (abridged: `...` marks lines left out; the paths are shortened):

```json
{
  "verdict": "PASS",
  "mode": "runtime",
  "root": "C:\\...\\my-project-folder",
  "platform": {
    "system": "Windows",
    "release": "11",
    "python": "3.14.6",
    ...
  },
  "commands": [
    "annotate",
    ...
    "view"
  ],
  "checks": [
    { "name": "python>=3.10", "status": "PASS", "detail": "3.14.6" },
    { "name": "doctor mode", "status": "PASS", "detail": "... is not a framework clone (plugin, wheel or .pyz install), so the checks of the clone's files are skipped. To check a clone, run /doctor --root PATH_TO_THE_CLONE." },
    { "name": "command surface parity", "status": "PASS", "detail": "40 runtime commands match the command manifest" },
    ...
    { "name": "LanceDB pinned version", "status": "WARN", "detail": "lancedb 0.33.0 is installed but memory.txt pins 0.40.0: retrieval may rank hits differently. Install the pinned version: python -m pip install -c constraints/memory.txt lancedb==0.40.0" },
    ...
  ],
  "summary": { "failures": 0, "warnings": 4 }
}
```

The four warnings in that run are optional pieces (the LanceDB version, the semantic embedder, `sentence_transformers`, and the `mcp` package). The verdict is still `PASS`. On a machine where the extra packages are not installed at all you see `WARN` lines too; see [Reading a `/doctor` result](#reading-a-doctor-result).

| In | Out |
|----|-----|
| Python 3.10 or newer, and a folder you can write to | `/doctor` prints `"verdict": "PASS"` |
| One of the paths below | `workspaces/` appears in that folder once you create a project |

If something does not come out as expected, see [When something went wrong](13-when-something-went-wrong.md).

## Words used on this page

| Term | One-line meaning |
|------|------------------|
| Surface | The tool you chat with: Claude Code, Codex, Kilo Code, or a terminal. |
| Clone | A copy of the Sentinel repository on your disk (`git clone`, or the ZIP download from GitHub). |
| Plugin | A package Claude Code installs for you, so you do not need a clone. |
| Marketplace | A catalog Claude Code reads to find plugins. This repository is one: `jmatzkin1980/ignite-sentinel`. |
| MCP | Model Context Protocol, a standard way for an AI tool to call a program's functions. Sentinel can expose its commands this way. Optional. |
| VDI | A virtual desktop, often locked down: no admin rights, little or no internet. |
| Zipapp (`.pyz`) | Python's single-file program format. Sentinel can build one. |
| Wheel | A Python package file you install with `pip`. |

## Which path is mine?

Find the tool you chat with in the first column. The last column says what you install.

| What you use | Install this | What you get | What you need |
|--------------|--------------|--------------|---------------|
| Claude Code, and you want the least setup | [Path A: the plugin](#path-a-claude-code-plugin-from-the-marketplace) | The 27 skills and the hook that protects governed files. No slash commands of its own: you ask in chat. | Python 3.10+ and Claude Code |
| Claude Code, and you want every command typed as `/command` | [Path B: a clone](#path-b-claude-code-clone) | Native slash commands (`/ingest`, `/gaps`, ...), skills, hook, everything in one folder | Python 3.10+, git or the ZIP download |
| Codex | [Path C: a clone](#path-c-codex-clone) | Skills and chat routing through `AGENTS.md`, guard script | Python 3.10+, git or ZIP |
| Kilo Code (VS Code) | [Path D: a clone](#path-d-kilo-code-clone) | Slash commands, 7 agents, skills, edit protection in `kilo.jsonc` | Python 3.10+, git or ZIP |
| Nothing but a terminal | [Path E: terminal only](#path-e-terminal-only-no-agent) (a clone, or the wheel of Path G) | Every command through `python -m sentinel /command` | Python 3.10+ |
| Claude Code, and git is blocked | [Path F: the release archive](#path-f-release-archive-no-git) | The same plugin as Path A, installed over HTTPS | Python 3.10+, Claude Code 2.1.224+ |
| A managed machine, and the install must be reviewable | [Path G: the wheel](#path-g-wheel) or the [security appendix](19-appendix-security-admin.md) | The `sentinel` command, without agent files | Python 3.10+, pip |

If two rows fit, take the first. The seven paths use three kinds of file: a plugin (A, F), a clone of the repository (B, C, D, E) and a wheel (E, G).

> [!TIP]
> Unsure? A Claude Code user who wants the least setup should take Path A. Someone who wants every command typed as `/command` in chat should take Path B, C or D, whichever agent they use.

Use **one** Claude Code path, not both: in a clone the skills and the hook are already present, and the plugin would load the skills a second time.

The steps to reach each tool are only the ones you do yourself. The technical detail (how the plugin is built, channels, pinning, managed settings) is in the [integrations appendix](18-appendix-integrations.md) and the [security and admin appendix](19-appendix-security-admin.md).

## Prerequisites

1. **Python 3.10 or newer.** Check with `python --version`. On Windows, `py --version` also works. If `python` opens the Microsoft Store, Python is not installed: install it from [python.org](https://www.python.org/downloads/) and tick "Add python.exe to PATH". The plugin and the clone launchers can also find Python on their own (see [How Sentinel finds Python](#how-sentinel-finds-python)).
2. **git**, only for clone paths. Without git, download the repository ZIP from GitHub and extract it to a writable folder.
3. **A writable folder.** Sentinel writes your projects to `workspaces/` in the folder where you run it.
4. **Nothing else.** The core uses only the Python standard library. `pip install -e .` installs no extra package, so you do not need it.

### Optional extras

Install an extra only if your environment allows it. Without them Sentinel works fully; retrieval simply uses its deterministic fallback.

| Extra | Adds | Without it |
|-------|------|------------|
| `.[memory]` | LanceDB, a local vector index for `/retrieve` | `json-hybrid` mode: lexical retrieval, same traceability. `/doctor` shows a `WARN`, which is healthy. If you do install it, `/doctor` also warns when your LanceDB is not the version the lock file pins. |
| `.[memory-semantic]` | Local multilingual embeddings, for search by meaning. After you install it, ask in chat to turn on semantic memory. Sentinel never downloads, except /setup --semantic-memory, which runs only when you ask for it (you, or your agent at your request in chat) and which checks every file's sha256 before using it. | A deterministic hash embedding. |
| `.[mcp]` | The `mcp` package, to run Sentinel as an MCP server | Everything else keeps working. |

A fourth extra, `.[embeddings]`, installs the same two packages as `.[memory-semantic]` and has its own lock file. Use either one; you do not need both.

Each extra has a lock file with pinned versions and hashes in `constraints/`. In a clone with internet access, install reproducibly with:

```powershell
python -m pip install --require-hashes -r constraints/memory.txt
python -m pip install --no-deps -e .
```

Swap `memory.txt` for `memory-semantic.txt`, `embeddings.txt` or `mcp.txt` as needed. Both commands download from PyPI. For a machine without internet, follow the offline steps in the [secure environments guide](19-appendix-security-admin.md#offline-extras).

### Turning on semantic memory

**Tell the assistant:** "Turn on semantic memory."

The assistant runs `/setup --semantic-memory`: one download of one pinned model, checked file by file before anything is used. It is the only command that may use the network, and it is never automatic. In Kilo Code the assistant asks your permission first, because Kilo does not pre-approve this command. `/setup --semantic-memory --offline-from DIR` copies the model files from a folder instead of downloading, and `/setup --semantic-memory --status` re-checks an installed model without any network. The hosts it may reach and the offline steps are in the [security appendix](19-appendix-security-admin.md). The `sentinel-health` skill is the one that runs `/setup`.

Without the extra packages, `/setup` refuses and names the `pip` command to run. A real refusal (the path to Python is left out):

```text
$ python -m sentinel /setup --semantic-memory
sentinel error: model2vec is not installed; run python -m pip install model2vec sentence-transformers, then retry. Install with the same Python that runs Sentinel.
next step: python -m pip install model2vec sentence-transformers
```

That refusal ends with exit code 4 (a missing requirement). Exit code 3 means bad input. With `--offline-from DIR` the folder is checked first, before the package: a folder that does not exist, or that lacks a model file, is named at once (a real answer):

```text
$ python -m sentinel /setup --semantic-memory --offline-from nonexistent
sentinel error: --offline-from folder not found or not a folder: nonexistent; nothing was activated
next step: /setup --semantic-memory --offline-from DIR (skill: sentinel-health)
```

A failed download or a checksum mismatch also ends with exit code 3. `/setup` typed with neither `--semantic-memory` nor `--status` is refused with exit code 3 and the two ways forward:

```text
sentinel error: /setup needs --semantic-memory (install) or --status (re-verify the installed model).
next step: /setup --semantic-memory --status (skill: sentinel-health)
```

Known limit: the `/setup` messages are in English only, whatever language your workspaces use, because `/setup` has no project and so no workspace language. Nothing to do: the `next step:` line is the command to run.

To check an installed model, ask "Is semantic memory installed?" (`/setup --status`, the short form of `/setup --semantic-memory --status`). Nothing is downloaded. On a machine where it is not installed the answer is (abridged: the path is shortened):

```json
{
  "status": "missing",
  "path": "C:\\...\\.ignite-sentinel\\models\\potion-multilingual-128M\\73908c3438cf",
  "files": []
}
```

`"status": "installed"` means every file matches; `"missing"` means it was never installed (both exit 0). `"status": "mismatch"` means an installed file no longer matches its size or sha256: the JSON lists each file, and the command exits 4 (a gate you can fix), with no traceback. Ask the assistant to turn semantic memory on again (`/setup --semantic-memory`, or `--offline-from DIR` on an offline machine): the files are verified and replaced, and the previous install stays until the new one passes.

## Path A: Claude Code plugin from the marketplace

1. Install Python 3.10+ (see prerequisites).
2. Add the marketplace on the `stable` channel (the latest release) and install the plugin. Pick one:
   - **Claude Code chat** (terminal, VS Code or the desktop app), from any project folder:

     ```text
     /plugin marketplace add jmatzkin1980/ignite-sentinel#stable
     /plugin install ignite-sentinel@ignite-sentinel
     ```
   - **Claude desktop app, by clicks:** open the plugins screen, tab **Code**, **Add marketplace**, type `jmatzkin1980/ignite-sentinel#stable`, **Sync**, then the **+** on **Ignite Sentinel**. Leave **Ignite Sentinel MCP** alone unless you need MCP.
   - **A shell:** `claude plugin marketplace add jmatzkin1980/ignite-sentinel#stable`, then `claude plugin install ignite-sentinel@ignite-sentinel`.

   Without `#stable` you get `main`: everything merged, released or not.
3. Open the folder where your project data should live (a good habit is one folder per client, one workspace per project: see [organizing folders](20-appendix-customization-team.md#organizing-folders-one-per-client-one-workspace-per-project)) and tell Claude: "Create a Sentinel project called ALTA_PROV." Claude runs:

   ```text
   sentinel /init ALTA_PROV
   ```
4. Tell Claude: "What is the next step for ALTA_PROV?" It runs `sentinel /next ALTA_PROV` and prints the next step alone.

**Check:** `claude plugin list` shows `ignite-sentinel` enabled, and `workspaces/_own/projects/ALTA_PROV/` appears in your project folder. To check the runtime, type `sentinel /doctor` (a bare `/doctor` is Claude Code's own diagnostic, not Sentinel's): in a plain project folder it runs in runtime mode (`"mode": "runtime"`), checking the interpreter, the folder and the optional extras, and skips the clone's files.

To get a newer release later, see [Updating the plugin](18-appendix-integrations.md#updating-the-plugin). Channels, pinning and the optional MCP plugin are in the [Claude Code plugin guide](18-appendix-integrations.md).

## Path B: Claude Code clone

1. Install Python 3.10+ and git.
2. Clone and open the folder in Claude Code (CLI or the VS Code extension):

   ```powershell
   git clone https://github.com/jmatzkin1980/ignite-sentinel.git
   cd ignite-sentinel
   claude
   ```
3. Tell Claude: "Check that Sentinel is set up." It runs:

   ```text
   /doctor
   ```

   Claude Code also has a built-in `/doctor`. If the answer is Claude Code's own diagnostic rather than a Sentinel verdict, send `/sentinel /doctor` instead.
4. Tell Claude: "Create a Sentinel project called ALTA_PROV." It runs:

   ```text
   /init ALTA_PROV
   ```

   If Claude Code answers `/init` with its own built-in command, send `/sentinel /init ALTA_PROV` instead.
5. Tell Claude: "What is the next step?" It runs `/next ALTA_PROV`.

**Check:** `/doctor` ends with verdict `PASS`. See [what a `/doctor` result means](#reading-a-doctor-result). Using Sentinel from Claude Code is covered in the [Claude Code guide](18-appendix-integrations.md).

## Path C: Codex clone

1. Install Python 3.10+ and git, and clone as in Path B.
2. Open the folder in Codex (Desktop or VS Code).
3. Tell Codex: "Check that Sentinel is set up." It runs:

   ```text
   sentinel /doctor
   ```
4. Tell Codex: "Create a Sentinel project called ALTA_PROV." It runs:

   ```text
   sentinel /init ALTA_PROV
   ```
5. Tell Codex: "What is the next step?" It runs `sentinel /next ALTA_PROV`.

**Check:** `/doctor` ends with `PASS`. The `sentinel` prefix keeps Codex from taking `/init` for one of its own commands. More in the [Codex guide](18-appendix-integrations.md).

## Path D: Kilo Code clone

1. Install Python 3.10+, git and the Kilo Code extension for VS Code.
2. Clone, then open the **folder itself** in VS Code (not a subfolder):

   ```powershell
   git clone https://github.com/jmatzkin1980/ignite-sentinel.git
   cd ignite-sentinel
   code .
   ```
3. In Kilo Code chat, say "Check that Sentinel is set up" (`/doctor`).
4. Then "Create a Sentinel project called ALTA_PROV" and "What is the next step?" (`/init ALTA_PROV` and `/next ALTA_PROV`).
5. Kilo asks your permission before it runs `/setup`, the one command that may download. Every other Sentinel command runs without a prompt.

**Check:** `/doctor` ends with `PASS`, and Kilo shows no "Configuration is invalid at kilo.jsonc" warning when VS Code opens. More in the [Kilo Code guide](18-appendix-integrations.md).

## Path E: terminal only, no agent

Works from a clone or after a [wheel install](#path-g-wheel). Every command is the same as in chat, prefixed with `python -m sentinel`.

```powershell
python -m sentinel --help
python -m sentinel /doctor
python -m sentinel /init ALTA_PROV
python -m sentinel /next ALTA_PROV
```

Run these from the folder that should hold `workspaces/`: Sentinel anchors its files to the current folder.

On Windows without a working `python`, the launcher in a clone finds one for you. The launcher always runs from the clone's root folder, so through it your workspaces land in the clone's `workspaces/`, whatever folder you call it from:

```powershell
.\installers\sentinel.ps1 /doctor
```

If PowerShell refuses with an execution-policy error, run it for this one call only (it changes no setting):

```powershell
powershell -ExecutionPolicy Bypass -File .\installers\sentinel.ps1 /doctor
```

On macOS and Linux: `sh installers/sentinel.sh /doctor`.

**Check:** `/doctor` says `PASS` in a clone (`"mode": "framework"`, every check runs).

## Path F: release archive (no git)

Each GitHub release carries the plugin as a `.zip` and a `SHA256SUMS` file, installed over HTTPS with no git. It is usually set up by whoever manages your Claude Code, because it goes in a plugin catalog entry. The steps, the checksum and the verification are in the [Claude Code plugin guide](18-appendix-integrations.md#without-git-the-release-archive); an administrator can also enforce it with [managed settings](19-appendix-security-admin.md). Afterwards, continue from Path A, step 3.

## Path G: wheel

The release also carries a Python wheel (`ignite_sentinel-X.Y.Z-py3-none-any.whl`) that installs the `sentinel` command and nothing else: no skills, no slash commands, no hook.

```powershell
python -m pip install .\ignite_sentinel-X.Y.Z-py3-none-any.whl
sentinel /init ALTA_PROV
sentinel /next ALTA_PROV
```

Run these in the folder that should hold `workspaces/`. Inside a plain project folder `/doctor` runs in runtime mode: it checks the interpreter, command parity, the folder and the optional extras, and a `doctor mode` check says the clone's files were skipped. It is a useful check after installing the plugin, the wheel or a `.pyz`.

Verify the download with `gh attestation verify <file> --repo jmatzkin1980/ignite-sentinel`.

**Which version do I have?** Do not copy a number from a page: ask the tool. After a wheel install, `python -m pip show ignite-sentinel` prints a `Version:` line. In a clone, the newest release heading of `CHANGELOG.md` names it, and `pyproject.toml` carries the same number. The wheel's file name carries it too (X.Y.Z is the release you downloaded).

### The single-file `.pyz`

A clone can build a one-file copy with `python -m sentinel.build` (output `dist/sentinel.pyz`, ignored by git, not part of releases). It carries the runtime without the vendored diagram library, so `/view` shows diagrams as code. It runs every command, for example `python sentinel.pyz /init ALTA_PROV`. `python sentinel.pyz /doctor` runs in runtime mode; to check a clone, use `python sentinel.pyz /doctor --root PATH_TO_THE_CLONE`. The [portability guide](19-appendix-security-admin.md) explains when to use it.

## Reading a `/doctor` result

`/doctor` has two modes, shown as `"mode"` in the result. In a framework clone (a folder with `sentinel/__init__.py` or `.codex/skills`) it is `framework` and checks Python, the repository files, the skills, the agent adapters, write access, optional extras and more. Anywhere else (a project folder with the plugin, the wheel or a `.pyz`) it is `runtime` and checks only the interpreter, command parity, that the package imports no network module, workspace ids and portability, write access and the optional extras; a `doctor mode` check says the clone checks were skipped.

| Result | Meaning | What to do |
|--------|---------|------------|
| `PASS` | No check failed. | Go on. |
| `WARN` | An optional piece is missing, for example LanceDB, or LanceDB is not the version the lock file pins. Healthy; the verdict stays `PASS`. | Nothing, unless you want that feature. For the pin warning, run the `pip install` line the warning prints. |
| `FAIL` | A required file or condition is missing. The verdict is `FAIL` and the exit code is 5. | Read the failing line: it names the path or the condition. |

If you installed `.[memory]`, the first command that creates the index no longer prints a `WARN lance::dataset::write::insert` line on stderr (since 0.43.0 Sentinel sets `LANCEDB_LOG=error`; a value you set yourself wins). That line was information; if you still see a `WARN` from `/doctor`, it is the table above. If a command runs for minutes on a machine with little memory, see [A command takes too long](13-when-something-went-wrong.md#a-command-takes-too-long).

## How you type commands on each tool

Once installed, every command has four forms. They run the same code and write the same files.

| Where | Form | Example |
|-------|------|---------|
| Chat, Claude Code clone or Kilo Code | `/command PROJECT_ID [options]` | `/ingest ALTA_PROV --source ../compras/request_alta_en.md` |
| Chat, Codex or the Claude Code plugin | `sentinel /command PROJECT_ID [options]` | `sentinel /ingest ALTA_PROV --source ../compras/request_alta_en.md` |
| Terminal | `python -m sentinel /command PROJECT_ID [options]` | `python -m sentinel /ingest ALTA_PROV --source ../compras/request_alta_en.md` |
| An MCP client (optional) | the tool `sentinel_<command>` | listed in the [integrations appendix](18-appendix-integrations.md) |

**Claude Code, clone.** Open the repository folder and type commands as `/command`. Claude Code has its own `/init` and `/doctor`. If `/init` starts Claude Code's own built-in project setup instead of Sentinel's, send `/sentinel /init ALTA_PROV`; if `/doctor` runs Claude Code's own diagnostics, send `/sentinel /doctor`. The `/sentinel` command runs any Sentinel command from one entry point. The hook in `.claude/settings.json` denies a hand edit of `2_work/gaps.md`, `3_deliverables/brief/requirements.md`, `3_deliverables/brief/project-brief.md`, `3_deliverables/prd/*.md`, `3_deliverables/specs/*.md` and `3_deliverables/backlog/*.md` and names the owning command.

**Claude Code, plugin.** The plugin ships skills and the hook, not slash commands. Type `sentinel /gaps ALTA_PROV`, or ask in plain words ("show me the gaps for ALTA_PROV"); the `sentinel-command-router` skill runs the command. To call a skill explicitly, use the plugin prefix:

```text
/ignite-sentinel:sentinel-command-router /next ALTA_PROV
/ignite-sentinel:sentinel-discovery
/ignite-sentinel:sentinel-views
```

Workspaces are written in the folder you have open. Do not install the plugin in a clone: the skills would load twice.

**Codex.** Codex keeps some slash commands for itself, so always prefix:

```text
sentinel /init ALTA_PROV
sentinel /ingest ALTA_PROV --source ../compras/request_alta_en.md
sentinel /next ALTA_PROV
```

`ignite /COMMAND ...` works too. Codex reads `AGENTS.md` and the skills in `.agents/skills/`; the router skill turns the line into `python -m sentinel /COMMAND ...`, or `.\installers\sentinel.ps1 /COMMAND ...` when `python` is missing. The Claude Code plugin is not supported in Codex: use the clone.

**Kilo Code.** Open the repository root in VS Code and type commands directly in Kilo chat (`/ingest ALTA_PROV --source ../compras/request_alta_en.md`). Kilo's agents (`sentinel-discovery`, `sentinel-maturity`, `sentinel-specs`, `sentinel-backlog`, `sentinel-quality`, `sentinel-sync`, `sentinel-health`) give each stage its focus; select one or just ask. `kilo.jsonc` pre-approves `python -m sentinel *` (except `/setup`, which asks first) and protects governed artifacts. Fallback: `/sentinel /COMMAND ...`.

**Terminal.**

```powershell
python -m sentinel /COMMAND PROJECT_ID [OPTIONS]
python -m sentinel --help
```

Run it from the folder that holds `workspaces/`. With the wheel installed, `sentinel /COMMAND ...` works too. Leave chat for the terminal when the agent cannot execute commands under your policy, when you debug the Python setup, or when you script Sentinel (exit codes are listed in [Deliver and follow](06-deliver-and-follow.md#reading-results)).

## How Sentinel finds Python

| Launcher | Looks for Python in this order |
|----------|-------------------------------|
| Plugin (`python.sh`) | `SENTINEL_PYTHON`, then `python3`, `python`, `py -3` on `PATH` (skipping the Microsoft Store alias), then the usual Windows install folders. |
| Clone launcher (`installers/sentinel.ps1`) | `SENTINEL_PYTHON`, a `.venv` in the folder, `python`, `py`, the Codex Desktop bundled runtime. |
| Clone launcher (`installers/sentinel.sh`) | `SENTINEL_PYTHON`, `.venv/bin/python`, `python3`, `python`. |
| The clone's Claude Code hook (`.claude/hooks/python.sh`) | The same order as the plugin's `python.sh`. |
| MCP plugin | The command `python` on `PATH`. |
| The clone's slash commands (Claude Code and Kilo Code) | The command `python` on `PATH` (they run `python -m sentinel ...`). Without it the hook still works but the slash commands fail; use the clone launcher or `py -m sentinel` instead. |

Set `SENTINEL_PYTHON` to the full path of an approved interpreter to pin one. The MCP plugin and the slash commands do not read it.

## Troubleshooting

| Symptom | Cause and fix |
|---------|---------------|
| `python` is not recognized, or opens the Microsoft Store | Use `py -m sentinel /doctor`, the launcher in `installers/`, or set `SENTINEL_PYTHON`. |
| `No module named lancedb` | Not an error. Install `.[memory]` if you want vector retrieval, then run `/reindex PROJECT_ID`. |
| Kilo asks permission for every command | The invocation differs from the pre-approved `python -m sentinel *`, for example `py -m sentinel`. Approve once or use the documented form. |
| Claude Code's clone hook does nothing | The hook starts Python through `.claude/hooks/python.sh`, which tries `SENTINEL_PYTHON`, then `python3`/`python`/`py -3` on `PATH` (skipping the Microsoft Store alias), then the usual Windows install folders. If none is found, set `SENTINEL_PYTHON` to the full path of `python.exe`. |
| A command exits with 6 | Another command holds the workspace. See the [admin guide](19-appendix-security-admin.md#the-workspace-lock). |
| `/doctor` exits with 5 | At least one check is `FAIL`; `WARN` lines never fail it. Read the `FAIL` line: it names the path or condition (Python older than 3.10, a folder Sentinel cannot write to, an unredacted original tracked by git). See [Reading a `/doctor` result](#reading-a-doctor-result). |
| `/doctor` warns `legacy workspaces` | A workspace from Sentinel 0.5x (or layout 2) runs only `/migrate`, `/doctor`, `/dashboard`, `/status` and `/next` until it is moved. Ask: "Show me what migrating ALTA_PROV would do", then "Move it". See [An old workspace must be migrated](13-when-something-went-wrong.md#an-old-workspace-must-be-migrated). |
| `/doctor` warns `leftover input folder` | Files in an `input/` folder are not read. Drop each one in its project's `1_sources/<kind>/` and ask the assistant to pick up new files (`/sync PROJECT_ID`). |

## Next

- [Your first project](03-first-project.md), the first run from a request to a brief
- [What is Ignite Sentinel](01-what-is-ignite-sentinel.md), if you have not read it yet
- Your tool in detail: [integrations appendix](18-appendix-integrations.md) (Claude Code, Codex, Kilo Code)
- [Secure, offline and VDI use](19-appendix-security-admin.md)
- [Command reference](16-command-reference.md)

---

**Next:** [Your first project](03-first-project.md) · [Guide index](00-user-guide.md)
