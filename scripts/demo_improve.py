#!/usr/bin/env python3
"""Demo: before/after GEO readiness on a card, with the grounding gate on.

Picks the first product from data/products.json (falls back to a built-in газоблок
record) and shows the group-B readiness delta plus which levers were accepted and
which were rejected as ungrounded. Writes a side-by-side HTML to runs/.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from harness.improver import improve  # noqa: E402

_ROOT = os.path.join(os.path.dirname(__file__), "..")
ROBOTS = "User-agent: *\nAllow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n"

FALLBACK = {
    "id": "junker-d500-625x250x250", "category": "gazoblok",
    "name": "Газобетонный блок Юнкер D500 625×250×250",
    "title": "Газоблок Юнкер D500 купить в Тюмени — цена за м³",
    "h1": "Газобетонный блок Юнкер D500 625×250×250 мм",
    "thin_description": "Газобетонный блок Юнкер D500 в наличии в Тюмени.",
    "rich_intro": "Автоклавный газобетонный блок Юнкер D500 для несущих стен "
                  "малоэтажных домов и перегородок.",
    "specs": {"Размер, мм": "625×250×250", "Плотность": "D500 (500 кг/м³)",
              "Класс прочности": "B2.5", "Морозостойкость": "F50",
              "Теплопроводность": "0.12 Вт/(м·°C)", "В поддоне": "48 шт"},
    "standards": ["ГОСТ 31360-2007", "ГОСТ 25485-2019", "паспорт продукции завода Юнкер"],
    "units": {"per_pallet_pieces": 48, "per_pallet_m3": 1.875,
              "pieces_per_m2_at_250": 6.4},
    "price": {"value": 4700, "unit": "руб/м³", "note": "с завода"},
    "use": ["несущие стены малоэтажных домов", "перегородки"],
    "faq": [{"q": "Сколько блоков в поддоне?", "a": "48 штук, это 1.875 м³."},
            {"q": "Сколько блоков в 1 м³?", "a": "Примерно 25.6 штук."}],
}


def pick_record() -> dict:
    p = os.path.join(_ROOT, "data", "products.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            prods = json.load(fh)
        gaz = [r for r in prods if r.get("category") == "gazoblok"]
        if gaz:
            return gaz[0]
        if prods:
            return prods[0]
    return FALLBACK


def main() -> None:
    rec = pick_record()
    thin = (f'<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            f'<title>{rec.get("name","")}</title></head><body>'
            f'<h1>{rec.get("h1", rec.get("name",""))}</h1>'
            f'<p>{rec.get("thin_description","")}</p></body></html>')
    res = improve(rec, thin, robots_txt=ROBOTS, category_has_calculator=True)

    print(f"карточка: {res.record_id}")
    print(f"готовность (группа B):  было {res.score_before}  →  стало {res.score_after}"
          f"   (+{round(res.score_after - res.score_before, 1)})")
    print(f"приняты рычаги: {', '.join(res.accepted_sections) or '—'}")
    print(f"отклонено скептиком: {res.rejected or '—'}")
    print(f"заземлённость: {res.grounded_metric.value} ({res.grounded_metric.verdict}), "
          f"утверждений: {len(res.claims)}")

    out = os.path.join(_ROOT, "runs", f"improve_{res.record_id}.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(
            '<!doctype html><meta charset=utf-8><title>было/стало</title>'
            '<style>body{font:14px sans-serif;margin:20px;display:grid;'
            'grid-template-columns:1fr 1fr;gap:16px}'
            'div{border:1px solid #ccc;padding:16px;border-radius:8px}'
            'h2{margin-top:0}table{border-collapse:collapse}td{border:1px solid #ddd;padding:4px 8px}</style>'
            f'<div><h2>Было ({res.score_before})</h2>{thin}</div>'
            f'<div><h2>Стало ({res.score_after})</h2>{res.patched_html}</div>')
    print(f"HTML было/стало -> {os.path.relpath(out, _ROOT)}")


if __name__ == "__main__":
    main()
