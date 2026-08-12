#!/usr/bin/env python3
"""Static site generator for «Стройзавод» — the GEO test stand.

Emits flat HTML (no client rendering — no major AI crawler executes JS), one <h1>
per page, canonical everywhere, a real robots.txt and sitemap.xml. Deliberately
NO JSON-LD/Schema.org (Ahrefs diff-in-diff: null effect on AI citation) and NO
llms.txt (97% of domains never got a request) — documented, not forgotten.

The stand hosts the ЭТАЛОННЫЕ cards (grounded, fact-dense, with unit conversions
and a calculator). The thin "как у СД сейчас" version lives in the improver's
before/after artifact, not as duplicate indexable pages.
"""
from __future__ import annotations

import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from harness.enrich import enrich_record  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_DIST = os.path.join(_HERE, "dist")
_DATA = os.path.join(_ROOT, "data")

BASE_URL = os.environ.get("STROEVIK_BASE_URL", "https://stroyzavod.com").rstrip("/")
SITE_NAME = "Стройзавод"

# Краулеры разделены по назначению, а не по вендору. С конца 2024 каждый движок
# развёл обход на два бота, и это разные решения с разной ценой:
#   поисковый  — приносит цитирования и живых покупателей, закрыть = выпасть из выдачи;
#   обучающий  — попадает в веса следующей модели, закрыть = ноль потерь трафика.
# Ловушка в именах: ClaudeBot — ОБУЧАЮЩИЙ, поисковый называется Claude-SearchBot.
# Блокировка одного не блокирует другого, они независимы.
AI_SEARCH_CRAWLERS = [
    "OAI-SearchBot",        # индекс поиска ChatGPT
    "ChatGPT-User",         # живой запрос пользователя ChatGPT
    "Claude-SearchBot",     # индекс поиска Claude
    "Claude-User",          # живой запрос пользователя Claude
    "PerplexityBot",        # индекс Perplexity
    "Perplexity-User",      # живой запрос пользователя Perplexity
    "Googlebot",            # классический поиск Google
    "YandexBot",            # классический поиск Яндекса
    "Bingbot",              # поиск Bing, частично питает ChatGPT
    "DuckDuckBot",
    "Applebot",             # Siri и Spotlight
    "Amazonbot",            # Alexa и рекомендации
]

# Отказ от обучения. Решение обратимо в одну сторону: закрыть и открыть позже —
# легко, открыть и передумать — нельзя, данные уже в чекпойнте.
AI_TRAINING_CRAWLERS = [
    "GPTBot",               # обучение OpenAI
    "Google-Extended",      # обучение Gemini / Vertex
    "ClaudeBot",            # обучение Anthropic
    "anthropic-ai",         # устаревший краулер Anthropic
    "Applebot-Extended",    # обучение Apple Intelligence
    "meta-externalagent",   # обучение Meta / Llama
    "CCBot",                # Common Crawl — донор обучающих корпусов
    "Bytespider",           # обучение ByteDance
]


def esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def page(title, h1, canonical_path, body, description="") -> str:
    canon = BASE_URL + canonical_path
    desc = esc(description or title)
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{esc(canon)}">
<link rel="stylesheet" href="/static/style.css">
</head>
<body>
<header class="site">
  <a class="brand" href="/">Стройзавод</a>
  <span class="tagline">строительные материалы · демо-стенд GEO</span>
</header>
<main>
<h1>{esc(h1)}</h1>
{body}
</main>
<footer class="site">
  <p>«Стройзавод» — демонстрационный стенд измерителя AI-видимости для хакатона
  Строительного двора. Карточки носят учебный характер.</p>
