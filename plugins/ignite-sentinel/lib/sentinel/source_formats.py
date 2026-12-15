"""IMP-270: source formats, with `.docx` read in three layers.

Text sources (`.md`, `.txt`, `.html`, `.htm`) are read as UTF-8, as before. A
`.docx` is read with the standard library only (`zipfile` + `xml.etree`), in three
layers:

1. **Text** with headings, lists and tables, as Markdown. Images appear inline as
   links to the extracted copies.
2. **Images** from `word/media/` and `media/`, copied next to the Markdown in a
   `<stem>_media/` folder.
3. **Comments** with author, date and the text they are anchored to.

The extraction is dated and carries the sha256 of the original, which is only ever
read. It then goes through the same redaction as any other source (IMP-285) and is
registered as an F-NN row (IMP-250a) by the command that crosses it.

A file that is neither UTF-8 text nor a readable `.docx` raises a typed
`SourceFormatError` instead of a bare `UnicodeDecodeError`. A UTF-8 file with an
unknown extension is still stored as Markdown, but the command says so.
"""
from __future__ import annotations

import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

TEXT_SUFFIXES = (".md", ".txt", ".html", ".htm")
DOCX_SUFFIX = ".docx"
XLSX_SUFFIX = ".xlsx"
PPTX_SUFFIX = ".pptx"
OFFICE_SUFFIXES = (DOCX_SUFFIX, XLSX_SUFFIX, PPTX_SUFFIX)  # REL-061 (D-1 = B): read with the stdlib zip/XML reader
SUPPORTED_SUFFIXES = TEXT_SUFFIXES + OFFICE_SUFFIXES
MEDIA_PREFIXES = ("word/media/", "media/")
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024  # a .docx bigger than this once unzipped is refused
MAX_ENTRIES = 5000

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_HEADING_NAME = re.compile(r"^(?:heading|t[ií]tulo|encabezado)\s*(\d)$", re.I)
_TITLE_NAME = re.compile(r"^(?:title|t[ií]tulo)$", re.I)


class SourceFormatError(ValueError):
    """A source Sentinel cannot read: not UTF-8 text and not a readable `.docx`."""


class DocxError(SourceFormatError):
    """A `.docx` that is corrupt, truncated or not a Word document."""


class XlsxError(SourceFormatError):
    """A `.xlsx` that is corrupt, truncated or not an Excel workbook."""


class PptxError(SourceFormatError):
    """A `.pptx` that is corrupt, truncated or not a PowerPoint presentation."""


@dataclass
class SourceText:
    text: str
    kind: str  # "text", "docx", "xlsx" or "pptx" (anything but "text" is a binary read through its extraction)
    warning: str | None = None
    images: list[tuple[str, bytes]] = field(default_factory=list)  # (file name in <stem>_media/, bytes)
    comments: int = 0


def target_suffix(source: Path) -> str:
    """The suffix of the workspace copy: known text keeps its own, the rest is Markdown."""
    suffix = source.suffix.lower()
    return suffix if suffix in TEXT_SUFFIXES else ".md"


def media_dir_name(stem: str) -> str:
    return f"{stem}_media"


def read_source(source: Path, *, extracted_at: str | None = None, media_stem: str | None = None) -> SourceText:
    """Read a source as text. `.docx` goes through the three-layer reader."""
    suffix = source.suffix.lower()
    if suffix == DOCX_SUFFIX:
        return read_docx(source, extracted_at=extracted_at, media_stem=media_stem)
    if suffix == XLSX_SUFFIX:
        return read_xlsx(source, extracted_at=extracted_at)
    if suffix == PPTX_SUFFIX:
        return read_pptx(source, extracted_at=extracted_at)
    data = source.read_bytes()
    refusal = (f"{source.name}: not UTF-8 text and not a supported document "
               f"(supported: {', '.join(SUPPORTED_SUFFIXES)}). Convert it to Markdown first.")
    if source.suffix.lower() == ".pdf" or data.startswith(b"%PDF-"):  # A-32: a PDF is a PDF even when its bytes decode
        raise SourceFormatError(refusal)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SourceFormatError(refusal) from exc
    warning = None
    if source.suffix.lower() not in TEXT_SUFFIXES:
        warning = f"{source.name}: unknown extension {source.suffix or '(none)'}; stored as Markdown."
    return SourceText(text=text, kind="text", warning=warning)


