from __future__ import annotations

from .errors import GateRefusal, InputError  # IMP-302: typed errors

import json
import shutil
from pathlib import Path

from .blocks import markdown_to_blocks
from .core import layout
from .core.io import copy_file, remove, write_json, write_text
from .core.paths import workspace_citation, workspace_relative  # IMP-300: `last_export` is workspace-relative
from .secrets_scan import assert_no_leaks
from .changes import change_gaps_path
from .workspace import update_state, workspace_path


def _language(project_id: str, change_id: str | None = None) -> str:
    if change_id:  # IMP-386: a change speaks its own language, fixed at ingest, not the project's
        from .changes import change_language, get_change

        return "es" if change_language(project_id, get_change(project_id, change_id)) == "es" else "en"
    from .workspace import read_state

    state = read_state(project_id, {})
    return "es" if state.get("project_language") == "es" else "en"


def export_artifact(project_id: str, artifact: str, fmt: str = "md", domain: str | None = None,
                    final: bool = False, change_id: str | None = None) -> dict[str, str]:
    from .deliverables import gate
    from .pending_marks import change_extraction_pending, compile_report_for

    fmt = fmt.lower()
    base = workspace_path(project_id)
    if change_id:
        from .change_close import is_closed, is_sealed_copy_request, refuse_closed_export, sealed_copy
        from .core.state import read_state

        if is_closed(read_state(project_id, {}), change_id):  # 0.58.0 (owner ruling 3): the sealed brief, copied, never re-rendered
            if not is_sealed_copy_request(artifact, fmt):
                refuse_closed_export(project_id, change_id)
            return sealed_copy(project_id, change_id)
        from .changes import check_change_deliverable

        check_change_deliverable(project_id, "export", artifact, change_id, fmt)
        if fmt not in ("md", "interview", "faq"):
            raise InputError(f"/export --change admite los formatos md, interview y faq, no {fmt}." if _language(project_id, change_id) == "es"
                             else f"/export --change takes the formats md, interview and faq, not {fmt}.")
        if artifact.lower() in ("borde", "decisiones"):  # IMP-412: rebuilt from what is registered
            from .review_views import write_review_view

            write_review_view(project_id, change_id, artifact.lower())
    else:
        from .changes import refuse_change_only_deliverable

        refuse_change_only_deliverable(project_id, "export", artifact)
        if artifact.lower() == "release-guide":
            _refuse_project_release_guide(project_id)
    source = artifact_source(base, artifact, domain, change_id)
    if not source.exists():
        raise _missing_source(project_id, artifact, domain, change_id, source)
    # IMP-272: a deliverable has zero pending marks or says it is a draft
    # IMP-334: counted as /validate counts them (the brief v2 compile report when there is one)
    extraction = change_extraction_pending(base, change_id) if change_id and artifact.lower() == "brief" else []
    verdict = gate(source.read_text(encoding="utf-8"), artifact=artifact.lower(), fmt=fmt, final=final,
                   report=compile_report_for(source), extraction=extraction, language=_language(project_id, change_id),
                   project_id=project_id, change_id=change_id or "")
    if final and change_id and artifact.lower() == "brief" and fmt == "md":
        _check_final_change(project_id, change_id)  # after the marks and the pending extraction, which say their own thing
    if change_id and artifact.lower() == "brief" and fmt == "md" and not final and verdict["deliverable"] == "final":
        verdict = {**verdict, "deliverable": "draft"}  # IMP-441 (D-24): the file says Status: draft without --final
    precheck_linked(project_id)  # a secret in a linked file refuses before the main export file is written
    result = _export(project_id, artifact, fmt, source, verdict, change_id, final)
    linked = bundle_linked(project_id, _bundle_dir(base, result, change_id))  # R-b (spec §6, §8): a link is not self-contained
    if linked:
        result = {**result, "linked": [path.as_posix() for path in linked]}
    if final and change_id and artifact.lower() == "brief" and fmt == "md":
        _record_final_export(project_id, change_id, result["path"])
    return {**result, **verdict}


