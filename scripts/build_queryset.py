#!/usr/bin/env python3
"""Build and FREEZE the query set.

The Metrika file gives category weights, not question phrasings (it is a search
box: only 6 of 100k rows are questions). So phrasings are constructed from 5
intent types x 5 СТМ categories x cities, plus positive-control brand queries and
the real "Вопросы по теме" we observed in Google's SERP.

Two guards from the plan:
  - visible/hidden split: the improver only ever sees VISIBLE queries and only
    the *category of gap*, never hidden question text — else the product
    converges to 100% and means nothing.
  - frozen hash: the whole set is hashed BEFORE the first run, so no one can say
    "you picked the queries you win on".
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

CITIES = ["Тюмени", "Екатеринбурге", "Сургуте"]

# Each category: the product, an alternative, a use, a unit, an object, the own
# private label, and how far to fan out over cities.
CATS = {
    "gazoblok": dict(cat="Газобетонные блоки", label="Юнкер",
                     product="газоблок", alt="керамический кирпич",
                     use="несущей стены", unit="штук", obj="дом 10 на 10 метров",
                     cities=CITIES),
    "cement": dict(cat="Цемент и сухие смеси", label="Знак равенства",
                   product="цемент М500", alt="цемент М400",
                   use="фундамента", unit="мешков", obj="стяжку 50 м²",
                   cities=["Тюмени", "Екатеринбурге"]),
    "paint": dict(cat="Краски и ЛКМ", label="MARTA",
                  product="фасадная краска", alt="фасадная штукатурка",
                  use="фасада по бетону", unit="литров", obj="фасад 100 м²",
                  cities=["Тюмени", "Сургуте"]),
    "foam": dict(cat="Пена и герметики", label="Peter Paul",
                 product="монтажная пена", alt="акриловый герметик",
                 use="установки окон зимой", unit="баллонов", obj="10 окон",
                 cities=["Тюмени"]),
    "tool": dict(cat="Инструмент", label="Yoko",
                 product="лазерный уровень", alt="пузырьковый уровень",
                 use="кладки блоков", unit="штук", obj="бригаду", cities=["Тюмени"]),
}

INTENTS = [
    ("what_is", "что это такое", "broad", "что такое {product} и где применяется"),
    ("compare", "сравнение", "narrow", "{product} или {alt} — что лучше"),
    ("how_choose", "как выбрать", "narrow", "как выбрать {product} для {use}"),
    ("how_much", "сколько нужно", "narrow", "сколько {unit} {product} нужно на {obj}"),
    ("where_buy", "где купить", "broad", "где купить {product} в {city}"),
]

# Real "Вопросы по теме" observed in Google's газоблок SERP.
OBSERVED = [
    dict(id="obs-1", text="сколько стоит газоблок в Тюмени", intent="price",
         width="narrow", category="gazoblok", source="google_paa"),
    dict(id="obs-2", text="сколько штук газоблока нужно на дом 10 на 10",
         intent="how_much", width="narrow", category="gazoblok", source="google_paa"),
    dict(id="obs-3", text="сколько стоит газоблок 600x300x200 за штуку",
         intent="price", width="narrow", category="gazoblok", source="google_paa"),
]

# Positive controls — brand queries. Without them we cannot tell "we're absent"
# from "the parser is broken".
CONTROLS = [
    dict(id="ctl-1", text="что такое Строительный двор", intent="control",
         width="brand", category="brand", source="control"),
    dict(id="ctl-2", text="Строительный двор Тюмень каталог", intent="control",
         width="brand", category="brand", source="control"),
    dict(id="ctl-3", text="газоблок Юнкер характеристики", intent="control",
         width="brand", category="gazoblok", source="control"),
    dict(id="ctl-4", text="цемент Знак равенства М500", intent="control",
         width="brand", category="cement", source="control"),
    dict(id="ctl-5", text="краска MARTA фасадная", intent="control",
         width="brand", category="paint", source="control"),
]


def build():
    queries = []
    n = 0
    for ckey, c in CATS.items():
        for intent_id, intent_name, width, tmpl in INTENTS:
            if intent_id == "where_buy":
                for city in c["cities"]:
                    n += 1
                    queries.append(dict(
                        id=f"{ckey}-{intent_id}-{city[:3].lower()}",
                        text=tmpl.format(product=c["product"], city=city),
                        intent=intent_id, width=width, category=ckey,
                        label=c["label"], source="template"))
            else:
                n += 1
                queries.append(dict(
                    id=f"{ckey}-{intent_id}",
                    text=tmpl.format(product=c["product"], alt=c["alt"],
                                     use=c["use"], unit=c["unit"], obj=c["obj"]),
                    intent=intent_id, width=width, category=ckey,
                    label=c["label"], source="template"))
    queries.extend(OBSERVED)
    queries.extend(CONTROLS)

    # Deterministic visible/hidden split: hidden = every 3rd non-control query.
    # Controls are always visible (they must be measurable every run).
    non_control = [q for q in queries if q["category"] != "brand"]
    for i, q in enumerate(queries):
        if q.get("source") == "control":
            q["visible"] = True
        else:
            idx = non_control.index(q)
            q["visible"] = (idx % 3 != 2)

    # Freeze: hash the sorted query texts + the run config.
    payload = sorted(q["text"] for q in queries)
    frozen = hashlib.sha256(
        ("\n".join(payload)).encode("utf-8")).hexdigest()[:16]

    return {
        "frozen_hash": frozen,
        "n_queries": len(queries),
        "n_visible": sum(1 for q in queries if q["visible"]),
        "n_hidden": sum(1 for q in queries if not q["visible"]),
        "intents": [i[0] for i in INTENTS] + ["price", "control"],
        "cities": CITIES,
        "note": ("Заморожено до первого прогона. Скрытый набор виден только "
                 "финальной оценке; улучшателю передаётся категория пробела."),
        "queries": queries,
    }


def main():
    out = os.path.join(os.path.dirname(__file__), "..", "data", "queryset.json")
    qs = build()
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(qs, fh, ensure_ascii=False, indent=2)
    print(f"queries={qs['n_queries']} visible={qs['n_visible']} "
          f"hidden={qs['n_hidden']} hash={qs['frozen_hash']}")
    for q in qs["queries"][:6]:
        print(f"  [{ 'V' if q['visible'] else 'H'}] {q['id']:22s} {q['text']}")


if __name__ == "__main__":
    main()
