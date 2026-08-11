#!/usr/bin/env python3
"""Re-derive the demand weights the pitch stands on, straight from sources.xlsx.

sources.xlsx is a Yandex Metrika export of the internal site-search box on
sdvor.com. Column B holds "Поиск - <query>", C = visits, D = visitors. This is a
search BOX, so values are product/category names, not questions — it gives us
category weights, not question phrasings (that gap is handled in the query set).

Output: data/weights.json — consumed by the query-set builder (to weight the
final share-of-voice) and by the pitch. Everything here is reproducible from the
raw file; no numbers are carried in from memory.
"""
from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from harness.xlsx import read_rows  # noqa: E402

PREFIX = "Поиск - "
DATA_LABEL = "Поисковый запрос"

# Brand vocabulary: whom the shopper typed. "own" = a Stroitelny Dvor private
# label (СТМ); "rival" = someone else's brand searched on our own site.
BRANDS = {
    "Церезит":        {"own": False, "pat": r"церезит|ceresit"},
    "Кнауф":          {"own": False, "pat": r"кнауф|knauf"},
    "MARTA":          {"own": True,  "pat": r"\bmarta\b|марта"},
    "Поревит":        {"own": False, "pat": r"поревит"},
    "Юнкер":          {"own": True,  "pat": r"юнкер"},
    "Знак равенства": {"own": True,  "pat": r"знак равенства|знакравенства"},
    "Peter Paul":     {"own": True,  "pat": r"peter\s*paul|питер\s*пауль"},
    "Yoko":           {"own": True,  "pat": r"\byoko\b|йоко"},
}

# СТМ categories = (own label) x (demand). Keyword buckets are deliberately
# transparent and slightly conservative; overlap (валик/кисть belong to tools
# not paint) is resolved by first-match order below.
CATEGORIES = [
    ("Газобетонные блоки", "Юнкер",
     r"газоблок|газобетон|газосиликат|u-?блок|у-?блок|автоклавн"),
    ("Цемент и сухие смеси", "Знак равенства",
     r"цемент|пескобетон|пгс\b|наливн\w* пол|стяжк|штукатурк|шпакл|шпатлев|"
     r"ротбанд|кладочн\w* смес|плиточн\w* клей|наливной|ровнитель|финишн"),
    ("Краски и ЛКМ", "MARTA",
     r"краск|эмал|грунтовк|грунт-эмаль|грунт \b|колер|\bлак\b|пропитк|"
     r"морилк|антисептик|огнебиозащит|побелк|водоэмульс"),
    ("Пена и герметики", "Peter Paul",
     r"пена монтажн|монтажн\w* пена|\bпена\b|герметик|клей-пена|силикон\b|"
     r"жидкие гвозди|пистолет для пены"),
    ("Инструмент", "Yoko",
     r"шпател|\bуровень\b|лазерн\w* уровень|рулетк|ножовк|\bвалик|\bкист[ьи]|"
     r"мастерок|правило\b|терк[аи]\b|отвертк|перфоратор|шуруповерт|дрель"),
]


def main() -> None:
    src = sys.argv[1] if len(sys.argv) > 1 else "sources.xlsx"
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(
        os.path.dirname(__file__), "..", "data", "weights.json")

    rows = []          # (query, visits, visitors)
    total_row = None
    for r in read_rows(src):
        if len(r) < 4:
            continue
        a, b = r[0], r[1]
        if a == "Итого и средние":
            total_row = (int(r[2] or 0), int(r[3] or 0))
            continue
        if a != DATA_LABEL:
            continue
        q = b[len(PREFIX):] if b.startswith(PREFIX) else b
        q = q.strip().lower()
        if not q:
            continue
        try:
            visits, visitors = int(r[2] or 0), int(r[3] or 0)
        except ValueError:
            continue
        rows.append((q, visits, visitors))

    rows.sort(key=lambda x: -x[1])
    total_visits = sum(v for _, v, _ in rows)
    total_queries = len(rows)

    # Power law: how many top queries cover 20/50/80% of visits.
    cum, pcts, targets = 0, {}, {0.2: None, 0.5: None, 0.8: None}
    for i, (_, v, _) in enumerate(rows, 1):
        cum += v
        for t in targets:
            if targets[t] is None and cum >= t * total_visits:
                targets[t] = i
    pcts = {f"top_for_{int(k*100)}pct": val for k, val in targets.items()}

    # Brand demand.
    brand_demand = {}
    for name, meta in BRANDS.items():
        rx = re.compile(meta["pat"])
        vis = sum(v for q, v, _ in rows if rx.search(q))
        cnt = sum(1 for q, _, _ in rows if rx.search(q))
        brand_demand[name] = {"own": meta["own"], "visits": vis, "queries": cnt}

    # Category demand (first-match wins to avoid double counting).
    compiled = [(cat, brand, re.compile(pat)) for cat, brand, pat in CATEGORIES]
    cat_agg = {cat: {"label_brand": brand, "visits": 0, "queries": 0}
               for cat, brand, _ in CATEGORIES}
    for q, v, _ in rows:
        for cat, brand, rx in compiled:
            if rx.search(q):
                cat_agg[cat]["visits"] += v
                cat_agg[cat]["queries"] += 1
                break

    # Own-label awareness inside each category = brand visits / category visits.
    for cat, brand, _ in CATEGORIES:
        bv = brand_demand.get(brand, {}).get("visits", 0)
        cv = cat_agg[cat]["visits"] or 1
        cat_agg[cat]["own_label_awareness_pct"] = round(100 * bv / cv, 2)

    result = {
        "source": os.path.basename(src),
        "period": "2026-07",
        "reported_total_visits": total_row[0] if total_row else None,
        "reported_total_visitors": total_row[1] if total_row else None,
        "computed_total_visits": total_visits,
        "unique_queries": total_queries,
        "power_law": pcts,
        "top_queries": [{"q": q, "visits": v} for q, v, _ in rows[:30]],
        "brand_demand": brand_demand,
        "category_demand": cat_agg,
        "sum_category_visits": sum(c["visits"] for c in cat_agg.values()),
    }
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    print(f"queries={total_queries}  visits={total_visits}  "
          f"reported={total_row}  written -> {out}")
    print("power law:", pcts)
    print("brands:")
    for n, d in sorted(brand_demand.items(), key=lambda x: -x[1]["visits"]):
        tag = "own" if d["own"] else "rival"
        print(f"  {n:16s} {tag:5s} visits={d['visits']:6d} queries={d['queries']}")
    print("categories:")
    for cat, d in cat_agg.items():
        print(f"  {cat:24s} [{d['label_brand']:14s}] visits={d['visits']:6d} "
              f"queries={d['queries']:4d} awareness={d['own_label_awareness_pct']}%")


if __name__ == "__main__":
    main()