def _bundle_dir(base: Path, result: dict[str, str], change_id: str | None) -> Path:
    """The folder an export wrote to: the mdx folder itself, else the export folder of the project or of the change."""
    if result.get("format") == "mdx":
        return Path(result["path"])
    return _export_file(base, "x", change_id).parent


def precheck_linked(project_id: str) -> None:
    """Refuse (`assert_no_leaks`) when a pinned linked library file holds a secret: the check `bundle_linked` runs
    before it writes, made first so a refused export leaves no main file behind either. The text checked is what the
    bundle would carry (`library.linked_text`: a `.docx` its redacted extraction); what has none is never bundled."""
    from .evidence_scope import linked_rows
    from .library import linked_text
    from .sources import load_source_manifest

    base = workspace_path(project_id)
    for row in linked_rows(load_source_manifest(project_id)):
        text = linked_text(base, row)
        if text is not None:
            assert_no_leaks(project_id, text, base, f"export bundle of {Path(str(row['link'].get('path'))).name}")


def bundle_linked(project_id: str, export_dir: Path) -> list[Path]:
    """R-b (spec §6, §8): copy the library files of the project's current linked rows into `<export_dir>/linked/<kind>/`
    and list them in `linked/LINKED.md` (F-NN, L-NN, sha256, library path). Only the registered, redacted library file
    is copied (never a `.sentinel/cache/originals/` file: a link names a file of `library/1_sources/` or none), and
    only while it is still the file the link pinned: an edited, missing or foreign one is listed as not bundled. A
    linked binary (`.docx`) travels as its redacted extraction, `<stem>.<L-NN>.md` (0.58.0, A2), never as the binary; one
    with no valid extraction, or a file that is not UTF-8 text, cannot be checked for secrets and is listed as not
    bundled. Every text is checked for secrets before anything is written. No linked rows: no `linked/` folder.
    Returns what it wrote."""
    from .core.paths import project_client
    from .evidence_scope import LINK_PINNED, link_state, linked_file, linked_rows
    from .library import linked_text
    from .secrets_scan import extraction_backed
    from .sources import load_source_manifest

    base = workspace_path(project_id)
    rows = linked_rows(load_source_manifest(project_id))
    if not rows:
        return []
    folder = export_dir / "linked"
    entries: list[tuple[dict, str, Path | None, str | None]] = []
    for row in rows:
        state = link_state(base, row)
        path = linked_file(base, row) if state == LINK_PINNED else None
        entries.append((row, str(state), path, linked_text(base, row) if path is not None else None))
    for _row, _state, path, text in entries:  # refuse before writing: a secret in a library file never travels
        if text is not None:
            assert_no_leaks(project_id, text, base, f"export bundle of {path.name}")
    written: list[Path] = []
    lines = [f"# Linked library files - {project_id}", "",
             f"Client: `{project_client(project_id)}`. The documents of the client library this project links, pinned by hash. "
             "Only the registered (redacted) file is bundled; a binary document (.docx) travels as its redacted text "
             "extraction (`.md`), never as the binary.", "",
             "| F-NN | L-NN | Kind | sha256 | Library path | Bundled |", "|---|---|---|---|---|---|"]
    for row, state, path, text in sorted(entries, key=lambda e: str(e[0]["id"])):
        link = row["link"]
        kind = str(row.get("kind") or "")
        kind = kind if kind in layout.kinds() else layout.UNSORTED
        if path is not None and text is None:
            bundled = ("not bundled (no text extraction matches this document: it cannot be checked for secrets)"
                       if extraction_backed(path) else "not bundled (not UTF-8 text: it cannot be checked for secrets)")
        elif path is not None and extraction_backed(path):
            # the L-NN in the name: never the name of a linked text file (`<stem>.md`) nor of another extraction; a
            # re-export rewrites it, like a copied file
            target = folder / kind / f"{path.stem}.{link.get('library_id')}.md"
            write_text(target, text, root=export_dir)
            written.append(target)
            bundled = f"linked/{kind}/{target.name} (redacted text extraction of {path.name})"
        elif path is not None:
            target = folder / kind / path.name
            written.append(copy_file(path, target, root=export_dir))
            bundled = f"linked/{kind}/{path.name}"  # its `_media` images are never bundled: they cannot be checked
        else:
            bundled = f"not bundled ({state})"
        lines.append(f"| {row['id']} | {link.get('library_id')} | {kind} | `{link.get('sha256')}` | `{link.get('path')}` | {bundled} |")
    index = folder / "LINKED.md"
    write_text(index, "\n".join(lines) + "\n")
    written.append(index)
    return written


