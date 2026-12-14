"""IMP-285: secrets and sensitive data at ingestion.

`/ingest`, `/sync`, `/resolve-gaps` and `/harvest` (IMP-336) run every incoming
source through `sanitize_text` before anything is extracted. The user's original file is never touched; what enters
the workspace (the raw-sources copy and every artifact derived from it) carries
`<SECRETO:type>` instead of the secret, and each redaction opens an alert in
the secret-alerts report (key `secret_alerts`) that records the type, the line and a SHA-256
fingerprint — never the value. A confirmed false positive is allowlisted by that
fingerprint in `secrets_allowlist.txt` at the workspace root. The commands that
take an agent or BA payload apply the same redaction through `payload_hygiene` (IMP-342).

Personal data (emails, phone numbers, card numbers) is reported only, and only
when the workspace opts in with `pii_report: true`: it is never redacted.
"""

from __future__ import annotations

from .errors import InputError  # IMP-302: typed errors

import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from .core import layout
from .core.hashing import content_sha256, file_content_hash
from .core.io import append_text, copy_file, parse_json, read_json, remove, write_bytes, write_text
from .source_formats import TEXT_SUFFIXES, SourceText, media_dir_name, read_source

ALLOWLIST_FILE = "secrets_allowlist.txt"
ALERTS_FILE = layout.rel("secret_alerts")
PII_REPORT_FILE = layout.rel("pii_report")

# Ordered: a span claimed by an earlier type is not reported again by a later one.
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private_key",
        re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----.*?-----END (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----", re.S),
    ),
    (
        "connection_string",
        re.compile(
            r"(?i)\b(?:Server|Data Source|Host|Endpoint|AccountName)=[^;\n]+;(?:[^;\n]*;)*?\s*"
            r"(?:Password|Pwd|AccountKey|SharedAccessKey)=[^;\s]+;?"
        ),
    ),
    ("url_credentials", re.compile(r"\b[a-z][a-z0-9+.-]{1,20}://[^\s:/@]+:[^\s/@]+@[^\s/]+", re.I)),
    (
        "cloud_key",
        re.compile(
            r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
            r"|\bAIza[0-9A-Za-z_-]{35}\b"
            r"|(?i:aws_secret_access_key)\s*[:=]\s*[\"']?[A-Za-z0-9/+=]{40}\b"
        ),
    ),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    (
        "token",
        re.compile(
            r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b"
            r"|\bgithub_pat_[A-Za-z0-9_]{60,}\b"
            r"|\bglpat-[A-Za-z0-9_-]{20}\b"
            r"|\bxox[abprs]-[A-Za-z0-9-]{10,}\b"
            r"|\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{32,}\b"
            # IMP-336: Stripe secret / restricted keys and webhook secrets, npm, SendGrid
            r"|\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b"
            r"|\bwhsec_[A-Za-z0-9]{24,}\b"
            r"|\bnpm_[A-Za-z0-9]{36}\b"
            r"|\bSG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}\b"
            r"|(?i:\bbearer\s+)[A-Za-z0-9._~+/-]{24,}=*"
        ),
    ),
    (
        # IMP-336: `password = …`, `api_key: …`, `"pwd": "…"`. Only the value is
        # redacted (group `value`), so the line still says what was there; the value
        # must look like a secret (see `_credential_value_ok`), so prose such as
        # `Password: required` or a placeholder such as `<your password>` passes.
        "credential",
        re.compile(
            r"(?i)(?<![A-Za-z0-9])(?:[A-Za-z0-9]+[_-])*"
            r"(?:password|passwd|pwd|secret|client[_-]?secret|api[_-]?key|access[_-]?key|secret[_-]?key"
            r"|(?:access|auth|api|refresh)[_-]?token|token)"
            r"(?![A-Za-z0-9])[\"']?[ \t]*[:=][ \t]*[\"']?"
            r"(?P<value>[^\s\"'<>`]+)"
        ),
    ),
)
SECRET_TYPES = tuple(name for name, _ in SECRET_PATTERNS)

