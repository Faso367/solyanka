"""Batch runner: query set x engines x runs -> one run artifact JSON.

Principle from the Exoskeleton's main.py: observability before domain logic. An
engine error on one cell is captured and surfaced as a normal result — it never
crashes the batch. GenSearch's 1 req/s limit is respected with a paced sleep.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import time
from typing import Dict, List

import config
from harness import entities
from harness.evaluator import evaluate_visibility
from harness.mentions import MentionParser
from harness.probe import build_router

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FIXTURES = os.path.join(_ROOT, "data", "fixtures", "observed.json")
_QUERYSET = os.path.join(_ROOT, "data", "queryset.json")

# Track EVERY entity in the registry, not a hardcoded subset — otherwise the
# competitors named for the pitch silently drop out of the artifact.
TRACK_KEYS = [e.key for e in entities.all_entities()]


def _now_stamp() -> str:
    return _dt.datetime.now().strftime("%Y%m%dT%H%M%S")


def _runs_for(source: str) -> int:
    if source == "fixtures":
        return config.BROWSER_ECHELON_RUNS
    return config.RUNS_PER_QUERY


def run_batch(source: str = "stub", limit: int = 0, only_visible: bool = False) -> dict:
    with open(_QUERYSET, encoding="utf-8") as fh:
        qs = json.load(fh)
    queries = qs["queries"]
    if only_visible:
        queries = [q for q in queries if q.get("visible")]
    if limit:
        queries = queries[:limit]

    router = build_router(source, _FIXTURES)
    parser = MentionParser(entities.all_entities())
    n_runs = _runs_for(source)
    paced = source == "gensearch"

    results: List[dict] = []
    for q in queries:
        for engine, adapter in router.items():
            # Fixtures only exist for some (engine, query) pairs; skip misses.
            if source == "fixtures" and hasattr(adapter, "has") and not adapter.has(q["text"]):
                continue
            reports = []
            run_records = []
            for r in range(1, n_runs + 1):
                pr = adapter.probe(q["text"], r, {"egress_ip": "RU"})
                rep = parser.parse(pr.text, pr.sources)
                reports.append(rep)
                run_records.append({
                    "run": r,
                    "provenance": pr.provenance,
                    "error": pr.error,
                    "text_len": len(pr.text),
                    "sources": pr.sources,
                    "mentioned": {k: bool(rep.get(k) and rep.get(k).mentioned)
                                  for k in TRACK_KEYS},
                    "prominence": (rep.get("sdvor").prominence
                                   if rep.get("sdvor") else None),
                })
                if paced:
                    time.sleep(1.05)  # GenSearch: <= 1 req/s
            sov = {k: evaluate_visibility(reports, k).share_of_voice
                   for k in TRACK_KEYS}
            results.append({
                "query": q["text"],
                "query_id": q["id"],
                "category": q.get("category"),
                "intent": q.get("intent"),
                "width": q.get("width"),
                "visible": q.get("visible"),
                "engine": engine,
                "provenance": run_records[0]["provenance"] if run_records else None,
                "n_runs": len(run_records),
                "runs": run_records,
                "share_of_voice": sov,
            })

    # Overall target share of voice, per engine (visible queries only for headline).
    by_engine: Dict[str, dict] = {}
    for res in results:
        eng = res["engine"]
        flags = [1 if rr["mentioned"]["sdvor"] else 0 for rr in res["runs"]]
        by_engine.setdefault(eng, {"cells": 0, "sdvor_hits": 0, "runs": 0})
        by_engine[eng]["cells"] += 1
        by_engine[eng]["sdvor_hits"] += sum(flags)
        by_engine[eng]["runs"] += len(flags)

    artifact = {
        "schema_version": 3,
        "created": _dt.datetime.now().isoformat(timespec="seconds"),
        "source": source,
        "queryset_hash": qs["frozen_hash"],
        "queryset_n": qs["n_queries"],
        "runs_per_query": n_runs,
        "engines": sorted({r["engine"] for r in results}),
        "tracked_entities": TRACK_KEYS,
        "by_engine": by_engine,
        "results": results,
    }
    return artifact


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="stub",
                    choices=["stub", "fixtures", "gensearch"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--visible-only", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    art = run_batch(args.source, args.limit, args.visible_only)
    out_dir = os.path.join(_ROOT, "runs", art["queryset_hash"])
    os.makedirs(out_dir, exist_ok=True)
    out = args.out or os.path.join(out_dir, f"run_{args.source}_{_now_stamp()}.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(art, fh, ensure_ascii=False, indent=2)

    print(f"source={art['source']} cells={len(art['results'])} "
          f"runs/query={art['runs_per_query']} -> {os.path.relpath(out, _ROOT)}")
    for eng, s in art["by_engine"].items():
        rate = (100 * s["sdvor_hits"] / s["runs"]) if s["runs"] else 0
        print(f"  {eng:16s} cells={s['cells']:3d} СД доля голоса={rate:5.1f}%")


if __name__ == "__main__":
    main()