# --- .docx ---------------------------------------------------------------------


def _open_zip(source: Path, error: type[SourceFormatError], label: str) -> zipfile.ZipFile:
    """Open an Office package with the zip-bomb and entry-count limits shared by .docx, .xlsx and .pptx."""
    try:
        archive = zipfile.ZipFile(source)
    except (zipfile.BadZipFile, OSError) as exc:
        raise error(f"{source.name}: not a valid {label} (not a readable zip archive).") from exc
    infos = archive.infolist()
    if len(infos) > MAX_ENTRIES or sum(info.file_size for info in infos) > MAX_UNCOMPRESSED_BYTES:
        archive.close()
        raise error(f"{source.name}: refused, too large once unzipped.")
    return archive


def _parse(archive: zipfile.ZipFile, name: str, source: Path, required: bool = False,
           error: type[SourceFormatError] = DocxError, what: str = "a Word document") -> ET.Element | None:
    try:
        data = archive.read(name)
    except KeyError:
        if required:
            raise error(f"{source.name}: not {what} ({name} is missing).") from None
        return None
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise error(f"{source.name}: {name} is not valid XML ({exc}).") from exc


def _heading_levels(styles: ET.Element | None) -> dict[str, int]:
    levels: dict[str, int] = {}
    if styles is None:
        return levels
    for style in styles.iter(f"{_W}style"):
        style_id = style.get(f"{_W}styleId", "")
        name_el = style.find(f"{_W}name")
        name = (name_el.get(f"{_W}val", "") if name_el is not None else "").strip()
        match = _HEADING_NAME.match(name)
        if match:
            levels[style_id] = max(1, min(6, int(match.group(1))))
        elif _TITLE_NAME.match(name):
            levels[style_id] = 1
    return levels


def _relationships(archive: zipfile.ZipFile, source: Path) -> dict[str, str]:
    rels = _parse(archive, "word/_rels/document.xml.rels", source)
    if rels is None:
        return {}
    return {rel.get("Id", ""): posixpath.normpath(posixpath.join("word", rel.get("Target", "")))
            for rel in rels.iter(f"{_REL}Relationship")}


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


class _Walker:
    """Walks document.xml in order, collecting Markdown and comment anchors."""

    def __init__(self, levels: dict[str, int], rels: dict[str, str], media_names: dict[str, str], media_dir: str):
        self.levels = levels
        self.rels = rels
        self.media_names = media_names
        self.media_dir = media_dir
        self.active: set[str] = set()
        self.anchors: dict[str, list[str]] = {}

    def _emit(self, parts: list[str], text: str) -> None:
        parts.append(text)
        for comment_id in self.active:
            self.anchors.setdefault(comment_id, []).append(text)

    def paragraph_text(self, paragraph: ET.Element) -> str:
        parts: list[str] = []
        for node in paragraph.iter():
            tag = node.tag
            if tag == f"{_W}t" and node.text:
                self._emit(parts, node.text)
            elif tag == f"{_W}tab":
                self._emit(parts, "\t")
            elif tag in (f"{_W}br", f"{_W}cr"):
                self._emit(parts, " ")
            elif tag == f"{_W}commentRangeStart":
                self.active.add(node.get(f"{_W}id", ""))
            elif tag == f"{_W}commentRangeEnd":
                self.active.discard(node.get(f"{_W}id", ""))
            elif tag == f"{_A}blip":
                target = self.rels.get(node.get(f"{_R}embed", ""), "")
                name = self.media_names.get(target)
                if name:
                    parts.append(f"![{name}]({self.media_dir}/{name})")
        return "".join(parts).strip()

    def paragraph(self, paragraph: ET.Element) -> str:
        text = self.paragraph_text(paragraph)
        if not text:
            return ""
        props = paragraph.find(f"{_W}pPr")
        style = props.find(f"{_W}pStyle") if props is not None else None
        level = self.levels.get(style.get(f"{_W}val", "")) if style is not None else None
        if level:
            return f"{'#' * level} {text}"
        numbering = props.find(f"{_W}numPr") if props is not None else None
        if numbering is not None:
            ilvl = numbering.find(f"{_W}ilvl")
            depth = int(ilvl.get(f"{_W}val", "0")) if ilvl is not None else 0
            return f"{'  ' * depth}- {text}"
        return text

    def table(self, table: ET.Element) -> str:
        rows: list[list[str]] = []
        for row in table.findall(f"{_W}tr"):
            cells = []
            for cell in row.findall(f"{_W}tc"):
                texts = [self.paragraph_text(p) for p in cell.iter(f"{_W}p")]
                cells.append(_cell("<br>".join(t for t in texts if t)))
            rows.append(cells)
        if not rows:
            return ""
        width = max(len(row) for row in rows)
        rows = [row + [""] * (width - len(row)) for row in rows]
        lines = ["| " + " | ".join(rows[0]) + " |", "| " + " | ".join(["---"] * width) + " |"]
        lines += ["| " + " | ".join(row) + " |" for row in rows[1:]]
        return "\n".join(lines)

    def blocks(self, container: ET.Element) -> list[str]:
        out: list[str] = []
        for child in container:
            if child.tag == f"{_W}p":
                block = self.paragraph(child)
            elif child.tag == f"{_W}tbl":
                block = self.table(child)
            elif child.tag == f"{_W}sdt":
                content = child.find(f"{_W}sdtContent")
                block = "\n\n".join(self.blocks(content)) if content is not None else ""
            else:
                continue
            if block:
                out.append(block)
        return out


