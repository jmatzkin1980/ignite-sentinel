"""IMP-272: work versus deliverable.

Views and working documents may carry pending marks and placeholders: that is
how a project shows what is missing. A *deliverable* (an `/export` of the brief,
the PRD or a context request, which is what leaves for a client, a domain team or
a handoff) either has zero pending marks or says plainly that it is a draft:

- `/export` stamps a DRAFT banner (and `draft: true` in MDX metadata) when the
  source still has pending marks, and reports `deliverable: draft` with the count;
- `/export --final` refuses to export while any blocking pending mark remains.

Marks are counted by `pending_marks.count_pending_marks` (IMP-334), the same
counter `/validate` uses: for a brief v2 the compile report's fill sites when
available (client marks block, domain marks are deferred), else the body without
its legend and index tables.

Gap exports (`interview`, `faq`, or `--artifact gaps`) are elicitation instruments
whose whole content is what is pending, so they are working documents by nature.

Domain packs (IMP-272): a delivered context file declares `when_to_read:` in its
frontmatter and gives each fact a single owner. `domain_pack_warnings` reports
files that do not, as non-blocking warnings.
"""
from __future__ import annotations

from .errors import GateRefusal  # IMP-302: typed errors

import re
from pathlib import Path

from .core import layout
from .pending_marks import count_pending_marks

WORKING_ARTIFACTS = {"gaps", "borde", "decisiones"}  # IMP-412: the review views are working documents
WORKING_FORMATS = {"interview", "faq"}


class DeliverableNotReady(GateRefusal):
    pass


def pending_count(text: str, report: dict | None = None) -> int:
    """IMP-334: the blocking pending marks, counted as `/validate` counts them."""
    return count_pending_marks(text, report).blocking


def banner(count: int, language: str, extraction: list[str] | None = None) -> str:
    sections = ", ".join(f"§{n}" for n in (extraction or []))
    if language == "es":
        if count:
            text = (f"> **BORRADOR** — quedan {count} marcas pendientes: es un documento de trabajo, no un entregable. "
                    "Cuando no quede ninguna, regeneralo con `/export --final`.")
        else:
            text = "> **BORRADOR** — es un documento de trabajo, no un entregable."
        return text + (f" Además, el contenido del pedido todavía no está extraído en {sections}." if sections else "")
    if count:
        text = (f"> **DRAFT** — {count} pending marks remain: this is a working document, not a deliverable. "
                "Once none remain, regenerate it with `/export --final`.")
    else:
        text = "> **DRAFT** — this is a working document, not a deliverable."
    return text + (f" Also, the request content is not yet extracted in {sections}." if sections else "")


EXTRACTION_TEXT = {
    "es": ("{n} sección(es) del brief todavía sin extraer del pedido ({sections})",
           "Corré /extract {pid} --change {cid} y seguí /next {pid} --change {cid}: la marca de una sección se limpia cuando "
           "la extracción confirma un elemento que va ahí. Exportá sin --final para obtener un borrador marcado."),
    "en": ("{n} section(s) of the brief not yet extracted from the request ({sections})",
           "Run /extract {pid} --change {cid} and follow /next {pid} --change {cid}: a section's mark clears when the "
           "extraction confirms an element that belongs there. Export without --final to get a marked draft."),
}


