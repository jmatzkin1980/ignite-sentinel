from __future__ import annotations

from pathlib import Path

from .core import layout
from .core.markdown import parse_frontmatter
from .technique_registry import normalize_respondent_profile

# H29a (spec §3.1): the domain context is the kinds of `1_sources/` that are not the client's request flow (request,
# answers, meetings, unsorted), in the order the 0.5x context folders were read (the first declared profile wins).
_CONTEXT_ORDER = ("product", "technology", "design", "quality", "conversations", "regulations")


def domain_context_kinds() -> tuple[str, ...]:
    return tuple(kind for kind in _CONTEXT_ORDER if kind in layout.kinds())


DOMAIN_CONTEXT_PATTERNS = ("*.md", "*.txt", "*.html", "*.htm")


def respondent_profile_from_domain_context(base: Path) -> str | None:
    """Return only an explicitly declared respondent profile from domain context.

    Supported declaration is frontmatter such as
    ``respondent_profile: technical`` or ``respondent_profile: business``.
    Free text, domain folder names, roles, and titles are intentionally ignored.
    """
    for kind in domain_context_kinds():
        root = layout.sources_dir(base, kind)
        if not root.exists():
            continue
        for pattern in DOMAIN_CONTEXT_PATTERNS:
            for path in sorted(root.rglob(pattern)):
                profile = profile_from_context_file(path)
                if profile:
                    return profile
    return None


def profile_from_context_file(path: Path) -> str | None:
    frontmatter = parse_frontmatter(path.read_text(encoding="utf-8"))
    raw = frontmatter.get("respondent_profile") if isinstance(frontmatter, dict) else None
    return normalize_respondent_profile(str(raw)) if raw is not None else None