</footer>
</body>
</html>
"""


def render_specs(specs: dict) -> str:
    if not specs:
        return ""
    rows = "".join(f"<tr><td>{esc(k)}</td><td>{esc(v)}</td></tr>"
                   for k, v in specs.items())
    return f'<h2>Характеристики</h2><table class="specs">{rows}</table>'


def render_standards(stds) -> str:
    if not stds:
        return ""
    items = "".join(f"<li>{esc(s)}</li>" for s in stds)
    return f'<h2>Соответствие нормативам</h2><ul class="stds">{items}</ul>'


def _ru_num(v):
    """0.015625 -> '0,015625'. Русский текст, русский разделитель дробной части.

    Скептику-заземлителю это безразлично: он нормализует запятую в точку перед
    сверкой числа с записью товара.
    """
    if isinstance(v, float):
        return ("%g" % v).replace(".", ",")
    return v


# Человеческие метки для числовых ключей units. Ключ -> (метка, единица).
# Без метки значение на страницу не выводится — это осознанный фильтр, а не пробел:
# добавляешь новый ключ в data/products.json — добавь строку сюда.
_UNIT_LABELS = {
    "kg_per_pallet":                  ("масса поддона", "кг"),
    "pallet_weight_kg":               ("масса поддона брутто", "кг"),
    "block_volume_m3":                ("объём блока", "м³"),
    "block_gross_volume_m3":          ("объём блока с учётом шва", "м³"),
    "pieces_per_m3":                  ("блоков в 1 м³", "шт"),
    "m3_per_m2_wall":                 ("на 1 м² стены", "м³"),
    "glue_kg_per_m3_practical":       ("расход клея на 1 м³ кладки", "кг"),
    "pieces_per_running_meter":       ("штук на погонный метр", ""),
    "concrete_l_per_piece":           ("бетона на одну штуку", "л"),
    "concrete_m3_per_running_meter":  ("бетона на погонный метр", "м³"),
    "consumption_kg_per_m2_per_mm":   ("расход на 1 м² при слое 1 мм", "кг"),
    "consumption_g_per_m2_per_layer": ("расход на 1 м² за слой", "г"),
    "consumption_kg_per_m3_concrete_m300": ("расход на 1 м³ бетона М300", "кг"),
    "coverage_m2_per_bag_at_10mm":    ("мешком при слое 10 мм", "м²"),
    "coverage_m2_per_bag_at_5mm":     ("мешком при слое 5 мм", "м²"),
    "coverage_m2_mm_per_bag":         ("укрывистость мешка", "м²·мм"),
    "water_l_per_bag":                ("воды на мешок", "л"),
    "mortar_yield_l_per_bag":         ("выход раствора из мешка", "л"),
    "density_kg_per_l":               ("плотность", "кг/л"),
    "cured_density_kg_m3":            ("плотность после отверждения", "кг/м³"),
    "net_weight_g":                   ("масса нетто", "г"),
    "piece_weight_kg":                ("масса штуки", "кг"),
    "pack_weight_kg":                 ("масса упаковки", "кг"),
    "kg_per_box":                     ("масса коробки", "кг"),
    "l_per_pallet":                   ("на поддоне", "л"),
    "boxes_per_pallet":               ("коробок на поддоне", "шт"),
    "pieces_per_pack":                ("штук в упаковке", ""),
    "pieces_per_box":                 ("штук в коробке", ""),
    "cans_per_box":                   ("баллонов в коробке", "шт"),
    "cans_per_pallet":                ("баллонов на поддоне", "шт"),
    "per_pallet_cans":                ("баллонов на поддоне", "шт"),
    "per_can_kg":                     ("масса баллона", "кг"),
    "per_can_l":                      ("объём баллона", "л"),
    "can_volume_ml":                  ("объём баллона", "мл"),
    "area_m2_per_can_1_layer":        ("одним баллоном в 1 слой", "м²"),
    "area_m2_per_can_2_layers":       ("одним баллоном в 2 слоя", "м²"),
    "seam_m_per_can_30x30mm":         ("шва одним баллоном (30×30 мм)", "м"),
    "windows_per_can":                ("окон одним баллоном", "шт"),
    "working_width_mm":               ("рабочая ширина", "мм"),
    "accuracy_mm_per_m":              ("точность", "мм/м"),
}


def clip(text: str, limit: int = 160) -> str:
    """Обрезать под meta description, не разрывая слово.

    Раньше было просто [:160], и описание обрывалось посередине слова:
    «...масса при отпускной влажности около». Режем по границе предложения,
    если она попадает в разумный хвост, иначе по границе слова с многоточием.
    """
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    head = text[:limit]
    cut = max(head.rfind(". "), head.rfind("! "), head.rfind("? "))
    if cut >= limit // 2:                      # предложение кончилось не слишком рано
        return head[:cut + 1].strip()
    cut = head.rfind(" ")
    return (head[:cut] if cut > 0 else head).rstrip(" ,;:—-") + "…"


def render_units(units: dict) -> str:
    if not units:
        return ""
    lines = []
    u = units
    if u.get("per_pallet_pieces") and u.get("per_pallet_m3"):
        lines.append(f"1 поддон = {esc(u['per_pallet_pieces'])} шт = "
                     f"{esc(u['per_pallet_m3'])} м³")
    if u.get("pieces_per_m2_at_250"):
        lines.append(f"на 1 м² кладки (250 мм) — {esc(u['pieces_per_m2_at_250'])} шт")
    if u.get("per_bag_kg"):
        lines.append(f"масса упаковки — {esc(u['per_bag_kg'])} кг")
    if u.get("consumption"):
        lines.append(f"расход — {esc(u['consumption'])}")
    if u.get("bags_per_pallet"):
        lines.append(f"в поддоне — {esc(u['bags_per_pallet'])} упаковок")
    if u.get("coverage_m2_per_l"):
        lines.append(f"укрывистость — {esc(u['coverage_m2_per_l'])} м²/л за слой")
    if u.get("layers"):
        lines.append(f"рекомендуемое число слоёв — {esc(u['layers'])}")
    if u.get("yield_liters"):
        lines.append(f"выход пены — до {esc(u['yield_liters'])} л")
    # Остальные ключи units — машинные. Раньше они вываливались на страницу
    # сырыми, вида "block_volume_m3: 0.015625" — мусор для покупателя и шум для
    # движка. Но числа-то настоящие, поэтому не прячем, а называем по-человечески.
    # Ключ без метки на страницу не попадает: добавил ключ — добавь сюда метку.
    for k, v in u.items():
        if k in _UNIT_LABELS and v not in (None, ""):
            label, unit = _UNIT_LABELS[k]
            lines.append(f"{label} — {esc(_ru_num(v))} {unit}".rstrip())
    if not lines:
        return ""
    return ('<h2>Единицы и расход</h2><ul class="units">'
            + "".join(f"<li>{ln}</li>" for ln in lines) + "</ul>")


def render_faq(faq) -> str:
    if not faq:
        return ""
    blocks = "".join(
        f'<div class="qa"><p class="q">{esc(f["q"])}</p>'
        f'<p class="a">{esc(f["a"])}</p></div>' for f in faq)
    return f'<section class="faq"><h2>Частые вопросы</h2>{blocks}</section>'


def render_product(rec: dict, cat: dict) -> str:
    path = f"/{rec['category']}/{rec['id']}/"
    price = rec.get("price", {})
    price_html = ""
    if price.get("value"):
        note = f" ({esc(price['note'])})" if price.get("note") else ""
        price_html = (f'<p class="price">Цена: <b>{esc(price["value"])} '
                      f'{esc(price.get("unit",""))}</b>{note}</p>')
    use_html = ""
    if rec.get("use"):
        use_html = ("<h2>Применение</h2><ul>"
                    + "".join(f"<li>{esc(u)}</li>" for u in rec["use"]) + "</ul>")
    calc_link = ('<p class="calc-link"><a href="/calc/">→ Калькулятор газоблока: '
                 'сколько блоков нужно на дом</a></p>'
                 if cat.get("has_calculator") else "")
    body = (
        f'<p class="crumb"><a href="/{rec["category"]}/">{esc(cat["name"])}</a></p>'
        f'<p class="intro">{esc(rec.get("rich_intro",""))}</p>'
        f'{price_html}'
        f'{render_specs(rec.get("specs", {}))}'
        f'{render_standards(rec.get("standards", []))}'
        f'{render_units(rec.get("units", {}))}'
        f'{use_html}'
        f'{calc_link}'
        f'{render_faq(rec.get("faq", []))}'
    )
    return page(rec.get("title", rec["name"]), rec.get("h1", rec["name"]),
                path, body, clip(rec.get("rich_intro", "")))


def render_category(cat: dict, recs: list) -> str:
    cards = "".join(
        f'<li class="card"><a href="/{cat["key"]}/{r["id"]}/">'
        f'<span class="cn">{esc(r.get("h1", r["name"]))}</span>'
        f'<span class="cd">{esc(r.get("thin_description",""))}</span></a></li>'
        for r in recs)
    calc = ('<p class="calc-link"><a href="/calc/">→ Калькулятор газоблока</a></p>'
            if cat.get("has_calculator") else "")
    body = (f'<p class="crumb"><a href="/">Каталог</a></p>'
            f'<p class="intro">{esc(cat["blurb"])}</p>{calc}'
            f'<ul class="cards">{cards}</ul>')
    return page(f'{cat["name"]} — купить в Тюмени | Стройзавод',
                cat["name"], f'/{cat["key"]}/', body, cat["blurb"])


def render_index(cats: list, counts: dict) -> str:
    tiles = "".join(
        f'<li class="tile"><a href="/{c["key"]}/">'
        f'<span class="tn">{esc(c["name"])}</span>'
        f'<span class="tl">марка «{esc(c["label"])}» · {counts.get(c["key"],0)} товаров</span>'
        f'<span class="tb">{esc(c["blurb"])}</span></a></li>'
        for c in cats)
    body = ('<p class="intro">Демонстрационный стенд для измерения и улучшения '
            'видимости стройматериалов в ответах генеративного поиска. '
            'Каждая карточка — с характеристиками, нормативами и пересчётом единиц.</p>'
            f'<ul class="tiles">{tiles}</ul>')
    return page("Стройзавод — строительные материалы в Тюмени",
                "Каталог строительных материалов", "/", body,
                "Газобетон, цемент, краски, пена, инструмент — с характеристиками и расчётом расхода.")


CALC_HTML = """<p class="crumb"><a href="/gazoblok/">Газобетонные блоки</a></p>
<p class="intro">Расчёт количества газоблоков на дом. Формула прозрачна и приведена
ниже; поля можно менять — результат считается на лету, но весь справочный текст
доступен и без JavaScript.</p>
<h2>Как считается</h2>
<ul class="units">
<li>Площадь стен = периметр × высота − проёмы.</li>
<li>Объём кладки = площадь стен × толщина блока.</li>
<li>Количество блоков = объём кладки ÷ объём одного блока.</li>
<li>Для блока 625×250×250 мм объём = 0,0390625 м³ (≈ 25,6 шт в 1 м³).</li>
<li>В поддоне 48 шт = 1,875 м³.</li>
</ul>
<form class="calc" onsubmit="return false">
  <label>Периметр дома, м <input id="p" type="number" value="40"></label>
  <label>Высота стен, м <input id="h" type="number" value="3"></label>
  <label>Толщина блока, мм <input id="t" type="number" value="300"></label>
  <label>Проёмы (окна/двери), м² <input id="o" type="number" value="20"></label>
  <button onclick="calc()">Рассчитать</button>
  <p id="out" class="out">—</p>