def _refuse_project_release_guide(project_id: str) -> None:
    """M-3: `release-guide` is exported per change; the project's own guide is a `/view` artifact."""
    from .changes import list_changes
    from .core.text import project_language
    from .series_scope import series_file

    es = project_language(project_id) == "es"
    open_changes = sorted(list_changes(project_id))
    if series_file(workspace_path(project_id), "series_partition").is_file() or not open_changes:
        step = f"/view {project_id} --artifact release-guide"
        how = "la guía de la serie del proyecto se ve con /view" if es else "the guide of the project series is read with /view"
    else:
        step = f"/export {project_id} --artifact release-guide --change {open_changes[0]}"
        how = "la guía de release se exporta de un cambio" if es else "the release guide is exported from a change"
    raise InputError(f"/export --artifact release-guide: {how} ({step})", next_step=step)


TEXT = {
    "es": {"missing": "Falta {path} para exportar {artifact}: todavía no se generó."},
    "en": {"missing": "{path} is missing, so {artifact} cannot be exported: it was not generated yet."},
}


def _missing_source(project_id: str, artifact: str, domain: str | None, change_id: str | None, source: Path) -> GateRefusal:
    """A-05, A-23: the file to export is a prerequisite that was never produced: a gate refusal that names the command making it."""
    artifact = artifact.lower()
    where = f" --change {change_id}" if change_id else ""
    if artifact == "context-request":
        command = f"/context-request {project_id} --domain {(domain or 'design').lower()}"
    elif artifact == "gaps":
        command = f"/gaps {project_id} --change {change_id}" if change_id else f"/ingest {project_id} --source PATH"
    elif artifact == "brief":
        command = f"/brief {project_id}{where}"
    elif artifact == "prd":
        command = f"/specs {project_id}"
    elif artifact == "release-guide":
        command = f"/split {project_id} --assess{where}"
    elif artifact.startswith("prototype"):
        command = f"/prototype {project_id}{where}"
    else:
        command = f"/status {project_id}{where}"
    message = TEXT[_language(project_id, change_id)]["missing"].format(
        path=workspace_relative(project_id, source), artifact=artifact)
    return GateRefusal(message, next_step=command)


