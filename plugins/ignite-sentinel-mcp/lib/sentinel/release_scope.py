"""IMP-267b (H17a): derivations by release, `--release rN`.

PRD, specs, backlog, slice plan, `/quality`, `/view`, `/validate`, `/trace`, `/story-status`,
`/status` and `/next` accept a release of a confirmed series. The compilers are not
forked: the command runs unchanged inside a mirror workspace whose brief is the
release brief, and its outputs are mirrored back:

* mirror: `workspaces/<P>/.series_work/<rN>/workspaces/<P>/` (the command sees it
  as the project, so every path the pipeline knows stays the same);
* input: `02_requirements/<rN>/project-brief.md` as the mirror's brief. Raw input,
  discovery, settings and config come from the project. The EARS rows of
  `requirements.md` are emptied: the release brief is the input, the whole-project
  requirements would leak every release into every other;
* outputs: `03_specs/<rN>/`, `04_backlog/<rN>/`, `06_traceability/<rN>/` and
  `08_context_packs/<rN>/`, with the paths inside the text rewritten to them;
* state: the release keeps its own lifecycle (phase, stories, gates, acceptance
  criteria freezes, fingerprints) in the mirror; the project's `state.json` is not
  touched. The acceptance criteria freeze applies per release when its stories go
  to construction;
* the readiness verdict knows the release it covers.

Without `--release` nothing changes: same paths, same outputs (the invariant).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
from pathlib import Path
from typing import Any, Iterator

from .commands import RELEASE_COMMANDS as _REGISTRY_RELEASE_COMMANDS
from .core.paths import is_absolute_path, workspace_relative
from .release_split import ReleaseSplitError
from .split_proposal import RELEASE_ID_RE

WORK_DIR = ".series_work"
MIRRORED = ("03_specs", "04_backlog", "05_quality", "06_traceability", "08_context_packs")
# 07_changes is input (the source log the brief's `sources` citations resolve to); it is not mirrored back
NOT_COPIED = {*MIRRORED, "memory.lancedb", WORK_DIR, "state.json"}
TEXT_SUFFIXES = {".md", ".html", ".json", ".txt", ".mdx", ".csv"}
# what the release's own pipeline writes into state: kept in the mirror, never taken from the project.
# IMP-448 (H28-07): `health` is not here: it is a cache of the release's own `/health`, not pipeline state (the
# project's is never copied and the mirror's own is dropped at each refresh: nothing reads it, see MIRROR_DROPPED);
# `readiness_stage` stays (it is the release's own stage).
RELEASE_STATE_KEYS = {
    "phase", "readiness_stage", "metrics", "prd_section_readiness", "specs_gate", "specs_gate_warnings",
    "story_lifecycle", "story_replacements", "story_gates", "acceptance_criteria_freezes", "stale_spec_units", "derived_source_fingerprints",
    "artifact_hashes", "command_log", "last_command", "last_command_at",
    "implementation_feedback",  # IMP-441 (D-29): the feedback of a release is the release's, not the project's
}
MIRROR_DROPPED = {"health"}  # a cache of `/health`: neither copied from the project nor kept from the previous mirror
# IMP-441 (D-29): the feedback outputs of the mirror go to `<folder>/<rN>/`; the project's own are not copied into the mirror
FEEDBACK_DIR = ("07_changes", "05_implementation_feedback")
FEEDBACK_GAPS = ("01_discovery", "implementation_feedback_gaps.md")
PATH_OPTIONS = ("--evidence", "--override", "--source", "--theme")
RELEASE_COMMANDS = _REGISTRY_RELEASE_COMMANDS  # IMP-303: from the single command registry
_ACTIVE: dict[str, str] = {}


def active_release() -> str | None:
    """The release the current command runs for, or None outside a release scope."""
    return _ACTIVE.get("release")


def active_main() -> Path | None:
    """The project workspace behind the current release scope (IMP-269: its partition says what is closed)."""
    return Path(_ACTIVE["main"]) if _ACTIVE.get("main") else None


def release_verdict(project_id: str, rid: str) -> dict[str, Any] | None:
    """A release's own readiness verdict, read from its mirror as it is (nothing refreshed). None if not derived."""
    from .core.paths import repo_root
    from .readiness_verdict import build_readiness_verdict

    root = repo_root().resolve()
    mirror_root = root / "workspaces" / project_id / WORK_DIR / rid
    if not (mirror_root / "workspaces" / project_id / "state.json").is_file():
        return None
    _ACTIVE.update(release=rid, main=str(root / "workspaces" / project_id))
    try:
        with _in_dir(mirror_root):
            return build_readiness_verdict(project_id, release=rid)  # IMP-448: the release scope of the one computation
    finally:
        _ACTIVE.pop("release", None)
        _ACTIVE.pop("main", None)


