"""IMP-303 (H18): the single command registry.

Each command is declared once, here: its name, its place in the command protocol,
whether it takes ``--release``, its MCP tool and its arguments. The CLI parser,
``cli.COMMANDS``, the protocol sets (``protocols.py``), the release commands
(``release_scope.py``) and the runtime list the adapters compare with the manifest
all come from this registry. ``tests/test_command_registry.py`` checks the rest
against it: MCP tools and their parameters, the commands manifest, the router skill
and ``user_guide/16-command-reference.md``.

Stdlib only; it imports nothing from the rest of the package.
"""
from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field
from typing import Callable

READ_ONLY = "read-only"
MUTATING = "mutating"
EXEMPT = "exempt"

VIEW_ARTIFACTS = frozenset({"gaps", "brief", "prd", "specs", "backlog", "readiness", "release-guide", "prototype",
                            "prototype-trace", "prototype-manual", "diagrams", "borde", "decisiones"})
EXPORT_ARTIFACTS = ("gaps", "brief", "context-request", "prd", "borde", "decisiones", "release-guide")


@dataclass(frozen=True)
class Command:
    """One command of the runtime.

    ``mcp_params`` maps an MCP tool parameter to the CLI destinations it covers when
    the names differ (``open_browser`` covers ``open``; a ``mode`` covers a mutually
    exclusive group). ``mcp_omits`` names CLI destinations the MCP tool leaves out on
    purpose, each with its reason.
    """

    name: str
    protocol: str
    configure: Callable[[argparse.ArgumentParser], None]
    exempt_reason: str = ""
    release: bool = False
    mcp: bool = True
    mcp_params: dict[str, tuple[str, ...]] = field(default_factory=dict)
    mcp_omits: dict[str, str] = field(default_factory=dict)
    # IMP-408: the skill that carries the command's work; skill_variants maps a substring of the command to another skill
    skill: str = ""
    skill_variants: tuple[tuple[str, str], ...] = ()

    @property
    def tool(self) -> str:
        return self.name.replace("-", "_")