def _check_final_change(project_id: str, change_id: str) -> None:
    """IMP-406 I6/I7: `--final` seals a brief that does not contradict its own seal.

    It refuses while the change verdict is NOT_READY, and while the exported text (the project brief v2 format,
    not only the internal brief) still carries pending marks."""
    from .changes import deferred_gaps
    from .compilers.change_deliverable import render_change_deliverable_parts
    from .deliverables import DeliverableNotReady
    from .pending_marks import count_pending_marks
    from .readiness_verdict import build_change_verdict

    es = _language(project_id, change_id) == "es"
    from .consolidation_control import consolidation_control

    pending = consolidation_control(project_id, change_id)["pending"]  # IMP-414: every element resolved first
    if pending:
        shown = ", ".join(pending[:10]) + (f" (+{len(pending) - 10})" if len(pending) > 10 else "")
        command = f"/extract {project_id} --change {change_id} --consolidate PATH"
        sheet = layout.rel("consolidation_control_md", change=change_id)
        if es:
            message = (f"/export --final rechazado: {len(pending)} elemento(s) de {change_id} sin consolidar ({shown}). "
                       f"Proponé el texto con {command} (planilla: {sheet}), confirmá cada uno con --confirm-replacement ID "
                       "o marcá --keep-text ID --gap GAP --reason TEXTO.")
        else:
            message = (f"/export --final refused: {len(pending)} element(s) of {change_id} not consolidated ({shown}). "
                       f"Propose the text with {command} (worksheet: {sheet}), confirm each one with --confirm-replacement ID "
                       "or mark --keep-text ID --gap GAP --reason TEXT.")
        raise DeliverableNotReady(message, command)
    found = build_change_verdict(project_id, change_id)
    if found["verdict"] == "NOT_READY":
        held = [d for d in deferred_gaps(project_id, change_id) if d["impact"] == "construccion"]
        first = next((d for d in held if not d["classed"]), None) or (held[0] if held else None)
        reasons = "; ".join(found["blockers"])
        if held:
            from .core.words import localize_words

            command = localize_words(f"/gaps {project_id} --change {change_id} --id {first['id']} "
                                     f"--impact operativo --reason {'TEXTO' if es else 'TEXT'}", "es" if es else "en")
            how_es = (f"Respondelos o clasificalos con {command} (operativo no frena; cambialo por construccion si frena); "
                      "/export sin --final deja un borrador.")
            how_en = (f"Answer them or class them with {command} (operational does not block; use construction if it does); "
                      "/export without --final leaves a draft.")
        else:
            command = f"/next {project_id} --change {change_id}"
            how_es = f"Resolvé lo que dice el veredicto ({command} dice por dónde); /export sin --final deja un borrador."
            how_en = f"Resolve what the verdict says ({command} says where to start); /export without --final leaves a draft."
        if es:
            message = (f"/export --final rechazado: el veredicto de {change_id} es NOT_READY ({reasons}). "
                       + (f"Pendientes que frenan la construcción: {', '.join(d['id'] for d in held)}. " if held else "")
                       + how_es)
        else:
            message = (f"/export --final refused: the verdict of {change_id} is NOT_READY ({reasons}). "
                       + (f"Items that hold back the build: {', '.join(d['id'] for d in held)}. " if held else "")
                       + how_en)
        raise DeliverableNotReady(message, command)
    text, report = render_change_deliverable_parts(project_id, change_id, True)
    marks = count_pending_marks(text, report)
    if not marks.blocking:
        # IMP-414: the final body leaves the EARS rows out, so a confirmed statement that says «a definir»
        # would vanish from the sealed text; the working text still carries it and must not be sealed either.
        working, working_report = render_change_deliverable_parts(project_id, change_id, False)
        marks = count_pending_marks(working, working_report)
    if marks.blocking:
        raise DeliverableNotReady(
            f"/export --final refused: {marks.blocking} pending marks remain in the brief that would be exported "
            "(a confirmed statement or answer that says «a definir»/TBD is one). Close them (or export without --final "
            "to get a marked draft).", f"/export {project_id} --artifact brief --change {change_id}")


def _record_final_export(project_id: str, change_id: str, path: str) -> dict[str, str]:
    """IMP-406: the milestone `export_final`: where the final export went and the hash of the brief it came from."""
    from .changes import list_changes
    from .compilers.change_deliverable import brief_sha, build_seal, seal_sha
    from .core.time import utc_now

    from .consolidation_control import consolidation_sha

    seal = build_seal(project_id, change_id, True, _language(project_id, change_id))
    from .change_close import file_sha256

    recorded = {
        "path": workspace_relative(project_id, Path(path)),
        "file_sha256": file_sha256(Path(path)),  # 0.58.0: the bytes a closed change's sealed copy must still have
        "at": utc_now(),
        "brief_sha": brief_sha(workspace_path(project_id), change_id),
        "verdict": seal["verdict"],
        "seal_sha": seal_sha(project_id, change_id),
        "consolidation_sha": consolidation_sha(project_id, change_id),
    }
    changes = {key: dict(value) for key, value in list_changes(project_id).items()}
    changes[change_id]["final_export"] = recorded
    update_state(project_id, changes=changes)
    return recorded