def _series_releases(base: Path) -> list[str]:
    from .core.io import read_json

    partition = read_json(base / "02_requirements" / "series" / "partition.json", None)
    if not isinstance(partition, dict) or partition.get("status") != "confirmed":
        raise ReleaseSplitError("--release needs a confirmed release series; run /split --confirm first", gate=True)
    series = read_json(base / "02_requirements" / "series" / "series_map.json", None)
    return list((series or {}).get("releases") or []) if isinstance(series, dict) else []


def _strip_ears(text: str) -> str:
    from .compilers.specs import strip_out_of_force_section

    text = strip_out_of_force_section(text)  # H29-04: whole-project EARS rows out of force are not carried either
    out, skipping = [], False
    for line in text.splitlines():
        if line.strip().startswith("## "):
            skipping = line.strip() == "## Normalized Requirements (EARS)"
            if skipping:
                out += [line, "", "Release scope: the release brief is the input; whole-project EARS rows are not carried.", ""]
                continue
        if not skipping:
            out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def _release_compile_report(report: Any, brief_text: str) -> Any:
    """The project's compile report with the fill sites of the marks the release brief keeps."""
    from .brief_model import V2_PENDING_RE, parse_brief

    if not isinstance(report, dict):
        return report
    model = parse_brief(brief_text)
    sites = []
    for number, line in enumerate(brief_text.splitlines(), start=1):
        for match in V2_PENDING_RE.finditer(line):
            place = model.section_id_at_line(number)
            sites.append({"id": f"{place}/release-{number}", "gap": (match.group("gap") or "").strip()})
    return {**report, "fill_sites": sites}


def _sync_graph(main_graph: dict[str, Any], mirror_graph: dict[str, Any], relative_path: Any) -> dict[str, Any]:
    """Project input nodes (raw, discovery, requirements), plus the release's own derived nodes.

    IMP-301: graph paths are relative to the workspace, so an input node keeps its
    path in the mirror; `relative_path` also maps a 0.9.0 absolute path.
    """
    inputs = []
    for node in main_graph.get("nodes", []):
        relative = relative_path(node.get("path", ""))
        if is_absolute_path(relative):
            continue
        top = relative.split("/")[0]
        if top in ("00_raw", "01_discovery") or (top == "02_requirements" and relative.count("/") == 1):
            inputs.append({**node, "path": relative})
    input_ids = {n.get("id") for n in inputs}
    derived = [n for n in mirror_graph.get("nodes", []) if n.get("id") not in input_ids]
    ids = input_ids | {n.get("id") for n in derived}
    edges, seen = [], set()
    for edge in [*main_graph.get("edges", []), *mirror_graph.get("edges", [])]:
        key = json.dumps(edge, sort_keys=True)
        if key not in seen and edge.get("from") in ids and edge.get("to") in ids:
            seen.add(key)
            edges.append(edge)
    return {**mirror_graph, "nodes": inputs + derived, "edges": edges}


def _not_copied(relative: Path) -> bool:
    """IMP-441: the project's feedback outputs (and the `<rN>/` folders of release outputs) stay out of the mirror."""
    parts = relative.parts
    if parts[:2] == FEEDBACK_DIR or parts[:2] == FEEDBACK_GAPS:
        return True
    return len(parts) > 1 and parts[0] == FEEDBACK_GAPS[0] and bool(RELEASE_ID_RE.match(parts[1]))


def _copy_tree(src: Path, dst: Path, base: Path | None = None) -> None:
    from .core.io import copy_file_if_changed

    if src.is_dir():
        for path in sorted(p for p in src.rglob("*") if p.is_file()):
            if base is not None and _not_copied(path.relative_to(base)):
                continue
            copy_file_if_changed(path, dst / path.relative_to(src))
    elif src.is_file():
        copy_file_if_changed(src, dst)