_PLACEHOLDER_PREFIXES = ("your", "my_", "my-", "example", "placeholder", "redacted", "dummy", "sample")


def _credential_value_ok(value: str) -> bool:
    """A key-value credential counts only when its value is plausibly a real secret.

    At least 6 characters with a letter and a digit (``hunter2``-shaped), or at
    least 20 characters of key-like charset. Placeholders (``***``, ``xxxx``,
    ``${VAR}``, ``{{VAR}}``, ``%VAR%``, ``<…>``, ``your-password``) and code
    (``match.group(0)``, ``args.password1``) never count.
    """
    value = value.rstrip(".,;)")
    if value[:1] in {"$", "{", "%", "<", "*", "["}:
        return False
    if value.lower().startswith(_PLACEHOLDER_PREFIXES):
        return False
    if len(set(value.lower())) <= 2:  # xxxxxxxx, ********, 00000000
        return False
    # code rather than a value: a call (`match.group(0)`) or an attribute chain (`args.password1`)
    if "(" in value or re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+", value):
        return False
    has_letter = any(char.isalpha() for char in value)
    has_digit = any(char.isdigit() for char in value)
    if len(value) >= 6 and has_letter and has_digit:
        return True
    return len(value) >= 20 and re.fullmatch(r"[A-Za-z0-9_+/=.-]+", value) is not None


_VALIDATORS = {"credential": _credential_value_ok}

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone", re.compile(r"(?<![\w+])\+?\d[\d ().-]{8,}\d\b")),
    ("card_number", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
)


@dataclass(frozen=True)
class SecretFinding:
    type: str
    start: int
    end: int
    line: int
    fingerprint: str  # sha256 of the matched value

    @property
    def short(self) -> str:
        return self.fingerprint[:12]