def _sealed_final_current(project_id: str, change_id: str) -> bool:
    """IMP-435: the change has a final export made from the brief and the seal as they stand now."""
    from .changes import get_change
    from .readiness_verdict import _final_export_current

    return _final_export_current(workspace_path(project_id), change_id, get_change(project_id, change_id))


def _export_file(base: Path, name: str, change_id: str | None = None) -> Path:
    """A file of the export folder: `<name>`, or `<CHG-nnn>-<name>` for a change (the change's own folder in H29a)."""
    if change_id is None:
        return layout.artifact_path(base, "exports_dir", name=name)
    return layout.artifact_path(base, "change_export", change=change_id, name=name)


def _export(project_id: str, artifact: str, fmt: str, source: Path, verdict: dict,
            change_id: str | None = None, final: bool = False) -> dict[str, str]:
    from .deliverables import with_banner

    base = workspace_path(project_id)
    if fmt == "mdx":
        return export_mdx(project_id, artifact, source, verdict)
    if fmt == "interview":
        return export_interview(project_id, artifact, change_id)
    if fmt == "faq":
        return export_faq(project_id, artifact, change_id)
    if fmt != "md":
        raise InputError("Unsupported export format. Use md, mdx, interview, or faq.")
    target = _export_file(base, source.name, change_id)
    if change_id and final and artifact.lower() == "brief":
        target = layout.artifact_path(base, "sealed_change_brief", change=change_id)  # the sealed final brief
    target.parent.mkdir(parents=True, exist_ok=True)
    if change_id and artifact.lower() == "brief":
        # IMP-406: the change's deliverable is written by the project's brief v2 compiler, not copied from the working brief
        from .compilers.change_deliverable import render_change_deliverable

        text = render_change_deliverable(project_id, change_id, final)
        assert_no_leaks(project_id, text, base, f"export {artifact}")
        if not final and _sealed_final_current(project_id, change_id):
            # IMP-435 (B-06): the working export never replaces a sealed final that is still current
            target = _export_file(base, "project-brief-draft.md", change_id)
            verdict["deliverable"] = "draft"
        if verdict["deliverable"] == "draft":
            text = with_banner(text, int(verdict["pending_marks"]), _language(project_id, change_id),
                               list(verdict.get("extraction_pending") or []))
        write_text(target, text)
        update_state(project_id, last_export=workspace_relative(project_id, target))
        return {
            "project_id": project_id,
            "artifact": artifact,
            "format": "md",
            "source": str(source.as_posix()),
            "path": str(target.as_posix()),
        }
    assert_no_leaks(project_id, source.read_text(encoding="utf-8"), base, f"export {artifact}")
    if verdict["deliverable"] == "draft":
        write_text(target, with_banner(source.read_text(encoding="utf-8"), int(verdict["pending_marks"]), _language(project_id, change_id),
                                                         list(verdict.get("extraction_pending") or [])))
    else:
        copy_file(source, target)
    update_state(project_id, last_export=workspace_relative(project_id, target))
    return {
        "project_id": project_id,
        "artifact": artifact,
        "format": "md",
        "source": str(source.as_posix()),
        "path": str(target.as_posix()),
    }