def prepare_mirror(project_id: str, rid: str, root: Path) -> Path:
    """Refresh the release mirror from the project; return the mirror root (the cwd to run in)."""
    from .core.io import read_json, remove, write_json_if_changed as write_json, write_text_if_changed as write_text

    main = root / "workspaces" / project_id
    if not RELEASE_ID_RE.match(rid):
        raise ReleaseSplitError(f"{rid!r} is not a release id (r<N> or r<N>.<M>)")
    releases = _series_releases(main)
    if rid not in releases:
        # IMP-441: the refusal names a release of the series to run instead
        step = f"Run /next {project_id} --release {releases[0]}." if releases else f"Run /next {project_id}."
        raise ReleaseSplitError(f"{rid} is not a release of the confirmed series", next_step=step)
    brief = main / "02_requirements" / rid / "project-brief.md"
    if not brief.is_file():
        raise ReleaseSplitError(f"{brief.as_posix()} is missing; the series compiles at /split --confirm", gate=True)
    gitignore = main / ".gitignore"
    if gitignore.is_file():
        # IMP-361: a workspace created before the rule existed gets it before its first mirror is written.
        from .workspace import ensure_release_paths_ignored

        ensure_release_paths_ignored(gitignore)
    mirror_root = main / WORK_DIR / rid
    mirror = mirror_root / "workspaces" / project_id
    previous_state = read_json(mirror / "state.json", {}) if (mirror / "state.json").exists() else {}
    for child in sorted(main.iterdir()):
        if child.name in NOT_COPIED or child.name == "02_requirements":
            continue
        _copy_tree(child, mirror / child.name, main)
    requirements = main / "02_requirements"
    # IMP-435 (C-15): the files the mirror rewrites are built from the project's copy, never copied first and then
    # rewritten, so a mirror already up to date is not written at all.
    derived = {"project-brief.md", "requirements.md", "brief_compile_report.json"}
    for child in sorted(requirements.iterdir()):
        if child.is_file() and child.name not in derived:
            _copy_tree(child, mirror / "02_requirements" / child.name)
    brief_text = brief.read_text(encoding="utf-8")
    write_text(mirror / "02_requirements" / "project-brief.md", brief_text)
    if (requirements / "requirements.md").is_file():
        write_text(mirror / "02_requirements" / "requirements.md",
                   _strip_ears((requirements / "requirements.md").read_text(encoding="utf-8")))
    if (requirements / "brief_compile_report.json").is_file():
        write_json(mirror / "02_requirements" / "brief_compile_report.json",
                   _release_compile_report(read_json(requirements / "brief_compile_report.json", None), brief_text))
    for stale in ("split_assessment.json", "split_assessment.md"):
        if (mirror / "01_discovery" / stale).exists():
            remove(mirror / "01_discovery" / stale)  # the mirror's own copy; the project keeps its assessment
    main_state = read_json(main / "state.json", {}) or {}
    state = {k: v for k, v in main_state.items() if k not in RELEASE_STATE_KEYS | MIRROR_DROPPED}
    state.update({k: v for k, v in previous_state.items() if k in RELEASE_STATE_KEYS or (k not in main_state and k not in MIRROR_DROPPED)})
    state["release_scope"] = rid
    write_json(mirror / "state.json", state)
    graph = mirror / "06_traceability" / "traceability_graph.json"
    main_graph = read_json(main / "06_traceability" / "traceability_graph.json", {"nodes": [], "edges": []})
    mirror_graph = read_json(graph, {"nodes": [], "edges": []}) if graph.exists() else {"nodes": [], "edges": []}
    write_json(graph, _sync_graph(main_graph, mirror_graph, lambda value: workspace_relative(project_id, value, root)))
    return mirror_root


def remap(text: str, project_id: str, rid: str, root: Path) -> str:
    """Mirror paths in a text → the release paths of the project."""
    main = (root / "workspaces" / project_id).resolve()
    mirror = (main / WORK_DIR / rid / "workspaces" / project_id).resolve()
    for src, dst in ((mirror.as_posix(), main.as_posix()), (str(mirror), str(main)),
                     (str(mirror).replace("\\", "\\\\"), str(main).replace("\\", "\\\\"))):
        text = text.replace(src, dst)
    folders = "|".join(MIRRORED)
    text = re.sub(rf"(?<![\w.-])({folders})([/\\]{{1,2}})(?!{re.escape(rid)}[/\\])", rf"\1\2{rid}\2", text)
    text = re.sub(rf"(?<![\w.-])07_changes([/\\]{{1,2}})05_implementation_feedback(?![\w.-])([/\\]{{1,2}})(?!{re.escape(rid)}[/\\])",
                  rf"07_changes\g<1>05_implementation_feedback\g<2>{rid}\g<2>", text)
    text = re.sub(rf"(?<![\w.-])01_discovery([/\\]{{1,2}})(?=implementation_feedback_gaps\.md)", rf"01_discovery\g<1>{rid}\g<1>", text)
    text = re.sub(r"(?<![\w.-])02_requirements([/\\]{1,2})project-brief\.md", rf"02_requirements\g<1>{rid}\g<1>project-brief.md", text)
    return text


