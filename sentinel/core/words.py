"""H29-10: the words of the closed enums an input takes and a command prints.

The stored keys stay the canonical Spanish ones (`state.json`, JSON files, graph); an input accepts the English alias too and
anything printed for an English workspace uses the English word.
"""
from __future__ import annotations

import re

KIND_ALIASES = {
    "linea_de_base": "linea_de_base", "baseline": "linea_de_base",
    "diseno": "diseno", "diseño": "diseno", "design": "diseno",
    "contradicciones": "contradicciones", "contradictions": "contradicciones",
}
KIND_COMMAND_WORDS = {"es": {"linea_de_base": "linea_de_base", "diseno": "diseno", "contradicciones": "contradicciones"},
                      "en": {"linea_de_base": "baseline", "diseno": "design", "contradicciones": "contradictions"}}

ROLE_ALIASES = {
    "pedido": "pedido", "request": "pedido",
    "linea_de_base": "linea_de_base", "baseline": "linea_de_base",
    "plan_previo": "plan_previo", "prior_plan": "plan_previo",
    "diseno_nuevo": "diseno_nuevo", "new_design": "diseno_nuevo",
}
ROLE_COMMAND_WORDS = {"es": {key: key for key in ("pedido", "linea_de_base", "plan_previo", "diseno_nuevo")},
                      "en": {"pedido": "request", "linea_de_base": "baseline", "plan_previo": "prior_plan", "diseno_nuevo": "new_design"}}

IMPACT_ALIASES = {"construccion": "construccion", "construction": "construccion", "operativo": "operativo", "operational": "operativo"}
IMPACT_COMMAND_WORDS = {"es": {"construccion": "construccion", "operativo": "operativo"},
                        "en": {"construccion": "construction", "operativo": "operational"}}


def normalize_impact(value: str) -> str:
    """The canonical impact of a word (Spanish or English); an unknown word comes back as it is, for argparse to refuse."""
    return IMPACT_ALIASES.get(str(value).strip().lower(), str(value))


def display_kind(kind: str, language: str) -> str:
    return KIND_COMMAND_WORDS["es" if language == "es" else "en"].get(kind, kind)


def normalize_role(value: str) -> str:
    """The canonical role of a word (Spanish or English); an unknown word comes back as it is, for the caller to refuse."""
    return ROLE_ALIASES.get(str(value).strip().lower(), str(value))


def display_role(role: str, language: str) -> str:
    return ROLE_COMMAND_WORDS["es" if language == "es" else "en"].get(role, role)


_FLAG_WORDS = re.compile(r"(--(?:role|kind|impact)[ =])([A-Za-zñ_]+(?:\|[A-Za-zñ_]+)*)")


def localize_words(text: str, language: str) -> str:
    """The `--role X` / `--kind X` words of a printed command or sentence, in the workspace's language (English only changes)."""
    if language == "es" or not text:
        return text

    def swap(match: re.Match[str]) -> str:
        flag = match.group(1)
        table = (ROLE_COMMAND_WORDS if flag.startswith("--role") else IMPACT_COMMAND_WORDS if flag.startswith("--impact")
                 else KIND_COMMAND_WORDS)["en"]
        return match.group(1) + "|".join(table.get(word, word) for word in match.group(2).split("|"))

    return _FLAG_WORDS.sub(swap, text)
