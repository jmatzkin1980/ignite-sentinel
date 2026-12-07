"""Small shared helpers that several commands used to copy (IMP-338)."""
from __future__ import annotations

import re
import shlex
from pathlib import Path

from ..errors import InputError
from .io import read_json
from .paths import state_path

PROJECT_LANGUAGES = {"es", "en"}
UNIQUE_PATH_LIMIT = 1000


def project_language(project_id: str) -> str:
    """The project's language from its state, `en` when unset or unknown."""
    state = read_json(state_path(project_id), {})
    language = state.get("project_language", "en") if isinstance(state, dict) else "en"
    return str(language) if language in PROJECT_LANGUAGES else "en"


_PLACEHOLDER_RE = re.compile(r"^<[^<>]+>$")
# M-4 (0.54.0 review): the bare words Sentinel prints in the commands it suggests (`--source PATH`, `--id GAP`, `--reason TEXT`).
# Exact, upper-case tokens only: a real reason or evidence text is never one of them. `accepted|rejected` (a choice between
# words, no spaces) is a placeholder too.
_PLACEHOLDER_WORDS = frozenset({"PATH", "FILE", "ARCHIVO", "ID", "GAP", "TEXT", "TEXTO"})
_ALTERNATION_RE = re.compile(r"^[A-Za-z_]+(?:\|[A-Za-z_]+)+$")


def is_placeholder(value: str) -> bool:
    """True for a value that is entirely a placeholder: empty, `...`, `…`, `<something>`, a bare word Sentinel prints for a
    value to fill in (`PATH`, `FILE`, `ARCHIVO`, `ID`, `GAP`, `TEXT`, `TEXTO`) or a choice such as `accepted|rejected` (H29-09)."""
    text = str(value if value is not None else "").strip()
    return (text in {"", "...", "…"} or text in _PLACEHOLDER_WORDS or bool(_PLACEHOLDER_RE.match(text))
            or bool(_ALTERNATION_RE.match(text)))


def placeholder_flags(command: str) -> list[str]:
    """The `--flag`s of `command` whose value is a placeholder (`"..."`, `<C-NN>`), in order, once each."""
    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = command.split()
    flags: list[str] = []
    for index, token in enumerate(tokens[:-1]):
        if token.startswith("--") and not tokens[index + 1].startswith("--") and is_placeholder(tokens[index + 1]):
            if token not in flags:
                flags.append(token)
    return flags


def unique_path(path: Path, limit: int = UNIQUE_PATH_LIMIT) -> Path:
    """`path` if it is free, else the first free `<stem>-N<suffix>` with N from 2.

    Stops after `limit` candidates and raises an input error instead of looping.
    """
    if not path.exists():
        return path
    for index in range(2, limit):
        candidate = path.with_name(f"{path.stem}-{index}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise InputError(f"Could not allocate a unique path for {path}: {limit - 2} numbered copies already exist.")
