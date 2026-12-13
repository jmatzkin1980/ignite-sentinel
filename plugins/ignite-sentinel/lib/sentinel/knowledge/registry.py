"""H29b R2: the closed registry of typed knowledge pieces.

A piece is one governed statement of the project (a decision, a screen, a rule, a term...).
Its kind decides its lens and the attributes it may carry; nothing outside this registry is a
piece. The lens of a source kind is read from the kind registry (``layout.kinds()``, the
``kinds`` block of ``templates/source_routing.json``): it is never restated here.
"""
from __future__ import annotations

from ..core import layout

KINDS_VERSION = 1

LENSES = ("interactions", "design", "technical", "business")

KINDS: dict[str, dict] = {
    # interactions
    "decision": {"lens": "interactions", "attrs": ("question", "answer", "option", "decided_by", "decided_on", "element_id")},
    "feedback": {"lens": "interactions", "attrs": ("about_ref", "sentiment", "raised_by")},
    "commitment": {"lens": "interactions", "attrs": ("owner", "due")},
    "question_raised": {"lens": "interactions", "attrs": ("raised_by", "about_ref")},
    # design
    "screen": {"lens": "design", "attrs": ("key",)},
    "journey": {"lens": "design", "attrs": ("actor", "goal", "path")},
    "journey_step": {"lens": "design", "attrs": ("journey_ref", "order", "screen_ref", "trigger", "outcome")},
    "behaviour": {"lens": "design", "attrs": ("screen_ref", "trigger", "outcome")},
    "message": {"lens": "design", "attrs": ("kind", "code", "text", "screen_ref")},
    "component": {"lens": "design", "attrs": ("screen_ref", "kind")},
    # technical
    "service": {"lens": "technical", "attrs": ("provides", "when_to_use", "owner")},
    "endpoint": {"lens": "technical", "attrs": ("method", "path", "service_ref")},
    "contract": {"lens": "technical", "attrs": ("endpoint_ref", "direction", "media_type")},
    "data_entity": {"lens": "technical", "attrs": ()},
    "field": {"lens": "technical", "attrs": ("entity_ref", "type", "length", "nullable", "format_ref")},
    "format": {"lens": "technical", "attrs": ("pattern", "example")},
    "system_fact": {"lens": "technical", "attrs": ("block", "ref", "brief_place")},
    # business / compliance
    "business_rule": {"lens": "business", "attrs": ("condition", "consequence", "ears_pattern", "element_id")},
    "regulation": {"lens": "business", "attrs": ("issuer", "reference", "article", "effective_from")},
    "policy": {"lens": "business", "attrs": ()},
    "term": {"lens": "business", "attrs": ("canonical", "not_confuse")},
    "actor": {"lens": "business", "attrs": ()},
    "requirement": {"lens": "business", "attrs": ("element_id",)},
    "acceptance_criterion": {"lens": "business", "attrs": ("element_id",)},
    "fact": {"lens": "business", "attrs": ("klu_status",)},
    "assumption": {"lens": "business", "attrs": ("klu_status",)},
}

STATUSES = ("pending", "current", "superseded", "contradicted")
CERTAINTIES = ("confirmed", "inferred")
ORIGINS = ("deterministic", "agent", "ba")
LINK_RELS = (
    "about", "part_of", "next", "shows", "validates", "exposes", "has_contract", "uses_format",
    "governed_by", "decided_by", "answers", "refines", "supersedes", "contradicts", "same_as", "derived_from",
)


def lens_for_source_kind(kind: str) -> str | None:
    """The lens a source kind declares in the kind registry; None for an unknown kind."""
    spec = layout.kinds().get(str(kind or ""))
    return spec.lens if spec is not None else None