def _join_list_runs(blocks: list[str]) -> str:
    """Blank line between blocks, except between consecutive list items."""
    text = ""
    for index, block in enumerate(blocks):
        if index:
            both_items = blocks[index - 1].lstrip().startswith("- ") and block.lstrip().startswith("- ")
            text += "\n" if both_items else "\n\n"
        text += block
    return text


def read_docx(source: Path, *, extracted_at: str | None = None, media_stem: str | None = None) -> SourceText:
    data = source.read_bytes()
    digest = sha256(data).hexdigest()
    archive = _open_zip(source, DocxError, ".docx")
    with archive:
        infos = archive.infolist()
        try:
            document = _parse(archive, "word/document.xml", source, required=True)
            levels = _heading_levels(_parse(archive, "word/styles.xml", source))
            rels = _relationships(archive, source)
            comments_xml = _parse(archive, "word/comments.xml", source)
            images: list[tuple[str, bytes]] = []
            media_names: dict[str, str] = {}
            used: set[str] = set()
            # word/media/ first: it is where Word keeps what the body embeds.
            rank = lambda item: (0 if item.filename.startswith("word/media/") else 1, item.filename)
            for info in sorted(infos, key=rank):
                name = info.filename
                if info.is_dir() or not name.startswith(MEDIA_PREFIXES):
                    continue
                base = posixpath.basename(name)
                if not base:
                    continue
                out_name = base if base not in used else f"{name.split('/')[0]}-{base}"
                used.add(out_name)
                media_names[posixpath.normpath(name)] = out_name
                images.append((out_name, archive.read(name)))
        except (zipfile.BadZipFile, EOFError, OSError) as exc:  # truncated or damaged entries
            raise DocxError(f"{source.name}: damaged .docx ({exc}).") from exc

    media_dir = media_dir_name(media_stem or source.stem)
    walker = _Walker(levels, rels, media_names, media_dir)
    body = document.find(f"{_W}body")
    blocks = walker.blocks(body) if body is not None else []

    comments: list[str] = []
    if comments_xml is not None:
        for comment in comments_xml.iter(f"{_W}comment"):
            comment_id = comment.get(f"{_W}id", "")
            author = comment.get(f"{_W}author", "") or "unknown"
            date = (comment.get(f"{_W}date", "") or "")[:10] or "undated"
            text = " ".join(t.text or "" for t in comment.iter(f"{_W}t")).strip()
            anchor = "".join(walker.anchors.get(comment_id, [])).strip()
            on = f' on "{anchor}"' if anchor else " (no anchor)"
            comments.append(f'- `C-{comment_id}` {author}, {date}: "{text}"{on}')

    when = extracted_at or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [
        f"> Extracted from `{source.name}` (sha256 `{digest}`) on {when} by Ignite Sentinel (IMP-270). "
        "The original is only read.",
        "",
        _join_list_runs(blocks) if blocks else "_No text in the document body._",
        "",
        "## Comments (extracted)",
        "",
        "\n".join(comments) if comments else "- None.",
        "",
        "## Images (extracted)",
        "",
        "\n".join(f"- `{original}` -> `{media_dir}/{name}`" for original, name in media_names.items()) if media_names else "- None.",
        "",
    ]
    return SourceText(text="\n".join(lines), kind="docx", images=images, comments=len(comments))