def _project(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project_id")


def _project_source(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project_id")
    parser.add_argument("--source", required=True)


def _project_source_change(parser: argparse.ArgumentParser) -> None:
    _project_source(parser)
    parser.add_argument("--change", metavar="CHG-NNN", help="review this change's request, brief and gaps instead of the project's")


def _assume(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project_id")
    parser.add_argument("--source", help="the assumptions JSON (project: required; change: or --id with --validate|--invalidate)")
    # IMP-412: the assumptions of a change close its question; --validate/--invalidate move one
    parser.add_argument("--change", metavar="CHG-NNN", help="register the assumptions of this change (they close its question)")
    parser.add_argument("--id", metavar="ASM-ID", help="the change assumption to validate or invalidate")
    parser.add_argument("--validate", action="store_true", help="the assumption holds; the question keeps its closure")
    parser.add_argument("--invalidate", action="store_true", help="the assumption fails; the question opens again")
    parser.add_argument("--reason", help="why it was validated or invalidated")


def _resolve_gaps(parser: argparse.ArgumentParser) -> None:
    _project_source(parser)
    # IMP-382: answer this change's gaps (and confirm its border) instead of the project's
    parser.add_argument("--change", metavar="CHG-NNN", help="resolve this change's gaps instead of the project's")


def _harvest(parser: argparse.ArgumentParser) -> None:
    _project_source(parser)
    # IMP-384: send the harvest's gaps to this change instead of the project's
    parser.add_argument("--change", metavar="CHG-NNN", help="open the harvest's gaps in this change instead of the project's")


def _ingest(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project_id")
    parser.add_argument("--source", required=True)
    # IMP-320: replace the primary requirement on purpose; without it a second /ingest is refused.
    parser.add_argument("--replace", action="store_true")
    # IMP-382: open a change (CHG-nnn) on an existing system instead of the project's requirement.
    parser.add_argument("--change", action="store_true")


def _project_override(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project_id")
    parser.add_argument("--override")


def _quality(p: argparse.ArgumentParser) -> None:
    _project_override(p)
    from .core import layout  # a function-level import: the module keeps no package import at load time

    folder = layout.rel("quality_dir", change="CHG-000").replace("CHG-000", "CHG-NNN")
    p.add_argument("--change", metavar="CHG-NNN", help=f"audit only this change's stories into {folder}/")


def _doctor(p: argparse.ArgumentParser) -> None:
    p.add_argument("--root", default=".")


def _setup(p: argparse.ArgumentParser) -> None:
    # D-18: not `required` - `--status` alone is the alias of `--semantic-memory --status`; cli.py checks that one of them is there
    p.add_argument("--semantic-memory", action="store_true",
                   help="install the pinned local semantic model (the one command that may use the network)")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--offline-from", metavar="DIR", help="copy the model files from DIR instead of downloading")
    group.add_argument("--status", action="store_true", help="re-verify the installed model, no network (alone, it is the alias of --semantic-memory --status)")
    p.add_argument("--root", default=".", help="only decides the install command shown for the package; the model lives in SENTINEL_HOME")


def _dashboard(p: argparse.ArgumentParser) -> None:
    p.add_argument("--root", default=".")
    p.add_argument("--open", action="store_true")
    p.add_argument("--theme", default=None, help="built-in theme name or path to a local theme JSON (default: neutral)")


def _view(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--artifact", required=True, choices=sorted(VIEW_ARTIFACTS))
    p.add_argument("--open", action="store_true")
    p.add_argument("--theme", default=None, help="built-in theme name or path to a local theme JSON (default: workspace config theme, else neutral)")
    p.add_argument("--change", metavar="CHG-NNN", help="view this change's brief or gaps (4_changes/CHG-nnn/3_deliverables/views/CHG-nnn-<artifact>.html)")


def _init(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--brief-version", type=int, choices=(1, 2), help="2 (default) compiles the brief v2; 1 keeps v1")
    # H29a (spec §6, B12): the client folder the new project goes under (default _own)
    p.add_argument("--client", metavar="CLIENT", help="create the project under workspaces/<CLIENT>/projects/ (default _own)")


def _knowledge(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="the pieces of the knowledge base (current and contradicted by default)")
    mode.add_argument("--show", metavar="PIECE_ID", help="one piece, as of --as-of when given, with --expand N hops of neighbours")
    mode.add_argument("--history", metavar="PIECE_ID", help="every version of a piece, oldest first")
    mode.add_argument("--search", metavar="QUERY", help="search the pieces; the result says whether evidence exists (none/weak/present)")
    p.add_argument("--kind", action="append", metavar="KIND", help="filter by piece kind (repeatable)")
    p.add_argument("--lens", action="append", metavar="LENS", help="filter by lens (repeatable)")
    p.add_argument("--status", action="append", metavar="STATUS", help="filter by status (repeatable; default current and contradicted)")
    p.add_argument("--change", metavar="CHG-NNN", help="only the pieces of this change")
    p.add_argument("--source", metavar="F-NN", help="only the pieces citing this source")
    p.add_argument("--entity", help="only the pieces about this entity")
    p.add_argument("--as-of", help="the knowledge base as it stood at this UTC ISO-8601 time")
    p.add_argument("--include-history", action="store_true", help="include superseded versions")
    p.add_argument("--format", choices=("concise", "detailed"), default="concise")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--expand", type=int, default=0, help="--show: neighbour hops (max 2)")


def _retrieve(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--query")
    p.add_argument("--workflow")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--artifact-type")
    p.add_argument("--domain")
    p.add_argument("--trace-id")
    p.add_argument("--iteration-min", type=int, default=1)
    p.add_argument("--status")
    p.add_argument("--language")
    p.add_argument("--sensitivity")
    p.add_argument("--section")
    p.add_argument("--max-chars", type=int)
    p.add_argument("--summary-only", action="store_true")
    p.add_argument("--write-pack", action="store_true")
    # IMP-126: recency-first ordering and a read-only episodic timeline.
    p.add_argument("--order", choices=["relevance", "recency"], default="relevance")
    p.add_argument("--timeline", action="store_true")
    # 0.53.0 (D2): memory rows are marked, never deleted. By default only current rows
    # (active, contradicted); these reach superseded and retired ones.
    p.add_argument("--as-of", metavar="DATE", help="rows valid at this ISO date/time (a bare date = end of that day, UTC)")
    p.add_argument("--include-history", action="store_true", help="also superseded and retired rows, with their status")
    # H29a (spec §8): where a chunk came from, as each chunk says it.
    p.add_argument("--kind", help="only sources of this kind: request, answers, meetings, conversations, design, "
                                  "technology, regulations, product, quality or unsorted")
    p.add_argument("--change", metavar="CHG-NNN", help="only material of this change (4_changes/CHG-NNN/)")
    p.add_argument("--client", metavar="CLIENT", help="only chunks of this client (_own: the projects with no client)")


def _sync(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--source")
    p.add_argument("--note", default="")
    p.add_argument("--digest", action="store_true")
    p.add_argument("--analysis", help="an agent's cited change analysis of the --source note (JSON); "
                                      "each valid candidate opens a blocking GAP-CHG")
    # H27 inc 6a: /sync --change CHG-nnn loads the change's new source by role (--source goes with --role)
    p.add_argument("--change", help="H27: sync this change: load --source PATH --role ROLE (or scan the role folders), "
                                    "confirm the version and re-cross what it touched")
    p.add_argument("--role", help="H27: with --change and --source: request|baseline|prior_plan|new_design (the Spanish keys pedido|linea_de_base|plan_previo|diseno_nuevo also work)")
    p.add_argument("--supersedes", help="H27: with --change and --source: the F-NN row this source replaces")
    p.add_argument("--kind", help="H29a: with --source from outside the workspace, the 1_sources/ folder it is copied to "
                                  "(request, answers, meetings, conversations, design, technology, regulations, product, quality)")


def _scrutinize(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--source", required=True)
    p.add_argument("--lens")
    p.add_argument("--mode", default="scrutiny", choices=["scrutiny", "implementability-probe", "anchors"])
    p.add_argument("--change", metavar="CHG-NNN", help="review this change's request, brief and gaps instead of the project's")


def _split(p: argparse.ArgumentParser) -> None:  # IMP-263/265/266 (H17a): release series
    p.add_argument("project_id")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--assess", action="store_true",
                      help="deterministic split signals over the brief v2: split, no split or cannot decide")
    mode.add_argument("--propose", action="store_true",
                      help="validate an agent-written series proposal (--source PROPOSAL.json) and store it")
    mode.add_argument("--confirm", action="store_true",
                      help="validate the partition of the stored proposal and confirm it (--ba, --tech)")
    mode.add_argument("--move", action="store_true",
                      help="move a unit between releases (--unit, --from, --to, --reason, --ba, --tech)")
    mode.add_argument("--close", metavar="RELEASE",
                      help="close a release (every story Done, --evidence of its closing check, --ba, --tech)")
    p.add_argument("--evidence", help="--close: a local file with the result of the release's closing check")
    p.add_argument("--source", help="the proposal JSON for --propose")
    p.add_argument("--ba", help="the BA who confirms the partition (--confirm, --move)")
    p.add_argument("--tech", help="the technical team that confirms the partition (--confirm, --move)")
    p.add_argument("--unit", help="--move: the unit, a C-NN, a P-N or a quote of the brief")
    p.add_argument("--from", dest="from_holder", help="--move: the release (rN) or sketch (sketch:<name>) it leaves")
    p.add_argument("--to", dest="to_holder", help="--move: the release (rN) or sketch (sketch:<name>) it goes to")
    p.add_argument("--reason", help="--move: why the unit moves")
    p.add_argument("--finding", default="", help="--move: the finding that motivated it (F-NN, GAP-..., DEC-...)")
    p.add_argument("--criterion", default="", help="--move: the written cut criterion that decides a round trip")
    p.add_argument("--change", metavar="CHG-NNN",
                   help="split this change into releases (--assess, --propose, --confirm) instead of the project's brief")


def _prototype(p: argparse.ArgumentParser) -> None:  # IMP-274/275/276 (H17b): HTML prototypes
    p.add_argument("project_id")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--inventory", action="store_true",
                      help="inventory of visible elements per screen and JS copy of the ingested HTML prototypes")
    mode.add_argument("--trace", action="store_true",
                      help="validate and store one screen trace (--source TRACE.json, sentinel-prototype-trace skill)")
    mode.add_argument("--manual", action="store_true",
                      help="validate and merge the user manual (--source MANUAL.json, sentinel-prototype-manual skill)")
    p.add_argument("--source", help="--inventory: only this source (F-NN); --trace/--manual: the JSON")
    p.add_argument("--change", metavar="CHG-NNN",
                   help="the prototype of this change (its diseno_nuevo rows) instead of the project's")


def _self_review(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--source", help="the review payload (required unless --change --skip)")
    p.add_argument("--sufficiency", action="store_true",
                   help="a clean-context reader checks the brief v2 is enough to start building")
    p.add_argument("--crosses", action="store_true",
                   help="semantic crosses between the lenses of the brief v2")
    p.add_argument("--change", metavar="CHG-NNN", help="with --crosses, the lens view of this change (--source PATH or --skip --reason)")
    p.add_argument("--skip", action="store_true", help="with --crosses --change, waive the coherence reading (needs --reason)")
    p.add_argument("--reason", help="why the coherence reading is waived")


def _story_status(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--story", required=True)
    p.add_argument("--set", required=True, dest="status")
    p.add_argument("--owner")
    p.add_argument("--evidence")


def _context_request(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--domain", choices=["technology", "design", "quality", "frontend", "backend"])
    p.add_argument("--id", dest="request_id")  # IMP-294: move a CTX along its lifecycle
    p.add_argument("--status", choices=["active", "answered", "closed", "obsolete"])
    p.add_argument("--reason", default="")


def _stakeholders(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--add", action="store_true")
    p.add_argument("--id", dest="stakeholder_id")
    p.add_argument("--name")
    p.add_argument("--domain")
    p.add_argument("--topic", default="")
    p.add_argument("--profile")
    p.add_argument("--notes", default="")


def _sources(p: argparse.ArgumentParser) -> None:  # IMP-250a: F-NN source registry
    p.add_argument("project_id")
    p.add_argument("--id", dest="source_id")
    p.add_argument("--from", dest="from_who")
    p.add_argument("--superseded-by", dest="superseded_by")
    p.add_argument("--retire", action="store_true")
    p.add_argument("--replacement")
    p.add_argument("--expire", metavar="YYYY-MM-DD")
    p.add_argument("--topic")
    p.add_argument("--current", action="store_true")
    p.add_argument("--close", action="store_true")
    p.add_argument("--reason")
    # IMP-250b: authority, impact matrix cells, precedence and the closing report.
    p.add_argument("--authority")
    p.add_argument("--cell", metavar="DOCUMENT/SECTION")
    p.add_argument("--mark", choices=["updated", "reviewed", "pending"])
    p.add_argument("--precedence", metavar="SCOPE")
    p.add_argument("--between", metavar="F-NN,F-NN")
    p.add_argument("--report", action="store_true")
    # IMP-400: load a source with the role it plays in a change, or fix a row's role.
    p.add_argument("--load", metavar="PATH", help="register this file with --role (a redacted copy in the role's folder)")
    p.add_argument("--role", help="request, baseline, prior_plan or new_design (the Spanish keys pedido, linea_de_base, plan_previo, diseno_nuevo also work)")
    p.add_argument("--change", metavar="CHG-NNN", help="with --load, the change this source belongs to")
    p.add_argument("--derived-from", dest="derived_from", metavar="F-NN",
                   help="with --load --role new_design, the original prototype this readable copy derives from")
    p.add_argument("--reliability", metavar="documental|codigo|mixta",
                   help="with --load --role baseline, how the baseline was read; documental and mixta are partial: "
                        "a NOT FOUND against them asks to confirm")
    p.add_argument("--no-baseline", action="store_true", dest="no_baseline",
                   help="with --change and --reason, the change has no baseline to load")
    p.add_argument("--keep-single", action="store_true", dest="keep_single",
                   help="with --change and --reason, the BA decides the change stays one change")
    # H29a (spec §3.2): the kind of 1_sources/ a file goes to (--load from outside) or moves to (--id F-NN)
    p.add_argument("--kind", help="request, answers, meetings, conversations, design, technology, regulations, product or "
                                  "quality: with --load, the folder an outside file is copied to (default: the role's); "
                                  "with --id F-NN, moves the row's file to that folder")
    # R-b (spec §6): a document of the client library, as the project's own F-NN row (pinned by hash)
    p.add_argument("--link", metavar="L-NN", help="give the project its own F-NN row for this document of the client library "
                                                  "(cited, crossed and indexed like its own sources; goes with --change and --role)")


def _export(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--artifact", required=True, choices=list(EXPORT_ARTIFACTS))
    p.add_argument("--format", "--fmt", default="md", choices=["md", "mdx", "interview", "faq"])
    p.add_argument("--domain")
    p.add_argument("--final", action="store_true", help="refuse to export while pending marks remain")
    p.add_argument("--change", metavar="CHG-NNN", help="export this change's brief, gaps, borde or decisiones (4_changes/CHG-nnn/3_deliverables/exports/<name>)")


def _backlog(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--with-task-seeds", action="store_true")
    p.add_argument("--story-format", choices=("user", "job"), default=None)
    p.add_argument("--change", metavar="CHG-NNN", help="build this change's stories (one epic per change) instead of the project's")


def _status(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--full", action="store_true")
    p.add_argument("--change", metavar="CHG-NNN", help="where this change stands instead of the project")


def _next(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--change", metavar="CHG-NNN", help="the next step of this change instead of the project's")


def _extract(p: argparse.ArgumentParser) -> None:  # IMP-402: extraction of a change request with coverage
    p.add_argument("project_id")
    p.add_argument("--change", metavar="CHG-NNN", help="the change whose request is extracted; omit it for the project's request")
    p.add_argument("--proposals", metavar="PATH", help="record the cited proposals in this file")
    p.add_argument("--confirm", metavar="SECTION|all", help="confirm the proposals of a section (or all); flagged ones are held")
    p.add_argument("--confirm-item", dest="confirm_item", metavar="ID", help="confirm one proposal, flagged or not")
    p.add_argument("--reject-item", dest="reject_item", metavar="ID", help="take one element back to pending (needs --reason)")
    p.add_argument("--reason", help="with --reject-item, why")
    p.add_argument("--verify", action="store_true", help="draw a sample of the confirmed elements to re-read against the request")
    p.add_argument("--sample", type=int, metavar="N", help="with --verify, how many elements (default 10)")
    p.add_argument("--verify-result", dest="verify_result", metavar="PATH", help="record the results of the open verification")
    p.add_argument("--consolidate", metavar="PATH",
                   help="record the text of the elements with the decision applied, one block per element")
    p.add_argument("--confirm-replacement", dest="confirm_replacement", metavar="ID",
                   help="confirm the replacement text of one element")
    p.add_argument("--keep-text", dest="keep_text", metavar="ID",
                   help="keep the request text of one element although a closed decision touches it (needs --gap and --reason)")
    p.add_argument("--gap", metavar="GAP", help="with --keep-text, the decision that touches the element")
    p.add_argument("--delegated", action="store_true",
                   help="confirm on behalf of the BA; recorded apart and listed to review")
    p.add_argument("--note", help="with --delegated, what the BA delegated")


def _cross(p: argparse.ArgumentParser) -> None:  # IMP-404: registered cross-reads of a change request
    p.add_argument("project_id")
    p.add_argument("--change", metavar="CHG-NNN", help="the change whose request is cross-read; omit it for the project's request")
    p.add_argument("--kind", metavar="TYPE", help="design, contradictions or baseline (with --claims or --skip; the Spanish diseno, contradicciones, linea_de_base also work)")
    p.add_argument("--claims", metavar="PATH", help="record the cited cross-read in this file")
    p.add_argument("--skip", action="store_true", help="waive the cross-read of --kind (needs --reason)")
    p.add_argument("--reason", help="with --skip or --decline-new, why")
    p.add_argument("--accept-new", dest="accept_new", metavar="ID", help="accept a new-surface candidate (needs --type and --name)")
    p.add_argument("--type", dest="surface_type", metavar="TYPE", help="with --accept-new, the surface type")
    p.add_argument("--name", help="with --accept-new, the surface name")
    p.add_argument("--decline-new", dest="decline_new", metavar="ID", help="decline a new-surface candidate (needs --reason)")
    p.add_argument("--delta", action="store_true",
                   help="with --claims, replace only the claims a new source touched and keep the rest with their questions")


def _brief(p: argparse.ArgumentParser) -> None:  # IMP-252: the BA confirms profile, genesis and validation direction
    p.add_argument("project_id")
    p.add_argument("--profile", help="comma-separated: UI,API,BAT,INT,MIG,REG,MT")
    p.add_argument("--genesis", help="greenfield|brownfield-integration|brownfield-extension|brownfield-replacement (comma-separated when mixed)")
    p.add_argument("--validation-direction", choices=("to-build", "built"))
    p.add_argument("--brief-version", type=int, choices=(1, 2), help="switch the project's brief compiler: 2 (the default for new projects) compiles the brief v2; 1 keeps v1")
    p.add_argument("--change", metavar="CHG-NNN", help="compile this change's brief instead of the project's")


def _specs(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--change", metavar="CHG-NNN", help="build this change's spec units instead of the project's")


def _validate(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--override")
    p.add_argument("--change", metavar="CHG-NNN", help="validate this change's artifacts instead of the project's")


def normalize_impact(value: str) -> str:
    """M-3 (0.54.0 review): `construction|operational` are accepted (`core/words.py`); the stored key stays Spanish."""
    from .core.words import normalize_impact as canonical  # lazy: this module imports nothing from the package at load

    return canonical(value)


def _gaps(p: argparse.ArgumentParser) -> None:  # IMP-271 / F7: BA disposition on a gap an agentic channel raised
    p.add_argument("project_id")
    p.add_argument("--id", dest="gap_id")
    p.add_argument("--disposition", choices=("accepted", "rejected", "irrelevant"))
    p.add_argument("--reason", default="")
    p.add_argument("--impact", type=normalize_impact, choices=("construccion", "operativo"),
                   help="class of a deferred question of a change (with --change, --id and --reason); construction and operational also work")
    p.add_argument("--change", metavar="CHG-NNN", help="regenerate this change's gaps instead of the project's")
    p.add_argument("--accept-prior", action="store_true",
                   help="close a pre-decided question of a change with its earlier decision (with --change and --id)")
    p.add_argument("--top", type=int, help="plan the next round of at most N questions; without it /gaps regenerates gaps.md")
    # 0.58.0 (owner ruling 5): the BA accepts a KB candidate; the only way a KB answer closes a gap
    p.add_argument("--accept-kb", metavar="GAP-ID",
                   help="close this gap with one of its KB candidates (with --piece and --by; --change for a change's gap)")
    p.add_argument("--piece", metavar="PIECE_ID", help="the KB candidate piece --accept-kb accepts")
    p.add_argument("--by", default="", help="who accepts the KB answer (required with --accept-kb)")


def _trace(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    # IMP-369: record the BA review of a semantic change /health flagged (CHG-NNN)
    p.add_argument("--reviewed", metavar="EVT-NNN")
    p.add_argument("--reason", default="")


def _reindex(p: argparse.ArgumentParser) -> None:
    p.add_argument("project_id")
    p.add_argument("--full", action="store_true")


def _migrate(p: argparse.ArgumentParser) -> None:
    # H29a (spec §9, B1): the dry run (only the report) is the default; --apply moves the 0.5x workspace once
    p.add_argument("project_id")
    p.add_argument("--client", metavar="CLIENT", help="the client folder the project moves into (default _own)")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="move the files (after a backup); without it, only the report")
    mode.add_argument("--dry-run", action="store_true", help="only the report (the default, said explicitly)")


def _library(p: argparse.ArgumentParser) -> None:
    # R-b (spec §6): the client library. Client-level: its first positional is the CLIENT, there is no PROJECT_ID.
    p.add_argument("client", metavar="CLIENT", help="the client whose shared library this changes (`_own` for projects with no client)")
    p.add_argument("--add", metavar="PATH", help="register a shared document (with --kind): copied once into library/1_sources/<kind>/")
    p.add_argument("--kind", help="with --add: the library folder of the document (request, answers, meetings, conversations, "
                                  "design, technology, regulations, product, quality)")
    p.add_argument("--promote", nargs=2, metavar=("PROJECT", "F-NN"),
                   help="move that project source into the library; the project row keeps its F-NN and links to the L-NN row")
    p.add_argument("--version", nargs=2, metavar=("L-NN", "PATH"),
                   help="a new version of a shared document; each linked project gets a candidate new version of its row")
def _change(p: argparse.ArgumentParser) -> None:
    # R-b (spec §5): closes a change: gates, seal, close record in CHANGE.md, stories into the project backlog, read-only after
    p.add_argument("project_id")
    p.add_argument("--close", metavar="CHG-NNN", required=True,
                   help="close this change: it must pass the gates (quality, blocking gaps, sources, impact cells, seal)")
    p.add_argument("--by", metavar="NAME", required=True, help="who closes the change (goes into the close record)")


ROOT_OMIT = {"root": "the MCP server runs at the repository root; --root is a CLI convenience"}

REGISTRY: tuple[Command, ...] = (
    Command("doctor", EXEMPT, _doctor, exempt_reason="environment check over the repository, no project workspace",
            mcp_omits=ROOT_OMIT, skill="sentinel-health"),
    Command("setup", EXEMPT, _setup,
            exempt_reason="installs the pinned semantic model in the user's model cache, no project workspace",
            mcp=False, skill="sentinel-health"),
    Command("dashboard", EXEMPT, _dashboard, exempt_reason="read-only portfolio view across workspaces, no single project",
            mcp_params={"open_browser": ("open",)}, mcp_omits=ROOT_OMIT, skill="sentinel-views"),
    Command("library", EXEMPT, _library, exempt_reason="client-level: the shared library of a client has no single project workspace to log into",
            mcp_params={"promote_project": ("promote",), "promote_source": ("promote",), "version_id": ("version",), "version_path": ("version",)},
            skill="sentinel-sync"),
    Command("view", READ_ONLY, _view, release=True, mcp_params={"open_browser": ("open",)}, skill="sentinel-views"),
    Command("migrate", EXEMPT, _migrate,
            exempt_reason="moves a 0.5x workspace into the v2 layout; runs before the v2 state and its protocol log exist",
            mcp_omits={"dry_run": "the MCP tool dry-runs unless apply is true"}, skill="sentinel-command-router"),
    Command("change", MUTATING, _change, skill="sentinel-command-router"),
    Command("init", EXEMPT, _init, exempt_reason="creates the workspace (state.json) that the protocol log needs", skill="sentinel-discovery"),
    Command("ingest", MUTATING, _ingest, skill="sentinel-discovery"),
    Command("retrieve", READ_ONLY, _retrieve, skill="sentinel-sync"),
    Command("knowledge", READ_ONLY, _knowledge, mcp=False, skill="sentinel-sync"),
    Command("sync", MUTATING, _sync, skill="sentinel-sync", skill_variants=(("--change", "sentinel-sync §Change sync"),)),
    Command("resolve-gaps", MUTATING, _resolve_gaps, skill="sentinel-gap-response"),
    Command("annotate", MUTATING, _project_source_change, skill="sentinel-annotate", skill_variants=(("--change", "sentinel-annotate §Change"),)),
    Command("challenge", MUTATING, _project_source_change, skill="sentinel-challenge", skill_variants=(("--change", "sentinel-challenge §Change"),)),
    Command("scrutinize", MUTATING, _scrutinize, skill="sentinel-scrutiny", skill_variants=(("--change", "sentinel-scrutiny §Change"),)),
    Command("harvest", MUTATING, _harvest, skill="sentinel-brownfield-harvest"),  # IMP-262
    # IMP-263: /split --assess writes the split assessment (Markdown and JSON; layout keys split_assessment_md/json).
    Command("split", MUTATING, _split,
            mcp_params={"mode": ("assess", "propose", "confirm", "move", "close"), "release": ("close",)}, skill="sentinel-release-split",
            skill_variants=(("--change", "sentinel-release-split §Release split of a change"),)),
    # IMP-274: /prototype --inventory writes the prototype inventory (JSON and Markdown; layout keys prototype_inventory_*).
    Command("prototype", MUTATING, _prototype, mcp_params={"mode": ("inventory", "trace", "manual")}, skill="sentinel-prototype-trace", skill_variants=(("--manual", "sentinel-prototype-manual"),)),
    Command("self-review", MUTATING, _self_review, skill="sentinel-self-review", skill_variants=(("--change", "sentinel-self-review §Change coherence"),)),
    Command("assume", MUTATING, _assume, skill="sentinel-assume", skill_variants=(("--change", "sentinel-assume §Change assumptions"),)),
    Command("compose", MUTATING, _project_source_change, skill="sentinel-compose", skill_variants=(("--change", "sentinel-compose §Change"),)),
    Command("refine-backlog", MUTATING, _project_source_change, skill="sentinel-backlog-refine", skill_variants=(("--change", "sentinel-backlog-refine §Change"),)),
    Command("implementation-feedback", MUTATING, _project_source, release=True, skill="sentinel-implementation-feedback"),  # IMP-441 (D-29)
    Command("story-status", MUTATING, _story_status, release=True, skill="sentinel-backlog"),
    Command("context-request", MUTATING, _context_request, mcp_params={"id": ("request_id",)}, skill="sentinel-domain-request"),
    Command("next", READ_ONLY, _next, release=True, skill="sentinel-command-router"),  # IMP-294: the next step of /status, alone
    # IMP-244: /stakeholders writes the stakeholder registry, so it is logged and snapshotted
    # like every other writer (listing goes through it too; cost is negligible).
    Command("stakeholders", MUTATING, _stakeholders, mcp_params={"id": ("stakeholder_id",)}, skill="sentinel-discovery"),
    # IMP-250a: /sources rewrites the F-NN registry and its source_log render.
    Command("sources", MUTATING, _sources, mcp_params={"id": ("source_id",)}, skill="sentinel-sync", skill_variants=(("--keep-single", "sentinel-discovery §Delegate, extensions, speculative marks and conflicts"),)),
    Command("extract", MUTATING, _extract, skill="sentinel-discovery §Extraction of a change", skill_variants=(("--consolidate", "sentinel-project-brief §Consolidating the change brief"), ("--confirm-replacement", "sentinel-project-brief §Consolidating the change brief"), ("--keep-text", "sentinel-project-brief §Consolidating the change brief"))),  # IMP-402, IMP-414
    Command("cross", MUTATING, _cross, skill="sentinel-discovery §Cross-reads of a change"),  # IMP-404
    Command("export", MUTATING, _export, skill="sentinel-discovery", skill_variants=(("--artifact brief", "sentinel-project-brief"), ("--artifact prd", "sentinel-specs"), ("--artifact borde", "sentinel-views §Review views of a change"), ("--artifact decisiones", "sentinel-views §Review views of a change"))),
    Command("backlog", MUTATING, _backlog, release=True, skill="sentinel-backlog"),
    # IMP-306: /maturity rewrites its report, the readiness matrix and the brief.
    Command("maturity", MUTATING, _project, skill="sentinel-maturity"),
    Command("specs", MUTATING, _specs, release=True, skill="sentinel-specs"),
    Command("backlog-status", MUTATING, _project_override, skill="sentinel-backlog"),
    Command("quality", MUTATING, _quality, release=True, skill="sentinel-quality", skill_variants=(("--change", "sentinel-quality §Change"),)),
    Command("health", READ_ONLY, _project, release=True, skill="sentinel-health"),  # IMP-448 (H28-07): `/health --release rN`
    # IMP-306: /trace rewrites the traceability matrix and graph.
    Command("trace", MUTATING, _trace, release=True, skill="sentinel-health"),
    Command("validate", READ_ONLY, _validate, release=True, skill="sentinel-health"),
    Command("gaps", MUTATING, _gaps, mcp_params={"id": ("gap_id",)}, skill="sentinel-discovery"),
    Command("brief", MUTATING, _brief, skill="sentinel-project-brief"),
    Command("status", READ_ONLY, _status, release=True, skill="sentinel-command-router"),
    Command("reindex", MUTATING, _reindex, skill="sentinel-sync"),
)

BY_NAME: dict[str, Command] = {command.name: command for command in REGISTRY}
COMMANDS: frozenset[str] = frozenset(BY_NAME)
READ_ONLY_COMMANDS: frozenset[str] = frozenset(c.name for c in REGISTRY if c.protocol == READ_ONLY)
MUTATING_COMMANDS: frozenset[str] = frozenset(c.name for c in REGISTRY if c.protocol == MUTATING)
PROTOCOL_EXEMPT_COMMANDS: dict[str, str] = {c.name: c.exempt_reason for c in REGISTRY if c.protocol == EXEMPT}
RELEASE_COMMANDS: tuple[str, ...] = tuple(c.name for c in REGISTRY if c.release)
MCP_TOOLS: frozenset[str] = frozenset(c.tool for c in REGISTRY if c.mcp)

_VERB = re.compile(r"(?:^|\s)/([a-z][a-z-]*)\b")
_RUN_PREFIX = re.compile(r"^(Run|Corré|Correr|Ejecutá)\s+/")


def skill_for_command(command: str) -> str:
    """IMP-408: the skill of the first `/verb` of a command line that the registry knows ("" if none)."""
    for found in _VERB.finditer(command):
        entry = BY_NAME.get(found.group(1))
        if entry is None:
            continue
        for fragment, variant in entry.skill_variants:
            if fragment in command:
                return variant
        return entry.skill
    return ""


def skill_for_next_text(text: str) -> str:
    """IMP-408: the skill of a next-step text, only when the text is a command to run."""
    if text.startswith("/") or _RUN_PREFIX.match(text):
        return skill_for_command(text)
    return ""


def build_parser() -> argparse.ArgumentParser:
    """The CLI parser, built from the registry."""
    parser = argparse.ArgumentParser(
        prog="sentinel",
        description="Ignite Sentinel vNext Core BA CLI. Commands accept slash aliases, e.g. `/maturity PROJECT_ID`.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for command in REGISTRY:
        command_parser = sub.add_parser(command.name)
        command.configure(command_parser)
        if command.release:
            # IMP-267b: derive for one release of a confirmed series (outputs under <folder>/<rN>/)
            command_parser.add_argument("--release", help="a release of the confirmed series (r<N> or r<N>.<M>)")
    return parser


def cli_destinations(name: str) -> set[str]:
    """The destinations of one command's CLI arguments (``project_id``, ``source``, ``open``...)."""
    parser = argparse.ArgumentParser(add_help=False)
    command = BY_NAME[name]
    command.configure(parser)
    dests = {action.dest for action in parser._actions}
    if command.release:
        dests.add("release")
    return dests


def cli_options(name: str) -> dict[str, tuple[str, bool]]:
    """IMP-333: each optional destination of one command -> (its first option string, whether it is a bare flag)."""
    parser = argparse.ArgumentParser(add_help=False)
    command = BY_NAME[name]
    command.configure(parser)
    if command.release:
        parser.add_argument("--release")
    return {action.dest: (action.option_strings[0], action.nargs == 0) for action in parser._actions if action.option_strings}
