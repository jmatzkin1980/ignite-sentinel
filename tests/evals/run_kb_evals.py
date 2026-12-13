"""Knowledge-base retrieval eval over the COMPRAS golden set (REL-053 R1).

Builds a synthetic workspace (the seeded sources of the H29 benchmark, bilingual
questions, a source registry with a superseded and a retired row) in a temp
directory, indexes it through the real path
(`sentinel.memory.reindex_workspace(project_id, full=True)`), then runs every
golden item through `ContextBroker.retrieve` and scores it.

Metrics (binary relevance; a hit is relevant when its source is in
`expected_sources` and, when `expected_sections` is given, its section path
contains one of them; a source counts once, at its first relevant hit):

- recall@5, recall@20: share of expected sources reached in the top k.
- MRR: reciprocal rank of the first relevant hit.
- nDCG@10: binary gain, ideal = one relevant hit per expected source.
- stale@5: hits in the top 5 from a `stale_sources` file whose status is current
  (or missing). Total over the items, lower is better.
- duplicate@5: hits in the top 5 that repeat a passage already returned: same
  source path and overlapping lines, served by a different index artifact (the
  same file indexed twice, e.g. graph node + context-folder copy: KB-07) or by
  the very same chunk again. Two different chunks of one artifact that share
  only the chunker's prose overlap window are neighbours, not duplicates. Hits
  without artifact/chunk ids fall back to the plain line-overlap rule. Total
  over the items, lower is better.
- abstain items: top-1 score, informational only.

`as_of` / `include_history` are passed to `retrieve` only when its signature
accepts them; an item that needs one the code lacks is reported as
"not supported" and left out of the aggregates.

Offline and deterministic (hash embedder). Usage, from the repository root:

    python tests/evals/run_kb_evals.py [--backend json|lancedb|both] [--out FILE] [--per-question]
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import inspect
import io
import json
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

FIXTURE = REPO_ROOT / "tests" / "fixtures" / "kb_golden" / "compras"
from sentinel.memory import CURRENT_STATUSES as RUNTIME_CURRENT_STATUSES  # noqa: E402
from sentinel.core.paths import workspace_citation, workspace_relative  # noqa: E402

# What a default retrieve serves as current (the runtime set, `contradicted` included),
# plus a missing status and the legacy "current": a hit that says nothing about being replaced.
CURRENT_STATUSES = {"", "current", *RUNTIME_CURRENT_STATUSES}
METRICS = ("recall@5", "recall@20", "mrr", "ndcg@10")


def has_lancedb() -> bool:
    return importlib.util.find_spec("lancedb") is not None


def load_layout() -> dict[str, Any]:
    return json.loads((FIXTURE / "layout.json").read_text(encoding="utf-8"))


def _golden_file() -> dict[str, Any]:
    data = json.loads((FIXTURE / "golden.json").read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {"items": data, "kb_items": []}


def load_golden() -> list[dict[str, Any]]:
    """The R1 chunk-retrieval items (`ContextBroker.retrieve`)."""
    return _golden_file()["items"]


def load_kb_items() -> list[dict[str, Any]]:
    """H29b R2: the typed-piece items (`knowledge.search.search`): `{id, query, lang, filters?, expected_pieces?,
    expect_abstain?}`."""
    return _golden_file().get("kb_items", [])


def load_kb_state() -> dict[str, Any]:
    """The synthetic glossary, KLU units and harvest the runner writes so the workspace has pieces."""
    return json.loads((FIXTURE / "kb_state.json").read_text(encoding="utf-8"))


@contextlib.contextmanager
def _chdir(path: Path):
    old = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


@contextlib.contextmanager
def _backend_env(backend: str):
    old = os.environ.get("SENTINEL_MEMORY_BACKEND")
    if backend == "json":
        os.environ["SENTINEL_MEMORY_BACKEND"] = "json"
    else:
        os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("SENTINEL_MEMORY_BACKEND", None)
        else:
            os.environ["SENTINEL_MEMORY_BACKEND"] = old


def build_workspace(root: Path, layout: dict[str, Any]) -> str:
    """Create the fixture workspace under `root` (the cwd while it runs) and index it."""
    from sentinel.cli import main
    from sentinel.core import layout as core_layout
    from sentinel.core.io import write_json
    from sentinel.core.paths import workspace_path
    from sentinel.memory import reindex_workspace
    from sentinel.sources import file_hash
    from sentinel.traceability import upsert_node

    project_id = layout["project_id"]
    with contextlib.redirect_stdout(io.StringIO()):
        code = main(["init", project_id, "--brief-version", "1"])
    if code != 0:
        raise RuntimeError(f"/init failed with exit code {code}")
    base = workspace_path(project_id)
    sources: dict[str, Any] = {}
    registry: dict[str, dict[str, Any]] = {}
    for entry in layout["sources"]:
        target = base / entry["dest"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FIXTURE / entry["file"], target)
        node = entry.get("node")
        if node:
            upsert_node(project_id, node["id"], node["type"], target, target.stem, status="active", domain=node["domain"])
        reg = entry.get("registry")
        if not reg:
            continue
        key = workspace_citation(project_id, entry["dest"])
        digest = file_hash(target)
        sources[key] = {
            "path": key, "hash": digest, "size": target.stat().st_size, "mtime": 0, "status": "synced",
            "event_id": None, "last_seen_at": reg["registered_at"], "last_processed_at": reg["registered_at"],
            "source_id": reg["id"],
        }
        registry[reg["id"]] = {
            "id": reg["id"], "hash": digest, "kind": reg["kind"], "from": None, "registered_at": reg["registered_at"],
            "paths": [key], "copies": [], "events": [{"via": "synced", "event_id": None, "at": reg["registered_at"]}],
            "impacted": [], "lifecycle": "closed", "closed_at": reg["registered_at"], "validity": reg["validity"],
            "superseded_by": reg.get("superseded_by"), "replacement": reg.get("replacement"), "cutoff": None,
            "topic": reg.get("topic"), "reason": reg.get("reason"), "pending_version_of": None, "authority": None,
            "impact": [], **({"role": reg["role"]} if reg.get("role") else {}),
        }
    manifest = {
        "sources": sources,
        "registry": [registry[key] for key in sorted(registry)],
        "next_source_number": int(layout["next_source_number"]),
    }
    write_json(core_layout.artifact_path(base, "source_manifest"), manifest)
    seed_kb_state(project_id, base)
    reindex_workspace(project_id, full=True)  # also refreshes the pieces ledger, the kb_pieces table and the KB- documents
    return project_id


def seed_kb_state(project_id: str, base: Path) -> None:
    """Write the governed structures the pieces are derived from (glossary, KLU units, harvest)."""
    from sentinel.core import layout as core_layout
    from sentinel.core.io import write_json
    from sentinel.glossary import write_glossary

    state = load_kb_state()
    write_glossary(project_id, state["glossary"])
    write_json(core_layout.artifact_path(base, "knowledge_state_json"), {
        "project_id": project_id, "artifact": "knowledge_state", "version": 1,
        "units": [{**unit, "valid_at": "2026-11-20T00:00:00+00:00", "invalid_at": None} for unit in state["klu"]],
        "invalidated_units": [], "promotion_events": []})
    write_json(core_layout.artifact_path(base, "harvest_json"), {
        "artifact": "harvest", "source_id": "F-05", "source_ids": ["F-05"], "direction": "built", "repos": [],
        "docs": ["technical-survey-as-is"], "coverage": {}, "entries": state["harvest"]})


def _relative_source(project_id: str, citation: str) -> str:
    return workspace_relative(project_id, citation)


def _section_ok(item: dict[str, Any], section_path: str) -> bool:
    wanted = item.get("expected_sections") or []
    return not wanted or any(s.lower() in section_path.lower() for s in wanted)


def _hit_view(project_id: str, row: dict[str, Any]) -> dict[str, Any]:
    plan = row.get("read_plan") or {}
    return {
        "source": _relative_source(project_id, plan.get("source_path") or row.get("source_path", "")),
        "section": str(plan.get("section_path") or row.get("section_path") or ""),
        "line_start": int(plan.get("line_start") or 0),
        "line_end": int(plan.get("line_end") or 0),
        "status": str(row.get("status") or ""),
        "score": float(row.get("score") or 0.0),
        "artifact_id": str(row.get("artifact_id") or ""),
        "chunk_id": str(row.get("chunk_id") or ""),
    }


def _same_passage(prev: dict[str, Any], hit: dict[str, Any]) -> bool:
    """Same file, overlapping lines, and not two neighbouring chunks of one artifact."""
    if prev["source"] != hit["source"]:
        return False
    if not (hit["line_start"] <= prev["line_end"] and prev["line_start"] <= hit["line_end"]):
        return False
    same_artifact = prev.get("artifact_id", "") == hit.get("artifact_id", "")
    same_chunk = prev.get("chunk_id", "") == hit.get("chunk_id", "")
    return not same_artifact or same_chunk


def _duplicates(hits: list[dict[str, Any]]) -> int:
    seen: list[dict[str, Any]] = []
    count = 0
    for hit in hits:
        if any(_same_passage(prev, hit) for prev in seen):
            count += 1
        seen.append(hit)
    return count


def score_item(item: dict[str, Any], hits: list[dict[str, Any]]) -> dict[str, Any]:
    expected = list(dict.fromkeys(item.get("expected_sources") or []))
    stale = set(item.get("stale_sources") or [])
    first_seen: dict[str, int] = {}
    gains: list[int] = []
    for rank, hit in enumerate(hits, start=1):
        gain = 0
        if hit["source"] in expected and _section_ok(item, hit["section"]) and hit["source"] not in first_seen:
            first_seen[hit["source"]] = rank
            gain = 1
        gains.append(gain)

    def recall(k: int) -> float:
        return sum(1 for rank in first_seen.values() if rank <= k) / len(expected) if expected else 0.0

    ideal = min(len(expected), 10)
    dcg = sum(g / math.log2(rank + 1) for rank, g in enumerate(gains[:10], start=1))
    idcg = sum(1 / math.log2(rank + 1) for rank in range(1, ideal + 1))
    top5 = hits[:5]
    return {
        "recall@5": round(recall(5), 4),
        "recall@20": round(recall(20), 4),
        "mrr": round(1 / min(first_seen.values()), 4) if first_seen else 0.0,
        "ndcg@10": round(dcg / idcg, 4) if idcg else 0.0,
        "stale@5": sum(1 for h in top5 if h["source"] in stale and h["status"].lower() in CURRENT_STATUSES),
        "duplicate@5": _duplicates(top5),
        "first_relevant_rank": min(first_seen.values()) if first_seen else None,
    }


def run_kb_items(project_id: str, backend: str, kb_items: list[dict[str, Any]]) -> dict[str, Any]:
    """H29b R2: every `kb_items` entry through `knowledge.search.search` on `backend` (json forces the ledger scan).

    A recall item is scored on its `expected_pieces` in the top 5 (recall@5, reciprocal rank) and carries the
    evidence flag; an abstain item passes when the flag is `none`."""
    from sentinel.knowledge.search import KBQuery, search

    out: list[dict[str, Any]] = []
    for item in kb_items:
        filters = {key: tuple(value) if isinstance(value, list) else value for key, value in (item.get("filters") or {}).items()}
        result = search(project_id, KBQuery(item["query"], limit=10, **filters), backend="json" if backend == "json" else None)
        ids = [hit["piece_id"] for hit in result["hits"]]
        row: dict[str, Any] = {"id": item["id"], "lang": item["lang"], "evidence": result["evidence"],
                               "search_backend": result["backend"], "top5": ids[:5]}
        if item.get("expect_abstain"):
            row.update(status="abstain", passed=result["evidence"] == "none")
        elif item.get("expect_evidence"):  # an on-domain word is shared but the content is not there: "weak", never "present"
            row.update(status="graded", passed=result["evidence"] == item["expect_evidence"])
        else:
            expected = list(dict.fromkeys(item["expected_pieces"]))
            ranks = [ids.index(p) + 1 for p in expected if p in ids]
            row.update(status="scored", **{"recall@5": round(sum(1 for r in ranks if r <= 5) / len(expected), 4),
                                           "mrr": round(1 / min(ranks), 4) if ranks else 0.0,
                                           "top_score": result["hits"][0]["score"] if result["hits"] else 0.0})
        out.append(row)
    scored = [r for r in out if r["status"] == "scored"]
    abstain = [r for r in out if r["status"] == "abstain"]
    graded = [r for r in out if r["status"] == "graded"]
    aggregate = {"scored": len(scored), "abstain": len(abstain),
                 "recall@5": round(sum(r["recall@5"] for r in scored) / len(scored), 4) if scored else 0.0,
                 "mrr": round(sum(r["mrr"] for r in scored) / len(scored), 4) if scored else 0.0,
                 "abstain_ok": sum(r["passed"] for r in abstain), "graded": len(graded),
                 "graded_ok": sum(r["passed"] for r in graded),
                 "present": sum(r["evidence"] == "present" for r in scored),
                 "evidence_none_on_recall_items": sum(r["evidence"] == "none" for r in scored)}
    return {"items": out, "aggregate": aggregate}


def run_backend(backend: str, layout: dict[str, Any], golden: list[dict[str, Any]],
                kb_items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Build the workspace for `backend`, run every golden item, return items + aggregates."""
    from sentinel.memory import ContextBroker

    if backend == "lancedb" and not has_lancedb():
        return {"backend": backend, "skipped": "lancedb is not importable in this environment"}
    temp = Path(tempfile.mkdtemp(prefix=f"kb-eval-{backend}-"))
    try:
        with _chdir(temp), _backend_env(backend):
            project_id = build_workspace(temp, layout)
            broker = ContextBroker(project_id)
            accepted = set(inspect.signature(broker.retrieve).parameters)
            items: list[dict[str, Any]] = []
            for item in golden:
                needs = [k for k in ("as_of", "include_history") if item.get(k) not in (None, False) and k not in accepted]
                if needs:
                    items.append({"id": item["id"], "lang": item["lang"], "status": "not supported",
                                  "unsupported": needs})
                    continue
                kwargs = {k: item[k] for k in ("as_of", "include_history") if k in accepted and item.get(k) not in (None,)}
                rows = broker.retrieve(item["query"], "discovery", limit=20, **kwargs)
                hits = [_hit_view(project_id, row) for row in rows]
                if item.get("expect_abstain"):
                    items.append({"id": item["id"], "lang": item["lang"], "status": "abstain",
                                  "top1_score": hits[0]["score"] if hits else 0.0,
                                  "top1_source": hits[0]["source"] if hits else None})
                    continue
                result = {"id": item["id"], "lang": item["lang"], "status": "scored", **score_item(item, hits),
                          "top5": [f"{h['source']}#{h['section']}" for h in hits[:5]]}
                items.append(result)
            backend_name = broker.backend
            kb = run_kb_items(project_id, backend, load_kb_items() if kb_items is None else kb_items)
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    return {"backend": backend, "retrieval_backend": backend_name, "items": items, "aggregate": aggregate(items), "kb": kb}