# --- .xlsx and .pptx (REL-061, D-1 = B) --------------------------------------------

_S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
_NOTE_SKIP = {"sldNum", "hdr", "ftr", "dt", "sldImg"}


def _rel_targets(archive: zipfile.ZipFile, rels_name: str, base_dir: str, source: Path,
                 error: type[SourceFormatError], what: str) -> dict[str, tuple[str, str]]:
    """Relationship id -> (resolved part name, type suffix) from a `.rels` part ({} if the part is absent)."""
    rels = _parse(archive, rels_name, source, error=error, what=what)
    out: dict[str, tuple[str, str]] = {}
    if rels is None:
        return out
    for rel in rels.iter(f"{_REL}Relationship"):
        target = rel.get("Target", "")
        name = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(base_dir, target))
        out[rel.get("Id", "")] = (name, rel.get("Type", "").rsplit("/", 1)[-1])
    return out


def _banner(source: Path, digest: str, when: str) -> list[str]:
    return [f"> Extracted from `{source.name}` (sha256 `{digest}`) on {when} by Ignite Sentinel (REL-061). "
            "The original is only read.", ""]


def _column(ref: str) -> int:
    index = 0
    for char in ref:
        if not char.isalpha():
            break
        index = index * 26 + (ord(char.upper()) - 64)
    return max(index - 1, 0)


def _si_text(item: ET.Element) -> str:
    """Text of a shared/inline string: its plain `t` or its rich runs, never the phonetic guide."""
    plain = item.find(f"{_S}t")
    if plain is not None:
        return plain.text or ""
    return "".join(t.text or "" for run in item.findall(f"{_S}r") for t in run.findall(f"{_S}t"))


