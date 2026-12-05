"""IMP-451 (0.50.0, H28 2d, Task 1b): build `legacy_047/`, a workspace produced by the real commands of release 0.47.0.

Run once by hand, from the repository root (it is not part of the suite):

    python tests/fixtures/h28_2d/build_legacy.py

What it does:

1. `git archive v0.47.0 sentinel` into a temporary folder: the 0.47.0 runtime, without touching any worktree.
2. In a second temporary folder it runs, with that runtime (`python -m sentinel`, `SENTINEL_MEMORY_BACKEND=json`), the walks
   H28-2D-02 and H28-2D-01 of `tests/test_guide_scenarios_h28_2d.py` (synthetic Compras / supplier registration, English):
   a project up to its backlog, a story set Ready, a second acceptance answer that replaces a rule (acceptance criteria
   delta), the review of that note's semantic marker, a project refinement, a change answered with `Affects`, derived to
   its stories and refined, and last a `/sync` note that touches a spec unit (stories marked Stale). 0.47.0 numbers four kinds of events `CHG-nnn` (the "ghost" change numbers 0.50.0 removes):
   the answer records of a change, the change refinement, the Stale marks and the acceptance criteria delta. The last
   `/sync` note leaves a semantic review pending (`/trace --reviewed EVT-nnn`): no 0.47.0 command records that review
   under a `CHG` id (project `/sync` is `EVT` since 0.42.0), so the pending marker is an `EVT` one.
3. Copies `workspaces/ALTA_PROV` into `legacy_047/` (archives are never committed, IMP-003; the folder's
   `.gitattributes` says `-text`, so `* text=auto` never rewrites the bytes the stored source hashes depend on) without `memory.lancedb/` (rebuilt by `/reindex`) and
   `08_context_packs/views/`, replacing the absolute path of the build folder with `{WORK}` (the test puts its own folder
   back) and writes `expected.json`: the ids each step printed and the `/health` and `/validate` verdicts of 0.47.0.

It prints the size (about 0.9 MB: every generated pack is kept, because `/validate` checks them) and fails if an absolute path of the build or the user's home is left in any file.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INC9B = ROOT / "tests" / "fixtures" / "inc9b"
INPUTS = HERE / "inputs"
TARGET = HERE / "legacy_047"
TAG = "v0.47.0"
P = "ALTA_PROV"
PLACEHOLDER = "{WORK}"

FILES = {
    INC9B: ["request_alta_en.md", "answers_alta_en.md", "sync_note_board_en.md", "sync_analysis_board_en.json",
            "sync_answer_acceptance_en.md", "refinement_alta_en.json", "change_modify_request_en.md",
            "change_modify_scope_en.md", "change_modify_answers_en.md", "change_modify_rules_affects_en.md"],
    INPUTS: ["sync_unit_note_en.md", "change_refinement_delegate_en.json"],
}


def runtime(folder: Path) -> Path:
    """The `sentinel` package of the tag, extracted under `folder` (no worktree, no checkout)."""
    archive = subprocess.run(["git", "archive", "--format=tar", TAG, "sentinel"], cwd=ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(folder)
    return folder


class Walk:
    def __init__(self, code_root: Path, work: Path) -> None:
        self.env = {**os.environ, "PYTHONPATH": str(code_root), "SENTINEL_MEMORY_BACKEND": "json", "PYTHONIOENCODING": "utf-8"}
        self.work = work
        self.printed: dict[str, dict] = {}

    def run(self, key: str, *argv: str) -> dict:
        done = subprocess.run([sys.executable, "-m", "sentinel", f"/{argv[0]}", *argv[1:]], cwd=self.work, env=self.env,
                              capture_output=True, text=True, encoding="utf-8")
        if done.returncode != 0:
            raise SystemExit(f"{key}: {' '.join(argv)} exited {done.returncode}\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")
        try:
            payload = json.loads(done.stdout)
        except ValueError:
            payload = {}
        self.printed[key] = payload
        return payload


def walk(w: Walk) -> dict:
    ids: dict[str, object] = {}
    w.run("init", "init", P)
    w.run("ingest", "ingest", P, "--source", "input/request_alta_en.md")
    w.run("brief", "brief", P, "--profile", "UI", "--genesis", "greenfield")
    w.run("answers", "resolve-gaps", P, "--source", "input/answers_alta_en.md")
    for step in ("specs", "backlog", "quality"):
        w.run(step, step, P)
    ids["ready"] = w.run("ready", "story-status", P, "--story", "US-001", "--set", "Ready")["event_id"]
    sync = w.run("sync_board", "sync", P, "--source", "input/sync_note_board_en.md", "--analysis", "input/sync_analysis_board_en.json")
    ids["sync_board"] = sync["event_id"]
    w.run("accept", "gaps", P, "--id", sync["change_analysis"]["opened"][0], "--disposition", "accepted")
    ids["second_acceptance"] = w.run("second_acceptance", "resolve-gaps", P, "--source", "input/sync_answer_acceptance_en.md")["event_id"]
    w.run("specs_2", "specs", P)
    w.run("backlog_2", "backlog", P)
    w.run("backlog_status", "backlog-status", P)
    w.run("reviewed", "trace", P, "--reviewed", ids["sync_board"], "--reason", "the board note was answered by the second acceptance answer")
    ids["project_refinement"] = w.run("refine", "refine-backlog", P, "--source", "input/refinement_alta_en.json")["refinement_id"]
    cid = w.run("change", "ingest", P, "--source", "input/change_modify_request_en.md", "--change")["change_id"]
    ids["change"] = cid
    ids["change_answers"] = [w.run(f"change_{name}", "resolve-gaps", P, "--source", f"input/change_modify_{name}_en.md", "--change", cid)["resolution_id"]
                             for name in ("scope", "answers", "rules_affects")]
    for step in ("brief", "specs", "backlog"):
        w.run(f"change_{step}", step, P, "--change", cid)
    ids["change_stale"] = w.printed["change_backlog"].get("stale", [])
    retarget_refinement(w.work, cid)
    ids["change_refinement"] = w.run("change_refine", "refine-backlog", P, "--source", "input/change_refinement_delegate_en.json",
                                     "--change", cid)["refinement_id"]
    ids["sync_unit"] = w.run("sync_unit", "sync", P, "--source", "input/sync_unit_note_en.md")["event_id"]
    return ids


def retarget_refinement(work: Path, cid: str) -> None:
    """Point the proposal at the change unit that holds its citation (its number depends on the units before it)."""
    path = work / "input" / "change_refinement_delegate_en.json"
    draft = json.loads(path.read_text(encoding="utf-8"))
    quote = draft["proposals"][0]["citations"][0]
    units = sorted((work / "workspaces" / P / "03_specs" / cid / "units").glob("SPEC-U-*.md"))
    draft["proposals"][0]["source_units"] = [next(u.stem for u in units if quote in u.read_text(encoding="utf-8"))]
    path.write_text(json.dumps(draft, indent=2), encoding="utf-8")


def ghost_nodes(work: Path) -> dict[str, str]:
    graph = json.loads((work / "workspaces" / P / "06_traceability" / "traceability_graph.json").read_text(encoding="utf-8"))
    return {n["id"]: n["type"] for n in graph["nodes"] if str(n["id"]).startswith(("CHG-", "EVT-"))}


def verdicts(w: Walk) -> dict:
    health = w.run("health", "health", P)
    validate = w.run("validate", "validate", P)
    return {"health": {"verdict": health.get("verdict"), "findings": health.get("findings", []), "warnings": health.get("warnings", [])},
            "validate": {"verdict": validate.get("verdict"), "findings": validate.get("findings", [])}}


def copy_out(work: Path) -> int:
    """Copy the workspace with the build folder replaced by `{WORK}`; returns its size. Refuses a leftover personal path."""
    source = work / "workspaces" / P
    needles = sorted({str(work), work.as_posix(), str(work).replace("\\", "\\\\")}, key=len, reverse=True)
    home = str(Path.home())
    forbidden = {home, Path(home).as_posix(), home.replace("\\", "\\\\"), Path(home).name}
    if TARGET.exists():
        shutil.rmtree(TARGET)
    size = 0
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if not path.is_file() or relative.parts[0] == "memory.lancedb" or "views" in relative.parts[:2]:
            continue
        data = path.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        if text is not None:
            for needle in needles:
                text = text.replace(needle, PLACEHOLDER)
            leaked = [item for item in forbidden if item and item in text]
            if leaked:
                raise SystemExit(f"{relative}: personal path left: {leaked}")
            data = text.encode("utf-8")
        target = TARGET / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        size += len(data)
    return size


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="h28_2d_code_") as code, tempfile.TemporaryDirectory(prefix="h28_2d_work_") as tmp:
        code_root = runtime(Path(code))
        work = Path(tmp).resolve()
        (work / "input").mkdir()
        for folder, names in FILES.items():
            for name in names:
                shutil.copy(folder / name, work / "input" / name)
        w = Walk(code_root, work)
        ids = walk(w)
        expected = {"built_with": TAG, "printed_ids": ids, "nodes": ghost_nodes(work), **verdicts(w)}
        size = copy_out(work)
        (HERE / "expected.json").write_text(json.dumps(expected, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"bytes": size, "nodes": expected["nodes"], "health": expected["health"]["verdict"],
                      "validate": expected["validate"]["verdict"]}, indent=2))


if __name__ == "__main__":
    main()