def aggregate(items: list[dict[str, Any]]) -> dict[str, Any]:
    scored = [i for i in items if i["status"] == "scored"]
    n = len(scored)
    out: dict[str, Any] = {"scored": n, "abstain": sum(i["status"] == "abstain" for i in items),
                           "not_supported": sum(i["status"] == "not supported" for i in items)}
    for name in METRICS:
        out[name] = round(sum(i[name] for i in scored) / n, 4) if n else 0.0
    out["stale@5"] = sum(i["stale@5"] for i in scored)
    out["duplicate@5"] = sum(i["duplicate@5"] for i in scored)
    return out


def run(backends: list[str]) -> dict[str, Any]:
    layout, golden = load_layout(), load_golden()
    return {"fixture": "compras", "items": len(golden),
            "backends": {b: run_backend(b, layout, golden) for b in backends}}


def format_report(report: dict[str, Any], per_question: bool = False) -> str:
    backends = report["backends"]
    names = list(backends)
    lines = [f"KB golden set: {report['items']} items"]
    for name in names:
        data = backends[name]
        if data.get("skipped"):
            lines.append(f"  [{name}] skipped: {data['skipped']}")
        else:
            lines.append(f"  [{name}] retrieval backend: {data['retrieval_backend']}")
    live = [n for n in names if not backends[n].get("skipped")]
    header = f"{'metric':<12}" + "".join(f"{n:>10}" for n in live)
    lines += ["", header, "-" * len(header)]
    for metric in (*METRICS, "stale@5", "duplicate@5", "scored", "not_supported"):
        lines.append(f"{metric:<12}" + "".join(f"{backends[n]['aggregate'][metric]:>10}" for n in live))
    lines += ["", "typed pieces (kb_items): recall@5 / MRR / abstain ok / evidence=present on recall items"]
    for n in live:
        k = backends[n]["kb"]["aggregate"]
        lines.append(f"  [{n}] {k['recall@5']} / {k['mrr']} / {k['abstain_ok']} of {k['abstain']} / {k['present']} of {k['scored']}")
    if per_question and live:
        lines += ["", "per question (R@5 / R@20 / MRR / nDCG@10 / stale@5 / dup@5):"]
        by_id = {n: {i["id"]: i for i in backends[n]["items"]} for n in live}
        for item_id in [i["id"] for i in backends[live[0]]["items"]]:
            cells = []
            for n in live:
                i = by_id[n][item_id]
                if i["status"] == "scored":
                    cells.append(f"{i['recall@5']:.2f} {i['recall@20']:.2f} {i['mrr']:.2f} {i['ndcg@10']:.2f} {i['stale@5']} {i['duplicate@5']}")
                elif i["status"] == "abstain":
                    cells.append(f"abstain top1={i['top1_score']}")
                else:
                    cells.append("not supported")
            lines.append(f"  {item_id:<12}" + "  |  ".join(f"{n}: {c}" for n, c in zip(live, cells)))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--backend", choices=("json", "lancedb", "both"), default="both")
    parser.add_argument("--out", help="write the full JSON report to this file")
    parser.add_argument("--per-question", action="store_true", help="print one row per golden item")
    args = parser.parse_args(argv)
    backends = ["json", "lancedb"] if args.backend == "both" else [args.backend]
    report = run(backends)
    print(format_report(report, args.per_question))
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