def _sheet_rows(sheet: ET.Element, shared: list[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in sheet.iter(f"{_S}row"):
        cells: list[str] = []
        for cell in row.findall(f"{_S}c"):
            kind = cell.get("t", "n")
            value = cell.find(f"{_S}v")
            raw = (value.text or "") if value is not None else ""
            if kind == "inlineStr":
                inline = cell.find(f"{_S}is")
                text = _si_text(inline) if inline is not None else ""
            elif kind == "s":
                text = shared[int(raw)] if raw.strip().isdigit() and int(raw) < len(shared) else ""
            elif kind == "b":
                text = "TRUE" if raw.strip() == "1" else "FALSE"
            else:  # n, str, e, d: the stored value as written
                text = raw
            index = _column(cell.get("r", "")) if cell.get("r") else len(cells)
            if index >= len(cells):
                cells.extend([""] * (index - len(cells) + 1))
            cells[index] = _cell(text)
        while cells and not cells[-1]:
            cells.pop()
        if any(cells):
            rows.append(cells)
    return rows


def _table(rows: list[list[str]]) -> str:
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "| " + " | ".join(["---"] * width) + " |"]
    return "\n".join(lines + ["| " + " | ".join(row) + " |" for row in rows[1:]])


def read_xlsx(source: Path, *, extracted_at: str | None = None) -> SourceText:
    """Sheet by sheet: `## <sheet name>` and its non-empty rows as a Markdown table (cell text and values only)."""
    what = "an Excel workbook"
    digest = sha256(source.read_bytes()).hexdigest()
    with _open_zip(source, XlsxError, ".xlsx") as archive:
        try:
            workbook = _parse(archive, "xl/workbook.xml", source, required=True, error=XlsxError, what=what)
            rels = _rel_targets(archive, "xl/_rels/workbook.xml.rels", "xl", source, XlsxError, what)
            shared_xml = _parse(archive, "xl/sharedStrings.xml", source, error=XlsxError, what=what)
            shared = [_si_text(si) for si in shared_xml.iter(f"{_S}si")] if shared_xml is not None else []
            sections: list[str] = []
            for sheet in workbook.iter(f"{_S}sheet"):
                part = rels.get(sheet.get(f"{_R}id", ""), ("", ""))[0]
                xml = _parse(archive, part, source, error=XlsxError, what=what) if part else None
                rows = _sheet_rows(xml, shared) if xml is not None else []
                name = (sheet.get("name") or "Sheet").replace("\n", " ")
                sections.append(f"## {name}\n\n" + (_table(rows) if rows else "_No data in the sheet._"))
        except (zipfile.BadZipFile, EOFError, OSError, ValueError) as exc:
            raise XlsxError(f"{source.name}: damaged .xlsx ({exc}).") from exc
    when = extracted_at or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    body = "\n\n".join(sections) if sections else "_No sheets in the workbook._"
    return SourceText(text="\n".join(_banner(source, digest, when) + [body, ""]), kind="xlsx")


def _paragraphs(root: ET.Element, skip_placeholders: set[str] = frozenset()) -> list[str]:
    out: list[str] = []
    for shape in root.iter():
        if shape.tag != f"{_P}sp" and shape.tag != f"{_P}graphicFrame" and shape.tag != f"{_P}cxnSp":
            continue
        ph = shape.find(f".//{_P}ph")
        if ph is not None and ph.get("type", "") in skip_placeholders:
            continue
        for paragraph in shape.iter(f"{_A}p"):
            parts = []
            for node in paragraph.iter():
                if node.tag == f"{_A}t" and node.text:
                    parts.append(node.text)
                elif node.tag == f"{_A}br":
                    parts.append(" ")
            text = "".join(parts).strip()
            if text:
                out.append(text)
    return out


def read_pptx(source: Path, *, extracted_at: str | None = None) -> SourceText:
    """Slide by slide in presentation order: `## Slide N`, its paragraphs, then `Notes:` with the speaker notes."""
    what = "a PowerPoint presentation"
    digest = sha256(source.read_bytes()).hexdigest()
    with _open_zip(source, PptxError, ".pptx") as archive:
        try:
            presentation = _parse(archive, "ppt/presentation.xml", source, required=True, error=PptxError, what=what)
            rels = _rel_targets(archive, "ppt/_rels/presentation.xml.rels", "ppt", source, PptxError, what)
            sections: list[str] = []
            for number, slide_id in enumerate(presentation.iter(f"{_P}sldId"), start=1):
                part = rels.get(slide_id.get(f"{_R}id", ""), ("", ""))[0]
                slide = _parse(archive, part, source, error=PptxError, what=what) if part else None
                lines = [f"## Slide {number}", ""]
                paragraphs = _paragraphs(slide) if slide is not None else []
                lines += [f"- {text}" for text in paragraphs] if paragraphs else ["_No text on the slide._"]
                if slide is not None:
                    slide_dir, slide_file = posixpath.split(part)
                    slide_rels = _rel_targets(archive, f"{slide_dir}/_rels/{slide_file}.rels", slide_dir,
                                              source, PptxError, what)
                    notes_part = next((name for name, kind in slide_rels.values() if kind == "notesSlide"), "")
                    notes = _parse(archive, notes_part, source, error=PptxError, what=what) if notes_part else None
                    notes_text = _paragraphs(notes, _NOTE_SKIP) if notes is not None else []
                    if notes_text:
                        lines += ["", "Notes: " + " ".join(notes_text)]
                sections.append("\n".join(lines))
        except (zipfile.BadZipFile, EOFError, OSError, ValueError) as exc:
            raise PptxError(f"{source.name}: damaged .pptx ({exc}).") from exc
    when = extracted_at or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    body = "\n\n".join(sections) if sections else "_No slides in the presentation._"
    return SourceText(text="\n".join(_banner(source, digest, when) + [body, ""]), kind="pptx")