def export_interview(project_id: str, artifact: str, change_id: str | None = None) -> dict[str, str]:
    if artifact.lower() != "gaps":
        raise InputError("Interview export is currently supported only for --artifact gaps.")
    from .discovery import build_interview_script, build_kb_confirmation

    script = build_interview_script(project_id, change_id=change_id)
    target = _export_file(workspace_path(project_id), "gaps-interview.md", change_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    assert_no_leaks(project_id, script, workspace_path(project_id), "interview export")
    # 0.57.0 (BA ruling): questions the KB already answers go to a BA-only page, never to the client's script
    confirmation = build_kb_confirmation(project_id, change_id=change_id)
    if confirmation:
        assert_no_leaks(project_id, confirmation, workspace_path(project_id), "interview BA export")
    write_text(target, script)
    ba_target = write_kb_confirmation(project_id, change_id, confirmation)
    update_state(project_id, last_export=workspace_relative(project_id, target))
    result = {
        "project_id": project_id,
        "artifact": "gaps",
        "format": "interview",
        "source": str((change_gaps_path(workspace_path(project_id), change_id) if change_id
                       else layout.artifact_path(workspace_path(project_id), "gaps")).as_posix()),
        "path": str(target.as_posix()),
    }
    if ba_target is not None:
        result["ba_path"] = str(ba_target.as_posix())
    return result


def write_kb_confirmation(project_id: str, change_id: str | None = None, confirmation: str | None = None) -> Path | None:
    """The BA-only page `gaps-interview-ba.md` (0.57.0): written when some open question has a KB answer, removed when
    none is left (a stale page would list questions that are back in the script or already accepted with
    `/gaps --accept-kb`). Returns the page written, or None when it was removed."""
    from .discovery import build_kb_confirmation

    if confirmation is None:
        confirmation = build_kb_confirmation(project_id, change_id=change_id)
        if confirmation:
            assert_no_leaks(project_id, confirmation, workspace_path(project_id), "interview BA export")
    ba_target = _export_file(workspace_path(project_id), "gaps-interview-ba.md", change_id)
    if confirmation:
        write_text(ba_target, confirmation)
        return ba_target
    remove(ba_target)
    return None


def export_faq(project_id: str, artifact: str, change_id: str | None = None) -> dict[str, str]:
    if artifact.lower() != "gaps":
        raise InputError("FAQ export is currently supported only for --artifact gaps.")
    from .discovery import build_faq

    if change_id:  # IMP-412: the questions of the change someone decided, with the answer and evidence as registered
        from .decision_memory import closed_decisions
        from .discovery.elicitation import render_faq

        answers = {item["id"]: {"statement": item["answer"], "source": item["evidence"]}
                   for item in closed_decisions(project_id, change_id)}
        faq = render_faq(project_id, answers, _language(project_id, change_id))
    else:
        faq = build_faq(project_id)
    target = _export_file(workspace_path(project_id), "gaps-faq.md", change_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    assert_no_leaks(project_id, faq, workspace_path(project_id), "FAQ export")
    write_text(target, faq)
    update_state(project_id, last_export=workspace_relative(project_id, target))
    return {
        "project_id": project_id,
        "artifact": "gaps",
        "format": "faq",
        "source": str((change_gaps_path(workspace_path(project_id), change_id) if change_id
                       else layout.artifact_path(workspace_path(project_id), "decisions")).as_posix()),
        "path": str(target.as_posix()),
    }


def export_mdx(project_id: str, artifact: str, source: Path, verdict: dict | None = None) -> dict[str, str]:
    artifact = artifact.lower()
    if artifact != "prd":
        raise InputError("MDX export is currently supported only for --artifact prd.")
    text = source.read_text(encoding="utf-8")
    block_model = markdown_to_blocks(text, artifact=artifact)
    export_dir = layout.artifact_path(workspace_path(project_id), "exports_dir", name=f"{artifact}-mdx")
    export_dir.mkdir(parents=True, exist_ok=True)
    mdx_path = export_dir / "index.mdx"
    blocks_path = export_dir / "blocks.json"
    readme_path = export_dir / "README.md"
    mdx_text = render_mdx(project_id, artifact, source, block_model, verdict or {})
    assert_no_leaks(project_id, mdx_text, workspace_path(project_id), "MDX export")
    write_json(blocks_path, block_model)
    write_text(mdx_path, mdx_text)
    write_text(readme_path, render_mdx_readme(project_id, artifact, source))
    update_state(project_id, last_export=workspace_relative(project_id, mdx_path))
    return {
        "project_id": project_id,
        "artifact": artifact,
        "format": "mdx",
        "source": str(source.as_posix()),
        "path": str(export_dir.as_posix()),
        "mdx": str(mdx_path.as_posix()),
        "blocks": str(blocks_path.as_posix()),
        "readme": str(readme_path.as_posix()),
    }


def render_mdx(project_id: str, artifact: str, source: Path, block_model: dict, verdict: dict | None = None) -> str:
    metadata = {
        "project_id": project_id,
        "artifact": artifact,
        "source": workspace_citation(project_id, source),  # IMP-308
        "source_sha256": block_model["source_sha256"],
        "block_catalog": block_model["catalog"],
        "roundtrip": block_model["roundtrip"],
    }
    if verdict and verdict.get("deliverable") == "draft":  # IMP-272: a draft says so
        metadata["draft"] = True
        metadata["pending_marks"] = verdict["pending_marks"]
    lines = [
        "export const sentinelExport = ",
        json.dumps(metadata, ensure_ascii=False, indent=2),
        ";",
        "",
        "{/*",
        "Ignite Sentinel derived MDX export.",
        "Markdown remains the source of truth; this file is an optional offline render target.",
        "Do not edit this export as project authority. Regenerate it with /export.",
        "*/}",
        "",
    ]
    for block in block_model.get("blocks", []):
        lines.extend(
            [
                "{/*",
                "block: {id} type={type} lines={start}-{end} path={path}".format(
                    id=block.get("id", ""),
                    type=block.get("type", ""),
                    start=block.get("line_start", ""),
                    end=block.get("line_end", ""),
                    path=block.get("section_path", ""),
                ),
                "*/}",
                str(block.get("markdown", "")),
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def render_mdx_readme(project_id: str, artifact: str, source: Path) -> str:
    return f"""# Ignite Sentinel MDX Export

Project: `{project_id}`
Artifact: `{artifact}`
Source of truth: `{workspace_citation(project_id, source)}`

This folder is a derived local-files export for teams that already have an offline MDX renderer.
It does not install or require a renderer, does not call a hosted Plan MCP, and does not change the governed Markdown contract.

Files:

- `index.mdx`: renderable MDX mirror with block comments and export metadata.
- `blocks.json`: derived block interlingua used to build the MDX.
- `README.md`: this note.

Regenerate with:

```powershell
python -m sentinel /export {project_id} --artifact {artifact} --format mdx
```
"""


def artifact_source(base: Path, artifact: str, domain: str | None, change_id: str | None = None) -> Path:
    artifact = artifact.lower()
    if change_id:  # IMP-386: the change's own brief and gaps; everything else is the project's
        if artifact == "gaps":
            return change_gaps_path(base, change_id)
        if artifact == "brief":
            return layout.artifact_path(base, "brief", change=change_id)
        if artifact in ("borde", "decisiones"):  # IMP-412
            from .review_views import review_path

            return review_path(base, change_id, artifact)
        if artifact in ("prototype", "prototype-manual", "prototype-trace"):  # H27 inc 7a: the change's own prototype folder
            key = {"prototype": "prototype_inventory_md", "prototype-manual": "prototype_manual_md",
                   "prototype-trace": "prototype_trace_md"}[artifact]
            return layout.artifact_path(base, key, change=change_id)
        if artifact == "release-guide":  # H27 inc 7c: the guide of the change's series
            from .series_scope import series_file

            return series_file(base, "release_guide", change_id)
        raise InputError(f"Unsupported export artifact with --change: {artifact}")
    if artifact == "gaps":
        return layout.artifact_path(base, "gaps")
    if artifact == "brief":
        return layout.artifact_path(base, "brief")
    if artifact == "prd":
        return layout.artifact_path(base, "prd")
    if artifact == "context-request":
        if not domain:
            raise InputError("--domain is required when exporting context-request.")
        return layout.artifact_path(base, "requests_dir", name=f"{domain.lower()}_context_request.md")
    raise InputError(f"Unsupported export artifact: {artifact}")
