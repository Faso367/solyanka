"""Heatmap report over a run artifact — rows are queries, columns are engines.

Modeled on the Exoskeleton's generate_runs_report.py: a self-contained HTML file
that renders share-of-voice per (query, engine) with a bootstrap interval, colors
the cell by the point estimate, and marks provenance so a stub-filled cell is
never mistaken for a real measurement. No external CSS/JS — opens anywhere.
"""
from __future__ import annotations

import argparse
import glob
import html
import json
import os
from typing import Dict, List

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_PROV_BADGE = {
    "gensearch_api": ("API", "#1f7a3d"),
    "observed_reconstruction": ("набл.", "#8a5a00"),
    "browser": ("браузер", "#5a3fa0"),
    "stub": ("стаб", "#888"),
}


def _color(p: float) -> str:
    # red (0) -> amber (0.5) -> green (1.0)
    if p <= 0.5:
        r, g = 220, int(60 + (200 - 60) * (p / 0.5))
    else:
        r, g = int(220 - (220 - 40) * ((p - 0.5) / 0.5)), 200
    return f"rgb({r},{g},70)"


def _cell(res: dict, key: str) -> str:
    sov = res["share_of_voice"].get(key, {})
    p = sov.get("point", 0.0)
    lo, hi, n = sov.get("lo", 0.0), sov.get("hi", 0.0), sov.get("n", 0)
    prov = res.get("provenance", "stub")
    badge, bc = _PROV_BADGE.get(prov, ("?", "#888"))
    hatch = "" if prov != "stub" else (
        "background-image:repeating-linear-gradient(45deg,"
        "rgba(255,255,255,.25) 0 4px,transparent 4px 8px);")
    return (f'<td class="cell" style="background:{_color(p)};{hatch}" '
            f'title="{key}: {p:.0%} [{lo:.0%}–{hi:.0%}] n={n} · {prov}">'
            f'<b>{p:.0%}</b><span class="ci">{lo:.0%}–{hi:.0%}</span>'
            f'<span class="pv" style="color:{bc}">{badge}</span></td>')


def build_html(artifact: dict, key: str = "sdvor") -> str:
    engines = artifact["engines"]
    # index results by (query, engine)
    grid: Dict[str, Dict[str, dict]] = {}
    order: List[str] = []
    for res in artifact["results"]:
        q = res["query"]
        if q not in grid:
            grid[q] = {}
            order.append(q)
        grid[q][res["engine"]] = res

    head = "".join(f"<th>{html.escape(e)}</th>" for e in engines)
    rows = []
    for q in order:
        cells = []
        meta = next(iter(grid[q].values()))
        vis = "🟢" if meta.get("visible") else "🔒"
        for e in engines:
            res = grid[q].get(e)
            cells.append(_cell(res, key) if res else '<td class="cell empty">—</td>')
        rows.append(
            f'<tr><td class="q">{vis} {html.escape(q)}'
            f'<span class="tag">{html.escape(str(meta.get("category")))}·'
            f'{html.escape(str(meta.get("intent")))}</span></td>'
            + "".join(cells) + "</tr>")

    be = artifact.get("by_engine", {})
    summary = " · ".join(
        f'{e}: {(100*s["sdvor_hits"]/s["runs"] if s["runs"] else 0):.0f}%'
        for e, s in be.items())

    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<title>Строевик — тепловая карта AI-видимости</title>
<style>
 body{{font:14px/1.4 -apple-system,Segoe UI,Roboto,sans-serif;margin:24px;color:#1a1a1a;background:#fafafa}}
 h1{{font-size:20px;margin:0 0 4px}} .sub{{color:#666;margin:0 0 16px}}
 table{{border-collapse:collapse;width:100%;background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.08)}}
 th,td{{border:1px solid #e3e3e3;padding:6px 8px;text-align:center;vertical-align:middle}}
 th{{background:#f0f0f0;position:sticky;top:0}}
 td.q{{text-align:left;max-width:340px;font-size:13px}}
 td.q .tag{{display:block;color:#999;font-size:11px}}
 td.cell{{color:#fff;min-width:78px;text-shadow:0 1px 1px rgba(0,0,0,.35)}}
 td.cell .ci{{display:block;font-size:10px;opacity:.9}}
 td.cell .pv{{display:block;font-size:9px;background:#fff;border-radius:3px;padding:0 3px;margin-top:2px}}
 td.empty{{background:#f5f5f5;color:#bbb}}
 .legend{{margin:14px 0;font-size:12px;color:#555}}
 .legend b{{color:#1a1a1a}}
</style></head><body>
<h1>Строевик — доля голоса «{html.escape(key)}» по движкам</h1>
<p class="sub">Набор {artifact['queryset_hash']} · {artifact['queryset_n']} запросов ·
{artifact['runs_per_query']} прогон(ов)/ячейка · источник <b>{artifact['source']}</b> ·
{artifact['created']}</p>
<p class="legend">Цвет — точечная оценка доли голоса; под ней бутстрэп-интервал по
прогонам; бейдж — провенанс (<b>API</b> GenSearch, <b>набл.</b> реальное наблюдение,
<b>браузер</b>, <b>стаб</b> — заглушка, штриховкой, в заголовочные числа не входит).
🟢 видимый набор · 🔒 скрытый. Сводка СД: {summary}</p>
<table><thead><tr><th>Запрос</th>{head}</tr></thead>
<tbody>{''.join(rows)}</tbody></table>
</body></html>"""


def latest_artifact(source: str = "") -> str:
    pat = os.path.join(_ROOT, "runs", "*", "run_*.json")
    files = sorted(glob.glob(pat))
    if source:
        files = [f for f in files if f"run_{source}_" in os.path.basename(f)]
    if not files:
        raise SystemExit("нет артефактов прогона — запусти harness.runner")
    return files[-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", default="")
    ap.add_argument("--source", default="")
    ap.add_argument("--key", default="sdvor")
    ap.add_argument("--out", default=os.path.join(_ROOT, "runs", "heatmap.html"))
    args = ap.parse_args()

    path = args.artifact or latest_artifact(args.source)
    with open(path, encoding="utf-8") as fh:
        art = json.load(fh)
    html_out = build_html(art, args.key)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(html_out)
    print(f"artifact={os.path.relpath(path, _ROOT)} -> {os.path.relpath(args.out, _ROOT)}")


if __name__ == "__main__":
    main()
