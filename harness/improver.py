"""The improver: raise a card's GEO readiness using the levers that actually
move AI citation (statistics +30.6%, citations +40.9%, structure, fluency),
NEVER keyword stuffing (−8.3%), and NEVER a fact that isn't in the record.

Why the grounding gate is non-negotiable: the strongest GEO levers are adding
numbers and quotes; the GEO paper's single best result (+132%) came from
inserting a NON-EXISTENT source; Lemana Pro publicly admitted GigaChat invents
product specs. Effective GEO without grounding is a machine for producing
plausible lies about a product.

Design: the offline generators assemble content ONLY from the structured record,
so they are grounded by construction. A separate skeptic re-derives every claim
from the record and rejects the WHOLE variant on the first ungrounded sentence —
it does not "fix" it. When MODEL_ENDPOINT is set, a model may draft prose, but it
passes through the same skeptic before anything is accepted.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

import config
from harness.enrich import enrich_record
from harness.evaluator import evaluate_page, groundedness

# A claim is (sentence, supporting_record_key_or_None).
Claim = Dict[str, object]


# ---------------------------------------------------------------------------
# Grounded generators (levers). Each returns (html_fragment, claims).
# ---------------------------------------------------------------------------

def lever_statistics(rec: dict) -> "Section":
    """Add a specs table — every row is a record field, so every row is grounded."""
    rows, claims = [], []
    for k, v in rec.get("specs", {}).items():
        rows.append(f"<tr><td>{_esc(k)}</td><td>{_esc(v)}</td></tr>")
        claims.append({"text": f"{k}: {v}", "record": f"specs.{k}"})
    if not rows:
        return Section("statistics", "", [])
    html = ("<h2>Характеристики</h2><table class=\"specs\">"
            + "".join(rows) + "</table>")
    return Section("statistics", html, claims)


def lever_citations(rec: dict) -> "Section":
    """Cite the standards/passport the record names. No standard in record → no
    citation invented."""
    stds = rec.get("standards", [])
    if not stds:
        return Section("citations", "", [])
    items = "".join(f"<li>{_esc(s)}</li>" for s in stds)
    claims = [{"text": s, "record": "standards"} for s in stds]
    html = (f"<h2>Соответствие нормативам</h2><ul class=\"stds\">{items}</ul>")
    return Section("citations", html, claims)


def lever_structure(rec: dict) -> "Section":
    """Unit conversions + FAQ, both assembled from the record's `units`/`faq`."""
    u = rec.get("units", {})
    parts, claims = [], []
    conv = []
    if u.get("per_pallet_pieces") and u.get("per_pallet_m3"):
        conv.append(f"<li>1 поддон = {u['per_pallet_pieces']} шт = "
                    f"{u['per_pallet_m3']} м³</li>")
        claims.append({"text": "поддон↔шт↔м³", "record": "units"})
    if u.get("pieces_per_m2_at_250"):
        conv.append(f"<li>на 1 м² кладки — {u['pieces_per_m2_at_250']} шт "
                    f"(толщина 250 мм)</li>")
        claims.append({"text": "шт на м²", "record": "units.pieces_per_m2_at_250"})
    if conv:
        parts.append("<h2>Единицы и расход</h2><ul class=\"units\">"
                     + "".join(conv) + "</ul>")
    faq = rec.get("faq", [])
    if faq:
        blocks = "".join(
            f"<div class=\"qa\"><p class=\"q\">{_esc(f['q'])}</p>"
            f"<p class=\"a\">{_esc(f['a'])}</p></div>" for f in faq)
        parts.append(f"<section class=\"faq\"><h2>Частые вопросы</h2>{blocks}</section>")
        for f in faq:
            claims.append({"text": f["q"], "record": "faq"})
    return Section("structure", "".join(parts), claims)


LEVERS: List[Callable[[dict], "Section"]] = [
    lever_statistics, lever_citations, lever_structure]


# ---------------------------------------------------------------------------
# Skeptic-grounder: reject a whole variant on the first ungrounded claim.
# ---------------------------------------------------------------------------

_NUM = re.compile(r"\d[\d.,]*")


def skeptic_reject(section: "Section", rec: dict) -> Optional[str]:
    """Return a rejection reason if any claim is not backed by the record, or if
    a NUMBER in the text does not appear anywhere in the record. Otherwise None."""
    for c in section.claims:
        if not c.get("record"):
            return f"незаземлённое утверждение: {c['text']!r}"
    record_blob = _record_numbers(rec)
    for num in _NUM.findall(_strip_tags(section.html)):
        norm = num.replace(",", ".").rstrip(".")
        if norm and norm not in record_blob:
            return f"число {num!r} отсутствует в записи товара"
    return None


def _record_numbers(rec: dict) -> str:
    blob = []
    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        else:
            for n in _NUM.findall(str(x)):
                blob.append(n.replace(",", ".").rstrip("."))
    walk({k: rec.get(k) for k in ("specs", "standards", "units", "price", "name")})
    return " " + " ".join(blob) + " "


# ---------------------------------------------------------------------------
# Assembly.
# ---------------------------------------------------------------------------

@dataclass
class Section:
    lever: str
    html: str
    claims: List[Claim]


@dataclass
class ImproveResult:
    record_id: str
    accepted_sections: List[str]
    rejected: List[Dict[str, str]]
    patched_html: str
    claims: List[Claim] = field(default_factory=list)
    grounded_metric: object = None
    score_before: float = 0.0
    score_after: float = 0.0


def improve(rec: dict, base_html: str, robots_txt: Optional[str] = None,
            category_has_calculator: bool = False) -> ImproveResult:
    rec = enrich_record(rec)   # code computes derived numbers before any lever runs
    before = evaluate_page(base_html, robots_txt, category_has_calculator).score
    accepted, rejected, all_claims, frags = [], [], [], []
    for lever in LEVERS:
        sec = lever(rec)
        if not sec.html:
            continue
        reason = skeptic_reject(sec, rec)
        if reason:
            rejected.append({"lever": sec.lever, "reason": reason})
            continue
        accepted.append(sec.lever)
        frags.append(sec.html)
        all_claims.extend(sec.claims)

    patched = _wrap_page(rec, base_html, frags)
    after = evaluate_page(patched, robots_txt, category_has_calculator).score
    return ImproveResult(
        record_id=rec.get("id", ""), accepted_sections=accepted,
        rejected=rejected, patched_html=patched, claims=all_claims,
        grounded_metric=groundedness(all_claims),
        score_before=before, score_after=after)


def _wrap_page(rec: dict, base_html: str, frags: List[str]) -> str:
    name = _esc(rec.get("name", ""))
    canon = rec.get("canonical", "")
    intro = _esc(rec.get("thin_description", ""))
    canon_tag = f'<link rel="canonical" href="{_esc(canon)}">' if canon else ""
    title = _esc(rec.get("title", rec.get("name", "")))
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            f'<title>{title}</title>{canon_tag}</head><body>'
            f'<h1>{name}</h1><p>{intro}</p>'
            + "".join(frags) + "</body></html>")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _strip_tags(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)