def fingerprint(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def redaction_marker(kind: str) -> str:
    return f"<SECRETO:{kind}>"


def detect_secrets(text: str, allowlist: frozenset[str] | set[str] = frozenset()) -> list[SecretFinding]:
    claimed: list[tuple[int, int]] = []
    findings: list[SecretFinding] = []
    for kind, pattern in SECRET_PATTERNS:
        validator = _VALIDATORS.get(kind)
        for match in pattern.finditer(text):
            # IMP-336: a pattern with a `value` group redacts only that group.
            group = "value" if "value" in pattern.groupindex else 0
            if validator and not validator(match.group(group)):
                continue
            start, end = match.span(group)
            if group:
                end = start + len(match.group(group).rstrip(".,;)"))
            claim_start = match.start()  # the whole match, so `api_key: <token>` is one finding
            if any(claim_start < taken_end and taken_start < end for taken_start, taken_end in claimed):
                continue
            claimed.append((start, end))
            digest = fingerprint(text[start:end])
            if digest in allowlist:
                continue
            findings.append(SecretFinding(kind, start, end, text.count("\n", 0, start) + 1, digest))
    return sorted(findings, key=lambda item: item.start)


def redact(text: str, findings: list[SecretFinding]) -> str:
    for finding in sorted(findings, key=lambda item: item.start, reverse=True):
        text = text[: finding.start] + redaction_marker(finding.type) + text[finding.end :]
    return text


def load_allowlist(workspace: Path) -> frozenset[str]:
    path = workspace / ALLOWLIST_FILE
    if not path.exists():
        return frozenset()
    entries = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        value = line.split("#", 1)[0].strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", value):
            entries.add(value)
    return frozenset(entries)


def _luhn_ok(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def detect_pii(text: str) -> list[tuple[str, int]]:
    """(type, line) pairs for personal data; report-only, the values are never kept."""
    found: list[tuple[str, int]] = []
    for kind, pattern in PII_PATTERNS:
        for match in pattern.finditer(text):
            value = match.group(0)
            if kind == "card_number":
                digits = re.sub(r"\D", "", value)
                if not 13 <= len(digits) <= 19 or not _luhn_ok(digits):
                    continue
            found.append((kind, text.count("\n", 0, match.start()) + 1))
    return found


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record_alerts(workspace: Path, source_name: str, findings: list[SecretFinding]) -> Path | None:
    if not findings:
        return None
    path = workspace / ALERTS_FILE
    if not path.exists():
        write_text(
            path,
            "# Secret Alerts\n\n"
            "Secrets found in incoming sources were redacted before extraction. A file from outside "
            "the workspace was not modified; a file dropped in the sources folder was redacted in place "
            "and its original kept, git-ignored, in Sentinel's cache. Rotate the secret at its origin. A "
            f"confirmed false positive goes to `{ALLOWLIST_FILE}` by its full fingerprint.\n\n"
            "| Detected (UTC) | Source | Line | Type | Fingerprint (sha256, 12) |\n"
            "|---|---|---|---|---|\n",
        )
    rows = "".join(
        f"| {_now()} | `{source_name}` | {item.line} | {item.type} | `{item.short}` |\n" for item in findings
    )
    append_text(path, rows)
    return path


def record_pii_report(workspace: Path, source_name: str, found: list[tuple[str, int]]) -> Path | None:
    if not found:
        return None
    path = workspace / PII_REPORT_FILE
    if not path.exists():
        write_text(
            path,
            "# Personal Data Report\n\n"
            "Opt-in (`pii_report: true`). Report only: nothing was redacted and no value is stored here.\n\n"
            "| Detected (UTC) | Source | Line | Type |\n|---|---|---|---|\n",
        )
    append_text(path, "".join(f"| {_now()} | `{source_name}` | {line} | {kind} |\n" for kind, line in found))
    return path


@dataclass(frozen=True)
class SanitizedSource:
    text: str
    findings: tuple[SecretFinding, ...]
    alerts_path: Path | None
    pii_path: Path | None
    # H29a (spec §3.3), set by `register_in_place` only: the registered file after it (`<stem>.md` when a binary with
    # secrets was replaced by its redacted extraction), the unredacted original kept in the cache, the path it replaced,
    # and what was read from the file.
    path: Path | None = None
    original: Path | None = None
    replaced: Path | None = None
    extracted: SourceText | None = None

    @property
    def redactions(self) -> int:
        return len(self.findings)


def sanitize_text(workspace: Path, source_name: str, text: str, pii_report: bool = False) -> SanitizedSource:
    findings = detect_secrets(text, load_allowlist(workspace))
    alerts = record_alerts(workspace, source_name, findings)
    pii = record_pii_report(workspace, source_name, detect_pii(text)) if pii_report else None
    return SanitizedSource(redact(text, findings), tuple(findings), alerts, pii)


def pii_report_enabled(config: dict[str, object]) -> bool:
    value = config.get("pii_report", False)
    return value is True or str(value).strip().lower() in {"true", "yes", "1"}


def ingest_source(
    workspace: Path, source: Path, target: Path, pii_report: bool = False, extracted: SourceText | None = None
) -> tuple[str, SanitizedSource]:
    """Store the workspace copy of `source` (redacted when needed) and return the text to extract from.

    The original file is only read. Without findings a text copy is byte-identical;
    with findings the copy keeps the original line endings and carries the markers.
    A `.docx` (IMP-270) is stored as its Markdown extraction, with its images in
    `<stem>_media/` next to it.
    """
    extracted = extracted or read_source(source, media_stem=target.stem)
    result = sanitize_text(workspace, source.name, extracted.text, pii_report)
    if result.redactions or extracted.kind != "text":
        write_text(target, result.text, newline="")
    else:
        copy_file(source, target)
    for name, data in extracted.images:
        write_bytes(target.parent / media_dir_name(target.stem) / name, data)
    return result.text.replace("\r\n", "\n").replace("\r", "\n"), result


# --- H29a (spec §3.3): a file dropped in `1_sources/` is the source; redaction and extraction happen in place ---------

_EXTRACTION_HEADER = "<!-- sentinel-extraction {} -->\n"
_EXTRACTION_HEADER_RE = re.compile(r"\A<!-- sentinel-extraction (\{.*?\}) -->\r?\n")


def originals_path(workspace: Path, source_id: str) -> Path:
    """`.sentinel/cache/originals/<F-NN>/`: where the unredacted original of an in-place redaction is kept. The cache is
    git-ignored, never indexed and never packaged: the original never leaves the machine."""
    return layout.artifact_path(workspace, "originals_dir", name=source_id)


_EXTRACTION_ID_RE = re.compile(r"[FL]-\d{2,}")


def extraction_path(base: Path, source_id: str) -> Path:
    """`.sentinel/state/extracted/<F-NN>.md`: the versioned text of a non-text source, so its citations verify on a
    fresh clone. Its header records the hash of the file it came from (`from_hash`). The name is a row id, `F-NN` of
    a project or `L-NN` of the library, and nothing else: any other value is refused (ValueError), so no id read from
    a manifest can name a file outside the folder."""
    if not isinstance(source_id, str) or not _EXTRACTION_ID_RE.fullmatch(source_id):
        raise ValueError(f"not a source row id for an extraction: {source_id!r}")
    return layout.artifact_path(base, "extracted", name=source_id)


def write_extraction(base: Path, source_id: str, source: Path, extracted: SourceText, text: str) -> Path:
    """Store the extraction of `source` (with its images in `<F-NN>_media/`) and the hash it was taken from."""
    target = extraction_path(base, source_id)
    header = _EXTRACTION_HEADER.format('{"from_hash": "%s"}' % file_content_hash(source))
    write_text(target, header + text.replace("\r\n", "\n"))
    for name, data in extracted.images:
        write_bytes(layout.artifact_path(base, "extracted_media", name=source_id) / name, data)
    return target


def read_extraction(base: Path, source_id: str, source: Path) -> str | None:
    """The stored extraction of `source`, or None when there is none or it came from other bytes (it is rebuilt when
    the file is registered again). An id that is not a row id reads nothing (fail closed)."""
    try:
        path = extraction_path(base, source_id)
    except ValueError:
        return None
    if not path.is_file() or not source.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    match = _EXTRACTION_HEADER_RE.match(text)
    try:
        recorded = parse_json(match.group(1)).get("from_hash") if match else None
    except (ValueError, AttributeError):  # a malformed header proves nothing: stale, so it fails closed (None)
        recorded = None
    if recorded != file_content_hash(source):
        return None
    return text[match.end():]


def stored_text(base: Path, source_id: str, path: Path) -> str | None:
    """The text a registered file stands for, never read live (0.58.0, A2): a text file its own UTF-8 text; a binary
    (`.docx`) the stored extraction of its row (`base`'s `extraction_path(source_id)`) only while its `from_hash` is the
    binary's hash. None when there is none, it is stale, or the file is not UTF-8: the caller fails closed. The
    extraction is the redacted text; the unredacted original (`originals_path`) is never what this reads."""
    if extraction_backed(path):
        return read_extraction(base, source_id, path)
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def extraction_backed(path: Path) -> bool:
    """A supported non-text source (`.docx`): what Sentinel reads of it is its stored extraction, never its bytes."""
    from .source_formats import SUPPORTED_SUFFIXES

    return _binary(path) and path.suffix.lower() in SUPPORTED_SUFFIXES


def registered_text(base: Path, path: Path) -> str:
    """The text Sentinel reads and cites for a file of `1_sources/`: a text file itself; a binary (`.docx`) its stored
    extraction (`extraction_path` of its row), read again from the binary only when none matches its bytes."""
    if not _binary(path):
        return path.read_text(encoding="utf-8")
    from .source_registry import key_scope, row_for_hash, row_for_path

    manifest = read_json(layout.artifact_path(base, "source_manifest"), {})
    try:
        relative = path.resolve().relative_to(Path(base).resolve()).as_posix()
    except ValueError:
        relative = path.as_posix()
    # the row of these very bytes first (after a new version the path names the old row too), then the row of the path
    # (R29: the row of those bytes in the path's own scope, project or change)
    for row in (row_for_hash(manifest, file_content_hash(path), key_scope(relative)), row_for_path(manifest, relative)):
        stored = read_extraction(base, str(row["id"]), path) if row else None
        if stored is not None:
            return stored
    # no stored extraction for these bytes (not registered yet, or a candidate version): read live, redacted like any
    # source, without recording alerts (the registration that follows records them)
    text = read_source(path).text
    return redact(text, detect_secrets(text, load_allowlist(base)))


def _binary(path: Path) -> bool:
    return path.suffix.lower() not in TEXT_SUFFIXES


def _replacement_path(path: Path) -> Path:
    """The `<stem>.md` that replaces a binary with secrets in its own folder (a free name)."""
    from .core.text import unique_path

    return unique_path(path.with_suffix(".md"))


def in_place_digest(workspace: Path, path: Path) -> str:
    """The hash the row of `path` will carry once `register_in_place` ran, computed without writing anything: the file's
    own hash without secrets (a binary too), else the hash of its redacted text."""
    extracted = read_source(path)
    findings = detect_secrets(extracted.text, load_allowlist(workspace))
    if not findings:
        return file_content_hash(path)
    if extracted.kind != "text":
        extracted = read_source(path, media_stem=_replacement_path(path).stem)
        findings = detect_secrets(extracted.text, load_allowlist(workspace))
    return content_sha256(redact(extracted.text, findings).encode("utf-8"))


def register_in_place(workspace: Path, path: Path, source_id: str, *, pii_report: bool = False) -> SanitizedSource:
    """Redact a file dropped in `1_sources/` where it is (spec §3.3).

    - Text without secrets: untouched. A binary without secrets: untouched; its extraction is versioned state
      (`extraction_path`), and the row hash stays the binary's.
    - Text with secrets: the original moves to `originals_path(workspace, source_id)` and the file is rewritten with
      the markers, so the row hash is the hash of the redacted content.
    - A binary with secrets cannot be redacted: it moves to the originals folder and its redacted extraction takes its
      place as `<stem>.md` (`path` of the result; `replaced` is the binary's old path, kept by the caller as an alias).
    """
    extracted = read_source(path, media_stem=source_id if _binary(path) else None)
    binary = extracted.kind != "text"
    target = path
    if binary and detect_secrets(extracted.text, load_allowlist(workspace)):
        target = _replacement_path(path)
        extracted = read_source(path, media_stem=target.stem)
    result = sanitize_text(workspace, path.name, extracted.text, pii_report)
    if not result.redactions:
        if binary:
            write_extraction(workspace, source_id, path, extracted, result.text)
        return replace(result, path=path, extracted=extracted)
    from .core.text import unique_path

    # a free name: two files whose redacted texts match share one row (R29), and each original is kept
    original = unique_path(originals_path(workspace, source_id) / path.name)
    copy_file(path, original)
    if target == path:
        write_text(path, result.text, newline="")
        return replace(result, path=path, original=original, extracted=extracted)
    write_text(target, result.text, newline="")
    for name, data in extracted.images:
        write_bytes(target.parent / media_dir_name(target.stem) / name, data)
    remove(path)
    return replace(result, path=target, original=original, replaced=path, extracted=extracted)


_WORKSPACE_REF = r"workspaces[/\\]{name}(?![\w-])"  # either path separator


def output_leaks(project_id: str, text: str, workspace: Path) -> list[str]:
    """Secrets or references to another workspace in a view or export about to be written."""
    leaks = [f"secret {item.type} (line {item.line})" for item in detect_secrets(text, load_allowlist(workspace))]
    workspaces_dir = workspace.parent
    if workspaces_dir.is_dir():
        for sibling in sorted(workspaces_dir.iterdir()):
            if sibling.is_dir() and sibling.name != project_id:
                if re.search(_WORKSPACE_REF.format(name=re.escape(sibling.name)), text):
                    leaks.append(f"reference to workspace {sibling.name}")
    return leaks


class OutputLeak(InputError):
    """A view or export would carry a secret or another workspace's content (IMP-285)."""


def assert_no_leaks(project_id: str, text: str, workspace: Path, what: str) -> None:
    leaks = output_leaks(project_id, text, workspace)
    if leaks:
        raise OutputLeak(f"refusing to write {what} for {project_id}: " + "; ".join(leaks))