def mirror_outputs(project_id: str, rid: str, root: Path) -> list[str]:
    """Mirror the release's outputs to `<folder>/<rN>/`, paths inside rewritten. Returns the written files.

    IMP-435 (C-15): a file whose bytes did not change is left untouched, so a read-only command run with `--release`
    (`/status`, `/next`, `/validate`, `/view`) does not move the modification time of every release output."""
    from .core.io import copy_file_if_changed, remove, write_text_if_changed

    main = root / "workspaces" / project_id
    mirror = main / WORK_DIR / rid / "workspaces" / project_id
    written: list[str] = []
    for folder in MIRRORED:
        src, dst = mirror / folder, main / folder / rid
        if not src.is_dir():
            continue
        produced = set()
        for path in sorted(p for p in src.rglob("*") if p.is_file()):
            relative = path.relative_to(src)
            if relative.parts and relative.parts[0] == "memory.lancedb":
                continue
            target = dst / relative
            produced.add(target)
            if path.suffix.lower() in TEXT_SUFFIXES:
                changed = write_text_if_changed(target, remap(path.read_text(encoding="utf-8", errors="replace"), project_id, rid, root))
            else:
                changed = copy_file_if_changed(path, target)
            if changed:
                written.append(target.as_posix())
        for old in sorted(p for p in dst.rglob("*") if p.is_file()) if dst.is_dir() else []:
            if old not in produced:
                remove(old)  # a generated mirror file the release no longer produces
    # IMP-441 (D-29): the feedback of the release, kept under the release's own folder
    for parts in (FEEDBACK_DIR, FEEDBACK_GAPS):
        src = mirror.joinpath(*parts)
        dst = main.joinpath(parts[0], rid) if parts is FEEDBACK_GAPS else main.joinpath(*parts, rid)
        if parts is FEEDBACK_GAPS:
            dst = dst / parts[1]
        files = [src] if src.is_file() else sorted(p for p in src.rglob("*") if p.is_file()) if src.is_dir() else []
        for path in files:
            target = dst if src.is_file() else dst / path.relative_to(src)
            changed = (write_text_if_changed(target, remap(path.read_text(encoding="utf-8", errors="replace"), project_id, rid, root))
                       if path.suffix.lower() in TEXT_SUFFIXES else copy_file_if_changed(path, target))
            if changed:
                written.append(target.as_posix())
    return written


def scoped_argv(argv: list[str]) -> tuple[str | None, list[str]]:
    """(release, argv without --release and with path options made absolute)."""
    out: list[str] = []
    release = None
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--release" and index + 1 < len(argv):
            release, index = argv[index + 1], index + 2
            continue
        if arg.startswith("--release="):
            release, index = arg.split("=", 1)[1], index + 1
            continue
        if arg in PATH_OPTIONS and index + 1 < len(argv):
            value = argv[index + 1]
            out += [arg, str(Path(value).resolve()) if Path(value).exists() else value]
            index += 2
            continue
        out.append(arg)
        index += 1
    return release, out


@contextlib.contextmanager
def _in_dir(path: Path) -> Iterator[None]:
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


def run_release_command(argv: list[str], project_id: str, rid: str) -> int:
    """Run one CLI command for a release, inside its mirror, and mirror the outputs back."""
    import sys

    from .cli import main
    from .core.paths import repo_root

    root = repo_root().resolve()
    mirror_root = prepare_mirror(project_id, rid, root)
    out, err = io.StringIO(), io.StringIO()
    _ACTIVE.update(release=rid, main=str(root / "workspaces" / project_id))
    try:
        with _in_dir(mirror_root), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
    finally:
        _ACTIVE.pop("release", None)
        _ACTIVE.pop("main", None)
    mirror_outputs(project_id, rid, root)
    sys.stdout.write(remap(out.getvalue(), project_id, rid, root))
    sys.stderr.write(remap(err.getvalue(), project_id, rid, root))
    return code


