"""H29a R-a (0.55.0): helpers shared by `test_h29a_walks.py` and `test_h29a_migrate.py`.

The scenarios are the executable specification of the new folder layout (spec 2026-12-05, sections 2, 3, 5, 7, 9).
Every expected path is written here and in the tests as a literal v2 path: `sentinel/core/layout.py` is never used to
derive an expected value. Nothing here touches `sentinel/`; the scenarios fail today and the tasks that build the layout
remove their `@expected_defect` marks.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

from tests.guide_paths import ROOT
from tests.inc9d_support import FX, FX_ES, JsonBackend, cli, ok, stage, workdir  # noqa: F401  (re-exported on purpose)

PA = "PROV_ALTA"
PORTAL = "PROV_PORTAL"
CLIENT = "COMPRAS"
OWN = "_own"
KINDS = ("request", "answers", "meetings", "conversations", "design", "technology", "regulations", "product", "quality")
INPUTS = ROOT / "tests" / "fixtures" / "h29a" / "inputs"
LEGACY = ROOT / "tests" / "fixtures" / "h28_2d" / "legacy_047"
REQUEST = "request_alta_en.md"  # tests/fixtures/inc9b
ANSWERS = FX / "answers_alta_en.md"
DATE_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}-")


def project_dir(project_id: str = PA, client: str = OWN) -> Path:
    """`workspaces/<client>/projects/<project>` under the current folder (the v2 location, literal)."""
    return Path.cwd() / "workspaces" / client / "projects" / project_id


def init_project(project_id: str = PA, *extra: str, client: str = OWN) -> Path:
    """`/init` and the first thing a BA sees: the four doors and the nine kind folders (spec 2, rule 6)."""
    ok("init", project_id, *extra)
    base = project_dir(project_id, client)
    assert base.is_dir(), f"/init did not create {base}"
    for kind in KINDS:
        assert (base / "1_sources" / kind).is_dir(), f"/init did not create 1_sources/{kind}/"
    return base


def drop(base: Path, relative: str, content: str | bytes | Path) -> Path:
    """The user puts a file in a folder (text, bytes, or a copy of a fixture)."""
    target = base / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, Path):
        shutil.copy(content, target)
    elif isinstance(content, bytes):
        target.write_bytes(content)
    else:
        target.write_text(content, encoding="utf-8")
    return target


def ingest_request(base: Path, project_id: str = PA) -> Path:
    """Drop the synthetic request in `1_sources/request/` and `/ingest` it in place."""
    target = drop(base, f"1_sources/request/{REQUEST}", FX / REQUEST)
    ok("ingest", project_id, "--source", str(target))
    return target


def registry(project_id: str = PA) -> list[dict]:
    return ok("sources", project_id).json["registry"]


def row_paths(row: dict) -> list[str]:
    """Every path a row knows (current path, copies, aliases), posix, lower-cased only for comparing."""
    keys = ("paths", "copies", "aliases")
    return [str(p).replace("\\", "/") for key in keys for p in (row.get(key) or [])]


def row_with_path(rows: list[dict], tail: str) -> dict | None:
    """The row that has a path ending in `tail` (a posix tail such as `1_sources/technology/x.md`)."""
    found = [r for r in rows if any(p.endswith(tail) for p in row_paths(r))]
    return found[0] if found else None


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def row_hash(path: Path) -> str:
    """What an F-NN row records as `hash` (IMP-291): the sha256 with CRLF read as LF, so a Windows checkout with
    `core.autocrlf=true` (fixtures in CRLF) gives the same value as an LF one."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def tree(base: Path, skip: tuple[str, ...] = (".sentinel/cache",)) -> list[str]:
    """Every file and folder under `base` (folders end in `/`), posix, relative, without the cache."""
    found: set[str] = set()
    for path in base.rglob("*"):
        rel = path.relative_to(base).as_posix()
        if any(rel == s or rel.startswith(s + "/") for s in skip):
            continue
        found.add(rel + "/" if path.is_dir() else rel)
    return sorted(found)