def gate(text: str, *, artifact: str, fmt: str, final: bool, report: dict | None = None,
         extraction: list[str] | None = None, language: str = "es", project_id: str = "",
         change_id: str = "") -> dict[str, object]:
    """Decide what an export is. Raises when `final` is asked for and blocking marks remain.

    `report` is the brief v2 compile report, when there is one (IMP-334): the count is
    then the brief's own "Ready to build" count. Deferred (domain) marks are reported
    as `deferred_marks` and do not block.

    IMP-398 `extraction`: the sections of a change brief still pending extraction from the request. They are
    deferred for `/validate` but a deliverable is never final with them: `final` refuses, a draft lists them.
    """
    marks = count_pending_marks(text, report)
    extra = {"deferred_marks": marks.deferred} if marks.deferred else {}
    if artifact in WORKING_ARTIFACTS or fmt in WORKING_FORMATS:
        return {"deliverable": "working", "pending_marks": marks.blocking, **extra}
    count = marks.blocking
    sections = [str(n) for n in (extraction or [])]
    if final and sections:
        message, next_step = EXTRACTION_TEXT["es" if language == "es" else "en"]
        raise DeliverableNotReady(
            "/export --final refused: " + message.format(n=len(sections), sections=", ".join(f"§{n}" for n in sections)) + ".",
            next_step.format(pid=project_id, cid=change_id))
    if final and count:
        deferred = f" ({marks.deferred} deferred marks do not block)" if marks.deferred else ""
        raise DeliverableNotReady(
            f"/export --final refused: {count} pending marks remain in the {artifact}{deferred}. "
            "Close them (or export without --final to get a marked draft).")
    if sections:
        return {"deliverable": "draft", "pending_marks": count, "extraction_pending": sections, **extra}
    return {"deliverable": "draft" if count else "final", "pending_marks": count, **extra}


def with_banner(text: str, count: int, language: str, extraction: list[str] | None = None) -> str:
    """Put the draft banner right under the first heading (after a v2 marker, if any)."""
    lines = text.splitlines()
    index = next((i for i, line in enumerate(lines) if line.startswith("# ")), -1)
    stamp = ["", banner(count, language, extraction)]
    if index < 0:
        return "\n".join([banner(count, language, extraction), ""] + lines) + ("\n" if text.endswith("\n") else "")
    return "\n".join(lines[:index + 1] + stamp + lines[index + 1:]) + ("\n" if text.endswith("\n") else "")


# --- domain packs ---------------------------------------------------------------

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(?P<body>.*?)\n---\s*\n", re.S)
_OWNER_RE = re.compile(r"(?im)^\s*[-*]?\s*(?:owner|dueño|responsable)\s*:\s*(?P<owners>.+)$")
_DOMAIN_KEYS = ("raw_business_context", "raw_technology_context", "raw_design_context", "raw_quality_context")


def _role_loaded_files(base: Path) -> set[str]:
    """Workspace-relative paths of the sources loaded with a role (`/sources --role`): not domain packs."""
    from .core.io import read_json
    from .core.paths import workspace_relative

    manifest = read_json(layout.artifact_path(base, "source_manifest"), {}) or {}
    found: set[str] = set()
    for row in manifest.get("registry") or []:
        if isinstance(row, dict) and row.get("role"):
            found |= {workspace_relative(base.name, p) for p in [*(row.get("paths") or []), *(row.get("copies") or [])]}
    return found


def domain_pack_warnings(base: Path) -> list[str]:
    """Delivered domain context files without `when_to_read` or with a shared owner on a fact."""
    warnings: list[str] = []
    role_files = _role_loaded_files(base)
    for root in layout.outermost(layout.artifact_path(base, key) for key in _DOMAIN_KEYS):
        if not root.exists():
            continue
        for path in sorted(root.rglob("*.md")):
            rel = path.relative_to(base).as_posix()
            if rel in role_files:  # v2: a change's baseline/prior plan/new design shares the kind folder (ruling R17)
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            front = _FRONTMATTER_RE.match(text)
            if not front or not re.search(r"(?m)^when_to_read\s*:\s*\S", front.group("body")):
                warnings.append(f"{rel}: no `when_to_read:` in its frontmatter; say when an agent should read it.")
            for match in _OWNER_RE.finditer(text):
                owners = [o for o in re.split(r"\s*(?:,|/|&| y | and )\s*", match.group("owners").strip()) if o]
                if len(owners) > 1:
                    warnings.append(f"{rel}: a fact has {len(owners)} owners ({match.group('owners').strip()}); give it one.")
    return warnings