</form>
<h2>Пример</h2>
<p>Дом 10×10 м (периметр 40 м), высота 3 м, блок 300 мм, проёмы 20 м²:
объём кладки ≈ (40×3 − 20) × 0,3 = 30 м³, это ≈ 768 блоков 625×250×300 мм,
или 16 поддонов.</p>
<script>
function calc(){
  var p=+document.getElementById('p').value, h=+document.getElementById('h').value,
      t=+document.getElementById('t').value/1000, o=+document.getElementById('o').value;
  var wall=Math.max(0, p*h - o);
  var vol=wall*t;
  var blockVol=0.625*0.25*t; // м³ одного блока при выбранной толщине
  var n=Math.ceil(vol/blockVol);
  var pallets=Math.ceil(n/48);
  document.getElementById('out').textContent =
    'Объём кладки '+vol.toFixed(1)+' м³ · '+n+' блоков · ~'+pallets+' поддонов';
}
calc();
</script>"""


def render_calc() -> str:
    return page("Калькулятор газоблока — сколько блоков нужно на дом | Стройзавод",
                "Калькулятор газоблока", "/calc/", CALC_HTML,
                "Расчёт количества газобетонных блоков на дом: периметр, высота, толщина.")


def robots_txt() -> str:
    allow = "\n\n".join(f"User-agent: {ua}\nAllow: /" for ua in AI_SEARCH_CRAWLERS)
    deny = "\n\n".join(f"User-agent: {ua}\nDisallow: /" for ua in AI_TRAINING_CRAWLERS)
    return (
        "# Стройзавод — политика доступа краулеров.\n"
        "#\n"
        "# Открыты ПОИСКОВЫЕ краулеры: они приносят цитирования в ответах\n"
        "# ассистентов и живых покупателей. Закрыты ОБУЧАЮЩИЕ: отказ от попадания\n"
        "# в обучающую выборку не стоит ни одного посетителя.\n"
        "#\n"
        "# Это разные боты, и их постоянно путают:\n"
        "#   OAI-SearchBot — поиск ChatGPT   | GPTBot — обучение OpenAI\n"
        "#   Claude-SearchBot — поиск Claude | ClaudeBot — обучение Anthropic\n"
        "# Закрытие OAI-SearchBot = выпадение из выдачи ChatGPT.\n"
        "# Закрытие GPTBot = лишь отказ от обучения.\n"
        "#\n"
        "# robots.txt — протокол вежливости, а не защита: парсеры цен его не читают.\n"
        "# Защита от подделок живёт на границе (проверка IP), см. deploy/angie/waf-maps.conf\n"
        "\n"
        "# --- поисковые: разрешены ---\n\n"
        f"{allow}\n\n"
        "# --- обучающие: запрещены ---\n\n"
        f"{deny}\n\n"
        "User-agent: *\nAllow: /\n\n"
        f"Sitemap: {BASE_URL}/sitemap.xml\n")


def sitemap_xml(urls: list) -> str:
    items = "".join(f"<url><loc>{esc(BASE_URL+u)}</loc></url>" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f'{items}</urlset>')


def write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def main() -> None:
    with open(os.path.join(_DATA, "categories.json"), encoding="utf-8") as fh:
        cats = json.load(fh)
    products_path = os.path.join(_DATA, "products.json")
    products = []
    if os.path.exists(products_path):
        with open(products_path, encoding="utf-8") as fh:
            products = json.load(fh)
    products = [enrich_record(r) for r in products]
    by_cat = {}
    for r in products:
        by_cat.setdefault(r["category"], []).append(r)
    counts = {k: len(v) for k, v in by_cat.items()}

    if os.path.isdir(_DIST):
        shutil.rmtree(_DIST)
    os.makedirs(_DIST, exist_ok=True)

    urls = ["/", "/calc/"]
    write(os.path.join(_DIST, "index.html"), render_index(cats, counts))
    write(os.path.join(_DIST, "calc", "index.html"), render_calc())

    cat_by_key = {c["key"]: c for c in cats}
    for c in cats:
        recs = by_cat.get(c["key"], [])
        write(os.path.join(_DIST, c["key"], "index.html"),
              render_category(c, recs))
        urls.append(f'/{c["key"]}/')
        for r in recs:
            write(os.path.join(_DIST, c["key"], r["id"], "index.html"),
                  render_product(r, c))
            urls.append(f'/{c["key"]}/{r["id"]}/')

    write(os.path.join(_DIST, "robots.txt"), robots_txt())
    write(os.path.join(_DIST, "sitemap.xml"), sitemap_xml(urls))

    # IndexNow key file (public by design): served at /<key>.txt == the key.
    key = os.environ.get("INDEXNOW_KEY", "")
    key_file = os.path.join(os.path.dirname(_HERE), "deploy", "indexnow.key")
    if not key and os.path.exists(key_file):
        key = open(key_file, encoding="utf-8").read().strip()
    if key:
        write(os.path.join(_DIST, f"{key}.txt"), key)

    # static assets
    src_static = os.path.join(_HERE, "static")
    if os.path.isdir(src_static):
        shutil.copytree(src_static, os.path.join(_DIST, "static"),
                        dirs_exist_ok=True)

    print(f"built {len(urls)} pages · {len(products)} products · base={BASE_URL}")
    for c in cats:
        print(f"  /{c['key']}/ — {counts.get(c['key'],0)} товаров")


if __name__ == "__main__":
    main()
