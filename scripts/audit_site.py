#!/usr/bin/env python3
"""Score every built product page on group B (page readiness) using the site's
own robots.txt. Proves the stand embodies the methodology it measures."""
from __future__ import annotations

import glob
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.evaluator import evaluate_page  # noqa: E402

_ROOT = os.path.join(os.path.dirname(__file__), "..")
DIST = os.path.join(_ROOT, "site", "dist")


def main() -> None:
    robots_path = os.path.join(DIST, "robots.txt")
    robots = open(robots_path, encoding="utf-8").read() if os.path.exists(robots_path) else None
    pages = sorted(glob.glob(os.path.join(DIST, "*", "*", "index.html")))
    if not pages:
        raise SystemExit("сайт не собран — сделай make site")

    rows = []
    total = 0.0
    for p in pages:
        cat = os.path.relpath(p, DIST).split(os.sep)[0]
        html = open(p, encoding="utf-8").read()
        gs = evaluate_page(html, robots_txt=robots,
                           category_has_calculator=(cat == "gazoblok"))
        rows.append({"page": os.path.relpath(p, DIST), "category": cat,
                     "readiness": gs.score, "gaps": gs.gaps()})
        total += gs.score

    rows.sort(key=lambda r: r["readiness"])
    out = os.path.join(_ROOT, "runs", "site_audit.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"страниц: {len(rows)}   средняя готовность (группа B): "
          f"{total/len(rows):.1f}")
    print("нижние 5:")
    for r in rows[:5]:
        print(f"  {r['readiness']:5.1f}  {r['page']}")
    print("верхние 3:")
    for r in rows[-3:]:
        print(f"  {r['readiness']:5.1f}  {r['page']}")
    print(f"отчёт -> {os.path.relpath(out, _ROOT)}")


if __name__ == "__main__":
    main()
