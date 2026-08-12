"""GEO evaluator — three metric groups that are NEVER merged into one number.

  A. Visibility     — from probe runs, at the query level (share of voice, ...).
  B. Page readiness — deterministic, from the HTML itself, at the URL level.
  C. Question cover — can the page answer the category's questions, grounded?

Group B is where the deterministic philosophy pays off: every check is a pure
function of the document, so every check has a test. What is deliberately NOT a
metric — Schema.org/JSON-LD (Ahrefs diff-in-diff: null effect on AI citation)
and llms.txt (97% of domains never got a single request) — is documented, not
silently dropped.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .htmldoc import Doc, parse_html

# ---------------------------------------------------------------------------
# Metric record.
# ---------------------------------------------------------------------------

@dataclass
class Metric:
    id: str
    name: str
    value: object
    verdict: str        # "pass" | "warn" | "fail" | "info"
    detail: str = ""
    weight: float = 1.0


@dataclass
class GroupScore:
    group: str
    metrics: List[Metric]

    @property
    def score(self) -> float:
        scored = [m for m in self.metrics if m.verdict in ("pass", "warn", "fail")]
        if not scored:
            return 0.0
        pts = {"pass": 1.0, "warn": 0.5, "fail": 0.0}
        num = sum(pts[m.verdict] * m.weight for m in scored)
        den = sum(m.weight for m in scored)
        return round(100 * num / den, 1)

    def gaps(self) -> List[str]:
        return [f"{m.id} {m.name}: {m.detail}"
                for m in self.metrics if m.verdict in ("warn", "fail")]


# ---------------------------------------------------------------------------
# Text helpers.
# ---------------------------------------------------------------------------

_VOWELS = set("аеёиоуыэюяaeiouy")
_NUM_UNIT = re.compile(
    r"\d[\d.,]*\s?(?:мм|см|м²|м2|м³|м3|кг|г|т|л|мл|шт|уп|мешк\w*|поддон\w*|"
    r"°c|мпа|кг/м³|кг/м3|руб|₽|%|сут|час\w*|мин|марк\w* м?\d+|d\d{3}|мкм|"
    r"вт|квт|об/мин|н·м|нм)\b", re.IGNORECASE)
# ГОСТ бывает не только «ГОСТ 12345» и «ГОСТ Р 12345»: гармонизированные с
# международными обозначаются «ГОСТ IEC 60825-1-2013», «ГОСТ ISO 9001-2015»,
# «ГОСТ EN 1015-11». Без этой ветки настоящая ссылка на норматив не засчитывалась
# и B7 показывал ложный пробел (проверено на lazernyy-uroven-20-m-yoko).
_STANDARDS = re.compile(
    r"(гост(?:\s?(?:р|iec|мэк|iso|исо|en|ен))?\s?\d+|\bсп\s?\d+|снип\s?[\divx]+|"
    r"\bту\s?\d+|\bен\s?\d+|"
    r"паспорт\w*|сертификат\w*|деклараци\w*|техническ\w* характеристик\w*)",
    re.IGNORECASE)
# Точка внутри десятичной дроби — не конец предложения. Без этого «0.015625 м³»
# считалось за две фразы, средняя длина падала, и читаемость B9 оказывалась
# завышенной ровно там, где на странице больше машинных чисел.
_SENT_SPLIT = re.compile(r"[.!?…]+(?!\d)")
_WORD = re.compile(r"[а-яёa-z0-9]+", re.IGNORECASE)
_UNIT_TOKENS = re.compile(r"\b(м³|м3|поддон\w*|шт|мешк\w*|м²|м2|кг|упаковк\w*|"
                          r"паллет\w*|штук\w*)\b", re.IGNORECASE)
_CONVERSION = re.compile(
    r"(1\s?поддон\w*.{0,20}\d|\d[\d.,]*\s?шт.{0,15}(?:поддон|м³|м3|м2|м²)|"
    r"на\s?1\s?м[²2].{0,20}\d|в\s?поддоне\s?\d|в\s?упаковке\s?\d)",
    re.IGNORECASE)


def _syllables(word: str) -> int:
    return sum(1 for ch in word.lower() if ch in _VOWELS) or 1


def readability(text: str) -> Dict[str, float]:
    """A fluency proxy (the GEO 'fluency' lever). Lower burden = more readable.

    Not a validated RU index — a transparent composite of mean sentence length
    (words) and mean syllables/word, which is what fluency edits actually move.
    """
    sents = [s for s in _SENT_SPLIT.split(text) if s.strip()]
    words = _WORD.findall(text)
    if not words or not sents:
        return {"sent_len": 0.0, "syll_per_word": 0.0, "burden": 0.0}
    sent_len = len(words) / len(sents)
    spw = sum(_syllables(w) for w in words) / len(words)
    # Normalize to a 0..100 "burden": long sentences + long words -> higher.
    burden = min(100.0, (max(0.0, sent_len - 8) * 2.2) + (max(0.0, spw - 1.4) * 30))
    return {"sent_len": round(sent_len, 1), "syll_per_word": round(spw, 2),
            "burden": round(burden, 1)}


def keyword_density(text: str) -> Dict[str, object]:
    words = [w.lower() for w in _WORD.findall(text) if len(w) > 3]
    if not words:
        return {"top_term": "", "density": 0.0}
    freq: Dict[str, int] = {}
    for w in words:
        freq[w] = freq.get(w, 0) + 1
    top, cnt = max(freq.items(), key=lambda x: x[1])
    return {"top_term": top, "density": round(100 * cnt / len(words), 2)}


# ---------------------------------------------------------------------------
# Group B — page readiness (deterministic).
# ---------------------------------------------------------------------------

INTENT_TOKENS = ["купить", "цена", "заказать", "доставка", "оптом", "каталог"]
GEO_TOKENS = ["тюмен", "екатеринбург", "сургут", "урал", "курган", "россии"]


def evaluate_robots(robots_txt: str, agent: str = "OAI-SearchBot") -> Metric:
    """Whether robots.txt lets the citation-critical crawler in.

    Note in the plan: blocking GPTBot only opts out of TRAINING; blocking
    OAI-SearchBot removes you from ChatGPT SEARCH answers. So we check the search
    bot, not the training bot.
    """
    txt = robots_txt or ""
    blocks = re.split(r"(?im)^\s*user-agent:", txt)
    disallowed = False
    seen = False
    for b in blocks:
        head = b.strip().splitlines()[0].strip().lower() if b.strip() else ""
        if head == agent.lower() or head == "*":
            body = b.lower()
            for line in body.splitlines():
                line = line.strip()
                if line.startswith("disallow:"):
                    path = line.split(":", 1)[1].strip()
                    if head == agent.lower():
                        seen = True
                    if path == "/" and head == agent.lower():
                        disallowed = True
    if disallowed:
        return Metric("B5", "robots допускает OAI-SearchBot", "Disallow: /",
                      "fail", f"{agent} закрыт целиком — выпадение из поиска ChatGPT")
    return Metric("B5", "robots допускает OAI-SearchBot", "allow", "pass",
                  f"{agent} не заблокирован")


def evaluate_page(html: str,
                  robots_txt: Optional[str] = None,
                  category_has_calculator: bool = False) -> GroupScore:
    d = parse_html(html)
    text = d.text
    n_chars = max(1, len(text))
    metrics: List[Metric] = []

    # B1 single meaningful h1
    if len(d.h1) == 1 and len(d.h1[0]) >= 8:
        metrics.append(Metric("B1", "ровно один осмысленный <h1>", d.h1[0], "pass"))
    else:
        metrics.append(Metric("B1", "ровно один осмысленный <h1>", d.h1,
                              "fail", f"найдено {len(d.h1)} h1"))

    # B2 title intent + geo
    t = d.title.lower()
    has_intent = any(w in t for w in INTENT_TOKENS)
    has_geo = any(w in t for w in GEO_TOKENS)
    metrics.append(Metric(
        "B2", "title: намерение + гео", d.title,
        "pass" if (has_intent and has_geo) else "warn",
        f"intent={has_intent} geo={has_geo}"))

    # B3 canonical
    metrics.append(Metric("B3", "canonical присутствует", d.canonical,
                          "pass" if d.canonical else "fail", ""))

    # B4 SSR: real content served without JS
    if len(text) >= 400:
        metrics.append(Metric("B4", "контент без JavaScript (SSR)", len(text),
                              "pass", f"{len(text)} знаков в статике"))
    else:
        metrics.append(Metric("B4", "контент без JavaScript (SSR)", len(text),
                              "fail", "мало текста в статике — вероятен клиентский рендер"))

    # B5 robots
    if robots_txt is not None:
        metrics.append(evaluate_robots(robots_txt))
    else:
        metrics.append(Metric("B5", "robots допускает OAI-SearchBot", None,
                              "info", "robots.txt не передан"))

    # B6 fact density: numeric-with-unit tokens per 1000 chars
    facts = len(_NUM_UNIT.findall(text))
    density = round(1000 * facts / n_chars, 1)
    metrics.append(Metric("B6", "плотность фактов /1000 знаков", density,
                          "pass" if density >= 6 else ("warn" if density >= 2 else "fail"),
                          f"{facts} числовых характеристик; статистика даёт +30,6%",
                          weight=1.5))

    # B7 source references (GOST/СП/паспорт)
    refs = len(_STANDARDS.findall(text))
    metrics.append(Metric("B7", "ссылки на нормативы/паспорт", refs,
                          "pass" if refs >= 2 else ("warn" if refs == 1 else "fail"),
                          f"{refs} упоминаний; цитаты дают +40,9%", weight=1.5))

    # B8 structured share
    share = round(len(d.structured_text) / n_chars, 2)
    metrics.append(Metric("B8", "доля контента в таблицах/списках", share,
                          "pass" if share >= 0.2 else ("warn" if share >= 0.08 else "fail"),
                          f"{int(share*100)}% текста структурировано"))

    # B9 readability / fluency
    r = readability(text)
    metrics.append(Metric("B9", "читаемость (fluency)", r,
                          "pass" if r["burden"] <= 40 else ("warn" if r["burden"] <= 60 else "fail"),
                          f"нагрузка {r['burden']}, предложение {r['sent_len']} слов; +28%"))

    # B10 units & multiples
    has_units = bool(_UNIT_TOKENS.search(text))
    has_conv = bool(_CONVERSION.search(text))
    metrics.append(Metric("B10", "единицы и кратность (м³↔поддон↔шт)",
                          {"units": has_units, "conversion": has_conv},
                          "pass" if (has_units and has_conv) else ("warn" if has_units else "fail"),
                          f"единицы={has_units}, пересчёт={has_conv}"))

    # B11 calculator in category
    has_calc = d.has_calculator or category_has_calculator
    metrics.append(Metric("B11", "расчётный инструмент", has_calc,
                          "pass" if has_calc else "warn",
                          "калькулятор на странице/в категории"))

    # B12 keyword density — a HIGH value is BAD (-8.3%)
    kd = keyword_density(text)
    metrics.append(Metric("B12", "плотность ключевых слов (не наращивать)", kd,
                          "pass" if kd["density"] <= 4 else "warn",
                          f"'{kd['top_term']}' {kd['density']}% — переспам даёт −8,3%"))

    return GroupScore("B_page_readiness", metrics)


# ---------------------------------------------------------------------------
# Group A — visibility (from probe runs).
# ---------------------------------------------------------------------------

def _bootstrap_ci(flags: Sequence[int], iters: int = 2000,
                  seed: int = 12345, alpha: float = 0.05) -> Dict[str, float]:
    """Percentile bootstrap of a proportion over runs (deterministic seed).

    Resampling is done with a small LCG so results are reproducible without
    Math.random and without numpy — the point estimate and its interval over
    RUNS, exactly as the plan requires (CIs over runs, not over queries).
    """
    n = len(flags)
    if n == 0:
        return {"point": 0.0, "lo": 0.0, "hi": 0.0, "n": 0}
    point = sum(flags) / n
    state = seed
    means = []
    for _ in range(iters):
        s = 0
        for _ in range(n):
            state = (1103515245 * state + 12345) & 0x7FFFFFFF
            s += flags[state % n]
        means.append(s / n)
    means.sort()
    lo = means[int(alpha / 2 * iters)]
    hi = means[int((1 - alpha / 2) * iters) - 1]
    return {"point": round(point, 3), "lo": round(lo, 3), "hi": round(hi, 3), "n": n}


@dataclass
class VisibilityResult:
    entity: str
    share_of_voice: Dict[str, float]     # A1 (bootstrap)
    mean_prominence: Optional[float]     # A2
    citation_rate: Dict[str, float]      # A3 (bootstrap)
    role: str = ""                       # A4
    completeness: str = ""               # A6


def evaluate_visibility(runs: Sequence["object"], entity_key: str) -> VisibilityResult:
    """`runs` is a sequence of parsed MentionReports for the SAME query across
    repeats. Share of voice = fraction of runs mentioning the entity, with a
    bootstrap interval over those runs."""
    mention_flags, cite_flags, proms = [], [], []
    for rep in runs:
        m = rep.get(entity_key) if hasattr(rep, "get") else None
        mention_flags.append(1 if (m and m.mentioned) else 0)
        cite_flags.append(1 if (m and m.cited_domain) else 0)
        if m and m.prominence is not None:
            proms.append(m.prominence)
    return VisibilityResult(
        entity=entity_key,
        share_of_voice=_bootstrap_ci(mention_flags),
        mean_prominence=round(sum(proms) / len(proms), 3) if proms else None,
        citation_rate=_bootstrap_ci(cite_flags),
    )


# ---------------------------------------------------------------------------
# Group C — question coverage.
# ---------------------------------------------------------------------------

@dataclass
class Question:
    id: str
    text: str
    answer_markers: List[str]   # tokens/facts that indicate the page answers it
    source_available: bool = True  # is there ground truth to answer at all?


def evaluate_coverage(html: str, questions: Sequence[Question]) -> GroupScore:
    d = parse_html(html)
    blob = d.text.lower()
    metrics: List[Metric] = []
    answered = 0
    no_source = 0
    for q in questions:
        if not q.source_available:
            no_source += 1
            metrics.append(Metric(f"C:{q.id}", q.text, "нет данных в источнике",
                                  "info", "передать категорийному менеджеру"))
            continue
        hit = all(mrk.lower() in blob for mrk in q.answer_markers)
        answered += 1 if hit else 0
        metrics.append(Metric(f"C:{q.id}", q.text, hit,
                              "pass" if hit else "fail",
                              "" if hit else f"нет: {q.answer_markers}"))
    return GroupScore("C_question_coverage", metrics)


def groundedness(claims: Sequence[Dict[str, object]]) -> Metric:
    """C3: fraction of generated claims backed by a real catalog/passport record.

    Each claim = {"text":..., "record": <id or None>}. Ungrounded claims are the
    failure mode the improver's skeptic gate exists to catch.
    """
    if not claims:
        return Metric("C3", "заземлённость утверждений", 1.0, "info", "нет утверждений")
    grounded = sum(1 for c in claims if c.get("record"))
    frac = grounded / len(claims)
    return Metric("C3", "заземлённость утверждений", round(frac, 3),
                  "pass" if frac == 1.0 else "fail",
                  f"{grounded}/{len(claims)} с ссылкой на запись")
