"""IMP-267b (H17a): derivations by release, `--release rN`.

PRD, specs, backlog, slice plan, `/quality`, `/view`, `/validate`, `/trace`, `/story-status`,
`/status` and `/next` accept a release of a confirmed series. The compilers are not
forked: the command runs unchanged inside a mirror workspace whose brief is the
release brief, and its outputs are mirrored back:

* mirror: the `series_work_dir` of the project, then `<rN>/`, then the workspace of the
  project nested in it (`workspaces/<P>/` in the 0.5x layout, `workspaces/_own/projects/<P>/` in
  the H29a one; the command sees it as the project, so every path the pipeline knows stays the same);
* input: the brief of the release (`layout` key `brief` with `release=rN`) as the mirror's brief. Raw input,
  discovery, settings and config come from the project. The EARS rows of
  `requirements.md` are emptied: the release brief is the input, the whole-project
  requirements would leak every release into every other;
* outputs: the specs, backlog, quality, traceability and packs folders (and, in H29a, the
  deliverables and state files that sit outside them) in their release form (`release=rN`),
  with the paths inside the text rewritten to them;
* state: the release keeps its own lifecycle (phase, stories, gates, acceptance
  criteria freezes, fingerprints) in the mirror; the project's state file is not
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
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Iterator

from .commands import RELEASE_COMMANDS as _REGISTRY_RELEASE_COMMANDS
from .core import layout
from .core.paths import is_absolute_path, workspace_path, workspace_path_for, workspace_relative
from .release_split import ReleaseSplitError
from .split_proposal import RELEASE_ID_RE

# The folders the release's pipeline writes (mirrored back to their release form, `release=rN`). In the 0.5x layout
# they hold everything the pipeline writes; in H29a the deliverables, the work reports and the state files are apart,
# so the files that sit outside those folders are listed too (the 0.5x layout nests them: they drop out as inner paths).
_OUTPUT_DIR_KEYS = ("specs_dir", "backlog_dir", "quality_dir", "traceability_dir", "packs_dir", "views_dir",
                    # R19: sat inside those folders in the 0.5x layout (they nest); H29a gives them their own release form
                    "compositions_dir", "refinements_dir", "self_review_dir", "requests_dir", "acceptance_evidence_dir",
                    "exports_dir", "synthetic_dir",
                    # R22: inside `06_traceability` in the 0.5x layout; H29a keeps it in `.sentinel/state`
                    "gate_overrides_dir")
_OUTPUT_FILE_KEYS = ("prd", "readiness_audit", "health_report", "health_report_json", "graph", "implementation_readiness",
                     "slice_plan_json", "backlog_generation", "backlog_report", "specs_generation", "ctx_lifecycle",
                     # R22: inside `06_traceability` / `08_context_packs` in the 0.5x layout; H29a keeps them in state
                     "id_registry", "retired_ids", "command_protocol_log", "assumptions_projection")
# the source log (the other `sources` the brief cites resolve to) is input, not mirrored back; neither is the memory,
# the mirrors themselves or the project's state file
_NOT_COPIED_KEYS = ("memory_dir", "series_work_dir", "state")
# H29a (spec §3.3): the unredacted originals of in-place redactions never leave their folder, not even into a mirror's
# cache (no 0.5x form, so outside the legacy-equivalence exclusions)
_NEVER_COPIED_V2_KEYS = ("originals_dir",)
# IMP-441 (D-29): the feedback outputs of the mirror go to their release form; the project's own are not copied into the mirror
_FEEDBACK_DIR_KEY, _FEEDBACK_FILE_KEY = "feedback_dir", "feedback_gaps"
# R22: the change-scoped outputs the 0.5x output folders carried back (the specs and the exports folders)
_CHANGE_OUTPUT_FILE_KEYS = ("change_specs_report", "sealed_change_brief")
# H29a: the files the 0.5x layout kept under the requirements folder, apart from the brief (series, prototype)
_REQUIREMENTS_PEER_KEYS = ("series_partition", "scope_changes_md", "prototype_inventory_json", "prototype_inventory_md",
                           "prototype_manual_md")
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
PATH_OPTIONS = ("--evidence", "--override", "--source", "--theme")
RELEASE_COMMANDS = _REGISTRY_RELEASE_COMMANDS  # IMP-303: from the single command registry
_ACTIVE: dict[str, str] = {}


def active_release() -> str | None:
    """The release the current command runs for, or None outside a release scope."""
    return _ACTIVE.get("release")


def active_main() -> Path | None:
    """The project workspace behind the current release scope (IMP-269: its partition says what is closed)."""
    return Path(_ACTIVE["main"]) if _ACTIVE.get("main") else None


def work_dir() -> str:
    """The folder of the release mirrors, relative to the project workspace (`layout` key `series_work_dir`)."""
    return layout.rel("series_work_dir")


def _nested_workspace(root: Path, project_id: str) -> Path:
    """The project workspace as the command sees it inside a mirror root: the mirror is its own `_own` client in H29a."""
    if layout.ACTIVE == "legacy":
        return root / "workspaces" / project_id
    return workspace_path_for(project_id, layout.DEFAULT_CLIENT, root)


def mirror_workspace(main: Path, project_id: str, rid: str) -> Path:
    """The workspace of release `rid` (the mirror the release's commands run in) under the project workspace `main`."""
    return _nested_workspace(main / work_dir() / rid, project_id)


def release_verdict(project_id: str, rid: str) -> dict[str, Any] | None:
    """A release's own readiness verdict, read from its mirror as it is (nothing refreshed). None if not derived."""
    from .core.paths import repo_root
    from .readiness_verdict import build_readiness_verdict

    root = repo_root().resolve()
    main = workspace_path(project_id, root)
    mirror_root = main / work_dir() / rid
    if not layout.artifact_path(_nested_workspace(mirror_root, project_id), "state").is_file():
        return None
    _ACTIVE.update(release=rid, main=str(main))
    try:
        with _in_dir(mirror_root):
            return build_readiness_verdict(project_id, release=rid)  # IMP-448: the release scope of the one computation
    finally:
        _ACTIVE.pop("release", None)
        _ACTIVE.pop("main", None)


def _series_releases(base: Path) -> list[str]:
    from .core.io import read_json

    partition = read_json(layout.artifact_path(base, "series_partition"), None)
    if not isinstance(partition, dict) or partition.get("status") != "confirmed":
        raise ReleaseSplitError("--release needs a confirmed release series; run /split --confirm first", gate=True)
    series = read_json(layout.artifact_path(base, "series_map"), None)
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


def _under(relative: str, root: str) -> bool:
    return relative == root or relative.startswith(root + "/")


def _state_json_root(key: str) -> str | None:
    """Where the JSON files of the folder `key` live when they are not in the folder (H29a), else None."""
    entry = layout.CATALOG[key]
    if not (entry.dir and entry.v2_json) or layout.ACTIVE == "legacy":
        return None
    root = layout.rel(key, name="x.json").rsplit("/", 1)[0]
    return None if root == layout.rel(key) or root == layout.STATE else root  # `.sentinel/state` itself holds too much


def _json_root_release(key: str, rid: str) -> str:
    return layout.rel(key, name="x.json", release=rid).rsplit("/", 1)[0]


def output_pairs(rid: str) -> list[tuple[str, str, bool]]:
    """(the path in the mirror, where the project keeps it for `rid`, is a folder) of everything the release writes.

    Workspace-relative, from the catalog: the specs folder `<specs>` -> `<specs>/r2` in the 0.5x layout and
    `3_deliverables/specs` -> `3_deliverables/releases/R2/specs` in H29a, with the state JSON of a folder
    (`.sentinel/state/specs` -> `.sentinel/state/releases/r2/specs`) and the files that sit outside the folders. Inner paths drop out."""
    candidates: list[tuple[str, str, bool, str]] = []
    for key in _OUTPUT_DIR_KEYS:
        candidates.append((layout.rel(key), layout.rel(key, release=rid), True, key))
        if (json_root := _state_json_root(key)) is not None:
            candidates.append((json_root, _json_root_release(key, rid), True, key))
    for key in _OUTPUT_FILE_KEYS:
        candidates.append((layout.rel(key), layout.rel(key, release=rid), False, key))
    kept = {path.as_posix() for path in layout.outermost(Path(source) for source, *_ in candidates)}
    pairs: list[tuple[str, str, bool]] = []
    for source, target, is_dir, _key in candidates:
        if source in kept and all(source != other for other, *_ in pairs):
            pairs.append((source, target, is_dir))
    return pairs


def change_output_pairs(mirror: Path, rid: str) -> list[tuple[str, str, bool]]:
    """R22: the outputs a change holds in the mirror, to the change's release form. The 0.5x output folders carried a
    change's files inside them (`<specs>/CHG-001/...` -> `<specs>/rN/CHG-001/...`); H29a keeps a change in its own
    folders (`4_changes/CHG-001/`, `.sentinel/state/changes/CHG-001/`), so each output pair gets its change form. None
    in the 0.5x layout, where the folder pairs already carry them."""
    if layout.ACTIVE == "legacy":
        return []
    changes = sorted({path.name for root in (mirror / layout.DOORS[3], mirror / layout.STATE / "changes",
                                             mirror / layout.CACHE / "changes") if root.is_dir()
                      for path in root.iterdir() if path.is_dir() and re.fullmatch(r"CHG-\d+", path.name)})
    pairs = [(layout.change_form(source, cid), layout.change_form(target, cid), is_dir)
             for cid in changes for source, target, is_dir in output_pairs(rid)]
    for cid in changes:  # a change's own outputs outside those folders (the sealed brief sits in its brief folder)
        for key in _CHANGE_OUTPUT_FILE_KEYS:
            source = layout.rel(key, change=cid)
            if not any(source == other or (is_dir and source.startswith(other + "/")) for other, _t, is_dir in pairs):
                pairs.append((source, layout.rel(key, change=cid, release=rid), False))
    return pairs


def _feedback_pairs(rid: str) -> list[tuple[str, str, bool]]:
    """The feedback of a release (IMP-441, D-29): its folder (and state JSON) and its gaps file, in their release form."""
    pairs = [(layout.rel(_FEEDBACK_DIR_KEY), layout.rel(_FEEDBACK_DIR_KEY, release=rid), True)]
    if (json_root := _state_json_root(_FEEDBACK_DIR_KEY)) is not None:
        pairs.append((json_root, _json_root_release(_FEEDBACK_DIR_KEY, rid), True))
    pairs.append((layout.rel(_FEEDBACK_FILE_KEY), layout.rel(_FEEDBACK_FILE_KEY, release=rid), False))
    return pairs


def _release_form_roots() -> list[str]:
    """H29a: the folders that hold the release forms of the outputs (`3_deliverables/releases`, ...); none in the 0.5x layout."""
    if layout.ACTIVE == "legacy":
        return []
    probes = (layout.rel("brief", release="r1"), layout.rel(_FEEDBACK_DIR_KEY, release="r1"),
              layout.rel("specs_generation", release="r1"), layout.rel("packs_dir", release="r1"))
    return sorted({probe[:probe.index("/releases/") + len("/releases")] for probe in probes})


def _is_input_node(relative: str) -> bool:
    """A node of the project graph the mirror keeps as input: sources, discovery work and the top files of the brief folder."""
    if any(_under(relative, root) for root in _release_form_roots()):
        return False
    requirements = layout.rel("requirements_dir")
    if _under(relative, layout.rel("sources_root")) or any(_under(relative, form) for form in _discovery_forms()):
        return True
    return _under(relative, requirements) and relative.count("/") == requirements.count("/") + 1


def _discovery_forms() -> tuple[str, ...]:
    """The discovery work: the 0.5x discovery folder; in v2 that folder is the whole `2_work` door, so the v2 forms of
    the keys the 0.5x layout kept under it (a file or a folder each), not the other stages' work."""
    folder = layout.CATALOG["discovery_dir"].legacy
    if layout.ACTIVE == "legacy":
        return (folder,)
    forms = set()
    for entry in layout.CATALOG.values():
        if entry.legacy.split("/", 1)[0] == folder and entry.key != "discovery_dir":
            for form in (entry.v2, entry.v2_json):
                head = (form or "").split("{", 1)[0].rstrip("/")
                if head and "{" not in (form or "") and head not in layout.DOORS:
                    forms.add(head)
    return tuple(sorted(forms))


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
        if _is_input_node(relative):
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


def _not_copied_filter() -> Callable[[str], bool]:
    """IMP-441: the predicate of the project's feedback outputs (and the release forms of release outputs), which stay out
    of the mirror. Its roots are computed once, not per file."""
    pair = _feedback_pairs("r1")
    folders = [source for source, _target, is_dir in pair if is_dir]
    gaps_file = pair[-1][0]
    form_roots = _release_form_roots()
    gaps_top = gaps_file.split("/")[0]

    def not_copied(relative: str) -> bool:
        if any(_under(relative, source) for source in folders) or relative == gaps_file:
            return True
        if form_roots:
            return any(_under(relative, root) for root in form_roots)
        parts = relative.split("/")
        return len(parts) > 1 and parts[0] == gaps_top and bool(RELEASE_ID_RE.match(parts[1]))

    return not_copied


def _requirements_peer_roots() -> list[str]:
    """H29a: what the 0.5x layout kept inside the requirements folder (never copied into the mirror): the series, the
    prototype and the review (state, work and deliverable folders of their keys), the folders of the changes (their
    briefs, specs and state) and the compile report. Derived from the keys; none in the 0.5x layout (the folder itself is excluded)."""
    if layout.ACTIVE == "legacy":
        return []
    parents = [layout.rel(key).rsplit("/", 1)[0] for key in _REQUIREMENTS_PEER_KEYS]
    probes = [layout.rel(key, change="CHG-001") for key in ("brief", "series_partition", "packs_dir")]
    changes = [probe[:probe.index("CHG-001")].rstrip("/") for probe in probes]  # `4_changes`, `<state|cache>/changes`
    return sorted({*parents, *changes, layout.rel("review_dir"), layout.rel("brief_compile_report")})


def _key_probe(key: str) -> dict[str, str]:
    """The `change=`/`name=` a key needs to resolve to a path (any valid ones)."""
    entry = layout.CATALOG[key]
    base: dict[str, str] = {}
    if entry.needs_change or "{change}" in entry.legacy:
        base["change"] = "CHG-001"
    if "{name}" not in entry.legacy and "{name}" not in entry.v2:
        return base
    for name in ("x.md", "x_media/x.md", "x.json"):  # the shapes a `name_rule` accepts
        try:
            layout.rel(key, **base, name=name)
            return {**base, "name": name}
        except layout.LayoutError:
            continue
    return {**base, "name": "x.md"}


def _legacy_kept_out(relative: str, is_dir: bool = False) -> bool:
    """True when the 0.5x mirror-in does not take this workspace-relative path: inside an output folder, the memory, the
    mirrors, the state file, the requirements folder (but for its top files) or the project's own feedback."""
    requirements = layout.rel("requirements_dir")
    if not is_dir and _under(relative, requirements) and relative.count("/") == requirements.count("/") + 1:
        return False
    roots = [source for source, _target, _is_dir in output_pairs("r1")]
    roots += [layout.rel(key) for key in _NOT_COPIED_KEYS]
    return any(_under(relative, root) for root in [*roots, requirements]) or _not_copied_filter()(relative)


def _translated_exclusions() -> list[str]:
    """H29a: every key the 0.5x mirror-in kept out (it lay under an excluded root), at its H29a path (and its state
    JSON root), so the exclusion is the exact translation of the legacy one. None in the 0.5x layout. Files of a
    `{name}` family sit inside a folder key that is excluded already (the equivalence test asserts it)."""
    return list(_translated_exclusions_for(layout.ACTIVE))


@lru_cache(maxsize=4)
def _translated_exclusions_for(active: str) -> tuple[str, ...]:
    """The pure part of ``_translated_exclusions``, one result per layout (the catalog is a constant)."""
    if active == "legacy":
        return ()
    out: set[str] = set()
    with layout.active("legacy"):
        kept_out = [key for key, entry in layout.CATALOG.items()
                    if entry.legacy and "name" not in _key_probe(key)
                    and _legacy_kept_out(layout.rel(key, **_key_probe(key)), entry.dir)]
    for key in kept_out:
        out.add(layout.rel(key, **_key_probe(key)))
        if layout.CATALOG[key].dir and (json_root := _state_json_root(key)) is not None:
            out.add(json_root)
    return tuple(sorted(out))


def _not_copied_roots() -> list[str]:
    """The workspace-relative roots the mirror never takes from the project: its own outputs, the memory, the mirrors,
    the state file, and the brief folder (copied file by file)."""
    roots = [source for source, _target, _is_dir in output_pairs("r1")]
    roots += [layout.rel(key) for key in _NOT_COPIED_KEYS]
    roots.append(layout.rel("requirements_dir"))
    if layout.ACTIVE != "legacy":
        roots += [layout.rel(key) for key in _NEVER_COPIED_V2_KEYS]
    return [*roots, *_requirements_peer_roots(), *_translated_exclusions(), *_release_form_roots()]


def _project_files(main: Path, excluded: list[str]) -> Iterator[tuple[Path, str]]:
    """Every file of the project workspace outside the `excluded` roots, with its workspace-relative posix path."""
    for current, dirnames, filenames in os.walk(main):
        folder = Path(current).relative_to(main).as_posix()
        prefix = "" if folder == "." else folder + "/"
        dirnames[:] = sorted(name for name in dirnames if prefix + name not in excluded)
        for name in sorted(filenames):
            if prefix + name not in excluded:
                yield Path(current) / name, prefix + name


def _copy_file(src: Path, dst: Path) -> None:
    from .core.io import copy_file_if_changed

    copy_file_if_changed(src, dst)


def prepare_mirror(project_id: str, rid: str, root: Path) -> Path:
    """Refresh the release mirror from the project; return the mirror root (the cwd to run in)."""
    from .core.io import read_json, remove, write_json_if_changed as write_json, write_text_if_changed as write_text

    main = workspace_path(project_id, root)
    if not RELEASE_ID_RE.match(rid):
        raise ReleaseSplitError(f"{rid!r} is not a release id (r<N> or r<N>.<M>)")
    releases = _series_releases(main)
    if rid not in releases:
        # IMP-441: the refusal names a release of the series to run instead
        step = f"Run /next {project_id} --release {releases[0]}." if releases else f"Run /next {project_id}."
        raise ReleaseSplitError(f"{rid} is not a release of the confirmed series", next_step=step)
    brief = layout.artifact_path(main, "brief", release=rid)
    if not brief.is_file():
        raise ReleaseSplitError(f"{brief.as_posix()} is missing; the series compiles at /split --confirm", gate=True)
    gitignore = layout.artifact_path(main, "workspace_gitignore")
    if gitignore.is_file():
        # IMP-361: a workspace created before the rule existed gets it before its first mirror is written.
        from .workspace import ensure_release_paths_ignored

        ensure_release_paths_ignored(gitignore)
    mirror_root = main / work_dir() / rid
    mirror = _nested_workspace(mirror_root, project_id)
    mirror_state = layout.artifact_path(mirror, "state")
    previous_state = read_json(mirror_state, {}) if mirror_state.exists() else {}
    not_copied = _not_copied_filter()
    for path, relative in _project_files(main, _not_copied_roots()):
        if not not_copied(relative):
            _copy_file(path, mirror / relative)
    requirements = layout.artifact_path(main, "requirements_dir")
    mirror_requirements = layout.artifact_path(mirror, "requirements_dir")
    # IMP-435 (C-15): the files the mirror rewrites are built from the project's copy, never copied first and then
    # rewritten, so a mirror already up to date is not written at all.
    derived = {Path(layout.rel(key)).name for key in ("brief", "requirements", "brief_compile_report")}
    for child in sorted(requirements.iterdir()):
        if child.is_file() and child.name not in derived:
            _copy_file(child, mirror_requirements / child.name)
    brief_text = brief.read_text(encoding="utf-8")
    write_text(layout.artifact_path(mirror, "brief"), brief_text)
    if layout.artifact_path(main, "requirements").is_file():
        write_text(layout.artifact_path(mirror, "requirements"),
                   _strip_ears(layout.artifact_path(main, "requirements").read_text(encoding="utf-8")))
    if layout.artifact_path(main, "brief_compile_report").is_file():
        write_json(layout.artifact_path(mirror, "brief_compile_report"),
                   _release_compile_report(read_json(layout.artifact_path(main, "brief_compile_report"), None), brief_text))
    for stale in ("split_assessment_json", "split_assessment_md"):
        if layout.artifact_path(mirror, stale).exists():
            remove(layout.artifact_path(mirror, stale))  # the mirror's own copy; the project keeps its assessment
    main_state = read_json(layout.artifact_path(main, "state"), {}) or {}
    state = {k: v for k, v in main_state.items() if k not in RELEASE_STATE_KEYS | MIRROR_DROPPED}
    state.update({k: v for k, v in previous_state.items() if k in RELEASE_STATE_KEYS or (k not in main_state and k not in MIRROR_DROPPED)})
    state["release_scope"] = rid
    write_json(mirror_state, state)
    graph = layout.artifact_path(mirror, "graph")
    main_graph = read_json(layout.artifact_path(main, "graph"), {"nodes": [], "edges": []})
    mirror_graph = read_json(graph, {"nodes": [], "edges": []}) if graph.exists() else {"nodes": [], "edges": []}
    write_json(graph, _sync_graph(main_graph, mirror_graph, lambda value: workspace_relative(project_id, value, root)))
    return mirror_root


def _folder_pattern(relative: str) -> str:
    """A regex for a workspace-relative path whose separators may be one or two slashes or backslashes."""
    return rf"[/\\]{{1,2}}".join(re.escape(part) for part in relative.split("/"))


def _rewrite(text: str, source: str, target: str, is_dir: bool) -> str:
    """`source` -> `target` in a text, in the separator the text used. A folder only when something follows it and it is
    not yet in its release form (so the rewrite is idempotent); a file whole. A path written with mixed separators
    (a slash then a backslash) is rewritten whole in the separator that follows its folder, not in the first one it used."""
    sep_re = r"([/\\]{1,2})"
    if is_dir:
        extra = target[len(source) + 1:] if target.startswith(source + "/") else ""
        guard = rf"(?!{re.escape(extra)}[/\\])" if extra else ""
        pattern = rf"(?<![\w.-]){_folder_pattern(source)}{sep_re}{guard}"
        return re.sub(pattern, lambda m: target.replace("/", m.group(1)) + m.group(1), text)
    pattern = rf"(?<![\w.-]){_folder_pattern(source.rsplit('/', 1)[0])}{sep_re}{re.escape(source.rsplit('/', 1)[1])}"
    return re.sub(pattern, lambda m: target.replace("/", m.group(1)), text)


def remap(text: str, project_id: str, rid: str, root: Path) -> str:
    """Mirror paths in a text → the release paths of the project."""
    main = workspace_path(project_id, root).resolve()
    mirror = mirror_workspace(main, project_id, rid).resolve()
    for src, dst in ((mirror.as_posix(), main.as_posix()), (str(mirror), str(main)),
                     (str(mirror).replace("\\", "\\\\"), str(main).replace("\\", "\\\\"))):
        text = text.replace(src, dst)
    for source, target, is_dir in [*output_pairs(rid), *_feedback_pairs(rid),
                                   (layout.rel("brief"), layout.rel("brief", release=rid), False)]:
        text = _rewrite(text, source, target, is_dir)
    return text


def _mirror_pair(mirror: Path, main: Path, source: str, target: str, is_dir: bool, project_id: str, rid: str, root: Path,
                 prune: bool) -> list[str]:
    from .core.io import copy_file_if_changed, remove, write_text_if_changed

    written: list[str] = []
    src, dst = mirror / source, main / target
    memory = layout.folder_name("memory_dir")
    if not is_dir:
        files = [(src, dst)] if src.is_file() else []
    elif src.is_dir():
        files = [(path, dst / path.relative_to(src)) for path in sorted(p for p in src.rglob("*") if p.is_file())
                 if not (path.relative_to(src).parts and path.relative_to(src).parts[0] == memory)]
    else:
        files = []
    produced = {target_path for _path, target_path in files}
    for path, target_path in files:
        if path.suffix.lower() in TEXT_SUFFIXES:
            changed = write_text_if_changed(target_path, remap(path.read_text(encoding="utf-8", errors="replace"), project_id, rid, root))
        else:
            changed = copy_file_if_changed(path, target_path)
        if changed:
            written.append(target_path.as_posix())
    if prune and is_dir and src.is_dir():
        for old in sorted(p for p in dst.rglob("*") if p.is_file()) if dst.is_dir() else []:
            if old not in produced:
                remove(old)  # a generated mirror file the release no longer produces
    return written


def mirror_outputs(project_id: str, rid: str, root: Path) -> list[str]:
    """Mirror the release's outputs to their release form (`release=rN`), paths inside rewritten. Returns the written files.

    IMP-435 (C-15): a file whose bytes did not change is left untouched, so a read-only command run with `--release`
    (`/status`, `/next`, `/validate`, `/view`) does not move the modification time of every release output."""
    main = workspace_path(project_id, root)
    mirror = mirror_workspace(main, project_id, rid)
    written: list[str] = []
    for source, target, is_dir in output_pairs(rid):
        written += _mirror_pair(mirror, main, source, target, is_dir, project_id, rid, root, prune=True)
    for source, target, is_dir in change_output_pairs(mirror, rid):
        written += _mirror_pair(mirror, main, source, target, is_dir, project_id, rid, root, prune=False)
    # IMP-441 (D-29): the feedback of the release, kept under the release's own folder
    for source, target, is_dir in _feedback_pairs(rid):
        written += _mirror_pair(mirror, main, source, target, is_dir, project_id, rid, root, prune=False)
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


def _refuse_closed_change(argv: list[str], project_id: str) -> None:
    """R-b: `--change CHG-NNN` in the argv of a release command names a closed change: a mutating command is refused."""
    from .change_close import refuse_if_closed

    change = next((argv[i + 1] for i, arg in enumerate(argv[:-1]) if arg == "--change"), None)
    if change is None:
        change = next((arg.split("=", 1)[1] for arg in argv if arg.startswith("--change=")), None)
    refuse_if_closed(argv[0].lstrip("/") if argv else "", project_id, change)


_RELEASE_FROZEN = {
    "es": "{rid} está cerrada ({date}): es de solo lectura; /{command} no la modifica",
    "en": "{rid} is closed ({date}): it is read-only; /{command} does not change it",
}


def _refuse_closed_release(argv: list[str], project_id: str, rid: str) -> None:
    """D-2 (0.61.0): a closed project release freezes like a closed change: a writer with `--release` is refused (exit 4).

    Same shape as `change_close.refuse_if_closed` (MUTATING_COMMANDS, GateRefusal with a next step); the closed state
    is the series partition's `closed` map, which `/split --close` writes. A release of a change (`--change`) keeps its
    own series rules (`change_release.refuse_release`)."""
    from .commands import MUTATING_COMMANDS
    from .errors import GateRefusal

    command = argv[0].lstrip("/") if argv else ""
    if command not in MUTATING_COMMANDS or any(a == "--change" or a.startswith("--change=") for a in argv):
        return
    from .core.io import read_json
    from .core.paths import workspace_path
    from .series_scope import series_file

    partition = read_json(series_file(workspace_path(project_id), "series_partition", None), None)
    closed = ((partition or {}).get("closed") or {}) if isinstance(partition, dict) else {}
    if rid not in closed:
        return
    from .change_close import _language

    text = _RELEASE_FROZEN[_language(project_id)].format(
        rid=rid, date=str((closed[rid] or {}).get("date", "")), command=command)
    raise GateRefusal(text, next_step=f"/status {project_id} --release {rid}")


def run_release_command(argv: list[str], project_id: str, rid: str) -> int:
    """Run one CLI command for a release, inside its mirror, and mirror the outputs back."""
    import sys

    from .cli import main
    from .core.paths import repo_root

    root = repo_root().resolve()
    _refuse_closed_release(argv, project_id, rid)  # D-2: a closed release is read-only
    _refuse_closed_change(argv, project_id)  # R-b: this route skips preflight, a closed change is still read-only
    mirror_root = prepare_mirror(project_id, rid, root)
    out, err = io.StringIO(), io.StringIO()
    _ACTIVE.update(release=rid, main=str(workspace_path(project_id, root)))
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


