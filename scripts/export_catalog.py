"""Выгрузка каталога в docs/CATALOG-v0.md — рабочий лист для автора карточек.

Один источник правды: data/products.json + data/categories.json + runs/site_audit.json.
Ничего не выдумывает: все числа берутся из файлов. Перегенерировать после каждого
`make audit`, чтобы столбец «готовность» не протух.

    /usr/bin/python3 scripts/export_catalog.py
"""
import json
import os

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(rel, default=None):
    path = os.path.join(_ROOT, rel)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def audit_by_id(audit):
    """runs/site_audit.json ключуется путём страницы: <cat>/<id>/index.html."""
    out = {}
    for row in audit or []:
        parts = row.get("page", "").split("/")
        if len(parts) >= 2:
            out[parts[1]] = row
    return out


def gap_ids(row):
    # gaps — это полные человекочитаемые строки, нам нужен только код метрики.
    return [g.split()[0] for g in row.get("gaps", [])] if row else []


def main():
    products = _load("data/products.json", [])
    categories = _load("data/categories.json", [])
    audit = audit_by_id(_load("runs/site_audit.json", []))
    weights = _load("data/weights.json", {}) or {}

    cat_by_key = {c["key"]: c for c in categories}
    lines = []
    add = lines.append

    add("# Каталог «Строевик» — рабочий лист")
    add("")
    add("Сгенерировано `scripts/export_catalog.py`. **Руками не править** — правки вносятся")
    add("в `data/products.json` / `data/categories.json`, потом `make audit` и перегенерация.")
    add("")
    add("Столбец «готовность» — балл группы B из `runs/site_audit.json` (12 детерминированных")
    add("метрик страницы, шкала 0–100). «Пробелы» — какие метрики не на `pass`.")
    add("Что означает каждая метрика и как её закрыть — в `docs/CRITERIA.md`.")
    add("")

    if audit:
        vals = [r["readiness"] for r in audit.values()]
        add("Сейчас: **%d карточек, средняя готовность %.1f**, разброс %.1f–%.1f."
            % (len(vals), sum(vals) / len(vals), min(vals), max(vals)))
        add("")

    add("## Категории")
    add("")
    add("| key | Название | СТМ | Визитов/мес | Узнаваемость СТМ | Калькулятор | Товаров |")
    add("|---|---|---|---|---|---|---|")
    demand = (weights.get("category_demand") or {})
    for c in categories:
        n = sum(1 for p in products if p.get("category") == c["key"])
        d = demand.get(c.get("name"), {})
        visits = d.get("visits", c.get("visits", "—"))
        aware = d.get("own_label_awareness_pct", c.get("awareness", "—"))
        add("| `%s` | %s | %s | %s | %s%% | %s | %d |"
            % (c["key"], c.get("name", ""), c.get("label", "—"), visits, aware,
               "да" if c.get("has_calculator") else "нет", n))
    add("")
    add("Визиты и узнаваемость — из `data/weights.json` (выгрузка внутреннего поиска sdvor.com,")
    add("июль 2026). Узнаваемость = доля визитов категории, где спрашивали именно нашу марку.")
    add("")

    add("## Товары")
    add("")
    for c in categories:
        rows = [p for p in products if p.get("category") == c["key"]]
        if not rows:
            continue
        add("### %s (`%s`) — %s" % (c.get("name", c["key"]), c["key"], c.get("label", "")))
        add("")
        add("| id | Название | Цена | specs | норм. | примен. | FAQ | Готовность | Пробелы |")
        add("|---|---|---|---|---|---|---|---|---|")
        for p in sorted(rows, key=lambda x: audit.get(x["id"], {}).get("readiness", 0)):
            row = audit.get(p["id"])
            price = p.get("price") or {}
            price_s = ("%s %s" % (price.get("value", "—"), price.get("unit", ""))).strip()
            gaps = gap_ids(row)
            add("| `%s` | %s | %s | %d | %d | %d | %d | %s | %s |"
                % (p["id"], p.get("name", ""), price_s,
                   len(p.get("specs") or {}), len(p.get("standards") or []),
                   len(p.get("use") or []), len(p.get("faq") or []),
                   ("%.1f" % row["readiness"]) if row else "—",
                   " ".join(gaps) if gaps else "—"))
        add("")

    add("## Как читать пробелы")
    add("")
    add("| Код | Что не так | Чем закрывается |")
    add("|---|---|---|")
    add("| B6 | мало числовых фактов на 1000 знаков | новые строки в `specs` |")
    add("| B7 | меньше двух ссылок на нормативы | `standards`: ГОСТ / СП / СНиП / ТУ / паспорт |")
    add("| B9 | предложения длиннее ~13 слов | резать `rich_intro`, `faq`, `use` |")
    add("| B10 | нет фразы-пересчёта | «1 поддон = N шт», «в упаковке N», «на 1 м² — N» |")
    add("| B11 | нет расчётного инструмента | калькулятор категории (`has_calculator`) |")
    add("")
    add("Полные пороги, примеры «хорошо/плохо» и правило заземления — `docs/CRITERIA.md`.")
    add("")

    out = os.path.join(_ROOT, "docs", "CATALOG-v0.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("записано -> %s (%d товаров, %d категорий)"
          % (out, len(products), len(categories)))


if __name__ == "__main__":
    main()