def files_under(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else []


def fill_answers(gaps_md: Path, answers_fixture: Path = ANSWERS) -> None:
    """The BA answers inside `2_work/gaps.md`: each `### GAP-X` block of the fixture fills the same block of the file."""
    text = gaps_md.read_text(encoding="utf-8")
    for block in re.split(r"(?m)^### ", answers_fixture.read_text(encoding="utf-8"))[1:]:
        gap_id = block.splitlines()[0].strip()
        fields = dict(re.findall(r"(?m)^- ([^:\n]+): (.*)$", block))
        pattern = re.compile(r"(?ms)(^### " + re.escape(gap_id) + r" - .*?^Client / domain response:\s*\n\n)- Answer:.*?^- Closure reason:[^\n]*$")
        filled = (f"- Answer: {fields['Answer']}\n- Owner / source: {fields['Owner / source']}\n"
                  f"- Evidence or reference: {fields['Evidence or reference']}\n- Decision status: {fields['Decision status']}\n- Closure reason:")
        text, count = pattern.subn(lambda m: m.group(1) + filled, text, count=1)
        assert count == 1, f"{gap_id} has no answer block in {gaps_md.name}"
    gaps_md.write_text(text, encoding="utf-8")


def make_docx(path: Path, paragraphs: list[str]) -> Path:
    """A minimal real .docx (a zip with `word/document.xml`), written with the standard library."""
    body = "".join(f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>" for text in paragraphs)
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + body + "</w:body></w:document>")
    content_types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'
                     '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
    return path


def unpack_legacy_as(folder: Path, project_id: str = "PROV_LEG") -> Path:
    """The 0.47.0 fixture as the workspace `folder/workspaces/<project_id>` (the fixture is never edited).

    The fixture is the project ALTA_PROV; moving it to another folder name needs the name inside the text files too
    (state, graph, reports quote it), and the `{WORK}` placeholder stands for the folder the build ran in. Registered
    sources contain neither token, so their hashes stay those of the manifest."""
    base = folder / "workspaces" / project_id
    for source in sorted(LEGACY.rglob("*")):
        if not source.is_file():
            continue
        target = base / source.relative_to(LEGACY)
        target.parent.mkdir(parents=True, exist_ok=True)
        data = source.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            target.write_bytes(data)
            continue
        text = text.replace("{WORK}", folder.resolve().as_posix()).replace("ALTA_PROV", project_id)
        target.write_bytes(text.encode("utf-8"))
    add_runtime_leftovers(base)
    return base


def add_runtime_leftovers(base: Path) -> None:
    """What a 0.5x workspace that ever ran a command also holds and the fixture lacks: the command lock (truncated, never
    deleted; B4) and the orphan temporary file of an interrupted atomic write (`io.write_bytes`). /migrate never moves
    them as the user's files."""
    lock = base / ".sentinel" / "lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("pid=4242 command=sync\n", encoding="utf-8")
    (base / "01_discovery").mkdir(parents=True, exist_ok=True)
    (base / "01_discovery" / ".gaps.md.k3j2x9.tmp").write_text("half a gaps.md\n", encoding="utf-8")


def json_text(res) -> str:
    """The whole printed result as one string, for 'is this named anywhere in the answer' checks."""
    return res.out + res.err


class SharedBuild(unittest.TestCase):
    """Build a workspace once per class, lazily inside the first test (so a failing build is that test's failure).

    Subclasses implement `build()` (runs with the current folder set to the class folder). Tests only read.
    """

    _folder: Path | None = None

    @classmethod
    def build(cls) -> None:
        raise NotImplementedError

    @classmethod
    def tearDownClass(cls) -> None:
        if cls._folder is not None:
            shutil.rmtree(cls._folder, ignore_errors=True)
        super().tearDownClass()

    def shared(self) -> Path:
        import os

        cls = type(self)
        if cls._folder is None:
            folder = Path(tempfile.mkdtemp(prefix=f"sentinel_{cls.__name__}_"))
            old = Path.cwd()
            os.chdir(folder)
            try:
                cls.build()
            except BaseException:
                os.chdir(old)
                shutil.rmtree(folder, ignore_errors=True)
                raise
            os.chdir(old)
            cls._folder = folder
        self._old = Path.cwd()
        os.chdir(cls._folder)
        self.addCleanup(os.chdir, self._old)
        return cls._folder


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def outside_dir(case: unittest.TestCase) -> Path:
    """A folder outside the repo and the workspaces, for files a user hands over from elsewhere (`input/` no longer exists)."""
    folder = Path(tempfile.mkdtemp(prefix="sentinel_outside_"))
    case.addCleanup(shutil.rmtree, folder, True)
    return folder
